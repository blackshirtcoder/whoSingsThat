import asyncio
import builtins
import io
import json
import os
import socket
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, contextmanager
from copy import deepcopy
from dataclasses import dataclass
from decimal import Decimal
from os import name as os_name
from pathlib import Path
from sqlite3 import connect as sqlite_connect
from threading import Event
from uuid import UUID, uuid4

import httpx
import pytest
import pytest_asyncio
import uvicorn
import websockets
from admin_fixture import create_app
from sqlalchemy import event
from websockets.asyncio.client import ClientConnection
from websockets.exceptions import ConnectionClosed

from who_sings_that.application import GameController
from who_sings_that.catalog import (
    MediaStatus,
    MetadataSource,
    MetadataStatus,
    TrackMetadata,
    media_paths,
    metadata,
)
from who_sings_that.database import (
    add_tracks_to_playlist,
    create_playlist,
    create_playlist_with_composition,
    delete_playlist,
    get_completed_game_history,
    get_playlist_tracks,
    import_tracks,
    list_completed_games,
    list_playlists,
    list_tracks,
)
from who_sings_that.database.initialize import initialize_database
from who_sings_that.domain import (
    DeckSkipReason,
    GameEndReason,
    GameState,
    HistoricalDeckOutcome,
    RoundVoidReason,
    ScoringChoice,
    calculate_points,
)
from who_sings_that.web import ServerSettings

_UNSOLICITED: dict[int, list[dict]] = {}


@dataclass(slots=True)
class RunningServer:
    app: object
    server: uvicorn.Server
    task: asyncio.Task[None]
    websocket_url: str
    http_url: str
    controllers: list[GameController]


class _FixtureServer(uvicorn.Server):
    def __init__(self, config: uvicorn.Config) -> None:
        super().__init__(config)
        self.startup_finished = asyncio.Event()

    async def startup(self, sockets: list[socket.socket] | None = None) -> None:
        try:
            await super().startup(sockets=sockets)
        except SystemExit as error:
            raise RuntimeError("WebSocket test server startup failed") from error
        self.startup_finished.set()


@pytest_asyncio.fixture
async def running_server(tmp_path: Path) -> AsyncIterator[RunningServer]:
    async with _run_server(tmp_path) as server:
        yield server


@asynccontextmanager
async def _run_server(tmp_path: Path) -> AsyncIterator[RunningServer]:
    music_root = tmp_path / "music"
    music_root.mkdir()
    initialize_database(tmp_path / "wst-test.sqlite3")
    settings = ServerSettings(
        database_path=tmp_path / "wst-test.sqlite3",
        music_root=music_root,
        max_websocket_message_bytes=4096,
    )
    controllers: list[GameController] = []

    def controller_factory(engine, configured):
        controller = GameController(
            engine,
            configured.music_root,
        )
        controllers.append(controller)
        return controller

    app = create_app(settings, controller_factory=controller_factory)
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        listener.bind(("127.0.0.1", 0))
        listener.listen()
        port = listener.getsockname()[1]
        server = _FixtureServer(
            uvicorn.Config(
                app,
                log_level="warning",
                lifespan="on",
                proxy_headers=False,
                # Keep the listener cap above the advertised application cap so
                # this suite also exercises the structured Phase A size rejection.
                ws_max_size=settings.max_websocket_message_bytes * 2,
            )
        )
        task = asyncio.create_task(server.serve(sockets=[listener]))
        # Wake setup on an early exit as well as after Uvicorn starts accepting.
        task.add_done_callback(lambda _: server.startup_finished.set())
        try:
            await server.startup_finished.wait()
            if not task.done():
                yield RunningServer(
                    app=app,
                    server=server,
                    task=task,
                    websocket_url=f"ws://127.0.0.1:{port}/ws",
                    http_url=f"http://127.0.0.1:{port}",
                    controllers=controllers,
                )
                return
        finally:
            server.should_exit = True
            await asyncio.wait_for(task, timeout=5)
            assert all(not controller.is_running for controller in controllers)
        raise RuntimeError("WebSocket test server exited before it was ready")


async def _connect(server: RunningServer) -> tuple[ClientConnection, dict]:
    websocket = await websockets.connect(server.websocket_url)
    _UNSOLICITED[id(websocket)] = []
    connected = json.loads(await websocket.recv())
    return websocket, connected


async def _command(
    websocket: ClientConnection,
    operation: str,
    payload: dict | None = None,
    *,
    request_id: str | None = None,
    version: int = 1,
) -> dict:
    correlation_id = request_id or uuid4().hex
    await websocket.send(
        json.dumps(
            {
                "version": version,
                "request_id": correlation_id,
                "type": operation,
                "payload": payload or {},
            }
        )
    )
    while True:
        message = json.loads(await websocket.recv())
        if (
            message.get("type") == "result"
            and message.get("request_id") == correlation_id
        ):
            return message
        _UNSOLICITED[id(websocket)].append(message)


async def _next_unsolicited(
    websocket: ClientConnection,
    *,
    message_type: str | None = None,
    timeout: float = 2.0,
) -> dict:
    queued = _UNSOLICITED[id(websocket)]
    while True:
        for index, message in enumerate(queued):
            if message_type is None or message.get("type") == message_type:
                return queued.pop(index)
        message = json.loads(await asyncio.wait_for(websocket.recv(), timeout))
        if message_type is None or message.get("type") == message_type:
            return message
        queued.append(message)


async def _next_state_after(
    websocket: ClientConnection,
    revision: int = 0,
    *,
    state: str | None = None,
    timeout: float = 2.0,
) -> dict:
    loop = asyncio.get_running_loop()
    deadline = loop.time() + timeout
    while True:
        remaining = deadline - loop.time()
        if remaining <= 0:
            raise AssertionError("authoritative state update did not arrive")
        message = await _next_unsolicited(websocket, timeout=remaining)
        if message.get("type") not in {"state_snapshot", "state_update"}:
            continue
        payload = message["payload"]
        if payload["revision"] <= revision:
            continue
        if state is not None and payload.get("state") != state:
            continue
        return message


async def _next_discovery_after(
    websocket: ClientConnection,
    revision: int = -1,
    *,
    state: str | None = None,
    timeout: float = 2.0,
) -> dict:
    loop = asyncio.get_running_loop()
    deadline = loop.time() + timeout
    while True:
        remaining = deadline - loop.time()
        if remaining <= 0:
            raise AssertionError("public game discovery did not arrive")
        message = await _next_unsolicited(
            websocket,
            message_type="game_discovery",
            timeout=remaining,
        )
        payload = message["payload"]
        if payload["revision"] <= revision:
            continue
        if state is not None and payload["state"] != state:
            continue
        return message


async def _identity(
    websocket: ClientConnection,
    browser_token: str | None = None,
) -> str:
    payload = {} if browser_token is None else {"browser_token": browser_token}
    response = await _command(websocket, "establish_identity", payload)
    assert response["ok"] is True
    return response["result"]["browser_token"]


async def _eventually(predicate, timeout: float = 2.0) -> None:
    loop = asyncio.get_running_loop()
    deadline = loop.time() + timeout
    while not predicate():
        if loop.time() >= deadline:
            raise AssertionError("condition did not become true before timeout")
        await asyncio.sleep(0.01)


@pytest.mark.asyncio
async def test_locked_idle_scoring_read_allows_other_requests_and_recovers(
    running_server: RunningServer,
) -> None:
    app = running_server.app
    engine = app.state.database_engine
    attempted = Event()
    failures = []

    def scoring_read(_connection, cursor, statement, _params, _context, _many):
        if "FROM scoring_configuration" in statement:
            cursor.execute("PRAGMA busy_timeout=1500")
            attempted.set()

    def record_failure(context):
        failures.append(context.original_exception)

    event.listen(engine, "before_cursor_execute", scoring_read)
    event.listen(engine, "handle_error", record_failure)
    host, _ = await _connect(running_server)
    async with host, httpx.AsyncClient(base_url=running_server.http_url) as http:
        with sqlite_connect(app.state.settings.database_path, timeout=0) as lock:
            lock.execute("BEGIN EXCLUSIVE")
            await _identity(host)
            await _eventually(attempted.is_set)
            assert (await http.get("/")).status_code == 200
            assert not failures, "unrelated HTTP work waited for the scoring read"
            idle = await _next_discovery_after(host, state="no_game", timeout=3)
            assert "scoring" not in idle["payload"]
            assert len(failures) == 1 and failures[0].sqlite_errorname == "SQLITE_BUSY"

        await _identity(host)
        recovered = await _next_discovery_after(host, state="no_game")
        assert recovered["payload"]["scoring"]["base_points"]["both"] == 60


@pytest.mark.asyncio
@pytest.mark.parametrize("close", ["cancel_game", "close_game"])
@pytest.mark.parametrize("valid_scoring", [True, False])
async def test_game_invalidation_precedes_current_idle_discovery(
    running_server: RunningServer, close: str, valid_scoring: bool,
) -> None:
    host, guest, _, _, game_id = await _create_two_player_game(running_server)
    observer, _ = await _connect(running_server)
    async with host, guest, observer:
        await _identity(observer)
        await _next_discovery_after(observer, state="lobby")
        if close == "close_game":
            assert (await _command(host, "end_game", {"game_session_id": game_id}))["ok"]
        engine = running_server.app.state.database_engine
        with engine.begin() as connection:
            connection.exec_driver_sql(
                "UPDATE scoring_configuration SET both_base_score = ?",
                ("73" if valid_scoring else "invalid",),
            )
        assert (await _command(host, close, {"game_session_id": game_id}))["ok"]

        for member in (host, guest):
            while True:
                message = await _next_unsolicited(member)
                payload = message.get("payload", {})
                if message["type"] == "game_discovery" and payload["state"] == "no_game":
                    # An initial revision-zero discovery can precede the first membership.
                    assert payload["revision"] == 0
                if message["type"] == "state_snapshot" and payload["active"] is False:
                    assert payload["game_session_id"] == game_id
                    closure_revision = payload["revision"]
                    break
            idle = await _next_discovery_after(member, state="no_game")
            assert idle["payload"]["revision"] == closure_revision
            if valid_scoring:
                assert idle["payload"]["scoring"]["base_points"]["both"] == 73
            else:
                assert "scoring" not in idle["payload"]
        assert (await _next_discovery_after(observer, state="no_game")) == idle


def _add_secret_playlist(
    server: RunningServer,
    *,
    include_second_track: bool = False,
    composite: bool = False,
    relative_path: str = "private/Secret Artist - Secret Title.mp3",
) -> str:
    engine = server.app.state.database_engine
    metadata = [
        TrackMetadata(
            relative_path=Path(relative_path),
            artist="Secret Artist",
            title="Secret Title",
            duration_seconds=120.0,
            file_size_bytes=10_000,
            metadata_source=MetadataSource.FILENAME,
            metadata_status=MetadataStatus.COMPLETE,
            media_status=MediaStatus.VALID,
        )
    ]
    if include_second_track:
        metadata.append(
            TrackMetadata(
                relative_path=Path("private/Later Artist - Later Title.mp3"),
                artist="Later Artist",
                title="Later Title",
                duration_seconds=120.0,
                file_size_bytes=10_000,
                metadata_source=MetadataSource.FILENAME,
                metadata_status=MetadataStatus.COMPLETE,
                media_status=MediaStatus.VALID,
            )
        )
    for track in metadata:
        path = server.app.state.settings.music_root / track.relative_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.touch(exist_ok=True)
    tracks = import_tracks(
        engine,
        metadata,
    )
    playlist = create_playlist(engine, "Secret Playlist")
    add_tracks_to_playlist(
        engine,
        playlist.playlist_id,
        [track.track_id for track in tracks],
    )
    if composite:
        return create_playlist_with_composition(
            engine, "Composite Playlist", child_playlist_ids=[playlist.playlist_id],
        ).playlist.playlist_id
    return playlist.playlist_id


async def _create_two_player_game(
    server: RunningServer,
) -> tuple[ClientConnection, ClientConnection, str, str, str]:
    songmaster, _ = await _connect(server)
    contestant, _ = await _connect(server)
    songmaster_token = await _identity(songmaster)
    contestant_token = await _identity(contestant)
    created = await _command(
        songmaster,
        "create_game",
        {"display_name": "Songmaster"},
    )
    game_id = created["result"]["game_session_id"]
    joined = await _command(
        contestant,
        "join_game",
        {"display_name": "Contestant"},
    )
    assert joined["ok"] is True
    return songmaster, contestant, songmaster_token, contestant_token, game_id


