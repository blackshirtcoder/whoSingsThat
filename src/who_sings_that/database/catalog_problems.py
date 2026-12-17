"""Persistence for current catalog problems and comprehensive maintenance state."""

import json
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from itertools import batched
from os import PathLike

from sqlalchemy import delete, func, insert, select, update
from sqlalchemy.orm import Session

from .catalog import _portable_relative_path
from .models import (
    CatalogMaintenanceStateRow,
    CatalogProblemPathRow,
    CatalogProblemRow,
    CatalogProblemTrackRow,
)
from .types import CatalogProblemType

type JSONValue = (
    str | int | float | bool | None | list[JSONValue] | dict[str, JSONValue]
)
type JSONObject = dict[str, JSONValue]

_MAINTENANCE_STATE_ID = 1


@dataclass(frozen=True, slots=True)
class NewCatalogProblem:
    """Problem facts before the database assigns an identity."""

    problem_type: CatalogProblemType
    diagnostic_message: str
    track_ids: frozenset[int] = frozenset()
    relative_paths: frozenset[str | PathLike[str]] = frozenset()
    resolution_data: JSONObject | None = None


@dataclass(frozen=True, slots=True)
class StoredCatalogProblem:
    """A detached problem and its complete unordered associations."""

    problem_id: int
    problem_type: CatalogProblemType
    diagnostic_message: str
    track_ids: frozenset[int]
    relative_paths: frozenset[str]
    resolution_data: JSONObject | None


@dataclass(frozen=True, slots=True)
class CatalogMaintenanceState:
    last_successful_reconciliation_at: datetime | None


def list_problems(session: Session) -> tuple[StoredCatalogProblem, ...]:
    """Return the complete collection ordered by problem identity."""
    return _read_problems(session, _problem_query())


def get_problem(session: Session, problem_id: int) -> StoredCatalogProblem | None:
    """Return the complete problem, or None if the identity is absent."""
    problems = _read_problems(
        session, _problem_query().where(CatalogProblemRow.problem_id == problem_id)
    )
    return problems[0] if problems else None


def find_problems_by_track(
    session: Session, track_id: int
) -> tuple[StoredCatalogProblem, ...]:
    """Return complete problems associated with the track, ordered by identity."""
    return find_problems_by_tracks(session, (track_id,))


def find_problems_by_tracks(
    session: Session, track_ids: Iterable[int],
) -> tuple[StoredCatalogProblem, ...]:
    """Return each associated problem once, including multi-record problems."""
    problems = {}
    for batch in batched(track_ids, 500):
        matching_ids = select(CatalogProblemTrackRow.problem_id).where(
            CatalogProblemTrackRow.track_id.in_(batch)
        )
        for problem in _read_problems(
            session, _problem_query().where(CatalogProblemRow.problem_id.in_(matching_ids))
        ):
            problems[problem.problem_id] = problem
    return tuple(problems[key] for key in sorted(problems))


def _problem_query():
    # One SELECT gives a consistent snapshot on SQLite, including in legacy
    # transaction mode. Independent aggregates avoid multiplying associations.
    track_ids = (
        select(func.json_group_array(CatalogProblemTrackRow.track_id))
        .where(CatalogProblemTrackRow.problem_id == CatalogProblemRow.problem_id)
        .scalar_subquery()
    )
    relative_paths = (
        select(func.json_group_array(CatalogProblemPathRow.relative_path))
        .where(CatalogProblemPathRow.problem_id == CatalogProblemRow.problem_id)
        .scalar_subquery()
    )
    return select(
        CatalogProblemRow.problem_id,
        CatalogProblemRow.problem_type,
        CatalogProblemRow.diagnostic_message,
        track_ids,
        relative_paths,
        CatalogProblemRow.resolution_data_json,
    ).order_by(CatalogProblemRow.problem_id)


def _read_problems(session: Session, statement) -> tuple[StoredCatalogProblem, ...]:
    return tuple(
        StoredCatalogProblem(
            problem_id,
            CatalogProblemType(kind),
            message,
            frozenset(json.loads(track_ids)),
            frozenset(json.loads(paths)),
            _decode_resolution_data(data),
        )
        for problem_id, kind, message, track_ids, paths, data in session.execute(
            statement
        )
    )


def add_problem(session: Session, problem: NewCatalogProblem) -> StoredCatalogProblem:
    """Insert a problem and its associations in the caller's transaction."""
    (stored,) = _insert_problems(session, (_prepare_problem(problem),))
    return stored


def update_problem_details(session: Session, problem: StoredCatalogProblem) -> None:
    """Update diagnostics and paths while preserving identity and track links."""
    paths = frozenset(_portable_relative_path(path) for path in problem.relative_paths)
    session.execute(
        update(CatalogProblemRow)
        .where(CatalogProblemRow.problem_id == problem.problem_id)
        .values(
            diagnostic_message=problem.diagnostic_message,
            resolution_data_json=_encode_resolution_data(problem.resolution_data),
        )
    )
    session.execute(
        delete(CatalogProblemPathRow).where(
            CatalogProblemPathRow.problem_id == problem.problem_id
        )
    )
    if paths:
        session.execute(
            insert(CatalogProblemPathRow),
            [
                {"problem_id": problem.problem_id, "relative_path": path}
                for path in paths
            ],
        )


