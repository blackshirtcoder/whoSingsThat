"""Pure catalog analysis of a complete reconciliation snapshot."""

import json
from collections import Counter, defaultdict, deque
from collections.abc import Callable
from dataclasses import dataclass, replace
from enum import Enum
from itertools import chain

from who_sings_that.database.catalog import StoredTrack
from who_sings_that.database.catalog_problems import JSONObject
from who_sings_that.database.types import CatalogProblemType

from .models import CatalogProblem, CatalogProblemCode, MediaStatus, MetadataStatus
from .reconciliation_discovery import (
    DiscoverySnapshot,
    RecordingObservation,
    reconciliation_path_sort_key,
)
from .reconciliation_plan import (
    PlannedCatalogProblem,
    ReconciliationPlan,
    ReconciliationSummary,
    recording_facts,
)


class AnalysisCancelled(Exception):
    """The caller requested cancellation before Analysis completed."""


class AnalysisStage(Enum):
    EXACT_PATHS = "exact_paths"
    RELOCATIONS = "relocations"
    FINGERPRINT_OWNERSHIP = "fingerprint_ownership"
    ADMISSION = "admission"
    FINAL_PLAN = "final_plan"


class ExistingTrackOutcome(Enum):
    UNCHANGED = "unchanged"
    UPDATED = "updated"
    RELOCATED = "relocated"


@dataclass(frozen=True, slots=True)
class ProvisionalProblem:
    """A problem associated with the enclosing existing-track analysis."""

    problem_type: CatalogProblemType
    relative_paths: tuple[str, ...]
    diagnostic_message: str


@dataclass(frozen=True, slots=True)
class ExistingTrackAnalysis:
    """Original row, provisional row, and the observations behind the proposal."""

    original: StoredTrack
    proposed: StoredTrack
    exact_observation: RecordingObservation | None = None
    relocation_candidates: tuple[RecordingObservation, ...] = ()
    problems: tuple[ProvisionalProblem, ...] = ()

    @property
    def outcome(self) -> ExistingTrackOutcome:
        if self.proposed.relative_path != self.original.relative_path:
            return ExistingTrackOutcome.RELOCATED
        if self.proposed != self.original:
            return ExistingTrackOutcome.UPDATED
        return ExistingTrackOutcome.UNCHANGED


@dataclass(frozen=True, slots=True)
class FoundationalAnalysis:
    """Provisional relationships and the inventory left for ownership analysis."""

    existing_tracks: tuple[ExistingTrackAnalysis, ...]
    reserved_observations: tuple[RecordingObservation, ...]
    unmatched_observations: tuple[RecordingObservation, ...]


_METADATA_CODES = frozenset(
    {CatalogProblemCode.METADATA_MISSING, CatalogProblemCode.METADATA_UNREADABLE}
)
_ABSENT_DIAGNOSTIC = CatalogProblem(
    CatalogProblemCode.FILE_MISSING,
    "recording path was absent from the physical inventory",
)