@pytest.mark.asyncio
async def test_server_fixture_waits_for_startup_after_event_loop_stall(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    loop = asyncio.get_running_loop()
    loop_time = loop.time
    start_controller = GameController.start

    async def start_after_stall(controller: GameController) -> None:
        # Model blocking lifespan startup crossing the old two-second poll deadline.
        monkeypatch.setattr(loop, "time", lambda: loop_time() + 2.1)
        await start_controller(controller)

    monkeypatch.setattr(GameController, "start", start_after_stall)
    async with _run_server(tmp_path) as server:
        assert server.server.started
        assert server.controllers[0].is_running
        async with websockets.connect(server.websocket_url) as client:
            connected = json.loads(await asyncio.wait_for(client.recv(), timeout=2))
            assert connected["type"] == "transport_connected"

    assert server.task.done()
    assert not server.controllers[0].is_running


@pytest.mark.asyncio
async def test_server_fixture_surfaces_startup_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    async def fail_start(_controller: GameController) -> None:
        raise RuntimeError("injected controller startup failure")

    monkeypatch.setattr(GameController, "start", fail_start)
    with pytest.raises(RuntimeError, match="WebSocket test server startup failed"):
        async with _run_server(tmp_path):
            pytest.fail("server fixture yielded after startup failed")
    assert "injected controller startup failure" in capsys.readouterr().err


@pytest.mark.asyncio
async def test_shared_browser_change_player_retires_old_name_and_reconnects_to_replacement(
    running_server: RunningServer,
) -> None:
    songmaster, shared, _, shared_token, game_id = await _create_two_player_game(
        running_server
    )
    unrelated, _ = await _connect(running_server)
    replacement: ClientConnection | None = None
    try:
        returning = await _command(
            shared,
            "evaluate_player_name",
            {"display_name": "cOnTeStAnT"},
        )
        assert returning["result"]["availability"] == "returning"
        assert returning["result"]["display_name"] == "Contestant"
        assert returning["result"]["message"] == (
            "Return as Contestant, keeping the existing score."
        )

        new_name = await _command(
            shared,
            "evaluate_player_name",
            {"display_name": "  Ｅve  "},
        )
        assert new_name["result"]["availability"] == "new"
        assert new_name["result"]["display_name"] == "Eve"
        assert new_name["result"]["message"] == (
            "Eve will join as a new player with zero points."
        )
        eve = await _command(shared, "change_player", {"display_name": "Eve"})
        assert eve["ok"] is True
        eve_public_id = eve["result"]["public_participant_id"]
        switch_revision = (
            running_server.app.state.game_controller.latest_projection.revision
        )
        eve_state = await _next_state_after(shared, revision=switch_revision - 1)
        observer_state = await _next_state_after(
            songmaster,
            revision=switch_revision - 1,
        )
        for state_message in (eve_state, observer_state):
            by_name = {
                participant["display_name"]: participant
                for participant in state_message["payload"]["participants"]
            }
            assert by_name["Contestant"]["connected"] is False
            assert by_name["Eve"]["connected"] is True

        await _identity(unrelated)
        unavailable = await _command(
            unrelated,
            "evaluate_player_name",
            {"display_name": "CONTESTANT"},
        )
        assert unavailable["result"]["availability"] == "unavailable"
        duplicate = await _command(
            unrelated,
            "join_game",
            {"display_name": "CONTESTANT"},
        )
        assert duplicate["error"]["code"] == "duplicate_player_name"

        retired = await _command(shared, "change_player", {"display_name": "contestant"})
        assert retired["error"]["code"] == "duplicate_player_name"

        replacement, _ = await _connect(running_server)
        await _identity(replacement, shared_token)
        automatic = await _command(replacement, "resume_player")
        assert automatic["ok"] is True
        assert automatic["result"]["display_name"] == "Eve"
        assert automatic["result"]["game_session_id"] == game_id
        assert automatic["result"]["public_participant_id"] == eve_public_id
    finally:
        await songmaster.close()
        await shared.close()
        await unrelated.close()
        if replacement is not None:
            await replacement.close()


async def _start_playing_round(
    server: RunningServer,
    songmaster: ClientConnection,
    *,
    extra_ready: ClientConnection | None = None,
    include_second_track: bool = False,
    composite: bool = False,
) -> tuple[str, list[dict]]:
    playlist_id = _add_secret_playlist(
        server,
        include_second_track=include_second_track,
        composite=composite,
    )
    assert (await _command(songmaster, "set_audio_preference", {"audio_enabled": True}))["ok"]
    responses = [
        await _command(songmaster, "select_playlist", {"playlist_id": playlist_id}),
        await _command(
            songmaster,
            "set_audio_capability",
            {"browser_audio_usable": True},
        ),
        await _command(songmaster, "start_game"),
        await _command(songmaster, "play_song"),
    ]
    preparation_id = responses[-1]["result"]["preparation_id"]
    responses.append(
        await _command(
            songmaster,
            "audio_preparation_ready",
            {"preparation_id": preparation_id},
        )
    )
    if extra_ready is not None:
        responses.append(
            await _command(
                extra_ready,
                "audio_preparation_ready",
                {"preparation_id": preparation_id},
            )
        )
    controller = server.app.state.game_controller
    await _eventually(lambda: controller.game_engine.state is GameState.PLAYING)
    active_round = controller.game_engine.active_game.active_round
    assert active_round is not None
    return str(active_round.round_id), responses


@pytest.mark.asyncio
async def test_lifespan_creates_one_started_controller_for_multiple_connections(
    running_server: RunningServer,
) -> None:
    assert len(running_server.controllers) == 1
    controller = running_server.controllers[0]
    assert controller.is_running

    first, _ = await _connect(running_server)
    second, _ = await _connect(running_server)
    try:
        assert running_server.app.state.game_controller is controller
        assert len(running_server.controllers) == 1
    finally:
        await first.close()
        await second.close()


@pytest.mark.asyncio
async def test_handshake_identity_and_protocol_rejections_keep_socket_usable(
    running_server: RunningServer,
) -> None:
    websocket, connected = await _connect(running_server)
    try:
        assert connected["type"] == "transport_connected"
        assert connected["result"]["connection_id"]
        assert connected["result"]["max_message_bytes"] == 4096

        unsupported = await _command(
            websocket,
            "establish_identity",
            request_id="unsupported",
            version=2,
        )
        assert unsupported == {
            "version": 1,
            "request_id": "unsupported",
            "type": "result",
            "ok": False,
            "error": {
                "code": "unsupported_protocol_version",
                "message": "Only protocol version 1 is supported.",
            },
        }

        await websocket.send("{")
        malformed = json.loads(await websocket.recv())
        assert malformed["error"]["code"] == "invalid_command"
        await websocket.send("[" * 1500 + "0" + "]" * 1500)
        too_deep = json.loads(await websocket.recv())
        assert too_deep["error"]["code"] == "invalid_command"
        await websocket.send(json.dumps({
            "version": 1,
            "request_id": "\ud800",
            "type": "establish_identity",
            "payload": {},
        }))
        invalid_id = json.loads(await websocket.recv())
        assert invalid_id["request_id"] is None
        assert invalid_id["error"]["code"] == "invalid_command"
        token = await _identity(websocket)
        assert len(token) >= 16

        impersonation = await _command(
            websocket,
            "create_game",
            {"display_name": "Alice", "connection_id": "client-chosen"},
            request_id="impersonation",
        )
        assert impersonation["request_id"] == "impersonation"
        assert impersonation["error"]["code"] == "invalid_command"
        created = await _command(
            websocket,
            "create_game",
            {"display_name": "Alice"},
        )
        assert created["ok"] is True
    finally:
        await websocket.close()


@pytest.mark.asyncio
async def test_authoritative_settings_protocol_permissions_warning_and_broadcast(
    running_server: RunningServer,
) -> None:
    songmaster, contestant, *_ = await _create_two_player_game(running_server)
    try:
        initial = await _next_state_after(contestant, state="lobby")
        for duration in (2**53, 2**63 - 1, 2**63, 10**310):
            unrepresentable = await _command(
                songmaster,
                "set_game_settings",
                {
                    "playback_offset_seconds": 0,
                    "playback_duration_seconds": duration,
                    "speed_bonus_plateau_percent": 10,
                },
            )
            assert unrepresentable["error"]["code"] == "invalid_command"
        unauthorized = await _command(
            contestant,
            "set_game_settings",
            {
                "playback_offset_seconds": 5,
                "playback_duration_seconds": 25,
                "speed_bonus_plateau_percent": 20,
            },
        )
        assert unauthorized["error"]["code"] == "not_songmaster"

        malformed = await _command(
            songmaster,
            "set_game_settings",
            {
                "playback_offset_seconds": 5,
                "playback_duration_seconds": "25",
                "speed_bonus_plateau_percent": 20,
            },
        )
        assert malformed["error"]["code"] == "invalid_command"

        changed = await _command(
            songmaster,
            "set_game_settings",
            {
                "playback_offset_seconds": 5,
                "playback_duration_seconds": 25,
                "speed_bonus_plateau_percent": 20.5,
            },
        )
        assert changed["result"]["applied"] is True
        state = await _next_state_after(
            contestant,
            initial["payload"]["revision"],
            state="lobby",
        )
        assert state["payload"]["settings"] == {
            "playback_offset_seconds": 5,
            "playback_duration_seconds": 25,
            "speed_bonus_plateau_percent": "20.5",
        }
        assert (
            "set_game_settings"
            not in state["payload"]["recipient"]["available_songmaster_operations"]
        )

        playlist_id = _add_secret_playlist(
            running_server,
            include_second_track=True,
        )
        assert (
            await _command(songmaster, "select_playlist", {"playlist_id": playlist_id})
        )["ok"]
        assert (await _command(songmaster, "start_game"))["ok"]
        started = await _next_state_after(
            contestant,
            state["payload"]["revision"],
            state="round_complete",
        )

        proposal = {
            "playback_offset_seconds": 300,
            "playback_duration_seconds": 121,
            "speed_bonus_plateau_percent": 20.5,
        }
        unconfirmed = await _command(songmaster, "set_game_settings", proposal)
        assert unconfirmed["result"]["applied"] is False
        assert unconfirmed["result"]["confirmations_required"] == [
            "long_offset", "majority_ineligible",
        ]
        assert unconfirmed["result"]["settings"] == started["payload"]["settings"]
        warning = await _command(
            songmaster,
            "set_game_settings",
            {**proposal, "confirmed_warnings": unconfirmed["result"]["confirmations_required"]},
        )
        assert warning["ok"] is True
        assert warning["result"]["applied"] is True
        warning_facts = warning["result"]["warning"]
        assert warning_facts["code"] == "duration_ineligible"
        assert warning_facts["remaining_song_count"] == 2
        assert warning_facts["ineligible_song_count"] == 2
        assert warning_facts["eligible_song_count"] == 0
        assert "confirmation_token" not in warning_facts
        assert "conditions" not in warning_facts
        serialized = json.dumps(warning)
        assert "Secret Artist" not in serialized
        assert "Secret Title" not in serialized
        assert "relative_path" not in serialized
        assert "track_id" not in serialized

        exhausted = await _next_state_after(
            contestant,
            started["payload"]["revision"],
            state="round_complete",
        )
        assert exhausted["payload"]["settings"]["playback_duration_seconds"] == 121
        assert exhausted["payload"]["settings"]["playback_offset_seconds"] == 300
        assert exhausted["payload"]["deck"]["exhausted"] is True
    finally:
        await songmaster.close()
        await contestant.close()


@pytest.mark.asyncio
async def test_playlist_selection_warning_is_informational_and_private_to_request(
    running_server: RunningServer,
) -> None:
    songmaster, contestant, *_ = await _create_two_player_game(running_server)
    try:
        initial = await _next_state_after(contestant, state="lobby")
        settings = await _command(
            songmaster,
            "set_game_settings",
            {
                "playback_offset_seconds": 10_000,
                "confirmed_warnings": ["long_offset"],
                "playback_duration_seconds": 10_000,
                "speed_bonus_plateau_percent": 10,
            },
        )
        assert settings["result"]["applied"] is True
        assert "warning" not in settings["result"]
        settings_state = await _next_state_after(
            contestant,
            initial["payload"]["revision"],
            state="lobby",
        )
        playlist_id = _add_secret_playlist(running_server)

        selected = await _command(
            songmaster,
            "select_playlist",
            {"playlist_id": playlist_id},
        )

        assert selected["result"]["warning"] == {
            "code": "duration_ineligible",
            "remaining_song_count": 1,
            "ineligible_song_count": 1,
            "eligible_song_count": 0,
        }
        selected_state = await _next_state_after(
            contestant,
            settings_state["payload"]["revision"],
            state="lobby",
        )
        songmaster_state = await _next_state_after(
            songmaster,
            settings_state["payload"]["revision"],
            state="lobby",
        )
        assert selected_state["payload"]["selected_playlists"] == [
            {
                "playlist_id": playlist_id,
                "playlist_name": "Secret Playlist",
                "playlist_created_at": selected_state["payload"]["selected_playlists"][
                    0
                ]["playlist_created_at"],
                "playlist_song_count": 1,
                "usable_song_count": 0,
            }
        ]
        assert "warning" not in selected_state["payload"]
        assert (
            "start_game"
            not in songmaster_state["payload"]["recipient"][
                "available_songmaster_operations"
            ]
        )
        serialized_state = json.dumps(selected_state)
        assert "duration_ineligible" not in serialized_state
        assert "Secret Artist" not in serialized_state
        assert "track_id" not in serialized_state
    finally:
        await songmaster.close()
        await contestant.close()


@pytest.mark.asyncio
async def test_oversized_application_message_is_rejected_without_losing_socket(
    running_server: RunningServer,
) -> None:
    websocket, _ = await _connect(running_server)
    try:
        await websocket.send("x" * 4097)
        oversized = json.loads(await websocket.recv())
        assert oversized["error"]["code"] == "message_too_large"
        assert await _identity(websocket)
    finally:
        await websocket.close()


@pytest.mark.asyncio
async def test_join_without_active_game_is_rejected_without_a_game_id(
    running_server: RunningServer,
) -> None:
    websocket, _ = await _connect(running_server)
    try:
        await _identity(websocket)
        discovery = await _next_discovery_after(websocket, state="no_game")
        assert discovery["payload"]["joinable"] is False

        rejected = await _command(
            websocket,
            "join_game",
            {"display_name": "Player"},
        )

        assert rejected["error"]["code"] == "game_unavailable"
    finally:
        await websocket.close()


@pytest.mark.asyncio
async def test_public_discovery_tracks_game_role_play_and_closure(
    running_server: RunningServer,
) -> None:
    alice, _ = await _connect(running_server)
    bob, _ = await _connect(running_server)
    observer, _ = await _connect(running_server)
    try:
        await _identity(alice)
        await _identity(bob)
        await _identity(observer)
        initial = await _next_discovery_after(observer, state="no_game")
        assert initial["payload"] == {
            "schema_version": 1,
            "revision": 0,
            "active_game_exists": False,
            "joinable": False,
            "state": "no_game",
            "songmaster_display_name": None,
            "scoring": {
                "duration_seconds": 30,
                "plateau_end_seconds": 3,
                "minimum_multiplier": 1,
                "maximum_multiplier": 3,
                "timeout_multiplier": 1,
                "base_points": {"artist": 20, "title": 20, "both": 60, "neither": 0},
            },
        }

        created = await _command(alice, "create_game", {"display_name": "Alice"})
        game_id = created["result"]["game_session_id"]
        lobby = await _next_discovery_after(observer, state="lobby")
        assert lobby["payload"]["active_game_exists"] is True
        assert lobby["payload"]["joinable"] is True
        assert lobby["payload"]["songmaster_display_name"] == "Alice"
        assert "game_session_id" not in lobby["payload"]

        joined = await _command(bob, "join_game", {"display_name": "Bob"})
        transferred = await _command(
            alice,
            "transfer_songmaster",
            {
                "recipient_public_participant_id": joined["result"][
                    "public_participant_id"
                ]
            },
        )
        assert transferred["ok"] is True
        bob_lobby = await _next_discovery_after(
            observer,
            lobby["payload"]["revision"],
            state="lobby",
        )
        while bob_lobby["payload"]["songmaster_display_name"] != "Bob":
            bob_lobby = await _next_discovery_after(
                observer,
                bob_lobby["payload"]["revision"],
                state="lobby",
            )

        assert (
            await _command(
                bob,
                "set_audio_preference",
                {"audio_enabled": True},
            )
        )["ok"]
        await _start_playing_round(running_server, bob)
        playing = await _next_discovery_after(
            observer,
            bob_lobby["payload"]["revision"],
            state="playing",
        )
        assert playing["payload"]["joinable"] is True
        assert playing["payload"]["songmaster_display_name"] == "Bob"

        ended = await _command(bob, "end_game", {"game_session_id": game_id})
        assert ended["ok"] is True
        finished = await _next_discovery_after(
            observer,
            playing["payload"]["revision"],
            state="finished",
        )
        assert finished["payload"]["active_game_exists"] is True
        assert finished["payload"]["joinable"] is False

        closed = await _command(bob, "close_game", {"game_session_id": game_id})
        assert closed["ok"] is True
        no_game = await _next_discovery_after(
            observer,
            finished["payload"]["revision"],
            state="no_game",
        )
        assert no_game["payload"]["active_game_exists"] is False
        assert no_game["payload"]["joinable"] is False
        assert created["result"]["game_session_id"]
    finally:
        await alice.close()
        await bob.close()
        await observer.close()


@pytest.mark.asyncio
async def test_create_join_duplicate_name_authority_and_request_correlation(
    running_server: RunningServer,
) -> None:
    songmaster, contestant, _, _, game_id = await _create_two_player_game(
        running_server
    )
    third, _ = await _connect(running_server)
    try:
        await _identity(third)
        legacy = await _command(
            third,
            "join_game",
            {"game_session_id": game_id, "display_name": "Third"},
        )
        assert legacy["error"]["code"] == "invalid_command"

        duplicate = await _command(
            third,
            "join_game",
            {"display_name": " contestant "},
            request_id="duplicate-name",
        )
        assert duplicate["request_id"] == "duplicate-name"
        assert duplicate["error"]["code"] == "duplicate_player_name"

        joined = await _command(
            third,
            "join_game",
            {"display_name": "Third"},
        )
        assert joined["ok"] is True

        unauthorized = await _command(contestant, "start_game")
        assert unauthorized["error"]["code"] == "not_songmaster"

        unknown = await _command(third, "definitely_not_a_controller_method")
        assert unknown["error"]["code"] == "unknown_operation"
    finally:
        await songmaster.close()
        await contestant.close()
        await third.close()


@pytest.mark.asyncio
async def test_reconnect_rejects_unknown_and_cross_game_tokens(
    running_server: RunningServer,
) -> None:
    songmaster, _, token, _, game_id = await _create_two_player_game(running_server)
    unknown_socket, _ = await _connect(running_server)
    stale_socket, _ = await _connect(running_server)
    try:
        await _identity(unknown_socket, "unknown-browser-token")
        unknown = await _command(
            unknown_socket,
            "reconnect",
            {"game_session_id": game_id},
        )
        assert unknown["error"]["code"] == "invalid_membership"

        await _identity(stale_socket, token)
        stale = await _command(
            stale_socket,
            "reconnect",
            {"game_session_id": str(uuid4())},
        )
        assert stale["error"]["code"] == "wrong_game"
    finally:
        await songmaster.close()
        await unknown_socket.close()
        await stale_socket.close()


@pytest.mark.asyncio
async def test_replacement_socket_becomes_authoritative_and_old_cleanup_is_stale(
    running_server: RunningServer,
) -> None:
    original, _ = await _connect(running_server)
    token = await _identity(original)
    created = await _command(
        original,
        "create_game",
        {"display_name": "Songmaster"},
    )
    game_id = created["result"]["game_session_id"]
    replacement, replacement_hello = await _connect(running_server)
    try:
        await _identity(replacement, token)
        reconnected = await _command(
            replacement,
            "reconnect",
            {"game_session_id": game_id},
        )
        assert reconnected["ok"] is True
        assert reconnected["result"]["display_name"] == "Songmaster"

        with pytest.raises(ConnectionClosed):
            await _command(
                original,
                "set_audio_preference",
                {"audio_enabled": False},
            )

        accepted = await _command(
            replacement,
            "set_audio_preference",
            {"audio_enabled": False},
        )
        assert accepted["ok"] is True
        await asyncio.sleep(0.05)
        controller = running_server.app.state.game_controller
        game = controller.game_engine.active_game
        assert game.members[token].connected
        assert controller.connection_registry.is_current(
            game.game_session_id,
            token,
            replacement_hello["result"]["connection_id"],
        )
    finally:
        await original.close()
        await replacement.close()


@pytest.mark.asyncio
async def test_solo_songmaster_buzz_uses_the_same_command_and_projection(
    running_server: RunningServer,
) -> None:
    host, _ = await _connect(running_server)
    try:
        await _identity(host)
        assert (await _command(host, "create_game", {"display_name": "Steve"}))["ok"]
        round_id, _ = await _start_playing_round(running_server, host)
        playing = (await _next_state_after(host, state="playing"))["payload"]
        assert playing["recipient"]["eligible_to_buzz"] is True
        assert (await _command(host, "buzz", {"round_id": round_id}))["ok"]
        stop = (await _next_unsolicited(host, message_type="stop_audio"))["payload"]
        assert stop["round_id"] == round_id
        assert stop["reason"] == "accepted_buzz"
        waiting = (await _next_state_after(host, state="awaiting_reveal"))["payload"]
        (winner,) = waiting["participants"]
        outcome = waiting["current_round"]
        assert (
            outcome["buzzer_public_participant_id"] == winner["public_participant_id"]
        )
        assert winner["display_name"] == "Steve"
        assert 0 <= outcome["buzz_elapsed_seconds"] < 30
        assert winner["committed_score"] == 0
    finally:
        await host.close()


@pytest.mark.asyncio
async def test_real_concurrent_buzz_has_one_winner_and_leaks_no_answer(
    running_server: RunningServer,
) -> None:
    (
        songmaster,
        contestant,
        songmaster_token,
        contestant_token,
        _,
    ) = await _create_two_player_game(running_server)
    try:
        round_id, setup_responses = await _start_playing_round(
            running_server,
            songmaster,
        )
        serialized = json.dumps(setup_responses)
        assert "Secret Artist" not in serialized
        assert "Secret Title" not in serialized
        assert "private/" not in serialized

        first, second = await asyncio.gather(
            _command(songmaster, "buzz", {"round_id": round_id}),
            _command(contestant, "buzz", {"round_id": round_id}),
        )
        accepted = [response for response in (first, second) if response["ok"]]
        rejected = [response for response in (first, second) if not response["ok"]]
        assert len(accepted) == 1
        assert len(rejected) == 1
        assert accepted[0]["result"] == {"accepted": True, "state": "awaiting_reveal"}
        assert rejected[0]["error"]["code"] == "buzz_not_allowed"

        game = running_server.app.state.game_controller.game_engine.active_game
        expected_winner = songmaster_token if first["ok"] else contestant_token
        assert game.round_termination.winning_browser_token == expected_winner
        winner_id = str(game.members[expected_winner].public_participant_id)
        states = [
            (await _next_state_after(client, state="awaiting_reveal"))["payload"]
            for client in (songmaster, contestant)
        ]
        assert states[0]["revision"] == states[1]["revision"]
        assert states[0]["current_round"] == states[1]["current_round"]
        for state in states:
            outcome = state["current_round"]
            assert outcome["buzzer_public_participant_id"] == winner_id
            assert (
                outcome["buzz_elapsed_seconds"]
                == game.round_termination.buzz_elapsed_seconds
            )
            assert outcome["termination_reason"] == "buzz"
            assert state["recipient"]["eligible_to_buzz"] is False
            assert state["displayed_song"]["artist"] is None
            assert state["displayed_song"]["title"] is None
            assert state["deck"]["next_position"] == 1
            assert all(
                member["committed_score"] == 0 for member in state["participants"]
            )
            serialized = json.dumps(state)
            for secret in ("Secret Artist", "Secret Title", "private/", "track_id"):
                assert secret not in serialized
        duplicate = await _command(
            songmaster if first["ok"] else contestant, "buzz", {"round_id": round_id}
        )
        assert duplicate["error"]["code"] == "buzz_not_allowed"
    finally:
        await songmaster.close()
        await contestant.close()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "relative_path",
    [
        "private/Secret Artist - Secret Title.mp3",
        pytest.param(
            "S:Secret Artist - Secret Title.mp3",
            marks=pytest.mark.skipif(os_name != "posix", reason="colon requires POSIX"),
        ),
    ],
)
async def test_authorized_media_range_and_audio_control_lifecycle(
    running_server: RunningServer,
    relative_path: str,
) -> None:
    root = running_server.app.state.settings.music_root
    media_path = root / relative_path
    media_path.parent.mkdir(exist_ok=True)
    media_bytes = bytes(range(256)) * 40
    media_path.write_bytes(media_bytes)
    songmaster, contestant, _, _, _ = await _create_two_player_game(running_server)
    try:
        playlist_id = _add_secret_playlist(running_server, relative_path=relative_path)
        assert (
            await _command(
                songmaster,
                "select_playlist",
                {"playlist_id": playlist_id},
            )
        )["ok"]
        assert (await _command(songmaster, "set_audio_preference", {"audio_enabled": True}))["ok"]
        assert (
            await _command(
                songmaster,
                "set_audio_capability",
                {"browser_audio_usable": True},
            )
        )["ok"]
        assert (await _command(songmaster, "start_game"))["ok"]
        played = await _command(songmaster, "play_song")
        preparation_id = played["result"]["preparation_id"]
        prepare = await _next_unsolicited(
            songmaster,
            message_type="prepare_audio",
        )
        payload = prepare["payload"]
        assert payload["preparation_id"] == preparation_id
        assert payload["effective_playback_offset_seconds"] == "30"
        assert payload["playback_duration_seconds"] == 30
        assert payload["preparation_timeout_seconds"] == 5.0
        assert payload["media_url"].startswith("/media/")
        serialized = json.dumps(prepare)
        assert "Secret Artist" not in serialized
        assert "Secret Title" not in serialized
        assert "private/" not in serialized
        assert not any(
            message.get("type") == "prepare_audio"
            for message in _UNSOLICITED[id(contestant)]
        )

        async with httpx.AsyncClient(base_url=running_server.http_url) as client:
            full = await client.get(payload["media_url"])
            assert full.status_code == 200
            assert full.content == media_bytes
            assert full.headers["content-type"] == "audio/mpeg"
            assert full.headers["content-length"] == str(len(media_bytes))
            assert full.headers["accept-ranges"] == "bytes"
            assert "no-store" in full.headers["cache-control"]

            partial = await client.get(
                payload["media_url"],
                headers={"Range": "bytes=100-199"},
            )
            assert partial.status_code == 206
            assert partial.content == media_bytes[100:200]
            assert partial.headers["content-range"] == (
                f"bytes 100-199/{len(media_bytes)}"
            )
            assert partial.headers["content-length"] == "100"

            multipart = await client.get(
                payload["media_url"],
                headers={"Range": "bytes=0-9,20-29"},
            )
            assert multipart.status_code == 206
            assert multipart.headers["content-type"].startswith(
                "multipart/byteranges; boundary="
            )
            assert b"Content-Range: bytes 0-9/" in multipart.content
            assert b"Content-Range: bytes 20-29/" in multipart.content

            malformed = await client.get(
                payload["media_url"],
                headers={"Range": "not-bytes"},
            )
            assert malformed.status_code == 400
            unsatisfiable = await client.get(
                payload["media_url"],
                headers={"Range": "bytes=999999-"},
            )
            assert unsatisfiable.status_code == 416
            assert unsatisfiable.headers["content-range"] == (
                f"bytes */{len(media_bytes)}"
            )
            unknown = await client.get("/media/not-a-capability")
            assert unknown.status_code == 404

            media_path.unlink()
            outside = root.parent / "outside.mp3"
            outside.write_bytes(b"outside content")
            media_path.symlink_to(outside)
            forbidden = await client.get(payload["media_url"])
            assert forbidden.status_code == 404
            assert forbidden.json() == {"detail": "Media is unavailable."}
            media_path.unlink()
            missing = await client.get(payload["media_url"])
            assert missing.status_code == 404
            missing_serialized = missing.text + repr(missing.headers)
            assert "Secret Artist" not in missing_serialized
            assert "Secret Title" not in missing_serialized
            assert str(media_path.parent) not in missing_serialized
            media_path.write_bytes(media_bytes)

        assert (
            await _command(
                songmaster,
                "audio_preparation_ready",
                {"preparation_id": preparation_id},
            )
        )["ok"]
        play = await _next_unsolicited(songmaster, message_type="play_audio")
        assert play["payload"]["preparation_id"] == preparation_id
        assert play["payload"]["round_id"]
        assert "media_url" not in play["payload"]
        round_id = play["payload"]["round_id"]
        assert (await _command(songmaster, "buzz", {"round_id": round_id}))["ok"]
        stop = await _next_unsolicited(songmaster, message_type="stop_audio")
        assert stop["payload"]["round_id"] == round_id
        assert stop["payload"]["reason"] == "accepted_buzz"

        async with httpx.AsyncClient(base_url=running_server.http_url) as client:
            revoked = await client.get(payload["media_url"])
            assert revoked.status_code == 404
    finally:
        await songmaster.close()
        await contestant.close()


