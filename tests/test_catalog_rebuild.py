"""Rebuild admission, cancellation, and atomic replacement through the admin API."""

import os
from shutil import copyfile
from sqlite3 import connect
from threading import Thread
from time import monotonic, sleep

import pytest
from admin_fixture import create_app
from fastapi.testclient import TestClient
from test_admin_api import PLAYLISTS, error, read
from test_catalog_metadata import write_test_mp3
from test_database_history import history_snapshot
from test_maintenance_operations import PausedWorker, cancel_path, command, status

from who_sings_that.application.maintenance import MaintenanceOperationController
from who_sings_that.catalog.reconciliation import ReconciliationPhase, reconcile_catalog
from who_sings_that.database import (
    create_playlist_with_composition,
    get_completed_game_history,
    list_tracks,
    save_completed_game_history,
)
from who_sings_that.database.initialize import initialize_database
from who_sings_that.web import ServerSettings
from who_sings_that.web import admin as admin_routes

REBUILD = "/api/admin/maintenance/rebuild"
CONFIRM = "/api/admin/maintenance/rebuild-confirmation"
ADMIN = "/api/admin"


@pytest.fixture
def prior(tmp_path):
    root = tmp_path / "music"
    root.mkdir()
    initialize_database(tmp_path / "catalog.sqlite3")
    app = create_app(
        ServerSettings(database_path=tmp_path / "catalog.sqlite3", music_root=root)
    )
    with TestClient(app) as client:
        write_test_mp3(root / "Zulu - Recording.mp3")
        (root / "Bad - Media.mp3").write_bytes(b"not an MP3")
        engine = app.state.database_engine
        reconcile_catalog(engine, root)
        (saved,) = list_tracks(engine)
        leaf = create_playlist_with_composition(
            engine, "Leaf", track_ids=[saved.track_id]
        )
        parent = create_playlist_with_composition(
            engine,
            "Parent",
            track_ids=[saved.track_id],
            child_playlist_ids=[leaf.playlist.playlist_id],
        )
        yield client, root, engine, saved, parent.playlist.playlist_id


def confirm(client):
    return read(client.get(CONFIRM))


def start(client, state=None):
    state = state or confirm(client)
    return client.post(REBUILD, json={"confirmed_fingerprint": state["fingerprint"]})


def wait_finished(client):
    until = monotonic() + 5
    while monotonic() < until:
        snapshot = status(client)
        if snapshot["state"] in {"succeeded", "canceled", "failed"}:
            return snapshot
        sleep(0.01)
    pytest.fail("Rebuild still running")


def contents(engine):
    with connect(engine.url.database) as connection:
        return tuple(connection.iterdump())


def pause_progress(monkeypatch, phase, discovery_stage=None):
    checkpoint = PausedWorker()
    publish = MaintenanceOperationController._publish_progress

    def paused(self, progress):
        publish(self, progress)
        if (
            progress.phase is phase
            and (
                discovery_stage is None
                or progress.detail.stage.value == discovery_stage
            )
            and not checkpoint.ready.is_set()
        ):
            checkpoint.pause()

    monkeypatch.setattr(MaintenanceOperationController, "_publish_progress", paused)
    return checkpoint


def test_confirmation_rejects_same_count_membership_change(prior):
    client, _, engine, _, playlist = prior
    confirmation = confirm(client)
    assert {k: confirmation[k] for k in ("songs", "playlists", "problems")} == {
        "songs": 1,
        "playlists": 2,
        "problems": 1,
    }
    before = contents(engine)
    exported = client.get(f"{PLAYLISTS}/export-all")
    assert exported.is_success and "Parent" in exported.text
    assert status(client)["state"] == "idle" and contents(engine) == before
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "DELETE FROM playlist_tracks WHERE playlist_id = ?", (playlist,)
        )
    assert (
        confirm(client) | {"fingerprint": confirmation["fingerprint"]} == confirmation
    )
    error(start(client, confirmation), 409, "stale_rebuild_confirmation")
    assert status(client)["state"] == "idle"