def analyze_catalog_foundations(
    snapshot: DiscoverySnapshot,
    *,
    on_progress: Callable[[AnalysisStage], None] | None = None,
    is_cancelled: Callable[[], bool] | None = None,
) -> FoundationalAnalysis:
    """Match existing records and reserve the observations related to them.

    Progress reports entry into each stage. A true cancellation check raises
    AnalysisCancelled without returning a partial result.
    """

    def check_cancelled() -> None:
        if is_cancelled is not None and is_cancelled():
            raise AnalysisCancelled("catalog Analysis was cancelled")

    check_cancelled()
    if on_progress is not None:
        on_progress(AnalysisStage.EXACT_PATHS)
    check_cancelled()
    tracks = sorted(snapshot.existing_tracks, key=lambda track: track.track_id)
    observations = sorted(
        snapshot.observations,
        key=lambda observation: reconciliation_path_sort_key(observation.relative_path),
    )
    by_path = {observation.relative_path: observation for observation in observations}
    if len(by_path) != len(observations):
        raise ValueError("Discovery snapshot contains duplicate observation paths")

    track_ids: set[int] = set()
    track_paths: set[str] = set()
    stored_fingerprints: set[str] = set()
    exact_matches: dict[str, RecordingObservation] = {}
    for track in tracks:
        check_cancelled()
        if track.track_id in track_ids or track.relative_path in track_paths:
            raise ValueError("Discovery snapshot contains duplicate track IDs or paths")
        track_ids.add(track.track_id)
        track_paths.add(track.relative_path)
        if track.fingerprint is not None:
            if track.fingerprint in stored_fingerprints:
                raise ValueError(
                    "Discovery snapshot contains duplicate stored fingerprints"
                )
            stored_fingerprints.add(track.fingerprint)
        if (observation := by_path.get(track.relative_path)) is not None:
            exact_matches[track.relative_path] = observation

    check_cancelled()
    if on_progress is not None:
        on_progress(AnalysisStage.RELOCATIONS)
    check_cancelled()
    by_fingerprint: dict[str, list[RecordingObservation]] = defaultdict(list)
    for observation in observations:
        check_cancelled()
        if (
            observation.relative_path not in exact_matches
            and observation.healthy
            and observation.fingerprint is not None
        ):
            by_fingerprint[observation.fingerprint].append(observation)

    existing: list[ExistingTrackAnalysis] = []
    reserved_paths = set(exact_matches)
    for track in tracks:
        check_cancelled()
        exact = exact_matches.get(track.relative_path)
        if exact is not None:
            existing.append(_analyze_exact_match(track, exact))
        else:
            candidates = (
                tuple(by_fingerprint.get(track.fingerprint, ()))
                if track.fingerprint is not None
                else ()
            )
            existing.append(_analyze_absent_track(track, candidates))
            reserved_paths.update(candidate.relative_path for candidate in candidates)

    reserved: list[RecordingObservation] = []
    unmatched: list[RecordingObservation] = []
    for observation in observations:
        check_cancelled()
        if observation.relative_path in reserved_paths:
            reserved.append(observation)
        else:
            unmatched.append(observation)
    check_cancelled()
    return FoundationalAnalysis(tuple(existing), tuple(reserved), tuple(unmatched))


def _with_healthy_observation(
    track: StoredTrack, observation: RecordingObservation
) -> StoredTrack:
    return replace(
        track,
        relative_path=observation.relative_path,
        artist=observation.artist,
        title=observation.title,
        duration_seconds=observation.duration_seconds,
        file_size_bytes=observation.file_size_bytes,
        fingerprint=observation.fingerprint,
        metadata_source=observation.metadata_source,
        metadata_status=observation.metadata_status,
        media_status=observation.media_status,
        problems=observation.problems,
    )


def _analyze_exact_match(
    track: StoredTrack, observation: RecordingObservation
) -> ExistingTrackAnalysis:
    if observation.healthy:
        return ExistingTrackAnalysis(
            track,
            _with_healthy_observation(track, observation),
            exact_observation=observation,
        )

    metadata_status = track.metadata_status
    if observation.metadata_status is MetadataStatus.NEEDS_REVIEW:
        metadata_status = MetadataStatus.NEEDS_REVIEW

    proposed = replace(
        track,
        metadata_status=metadata_status,
        media_status=observation.media_status,
        problems=observation.problems,
    )
    return ExistingTrackAnalysis(
        track,
        proposed,
        exact_observation=observation,
        problems=_inspection_problems(observation),
    )


def _inspection_problems(
    observation: RecordingObservation,
) -> tuple[ProvisionalProblem, ...]:
    paths = (observation.relative_path,)
    if observation.media_status is MediaStatus.MISSING:
        details = _inspection_diagnostic(observation, metadata=False)
        return (
            ProvisionalProblem(
                CatalogProblemType.MISSING_RECORDING,
                paths,
                f"recording disappeared after enumeration ({details})",
            ),
        )

    problems: list[ProvisionalProblem] = []
    if observation.media_status is not MediaStatus.VALID:
        problems.append(
            ProvisionalProblem(
                CatalogProblemType.INVALID_MEDIA,
                paths,
                _inspection_diagnostic(observation, metadata=False),
            )
        )
    if observation.metadata_status is MetadataStatus.NEEDS_REVIEW and (
        observation.media_status is MediaStatus.VALID
        or not observation.metadata_unexamined
    ):
        problems.append(
            ProvisionalProblem(
                CatalogProblemType.INVALID_METADATA,
                paths,
                _inspection_diagnostic(observation, metadata=True),
            )
        )
    return tuple(problems)


