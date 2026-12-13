"""Pure existing-record analysis of a complete reconciliation snapshot."""

from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass, replace
from enum import Enum

from who_sings_that.database.catalog import StoredTrack
from who_sings_that.database.types import CatalogProblemType

from .models import CatalogProblem, CatalogProblemCode, MediaStatus, MetadataStatus
from .reconciliation_discovery import (
    DiscoverySnapshot,
    RecordingObservation,
    reconciliation_path_sort_key,
)


class AnalysisCancelled(Exception):
    """The caller requested cancellation before Analysis completed."""


class AnalysisStage(Enum):
    EXACT_PATHS = "exact_paths"
    RELOCATIONS = "relocations"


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

    paths = (observation.relative_path,)
    problems: list[ProvisionalProblem] = []
    metadata_status = track.metadata_status
    if observation.media_status is not MediaStatus.VALID:
        problems.append(
            ProvisionalProblem(
                CatalogProblemType.INVALID_MEDIA,
                paths,
                _inspection_diagnostic(observation, metadata=False),
            )
        )
    if observation.metadata_status is MetadataStatus.NEEDS_REVIEW:
        metadata_status = MetadataStatus.NEEDS_REVIEW
        problems.append(
            ProvisionalProblem(
                CatalogProblemType.INVALID_METADATA,
                paths,
                _inspection_diagnostic(observation, metadata=True),
            )
        )

    proposed = replace(
        track,
        metadata_status=metadata_status,
        media_status=observation.media_status,
        problems=observation.problems,
    )
    return ExistingTrackAnalysis(
        track, proposed, exact_observation=observation, problems=tuple(problems)
    )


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
