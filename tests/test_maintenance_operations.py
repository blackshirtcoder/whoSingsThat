"""Application-owned maintenance, exercised through HTTP, gameplay, and lifespan."""

import asyncio
from contextlib import nullcontext
from threading import Event, Thread, current_thread
from time import monotonic, sleep
from uuid import uuid4

import pytest
from admin_fixture import create_app
from fastapi.testclient import TestClient
from httpx import ASGITransport, AsyncClient
from sqlalchemy import event
from test_admin_api import PLAYLISTS, create, error, read, save
from test_catalog_metadata import write_test_mp3

from who_sings_that.application import (
    CreateGameRequest,
    EndGameRequest,
    SelectPlaylistRequest,
    StartGameRequest,
    maintenance,
)
from who_sings_that.catalog import (
    reconciliation,
    recording_metadata,
    scan_music_library,
)
from who_sings_that.catalog.reconciliation import (
    AnalysisProgress,
    DatabaseUpdateProgress,
    DiscoveryProgress,
    ReconciliationCancelled,
    ReconciliationPhase,
    ReconciliationResult,
)
from who_sings_that.catalog.reconciliation_analysis import AnalysisStage
from who_sings_that.catalog.reconciliation_discovery import (
    EnumerationProgress,
    InspectionProgress,
)
from who_sings_that.catalog.reconciliation_plan import ReconciliationSummary
from who_sings_that.catalog.reconciliation_update import StaleReconciliationPlanError
from who_sings_that.database import (
    create_playlist_with_composition,
    import_tracks,
    list_tracks,
)
from who_sings_that.database.initialize import initialize_database
from who_sings_that.domain import GameState
from who_sings_that.web import ServerSettings

STATUS = "/api/admin/maintenance"
START = f"{STATUS}/reconcile"
RESULT = ReconciliationResult(ReconciliationSummary(1, 1, 0, 0, 2, 2, 1, ()), 0.25)
TIMEOUT = 10


class PausedWorker:
    def __init__(self):
        self.ready = Event()
        self.release = Event()
        self.thread = None

    def pause(self):
        self.thread = current_thread()
        self.ready.set()
        assert self.release.wait(TIMEOUT), "test did not release the worker"

    def wait(self):
        assert self.ready.wait(TIMEOUT), "operation did not reach the test checkpoint"

    def finish(self):
        self.wait()
        self.release.set()
        self.thread.join(TIMEOUT)
        assert not self.thread.is_alive()


def controlled_operation(checkpoint, *, pause_at="inspection", failure=None):
    def run(engine, root, *, on_progress, is_cancelled, require_music_volume):
        on_progress(DiscoveryProgress(EnumerationProgress("rock", 2)))
        if pause_at == "enumeration":
            checkpoint.pause()
            if is_cancelled(ReconciliationPhase.DISCOVERY):
                raise ReconciliationCancelled
        on_progress(DiscoveryProgress(InspectionProgress("rock", 4, 2, 1, 1)))
        if pause_at == "inspection":
            checkpoint.pause()
        if is_cancelled(ReconciliationPhase.DISCOVERY):
            raise ReconciliationCancelled
        on_progress(AnalysisProgress(AnalysisStage.FINAL_PLAN))
        if pause_at == "before_update":
            checkpoint.pause()
        if failure is not None:
            raise failure
        if is_cancelled(ReconciliationPhase.DATABASE_UPDATE):
            raise ReconciliationCancelled
        if pause_at == "after_gate":
            checkpoint.pause()
        on_progress(DatabaseUpdateProgress())
        return RESULT

    return run


@pytest.fixture
def app(tmp_path):
    root = tmp_path / "music"
    root.mkdir()
    initialize_database(tmp_path / "catalog.sqlite3")
    return create_app(
        ServerSettings(database_path=tmp_path / "catalog.sqlite3", music_root=root)
    )


@pytest.fixture
def client_and_worker(app, monkeypatch):
    pauses = []
    with TestClient(app) as client:

        def install(**options):
            checkpoint = PausedWorker()
            pauses.append(checkpoint)
            monkeypatch.setattr(
                maintenance,
                "reconcile_catalog",
                controlled_operation(checkpoint, **options),
            )
            return checkpoint

        try:
            yield client, install
        finally:
            for checkpoint in pauses:
                checkpoint.release.set()


