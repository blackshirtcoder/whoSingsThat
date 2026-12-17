import asyncio
import json
from dataclasses import replace
from datetime import UTC, datetime
from threading import Event
from uuid import uuid4

import pytest
import pytest_asyncio
from starlette.websockets import WebSocket, WebSocketState

from who_sings_that.application import (
    AudioStopReason,
    AuthoritativeProjectionUpdate,
    CapturedRecipientProjection,
    CreateGameRequest,
    CurrentConnectionRequest,
    GameController,
    GameEventNotification,
    RecipientProjection,
    SetAudioPreferenceRequest,
    SongmasterReconnectGraceExpiredEvent,
    StopAudioCommand,
)
from who_sings_that.database import create_sqlite_engine
from who_sings_that.database.initialize import initialize_database
from who_sings_that.web.transport import (
    TransportSession,
    WebSocketTransport,
    _OutboundMailbox,
)


def _recipient() -> CapturedRecipientProjection:
    return CapturedRecipientProjection(
        browser_token="private-browser-token",
        connection_id="connection",
        recipient=RecipientProjection(
            public_participant_id=uuid4(),
            is_songmaster=False,
            eligible_to_buzz=False,
            has_authoritative_connection=True,
            has_control_privileges=False,
            audio_enabled=False,
            browser_audio_usable=False,
            can_act=True,
            available_songmaster_operations=(),
        ),
    )


def _update(revision: int) -> AuthoritativeProjectionUpdate:
    game_id = GAME_ID
    recipient = RECIPIENT
    return AuthoritativeProjectionUpdate(
        game_session_id=game_id,
        revision=revision,
        captured_at=datetime(2026, 11, 11, tzinfo=UTC),
        public=None,
        recipients=(recipient,),
        notifications=(GameEventNotification("test_event", {}),),
    )


GAME_ID = uuid4()
RECIPIENT = _recipient()


def test_state_backlog_coalesces_to_latest_revision() -> None:
    mailbox = _OutboundMailbox()

    for revision in range(1, 101):
        mailbox.put_state("state_update", _update(revision), RECIPIENT)

    assert mailbox.backlog_size == 1


def test_transient_event_backlog_is_bounded_and_reports_overflow() -> None:
    mailbox = _OutboundMailbox(max_events=3)
    update = _update(1)

    assert mailbox.put_event(update, {"event": "one"}) is True
    assert mailbox.put_event(update, {"event": "two"}) is True
    assert mailbox.put_event(update, {"event": "three"}) is True
    assert mailbox.put_event(update, {"event": "overflow"}) is False
    assert mailbox.backlog_size == 3


@pytest.mark.asyncio
async def test_initial_snapshot_is_sent_before_a_coalesced_later_update() -> None:
    mailbox = _OutboundMailbox()
    mailbox.put_state("state_snapshot", _update(1), RECIPIENT)
    mailbox.put_state("state_update", _update(2), RECIPIENT)
    mailbox.put_state("state_update", _update(3), RECIPIENT)

    initial = await mailbox.get()
    latest = await mailbox.get()

    assert initial is not None and initial.message["type"] == "state_snapshot"
    assert initial.message["payload"]["revision"] == 1
    assert latest is not None and latest.message["type"] == "state_update"
    assert latest.message["payload"]["revision"] == 3


@pytest.mark.asyncio
async def test_stalled_socket_send_has_a_finite_deadline(monkeypatch) -> None:
    class BlockingWebSocket:
        async def send_json(self, _message) -> None:
            await asyncio.Event().wait()

    monkeypatch.setattr(
        "who_sings_that.web.transport._SEND_TIMEOUT_SECONDS",
        0.01,
    )
    session = TransportSession(
        connection_id="blocked",
        websocket=BlockingWebSocket(),  # type: ignore[arg-type]
    )

    with pytest.raises(TimeoutError):
        await WebSocketTransport._send_session_json(session, {"type": "test"})


