import os
import sqlite3
from contextlib import closing
from dataclasses import replace
from unittest.mock import Mock

import pytest
import test_reconciliation_discovery
from sqlalchemy import event
from test_catalog_metadata import write_test_mp3
from test_reconciliation_update import (
    COMPLETED,
    CREATED,
    dump_database,
    maintenance,
    problems,
    seed_prior_maintenance,
    seed_unrelated,
)

from who_sings_that.catalog import MediaStatus, reconciliation, reconciliation_update
from who_sings_that.catalog.models import MetadataStatus
from who_sings_that.catalog.reconciliation import (
    AnalysisProgress,
    DatabaseUpdateProgress,
    DiscoveryProgress,
    ReconciliationCancelled,
    ReconciliationPhase,
    reconcile_catalog,
)
from who_sings_that.catalog.reconciliation_analysis import (
    AnalysisCancelled,
    AnalysisStage,
)
from who_sings_that.catalog.reconciliation_discovery import (
    DiscoveryCancelled,
    DiscoveryError,
    EnumerationProgress,
    InspectionProgress,
)
from who_sings_that.catalog.reconciliation_update import StaleReconciliationPlanError
from who_sings_that.database import list_tracks
from who_sings_that.database.types import CatalogProblemType as Kind

migrated_library = test_reconciliation_discovery.library


def assert_integrity(engine):
    with closing(sqlite3.connect(engine.url.database)) as reader:
        assert reader.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        assert reader.execute("PRAGMA foreign_key_check").fetchall() == []


def test_initial_and_unchanged_collection_progress_and_result(
    migrated_library, monkeypatch
):
    engine, root = migrated_library
    write_test_mp3(root / "Rock/A - First.MP3")
    write_test_mp3(root / "Jazz/second.mp3", artist="B", title="Second")
    (root / "C - Broken.mp3").write_bytes(b"not an MP3")
    (root / "readme.txt").touch()
    assert maintenance(engine) is None

    # Observe the real update's result and both timer reads around the commit.
    committed = []

    def capture_update(engine, plan):
        summary = reconciliation_update.apply_reconciliation_plan(engine, plan)
        committed.append(summary)
        return summary

    def start_timing():
        assert maintenance(engine) is None
        assert list_tracks(engine) == ()
        return 100.0

    def finish_timing():
        assert maintenance(engine) == COMPLETED
        assert len(list_tracks(engine)) == 2
        return 103.25

    # Keep wall-clock assertions deterministic while using the real transaction.
    later = COMPLETED.replace(second=5)
    db_clock = Mock()
    db_clock.now.side_effect = [CREATED, COMPLETED, later]
    monkeypatch.setattr(reconciliation_update, "datetime", db_clock)
    monkeypatch.setattr(reconciliation, "apply_reconciliation_plan", capture_update)
    with monkeypatch.context() as patch:
        times = iter((start_timing, finish_timing))
        patch.setattr(reconciliation, "monotonic", lambda: next(times)())
        progress = []
        result = reconcile_catalog(engine, str(root), on_progress=progress.append)

    assert result.summary is committed[0]
    assert result.elapsed_seconds == 3.25
    summary = result.summary
    assert (summary.unchanged, summary.updated, summary.relocated) == (0, 0, 0)
    assert (summary.newly_cataloged, summary.final_total) == (2, 2)
    assert summary.physical_recordings_examined == 3
    assert summary.outstanding_problems == 1
    assert dict(summary.problems_by_type)[Kind.INVALID_MEDIA] == 1
    tracks = list_tracks(engine)
    assert [(track.artist, track.title) for track in tracks] == [
        ("B", "Second"),
        ("A", "First"),
    ]
    assert {track.created_at for track in tracks} == {CREATED}

    enumeration = [
        item.detail
        for item in progress
        if isinstance(item, DiscoveryProgress)
        and isinstance(item.detail, EnumerationProgress)
    ]
    assert enumeration[0] == EnumerationProgress(".", 0)
    assert enumeration[-1] == EnumerationProgress(".", 3, complete=True)
    assert {"Jazz", "Rock"} <= {item.relative_directory for item in enumeration}
    inspection = [
        InspectionProgress(".", 3, 0, 0, 0),
        InspectionProgress(".", 3, 1, 0, 1),
        InspectionProgress("Jazz", 3, 2, 1, 1),
        InspectionProgress("Rock", 3, 3, 2, 1),
    ]
    assert progress == [
        *(DiscoveryProgress(item) for item in enumeration + inspection),
        *(AnalysisProgress(stage) for stage in AnalysisStage),
        DatabaseUpdateProgress(),
    ]
    assert [item.fraction for item in progress if item.fraction is not None] == [
        0,
        1 / 3,
        2 / 3,
        1,
    ]

    (old_problem,) = problems(engine)
    again = reconcile_catalog(engine, root)
    assert again.summary == replace(summary, unchanged=2, newly_cataloged=0)
    assert again.elapsed_seconds >= 0
    assert list_tracks(engine) == tracks
    assert maintenance(engine) == later
    (new_problem,) = problems(engine)
    assert new_problem == replace(old_problem, problem_id=new_problem.problem_id)
    assert new_problem.problem_id > old_problem.problem_id
    assert_integrity(engine)