@pytest.fixture
def maintenance_logs(caplog, monkeypatch):
    # The CLI Alembic configuration used by a migration test disables loggers
    # already imported by pytest. The application's migration path omits it.
    monkeypatch.setattr(maintenance.LOGGER, "disabled", False)
    return caplog


def start(client):
    return read(client.post(START), 202)["operation_id"]


def status(client):
    return read(client.get(STATUS))


def cancel_path(operation_id):
    return f"{STATUS}/{operation_id}/cancel"


def command(socket, operation, **payload):
    request_id = str(uuid4())
    socket.send_json(
        {"version": 1, "request_id": request_id, "type": operation, "payload": payload}
    )
    for _ in range(10):
        reply = socket.receive_json()
        if reply.get("request_id") == request_id:
            return reply
    raise AssertionError(f"No reply for {operation}")


def test_status_snapshot_retention_and_trusted_lan_http(client_and_worker):
    client, install = client_and_worker
    assert status(client) == {
        "state": "idle",
        "active": False,
        "catalog_mutations_allowed": True,
        "operation_id": None,
        "operation_type": None,
        "last_successful_rebuild_id": None,
        "progress": None,
        "cancellation_available": False,
        "cancellation_pending": False,
        "result": None,
        "failure": None,
    }
    error(client.post(cancel_path(uuid4())), 404, "maintenance_operation_not_found")
    error(client.post(cancel_path("invalid")), 422, "invalid_request")
    assert client.get("/api/maintenance").status_code == 404

    # Trusted-LAN administration requires no gameplay credentials. The caller
    # has already received a response while the worker is blocked.
    checkpoint = install()
    operation_id = start(client)
    checkpoint.wait()
    running = status(client)
    assert running == {
        "state": "running",
        "active": True,
        "catalog_mutations_allowed": False,
        "operation_id": operation_id,
        "operation_type": "reconcile",
        "last_successful_rebuild_id": None,
        "cancellation_available": True,
        "cancellation_pending": False,
        "result": None,
        "failure": None,
        "progress": {
            "phase": "discovery",
            "discovery_stage": "inspection",
            "analysis_stage": None,
            "relative_directory": "rock",
            "discovered": 4,
            "inspection_total": 4,
            "examined": 2,
            "healthy": 1,
            "unhealthy": 1,
            "fraction": 0.5,
            "metadata": None,
        },
    }
    error(client.post(START), 409, "maintenance_active")
    checkpoint.finish()
    completed = status(client)
    assert completed["state"] == "succeeded" and not completed["active"]
    assert completed["progress"]["phase"] == "database_update"
    assert completed["progress"]["fraction"] is None
    assert completed["result"]["elapsed_seconds"] == 0.25
    assert completed["result"]["summary"]["outstanding_problems"] == 1
    assert status(client) == completed
    error(client.post(cancel_path(operation_id)), 409, "maintenance_not_cancelable")

    second_worker = install()
    second = start(client)
    assert second != operation_id
    second_worker.wait()
    error(
        client.post(cancel_path(operation_id)), 404, "maintenance_operation_not_found"
    )
    assert status(client)["cancellation_available"]
    assert status(client)["result"] is None
    second_worker.finish()


