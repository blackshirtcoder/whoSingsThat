"""Prepare targeted catalog confirmations and apply them transactionally."""

import json
from dataclasses import dataclass, replace
from hashlib import sha256
from itertools import batched
from pathlib import Path
from typing import Literal

from sqlalchemy import Engine, delete, insert, or_, select
from sqlalchemy.orm import Session

from who_sings_that.catalog.media_paths import resolve_music_path
from who_sings_that.catalog.models import MediaStatus
from who_sings_that.catalog.problem_resolution import (
    assisted_conflict,
    conflict_diagnostic,
    conflict_observation,
    healthy_conflict_observation,
    relocation_candidates,
)
from who_sings_that.catalog.reconciliation_discovery import (
    RecordingObservation,
    _observe_recording,
)
from who_sings_that.catalog.reconciliation_plan import recording_facts
from who_sings_that.catalog.reconciliation_update import _mutable_track_values
from who_sings_that.database.catalog import StoredTrack, _stored_track_from_row
from who_sings_that.database.catalog_problems import (
    NewCatalogProblem,
    StoredCatalogProblem,
    add_problem,
    delete_problems,
    find_problems_by_tracks,
    get_problem,
    update_problem_details,
)
from who_sings_that.database.models import PlaylistRow, PlaylistTrackRow, TrackRow
from who_sings_that.database.types import CatalogProblemType

type Operation = Literal["delete", "replace", "relocation", "conflict"]
type Membership = tuple[str, str, tuple[int, ...]]


class MutationError(ValueError):
    def __init__(self, message: str, code: str = "catalog_mutation_ineligible"):
        super().__init__(message)
        self.code = code


def _stale() -> MutationError:
    return MutationError(
        "The catalog records, affected playlist memberships, or problem details changed "
        "since this confirmation was prepared. Please review the operation again.",
        "catalog_confirmation_stale",
    )


def _physical_stale() -> MutationError:
    return MutationError(
        "The files or catalog ownership no longer match the recorded problem. "
        "Please reconcile the catalog again.",
        "catalog_resolution_stale",
    )


@dataclass(frozen=True, slots=True)
class Mutation:
    operation: Operation
    track_ids: tuple[int, ...] = ()
    replacement_id: int | None = None
    problem_id: int | None = None


@dataclass(frozen=True, slots=True)
class Confirmation:
    operation: Operation
    tracks: tuple[StoredTrack, ...]
    playlists: tuple[Membership, ...]
    problem: StoredCatalogProblem | None
    related_duplicates: tuple[StoredCatalogProblem, ...]
    overlapping_conflicts: tuple[StoredCatalogProblem, ...]
    tokens: dict[str, str]


@dataclass(frozen=True, slots=True)
class MutationResult:
    deleted_records: int = 0
    removed_memberships: int = 0
    affected_playlists: int = 0


def _memberships(
    session: Session, ids: tuple[int, ...]
) -> dict[str, tuple[str, list[int]]]:
    memberships = {}
    for batch in batched(ids, 500):
        rows = session.execute(
            select(PlaylistRow.playlist_id, PlaylistRow.name, PlaylistTrackRow.track_id)
            .join(PlaylistTrackRow)
            .where(PlaylistTrackRow.track_id.in_(batch))
        )
        for playlist_id, name, track_id in rows:
            memberships.setdefault(playlist_id, (name, []))[1].append(track_id)
    return memberships


def _problem_facts(problem: StoredCatalogProblem) -> tuple:
    return (
        problem.problem_id,
        problem.problem_type.value,
        problem.diagnostic_message,
        sorted(problem.track_ids),
        sorted(problem.relative_paths),
        problem.resolution_data,
    )