@pytest.mark.asyncio
async def test_blocked_socket_sender_does_not_stall_authoritative_controller(
    tmp_path,
) -> None:
    class BlockingWebSocket:
        def __init__(self) -> None:
            self.application_state = WebSocketState.CONNECTED
            self.send_started = asyncio.Event()

        async def send_json(self, _message) -> None:
            self.send_started.set()
            await asyncio.Event().wait()

        async def close(self, *, code: int) -> None:
            self.application_state = WebSocketState.DISCONNECTED

    database_path = tmp_path / "delivery.sqlite3"
    initialize_database(database_path)
    database_engine = create_sqlite_engine(database_path)
    music_root = tmp_path / "music"
    music_root.mkdir()
    controller = GameController(database_engine, music_root)
    transport = WebSocketTransport(controller, 4096)
    websocket = BlockingWebSocket()
    session = TransportSession(
        connection_id="connection",
        websocket=websocket,  # type: ignore[arg-type]
        browser_token="browser-token",
    )
    await controller.start()
    assert await transport.connections.add(session)
    synchronized = await controller.submit_membership_request(
        CreateGameRequest("browser-token", "Player", "connection")
    )
    await transport.connections.bind_membership(
        session,
        synchronized.update.game_session_id,
        lambda: controller.projection_for_game_member(
            synchronized.update.game_session_id,
            "browser-token",
        ),
    )
    session.sender_task = asyncio.create_task(transport._deliver_outbound(session))
    await websocket.send_started.wait()

    changed = await asyncio.wait_for(
        controller.submit_projected_request(
            CurrentConnectionRequest(
                SetAudioPreferenceRequest(
                    synchronized.update.game_session_id,
                    "browser-token",
                    False,
                ),
                "connection",
            ),
            "browser-token",
        ),
        timeout=0.5,
    )

    assert changed.recipient.recipient.audio_enabled is False
    await transport.shutdown()
    await controller.stop()
    database_engine.dispose()


@pytest.mark.asyncio
async def test_replacement_snapshot_supersedes_pending_update() -> None:
    mailbox = _OutboundMailbox()
    mailbox.put_state("state_snapshot", _update(1), RECIPIENT)
    mailbox.put_state("state_update", _update(2), RECIPIENT)
    assert mailbox.put_control(StopAudioCommand(
        GAME_ID, uuid4(), None, RECIPIENT.browser_token, "connection",
        AudioStopReason.GAME_TERMINATION,
    ))
    mailbox.put_state("state_snapshot", _update(3), RECIPIENT)

    control = await mailbox.get()
    assert control.message["type"] == "stop_audio"
    snapshot = await mailbox.get()
    assert snapshot.message["payload"]["revision"] == 3
    assert mailbox.backlog_size == 0


@pytest.mark.asyncio
async def test_stalled_closure_backlog_is_bounded_and_preserves_controls() -> None:
    mailbox = _OutboundMailbox(max_events=2)
    finished = []
    for _ in range(2):
        initial = replace(_update(1), game_session_id=uuid4())
        final = replace(initial, revision=3, invalidated=True)
        assert mailbox.put_state("state_snapshot", initial, RECIPIENT)
        assert mailbox.put_state("state_update", replace(initial, revision=2), RECIPIENT)
        assert mailbox.put_state("state_update", final, RECIPIENT)
        assert mailbox.put_state("state_snapshot", final, RECIPIENT)
        assert not mailbox._highest_revision_by_game
        finished.append(str(initial.game_session_id))

    assert mailbox.put_control(StopAudioCommand(
        GAME_ID, uuid4(), None, RECIPIENT.browser_token, "connection",
        AudioStopReason.GAME_TERMINATION,
    ))
    assert (await mailbox.get()).message["type"] == "stop_audio"
    for game_id in finished:
        initial = (await mailbox.get()).message
        final = (await mailbox.get()).message
        assert initial["type"] == final["type"] == "state_snapshot"
        assert initial["payload"]["game_session_id"] == final["payload"]["game_session_id"] == game_id
        assert (initial["payload"]["revision"], final["payload"]["revision"]) == (1, 3)

    for index in range(3):
        extra = replace(_update(1), game_session_id=uuid4())
        assert mailbox.put_state("state_snapshot", extra, RECIPIENT)
        final = replace(extra, revision=2, invalidated=True)
        assert mailbox.put_state("state_update", final, RECIPIENT) == (index < 2)
    assert await mailbox.get() is None
    assert mailbox.put_state("state_snapshot", _update(1), RECIPIENT)
    assert not mailbox._highest_revision_by_game
    assert mailbox._last_closed_game_id is None
    assert mailbox.backlog_size == 0