def _inspection_diagnostic(observation: RecordingObservation, *, metadata: bool) -> str:
    messages = "; ".join(
        problem.message
        for problem in observation.problems
        if (problem.code in _METADATA_CODES) == metadata
    )
    if messages:
        return messages
    if metadata:
        return "inspection did not provide usable recording metadata"
    return f"recording inspection reported {observation.media_status.value} media"


def _analyze_absent_track(
    track: StoredTrack, candidates: tuple[RecordingObservation, ...]
) -> ExistingTrackAnalysis:
    if len(candidates) == 1:
        return ExistingTrackAnalysis(
            track,
            _with_healthy_observation(track, candidates[0]),
            relocation_candidates=candidates,
        )

    metadata_diagnostics = tuple(
        problem for problem in track.problems if problem.code in _METADATA_CODES
    )
    proposed = replace(
        track,
        media_status=MediaStatus.MISSING,
        problems=(*metadata_diagnostics, _ABSENT_DIAGNOSTIC),
    )
    if candidates:
        problem = ProvisionalProblem(
            CatalogProblemType.AMBIGUOUS_RELOCATION,
            tuple(candidate.relative_path for candidate in candidates),
            "multiple recordings match the fingerprint of the absent track",
        )
    else:
        problem = ProvisionalProblem(
            CatalogProblemType.MISSING_RECORDING,
            (track.relative_path,),
            _ABSENT_DIAGNOSTIC.message,
        )
    return ExistingTrackAnalysis(
        track, proposed, relocation_candidates=candidates, problems=(problem,)
    )


@dataclass(frozen=True, slots=True)
class _OwnershipConflict:
    fingerprint: str
    kind: str
    claimant_ids: tuple[int, ...]
    rejected_ids: tuple[int, ...]
    owner_id: int | None = None

    def members(self) -> tuple[int, ...]:
        if self.owner_id is None:
            return self.claimant_ids
        return (*self.claimant_ids, self.owner_id)


@dataclass(slots=True)
class _ConflictComponent:
    track_ids: tuple[int, ...]
    conflicts: tuple[_OwnershipConflict, ...]
    blocked_admissions: list[_BlockedAdmission]


@dataclass(frozen=True, slots=True)
class _BlockedAdmission:
    observation: RecordingObservation
    reason: str
    owner_id: int | None = None