def _confirmation(
    session: Session,
    mutation: Mutation,
    *,
    choice: str | None = None,
) -> Confirmation:
    kind = mutation.operation
    problem = None
    replacement_id = mutation.replacement_id
    ids = tuple(dict.fromkeys(mutation.track_ids))
    if kind in ("relocation", "conflict"):
        problem = get_problem(session, mutation.problem_id)
        if problem is None:
            raise MutationError(
                "This catalog problem is no longer current. Refresh Catalog Problems."
            )
        eligible = (
            bool(relocation_candidates(problem))
            if kind == "relocation"
            else problem.problem_type is CatalogProblemType.FINGERPRINT_CONFLICT
            and assisted_conflict(problem)
        )
        if not eligible:
            raise MutationError("This problem is ineligible for assisted resolution.")
        ids = tuple(sorted(problem.track_ids))
    elif kind == "replace":
        if len(ids) != 1 or replacement_id in ids:
            raise MutationError("Select one original song and a different replacement.")
        if replacement_id is not None:
            ids += (replacement_id,)
    elif not ids:
        raise MutationError("Select at least one catalog song.")

    stored = {
        row.track_id: _stored_track_from_row(row)
        for batch in batched(ids, 500)
        for row in session.scalars(select(TrackRow).where(TrackRow.track_id.in_(batch)))
    }
    if len(stored) != len(ids):
        raise MutationError("A selected catalog record no longer exists.")
    tracks = tuple(stored[track_id] for track_id in ids)
    if replacement_id is not None and not tracks[1].is_catalog_eligible:
        raise MutationError("Select a healthy catalog song as the replacement.")
    memberships = _memberships(session, ids)
    playlists = tuple(
        (playlist_id, name, tuple(sorted(members)))
        for playlist_id, (name, members) in sorted(memberships.items())
        if kind != "replace" or ids[0] in members
    )
    if kind == "replace" and not playlists:
        raise MutationError("The original song has no direct playlist memberships.")

    related_duplicates = ()
    overlapping_conflicts = ()
    if kind == "conflict":
        fingerprint = problem.resolution_data["conflicts"][0]["fingerprint"]
        related_duplicates = tuple(
            item
            for item in find_problems_by_tracks(session, ids)
            if item.problem_type is CatalogProblemType.DUPLICATE_RECORDING
            and (item.resolution_data or {}).get("fingerprint") == fingerprint
        )
    elif kind == "relocation":
        overlapping_conflicts = tuple(
            item
            for item in find_problems_by_tracks(session, ids)
            if item.problem_type is CatalogProblemType.FINGERPRINT_CONFLICT
        )

    # Each choice covers only the records, memberships and problems it can affect.
    consequences = {
        "delete": {"apply": ids},
        "replace": {"apply": (), "delete": ids[:1]},
        "relocation": {"apply": ()},
        "conflict": {
            str(keep): tuple(item for item in ids if item != keep) for keep in ids
        },
    }[kind]
    base = (
        kind,
        [recording_facts(track) for track in tracks],
        playlists,
        _problem_facts(problem) if problem else None,
        list(map(_problem_facts, related_duplicates)),
    )
    if kind == "relocation":
        base += (list(map(_problem_facts, overlapping_conflicts)),)
    tokens = {}
    for key, removed in consequences.items():
        if choice is not None and key != choice:
            continue
        encoded = json.dumps(
            (
                base,
                key,
                [
                    _problem_facts(item)
                    for item in find_problems_by_tracks(session, removed)
                ],
            ),
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=True,
        )
        tokens[key] = sha256(encoded.encode()).hexdigest()
    return Confirmation(
        kind,
        tracks,
        playlists,
        problem,
        related_duplicates,
        overlapping_conflicts,
        tokens,
    )


def prepare_mutation(engine: Engine, mutation: Mutation) -> Confirmation:
    with Session(engine) as session, session.begin():
        session.connection().exec_driver_sql("BEGIN")
        return _confirmation(session, mutation)


def _confirmed(
    session: Session,
    mutation: Mutation,
    token: str,
    choice: str,
) -> Confirmation:
    try:
        current = _confirmation(session, mutation, choice=choice)
    except MutationError as error:
        raise _stale() from error
    if current.tokens.get(choice) != token:
        raise _stale()
    return current


def execute_mutation(
    engine: Engine,
    music_root: Path,
    mutation: Mutation,
    token: str,
    *,
    delete_original: bool = False,
    candidate_path: str | None = None,
    retained_id: int | None = None,
) -> MutationResult:
    kind = mutation.operation
    if kind == "replace" and mutation.replacement_id is None:
        raise MutationError("Select a replacement song.")
    choice = (
        str(retained_id)
        if kind == "conflict"
        else "delete"
        if delete_original
        else "apply"
    )
    observations = None
    if kind in ("relocation", "conflict"):
        with Session(engine) as session, session.begin():
            session.connection().exec_driver_sql("BEGIN")
            confirmation = _confirmed(session, mutation, token, choice)
        observations = _validate_media(
            music_root, confirmation, candidate_path, retained_id
        )

    with Session(engine) as session, session.begin():
        session.connection().exec_driver_sql("BEGIN IMMEDIATE")
        current = _confirmed(session, mutation, token, choice)
        if kind == "delete":
            ids = tuple(track.track_id for track in current.tracks)
            removed = _remove_records(session, ids)
            result = MutationResult(len(ids), removed, len(current.playlists))
        elif kind == "replace":
            original, replacement = current.tracks
            count = _transfer_memberships(
                session, current.playlists, original.track_id, replacement.track_id
            )
            if delete_original:
                _remove_records(session, (original.track_id,))
            result = MutationResult(int(delete_original), count, count)
        else:
            assert observations is not None
            result = _apply_resolution(session, current, *observations)
    return result