class _WebSocketHarness:
    def __init__(self, transport: WebSocketTransport) -> None:
        self.inbound = asyncio.Queue()
        self.outbound = asyncio.Queue()
        self.queued = []
        self.inbound.put_nowait({"type": "websocket.connect"})
        self.task = asyncio.create_task(transport.handle(WebSocket(
            {"type": "websocket"}, self.inbound.get, self.outbound.put,
        )))

    async def message(self, message_type: str) -> dict:
        for index, message in enumerate(self.queued):
            if message["type"] == message_type:
                return self.queued.pop(index)
        async with asyncio.timeout(2):
            while True:
                message = await self.outbound.get()
                if message["type"] == "websocket.send":
                    decoded = json.loads(message["text"])
                    if decoded["type"] == message_type:
                        return decoded
                    self.queued.append(decoded)

    def send(self, operation: str, **payload) -> None:
        self.inbound.put_nowait({
            "type": "websocket.receive",
            "text": json.dumps({
                "version": 1,
                "request_id": operation,
                "type": operation,
                "payload": payload,
            }),
        })

    async def command(self, operation: str, **payload) -> dict:
        self.send(operation, **payload)
        response = await self.message("result")
        assert response["request_id"] == operation and response["ok"], response
        return response["result"]

    async def disconnect(self) -> None:
        self.inbound.put_nowait({"type": "websocket.disconnect", "code": 1000})
        await asyncio.wait_for(self.task, timeout=2)


@pytest_asyncio.fixture
async def membership_transport(tmp_path):
    database_path = tmp_path / "membership.sqlite3"
    initialize_database(database_path)
    database = create_sqlite_engine(database_path)
    controller = GameController(database, tmp_path)
    transport = WebSocketTransport(controller, 4096)
    await controller.start()
    sockets = []

    async def connect(token=None):
        socket = _WebSocketHarness(transport)
        sockets.append(socket)
        connected = await socket.message("transport_connected")
        socket.connection_id = connected["result"]["connection_id"]
        identity = await socket.command("establish_identity", browser_token=token)
        socket.token = identity["browser_token"]
        return socket

    try:
        yield controller, transport, connect
    finally:
        for socket in sockets:
            if not socket.task.done():
                await socket.disconnect()
        await transport.shutdown()
        await controller.stop()
        database.dispose()


@pytest.mark.asyncio
@pytest.mark.parametrize("end_idle", [False, True], ids=["new-game-active", "new-game-closed"])
async def test_idle_discovery_coalesces_across_game_and_socket_replacement(
    membership_transport, monkeypatch, end_idle,
) -> None:
    controller, transport, connect = membership_transport
    connections = transport.connections
    read_scoring = connections._idle_scoring
    loop = asyncio.get_running_loop()
    started = asyncio.Event()
    release = Event()
    reads = []

    def hold_first_read():
        scoring = read_scoring()
        reads.append(scoring)
        if len(reads) == 1:
            scoring["base_points"]["both"] = 999
            loop.call_soon_threadsafe(started.set)
            assert release.wait(5)
        return scoring

    monkeypatch.setattr(connections, "_idle_scoring", hold_first_read)
    try:
        host = await connect()
        async with asyncio.timeout(2):
            await started.wait()
        observer = await connect()
        for _ in range(8):
            await observer.command("establish_identity")
        task = connections._idle_discovery_task
        assert task is not None and not task.done()
        assert connections._pending_idle_discovery == {host.connection_id, observer.connection_id}
        created = await host.command("create_game", display_name="Host")
        game_id = created["game_session_id"]
        assert (await observer.message("game_discovery"))["payload"]["state"] == "lobby"
        replacement = await connect(host.token)
        await replacement.command("resume_player")
        await host.disconnect()
        assert host.connection_id not in connections._sessions

        for _ in range(4):
            await replacement.command("cancel_game", game_session_id=game_id)
            game_id = (await replacement.command("create_game"))["game_session_id"]
        await controller._queue.join()
        assert connections._idle_discovery_task is task
        assert len(reads) == 1
        assert not connections._pending_idle_discovery
        active = await observer.message("game_discovery")
        assert active["payload"]["active_game_exists"]
        if end_idle:
            await replacement.command("cancel_game", game_session_id=game_id)
            assert connections._pending_idle_discovery == {
                replacement.connection_id, observer.connection_id,
            }
        else:
            # Detect even a stale record that is enqueued but has yet to be sent.
            def unexpected_discovery(message):
                pytest.fail(f"obsolete discovery was queued: {message}")

            for socket in (observer, replacement):
                mailbox = connections._sessions[socket.connection_id].mailbox
                monkeypatch.setattr(mailbox, "put_discovery", unexpected_discovery)
    finally:
        release.set()
    await asyncio.wait_for(task, timeout=2)
    assert connections._idle_discovery_task is None
    assert not connections._pending_idle_discovery
    if end_idle:
        assert len(reads) == 2
        for socket in (observer, replacement):
            idle = await socket.message("game_discovery")
            while idle["payload"]["active_game_exists"]:
                idle = await socket.message("game_discovery")
            assert idle["payload"]["revision"] == controller.latest_projection.revision
            assert idle["payload"]["scoring"]["base_points"]["both"] == 60
    else:
        assert len(reads) == 1