@pytest.mark.asyncio
async def test_authorized_media_catalog_lock_returns_protected_503(
    running_server: RunningServer, monkeypatch, caplog,
) -> None:
    app = running_server.app
    playlist = _add_secret_playlist(running_server)
    media_bytes = b"synthetic private media" * 100
    track_path = app.state.settings.music_root / "private/Secret Artist - Secret Title.mp3"
    track_path.write_bytes(media_bytes)
    host, _ = await _connect(running_server)
    async with host, httpx.AsyncClient(base_url=running_server.http_url) as http:
        await _identity(host)
        for operation, payload in (
            ("create_game", {"display_name": "Host"}),
            ("select_playlist", {"playlist_id": playlist}),
            ("set_audio_preference", {"audio_enabled": True}),
            ("set_audio_capability", {"browser_audio_usable": True}),
            ("start_game", {}),
            ("play_song", {}),
        ):
            assert (await _command(host, operation, payload))["ok"]
        media = (await _next_unsolicited(host, message_type="prepare_audio"))["payload"]["media_url"]
        assert (await http.get(media)).content == media_bytes

        def shorten_catalog_timeout(_connection, cursor, statement, _params, _context, _many):
            if "FROM tracks" in statement:
                cursor.execute("PRAGMA busy_timeout=0")

        event.listen(app.state.database_engine, "before_cursor_execute", shorten_catalog_timeout)
        controller = running_server.controllers[0]
        authorize = controller.authorize_media_capability
        with sqlite_connect(app.state.settings.database_path, timeout=0) as lock:
            def authorize_then_lock(opaque_capability):
                capability = authorize(opaque_capability)
                lock.execute("BEGIN EXCLUSIVE")
                return capability

            with monkeypatch.context() as patch:
                patch.setattr(controller, "authorize_media_capability", authorize_then_lock)
                outage = await http.get(media, headers={"Range": "bytes=0-9"})
                invalid = await http.get("/media/invalid")
            assert outage.status_code == 503
            assert outage.json() == {"detail": "Media is temporarily unavailable."}
            assert "content-range" not in outage.headers
            assert "database is locked" in caplog.text
            assert invalid.status_code == 404
            assert invalid.json() == {"detail": "Media is unavailable."}
            for response in (outage, invalid):
                assert response.headers["cache-control"] == "private, no-store, max-age=0"
                assert response.headers["pragma"] == "no-cache"
                assert response.headers["x-content-type-options"] == "nosniff"

        fresh = await http.get(media, headers={"Range": "bytes=0-9"})
        assert fresh.status_code == 206
        assert fresh.content == media_bytes[:10]
        assert fresh.headers["content-range"] == f"bytes 0-9/{len(media_bytes)}"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("host_audio", "guest_audio", "guest_disconnects"),
    [
        (False, False, False),
        (True, False, False),
        (False, True, False),
        (True, True, False),
        (False, True, True),
    ],
    ids=["no-output", "host-only", "guest-only", "both", "guest-disconnects"],
)
async def test_start_game_and_play_song_audio_requirements(
    running_server: RunningServer,
    host_audio: bool,
    guest_audio: bool,
    guest_disconnects: bool,
) -> None:
    host, guest, host_token, guest_token, _ = await _create_two_player_game(
        running_server
    )
    try:
        playlist = _add_secret_playlist(running_server)
        assert (await _command(host, "select_playlist", {"playlist_id": playlist}))[
            "ok"
        ]
        for client, enabled in [(host, host_audio), (guest, guest_audio)]:
            assert (
                await _command(
                    client,
                    "set_audio_preference",
                    {
                        "audio_enabled": enabled,
                    },
                )
            )["ok"]
            if enabled:
                assert (
                    await _command(
                        client,
                        "set_audio_capability",
                        {
                            "browser_audio_usable": True,
                        },
                    )
                )["ok"]

        assert not (await _command(guest, "start_game"))["ok"]
        assert not (await _command(host, "play_song"))["ok"]
        assert (await _command(host, "start_game"))["ok"]
        started = (await _next_state_after(host, state="round_complete"))["payload"]
        assert started["recipient"]["browser_audio_usable"] is host_audio
        assert not (await _command(host, "start_game"))["ok"]
        assert not (await _command(guest, "play_song"))["ok"]

        engine = running_server.controllers[0].game_engine
        game = engine.active_game
        assert game is not None
        if guest_disconnects:
            await guest.close()
            await _next_state_after(host, started["revision"], state="round_complete")
            assert not game.members[guest_token].connected

        before = deepcopy(game)
        result = await _command(host, "play_song")
        targets = []
        if host_audio:
            targets.append((host, host_token))
        if guest_audio and not guest_disconnects:
            targets.append((guest, guest_token))

        if not targets:
            assert not result["ok"]
            assert result["error"]["code"] == "no_valid_audio_target"
            assert "Enable and confirm music output" in result["error"]["message"]
            assert engine.state is GameState.ROUND_COMPLETE
            assert game.pending_audio_preparation is None
            assert game == before
            return

        assert result["ok"]
        assert engine.state is GameState.AUDIO_PREPARING
        pending = game.pending_audio_preparation
        assert pending is not None
        assert pending.audio_target_browser_tokens == {token for _, token in targets}
        assert game.deck_pointer == before.deck_pointer
        preparation_id = result["result"]["preparation_id"]
        for client, _ in targets:
            prepare = await _next_unsolicited(client, message_type="prepare_audio")
            assert prepare["payload"]["preparation_id"] == preparation_id
            assert (
                await _command(
                    client,
                    "audio_preparation_ready",
                    {
                        "preparation_id": preparation_id,
                    },
                )
            )["ok"]

        for client, _ in targets:
            play = await _next_unsolicited(client, message_type="play_audio")
            assert play["payload"]["preparation_id"] == preparation_id
        assert engine.state is GameState.PLAYING
    finally:
        await host.close()
        await guest.close()