@pytest.mark.parametrize(
    "pause_at", ["enumeration", "inspection", "before_update", "after_gate"]
)
def test_cancellation_boundary_and_reservation(client_and_worker, pause_at):
    client, install = client_and_worker
    checkpoint = install(pause_at=pause_at)
    operation = start(client)
    checkpoint.wait()
    cancel = cancel_path(operation)
    if pause_at == "after_gate":
        # The gate closes before the worker publishes Database Update.
        snapshot = status(client)
        assert snapshot["progress"]["phase"] == "analysis"
        assert not snapshot["cancellation_available"]
        error(client.post(cancel), 409, "maintenance_not_cancelable")
        checkpoint.finish()
        assert status(client)["state"] == "succeeded"
        assert status(client)["result"] is not None
    else:
        pending = read(client.post(cancel))
        assert pending["active"] and pending["state"] == "running"
        assert pending["cancellation_pending"] and not pending["cancellation_available"]
        if pause_at == "enumeration":
            progress = pending["progress"]
            assert progress["discovery_stage"] == "enumeration"
            assert (
                progress["discovered"] == 2 and progress["relative_directory"] == "rock"
            )
            assert progress["inspection_total"] is None and progress["fraction"] is None
        assert read(client.post(cancel)) == pending
        error(client.post(START), 409, "maintenance_active")
        checkpoint.finish()
        canceled = status(client)
        assert canceled["state"] == "canceled" and not canceled["active"]
        assert (
            not canceled["cancellation_available"]
            and not canceled["cancellation_pending"]
        )
        assert canceled["failure"] is None and canceled["result"] is None
        assert read(client.post(cancel)) == canceled


@pytest.mark.parametrize("stale", [True, False])
def test_failure_reporting_releases_reservation(
    client_and_worker, maintenance_logs, stale
):
    client, install = client_and_worker
    exc = StaleReconciliationPlanError if stale else OSError
    checkpoint = install(failure=exc("internal fixture detail"))
    operation = start(client)
    checkpoint.finish()
    failed = status(client)
    expected = "catalog changed" if stale else "See the server log"
    assert expected in failed["failure"]
    assert "internal fixture detail" not in str(failed)
    assert failed["state"] == "failed" and not failed["active"]
    assert failed["result"] is None
    assert "internal fixture detail" in maintenance_logs.text
    assert "Traceback" in maintenance_logs.text
    error(client.post(cancel_path(operation)), 409, "maintenance_not_cancelable")
    checkpoint = install()
    assert start(client) != operation
    checkpoint.finish()


def test_worker_startup_failure_releases_reservation(
    client_and_worker, monkeypatch, maintenance_logs
):
    client, install = client_and_worker

    class CannotStart(Thread):
        def start(self):
            raise RuntimeError("injected startup failure")

    with monkeypatch.context() as patch:
        patch.setattr(maintenance, "Thread", CannotStart)
        error(client.post(START), 503, "maintenance_start_failed")
    assert status(client)["state"] == "failed" and not status(client)["active"]
    assert "injected startup failure" not in status(client)["failure"]
    assert "injected startup failure" in maintenance_logs.text
    assert "Traceback" in maintenance_logs.text
    checkpoint = install()
    start(client)
    checkpoint.finish()


def test_game_creation_rejection_uses_existing_websocket_error(client_and_worker):
    client, install = client_and_worker
    checkpoint = install()
    start(client)
    checkpoint.wait()
    with client.websocket_connect("/ws") as socket:
        assert command(socket, "establish_identity")["ok"]
        reply = command(socket, "create_game", display_name="Player")
        assert not reply["ok"]
        assert reply["error"] == {
            "code": "catalog_maintenance_active",
            "message": "Catalog maintenance is in progress. Please try creating a game again shortly.",
        }
        checkpoint.finish()
        assert command(socket, "create_game", display_name="Player")["ok"]
        detail = error(client.post(START), 409, "game_exists")
        assert "close the game first" in detail["message"]


@pytest.mark.asyncio
async def test_maintenance_rejected_in_lobby_started_and_finished_game(app):
    async with (
        app.router.lifespan_context(app),
        AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client,
    ):
        root = app.state.settings.music_root
        path = root / "Artist - Song.mp3"
        write_test_mp3(path)
        path.write_bytes(path.read_bytes() * 350)
        engine = app.state.database_engine
        (track,) = import_tracks(engine, scan_music_library(root))
        playlist = create_playlist_with_composition(
            engine, "Songs", track_ids=[track.track_id]
        )
        playlist_id = playlist.playlist.playlist_id
        controller = app.state.game_controller
        game = await controller.submit_request(
            CreateGameRequest("host", "Host", "connection")
        )
        assert controller.game_engine.state is GameState.LOBBY
        error(await client.post(START), 409, "game_exists")
        await controller.submit_request(
            SelectPlaylistRequest(game.game_session_id, "host", playlist_id)
        )
        await controller.submit_request(StartGameRequest(game.game_session_id, "host"))
        assert controller.game_engine.state is GameState.ROUND_COMPLETE
        error(await client.post(START), 409, "game_exists")
        await controller.submit_request(EndGameRequest(game.game_session_id, "host"))
        assert controller.game_engine.state is GameState.FINISHED
        error(await client.post(START), 409, "game_exists")
        assert read(await client.get(STATUS))["state"] == "idle"