@pytest.mark.asyncio
async def test_idle_discovery_disconnect_and_shutdown_drain_one_read(
    membership_transport, monkeypatch,
) -> None:
    _, transport, connect = membership_transport
    connections = transport.connections
    read_scoring = connections._idle_scoring
    loop = asyncio.get_running_loop()
    started = asyncio.Event()
    release = Event()

    def hold_read():
        loop.call_soon_threadsafe(started.set)
        assert release.wait(5)
        return read_scoring()

    monkeypatch.setattr(connections, "_idle_scoring", hold_read)
    shutdown = None
    try:
        dropped = await connect()
        async with asyncio.timeout(2):
            await started.wait()
        await dropped.disconnect()
        assert not connections._pending_idle_discovery
        waiting = await connect()
        assert connections._pending_idle_discovery == {waiting.connection_id}
        shutdown = asyncio.create_task(transport.shutdown())
        async with asyncio.timeout(2):
            closed = await waiting.outbound.get()
            assert closed == {"type": "websocket.close", "code": 1012, "reason": ""}
        assert not shutdown.done()
        assert not connections._pending_idle_discovery
    finally:
        release.set()
        if shutdown is not None:
            await asyncio.wait_for(shutdown, timeout=2)
    assert connections._idle_discovery_task is None
    assert waiting.outbound.empty()


@pytest.mark.asyncio
@pytest.mark.parametrize("operation", ["create_game", "join_game", "reconnect", "change_player"])
async def test_membership_cancellation_after_fifo_admission(
    membership_transport, monkeypatch, operation,
) -> None:
    controller, transport, connect = membership_transport
    socket = host = await connect()
    arguments = {"display_name": "Alex"}
    if operation != "create_game":
        game_id = (await host.command("create_game", display_name="Alex"))["game_session_id"]
        if operation == "join_game":
            socket = await connect()
            arguments = {"display_name": "Jo"}
        else:
            guest = await connect()
            await guest.command("join_game", display_name="Jo")
            if operation == "reconnect":
                # Establish that orderly close starts ordinary incumbent grace.
                await host.disconnect()
                await asyncio.wait_for(controller._queue.join(), timeout=2)
                assert controller.songmaster_reconnect_grace_active
                socket = await connect(host.token)
                arguments = {"game_session_id": game_id}
            else:
                arguments = {"display_name": "Pat"}

    put = controller._queue.put_nowait
    admitted = asyncio.Event()

    def cancel_waiter_after_admission(item):
        put(item)
        if not admitted.is_set():
            admitted.set()
            socket.task.cancel()

    monkeypatch.setattr(controller._queue, "put_nowait", cancel_waiter_after_admission)
    socket.send(operation, **arguments)
    await asyncio.wait_for(admitted.wait(), timeout=2)
    with pytest.raises(asyncio.CancelledError):
        await asyncio.wait_for(socket.task, timeout=2)
    await asyncio.wait_for(controller._queue.join(), timeout=2)

    game = controller.game_engine.active_game
    assert game is not None
    member = game.members[game.active_membership_by_browser[socket.token]]
    assert not member.connected
    assert controller.connection_registry.current_connection_id(
        game.game_session_id, member.browser_token,
    ) is None
    assert socket.connection_id not in transport.connections._sessions
    assert socket.connection_id not in transport.connections._current_memberships.values()
    assert socket.connection_id not in transport.connections._current_browsers.values()
    if operation != "join_game":
        assert not game.songmaster.connected
        assert controller.songmaster_reconnect_grace_active
        if operation == "change_player":
            recovery = game.songmaster_recovery
            assert recovery is not None
            deadline = recovery.grace_deadline_monotonic
            assert deadline is not None
            monkeypatch.setattr(controller.game_engine, "_monotonic_clock", lambda: deadline)
            controller.post_system_event(SongmasterReconnectGraceExpiredEvent(
                game.game_session_id, recovery.recovery_id,
            ))
            await asyncio.wait_for(controller._queue.join(), timeout=2)
            assert game.songmaster_browser_token == guest.token
            assert not game.members[socket.token].connected
            assert not member.connected
        returning = await connect(socket.token)
        await returning.command("reconnect", game_session_id=str(game.game_session_id))
        snapshot = await returning.message("state_snapshot")
        assert snapshot["payload"]["recipient"]["public_participant_id"] == str(member.public_participant_id)
        assert member.connected
        assert controller.connection_registry.is_current(
            game.game_session_id, member.browser_token, returning.connection_id,
        )
        assert game.songmaster.connected
        assert not controller.songmaster_reconnect_grace_active
        assert snapshot["payload"]["recipient"]["is_songmaster"] == (operation != "change_player")
    else:
        assert game.songmaster.connected
        assert not controller.songmaster_reconnect_grace_active