@pytest.mark.parametrize(
    ("phase", "stage"),
    [
        (ReconciliationPhase.DISCOVERY, "enumeration"),
        (ReconciliationPhase.DISCOVERY, "inspection"),
        (ReconciliationPhase.ANALYSIS, None),
    ],
)
def test_cancellation_preserves_entire_database(prior, monkeypatch, phase, stage):
    client, _, engine, _, _ = prior
    before = contents(engine)
    checkpoint = pause_progress(monkeypatch, phase, stage)
    operation = read(start(client), 202)["operation_id"]
    try:
        checkpoint.wait()
        assert read(client.post(cancel_path(operation)))["cancellation_pending"]
    finally:
        checkpoint.release.set()
    assert wait_finished(client)["state"] == "canceled"
    assert contents(engine) == before


def test_rebuild_reservation_and_obsolete_edits(prior, monkeypatch):
    client, _, _, track, playlist = prior
    original = read(client.get(f"{PLAYLISTS}/{playlist}"))
    edit = {
        "name": "Stale",
        "description": None,
        "direct_track_ids": [track.track_id],
        "direct_child_playlist_ids": original["direct_child_playlist_ids"],
        "expected_fingerprint": original["fingerprint"],
    }
    checkpoint = pause_progress(monkeypatch, ReconciliationPhase.DATABASE_UPDATE)
    config_path = f"{ADMIN}/playback-scoring"
    reviewed = confirm(client)
    operation = read(start(client, reviewed), 202)["operation_id"]
    try:
        checkpoint.wait()
        state = status(client)
        assert state["progress"]["phase"] == "database_update"
        assert state["operation_type"] == "rebuild"
        settings = read(client.get(config_path))
        configuration = settings["values"] | {
            "maximum_score_multiplier": "1.525", "playback_duration_seconds": "39",
        }
        assert read(client.put(config_path, json={
            "fingerprint": settings["fingerprint"], "values": configuration,
        })) == {"saved": True}
        error(client.post(cancel_path(operation)), 409, "maintenance_not_cancelable")
        error(start(client, reviewed), 409, "maintenance_active")
        error(client.post(f"{ADMIN}/maintenance/reconcile"), 409, "maintenance_active")
        error(
            client.put(f"{PLAYLISTS}/{playlist}", json=edit), 409, "maintenance_active"
        )
        error(
            client.post(
                PLAYLISTS,
                json={
                    "name": "New",
                    "direct_track_ids": [],
                    "direct_child_playlist_ids": [],
                },
            ),
            409,
            "maintenance_active",
        )
        error(
            client.post(
                f"{PLAYLISTS}/{playlist}/delete",
                json={
                    "confirmed_fingerprint": "previous",
                },
            ),
            409,
            "maintenance_active",
        )
        error(
            client.post(
                f"{PLAYLISTS}/import",
                files={
                    "file": (
                        "list.json",
                        b'{"format":"wst-playlists","version":1,"playlists":[{"name":"Test","description":"","includes":[],"songs":[]}]}',
                    ),
                    "options": (
                        None,
                        '{"token":"' + "0" * 64 + '","unsaved_changes":false}',
                    ),
                },
            ),
            409,
            "maintenance_active",
        )
        error(
            client.post(
                f"{ADMIN}/catalog-mutations",
                json={
                    "selection": {"operation": "delete", "track_ids": [track.track_id]},
                    "token": "0" * 64,
                },
            ),
            409,
            "maintenance_active",
        )
        for path in (
            f"{ADMIN}/catalog",
            f"{ADMIN}/catalog/{track.track_id}/details",
            f"{ADMIN}/catalog/{track.track_id}/media",
            PLAYLISTS,
            f"{PLAYLISTS}/export-all",
        ):
            assert client.get(path).is_success, path
        with client.websocket_connect("/ws") as socket:
            assert command(socket, "establish_identity")["ok"]
            assert command(socket, "create_game", display_name="Player")["error"][
                "code"
            ] == ("catalog_maintenance_active")
    finally:
        checkpoint.release.set()
    assert wait_finished(client)["state"] == "succeeded"
    assert read(client.get(config_path))["values"] == configuration
    error(
        client.put(f"{PLAYLISTS}/{playlist}", json=edit),
        404,
        "playlist_save_destination_not_found",
    )
    assert client.get(f"{ADMIN}/catalog/{track.track_id}/media").status_code == 404
    with client.websocket_connect("/ws") as socket:
        assert command(socket, "establish_identity")["ok"]
        assert command(socket, "create_game", display_name="Player")["ok"]
        error(start(client), 409, "game_exists")