@pytest.mark.asyncio
async def test_failed_prepare_projects_songmaster_only_skip_without_revealing_answer(
    running_server: RunningServer,
) -> None:
    host, guest, *_ = await _create_two_player_game(running_server)
    try:
        playlist = _add_secret_playlist(running_server)
        path = running_server.app.state.settings.music_root / "private/Secret Artist - Secret Title.mp3"
        path.write_bytes(b"readable but corrupt audio")
        assert (await _command(host, "select_playlist", {"playlist_id": playlist}))[
            "ok"
        ]
        assert (await _command(host, "start_game"))["ok"]
        assert (await _command(host, "set_audio_preference", {"audio_enabled": True}))["ok"]
        assert (
            await _command(
                host,
                "set_audio_capability",
                {
                    "browser_audio_usable": True,
                },
            )
        )["ok"]
        assert (await _command(host, "play_song"))["ok"]
        prepare = (await _next_unsolicited(host, message_type="prepare_audio"))[
            "payload"
        ]
        preparing = [
            (await _next_state_after(client, state="audio_preparing"))["payload"]
            for client in (host, guest)
        ]
        payload = {"preparation_id": prepare["preparation_id"]}
        assert (await _command(host, "audio_preparation_failed", payload))["ok"]

        operation = "acknowledge_audio_preparation_failure"
        for client, before in zip((host, guest), preparing, strict=True):
            failure = (
                await _next_state_after(
                    client, before["revision"], state="audio_preparing"
                )
            )["payload"]
            assert failure["current_round"]["audio_preparation"][
                "failure_acknowledgement_pending"
            ]
            assert (
                operation in failure["recipient"]["available_songmaster_operations"]
            ) == (client is host)
            assert failure["deck"]["next_position"] == 1
            assert "Secret Artist" not in json.dumps(failure)
            assert "Secret Title" not in json.dumps(failure)

        engine = running_server.controllers[0].game_engine
        game = engine.active_game
        assert game is not None
        assert game.active_round is None
        assert not game.skipped_deck_entries
        assert not (await _command(guest, operation, payload))["ok"]
        assert not (await _command(host, operation, {"preparation_id": str(uuid4())}))[
            "ok"
        ]
        assert game.deck_pointer == 0
        assert (await _command(host, operation, payload))["ok"]
        assert not (await _command(host, operation, payload))["ok"]
        assert engine.state is GameState.ROUND_COMPLETE
        assert game.deck_pointer == 1
        assert [entry.reason.value for entry in game.skipped_deck_entries] == [
            "audio_preparation_failed"
        ]
        assert not game.completed_rounds
    finally:
        await host.close()
        await guest.close()


@pytest.mark.asyncio
async def test_play_song_waits_for_reveal_after_solo_playback_timeout(
    running_server: RunningServer,
) -> None:
    host, _ = await _connect(running_server)
    try:
        await _identity(host)
        assert (await _command(host, "create_game", {"display_name": "Steve"}))["ok"]
        playlist = _add_secret_playlist(running_server)
        assert (await _command(host, "select_playlist", {"playlist_id": playlist}))[
            "ok"
        ]
        assert (
            await _command(
                host,
                "set_game_settings",
                {
                    "playback_offset_seconds": 150,
                    "confirmed_warnings": ["long_offset"],
                    "playback_duration_seconds": 1,
                    "speed_bonus_plateau_percent": 10,
                },
            )
        )["ok"]
        assert (await _command(host, "start_game"))["ok"]
        rejected = await _command(host, "play_song")
        assert rejected["error"]["code"] == "no_valid_audio_target"
        assert (await _command(host, "set_audio_preference", {"audio_enabled": True}))["ok"]
        assert (
            await _command(
                host,
                "set_audio_capability",
                {
                    "browser_audio_usable": True,
                },
            )
        )["ok"]

        assert (await _command(host, "play_song", request_id="advance"))["ok"]
        duplicate = await _command(host, "play_song", request_id="advance")
        assert duplicate["error"]["code"] == "duplicate_request"
        prepare = (await _next_unsolicited(host, message_type="prepare_audio"))[
            "payload"
        ]
        assert prepare["effective_playback_offset_seconds"] == "119.0"
        assert (
            await _command(
                host,
                "audio_preparation_ready",
                {
                    "preparation_id": prepare["preparation_id"],
                },
            )
        )["ok"]
        play = (await _next_unsolicited(host, message_type="play_audio"))["payload"]
        stop = (await _next_unsolicited(host, message_type="stop_audio"))["payload"]
        assert stop["round_id"] == play["round_id"]
        assert stop["reason"] == "playback_timeout"

        waiting = (await _next_state_after(host, state="awaiting_reveal"))["payload"]
        assert waiting["current_round"]["termination_reason"] == "playback_timeout"
        assert waiting["current_round"]["buzzer_public_participant_id"] is None
        assert waiting["current_round"]["buzz_elapsed_seconds"] is None
        assert waiting["current_round"]["answer_revealed"] is False
        assert waiting["displayed_song"]["artist"] is None
        assert waiting["displayed_song"]["title"] is None
        assert waiting["participants"][0]["committed_score"] == 0
        assert waiting["recipient"]["eligible_to_buzz"] is False
        assert "cancel_game" not in waiting["recipient"]["available_songmaster_operations"]
        denied = await _command(host, "cancel_game", {"game_session_id": waiting["game_session_id"]})
        assert denied["error"]["code"] == "illegal_state"
        game = running_server.controllers[0].game_engine.active_game
        assert game.deck_pointer == 0
        assert not game.completed_rounds

        assert (await _command(host, "reveal", {"round_id": play["round_id"]}))["ok"]
        completed = (
            await _next_state_after(host, waiting["revision"], state="round_complete")
        )["payload"]
        assert completed["displayed_song"] == {
            "deck_position": 1, "artist": "Secret Artist", "title": "Secret Title", "release_year": None,
        }
        assert completed["current_round"]["completed_result"] == {
            "termination_reason": "playback_timeout",
            "buzzer_public_participant_id": None,
            "buzz_elapsed_seconds": None,
            "awarded_points": 0,
        }
        assert completed["participants"][0]["committed_score"] == 0
        assert completed["deck"]["exhausted"] is True
        assert "cancel_game" in completed["recipient"]["available_songmaster_operations"]
        assert game.deck_pointer == 1
        assert len(game.completed_rounds) == 1
        duplicate_reveal = await _command(host, "reveal", {"round_id": play["round_id"]})
        assert duplicate_reveal["error"]["code"] == "illegal_state"
        assert game.deck_pointer == 1
        assert len(game.completed_rounds) == 1
        assert (await _command(host, "set_audio_preference", {"audio_enabled": False}))[
            "ok"
        ]
        duplicate = await _command(host, "play_song", request_id="advance")
        assert duplicate["error"]["code"] == "duplicate_request"
        assert (
            running_server.controllers[0].game_engine.state is GameState.ROUND_COMPLETE
        )
        finished = (await _command(host, "finish_game", {
            "game_session_id": completed["game_session_id"],
        }))["result"]
        assert finished["state"] == "finished"
        assert finished["end_reason"] == "deck_exhausted"
        assert "preparation_id" not in finished
    finally:
        await host.close()


@pytest.mark.asyncio
async def test_audio_diagnostic_assets_and_safe_playlist_metadata_are_served(
    running_server: RunningServer,
) -> None:
    playlist = create_playlist(
        running_server.app.state.database_engine,
        "Road Trip",
        description="Private notes must not be projected.",
    )
    async with httpx.AsyncClient(base_url=running_server.http_url) as client:
        production_page = await client.get("/")
        page = await client.get("/audio-test")
        production_script = await client.get("/static/production-ui.js")
        notification_script = await client.get("/static/notification-sounds.js")
        sound_assets = await client.get("/static/sound-assets.js")
        connected_sound = await client.get("/static/sounds/connected.wav?v=2")
        audio_ready_sound = await client.get("/static/sounds/audio-ready.wav?v=2")
        player = await client.get("/static/audio-player.js?v=32")
        audio_protocol = await client.get("/static/audio-protocol.js")
        socket_module = await client.get("/static/socket-client.js")
        diagnostic = await client.get("/static/audio-test.js?v=6")
        stylesheet = await client.get("/static/audio-test.css")
        playlists = await client.get("/api/playlists")

    assert production_page.status_code == 200
    assert "Connect to Game" in production_page.text
    assert "no-store" in production_page.headers["cache-control"]
    assert "uuid" not in production_page.text.lower()
    assert page.status_code == 200
    assert 'src="/static/audio-test.js?v=6"' in page.text
    assert './audio-player.js?v=32' in diagnostic.text
    assert './socket-client.js?v=35' in diagnostic.text
    assert "Enable Local Audio" in page.text
    assert "no-store" in page.headers["cache-control"]
    assert player.status_code == 200
    assert "class BrowserAudioPlayer" in player.text
    assert audio_protocol.status_code == 200
    assert "class AudioCommandRouter" in audio_protocol.text
    assert socket_module.status_code == 200
    assert "class WstSocketClient" in socket_module.text
    assert diagnostic.status_code == 200
    assert 'command("play_song")' in diagnostic.text
    assert stylesheet.status_code == 200
    assert production_script.status_code == 200
    assert "class ProductionApp" in production_script.text
    assert notification_script.status_code == 200
    assert "NOTIFICATION_SOUND_FILES" in notification_script.text
    assert sound_assets.status_code == 200
    assert 'SOUND_ASSET_VERSION = "2"' in sound_assets.text
    assert "game-created.wav" in sound_assets.text
    assert connected_sound.status_code == 200
    assert connected_sound.content.startswith(b"RIFF")
    assert audio_ready_sound.status_code == 200
    assert audio_ready_sound.content.startswith(b"RIFF")
    assert playlists.status_code == 200
    assert playlists.json() == {
        "playlists": [
            {
                "playlist_id": playlist.playlist_id,
                "name": "Road Trip",
                "song_count": 0,
            }
        ]
    }
    serialized = playlists.text
    assert "Private notes" not in serialized
    assert str(running_server.app.state.settings.music_root) not in serialized
    assert "no-store" in playlists.headers["cache-control"]


@pytest.mark.asyncio
async def test_composite_discovery_and_selection_isolate_corrupt_roots(
    running_server: RunningServer, monkeypatch: pytest.MonkeyPatch,
) -> None:
    database = running_server.app.state.database_engine
    flat = _add_secret_playlist(running_server, include_second_track=True)
    good, invalid = get_playlist_tracks(database, flat)
    with database.begin() as connection:
        connection.exec_driver_sql("UPDATE tracks SET media_status = 'invalid' WHERE track_id = ?", (invalid.track_id,))
    (ineligible,) = import_tracks(database, [TrackMetadata(
        relative_path=Path("private/Ineligible Artist - Ineligible Title.mp3"),
        artist="Ineligible Artist", title="Ineligible Title", duration_seconds=None,
        file_size_bytes=None, metadata_source=MetadataSource.FILENAME,
        metadata_status=MetadataStatus.COMPLETE, media_status=MediaStatus.MISSING,
    )])

    empty = create_playlist(database, "Empty").playlist_id

    def make(name, *, tracks=(), children=()):
        return create_playlist_with_composition(
            database, name, track_ids=tracks, child_playlist_ids=children,
        ).playlist.playlist_id

    left = make("Left", children=[flat, empty])
    right = make("Right", tracks=[ineligible.track_id], children=[flat])
    root = make("a Root", tracks=[good.track_id], children=[left, right])
    empty_composite = make("Empty Composite", children=[empty])
    cycle_a = make("Cycle A")
    cycle_b = make("Cycle B", children=[cycle_a])
    cycle_parent = make("Cycle Parent", children=[cycle_a, root])
    bad_child = make("Dangling Child")
    bad_track = make("Dangling Track")
    bad_parent = make("Dangling Parent", children=[bad_track, root])
    nonexistent = str(uuid4())
    with sqlite_connect(database.url.database) as connection:
        connection.executemany(
            "INSERT INTO playlist_inclusions VALUES (?, ?)",
            [(cycle_a, cycle_b), (bad_child, nonexistent)],
        )
        connection.execute(
            "INSERT INTO playlist_tracks VALUES (?, ?)", (bad_track, 99999),
        )

    def unexpectedly_inspected(*args):
        pytest.fail("Discovery attempted filesystem or media inspection")

    with monkeypatch.context() as patch:
        patch.setattr("who_sings_that.application.start_game._resolve_candidate", unexpectedly_inspected)
        async with httpx.AsyncClient(base_url=running_server.http_url) as client:
            response = await client.get("/api/playlists")
    assert response.status_code == 200
    assert response.json() == {
        "playlists": [
            {"playlist_id": playlist_id, "name": name, "song_count": count}
            for playlist_id, name, count in (
                (root, "a Root", 3), (empty, "Empty", 0),
                (empty_composite, "Empty Composite", 0), (left, "Left", 2),
                (right, "Right", 3), (flat, "Secret Playlist", 2),
            )
        ],
        "unavailable_playlists": [
            {"playlist_id": playlist_id, "name": name, "reason": "playlist_integrity_error"}
            for playlist_id, name in (
                (cycle_a, "Cycle A"), (cycle_b, "Cycle B"), (cycle_parent, "Cycle Parent"),
                (bad_child, "Dangling Child"), (bad_parent, "Dangling Parent"),
                (bad_track, "Dangling Track"),
            )
        ],
    }
    assert next(playlist.song_count for playlist in list_playlists(database) if playlist.playlist_id == root) == 1

    host, guest, _, _, game_id = await _create_two_player_game(running_server)
    controller = running_server.controllers[0]
    try:
        assert (await _command(host, "select_playlist", {"playlist_id": root}))["ok"]
        game = controller.game_engine.active_game
        assert game is not None and game.deck is not None
        assert game.selected_playlist_ids == {root}
        assert game.selected_playlist_snapshots[0].playlist_song_count == 3
        assert [entry.track.track_id for entry in game.deck] == [good.track_id]
        prepared = game.deck
        projection = controller.latest_projection
        before = deepcopy(game)
        for corrupt in (cycle_parent, bad_child, bad_parent):
            failed = await _command(host, "select_playlist", {"playlist_id": corrupt})
            assert not failed["ok"]
            assert failed["error"] == {
                "code": "playlist_integrity_error",
                "message": "The selected playlist is unavailable because of a playlist integrity problem.",
            }
            assert controller.latest_projection is projection
            assert game == before and game.deck is prepared
            assert controller.game_engine.state is GameState.LOBBY
        assert (await _command(host, "start_game"))["ok"]
        assert game.deck is prepared

        # The previously healthy remembered root now reaches a corrupt cycle.
        with database.begin() as connection:
            connection.exec_driver_sql("INSERT INTO playlist_inclusions VALUES (?, ?)", (root, cycle_a))
        assert (await _command(host, "end_game", {"game_session_id": game_id}))["ok"]
        assert (await _command(host, "close_game", {"game_session_id": game_id}))["ok"]
        fresh = await _command(host, "create_game")
        assert fresh["ok"]
        game = controller.game_engine.active_game
        assert game is not None and game.deck is None and not game.selected_playlist_ids
        # Recovering the persistent graph does not restore the cleared choice.
        delete_playlist(database, cycle_a)
        assert (await _command(host, "cancel_game", {"game_session_id": fresh["result"]["game_session_id"]}))["ok"]
        assert (await _command(host, "create_game"))["ok"]
        game = controller.game_engine.active_game
        assert game is not None and game.deck is None
    finally:
        await host.close()
        await guest.close()


@pytest.mark.asyncio
async def test_connection_replacement_revokes_preparation_media(
    running_server: RunningServer,
) -> None:
    (
        songmaster,
        contestant,
        songmaster_token,
        _,
        game_id,
    ) = await _create_two_player_game(running_server)
    replacement: ClientConnection | None = None
    try:
        playlist_id = _add_secret_playlist(running_server)
        await _command(
            songmaster,
            "select_playlist",
            {"playlist_id": playlist_id},
        )
        assert (await _command(songmaster, "set_audio_preference", {"audio_enabled": True}))["ok"]
        await _command(
            songmaster,
            "set_audio_capability",
            {"browser_audio_usable": True},
        )
        await _command(songmaster, "start_game")
        await _command(songmaster, "play_song")
        prepare = await _next_unsolicited(
            songmaster,
            message_type="prepare_audio",
        )

        replacement, _ = await _connect(running_server)
        await _identity(replacement, songmaster_token)
        reconnected = await _command(
            replacement,
            "reconnect",
            {"game_session_id": game_id},
        )
        assert reconnected["ok"]
        async with httpx.AsyncClient(base_url=running_server.http_url) as client:
            response = await client.get(prepare["payload"]["media_url"])
        assert response.status_code == 404
        controller = running_server.app.state.game_controller
        assert controller.game_engine.state is GameState.ROUND_COMPLETE
        assert controller.media_capabilities.active_count == 0
    finally:
        await songmaster.close()
        await contestant.close()
        if replacement is not None:
            await replacement.close()


@pytest.mark.asyncio
async def test_contestant_disconnect_reaches_controller_and_voids_playback(
    running_server: RunningServer,
) -> None:
    songmaster, contestant, _, contestant_token, _ = await _create_two_player_game(
        running_server
    )
    try:
        assert (
            await _command(
                contestant,
                "set_audio_preference",
                {"audio_enabled": True},
            )
        )["ok"]
        assert (
            await _command(
                contestant,
                "set_audio_capability",
                {"browser_audio_usable": True},
            )
        )["ok"]
        await _start_playing_round(
            running_server,
            songmaster,
            extra_ready=contestant,
        )
        await contestant.close()
        controller = running_server.app.state.game_controller
        await _eventually(
            lambda: controller.game_engine.state is GameState.ROUND_COMPLETE
        )
        stop = await _next_unsolicited(songmaster, message_type="stop_audio")
        assert stop["payload"]["reason"] == "playback_client_loss"
        game = controller.game_engine.active_game
        assert not game.members[contestant_token].connected
        assert game.last_voided_round.reason is RoundVoidReason.PLAYBACK_CLIENT_LOST
    finally:
        await songmaster.close()
        await contestant.close()