def test_relocation_missing_damage_metadata_change_and_recovery(migrated_library):
    engine, root = migrated_library
    movable = root / "Old/A - Moves.mp3"
    missing = root / "B - Missing.mp3"
    changeable = root / "changeable.mp3"
    write_test_mp3(movable, artist="A", title="Moves")
    write_test_mp3(missing)
    write_test_mp3(changeable, artist="C", title="Original")
    reconcile_catalog(engine, root)
    initial = {track.relative_path: track for track in list_tracks(engine)}
    moved_track = initial["Old/A - Moves.mp3"]
    seed_unrelated(engine, moved_track)
    old_problem = seed_prior_maintenance(engine, moved_track.track_id)
    before = dump_database(engine)

    (root / "New").mkdir()
    movable.rename(root / "New/A - Moves.mp3")
    missing.unlink()
    changeable.write_bytes(b"broken MPEG data")
    write_test_mp3(root / "untagged.mp3")
    changed = reconcile_catalog(engine, root).summary

    assert (changed.updated, changed.relocated, changed.final_total) == (2, 1, 3)
    assert changed.outstanding_problems == 4
    current = {track.relative_path: track for track in list_tracks(engine)}
    assert current["New/A - Moves.mp3"] == replace(
        moved_track, relative_path="New/A - Moves.mp3"
    )
    assert current[missing.name].media_status is MediaStatus.MISSING
    damaged = current[changeable.name]
    original = initial[changeable.name]
    assert (damaged.track_id, damaged.title, damaged.fingerprint) == (
        original.track_id,
        original.title,
        original.fingerprint,
    )
    assert damaged.media_status is MediaStatus.INVALID
    assert {
        (problem.problem_type, problem.relative_paths, problem.track_ids)
        for problem in problems(engine)
    } == {
        (
            Kind.MISSING_RECORDING,
            frozenset({missing.name}),
            frozenset({initial[missing.name].track_id}),
        ),
        (
            Kind.INVALID_MEDIA,
            frozenset({changeable.name}),
            frozenset({original.track_id}),
        ),
        (
            Kind.INVALID_METADATA,
            frozenset({changeable.name}),
            frozenset({original.track_id}),
        ),
        (Kind.INVALID_METADATA, frozenset({"untagged.mp3"}), frozenset()),
    }
    assert all(
        problem.problem_id > old_problem.problem_id for problem in problems(engine)
    )

    write_test_mp3(missing)
    write_test_mp3(changeable, artist="C", title="Updated")
    (root / "untagged.mp3").unlink()
    recovered = reconcile_catalog(engine, root).summary
    assert (recovered.unchanged, recovered.updated, recovered.outstanding_problems) == (
        1,
        2,
        0,
    )
    current = {track.relative_path: track for track in list_tracks(engine)}
    assert current[missing.name] == initial[missing.name]
    healthy = current[changeable.name]
    assert (healthy.track_id, healthy.created_at) == (
        original.track_id,
        original.created_at,
    )
    assert healthy.media_status is MediaStatus.VALID
    assert healthy.metadata_status is MetadataStatus.COMPLETE
    assert healthy.title == "Updated"
    assert healthy.fingerprint != original.fingerprint
    assert problems(engine) == ()
    after = dump_database(engine)
    assert after["catalog_problem_tracks"] == after["catalog_problem_paths"] == []
    for table, rows in before.items():
        if table not in {"tracks", "sqlite_sequence"} and not table.startswith(
            "catalog_"
        ):
            assert after[table] == rows
    assert_integrity(engine)