@pytest.mark.asyncio
async def test_competing_game_and_maintenance_admission(app, monkeypatch):
    checkpoint = PausedWorker()
    monkeypatch.setattr(
        maintenance, "reconcile_catalog", controlled_operation(checkpoint)
    )
    async with (
        app.router.lifespan_context(app),
        AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client,
    ):
        controller = app.state.game_controller
        gate = asyncio.Event()

        async def create_game():
            await gate.wait()
            return await controller.submit_request(
                CreateGameRequest("host", "Host", "connection")
            )

        async def reconcile():
            await gate.wait()
            return await client.post(START)

        try:
            game_task = asyncio.create_task(create_game())
            reconcile_task = asyncio.create_task(reconcile())
            gate.set()
            game_result, response = await asyncio.wait_for(
                asyncio.gather(game_task, reconcile_task, return_exceptions=True),
                TIMEOUT,
            )
            if response.status_code == 409:
                assert (
                    game_result is not None
                    and game_result is controller.game_engine.active_game
                )
                error(response, 409, "game_exists")
                assert not checkpoint.ready.is_set()
            else:
                assert isinstance(
                    game_result, maintenance.CatalogMaintenanceActiveError
                )
                read(response, 202)
                assert controller.game_engine.state is GameState.NO_GAME
        finally:
            checkpoint.release.set()


@pytest.mark.asyncio
@pytest.mark.parametrize("noncancelable", [False, True])
async def test_shutdown_waits_for_worker_before_disposal(
    app, monkeypatch, noncancelable
):
    checkpoint = PausedWorker()
    monkeypatch.setattr(
        maintenance,
        "reconcile_catalog",
        controlled_operation(
            checkpoint, pause_at="after_gate" if noncancelable else "inspection"
        ),
    )
    joining = asyncio.Event()
    disposed = []
    loop = asyncio.get_running_loop()

    class ObservedThread(Thread):
        def join(self, timeout=None):
            loop.call_soon_threadsafe(joining.set)
            return super().join(timeout)

    monkeypatch.setattr(maintenance, "Thread", ObservedThread)

    async def finish_worker_after_shutdown_starts():
        try:
            await asyncio.wait_for(joining.wait(), TIMEOUT)
            assert checkpoint.thread.is_alive()
            assert not disposed
            assert controller.status().cancellation_pending is not noncancelable
            response = await client.post(START)
            error(response, 503, "server_shutting_down")
        finally:
            checkpoint.release.set()

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        async with app.router.lifespan_context(app):
            controller = app.state.maintenance_controller
            event.listen(
                app.state.database_engine,
                "engine_disposed",
                lambda _: disposed.append(checkpoint.thread.is_alive()),
            )
            read(await client.post(START), 202)
            try:
                await asyncio.to_thread(checkpoint.wait)
            except BaseException:
                checkpoint.release.set()
                raise
            observer = asyncio.create_task(finish_worker_after_shutdown_starts())
        await observer
        assert disposed == [False]
        assert controller.status().state == (
            "succeeded" if noncancelable else "canceled"
        )

    async with app.router.lifespan_context(app):
        assert app.state.maintenance_controller.status().state == "idle"