@pytest.mark.asyncio
async def test_abrupt_contestant_disconnect_reaches_controller(
    running_server: RunningServer,
) -> None:
    songmaster, contestant, _, contestant_token, _ = await _create_two_player_game(
        running_server
    )
    try:
        contestant.transport.abort()
        controller = running_server.app.state.game_controller
        await _eventually(
            lambda: (
                not controller.game_engine.active_game.members[
                    contestant_token
                ].connected
            )
        )
    finally:
        await songmaster.close()
        await contestant.close()


@pytest.mark.asyncio
async def test_songmaster_disconnect_and_timely_reconnect_restore_authority(
    running_server: RunningServer,
) -> None:
    songmaster, contestant, token, _, game_id = await _create_two_player_game(
        running_server
    )
    reconnected: ClientConnection | None = None
    try:
        await songmaster.close()
        controller = running_server.app.state.game_controller
        await _eventually(
            lambda: controller.game_engine.active_game.songmaster_recovery is not None
        )

        reconnected, _ = await _connect(running_server)
        await _identity(reconnected, token)
        response = await _command(
            reconnected,
            "reconnect",
            {"game_session_id": game_id},
        )
        assert response["ok"] is True
        game = controller.game_engine.active_game
        assert game.songmaster_recovery is None
        assert game.songmaster_browser_token == token
        assert game.songmaster.connected
    finally:
        await songmaster.close()
        await contestant.close()
        if reconnected is not None:
            await reconnected.close()


@pytest.mark.asyncio
async def test_unexpected_failure_is_generic_and_contains_no_traceback(
    running_server: RunningServer,
) -> None:
    websocket, _ = await _connect(running_server)
    try:
        await _identity(websocket)

        async def explode(_request):
            raise RuntimeError("sensitive server detail")

        running_server.app.state.game_controller.submit_request = explode
        running_server.app.state.game_controller.submit_membership_request = explode
        response = await _command(
            websocket,
            "create_game",
            {"display_name": "Alice"},
        )
        serialized = json.dumps(response)
        assert response["error"]["code"] == "internal_error"
        assert "sensitive server detail" not in serialized
        assert "Traceback" not in serialized
    finally:
        await websocket.close()


@pytest.mark.asyncio
async def test_initial_snapshots_and_join_broadcast_use_safe_public_ids(
    running_server: RunningServer,
) -> None:
    songmaster, _ = await _connect(running_server)
    contestant, _ = await _connect(running_server)
    songmaster_token = await _identity(songmaster)
    contestant_token = await _identity(contestant)
    try:
        created = await _command(
            songmaster,
            "create_game",
            {"display_name": "Songmaster"},
        )
        creator_state = await _next_state_after(songmaster)
        creator_payload = creator_state["payload"]
        assert creator_state["type"] == "state_snapshot"
        assert creator_payload["state"] == "lobby"
        assert creator_payload["recipient"]["is_songmaster"] is True
        creator_public_id = creator_payload["recipient"]["public_participant_id"]
        assert creator_public_id == created["result"]["public_participant_id"]

        await _command(
            contestant,
            "join_game",
            {
                "display_name": "Contestant",
            },
        )
        joined_state = await _next_state_after(contestant)
        creator_update = await _next_state_after(
            songmaster,
            creator_payload["revision"],
        )
        joined_payload = joined_state["payload"]
        assert creator_update["payload"]["revision"] == joined_payload["revision"]
        participant_ids = {
            item["public_participant_id"] for item in joined_payload["participants"]
        }
        assert len(participant_ids) == 2
        assert creator_public_id in participant_ids
        serialized = json.dumps((joined_payload, creator_update["payload"]))
        assert songmaster_token not in serialized
        assert contestant_token not in serialized

        impersonation, _ = await _connect(running_server)
        try:
            await _identity(impersonation, creator_public_id)
            rejected = await _command(
                impersonation,
                "reconnect",
                {"game_session_id": created["result"]["game_session_id"]},
            )
            assert rejected["error"]["code"] == "invalid_membership"
        finally:
            await impersonation.close()
    finally:
        await songmaster.close()
        await contestant.close()


@pytest.mark.asyncio
async def test_public_id_songmaster_transfer_updates_every_recipient(
    running_server: RunningServer,
) -> None:
    songmaster, contestant, _, _, _ = await _create_two_player_game(running_server)
    try:
        songmaster_initial = await _next_state_after(songmaster)
        contestant_initial = await _next_state_after(contestant)
        if (
            songmaster_initial["payload"]["revision"]
            < contestant_initial["payload"]["revision"]
        ):
            songmaster_initial = await _next_state_after(
                songmaster,
                songmaster_initial["payload"]["revision"],
            )
        contestant_id = contestant_initial["payload"]["recipient"][
            "public_participant_id"
        ]
        unauthorized = await _command(
            contestant,
            "transfer_songmaster",
            {"recipient_public_participant_id": contestant_id},
        )
        assert unauthorized["error"]["code"] == "not_songmaster"

        transferred = await _command(
            songmaster,
            "transfer_songmaster",
            {"recipient_public_participant_id": contestant_id},
        )
        assert transferred["ok"] is True
        songmaster_update = await _next_state_after(
            songmaster,
            songmaster_initial["payload"]["revision"],
        )
        contestant_update = await _next_state_after(
            contestant,
            contestant_initial["payload"]["revision"],
        )
        assert songmaster_update["payload"]["recipient"]["is_songmaster"] is False
        assert contestant_update["payload"]["recipient"]["is_songmaster"] is True
        assert (
            contestant_update["payload"]["songmaster_public_participant_id"]
            == contestant_id
        )
    finally:
        await songmaster.close()
        await contestant.close()


@pytest.mark.asyncio
@pytest.mark.parametrize("songmaster_wins", [False, True])
async def test_pre_reveal_payloads_are_secret_and_provisional_score_replaces(
    running_server: RunningServer,
    songmaster_wins: bool,
) -> None:
    songmaster, contestant, _, contestant_token, game_id = await _create_two_player_game(
        running_server
    )
    try:
        await _next_state_after(songmaster)
        await _next_state_after(contestant)
        round_id, _ = await _start_playing_round(
            running_server,
            songmaster,
            include_second_track=True,
            composite=True,
        )
        songmaster_playing = await _next_state_after(songmaster, state="playing")
        contestant_playing = await _next_state_after(contestant, state="playing")
        pre_reveal = json.dumps(
            (songmaster_playing["payload"], contestant_playing["payload"])
        )
        assert "Secret Artist" not in pre_reveal
        assert "Secret Title" not in pre_reveal
        assert "Inspected Artist" not in pre_reveal
        assert "Inspected Title" not in pre_reveal
        assert "private/" not in pre_reveal
        assert ".mp3" not in pre_reveal

        buzzer = songmaster if songmaster_wins else contestant
        assert (await _command(buzzer, "buzz", {"round_id": round_id}))["ok"]
        songmaster_awaiting = await _next_state_after(
            songmaster,
            state="awaiting_reveal",
        )
        contestant_awaiting = await _next_state_after(
            contestant,
            state="awaiting_reveal",
        )
        winner_view = songmaster_awaiting if songmaster_wins else contestant_awaiting
        winner_id = winner_view["payload"]["recipient"]["public_participant_id"]
        assert (
            songmaster_awaiting["payload"]["current_round"][
                "buzzer_public_participant_id"
            ]
            == winner_id
        )
        assert (
            contestant_awaiting["payload"]["current_round"][
                "buzzer_public_participant_id"
            ]
            == winner_id
        )
        awaiting_payloads = json.dumps(
            (songmaster_awaiting["payload"], contestant_awaiting["payload"])
        )
        assert "Secret Artist" not in awaiting_payloads
        assert "Secret Title" not in awaiting_payloads
        assert "Later Artist" not in awaiting_payloads
        assert "Later Title" not in awaiting_payloads
        unauthorized = await _command(contestant, "reveal", {"round_id": round_id})
        assert unauthorized["error"]["code"] == "not_songmaster"
        stale = await _command(songmaster, "reveal", {"round_id": str(uuid4())})
        assert stale["error"]["code"] == "illegal_state"

        await contestant.close()
        contestant, _ = await _connect(running_server)
        await _identity(contestant, contestant_token)
        assert (await _command(contestant, "reconnect", {"game_session_id": game_id}))["ok"]
        resumed = await _next_state_after(contestant, state="awaiting_reveal")
        assert resumed["type"] == "state_snapshot"
        assert resumed["payload"]["current_round"] == contestant_awaiting["payload"]["current_round"]
        assert resumed["payload"]["displayed_song"]["artist"] is None

        game = running_server.controllers[0].game_engine.active_game
        assert game.deck_pointer == 0
        assert (await _command(songmaster, "reveal", {"round_id": round_id}))["ok"]
        scoring = await _next_state_after(songmaster, state="scoring")
        contestant_scoring = await _next_state_after(contestant, state="scoring")
        revealed_answer = (
            scoring["payload"]["current_round"]["artist"],
            scoring["payload"]["current_round"]["title"],
        )
        assert revealed_answer in {
            ("Secret Artist", "Secret Title"),
            ("Later Artist", "Later Title"),
        }
        assert scoring["payload"]["displayed_song"] == contestant_scoring["payload"]["displayed_song"]
        assert scoring["payload"]["current_round"]["provisional_scoring_choice"] is None
        duplicate_reveal = await _command(songmaster, "reveal", {"round_id": round_id})
        assert duplicate_reveal["error"]["code"] == "illegal_state"
        assert game.deck_pointer == 0

        unauthorized = await _command(
            contestant,
            "select_score",
            {"round_id": round_id, "scoring_choice": "both"},
        )
        assert unauthorized["error"]["code"] == "not_songmaster"
        unauthorized = await _command(
            contestant, "accept_score", {"round_id": round_id, "scoring_choice": "both"},
        )
        assert unauthorized["error"]["code"] == "not_songmaster"

        assert (
            await _command(
                songmaster,
                "select_score",
                {"round_id": round_id, "scoring_choice": "both"},
            )
        )["ok"]
        both = await _next_state_after(
            contestant,
            contestant_scoring["payload"]["revision"],
            state="scoring",
        )
        both_row = next(
            item
            for item in both["payload"]["participants"]
            if item["public_participant_id"] == winner_id
        )
        assert both_row["committed_score"] == 0
        assert both_row["provisional_score"] > 0

        # Reconnection restores a selected score from the authoritative snapshot.
        await contestant.close()
        contestant, _ = await _connect(running_server)
        await _identity(contestant, contestant_token)
        assert (await _command(contestant, "reconnect", {"game_session_id": game_id}))["ok"]
        resumed = await _next_state_after(contestant, state="scoring")
        assert resumed["type"] == "state_snapshot"
        assert resumed["payload"]["current_round"] == both["payload"]["current_round"]

        elapsed = game.round_termination.buzz_elapsed_seconds
        actual_round = game.active_round
        revision = resumed["payload"]["revision"]
        for choice in (ScoringChoice.TITLE, ScoringChoice.NEITHER):
            assert (
                await _command(
                    songmaster, "select_score", {"round_id": round_id, "scoring_choice": choice.value},
                )
            )["ok"]
            selected = await _next_state_after(contestant, revision, state="scoring")
            revision = selected["payload"]["revision"]
            assert selected["payload"]["current_round"]["provisional_points"] == calculate_points(
                choice, actual_round.playback_duration_seconds,
                actual_round.speed_bonus_plateau_percent / Decimal(100), elapsed,
            )

        assert (
            await _command(
                songmaster,
                "select_score",
                {"round_id": round_id, "scoring_choice": "artist"},
            )
        )["ok"]
        artist = await _next_state_after(
            contestant,
            revision,
            state="scoring",
        )
        artist_row = next(
            item
            for item in artist["payload"]["participants"]
            if item["public_participant_id"] == winner_id
        )
        assert 0 < artist_row["provisional_score"] < both_row["provisional_score"]
        assert artist_row["effective_score"] == artist_row["provisional_score"]
        assert artist_row["effective_score"] == calculate_points(
            ScoringChoice.ARTIST, actual_round.playback_duration_seconds,
            actual_round.speed_bonus_plateau_percent / Decimal(100), elapsed,
        )
        assert game.deck_pointer == 0

        assert (
            await _command(
                songmaster,
                "accept_score",
                {"round_id": round_id, "scoring_choice": "artist"},
            )
        )["ok"]
        committed = await _next_state_after(
            contestant,
            artist["payload"]["revision"],
            state="round_complete",
        )
        committed_row = next(
            item
            for item in committed["payload"]["participants"]
            if item["public_participant_id"] == winner_id
        )
        assert committed_row["committed_score"] == artist_row["effective_score"]
        assert committed_row["provisional_score"] == 0
        assert game.deck_pointer == 1
        assert len(game.completed_rounds) == 1
        completed_result = committed["payload"]["current_round"]["completed_result"]
        assert completed_result["buzzer_public_participant_id"] == winner_id
        assert completed_result["awarded_points"] == committed_row["committed_score"]
        replay = await _command(
            songmaster, "accept_score", {"round_id": round_id, "scoring_choice": "both"},
        )
        assert replay["error"]["code"] == "illegal_state"
        assert game.deck_pointer == 1
        assert len(game.completed_rounds) == 1
        assert (
            committed["payload"]["current_round"]["scoring_correction_round_id"]
            == round_id
        )
        assert (
            committed["payload"]["current_round"]["buzzer_public_participant_id"]
            == winner_id
        )
        assert (
            "correct_score"
            not in committed["payload"]["recipient"]["available_songmaster_operations"]
        )

        songmaster_complete = await _next_state_after(
            songmaster,
            state="round_complete",
        )
        assert songmaster_complete["payload"]["current_round"]["completed_result"] == completed_result
        assert (
            "correct_score"
            in songmaster_complete["payload"]["recipient"][
                "available_songmaster_operations"
            ]
        )

        assert (
            await _command(
                songmaster,
                "correct_score",
                {"round_id": round_id, "scoring_choice": "both"},
            )
        )["ok"]
        corrected = await _next_state_after(
            contestant,
            committed["payload"]["revision"],
            state="round_complete",
        )
        corrected_row = next(
            item
            for item in corrected["payload"]["participants"]
            if item["public_participant_id"] == winner_id
        )
        assert corrected_row["committed_score"] > committed_row["committed_score"]

        assert (
            await _command(
                songmaster,
                "correct_score",
                {"round_id": round_id, "scoring_choice": "neither"},
            )
        )["ok"]
        zeroed = await _next_state_after(
            contestant,
            corrected["payload"]["revision"],
            state="round_complete",
        )
        zeroed_row = next(
            item
            for item in zeroed["payload"]["participants"]
            if item["public_participant_id"] == winner_id
        )
        assert zeroed_row["committed_score"] == 0

        assert (
            await _command(
                songmaster,
                "correct_score",
                {"round_id": round_id, "scoring_choice": "both"},
            )
        )["ok"]
        restored = await _next_state_after(
            contestant,
            zeroed["payload"]["revision"],
            state="round_complete",
        )
        restored_row = next(
            item
            for item in restored["payload"]["participants"]
            if item["public_participant_id"] == winner_id
        )
        assert restored_row["committed_score"] == corrected_row["committed_score"]

        unauthorized_correction = await _command(
            contestant,
            "correct_score",
            {"round_id": round_id, "scoring_choice": "artist"},
        )
        assert unauthorized_correction["error"]["code"] == "not_songmaster"

        contestant_id = restored["payload"]["recipient"]["public_participant_id"]
        assert (
            await _command(
                songmaster, "transfer_songmaster", {"recipient_public_participant_id": contestant_id},
            )
        )["ok"]
        next_preparation = await _command(contestant, "play_song")
        assert next_preparation["ok"] is True
        preparation_id = next_preparation["result"]["preparation_id"]
        assert (
            await _command(
                songmaster,
                "audio_preparation_ready",
                {"preparation_id": preparation_id},
            )
        )["ok"]
        next_playing = await _next_state_after(
            contestant,
            restored["payload"]["revision"],
            state="playing",
        )
        assert (
            next_playing["payload"]["current_round"]["buzzer_public_participant_id"]
            is None
        )
        assert (
            next_playing["payload"]["current_round"]["scoring_correction_round_id"]
            is None
        )
        next_payload = json.dumps(next_playing["payload"])
        assert "Secret Artist" not in next_payload
        assert "Secret Title" not in next_payload
        assert "Later Artist" not in next_payload
        assert "Later Title" not in next_payload
        stale_correction = await _command(
            songmaster,
            "correct_score",
            {"round_id": round_id, "scoring_choice": "artist"},
        )
        assert stale_correction["error"]["code"] == "illegal_state"

        next_round_id = next_playing["payload"]["current_round"]["round_id"]
        assert (await _command(contestant, "buzz", {"round_id": next_round_id}))["ok"]
        stale_reveal = await _command(contestant, "reveal", {"round_id": round_id})
        assert stale_reveal["error"]["code"] == "illegal_state"
        reveal = {"round_id": next_round_id}
        assert (await _command(songmaster, "reveal", reveal))["error"]["code"] == "not_songmaster"
        assert (await _command(contestant, "reveal", reveal))["ok"]
        zero = {"round_id": next_round_id, "scoring_choice": "neither"}
        assert (await _command(songmaster, "accept_score", zero))["error"]["code"] == "not_songmaster"
        assert (await _command(contestant, "select_score", zero))["ok"]
        assert (await _command(contestant, "accept_score", zero))["ok"]
        assert game.last_completed_round.awarded_points == 0
        assert game.deck_pointer == 2
    finally:
        await songmaster.close()
        await contestant.close()