def test_rebuild_cannot_overtake_admitted_playlist_write(prior, monkeypatch):
    client, _, _, _, _ = prior
    reviewed = confirm(client)
    checkpoint = PausedWorker()
    create = admin_routes.create_playlist_with_composition

    def delayed(*args, **kwargs):
        checkpoint.pause()
        return create(*args, **kwargs)

    monkeypatch.setattr(admin_routes, "create_playlist_with_composition", delayed)
    responses = []
    request = Thread(
        target=lambda: responses.append(
            client.post(
                PLAYLISTS,
                json={
                    "name": "Concurrent",
                    "direct_track_ids": [],
                    "direct_child_playlist_ids": [],
                },
            )
        )
    )
    request.start()
    try:
        checkpoint.wait()
        error(start(client, reviewed), 409, "playlist_write_active")
    finally:
        checkpoint.release.set()
        request.join(10)
    assert not request.is_alive()
    assert responses[0].status_code == 201
    error(start(client, reviewed), 409, "stale_rebuild_confirmation")


@pytest.mark.parametrize("failure", ["discovery", "transaction", "concurrent_edit"])
def test_failure_leaves_full_database_consistent(prior, monkeypatch, failure):
    client, root, engine, _, playlist = prior
    checkpoint = None
    if failure == "discovery":
        root.rename(root.with_name("offline"))
    elif failure == "transaction":
        with engine.begin() as connection:
            connection.exec_driver_sql("""
                CREATE TRIGGER fail_rebuild BEFORE UPDATE ON catalog_maintenance_state
                BEGIN SELECT RAISE(ABORT, 'fixture abort after destructive writes'); END
            """)
    else:
        checkpoint = pause_progress(monkeypatch, ReconciliationPhase.ANALYSIS)
    before = contents(engine)
    read(start(client), 202)
    if checkpoint:
        try:
            checkpoint.wait()
            with engine.begin() as connection:
                connection.exec_driver_sql(
                    "UPDATE playlists SET description = 'Changed' WHERE playlist_id = ?",
                    (playlist,),
                )
            before = contents(engine)
        finally:
            checkpoint.release.set()
    result = wait_finished(client)
    assert result["state"] == "failed" and result["last_successful_rebuild_id"] is None
    diagnostic = {
        "discovery": "could not resolve music root",
        "transaction": "Database update error",
        "concurrent_edit": "changed during rebuild",
    }
    assert diagnostic[failure] in result["failure"]
    assert contents(engine) == before