@pytest.mark.asyncio
async def test_cancelled_reconnect_cleanup_cannot_retire_replacement(
    membership_transport, monkeypatch,
) -> None:
    controller, transport, connect = membership_transport
    host = await connect()
    created = await host.command("create_game", display_name="Alex")
    game_id = created["game_session_id"]
    cancelled = await connect(host.token)
    cleanup_started = asyncio.Event()
    finish_cleanup = asyncio.Event()
    release = transport.connections.release

    async def hold_release(session):
        if session.connection_id == cancelled.connection_id:
            cleanup_started.set()
            await finish_cleanup.wait()
        return await release(session)

    monkeypatch.setattr(transport.connections, "release", hold_release)
    bind = transport._bind_member

    async def cancel_at_binding(session, synchronized):
        if session.connection_id == cancelled.connection_id:
            cancelled.task.cancel()
        return await bind(session, synchronized)

    monkeypatch.setattr(transport, "_bind_member", cancel_at_binding)
    cancelled.send("reconnect", game_session_id=game_id)
    try:
        await asyncio.wait_for(cleanup_started.wait(), timeout=2)
        game = controller.game_engine.active_game
        assert controller.connection_registry.is_current(
            game.game_session_id, host.token, cancelled.connection_id,
        )
        successor = await connect(host.token)
        await successor.command("reconnect", game_session_id=game_id)
    finally:
        finish_cleanup.set()
    with pytest.raises(asyncio.CancelledError):
        await asyncio.wait_for(cancelled.task, timeout=2)
    await asyncio.wait_for(controller._queue.join(), timeout=2)

    key = (game.game_session_id, host.token)
    assert transport.connections._current_memberships[key] == successor.connection_id
    assert transport.connections._current_browsers[key] == successor.connection_id
    assert cancelled.connection_id not in transport.connections._sessions
    assert controller.connection_registry.is_current(*key, successor.connection_id)
    assert game.songmaster.connected
    assert not controller.songmaster_reconnect_grace_active