def _remove_records(session: Session, ids: tuple[int, ...]) -> int:
    delete_problems(
        session,
        (problem.problem_id for problem in find_problems_by_tracks(session, ids)),
    )
    removed = 0
    for batch in batched(ids, 500):
        removed += session.execute(
            delete(PlaylistTrackRow).where(PlaylistTrackRow.track_id.in_(batch))
        ).rowcount
        session.execute(delete(TrackRow).where(TrackRow.track_id.in_(batch)))
    return removed


def _transfer_memberships(
    session: Session,
    playlists: tuple[Membership, ...],
    original: int,
    replacement: int,
) -> int:
    affected = [
        (playlist_id, members)
        for playlist_id, _, members in playlists
        if original in members
    ]
    added = [
        {"playlist_id": playlist_id, "track_id": replacement}
        for playlist_id, members in affected
        if replacement not in members
    ]
    if added:
        session.execute(insert(PlaylistTrackRow), added)
    session.execute(
        delete(PlaylistTrackRow).where(PlaylistTrackRow.track_id == original)
    )
    return len(affected)


def _validate_media(
    music_root: Path,
    confirmation: Confirmation,
    candidate_path: str | None,
    retained_id: int | None,
) -> tuple[int, RecordingObservation, tuple[RecordingObservation, ...]]:
    problem = confirmation.problem
    assert problem is not None and problem.resolution_data is not None
    data = problem.resolution_data

    def observe(path: str) -> RecordingObservation:
        root = Path(music_root).resolve(strict=True)
        if Path(path).suffix.casefold() != ".mp3":
            raise _physical_stale()
        resolve_music_path(root, path, strict=False)
        return _observe_recording(root, Path(path), None)

    def validated(
        facts: dict, fingerprint: str, paths=problem.relative_paths
    ) -> RecordingObservation:
        path = facts["relative_path"]
        if path not in paths:
            raise _physical_stale()
        observation = observe(path)
        if (
            not observation.healthy
            or observation.fingerprint != fingerprint
            or recording_facts(observation) != facts
        ):
            raise _physical_stale()
        return observation

    try:
        if confirmation.operation == "relocation":
            (record,) = confirmation.tracks
            candidates = relocation_candidates(problem)
            if candidate_path not in {facts["relative_path"] for facts in candidates}:
                raise MutationError("Select an eligible relocation candidate.")
            if (
                recording_facts(record) != data["final"]
                or observe(record.relative_path).media_status is not MediaStatus.MISSING
            ):
                raise _physical_stale()
            observations = [
                validated(facts, record.fingerprint) for facts in candidates
            ]
            selected = next(
                item for item in observations if item.relative_path == candidate_path
            )
            return (
                record.track_id,
                selected,
                tuple(item for item in observations if item != selected),
            )

        tracks = {record.track_id: record for record in confirmation.tracks}
        if retained_id not in tracks:
            raise MutationError("Select one of the two catalog records to retain.")
        event = data["conflicts"][0]
        fingerprint = event["fingerprint"]
        records = {}
        for entry in data["tracks"]:
            final = entry["final"]
            track_id = final["track_id"]
            record = tracks[track_id]
            if (
                recording_facts(record) != final
                or entry["proposed"]["fingerprint"] != fingerprint
            ):
                raise _physical_stale()
            facts = conflict_observation(entry)
            original_path = entry["original"]["relative_path"]
            if (
                original_path != facts["relative_path"]
                and observe(original_path).media_status is not MediaStatus.MISSING
            ):
                raise _physical_stale()
            records[track_id] = validated(facts, fingerprint)
        owners = {
            record.track_id
            for record in tracks.values()
            if record.fingerprint == fingerprint
        }
        expected_owners = (
            {event["owner_track_id"]} if event["owner_track_id"] is not None else set()
        )
        if (
            owners != expected_owners
            or len({item.relative_path for item in records.values()}) != 2
        ):
            raise _physical_stale()
        selected = records.pop(retained_id)
        remaining = {item.relative_path: item for item in records.values()}
        for duplicate in confirmation.related_duplicates:
            for facts in duplicate.resolution_data.get("redundant_observations", []):
                copy = validated(facts, fingerprint, duplicate.relative_paths)
                if copy.relative_path != selected.relative_path:
                    remaining[copy.relative_path] = copy
        return retained_id, selected, tuple(remaining.values())
    except MutationError:
        raise
    except (OSError, ValueError) as error:
        raise _physical_stale() from error