def replace_problems(
    session: Session, problems: Iterable[NewCatalogProblem]
) -> tuple[StoredCatalogProblem, ...]:
    """Replace the collection in the caller's transaction, allocating fresh IDs.

    The caller must roll back the enclosing transaction if any write fails.
    """
    prepared = tuple(_prepare_problem(problem) for problem in problems)
    session.execute(delete(CatalogProblemRow))
    return _insert_problems(session, prepared)


def delete_problems(session: Session, problem_ids: Iterable[int]) -> None:
    """Delete specified problems and their associations, ignoring absent IDs."""
    for batch in batched(dict.fromkeys(problem_ids), 500):
        session.execute(
            delete(CatalogProblemRow).where(CatalogProblemRow.problem_id.in_(batch))
        )


def get_maintenance_state(session: Session) -> CatalogMaintenanceState:
    """Read the designated maintenance state row."""
    timestamp = session.execute(
        select(CatalogMaintenanceStateRow.last_successful_reconciliation_at).where(
            CatalogMaintenanceStateRow.id == _MAINTENANCE_STATE_ID
        )
    ).scalar_one()
    return CatalogMaintenanceState(timestamp)


def set_last_successful_reconciliation_at(
    session: Session, completed_at: datetime
) -> None:
    """Record a completion time using the caller's transaction and UTC storage."""
    if not isinstance(completed_at, datetime) or completed_at.utcoffset() is None:
        raise ValueError("completed_at must be a timezone-aware datetime")
    session.execute(
        update(CatalogMaintenanceStateRow)
        .where(CatalogMaintenanceStateRow.id == _MAINTENANCE_STATE_ID)
        .values(last_successful_reconciliation_at=completed_at)
        .returning(CatalogMaintenanceStateRow.id)
    ).scalar_one()


def _prepare_problem(
    problem: NewCatalogProblem,
) -> tuple[CatalogProblemRow, frozenset[int], frozenset[str]]:
    if not isinstance(problem.problem_type, CatalogProblemType):
        raise TypeError("problem_type must be a CatalogProblemType")
    message = problem.diagnostic_message
    if not isinstance(message, str) or not message or "\0" in message:
        raise ValueError("diagnostic_message must be nonempty text without NUL")
    track_ids = frozenset(problem.track_ids)
    if any(
        type(track_id) is not int or not 1 <= track_id < 2**63 for track_id in track_ids
    ):
        raise ValueError("track_ids must contain positive SQLite integer identities")
    paths = frozenset(_portable_relative_path(path) for path in problem.relative_paths)
    row = CatalogProblemRow(
        problem_type=problem.problem_type.value,
        diagnostic_message=message,
        resolution_data_json=_encode_resolution_data(problem.resolution_data),
    )
    return row, track_ids, paths


def _insert_problems(
    session: Session,
    prepared: tuple[tuple[CatalogProblemRow, frozenset[int], frozenset[str]], ...],
) -> tuple[StoredCatalogProblem, ...]:
    if not prepared:
        return ()
    problem_ids = session.scalars(
        insert(CatalogProblemRow).returning(
            CatalogProblemRow.problem_id, sort_by_parameter_order=True
        ),
        [
            {
                "problem_type": row.problem_type,
                "diagnostic_message": row.diagnostic_message,
                "resolution_data_json": row.resolution_data_json,
            }
            for row, _, _ in prepared
        ],
    ).all()
    problems = tuple(zip(problem_ids, prepared, strict=True))
    tracks = [
        {"problem_id": problem_id, "track_id": track_id}
        for problem_id, (_, track_ids, _) in problems
        for track_id in track_ids
    ]
    paths = [
        {"problem_id": problem_id, "relative_path": path}
        for problem_id, (_, _, paths) in problems
        for path in paths
    ]
    if tracks:
        session.execute(insert(CatalogProblemTrackRow), tracks)
    if paths:
        session.execute(insert(CatalogProblemPathRow), paths)
    return tuple(
        StoredCatalogProblem(
            problem_id,
            CatalogProblemType(row.problem_type),
            row.diagnostic_message,
            track_ids,
            paths,
            _decode_resolution_data(row.resolution_data_json),
        )
        for problem_id, (row, track_ids, paths) in problems
    )


def _encode_resolution_data(data: JSONObject | None) -> str | None:
    if data is None:
        return None
    if not isinstance(data, dict):
        raise TypeError("resolution_data must be a JSON object")
    try:
        encoded = json.dumps(
            data, allow_nan=False, sort_keys=True, separators=(",", ":")
        )
        _validate_json_keys(data)
    except (TypeError, ValueError, RecursionError) as error:
        raise ValueError("resolution_data must contain valid JSON values") from error
    return encoded


def _validate_json_keys(value: JSONValue) -> None:
    # The standard encoder also accepts some non-string keys and coerces them.
    if isinstance(value, dict):
        for key, child in value.items():
            if not isinstance(key, str):
                raise TypeError("JSON object keys must be strings")
            _validate_json_keys(child)
    elif isinstance(value, (list, tuple)):
        for child in value:
            _validate_json_keys(child)


def _decode_resolution_data(value: str | None) -> JSONObject | None:
    return None if value is None else json.loads(value)