@pytest.mark.asyncio
@pytest.mark.parametrize("surrender", [False, True])
async def test_mid_round_join_and_reconnect_have_recipient_specific_eligibility(
    running_server: RunningServer, surrender: bool,
) -> None:
    (
        songmaster,
        contestant,
        _,
        contestant_token,
        game_id,
    ) = await _create_two_player_game(running_server)
    third, _ = await _connect(running_server)
    replacement: ClientConnection | None = None
    try:
        await _next_state_after(songmaster)
        contestant_initial = await _next_state_after(contestant)
        original_public_id = contestant_initial["payload"]["recipient"][
            "public_participant_id"
        ]
        round_id, _ = await _start_playing_round(running_server, songmaster)
        payload = {"round_id": round_id}
        if surrender:
            assert (await _command(contestant, "surrender", payload))["ok"]
        await _identity(third)
        assert (
            await _command(
                third,
                "join_game",
                {"display_name": "Late Player"},
            )
        )["ok"]
        late_snapshot = await _next_state_after(third, state="playing")
        assert late_snapshot["payload"]["recipient"]["eligible_to_buzz"] is False
        counts = late_snapshot["payload"]["current_round"]
        assert counts["eligible_connected_count"] == 2
        assert counts["surrendered_count"] == int(surrender)
        assert not (await _command(third, "surrender", payload))["ok"]
        late_elapsed = late_snapshot["payload"]["playback_elapsed_seconds"]
        duration = late_snapshot["payload"]["scoring"]["duration_seconds"]
        assert 0 <= late_elapsed < duration

        await contestant.close()
        controller = running_server.app.state.game_controller
        await _eventually(
            lambda: (
                not controller.game_engine.active_game.members[
                    contestant_token
                ].connected
            )
        )
        replacement, _ = await _connect(running_server)
        await _identity(replacement, contestant_token)
        assert (
            await _command(
                replacement,
                "reconnect",
                {"game_session_id": game_id},
            )
        )["ok"]
        resumed = await _next_state_after(replacement, state="playing")
        assert resumed["payload"]["recipient"]["eligible_to_buzz"] is not surrender
        assert resumed["payload"]["recipient"]["surrendered"] is surrender
        if surrender:
            assert not (await _command(replacement, "buzz", payload))["ok"]
            assert not (await _command(replacement, "surrender", payload))["ok"]
        elapsed = resumed["payload"]["playback_elapsed_seconds"]
        assert late_elapsed < elapsed < duration
        active_round = controller.game_engine.active_game.active_round
        assert elapsed <= (
            controller.game_engine.monotonic_time()
            - active_round.playback_started_monotonic
        )
        assert (
            resumed["payload"]["recipient"]["public_participant_id"]
            == original_public_id
        )
    finally:
        await songmaster.close()
        await contestant.close()
        await third.close()
        if replacement is not None:
            await replacement.close()


@pytest.mark.asyncio
async def test_disconnect_recovery_and_cancel_emit_authoritative_updates(
    running_server: RunningServer,
) -> None:
    (
        songmaster,
        contestant,
        songmaster_token,
        _,
        game_id,
    ) = await _create_two_player_game(running_server)
    replacement: ClientConnection | None = None
    try:
        await _next_state_after(songmaster)
        contestant_initial = await _next_state_after(contestant)
        await songmaster.close()
        recovery = await _next_state_after(
            contestant,
            contestant_initial["payload"]["revision"],
            state="lobby",
        )
        assert recovery["payload"]["suspended_for_songmaster_recovery"] is True
        assert recovery["payload"]["recovery"]["grace_deadline"].endswith("Z")

        replacement, _ = await _connect(running_server)
        await _identity(replacement, songmaster_token)
        assert (
            await _command(
                replacement,
                "reconnect",
                {"game_session_id": game_id},
            )
        )["ok"]
        recovered = await _next_state_after(replacement, state="lobby")
        assert recovered["payload"]["suspended_for_songmaster_recovery"] is False
        assert recovered["payload"]["last_recovery_outcome"]["resolution"] == (
            "original_reconnected"
        )

        assert (await _command(replacement, "cancel_game", {"game_session_id": game_id}))["ok"]
        invalidated = await _next_state_after(
            contestant,
            recovery["payload"]["revision"],
            state="no_game",
        )
        assert invalidated["payload"]["active"] is False
        assert invalidated["payload"]["game_session_id"] == game_id
    finally:
        await songmaster.close()
        await contestant.close()
        if replacement is not None:
            await replacement.close()


@pytest.mark.asyncio
async def test_finished_member_reconnect_receives_final_standings_snapshot(
    running_server: RunningServer,
) -> None:
    (
        songmaster,
        contestant,
        _,
        contestant_token,
        game_id,
    ) = await _create_two_player_game(running_server)
    replacement: ClientConnection | None = None
    try:
        await _next_state_after(songmaster)
        await _next_state_after(contestant)
        playlist_id = _add_secret_playlist(running_server)
        assert (
            await _command(
                songmaster,
                "select_playlist",
                {"playlist_id": playlist_id},
            )
        )["ok"]
        assert (await _command(songmaster, "start_game"))["ok"]
        assert (await _command(songmaster, "end_game", {"game_session_id": game_id}))["ok"]
        finished = await _next_state_after(contestant, state="finished")
        assert len(finished["payload"]["final_standings"]) == 2

        await contestant.close()
        controller = running_server.app.state.game_controller
        await _eventually(
            lambda: (
                not controller.game_engine.active_game.members[
                    contestant_token
                ].connected
            )
        )
        replacement, _ = await _connect(running_server)
        await _identity(replacement, contestant_token)
        assert (
            await _command(
                replacement,
                "reconnect",
                {"game_session_id": game_id},
            )
        )["ok"]
        snapshot = await _next_state_after(replacement, state="finished")
        assert snapshot["type"] == "state_snapshot"
        assert snapshot["payload"]["finished"] is True
        assert (
            snapshot["payload"]["final_standings"]
            == finished["payload"]["final_standings"]
        )
    finally:
        await songmaster.close()
        await contestant.close()
        if replacement is not None:
            await replacement.close()


@pytest.mark.asyncio
@pytest.mark.parametrize("solo", [False, True])
async def test_start_game_projects_initial_gameplay_and_restores_membership(
    running_server: RunningServer, solo: bool
) -> None:
    host, _ = await _connect(running_server)
    host_token = await _identity(host)
    created = await _command(host, "create_game", {"display_name": "hOST"})
    game_id = created["result"]["game_session_id"]
    guest = None
    replacement = None
    former_host = None
    try:
        if not solo:
            guest, _ = await _connect(running_server)
            await _identity(guest)
            assert (await _command(guest, "join_game", {"display_name": "gUESt"}))["ok"]

        missing = await _command(host, "start_game")
        assert missing["error"]["code"] == "no_playlist_selected"

        playlist_id = _add_secret_playlist(running_server)
        assert (await _command(host, "select_playlist", {"playlist_id": playlist_id}))[
            "ok"
        ]
        settings = {
            "playback_offset_seconds": 30,
            "playback_duration_seconds": 121,
            "speed_bonus_plateau_percent": 10,
        }
        assert (await _command(
            host, "set_game_settings", {**settings, "confirmed_warnings": ["majority_ineligible"]}
        ))["result"]["applied"]
        assert not (await _command(host, "start_game"))["ok"]
        assert running_server.controllers[0].game_engine.state is GameState.LOBBY
        settings["playback_duration_seconds"] = 30
        assert (await _command(host, "set_game_settings", settings))["ok"]
        if guest is not None:
            rejected = await _command(guest, "start_game")
            assert rejected["error"]["code"] == "not_songmaster"
            assert running_server.controllers[0].game_engine.state is GameState.LOBBY

        assert (await _command(host, "start_game"))["ok"]
        host_state = (await _next_state_after(host, state="round_complete"))["payload"]
        states = [host_state]
        if guest is not None:
            denied = await _command(guest, "play_song")
            assert denied["error"]["code"] == "not_songmaster"
            states.append(
                (await _next_state_after(guest, state="round_complete"))["payload"]
            )
        for state in states:
            assert state["revision"] == host_state["revision"]
            assert state["displayed_song"] is None
            assert state["current_round"]["has_played_song"] is False
            assert state["participants"] == host_state["participants"]
            assert state["scoreboard_order"] == [
                entry["public_participant_id"] for entry in state["participants"]
            ]
            assert all(entry["committed_score"] == 0 for entry in state["participants"])
            assert "Secret Artist" not in json.dumps(state)
            assert "Secret Title" not in json.dumps(state)
            assert "relative_path" not in json.dumps(state)
        assert [entry["display_name"] for entry in host_state["participants"]] == (
            ["hOST"] if solo else ["hOST", "gUESt"]
        )
        assert "cancel_game" in host_state["recipient"]["available_songmaster_operations"]
        assert host_state["recipient"]["is_songmaster"] is True
        assert host_state["participants"][0]["is_songmaster"] is True
        if guest is not None:
            assert states[1]["recipient"]["is_songmaster"] is False
            assert states[1]["recipient"]["available_songmaster_operations"] == []

        replacement, _ = await _connect(running_server)
        assert await _identity(replacement, host_token) == host_token
        assert (await _command(replacement, "reconnect", {"game_session_id": game_id}))[
            "ok"
        ]
        snapshot = await _next_state_after(replacement, state="round_complete")
        assert snapshot["type"] == "state_snapshot"
        assert snapshot["payload"]["displayed_song"] is None
        assert snapshot["payload"]["recipient"]["is_songmaster"] is True

        if guest is not None:
            guest_id = states[1]["recipient"]["public_participant_id"]
            assert (await _command(
                replacement, "transfer_songmaster", {"recipient_public_participant_id": guest_id}
            ))["ok"]
            denied = await _command(replacement, "cancel_game", {"game_session_id": game_id})
            assert denied["error"]["code"] == "not_songmaster"

            former_host, _ = await _connect(running_server)
            await _identity(former_host, host_token)
            assert (await _command(
                former_host, "reconnect", {"game_session_id": game_id}
            ))["ok"]
            reconnected = await _next_state_after(former_host, state="round_complete")
            assert reconnected["payload"]["recipient"]["available_songmaster_operations"] == []
            denied = await _command(former_host, "cancel_game", {"game_session_id": game_id})
            assert denied["error"]["code"] == "not_songmaster"
            assert (await _command(guest, "cancel_game", {"game_session_id": game_id}))["ok"]
            invalidated = await _next_state_after(former_host, state="no_game")
            assert invalidated["payload"]["active"] is False
            assert invalidated["payload"]["game_session_id"] == game_id
            assert running_server.controllers[0].game_engine.active_game is None
    finally:
        for connection in (former_host, replacement, guest, host):
            if connection is not None:
                await connection.close()


@pytest.mark.asyncio
@pytest.mark.parametrize("action", ["finish_game", "end_playing", "end_scoring", "end_lobby", "end_lobby_selected", "discard"])
async def test_completion_lifecycle_over_websocket(
    running_server: RunningServer, action: str,
) -> None:
    host, guest, _, _, game_id = await _create_two_player_game(running_server)
    scope = {"game_session_id": game_id}
    database = running_server.app.state.database_engine
    controller = running_server.app.state.game_controller
    try:
        lobby = await _next_state_after(host, state="lobby")
        assert "end_game" in lobby["payload"]["recipient"]["available_songmaster_operations"]
        assert (await _command(host, "close_game", scope))["error"]["code"] == "illegal_state"

        if action == "discard":
            assert (await _command(host, "cancel_game", scope))["ok"]
            assert (await _next_state_after(guest, state="no_game"))["payload"]["active"] is False
            assert not list_completed_games(database)
            return

        points = 0
        if action == "end_lobby_selected":
            playlist_id = _add_secret_playlist(running_server, composite=True)
            assert (await _command(host, "select_playlist", {"playlist_id": playlist_id}))["ok"]
        if not action.startswith("end_lobby"):
            round_id, _ = await _start_playing_round(running_server, host, composite=True)
            for playlist in list_playlists(database):
                delete_playlist(database, playlist.playlist_id)
            playing = await _next_state_after(host, state="playing")
            assert "end_game" in playing["payload"]["recipient"]["available_songmaster_operations"]
            assert controller.playback_timeout_active
            assert (await _command(guest, "end_game", scope))["error"]["code"] == "not_songmaster"
            assert controller.playback_timeout_active
            if action != "end_playing":
                assert (await _command(guest, "buzz", {"round_id": round_id}))["ok"]
                assert (await _command(host, "reveal", {"round_id": round_id}))["ok"]
                selected = {"round_id": round_id, "scoring_choice": "both"}
                assert (await _command(host, "select_score", selected))["ok"]
                scoring = await _next_state_after(host, state="scoring")
                assert "end_game" in scoring["payload"]["recipient"]["available_songmaster_operations"]
                if action == "finish_game":
                    assert (await _command(host, "accept_score", selected))["ok"]
                    complete = (await _next_state_after(host, state="round_complete", revision=scoring["payload"]["revision"]))["payload"]
                    assert complete["deck"]["exhausted"]
                    assert complete["displayed_song"]["artist"]
                    assert complete["current_round"]["scoring_correction_round_id"] == round_id
                    operations = complete["recipient"]["available_songmaster_operations"]
                    assert {"finish_game", "correct_score"} <= set(operations)
                    assert "play_song" not in operations
                    assert (await _command(host, "play_song"))["error"]["code"] == "illegal_state"
                    assert (await _command(guest, "finish_game", scope))["error"]["code"] == "not_songmaster"
                    assert not list_completed_games(database)
                    assert (await _command(host, "correct_score", {
                        "round_id": round_id, "scoring_choice": "artist",
                    }))["ok"]
                    points = controller.game_engine.active_game.last_completed_round.awarded_points

        operation = "finish_game" if action == "finish_game" else "end_game"
        assert (await _command(host, operation, {"game_session_id": str(uuid4())}))["error"]["code"] == "wrong_game"
        result = await _command(host, operation, scope)
        assert result["ok"]
        finished = (await _next_state_after(guest, state="finished"))["payload"]
        expected_reason = (
            GameEndReason.DECK_EXHAUSTED if action == "finish_game"
            else GameEndReason.SONGMASTER_ENDED_GAME
        )
        assert finished["end_reason"] == expected_reason.value
        assert finished["recipient"]["available_songmaster_operations"] == []
        standings = finished["final_standings"]
        assert [standing["score"] for standing in standings] == [points, 0]
        assert [standing["rank"] for standing in standings] == ([1, 2] if points else [1, 1])
        if points:
            assert standings[0]["public_participant_id"] == finished["recipient"]["public_participant_id"]
        assert not controller.playback_timeout_active
        if action == "end_playing":
            stop = await _next_unsolicited(host, message_type="stop_audio")
            assert stop["payload"]["reason"] == "game_termination"

        history = get_completed_game_history(database, UUID(game_id))
        assert history is not None
        assert history.end_reason is expected_reason
        if action.startswith("end_lobby"):
            assert history.started_at is None
            if action == "end_lobby_selected":
                assert history.selected_playlists[0].playlist_id == playlist_id
                assert history.deck_entries[0].outcome is HistoricalDeckOutcome.UNPLAYED
                assert history.deck_entries[0].artist == "Secret Artist"
            else:
                assert not history.deck_entries and not history.selected_playlists
        elif action == "finish_game":
            assert history.selected_playlists[0].playlist_name == "Composite Playlist"
            assert history.selected_playlists[0].playlist_song_count == 1
            assert history.deck_entries[0].outcome is HistoricalDeckOutcome.COMPLETED
            assert history.deck_entries[0].awarded_points == points
            assert (await _command(host, "correct_score", selected))["error"]["code"] == "illegal_state"
        else:
            assert history.deck_entries[0].outcome is HistoricalDeckOutcome.VOIDED
            assert history.deck_entries[0].void_reason is RoundVoidReason.GAME_ENDED
            assert history.deck_entries[0].awarded_points is None
        assert (await _command(host, operation, scope))["error"]["code"] == "illegal_state"
        assert (await _command(host, "play_song"))["error"]["code"] == "illegal_state"
        assert (await _command(guest, "close_game", scope))["error"]["code"] == "not_songmaster"
        assert (await _command(host, "close_game", scope))["ok"]
        assert (await _next_state_after(guest, state="no_game"))["payload"]["active"] is False
        assert not (await _command(host, "close_game", scope))["ok"]
        assert len(list_completed_games(database)) == 1
        assert get_completed_game_history(database, UUID(game_id)) == history
    finally:
        await host.close()
        await guest.close()