def analyze_catalog(
    snapshot: DiscoverySnapshot,
    *,
    on_progress: Callable[[AnalysisStage], None] | None = None,
    is_cancelled: Callable[[], bool] | None = None,
) -> ReconciliationPlan:
    """Complete synchronous Analysis using only the Discovery snapshot."""

    def check_cancelled() -> None:
        if is_cancelled is not None and is_cancelled():
            raise AnalysisCancelled("catalog Analysis was cancelled")

    def start(stage: AnalysisStage) -> None:
        check_cancelled()
        if on_progress is not None:
            on_progress(stage)
        check_cancelled()

    foundations = analyze_catalog_foundations(
        snapshot, on_progress=on_progress, is_cancelled=is_cancelled
    )
    start(AnalysisStage.FINGERPRINT_OWNERSHIP)
    tracks = {item.original.track_id: item for item in foundations.existing_tracks}
    rejected, conflicts = _reject_conflicting_updates(tracks, check_cancelled)
    final: dict[int, StoredTrack] = {}
    owners: dict[str, int] = {}
    for track_id, match in tracks.items():
        check_cancelled()
        track = match.original if track_id in rejected else match.proposed
        final[track_id] = track
        if track.fingerprint is not None:
            if track.fingerprint in owners:
                raise RuntimeError("Analysis left incompatible established ownership")
            owners[track.fingerprint] = track_id

    components = _group_conflicts(conflicts, check_cancelled)
    component_by_track: dict[int, _ConflictComponent] = {}
    disputed: dict[str, _ConflictComponent] = {}
    for component in components:
        for track_id in component.track_ids:
            check_cancelled()
            component_by_track[track_id] = component
        for conflict in component.conflicts:
            check_cancelled()
            if (
                conflict.kind == "competing_claims"
                and conflict.fingerprint not in owners
            ):
                disputed[conflict.fingerprint] = component
    stale = {
        fingerprint: component_by_track[track_id]
        for fingerprint, track_id in owners.items()
        if track_id in rejected
    }

    start(AnalysisStage.ADMISSION)
    insertions, problems = _admit_recordings(
        foundations.unmatched_observations,
        tracks,
        final,
        owners,
        disputed,
        stale,
        check_cancelled,
    )

    start(AnalysisStage.FINAL_PLAN)
    for track_id, match in tracks.items():
        check_cancelled()
        for fact in match.problems:
            if (
                fact.problem_type is CatalogProblemType.MISSING_RECORDING
                and track_id in component_by_track
            ):
                continue
            problems.append(
                _planned_problem(
                    fact,
                    _track_facts(match, final[track_id], check_cancelled),
                    track_ids=(track_id,),
                    extra_paths=(match.original.relative_path,),
                )
            )
    for component in components:
        check_cancelled()
        problems.append(_conflict_problem(component, tracks, final, check_cancelled))

    originals = tuple(item.original for item in foundations.existing_tracks)
    updates: list[StoredTrack] = []
    relocated = 0
    for original in originals:
        check_cancelled()
        intended = final[original.track_id]
        if intended != original:
            updates.append(intended)
            relocated += intended.relative_path != original.relative_path
    counts = Counter(problem.problem_type for problem in problems)
    plan = ReconciliationPlan(
        original_tracks=originals,
        updates=tuple(updates),
        insertions=tuple(
            sorted(
                insertions,
                key=lambda item: reconciliation_path_sort_key(item.relative_path),
            )
        ),
        problems=tuple(
            sorted(
                problems,
                key=lambda problem: (
                    problem.problem_type.value,
                    problem.track_ids,
                    tuple(map(reconciliation_path_sort_key, problem.relative_paths)),
                ),
            )
        ),
        summary=ReconciliationSummary(
            unchanged=len(originals) - len(updates),
            updated=len(updates) - relocated,
            relocated=relocated,
            newly_cataloged=len(insertions),
            final_total=len(originals) + len(insertions),
            physical_recordings_examined=len(snapshot.observations),
            outstanding_problems=len(problems),
            problems_by_type=tuple((kind, counts[kind]) for kind in CatalogProblemType),
        ),
    )
    _validate_plan(plan, foundations, disputed.keys() | stale.keys(), check_cancelled)
    check_cancelled()
    return plan


def _reject_conflicting_updates(
    tracks: dict[int, ExistingTrackAnalysis], check_cancelled: Callable[[], None]
) -> tuple[set[int], list[_OwnershipConflict]]:
    continuing: dict[str, int] = {}
    acquisitions: dict[str, list[int]] = defaultdict(list)
    for track_id, match in tracks.items():
        check_cancelled()
        fingerprint = match.proposed.fingerprint
        if fingerprint is not None:
            if fingerprint == match.original.fingerprint:
                continuing[fingerprint] = track_id
            else:
                acquisitions[fingerprint].append(track_id)

    rejected: set[int] = set()
    pending: deque[int] = deque()
    conflicts: list[_OwnershipConflict] = []
    for fingerprint, claimants in acquisitions.items():
        check_cancelled()
        owner_id = continuing.get(fingerprint)
        if owner_id is not None or len(claimants) > 1:
            for track_id in claimants:
                check_cancelled()
                rejected.add(track_id)
                pending.append(track_id)
            kind = "continuing_owner" if owner_id is not None else "competing_claims"
            claims = tuple(claimants)
            conflicts.append(
                _OwnershipConflict(fingerprint, kind, claims, claims, owner_id)
            )

    # Once direct rejections are fixed, each fingerprint has at most one
    # surviving acquisition. Every rejection restores at most one original
    # claim, and an original fingerprint can be restored only once.
    while pending:
        check_cancelled()
        owner_id = pending.popleft()
        fingerprint = tracks[owner_id].original.fingerprint
        if fingerprint is None or fingerprint not in acquisitions:
            continue
        claimants = acquisitions[fingerprint]
        dependent: list[int] = []
        for track_id in claimants:
            check_cancelled()
            if track_id not in rejected:
                rejected.add(track_id)
                pending.append(track_id)
                dependent.append(track_id)
        # Record the restored owner even if direct rejection already defeated
        # every acquisition. It now owns the same contested fingerprint.
        conflicts.append(
            _OwnershipConflict(
                fingerprint,
                "restored_owner",
                tuple(claimants),
                tuple(dependent),
                owner_id,
            )
        )
    return rejected, conflicts