@pytest.mark.skipif(os.name != "posix", reason="requires byte-oriented filenames")
@pytest.mark.parametrize("rebuild", [False, True], ids=["reconcile", "rebuild"])
def test_unrepresentable_filename_aborts_before_database_update(prior, monkeypatch, rebuild):
    client, root, engine, original, _ = prior
    history = history_snapshot()
    save_completed_game_history(engine, history)
    write_test_mp3(root / "Another - Valid.mp3")
    raw_name = os.fsencode(root) + b"/Artist - Broken\xff.mp3"
    with open(raw_name, "wb") as file:
        file.write((root / original.relative_path).read_bytes())
    before = contents(engine)

    phases = []
    publish = MaintenanceOperationController._publish_progress

    def record_phase(self, progress):
        phases.append(progress.phase)
        publish(self, progress)

    monkeypatch.setattr(
        MaintenanceOperationController, "_publish_progress", record_phase
    )

    def begin():
        return (
            start(client) if rebuild else client.post(f"{ADMIN}/maintenance/reconcile")
        )

    read(begin(), 202)
    result = wait_finished(client)
    assert result["state"] == "failed"
    assert "Artist - Broken\\udcff.mp3" in result["failure"]
    assert "UTF-8" in result["failure"] and "Rename" in result["failure"]
    assert result["progress"]["phase"] == "discovery"
    assert set(phases) == {ReconciliationPhase.DISCOVERY}
    # The dump includes settings, history, problem associations, and sequences.
    assert contents(engine) == before

    os.rename(raw_name, os.fsencode(root / "Artist - Renamed.mp3"))
    read(begin(), 202)
    assert wait_finished(client)["state"] == "succeeded"
    assert ReconciliationPhase.DATABASE_UPDATE in phases
    assert {track.relative_path for track in list_tracks(engine)} == {
        "Another - Valid.mp3",
        "Artist - Renamed.mp3",
        original.relative_path,
    }
    assert get_completed_game_history(engine, history.game_session_id) == history


def test_fresh_catalog_and_empty_directory(prior):
    client, root, engine, old, _ = prior
    (root / "Alpha").mkdir()
    copyfile(root / old.relative_path, root / "Alpha" / old.relative_path)
    # Same content is deliberately presented as valid media without usable tags or filename.
    write_test_mp3(root / "metadata.mp3")
    payload = bytearray((root / "metadata.mp3").read_bytes())
    payload[30] = 1
    (root / "metadata.mp3").write_bytes(payload)
    files = {p.relative_to(root): p.read_bytes() for p in root.rglob("*.mp3")}
    with engine.begin() as connection:
        # Simulate previously allocated IDs from already-deleted records.
        connection.exec_driver_sql(
            "UPDATE sqlite_sequence SET seq = 300 WHERE name = 'tracks'"
        )
    operation = read(start(client), 202)["operation_id"]
    result = wait_finished(client)
    assert result["state"] == "succeeded", result
    assert result["last_successful_rebuild_id"] == operation
    summary = result["result"]["summary"]
    assert summary["removed"] == {"songs": 1, "playlists": 2, "problems": 1}
    assert summary["physical_recordings_examined"] == 4
    assert summary["newly_cataloged"] == 1
    assert {key: count for key, count in summary["problems_by_type"] if count} == {
        "duplicate_recording": 1,
        "invalid_media": 1,
        "invalid_metadata": 1,
    }
    (new,) = list_tracks(engine)
    assert new.track_id > 300 and new.created_at > old.created_at
    assert new.relative_path == f"Alpha/{old.relative_path}"
    problems = read(client.get(f"{ADMIN}/catalog-problems"))
    duplicate = next(
        p for p in problems["problems"] if p["problem_type"] == "duplicate_recording"
    )
    details = read(client.get(f"{ADMIN}/catalog-problems/{duplicate['problem_id']}"))
    assert details["track_ids"] == [str(new.track_id)]
    assert problems["last_successful_reconciliation_at"]
    assert {p.relative_to(root): p.read_bytes() for p in root.rglob("*.mp3")} == files
    with engine.connect() as connection:
        for table in ("playlists", "playlist_tracks", "playlist_inclusions"):
            assert (
                connection.exec_driver_sql(f"SELECT COUNT(*) FROM {table}").scalar_one()
                == 0
            )
        assert connection.exec_driver_sql("PRAGMA foreign_key_check").all() == []
    for path in root.rglob("*.mp3"):
        path.unlink()
    read(start(client), 202)
    empty = wait_finished(client)
    assert empty["state"] == "succeeded"
    assert empty["result"]["summary"]["physical_recordings_examined"] == 0
    assert empty["result"]["summary"]["newly_cataloged"] == 0
    assert confirm(client)["songs"] == confirm(client)["problems"] == 0
    with engine.connect() as connection:
        assert (
            connection.exec_driver_sql(
                "SELECT seq FROM sqlite_sequence WHERE name = 'tracks'"
            ).scalar_one()
            == new.track_id
        )