def test_deterministic_duplicate_admission_and_established_fingerprint_conflict(
    migrated_library,
):
    engine, root = migrated_library
    copy = root / "Zeta/D - Recording.mp3"
    winner = root / "Álbum/D - Recording.mp3"
    owner = root / "owner.mp3"
    claimant = root / "claimant.mp3"
    write_test_mp3(copy)
    write_test_mp3(winner)
    write_test_mp3(owner, artist="B", title="Owner")
    write_test_mp3(claimant, artist="A", title="Claimant")
    result = reconcile_catalog(engine, root)
    assert (result.summary.newly_cataloged, result.summary.outstanding_problems) == (
        3,
        1,
    )
    before = {track.relative_path: track for track in list_tracks(engine)}
    (duplicate,) = problems(engine)
    (winner_id,) = duplicate.track_ids
    assert winner_id == before["Álbum/D - Recording.mp3"].track_id
    assert "Zeta/D - Recording.mp3" not in before
    assert duplicate.problem_type is Kind.DUPLICATE_RECORDING
    assert duplicate.relative_paths == {
        "Álbum/D - Recording.mp3",
        "Zeta/D - Recording.mp3",
    }
    assert duplicate.resolution_data["retained"]["track_id"] == winner_id

    copy.unlink()
    claimant.write_bytes(owner.read_bytes())
    conflict = reconcile_catalog(engine, root).summary
    assert (conflict.unchanged, conflict.updated, conflict.outstanding_problems) == (
        3,
        0,
        1,
    )
    (problem,) = problems(engine)
    assert problem.problem_type is Kind.FINGERPRINT_CONFLICT
    assert problem.relative_paths == {claimant.name, owner.name}
    assert problem.track_ids == {
        before[claimant.name].track_id,
        before[owner.name].track_id,
    }
    assert {track.relative_path: track for track in list_tracks(engine)} == before
    assert_integrity(engine)


def test_empty_root_reconciles_but_missing_or_inaccessible_root_fails(
    migrated_library, monkeypatch
):
    engine, root = migrated_library
    file = root / "A - Recording.mp3"
    write_test_mp3(file)
    reconcile_catalog(engine, root)
    seed_prior_maintenance(engine)
    before = dump_database(engine)

    with pytest.raises(DiscoveryError) as missing:
        reconcile_catalog(engine, root / "missing")
    assert isinstance(missing.value.__cause__, FileNotFoundError)

    scandir = os.scandir

    def deny_root(path):
        if path == root:
            raise PermissionError("fixture root is inaccessible")
        return scandir(path)

    with monkeypatch.context() as patch:
        patch.setattr(os, "scandir", deny_root)
        with pytest.raises(
            DiscoveryError, match="fixture root is inaccessible"
        ) as error:
            reconcile_catalog(engine, root)
        assert isinstance(error.value.__cause__, PermissionError)
    assert dump_database(engine) == before

    file.unlink()
    progress = []
    empty = reconcile_catalog(engine, root, on_progress=progress.append).summary
    assert empty.physical_recordings_examined == 0
    assert (empty.updated, empty.final_total, empty.outstanding_problems) == (1, 1, 1)
    assert all(item.fraction is None for item in progress)
    (problem,) = problems(engine)
    assert problem.problem_type is Kind.MISSING_RECORDING
    assert list_tracks(engine)[0].media_status is MediaStatus.MISSING
    assert (
        dump_database(engine)["catalog_maintenance_state"]
        != before["catalog_maintenance_state"]
    )