def test_real_reconciliation_commits_with_playlist_editing_available(app, monkeypatch):
    checkpoint = PausedWorker()
    update = reconciliation.apply_reconciliation_plan

    def pause_before_update(engine, plan):
        checkpoint.pause()
        return update(engine, plan)

    monkeypatch.setattr(
        reconciliation, "apply_reconciliation_plan", pause_before_update
    )
    with TestClient(app) as client:
        try:
            root = app.state.settings.music_root
            write_test_mp3(root / "A - First.mp3")
            (existing,) = import_tracks(
                app.state.database_engine, scan_music_library(root)
            )
            (root / "B - Broken.mp3").write_bytes(b"invalid MP3")
            write_test_mp3(root / "C - New.mp3")
            operation = start(client)
            checkpoint.wait()
            assert status(client)["progress"]["phase"] == "database_update"
            error(
                client.post(cancel_path(operation)), 409, "maintenance_not_cancelable"
            )
            catalog = "/api/admin/catalog"
            (stored,) = read(client.get(catalog))["tracks"]
            assert stored["track_id"] == existing.track_id
            preview = client.get(f"{catalog}/{existing.track_id}/media")
            assert preview.status_code == 200
            assert preview.content == (root / "A - First.mp3").read_bytes()
            assert client.post(catalog, json={}).status_code == 405
            assert client.delete(f"{catalog}/{existing.track_id}").status_code == 404
            playlist = create(client, "Before commit", tracks=[existing.track_id])
            playlist_id = playlist["playlist"]["playlist_id"]
            response = save(
                client,
                f"{PLAYLISTS}/{playlist_id}",
                playlist,
                "Edited during maintenance",
                tracks=[existing.track_id],
            )
            assert read(response)["playlist"]["name"] == "Edited during maintenance"
            checkpoint.finish()
            completed = status(client)
            assert completed["state"] == "succeeded"
            assert completed["result"]["elapsed_seconds"] >= 0
            assert completed["result"]["summary"]["newly_cataloged"] == 1
            assert completed["result"]["summary"]["outstanding_problems"] == 1
            assert dict(completed["result"]["summary"]["problems_by_type"]) == {
                "missing_recording": 0,
                "duplicate_recording": 0,
                "ambiguous_relocation": 0,
                "fingerprint_conflict": 0,
                "invalid_media": 1,
                "invalid_metadata": 0,
            }
            assert [
                track.relative_path for track in list_tracks(app.state.database_engine)
            ] == ["A - First.mp3", "C - New.mp3"]
            saved = read(client.get(f"{PLAYLISTS}/{playlist_id}"))
            assert saved["playlist"]["name"] == "Edited during maintenance"
            assert saved["direct_track_ids"] == [existing.track_id]
        finally:
            checkpoint.release.set()


def test_cancel_enrichment_saves_active_lookup_and_resumes(app, tmp_path, monkeypatch):
    checkpoint = PausedWorker()
    calls = []

    def lookup(*, artist, title, collection):
        calls.append(collection)
        if len(calls) == 1:
            checkpoint.pause()
        return {"year": 1939, "sungLanguage": "zxx", "artistCountry": "US"}

    monkeypatch.setattr(recording_metadata, "open_lookup", lambda: nullcontext(lookup))
    root = tmp_path / "music"
    write_test_mp3(root / "BigBand & Jazz (mine)/A - One.mp3", artist="A", title="One")
    write_test_mp3(root / "Ragtime/B - Two.mp3", artist="B", title="Two")
    with TestClient(app) as client:
        operation = start(client)
        checkpoint.wait()
        try:
            snapshot = status(client)
            assert snapshot["progress"]["phase"] == "metadata"
            assert snapshot["cancellation_available"]
            assert read(client.post(cancel_path(operation)))["cancellation_pending"]
            error(client.post(START), 409, "maintenance_active")
        finally:
            checkpoint.finish()
        result = status(client)
        assert result["state"] == "succeeded"
        assert result["result"]["summary"]["newly_cataloged"] == 2
        stats = result["result"]["metadata"]
        assert stats["canceled"] and not stats["interrupted"]
        assert stats["processed"] == stats["updated"] == stats["incomplete"] == 1
        assert calls == ["bigBand"]
        start(client)
        deadline = monotonic() + TIMEOUT
        while (result := status(client))["active"]:
            assert monotonic() < deadline
            sleep(0.01)
        stats = result["result"]["metadata"]
        assert not stats["canceled"] and stats["incomplete"] == 0
        assert stats["total"] == stats["updated"] == 1
        assert calls == ["bigBand", "ragtime"]