@pytest.mark.asyncio
@pytest.mark.parametrize("scenario", ["change_player", "reconnect_transfer", "replacement_game"])
async def test_delayed_sender_delivers_current_membership_and_ordered_state(
    membership_transport, monkeypatch, scenario,
) -> None:
    controller, transport, connect = membership_transport
    blocked_connection = None
    send_started = asyncio.Event()
    resume_sending = asyncio.Event()
    send_json = transport._send_session_json

    async def delay_discovery(session, message):
        if session.connection_id == blocked_connection and message["type"] == "game_discovery":
            send_started.set()
            await resume_sending.wait()
        await send_json(session, message)

    monkeypatch.setattr(transport, "_send_session_json", delay_discovery)
    host = await connect()
    delayed = host
    guest = await connect()
    if scenario == "reconnect_transfer":
        created = await host.command("create_game", display_name="Alex")
        await guest.command("join_game", display_name="Jo")
        delayed = await connect(host.token)

    blocked_connection = delayed.connection_id
    # Occupy the sender with discovery while the real commands still receive results.
    session = transport.connections._sessions[blocked_connection]
    session.mailbox.put_discovery({"type": "game_discovery"})
    await asyncio.wait_for(send_started.wait(), timeout=2)
    try:
        if scenario == "reconnect_transfer":
            expected = await delayed.command("reconnect", game_session_id=created["game_session_id"])
            guest_id = controller.latest_projection.public.participants[1].public_participant_id
            await delayed.command("transfer_songmaster", recipient_public_participant_id=str(guest_id))
        else:
            created = await host.command("create_game", display_name="Alex")
            await guest.command("join_game", display_name="Jo")
            if scenario == "change_player":
                expected = await host.command("change_player", display_name="Pat")
            else:
                await host.command("cancel_game", game_session_id=created["game_session_id"])
                assert len(session.mailbox._highest_revision_by_game) == 0
                completed = await host.command("create_game")
                await host.command("end_game", game_session_id=completed["game_session_id"])
                await host.command("close_game", game_session_id=completed["game_session_id"])
                assert len(session.mailbox._highest_revision_by_game) == 0
                expected = await host.command("create_game")
                assert len(session.mailbox._highest_revision_by_game) == 1
                assert len(session.mailbox._closed_game_states) == 4
        revision = controller.latest_projection.revision
    finally:
        resume_sending.set()

    if scenario == "replacement_game":
        for game in (created, completed):
            closed = await delayed.message("game_event")
            while closed["payload"]["event"] != "game_closed":
                closed = await delayed.message("game_event")
            assert closed["payload"]["game_session_id"] == game["game_session_id"]
    elif scenario == "reconnect_transfer":
        latest_update = await delayed.message("state_update")
        delayed.queued.append(latest_update)
    else:
        await delayed.message("game_event")

    states = [
        (message["type"], message["payload"])
        for message in delayed.queued
        if message["type"] in {"state_snapshot", "state_update"}
    ]
    if scenario == "replacement_game":
        predecessor = None
        for game in (created, completed):
            (initial_type, initial), (terminal_type, terminal), *states = states
            assert initial_type == terminal_type == "state_snapshot"
            assert initial["game_session_id"] == terminal["game_session_id"] == game["game_session_id"]
            assert initial["previous_game_session_id"] == terminal["previous_game_session_id"] == predecessor
            assert initial["active"] and not terminal["active"]
            assert terminal["revision"] > initial["revision"]
            predecessor = game["game_session_id"]
        assert states[0][1]["previous_game_session_id"] == predecessor
        assert states[0][1]["revision"] == 1
    snapshot_type, snapshot = states[0]
    assert snapshot_type == "state_snapshot"
    assert snapshot["game_session_id"] == expected["game_session_id"]
    assert snapshot["recipient"]["public_participant_id"] == expected["public_participant_id"]
    if scenario == "reconnect_transfer":
        assert len(states) == 2
        assert snapshot["recipient"]["is_songmaster"]
        update_type, latest = states[1]
        assert update_type == "state_update"
        assert latest["revision"] > snapshot["revision"]
        assert latest["recipient"]["public_participant_id"] == expected["public_participant_id"]
        assert not latest["recipient"]["is_songmaster"]
    else:
        assert len(states) == 1
        assert snapshot["recipient"]["is_songmaster"] == (scenario == "replacement_game")
        latest = snapshot
    assert latest["revision"] == revision


@pytest.mark.asyncio
@pytest.mark.parametrize("closure", ["discard", "close", "mixed"])
async def test_repeated_game_closures_retire_mailbox_revisions(membership_transport, closure) -> None:
    _, transport, connect = membership_transport
    host = await connect()
    mailbox = transport.connections._sessions[host.connection_id].mailbox
    previous = None
    for index in range(12):
        game = await host.command("create_game", **({"display_name": "Alex"} if index == 0 else {}))
        game_id = game["game_session_id"]
        scope = {"game_session_id": game_id}
        joined = (await host.message("state_snapshot"))["payload"]
        assert joined["game_session_id"] == game_id
        assert joined["previous_game_session_id"] == previous
        assert joined["active"] and joined["revision"] == 1
        assert len(mailbox._highest_revision_by_game) == 1
        if closure == "close" or (closure == "mixed" and index % 2):
            await host.command("end_game", **scope)
            await host.command("close_game", **scope)
        else:
            await host.command("cancel_game", **scope)
        final = (await host.message("state_snapshot"))["payload"]
        assert final["game_session_id"] == game_id
        assert final["state"] == "no_game" and not final["active"]
        assert final["revision"] > joined["revision"]
        assert len(mailbox._highest_revision_by_game) == 0
        previous = game_id
    await host.command("create_game")
    assert len(mailbox._highest_revision_by_game) == 1
    await host.disconnect()
    assert len(mailbox._highest_revision_by_game) == 0
    assert mailbox.backlog_size == 0
    assert mailbox._last_closed_game_id is None
    assert host.connection_id not in transport.connections._sessions