@pytest.mark.asyncio
async def test_runtime_identity_routes_new_and_returning_players_across_games(
    running_server: RunningServer,
) -> None:
    host, walt, host_token, walt_token, first_id = await _create_two_player_game(running_server)
    windows, _ = await _connect(running_server)
    controller = running_server.controllers[0]
    try:
        assert (await _command(walt, "set_audio_preference", {"audio_enabled": True}))["ok"]
        round_id, _ = await _start_playing_round(running_server, host)
        await _next_unsolicited(host, message_type="prepare_audio")
        assert (await _command(walt, "buzz", {"round_id": round_id}))["ok"]
        assert (await _command(host, "reveal", {"round_id": round_id}))["ok"]
        assert (await _command(host, "accept_score", {
            "round_id": round_id, "scoring_choice": "both",
        }))["ok"]

        first = controller.game_engine.active_game
        former = first.members[walt_token]
        points = former.committed_score
        assert points > 0
        assert first.deck_pointer == 1
        await walt.close()
        await _eventually(lambda: not former.connected)
        walt, _ = await _connect(running_server)
        assert await _identity(walt, walt_token) == walt_token
        resumed = (await _command(walt, "resume_player"))["result"]
        assert resumed["public_participant_id"] == str(former.public_participant_id)
        assert (await _command(walt, "resume_player"))["result"] == resumed
        assert len(first.members) == 2
        assert former.committed_score == points
        assert first.deck_pointer == 1

        await _identity(windows)
        assert (await _command(windows, "identify_player", {"display_name": "Windows"}))["ok"]
        assert (await _command(windows, "resume_player"))["result"] == {"display_name": "Windows"}
        assert len(first.members) == 2
        assert (await _command(windows, "set_audio_capability", {
            "browser_audio_usable": True,
        }))["error"]["code"] == "membership_required"
        assert (await _command(windows, "join_game"))["ok"]
        assert len(first.members) == 3

        await walt.close()
        assert (await _command(host, "end_game", {"game_session_id": first_id}))["ok"]
        assert (await _command(host, "close_game", {"game_session_id": first_id}))["ok"]
        assert (await _command(host, "resume_player"))["result"] == {"display_name": "Songmaster"}
        second_id = (await _command(windows, "create_game"))["result"]["game_session_id"]
        assert first_id != second_id
        second = controller.game_engine.active_game
        assert second.selected_playlist_ids == first.selected_playlist_ids
        assert second.deck_pointer == 0
        assert not second.songmaster.audio_enabled
        assert (await _command(windows, "start_game"))["ok"]
        assert (await _command(host, "resume_player"))["ok"]
        assert (await _command(host, "set_audio_capability", {"browser_audio_usable": True}))["ok"]
        assert (await _command(windows, "play_song"))["ok"]
        prepare = (await _next_unsolicited(host, message_type="prepare_audio"))["payload"]
        prep_id = prepare["preparation_id"]
        # A host target from the previous game is already effective in this game.
        assert second.pending_audio_preparation.audio_target_browser_tokens == {host_token}
        assert (await _command(host, "audio_preparation_ready", {"preparation_id": prep_id}))["ok"]
        await _next_state_after(host, state="playing")

        walt, _ = await _connect(running_server)
        await _identity(walt, walt_token)
        fresh = (await _command(walt, "resume_player"))["result"]
        assert fresh["game_session_id"] == second_id
        assert fresh["public_participant_id"] != resumed["public_participant_id"]
        state = (await _next_state_after(walt, state="playing"))["payload"]
        assert state["recipient"]["eligible_to_buzz"] is False
        fresh_member = second.members[walt_token]
        assert fresh_member.committed_score == 0
        assert fresh_member.audio_enabled
        assert not fresh_member.browser_audio_usable
        assert former.committed_score == points
        assert second.songmaster.display_name == "Windows"
    finally:
        await host.close()
        await walt.close()
        await windows.close()


@pytest.mark.asyncio
async def test_recognized_browser_can_choose_a_new_name_after_cross_game_collision(
    running_server: RunningServer,
) -> None:
    original, _ = await _connect(running_server)
    current, _ = await _connect(running_server)
    engine = running_server.controllers[0].game_engine
    try:
        original_token = await _identity(original)
        first = (await _command(original, "create_game", {"display_name": "Alex"}))["result"]
        first_scope = {"game_session_id": first["game_session_id"]}
        assert (await _command(original, "end_game", first_scope))["ok"]
        assert (await _command(original, "close_game", first_scope))["ok"]
        await original.close()

        current_token = await _identity(current)
        second = (await _command(current, "create_game", {"display_name": "Alex"}))["result"]
        assert current_token != original_token
        assert second["game_session_id"] != first["game_session_id"]
        round_id, _ = await _start_playing_round(running_server, current)
        assert (await _command(current, "buzz", {"round_id": round_id}))["ok"]
        assert (await _command(current, "reveal", {"round_id": round_id}))["ok"]
        assert (await _command(current, "accept_score", {
            "round_id": round_id, "scoring_choice": "both",
        }))["ok"]
        game = engine.active_game
        alex = game.songmaster
        points = alex.committed_score
        assert points > 0

        await current.close()
        current, _ = await _connect(running_server)
        assert await _identity(current, current_token) == current_token
        resumed = (await _command(current, "resume_player"))["result"]
        assert resumed == {**second, "state": "round_complete"}
        assert game.songmaster is alex
        assert alex.committed_score == points

        original, _ = await _connect(running_server)
        assert await _identity(original, original_token) == original_token
        assert (await _command(original, "resume_player"))["error"]["code"] == "duplicate_player_name"
        assert (await _command(original, "reconnect", {
            "game_session_id": second["game_session_id"],
        }))["error"]["code"] == "invalid_membership"
        assert (await _command(original, "change_player", {
            "display_name": "Alecks",
        }))["error"]["code"] == "membership_required"
        assert (await _command(original, "identify_player", {
            "display_name": "  aLEX  ",
        }))["error"]["code"] == "duplicate_player_name"
        assert (await _command(original, "identify_player", {
            "display_name": "Alecks!",
        }))["error"]["code"] == "invalid_command"
        assert len(game.members) == 1

        identified = await _command(original, "identify_player", {"display_name": " Alecks "})
        assert identified["result"] == {"display_name": "Alecks"}
        assert len(game.members) == 1
        joined = (await _command(original, "join_game"))["result"]
        alecks = game.members[original_token]
        assert joined["public_participant_id"] == str(alecks.public_participant_id)
        assert joined["public_participant_id"] not in {
            first["public_participant_id"], second["public_participant_id"]
        }
        assert alecks.committed_score == 0
        assert joined["is_songmaster"] is False
        assert (await _command(original, "end_game", {
            "game_session_id": second["game_session_id"],
        }))["error"]["code"] == "not_songmaster"
        assert (await _command(original, "identify_player", {
            "display_name": "Another",
        }))["error"]["code"] == "player_switch_not_allowed"
        assert game.songmaster is game.members[current_token] is alex
        assert alex.connected
        assert alex.committed_score == points
    finally:
        await original.close()
        await current.close()


@pytest.mark.asyncio
@pytest.mark.parametrize("file_change", ["before_start", "before_first_play", "during_round", "after_round"])
async def test_play_song_rechecks_media_in_the_locked_deck(
    running_server: RunningServer, file_change: str,
) -> None:
    host, guest, _, _, game_id = await _create_two_player_game(running_server)
    controller = running_server.controllers[0]
    root = running_server.app.state.settings.music_root
    outside = root.parent / "outside.mp3"
    outside.touch()
    try:
        playlist_id = _add_secret_playlist(running_server, include_second_track=True)
        assert (await _command(host, "select_playlist", {"playlist_id": playlist_id}))["ok"]
        game = controller.game_engine.active_game
        deck = game.deck
        paths = [
            root / "private" / f"{entry.track.artist} - {entry.track.title}.mp3"
            for entry in deck
        ]
        first, second = paths
        first.unlink()
        first.symlink_to(outside)
        second.unlink()
        assert not (await _command(host, "start_game"))["ok"]
        assert controller.game_engine.state is GameState.LOBBY
        assert game.deck is deck
        assert game.deck_pointer == 0
        assert game.skipped_deck_entries == ()

        first.unlink()
        if file_change != "before_start":
            first.touch()
        second.touch()
        assert (await _command(host, "start_game"))["ok"]
        if file_change == "before_start":
            assert game.deck_pointer == 1
            assert game.skipped_deck_entries[0].reason is DeckSkipReason.MEDIA_UNAVAILABLE
        assert (await _command(host, "set_audio_preference", {"audio_enabled": True}))["ok"]
        assert (await _command(host, "set_audio_capability", {"browser_audio_usable": True}))["ok"]
        if file_change == "before_first_play":
            first.unlink()
            first.symlink_to(outside)

        played = await _command(host, "play_song")
        assert played["ok"]
        played_position = 2 if file_change in ("before_start", "before_first_play") else 1
        assert game.pending_audio_preparation.deck_entry is deck[played_position - 1]
        prepare = (await _next_unsolicited(host, message_type="prepare_audio"))["payload"]
        assert (await _command(host, "audio_preparation_ready", {
            "preparation_id": prepare["preparation_id"],
        }))["ok"]
        round_id = (await _next_state_after(host, state="playing"))["payload"]["current_round"]["round_id"]
        assert (await _command(guest, "buzz", {"round_id": round_id}))["ok"]
        assert (await _command(host, "reveal", {"round_id": round_id}))["ok"]
        if file_change == "during_round":
            second.unlink()
            second.symlink_to(outside)
        assert (await _command(host, "accept_score", {
            "round_id": round_id, "scoring_choice": "both",
        }))["ok"]

        if file_change == "after_round":
            assert not game.deck_exhausted
            second.unlink()
            exhausted = await _command(host, "play_song")
            assert exhausted["result"] == {"accepted": True, "state": "round_complete"}

        assert game.deck is deck
        assert game.deck_pointer == len(deck)
        assert game.deck_exhausted
        assert [skip.reason for skip in game.skipped_deck_entries] == [DeckSkipReason.MEDIA_UNAVAILABLE]
        skipped_position = 1 if played_position == 2 else 2
        assert game.skipped_deck_entries[0].original_position == skipped_position
        assert game.pending_audio_preparation is None
        assert not controller.preparation_timeout_active
        assert controller.game_engine.state is GameState.ROUND_COMPLETE
        assert (await _command(host, "correct_score", {
            "round_id": round_id, "scoring_choice": "artist",
        }))["ok"]
        assert (await _command(host, "finish_game", {"game_session_id": game_id}))["ok"]
        history = get_completed_game_history(running_server.app.state.database_engine, UUID(game_id))
        assert history.end_reason is GameEndReason.DECK_EXHAUSTED
        assert history.deck_entries[skipped_position - 1].skip_reason is DeckSkipReason.MEDIA_UNAVAILABLE
    finally:
        await host.close()
        await guest.close()


@pytest.mark.asyncio
async def test_admin_http_changes_do_not_mutate_live_game_or_history(
    running_server: RunningServer,
) -> None:
    database = running_server.app.state.database_engine
    root = _add_secret_playlist(running_server, include_second_track=True, composite=True)
    leaf = next(p.playlist_id for p in list_playlists(database) if p.playlist_id != root)
    good, other = get_playlist_tracks(database, leaf)
    host, guest, _, _, game_id = await _create_two_player_game(running_server)
    controller = running_server.controllers[0]
    playlists = "/api/admin/playlists"

    async with httpx.AsyncClient(base_url=running_server.http_url) as client:
        async def delete(playlist_id):
            path = f"{playlists}/{playlist_id}"
            preview = await client.get(f"{path}/deletion-impact")
            assert preview.status_code == 200
            response = await client.post(
                f"{path}/delete", json={"confirmed_fingerprint": preview.json()["fingerprint"]},
            )
            assert response.status_code == 200
            assert response.json() == {"playlist_id": playlist_id, "deleted": True}

        try:
            assert (await _command(host, "select_playlist", {"playlist_id": root}))["ok"]
            game = controller.game_engine.active_game
            assert game is not None and game.deck is not None and len(game.deck) == 2
            prepared = game.deck
            lobby_state = deepcopy(game)
            lobby_projection = controller.latest_projection

            root_path = f"{playlists}/{root}"
            state = (await client.get(root_path)).json()
            saved = await client.put(root_path, json={
                "name": "Renamed Composite", "description": "Private admin notes",
                "expected_fingerprint": state["fingerprint"],
                "direct_track_ids": [good.track_id], "direct_child_playlist_ids": [leaf],
            })
            assert saved.status_code == 200
            await delete(leaf)
            assert game.deck is prepared and game == lobby_state
            assert controller.latest_projection is lobby_projection

            public = await client.get("/api/playlists")
            assert public.json() == {
                "playlists": [{"playlist_id": root, "name": "Renamed Composite", "song_count": 1}],
            }
            assert (await _command(host, "select_playlist", {"playlist_id": root}))["ok"]
            assert game.deck is not prepared
            assert [entry.track.track_id for entry in game.deck] == [good.track_id]
            assert game.selected_playlist_snapshots[0].playlist_song_count == 1
            assert (await _command(host, "set_audio_preference", {"audio_enabled": True}))["ok"]
            assert (await _command(host, "set_audio_capability", {"browser_audio_usable": True}))["ok"]
            assert (await _command(host, "start_game"))["ok"]
            requested = await _command(host, "play_song")
            assert requested["ok"]
            assert (await _command(host, "audio_preparation_ready", {
                "preparation_id": requested["result"]["preparation_id"],
            }))["ok"]
            await _eventually(lambda: controller.game_engine.state is GameState.PLAYING)
            active_state = deepcopy(game)
            active_projection = controller.latest_projection

            # The stored catalog is visible to maintenance, while the live
            # projections for both participants still hide the active answer.
            catalog = await client.get("/api/admin/catalog")
            assert catalog.status_code == 200
            assert {track["artist"] for track in catalog.json()["tracks"]} == {good.artist, other.artist}
            for member in (host, guest):
                playing = await _next_state_after(member, state="playing")
                public_payload = json.dumps(playing)
                assert good.artist not in public_payload and good.title not in public_payload
                assert good.relative_path not in public_payload
            created = await client.post(playlists, json={
                "name": "During Playback", "direct_track_ids": [other.track_id],
                "direct_child_playlist_ids": [],
            })
            assert created.status_code == 201
            assert game == active_state and controller.latest_projection is active_projection

            round_id = str(game.active_round.round_id)
            assert (await _command(guest, "buzz", {"round_id": round_id}))["ok"]
            assert (await _command(host, "reveal", {"round_id": round_id}))["ok"]
            scoring = {"round_id": round_id, "scoring_choice": "both"}
            assert (await _command(host, "select_score", scoring))["ok"]
            assert (await _command(host, "accept_score", scoring))["ok"]
            between_rounds = controller.latest_projection
            assert controller.game_engine.state is GameState.ROUND_COMPLETE
            assert (await client.get(f"{root_path}/resolved")).status_code == 200
            assert controller.latest_projection is between_rounds
            assert (await _command(host, "finish_game", {"game_session_id": game_id}))["ok"]
            assert controller.game_engine.state is GameState.FINISHED
            finished = controller.latest_projection
            history = get_completed_game_history(database, UUID(game_id))
            assert history is not None and history.selected_playlists[0].playlist_id == root
            assert history.deck_entries[0].outcome is HistoricalDeckOutcome.COMPLETED

            await delete(root)
            assert get_completed_game_history(database, UUID(game_id)) == history
            assert controller.latest_projection is finished
            assert {track.track_id for track in list_tracks(database)} == {good.track_id, other.track_id}
            assert [p.name for p in list_playlists(database)] == ["During Playback"]
            assert (await _command(host, "close_game", {"game_session_id": game_id}))["ok"]
        finally:
            await host.close()
            await guest.close()