def _group_conflicts(
    conflicts: list[_OwnershipConflict], check_cancelled: Callable[[], None]
) -> list[_ConflictComponent]:
    by_track: dict[int, list[int]] = defaultdict(list)
    for index, conflict in enumerate(conflicts):
        check_cancelled()
        for track_id in conflict.members():
            check_cancelled()
            by_track[track_id].append(index)

    components: list[_ConflictComponent] = []
    remaining = set(by_track)
    visited_conflicts: set[int] = set()
    for seed in sorted(by_track):
        check_cancelled()
        if seed not in remaining:
            continue
        pending = [seed]
        remaining.remove(seed)
        members: list[int] = []
        events: list[int] = []
        while pending:
            check_cancelled()
            track_id = pending.pop()
            members.append(track_id)
            for index in by_track[track_id]:
                check_cancelled()
                if index in visited_conflicts:
                    continue
                visited_conflicts.add(index)
                events.append(index)
                for neighbor in conflicts[index].members():
                    check_cancelled()
                    if neighbor in remaining:
                        remaining.remove(neighbor)
                        pending.append(neighbor)
        components.append(
            _ConflictComponent(
                tuple(sorted(members)),
                tuple(conflicts[index] for index in sorted(events)),
                [],
            )
        )
    return components


def _admit_recordings(
    unmatched: tuple[RecordingObservation, ...],
    tracks: dict[int, ExistingTrackAnalysis],
    final: dict[int, StoredTrack],
    owners: dict[str, int],
    disputed: dict[str, _ConflictComponent],
    stale: dict[str, _ConflictComponent],
    check_cancelled: Callable[[], None],
) -> tuple[list[RecordingObservation], list[PlannedCatalogProblem]]:
    insertions: list[RecordingObservation] = []
    problems: list[PlannedCatalogProblem] = []
    groups: dict[str, list[RecordingObservation]] = defaultdict(list)
    for observation in unmatched:
        check_cancelled()
        if observation.media_status is MediaStatus.MISSING:
            continue
        if not observation.healthy:
            for fact in _inspection_problems(observation):
                problems.append(
                    _planned_problem(
                        fact, {"observation": recording_facts(observation)}
                    )
                )
            continue
        fingerprint = observation.fingerprint
        if fingerprint is None:
            insertions.append(observation)
        elif (component := disputed.get(fingerprint)) is not None:
            component.blocked_admissions.append(
                _BlockedAdmission(observation, "disputed_unowned")
            )
        elif (component := stale.get(fingerprint)) is not None:
            component.blocked_admissions.append(
                _BlockedAdmission(
                    observation, "stale_retained_owner", owners[fingerprint]
                )
            )
        else:
            groups[fingerprint].append(observation)

    for fingerprint, observations in groups.items():
        check_cancelled()
        owner_id = owners.get(fingerprint)
        if owner_id is None:
            insertions.append(observations[0])
            if len(observations) == 1:
                continue
        problems.append(
            _duplicate_problem(
                fingerprint, observations, owner_id, tracks, final, check_cancelled
            )
        )
    return insertions, problems


def _track_facts(
    match: ExistingTrackAnalysis,
    final: StoredTrack,
    check_cancelled: Callable[[], None],
) -> JSONObject:
    candidates = []
    for candidate in match.relocation_candidates:
        check_cancelled()
        candidates.append(recording_facts(candidate))
    return {
        "original": recording_facts(match.original),
        "proposed": recording_facts(match.proposed),
        "final": recording_facts(final),
        "exact_observation": (
            recording_facts(match.exact_observation)
            if match.exact_observation is not None
            else None
        ),
        "relocation_candidates": candidates,
    }


