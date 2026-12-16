"""Apply a completed reconciliation plan in one SQLite write transaction."""

import logging
from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime

from sqlalchemy import Engine, bindparam
from sqlalchemy.orm import Session

from who_sings_that.database.catalog import (
    StoredTrack,
    _portable_relative_path,
    _track_problems_payload,
    read_stored_tracks,
)
from who_sings_that.database.catalog_problems import (
    NewCatalogProblem,
    replace_problems,
    set_last_successful_reconciliation_at,
)
from who_sings_that.database.models import CatalogProblemRow, PlaylistRow, TrackRow
from who_sings_that.database.types import CatalogProblemType

from .rebuild_state import read_rebuild_state
from .reconciliation_discovery import RecordingObservation
from .reconciliation_plan import (
    PlannedCatalogProblem,
    RebuildRemovals,
    ReconciliationPlan,
    ReconciliationSummary,
)

_LOG = logging.getLogger(__name__)
_tracks = TrackRow.__table__
_update_track = _tracks.update().where(_tracks.c.track_id == bindparam("target_id"))


class StaleReconciliationPlanError(RuntimeError):
    """The stored catalog no longer matches the plan's original preconditions."""


def apply_reconciliation_plan(
    engine: Engine, plan: ReconciliationPlan
) -> ReconciliationSummary:
    """Execute the plan without cancellation and return its summary after commit."""
    return _apply_plan(engine, plan, None)


def apply_rebuild_plan(
    engine: Engine, plan: ReconciliationPlan, confirmed_fingerprint: str
) -> ReconciliationSummary:
    """Replace the explicitly reviewed database state with a fresh catalog."""
    return _apply_plan(engine, plan, confirmed_fingerprint)


def _apply_plan(
    engine: Engine, plan: ReconciliationPlan, rebuild_fingerprint: str | None
) -> ReconciliationSummary:
    connection = engine.connect()
    session = Session(bind=connection, join_transaction_mode="rollback_only")
    try:
        # SQLAlchemy autobegins its root transaction here. With the project's
        # pysqlite configuration this first statement starts SQLite's transaction.
        connection.exec_driver_sql("BEGIN IMMEDIATE")
        removed = None
        if rebuild_fingerprint is not None:
            removed = _remove_previous_catalog(session, rebuild_fingerprint)
        _apply(session, plan)
        session.close()
        connection.commit()
    except BaseException as error:
        # Cleanup must preserve the original failure. Discard the connection if
        # rollback itself fails so it cannot carry a live transaction back to the pool.
        try:
            connection.rollback()
        except BaseException as rollback_error:  # noqa: BLE001
            error.add_note(f"Reconciliation rollback failed: {rollback_error!r}")
            _cleanup_after_failure(error, connection.invalidate, "invalidation")
        _cleanup_after_failure(error, session.close, "session close")
        _cleanup_after_failure(error, connection.close, "connection close")
        raise
    else:
        try:
            connection.close()
        except Exception:  # noqa: BLE001
            _LOG.exception(
                "Could not close the connection after reconciliation committed"
            )
        return (
            plan.summary if removed is None else replace(plan.summary, removed=removed)
        )


def _remove_previous_catalog(session: Session, fingerprint: str) -> RebuildRemovals:
    current = read_rebuild_state(session)
    if current.fingerprint != fingerprint:
        raise StaleReconciliationPlanError(
            "The catalog, playlists, or Catalog Problems changed during rebuild."
        )
    # Foreign-key cascades remove playlist and problem relationships.
    session.execute(PlaylistRow.__table__.delete())
    session.execute(CatalogProblemRow.__table__.delete())
    session.execute(_tracks.delete())
    return RebuildRemovals(current.songs, current.playlists, current.problems)


def _cleanup_after_failure(
    original: BaseException, cleanup: Callable[[], None], action: str
) -> None:
    try:
        cleanup()
    except BaseException as error:  # noqa: BLE001
        original.add_note(f"Reconciliation {action} failed: {error!r}")


def _apply(session: Session, plan: ReconciliationPlan) -> None:
    original = {track.track_id: track for track in plan.original_tracks}
    current = {track.track_id: track for track in read_stored_tracks(session)}
    if current != original:
        raise StaleReconciliationPlanError(
            "stored catalog differs from the reconciliation plan's original catalog"
        )

    releases = [
        {"target_id": track.track_id}
        for track in plan.updates
        if original[track.track_id].fingerprint is not None
        and original[track.track_id].fingerprint != track.fingerprint
    ]
    if releases:
        session.execute(_update_track.values(fingerprint=None), releases)
    if plan.updates:
        session.execute(
            _update_track,
            [
                {"target_id": track.track_id, **_mutable_track_values(track)}
                for track in plan.updates
            ],
        )

    inserted_ids = {}
    if plan.insertions:
        created_at = datetime.now(UTC)
        inserted_ids = {
            relative_path: track_id
            for relative_path, track_id in session.execute(
                _tracks.insert().returning(
                    _tracks.c.relative_path,
                    _tracks.c.track_id,
                    sort_by_parameter_order=True,
                ),
                [
                    {"created_at": created_at, **_mutable_track_values(record)}
                    for record in plan.insertions
                ],
            )
        }

    replace_problems(
        session, (_resolve_problem(problem, inserted_ids) for problem in plan.problems)
    )
    set_last_successful_reconciliation_at(session, datetime.now(UTC))


def _mutable_track_values(record: StoredTrack | RecordingObservation) -> dict:
    path = record.relative_path
    if _portable_relative_path(path) != path or "\0" in path:
        raise ValueError(f"invalid reconciliation relative path: {path!r}")
    return {
        "relative_path": path,
        "artist": record.artist,
        "title": record.title,
        "duration_seconds": record.duration_seconds,
        "file_size_bytes": record.file_size_bytes,
        "fingerprint": record.fingerprint,
        "metadata_source": record.metadata_source.value,
        "metadata_status": record.metadata_status.value,
        "media_status": record.media_status.value,
        "problems": _track_problems_payload(record.problems),
    }


def _resolve_problem(
    problem: PlannedCatalogProblem, inserted_ids: dict[str, int]
) -> NewCatalogProblem:
    track_ids = set(problem.track_ids)
    for path in problem.insertion_paths:
        try:
            track_ids.add(inserted_ids[path])
        except KeyError as error:
            raise ValueError(f"unresolved planned insertion path: {path!r}") from error

    facts = problem.resolution_data
    if problem.problem_type is CatalogProblemType.DUPLICATE_RECORDING:
        retained = facts.get("retained")
        if isinstance(retained, dict) and "insertion_path" in retained:
            path = retained["insertion_path"]
            if not isinstance(path, str) or problem.insertion_paths != (path,):
                raise ValueError("inconsistent duplicate problem insertion reference")
            retained["track_id"] = inserted_ids[path]
        elif problem.insertion_paths:
            raise ValueError("missing duplicate problem retained insertion reference")

    return NewCatalogProblem(
        problem_type=problem.problem_type,
        diagnostic_message=problem.diagnostic_message,
        track_ids=frozenset(track_ids),
        relative_paths=frozenset(problem.relative_paths),
        resolution_data=facts,
    )