@pytest.mark.parametrize(
    "point", ["enumeration", "inspection", "analysis", "final_gate"]
)
def test_cancellation_preserves_database_and_allows_fresh_reconciliation(
    migrated_library, point
):
    engine, root = migrated_library
    write_test_mp3(root / "A - Original.mp3")
    reconcile_catalog(engine, root)
    seed_prior_maintenance(engine)
    write_test_mp3(root / "B - New.mp3")
    before = dump_database(engine)
    requested = False
    progress = []
    checks = []

    def on_progress(item):
        nonlocal requested
        progress.append(item)
        match item:
            case DiscoveryProgress(EnumerationProgress(discovered=1)):
                requested |= point == "enumeration"
            case DiscoveryProgress(InspectionProgress(examined=1)):
                requested |= point == "inspection"
            case AnalysisProgress(AnalysisStage.ADMISSION):
                requested |= point == "analysis"

    def is_cancelled(phase):
        checks.append(phase)
        return requested or (
            point == "final_gate" and phase is ReconciliationPhase.DATABASE_UPDATE
        )

    with pytest.raises(ReconciliationCancelled) as cancelled:
        reconcile_catalog(
            engine, root, on_progress=on_progress, is_cancelled=is_cancelled
        )
    assert all(
        item.phase is not ReconciliationPhase.DATABASE_UPDATE for item in progress
    )
    if point == "final_gate":
        assert checks[-1] is ReconciliationPhase.DATABASE_UPDATE
        assert progress[-1] == AnalysisProgress(AnalysisStage.FINAL_PLAN)
        assert cancelled.value.__cause__ is None
    elif point == "analysis":
        assert checks[-1] is ReconciliationPhase.ANALYSIS
        assert isinstance(cancelled.value.__cause__, AnalysisCancelled)
    else:
        assert checks[-1] is ReconciliationPhase.DISCOVERY
        assert isinstance(cancelled.value.__cause__, DiscoveryCancelled)
    assert dump_database(engine) == before
    assert reconcile_catalog(engine, root).summary.newly_cataloged == 1
    assert len(list_tracks(engine)) == 2
    assert problems(engine) == ()


def test_cancellation_after_database_update_begins_cannot_interrupt_commit(
    migrated_library,
):
    engine, root = migrated_library
    write_test_mp3(root / "A - Recording.mp3")
    checks = []
    update_started = False
    requested = False

    def on_progress(item):
        nonlocal update_started
        if item.phase is ReconciliationPhase.DATABASE_UPDATE:
            assert checks[-1] is ReconciliationPhase.DATABASE_UPDATE
            update_started = True

    def is_cancelled(phase):
        checks.append(phase)
        assert not update_started
        return requested

    @event.listens_for(engine, "after_cursor_execute")
    def cancel_in_transaction(conn, cursor, statement, *rest):
        nonlocal requested
        if statement == "BEGIN IMMEDIATE":
            assert update_started
            requested = True

    result = reconcile_catalog(
        engine, root, on_progress=on_progress, is_cancelled=is_cancelled
    )
    assert requested
    assert checks.count(ReconciliationPhase.DATABASE_UPDATE) == 1
    assert result.summary.newly_cataloged == 1
    assert len(list_tracks(engine)) == 1
    assert maintenance(engine) is not None


def test_stale_plan_is_propagated_and_preserves_the_intervening_state(migrated_library):
    engine, root = migrated_library
    write_test_mp3(root / "A - Original.mp3")
    reconcile_catalog(engine, root)
    seed_prior_maintenance(engine)
    write_test_mp3(root / "B - New.mp3")
    intervening_state = None
    attempts = 0

    def edit_after_analysis(item):
        nonlocal intervening_state, attempts
        if item.phase is ReconciliationPhase.DATABASE_UPDATE:
            attempts += 1
            with closing(sqlite3.connect(engine.url.database)) as writer, writer:
                writer.execute("UPDATE tracks SET title = 'Intervening edit'")
            intervening_state = dump_database(engine)

    with pytest.raises(StaleReconciliationPlanError, match="original catalog"):
        reconcile_catalog(engine, root, on_progress=edit_after_analysis)
    assert attempts == 1
    assert dump_database(engine) == intervening_state
    fresh = reconcile_catalog(engine, root).summary
    assert (fresh.updated, fresh.newly_cataloged, fresh.outstanding_problems) == (
        1,
        1,
        0,
    )
    assert {track.title for track in list_tracks(engine)} == {"Original", "New"}
    assert_integrity(engine)