def _planned_problem(
    fact: ProvisionalProblem,
    data: JSONObject,
    *,
    track_ids: tuple[int, ...] = (),
    insertion_paths: tuple[str, ...] = (),
    extra_paths: tuple[str, ...] = (),
) -> PlannedCatalogProblem:
    return PlannedCatalogProblem(
        problem_type=fact.problem_type,
        diagnostic_message=fact.diagnostic_message,
        track_ids=track_ids,
        insertion_paths=insertion_paths,
        relative_paths=tuple(
            sorted(
                set(fact.relative_paths) | set(extra_paths),
                key=reconciliation_path_sort_key,
            )
        ),
        resolution_data_json=json.dumps(
            data, allow_nan=False, sort_keys=True, separators=(",", ":")
        ),
    )


def _duplicate_problem(
    fingerprint: str,
    observations: list[RecordingObservation],
    owner_id: int | None,
    tracks: dict[int, ExistingTrackAnalysis],
    final: dict[int, StoredTrack],
    check_cancelled: Callable[[], None],
) -> PlannedCatalogProblem:
    retained: JSONObject
    if owner_id is None:
        representative = observations[0]
        redundant = observations[1:]
        path = representative.relative_path
        insertion_paths = (path,)
        track_ids = ()
        message = (
            "multiple healthy recordings share the selected new recording's fingerprint"
        )
        retained = {
            "insertion_path": path,
            "observation": recording_facts(representative),
        }
    else:
        match = tracks[owner_id]
        owner = final[owner_id]
        observation = match.exact_observation
        if owner.relative_path != match.original.relative_path:
            observation = match.relocation_candidates[0]
        if observation is None:
            raise RuntimeError(
                "an absent owner's eligible candidates escaped relocation reservation"
            )
        path = owner.relative_path
        redundant = observations
        insertion_paths = ()
        track_ids = (owner_id,)
        retained = {
            "track_id": owner_id,
            "track": _track_facts(match, owner, check_cancelled),
            "healthy_physical_match": observation.healthy
            and observation.fingerprint == fingerprint,
        }
        if retained["healthy_physical_match"]:
            message = "healthy recordings share the established recording's observed fingerprint"
        else:
            message = (
                "healthy recordings match the established track's stored fingerprint. "
                "The recording at its retained path could not be verified as a healthy match"
            )

    redundant_facts = []
    paths = [path]
    for observation in redundant:
        check_cancelled()
        paths.append(observation.relative_path)
        redundant_facts.append(recording_facts(observation))
    return _planned_problem(
        ProvisionalProblem(
            CatalogProblemType.DUPLICATE_RECORDING, tuple(paths), message
        ),
        {
            "fingerprint": fingerprint,
            "retained": retained,
            "redundant_observations": redundant_facts,
        },
        track_ids=track_ids,
        insertion_paths=insertion_paths,
    )


def _conflict_problem(
    component: _ConflictComponent,
    tracks: dict[int, ExistingTrackAnalysis],
    final: dict[int, StoredTrack],
    check_cancelled: Callable[[], None],
) -> PlannedCatalogProblem:
    paths: set[str] = set()
    track_facts = []
    healthy_corresponding_files = True
    missing_owner = False
    for track_id in component.track_ids:
        check_cancelled()
        match = tracks[track_id]
        intended = final[track_id]
        paths.update((match.original.relative_path, intended.relative_path))
        for candidate in match.relocation_candidates:
            check_cancelled()
            paths.add(candidate.relative_path)
        observation = match.exact_observation
        if intended.relative_path != match.original.relative_path:
            observation = match.relocation_candidates[0]
        missing_owner |= (
            observation is None or observation.media_status is MediaStatus.MISSING
        )
        healthy_corresponding_files &= observation is not None and observation.healthy
        track_facts.append(_track_facts(match, intended, check_cancelled))

    events = []
    for conflict in component.conflicts:
        check_cancelled()
        events.append(
            {
                "fingerprint": conflict.fingerprint,
                "kind": conflict.kind,
                "owner_track_id": conflict.owner_id,
                "claimant_track_ids": list(conflict.claimant_ids),
                "rejected_track_ids": list(conflict.rejected_ids),
            }
        )
    admission_reasons = set()
    blocked_facts = []
    for blocked in component.blocked_admissions:
        check_cancelled()
        paths.add(blocked.observation.relative_path)
        admission_reasons.add(blocked.reason)
        blocked_facts.append(
            {
                "reason": blocked.reason,
                "owner_track_id": blocked.owner_id,
                "observation": recording_facts(blocked.observation),
            }
        )

    message = "incompatible fingerprint claims caused established recording updates to be rejected"
    if missing_owner:
        message += ". A retained fingerprint owner is missing"
    if "disputed_unowned" in admission_reasons:
        message += ". Additional recordings carry a disputed fingerprint"
    if "stale_retained_owner" in admission_reasons:
        message += ". Retained stale catalog fingerprints prevent additional admissions"

    assistance_candidate = (
        len(component.track_ids) == 2
        and len(component.conflicts) == 1
        and healthy_corresponding_files
        and not component.blocked_admissions
    )
    return _planned_problem(
        ProvisionalProblem(
            CatalogProblemType.FINGERPRINT_CONFLICT, tuple(paths), message
        ),
        {
            "tracks": track_facts,
            "conflicts": events,
            "blocked_admissions": blocked_facts,
            "assistance_candidate": assistance_candidate,
        },
        track_ids=component.track_ids,
    )