def _apply_resolution(
    session: Session,
    current: Confirmation,
    retained_id: int,
    selected: RecordingObservation,
    redundant: tuple[RecordingObservation, ...],
) -> MutationResult:
    assert current.problem is not None
    tracks = {record.track_id: record for record in current.tracks}
    copies = (selected, *redundant)
    conflicts = session.scalars(
        select(TrackRow.track_id).where(
            TrackRow.track_id.not_in(tracks),
            or_(
                TrackRow.relative_path.in_([copy.relative_path for copy in copies]),
                TrackRow.fingerprint == selected.fingerprint,
            ),
        )
    ).first()
    if conflicts is not None:
        raise _physical_stale()

    delete_problems(
        session,
        (
            current.problem.problem_id,
            *(item.problem_id for item in current.related_duplicates),
        ),
    )
    result = MutationResult()
    if current.operation == "conflict":
        (removed,) = tracks.keys() - {retained_id}
        count = _transfer_memberships(session, current.playlists, removed, retained_id)
        _remove_records(session, (removed,))
        result = MutationResult(1, count, count)

    row = session.get(TrackRow, retained_id)
    for key, value in _mutable_track_values(selected).items():
        setattr(row, key, value)
    session.flush()
    final = _stored_track_from_row(row)
    for conflict in current.overlapping_conflicts:
        _refresh_relocated_conflict(session, conflict, final, selected)
    add_problem(
        session,
        NewCatalogProblem(
            problem_type=CatalogProblemType.DUPLICATE_RECORDING,
            diagnostic_message="Healthy recordings share the retained song's fingerprint.",
            track_ids=frozenset({retained_id}),
            relative_paths=frozenset(copy.relative_path for copy in copies),
            resolution_data={
                "fingerprint": selected.fingerprint,
                "retained": {
                    "track_id": retained_id,
                    "healthy_physical_match": True,
                    "track": {"final": recording_facts(final)},
                    "observation": recording_facts(selected),
                },
                "redundant_observations": [recording_facts(copy) for copy in redundant],
            },
        ),
    )
    return result


def _refresh_relocated_conflict(
    session: Session,
    conflict: StoredCatalogProblem,
    final: StoredTrack,
    selected: RecordingObservation,
) -> None:
    data = conflict.resolution_data or {}
    tracks = data.get("tracks", [])
    entry = next(
        (item for item in tracks if item["final"]["track_id"] == final.track_id), None
    )
    if entry is None:
        raise _physical_stale()

    # The continuing owner keeps its fingerprint. The rejected claims still
    # apply, but the owner now has one selected path and a healthy observation.
    record = recording_facts(final)
    entry.update(
        final=record,
        proposed=record,
        relocation_candidates=[recording_facts(selected)],
    )
    blocked = data["blocked_admissions"]
    observations = [conflict_observation(item) for item in tracks]
    data["assistance_candidate"] = (
        len(tracks) == 2
        and len(data["conflicts"]) == 1
        and all(map(healthy_conflict_observation, observations))
        and not blocked
    )
    missing = any(
        not item or item["media_status"] == "missing" for item in observations
    )
    paths = {
        fact["relative_path"]
        for item in tracks
        for fact in (item["original"], item["final"], *item["relocation_candidates"])
    }
    paths.update(item["observation"]["relative_path"] for item in blocked)
    update_problem_details(
        session,
        replace(
            conflict,
            diagnostic_message=conflict_diagnostic(
                missing, {item["reason"] for item in blocked}
            ),
            relative_paths=frozenset(paths),
            resolution_data=data,
        ),
    )