@pytest.mark.asyncio
async def test_admin_database_read_does_not_block_the_gameplay_fifo(
    running_server: RunningServer,
) -> None:
    engine = running_server.app.state.database_engine
    started = Event()
    release = Event()

    def pause_catalog_read(_connection, _cursor, statement, _parameters, _context, _many):
        if "FROM tracks ORDER BY tracks.relative_path" in statement:
            started.set()
            assert release.wait(5), "Administrative database work blocked the gameplay request"

    host, _ = await _connect(running_server)
    await _identity(host)
    event.listen(engine, "before_cursor_execute", pause_catalog_read)
    async with httpx.AsyncClient(base_url=running_server.http_url) as client:
        read_catalog = asyncio.create_task(client.get("/api/admin/catalog"))
        try:
            await _eventually(started.is_set)
            created = await _command(host, "create_game", {"display_name": "Host"})
            assert created["ok"]
            assert not read_catalog.done()
        finally:
            release.set()
            await host.close()
            event.remove(engine, "before_cursor_execute", pause_catalog_read)
        response = await read_catalog
        assert response.status_code == 200
        assert response.json() == {"tracks": [], "direct_playlist_counts": {}}


@pytest.mark.asyncio
@pytest.mark.parametrize("start_replacement", [False, True], ids=["lobby", "round_complete"])
async def test_discard_replay_cannot_discard_replacement_game(
    running_server: RunningServer, start_replacement: bool,
) -> None:
    host, _ = await _connect(running_server)
    controller = running_server.controllers[0]
    try:
        await _identity(host)
        first = await _command(host, "create_game", {"display_name": "Host"})
        first_scope = {"game_session_id": first["result"]["game_session_id"]}
        request_id = "discard-first-game"
        assert (await _command(host, "cancel_game", first_scope, request_id=request_id))["ok"]
        second = await _command(host, "create_game")
        second_scope = {"game_session_id": second["result"]["game_session_id"]}
        assert first_scope != second_scope
        expected = GameState.LOBBY
        if start_replacement:
            playlist = _add_secret_playlist(running_server)
            assert (await _command(host, "select_playlist", {"playlist_id": playlist}))["ok"]
            assert (await _command(host, "start_game"))["ok"]
            expected = GameState.ROUND_COMPLETE
        game = controller.game_engine.active_game
        projection = controller.latest_projection
        replayed = await _command(host, "cancel_game", first_scope, request_id=request_id)
        assert controller.game_engine.active_game is game, replayed
        assert controller.game_engine.state is expected
        assert controller.latest_projection is projection
        assert replayed["error"]["code"] == "wrong_game"
        for invalid in ({}, {"game_session_id": "invalid"}):
            assert (await _command(host, "cancel_game", invalid))["error"]["code"] == "invalid_command"
        assert (await _command(host, "cancel_game", second_scope))["ok"]
        assert not list_completed_games(running_server.app.state.database_engine)
    finally:
        await host.close()


@pytest.mark.asyncio
@pytest.mark.parametrize("phase", ["ready_collecting", "playing", "next_preparing", "next_playing"])
async def test_rejected_audio_failure_preserves_media_authorization(
    running_server: RunningServer, phase: str,
) -> None:
    host, guest, _, _, _ = await _create_two_player_game(running_server)
    controller = running_server.controllers[0]
    try:
        playlist_id = _add_secret_playlist(running_server, include_second_track=True)
        for socket in (host, guest):
            assert (await _command(socket, "set_audio_preference", {"audio_enabled": True}))["ok"]
            assert (await _command(socket, "set_audio_capability", {"browser_audio_usable": True}))["ok"]
        assert (await _command(host, "select_playlist", {"playlist_id": playlist_id}))["ok"]
        assert (await _command(host, "start_game"))["ok"]

        async def prepare():
            assert (await _command(host, "play_song"))["ok"]
            return [
                (await _next_unsolicited(socket, message_type="prepare_audio"))["payload"]
                for socket in (host, guest)
            ]

        def authorize(preparation):
            return controller.authorize_media_capability(preparation["media_url"].split("/")[-1])

        async def report(socket, status, preparation):
            result = await _command(socket, f"audio_preparation_{status}", {
                "preparation_id": preparation["preparation_id"],
            })
            assert result["ok"] and result["result"]["queued"]

        first, guest_first = await prepare()
        await report(host, "ready", first)
        if phase != "ready_collecting":
            await report(guest, "failed", guest_first)
            play = (await _next_unsolicited(host, message_type="play_audio"))["payload"]
            if phase.startswith("next_"):
                round_scope = {"round_id": play["round_id"]}
                assert (await _command(host, "buzz", round_scope))["ok"]
                assert (await _command(host, "reveal", round_scope))["ok"]
                assert (await _command(host, "accept_score", {
                    **round_scope, "scoring_choice": "neither",
                }))["ok"]
                current, guest_current = await prepare()
                if phase == "next_playing":
                    await report(host, "ready", current)
                    await report(guest, "ready", guest_current)
                    await _next_unsolicited(host, message_type="play_audio")
            else:
                current = first
        else:
            current = first

        capability = authorize(current)
        state = controller.game_engine.state
        projection = controller.latest_projection
        failures = len(controller.system_event_rejections)
        await report(host, "failed", first)
        await _eventually(lambda: len(controller.system_event_rejections) == failures + 1)
        assert controller.latest_projection is projection
        assert controller.game_engine.state is state
        assert authorize(current) == capability
        if phase.startswith("next_"):
            # A duplicate of the guest's previously accepted failure is stale too.
            guest_capability = authorize(guest_current)
            await report(guest, "failed", guest_first)
            await _eventually(lambda: len(controller.system_event_rejections) == failures + 2)
            assert authorize(guest_current) == guest_capability
    finally:
        await host.close()
        await guest.close()


@contextmanager
def _guard_music_library(root: Path):
    """Record attempts before raising, including probes swallowed by the caller."""
    attempts = []

    def guard(owner, name, *, inspector=False):
        original = getattr(owner, name)

        def checked(*args, **kwargs):
            target = args[0] if args else kwargs.get("file", kwargs.get("path"))
            if inspector or (
                isinstance(target, str | bytes | os.PathLike)
                and Path(os.fsdecode(target)).is_relative_to(root)
            ):
                attempts.append((name, str(target)))
                raise OSError("unexpected music access")
            return original(*args, **kwargs)

        patch.setattr(owner, name, checked)

    with pytest.MonkeyPatch.context() as patch:
        for owner in (builtins, io):
            guard(owner, "open")
        for name in ("open", "stat", "lstat", "access", "readlink", "listdir", "scandir", "walk"):
            guard(os, name)
        guard(os.path, "realpath")
        for name in ("resolve", "exists", "stat", "lstat", "is_symlink", "iterdir", "glob", "rglob", "open"):
            guard(Path, name)
        for name in ("resolve_music_path", "resolve_readable_music_file"):
            guard(media_paths, name, inspector=True)
        for name in ("extract_track_metadata", "_inspect_track_metadata", "MP3", "ID3"):
            guard(metadata, name, inspector=True)
        try:
            yield
        finally:
            assert not attempts, f"Music library probes: {attempts}"


def test_music_guard_detects_suppressed_probe(tmp_path: Path) -> None:
    root = tmp_path / "absent"
    with pytest.raises(AssertionError, match="stat"), _guard_music_library(root):
        # Simulate an unavailable-media handler swallowing the guard error.
        try:
            os.stat(root / "song.mp3")
        except OSError:
            pass


@pytest.mark.asyncio
async def test_database_only_preparation_over_websocket(running_server: RunningServer) -> None:
    server = running_server
    root = server.app.state.settings.music_root
    root.rmdir()
    db = server.app.state.database_engine
    tracks = import_tracks(db, [
        TrackMetadata(
            relative_path=Path(f"private/Hidden Artist - Secret {i}.mp3"),
            artist="Hidden Artist", title=f"Secret {i}", duration_seconds=180,
            file_size_bytes=10_000, metadata_source=MetadataSource.FILENAME,
            metadata_status=MetadataStatus.COMPLETE, media_status=MediaStatus.VALID,
        )
        for i in range(961)
    ])
    ids = {track.track_id for track in tracks}
    direct = create_playlist_with_composition(db, "Direct", track_ids=sorted(ids)).playlist.playlist_id
    composite = create_playlist_with_composition(
        db, "Composite", track_ids=[tracks[0].track_id], child_playlist_ids=[direct],
    ).playlist.playlist_id
    host, guest, _, _, game_id = await _create_two_player_game(server)
    engine = server.controllers[0].game_engine
    async with host, guest:
        game = engine.active_game
        for playlist_id in (direct, direct, composite, direct):
            previous = game.deck
            with _guard_music_library(root):
                result = await _command(host, "select_playlist", {"playlist_id": playlist_id})
            assert result["ok"] and "warning" not in result["result"]
            assert game.selected_playlist_ids == {playlist_id}
            assert game.deck is not previous and game.deck_pointer == 0
            assert len(game.deck) == 961 and {entry.track.track_id for entry in game.deck} == ids

        assert (await _command(host, "cancel_game", {"game_session_id": game_id}))["ok"]
        with _guard_music_library(root):
            created = await _command(host, "create_game")
        assert created["ok"]
        remembered = engine.active_game
        assert remembered is not game and remembered.selected_playlist_ids == {direct}
        deck = remembered.deck
        assert len(deck) == 961 and {entry.track.track_id for entry in deck} == ids
        assert not root.exists()
        assert not (await _command(host, "start_game"))["ok"]
        assert engine.state is GameState.LOBBY and remembered.deck is deck
        assert remembered.deck_pointer == 0 and not remembered.skipped_deck_entries


@pytest.mark.asyncio
async def test_reconnect_after_lost_selection_reply_restores_deck_without_replay(
    running_server: RunningServer,
) -> None:
    host, guest, token, _, game_id = await _create_two_player_game(running_server)
    engine = running_server.controllers[0].game_engine
    playlist_id = _add_secret_playlist(running_server)
    async with host, guest:
        await host.send(json.dumps({
            "version": 1, "request_id": "lost", "type": "select_playlist",
            "payload": {"playlist_id": playlist_id},
        }))
        await _eventually(lambda: engine.active_game.deck is not None)
        prepared = engine.active_game.deck
        await host.close()  # Drop the response without consuming it.
        await _eventually(lambda: engine.active_game.songmaster_recovery is not None)
        restored, _ = await _connect(running_server)
        async with restored:
            await _identity(restored, token)
            assert (await _command(restored, "reconnect", {"game_session_id": game_id}))["ok"]
            snapshot = await _next_state_after(restored, state="lobby")
            assert snapshot["payload"]["selected_playlist_ids"] == [playlist_id]
            assert "Secret Artist" not in json.dumps(snapshot)
            assert "Secret Title" not in json.dumps(snapshot)
            assert engine.active_game.deck is prepared
            assert (await _command(restored, "select_playlist", {"playlist_id": playlist_id}))["ok"]
            assert engine.active_game.deck is not prepared


def test_launcher_ignores_forwarded_peers(monkeypatch: pytest.MonkeyPatch) -> None:
    from who_sings_that.web.__main__ import main

    options = {}
    monkeypatch.setattr(uvicorn, "run", lambda app, **kwargs: options.update(kwargs))
    main()
    assert options["proxy_headers"] is False


@pytest.mark.asyncio
async def test_notify_only_new_memberships(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from who_sings_that.web import notifications

    cli = tmp_path / "notify"
    log = tmp_path / "notify.calls"
    cli.write_text('#!/bin/sh\n{ echo "$*"; cat; echo; } >> "$0.calls"\n')
    cli.chmod(0o700)
    monkeypatch.setattr(notifications, "CLI", str(cli))
    async with _run_server(tmp_path) as server:
        async with (
            websockets.connect(server.websocket_url) as host,
            websockets.connect(
                server.websocket_url,
                local_addr=("127.0.0.2", 0),
                additional_headers={
                    "Forwarded": "for=192.168.1.2",
                    "X-Forwarded-For": "192.168.1.3",
                },
            ) as player,
        ):
            for socket in (host, player):
                _UNSOLICITED[id(socket)] = []
                await socket.recv()
            await _identity(host)
            token = await _identity(player)
            assert not (await _command(player, "join_game", {"display_name": "Bill"}))["ok"]
            create = {"display_name": " Charlie "}
            game = await _command(host, "create_game", create, request_id="create")
            game_id = game["result"]["game_session_id"]
            assert not (await _command(host, "create_game", create, request_id="create"))["ok"]
            assert not (await _command(player, "join_game", create))["ok"]
            join = {"display_name": "Bill"}
            joined = await _command(player, "join_game", join, request_id="join")
            player_id = joined["result"]["public_participant_id"]
            assert (await _command(player, "join_game", join, request_id="join"))["ok"]
            await player.close()
            replacement, _ = await _connect(server)
            try:
                await _identity(replacement, token)
                assert (await _command(replacement, "resume_player"))["ok"]
                assert (await _command(replacement, "reconnect", {"game_session_id": game_id}))["ok"]
                assert (await _command(replacement, "join_game", join))["ok"]
                assert (await _command(host, "cancel_game", {"game_session_id": game_id}))["ok"]
            finally:
                await replacement.close()
        sender = server.app.state.websocket_transport._notifications
        await asyncio.wait_for(asyncio.to_thread(sender._pending.join), 5)
    assert log.read_text().splitlines() == [
        f"--source wst --event game_created --key {game_id} --stdin --quiet --peer-ip 127.0.0.1",
        "New game created by Charlie.",
        f"--source wst --event player_joined --key {game_id}:{player_id} --stdin --quiet --peer-ip 127.0.0.2",
        "Bill joined Charlie's game.",
    ]


@pytest.mark.asyncio
async def test_stalled_notify_does_not_block_gameplay(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    from who_sings_that.web import notifications

    cli = tmp_path / "notify"
    cli.write_text('#!/bin/sh\ntouch "$0.started"\nexec sleep 15\n')
    cli.chmod(0o700)
    monkeypatch.setattr(notifications, "CLI", str(cli))
    async with _run_server(tmp_path) as server:
        host, _ = await _connect(server)
        player, _ = await _connect(server)
        try:
            await _identity(host)
            await _identity(player)
            assert (await _command(host, "create_game", {"display_name": "Charlie"}))["ok"]
            await _eventually((tmp_path / "notify.started").exists)
            cli.unlink()
            assert (await _command(player, "join_game", {"display_name": "Bill"}))["ok"]
            round_id, _ = await _start_playing_round(server, host)
            assert (await _command(player, "buzz", {"round_id": round_id}))["ok"]
            assert (await _command(host, "reveal", {"round_id": round_id}))["ok"]
            score = {"round_id": round_id, "scoring_choice": "both"}
            assert (await _command(host, "accept_score", score))["ok"]
            sender = server.app.state.websocket_transport._notifications
            assert sender._pending.qsize() == 1  # Join still waiting behind the stalled CLI.
            await asyncio.wait_for(asyncio.to_thread(sender._pending.join), 5)
        finally:
            await host.close()
            await player.close()