def _validate_plan(
    plan: ReconciliationPlan,
    foundations: FoundationalAnalysis,
    blocked_fingerprints: set[str],
    check_cancelled: Callable[[], None],
) -> None:
    updates = {track.track_id: track for track in plan.updates}
    originals = {track.track_id: track for track in plan.original_tracks}
    if len(updates) != len(plan.updates) or not updates.keys() <= originals.keys():
        raise RuntimeError("Analysis produced invalid update references")

    reserved = {item.relative_path for item in foundations.reserved_observations}
    unmatched = {
        item.relative_path: item for item in foundations.unmatched_observations
    }
    insertion_paths: set[str] = set()
    for observation in plan.insertions:
        check_cancelled()
        if (
            not observation.healthy
            or observation.relative_path in reserved
            or unmatched.get(observation.relative_path) != observation
            or observation.fingerprint in blocked_fingerprints
        ):
            raise RuntimeError("Analysis admitted an ineligible recording")
        insertion_paths.add(observation.relative_path)

    paths: set[str] = set()
    fingerprints: set[str] = set()
    relocated = 0
    for original in plan.original_tracks:
        check_cancelled()
        update = updates.get(original.track_id)
        if update is not None:
            if update == original or update.created_at != original.created_at:
                raise RuntimeError(
                    "Analysis produced an invalid existing-record update"
                )
            relocated += update.relative_path != original.relative_path
    final = (updates.get(track.track_id, track) for track in plan.original_tracks)
    for record in chain(final, plan.insertions):
        check_cancelled()
        if record.relative_path in paths:
            raise RuntimeError("Analysis produced duplicate final paths")
        paths.add(record.relative_path)
        if record.fingerprint is not None:
            if record.fingerprint in fingerprints:
                raise RuntimeError("Analysis produced duplicate final fingerprints")
            fingerprints.add(record.fingerprint)

    known_paths = (
        reserved
        | unmatched.keys()
        | {track.relative_path for track in originals.values()}
    )
    counts: Counter[CatalogProblemType] = Counter()
    for problem in plan.problems:
        check_cancelled()
        counts[problem.problem_type] += 1
        if (
            not set(problem.track_ids) <= originals.keys()
            or not set(problem.insertion_paths) <= insertion_paths
            or not set(problem.insertion_paths) <= set(problem.relative_paths)
            or not set(problem.relative_paths) <= known_paths
        ):
            raise RuntimeError("Analysis produced an invalid problem reference")

    summary = plan.summary
    if (
        summary.unchanged + summary.updated + summary.relocated != len(originals)
        or summary.relocated != relocated
        or summary.updated + summary.relocated != len(updates)
        or summary.newly_cataloged != len(insertion_paths)
        or summary.final_total != len(paths)
        or summary.physical_recordings_examined != len(reserved) + len(unmatched)
        or summary.outstanding_problems != len(plan.problems)
        or dict(summary.problems_by_type)
        != {kind: counts[kind] for kind in CatalogProblemType}
    ):
        raise RuntimeError("Analysis produced inconsistent summary counts")
