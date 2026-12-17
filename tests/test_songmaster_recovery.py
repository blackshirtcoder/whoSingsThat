import asyncio
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID

import pytest
from sqlalchemy import Engine, event
from sqlalchemy.exc import OperationalError

from who_sings_that.application import (
    AcknowledgeAudioPreparationFailureRequest,
    AudioPreparationFailedEvent,
    AudioPreparationReadyEvent,
    AudioStopReason,
    BrowserAudioCapabilityChangedEvent,
    CloseGameRequest,
    CreateGameRequest,
    EndGameRequest,
    GameController,
    JoinGameRequest,
    MemberDisconnectedEvent,
    PlaybackTimeoutEvent,
    PlaySongRequest,
    RegisterConnectionRequest,
    RevealRequest,
    SongmasterReconnectGraceExpiredEvent,
    StaleConnectionError,
    StartGameRequest,
    StopAudioCommand,
    TransferSongmasterRequest,
)
from who_sings_that.application.start_game import is_track_available
from who_sings_that.database import (
    create_sqlite_engine,
    get_completed_game_history,
)
from who_sings_that.database.initialize import initialize_database
from who_sings_that.domain import (
    GameEngine,
    GameSettings,
    GameState,
    GameSuspendedForSongmasterRecoveryError,
    ResolvedPlaylist,
    RoundVoidReason,
    ScoringChoice,
    SelectedPlaylistSnapshot,
    SongmasterRecoveryInapplicableError,
    SongmasterRecoveryResolution,
    SongmasterRecoveryStatus,
    SongmasterTransferNotAllowedError,
    TrackReference,
)
from who_sings_that.domain.engine import TrackAvailabilityError

GAME_ID = UUID(int=4101)
PREPARATION_IDS = tuple(UUID(int=value) for value in range(4201, 4210))
ROUND_IDS = tuple(UUID(int=value) for value in range(4301, 4310))
RECOVERY_IDS = tuple(UUID(int=value) for value in range(4401, 4410))


class MutableMonotonicClock:
    def __init__(self, value: float = 100.0) -> None:
        self.value = value

    def __call__(self) -> float:
        return self.value


class ValueFactory:
    def __init__(self, values: tuple[UUID, ...]) -> None:
        self.values = iter(values)

    def __call__(self) -> UUID:
        return next(self.values)


class NeverSleep:
    def __init__(self) -> None:
        self.started = asyncio.Event()

    async def __call__(self, _: float) -> None:
        self.started.set()
        await asyncio.Event().wait()


class ControlledGraceSleep:
    def __init__(self) -> None:
        self.calls: asyncio.Queue[tuple[float, asyncio.Future[None]]] = asyncio.Queue()

    async def __call__(self, delay: float) -> None:
        wake = asyncio.get_running_loop().create_future()
        self.calls.put_nowait((delay, wake))
        await wake

    async def next_wait(self, expected_delay: float) -> asyncio.Future[None]:
        delay, wake = await asyncio.wait_for(self.calls.get(), timeout=1)
        assert delay == pytest.approx(expected_delay)
        return wake


@pytest.fixture
def storage(tmp_path: Path) -> tuple[Engine, Path]:
    database_path = tmp_path / "recovery.sqlite3"
    initialize_database(database_path)
    engine = create_sqlite_engine(database_path)
    music_root = tmp_path / "music"
    music_root.mkdir()
    return engine, music_root


def playlist() -> ResolvedPlaylist:
    tracks = tuple(
        TrackReference(index, 180, f"Artist {index}", f"Title {index}")
        for index in range(1, 5)
    )
    return ResolvedPlaylist(
        snapshot=SelectedPlaylistSnapshot(
            playlist_id="playlist",
            playlist_name="Recovery",
            playlist_created_at=datetime(2026, 1, 1, tzinfo=UTC),
            playlist_song_count=len(tracks),
        ),
        tracks=tracks,
    )


def game_engine(
    *,
    started: bool = True,
    contestants: tuple[str, ...] = ("p1", "p2"),
    game_ids: tuple[UUID, ...] = (GAME_ID,),
) -> tuple[GameEngine, MutableMonotonicClock]:
    monotonic_clock = MutableMonotonicClock()
    engine = GameEngine(
        GameSettings(playback_duration_seconds=30),
        clock=lambda: datetime(2026, 11, 11, 12, 0, tzinfo=UTC),
        monotonic_clock=monotonic_clock,
        game_id_factory=ValueFactory(game_ids),
        preparation_id_factory=ValueFactory(PREPARATION_IDS),
        round_id_factory=ValueFactory(ROUND_IDS),
        recovery_id_factory=ValueFactory(RECOVERY_IDS),
        shuffle=lambda values: None,
    )
    engine.create_game("sm", "Songmaster")
    for index, token in enumerate(contestants, start=1):
        engine.join_game(token, f"Player {index}")
    if started:
        engine.select_playlist("sm", playlist())
        engine.start_game("sm")
    return engine, monotonic_clock


def enter_state(engine: GameEngine, state: GameState) -> None:
    if state is GameState.LOBBY:
        return
    if state is GameState.ROUND_COMPLETE:
        return
    if state is GameState.FINISHED:
        game = engine.active_game
        assert game is not None
        engine.end_game(game.game_session_id, "sm")
        return
    engine.set_audio_preference("sm", True)
    engine.set_browser_audio_capability("sm", True)
    pending = engine.play_song("sm")
    if state is GameState.AUDIO_PREPARING:
        return
    engine.record_audio_preparation_ready(
        GAME_ID,
        pending.preparation_id,
        "sm",
    )
    if state is GameState.PLAYING:
        return
    game = engine.active_game
    assert game is not None and game.active_round is not None
    engine.accept_buzz(
        GAME_ID,
        game.active_round.round_id,
        "p1",
        game.active_round.playback_started_monotonic + 1,
    )
    if state is GameState.AWAITING_REVEAL:
        return
    assert game.active_round is not None
    engine.reveal_answer(GAME_ID, game.active_round.round_id, "sm")


@pytest.mark.parametrize(
    ("source_state", "started"),
    [
        (GameState.LOBBY, False),
        (GameState.ROUND_COMPLETE, True),
        (GameState.AUDIO_PREPARING, True),
        (GameState.PLAYING, True),
        (GameState.AWAITING_REVEAL, True),
        (GameState.SCORING, True),
        (GameState.FINISHED, True),
    ],
)
def test_songmaster_loss_normalizes_every_source_state(
    source_state: GameState,
    started: bool,
) -> None:
    engine, _ = game_engine(started=started)
    game = engine.active_game
    assert game is not None
    game.members["p1"].committed_score = 37
    enter_state(engine, source_state)
    pointer_before = game.deck_pointer
    final_standings_before = game.final_standings
    pending_before = game.pending_audio_preparation
    active_round_before = game.active_round

    recovery = engine.begin_songmaster_recovery("sm", 100.0, 110.0)

    expected_state = (
        source_state
        if source_state
        in {GameState.LOBBY, GameState.ROUND_COMPLETE, GameState.FINISHED}
        else GameState.ROUND_COMPLETE
    )
    assert engine.state is expected_state
    assert recovery.interrupted_state is source_state
    assert recovery.normalized_state is expected_state
    assert recovery.status is SongmasterRecoveryStatus.RECONNECT_GRACE
    assert game.songmaster_browser_token == "sm"
    assert game.songmaster.connected is False
    assert game.members["p1"].committed_score == 37
    assert game.active_round is None
    assert game.pending_audio_preparation is None
    assert game.audio_preparation_responses is None
    assert game.buzzing_enabled is False

    if source_state is GameState.AUDIO_PREPARING:
        assert pending_before is not None
        assert game.deck_pointer == pointer_before
        assert game.last_voided_round is None
        assert recovery.preparation_discarded is True
    elif source_state in {
        GameState.PLAYING,
        GameState.AWAITING_REVEAL,
        GameState.SCORING,
    }:
        assert active_round_before is not None
        assert game.deck_pointer == pointer_before + 1
        assert game.last_voided_round is not None
        assert game.last_voided_round.active_round is active_round_before
        assert game.last_voided_round.reason is RoundVoidReason.SONGMASTER_DISCONNECTED
        assert game.last_voided_round.answer_revealed is (
            source_state is GameState.SCORING
        )
    else:
        assert game.deck_pointer == pointer_before

    if source_state is GameState.FINISHED:
        assert game.final_standings == final_standings_before
    engine.validate_invariants()


def test_songmaster_loss_when_not_a_playback_client_voids_once() -> None:
    engine, _ = game_engine()
    engine.set_audio_preference("sm", False)
    engine.set_audio_preference("p1", True)
    engine.set_browser_audio_capability("p1", True)
    pending = engine.play_song("sm")
    engine.record_audio_preparation_ready(GAME_ID, pending.preparation_id, "p1")
    game = engine.active_game
    assert game is not None and game.active_round is not None
    assert game.active_round.playback_clients == frozenset({"p1"})

    engine.begin_songmaster_recovery("sm", 100.0, 110.0)

    assert game.deck_pointer == 1
    assert game.last_voided_round is not None
    assert game.last_voided_round.reason is RoundVoidReason.SONGMASTER_DISCONNECTED


def test_playing_loss_restores_previous_completed_answer_without_leaking_void() -> None:
    engine, clock = game_engine()
    engine.set_audio_preference("sm", True)
    engine.set_browser_audio_capability("sm", True)
    first = engine.play_song("sm")
    engine.record_audio_preparation_ready(GAME_ID, first.preparation_id, "sm")
    game = engine.active_game
    assert game is not None and game.active_round is not None
    clock.value = game.active_round.playback_deadline_monotonic
    engine.playback_timed_out(GAME_ID, game.active_round.round_id, clock.value)
    assert game.active_round is not None
    engine.reveal_answer(GAME_ID, game.active_round.round_id, "sm")
    previous_display = (
        game.displayed_deck_position,
        game.displayed_artist,
        game.displayed_title,
    )
    second = engine.play_song("sm")
    engine.record_audio_preparation_ready(GAME_ID, second.preparation_id, "sm")

    engine.begin_songmaster_recovery("sm", 200.0, 210.0)

    assert (
        game.displayed_deck_position,
        game.displayed_artist,
        game.displayed_title,
    ) == previous_display
    assert game.last_voided_round is not None
    voided_track = game.last_voided_round.active_round.deck_entry.track
    assert game.displayed_artist != voided_track.artist
    assert game.displayed_title != voided_track.title


def test_grace_suspends_gameplay_and_timely_reconnect_preserves_role() -> None:
    engine, _ = game_engine()
    game = engine.active_game
    assert game is not None
    recovery = engine.begin_songmaster_recovery("sm", 100.0, 110.0)

    with pytest.raises(GameSuspendedForSongmasterRecoveryError):
        engine.play_song("sm")
    outcome = engine.recover_original_songmaster("sm", 109.999)

    assert outcome.recovery_id == recovery.recovery_id
    assert outcome.resolution is SongmasterRecoveryResolution.ORIGINAL_RECONNECTED
    assert game.songmaster_browser_token == "sm"
    assert game.songmaster.connected is True
    assert game.songmaster.browser_audio_usable is False
    assert game.songmaster_recovery is None
    engine.validate_invariants()


def test_manual_songmaster_transfer_remains_limited_to_stable_states() -> None:
    lobby_engine, _ = game_engine(started=False)
    lobby = lobby_engine.active_game
    assert lobby is not None
    lobby_engine.transfer_songmaster("sm", "p1")
    assert lobby.songmaster_browser_token == "p1"

    round_complete_engine, _ = game_engine()
    game = round_complete_engine.active_game
    assert game is not None
    round_complete_engine.transfer_songmaster("sm", "p1")
    assert game.songmaster_browser_token == "p1"

    playing_engine, _ = game_engine()
    playing_engine.set_audio_preference("sm", True)
    playing_engine.set_browser_audio_capability("sm", True)
    pending = playing_engine.play_song("sm")
    playing_engine.record_audio_preparation_ready(
        GAME_ID,
        pending.preparation_id,
        "sm",
    )
    with pytest.raises(SongmasterTransferNotAllowedError):
        playing_engine.transfer_songmaster("sm", "p1")

    suspended_engine, _ = game_engine()
    suspended_engine.begin_songmaster_recovery("sm", 100.0, 110.0)
    with pytest.raises(GameSuspendedForSongmasterRecoveryError):
        suspended_engine.transfer_songmaster("sm", "p1")


def controller_for(
    storage: tuple[Engine, Path],
    engine: GameEngine,
    sleep: Callable[[float], Awaitable[None]],
) -> GameController:
    database_engine, music_root = storage
    controller = GameController(
        database_engine,
        music_root,
        game_engine=engine,
        songmaster_reconnect_grace_sleep=sleep,
    )
    controller.connection_registry.register(GAME_ID, "sm", "sm-a")
    game = engine.active_game
    assert game is not None
    for token in game.members:
        if token != "sm":
            controller.connection_registry.register(GAME_ID, token, f"{token}-a")
    return controller


async def disconnect_songmaster(controller: GameController) -> UUID:
    controller.post_system_event(MemberDisconnectedEvent(GAME_ID, "sm", "sm-a"))
    await controller._queue.join()
    game = controller.game_engine.active_game
    assert game is not None and game.songmaster_recovery is not None
    return game.songmaster_recovery.recovery_id


@pytest.mark.parametrize("early_wakes", [(), (109.999999,), (105.0, 109.999999)])
@pytest.mark.asyncio
async def test_grace_timer_waits_until_deadline_and_promotes_once(
    storage: tuple[Engine, Path],
    early_wakes: tuple[float, ...],
) -> None:
    engine, clock = game_engine()
    sleep = ControlledGraceSleep()
    controller = controller_for(storage, engine, sleep)
    await controller.start()
    try:
        await disconnect_songmaster(controller)
        game = engine.active_game
        assert game is not None
        wake = await sleep.next_wait(10.0)
        for early_time in early_wakes:
            clock.value = early_time
            wake.set_result(None)
            await asyncio.sleep(0)
            await controller._queue.join()
            assert game.songmaster_browser_token == "sm"
            assert game.songmaster_recovery is not None
            assert controller.songmaster_reconnect_grace_active
            assert controller.system_event_rejections == ()
            wake = await sleep.next_wait(110.0 - early_time)

        clock.value = 110.0
        wake.set_result(None)
        await asyncio.sleep(0)
        await controller._queue.join()
        assert game.songmaster_browser_token == "p1"
        assert game.songmaster_recovery is None
        assert not controller.songmaster_reconnect_grace_active
        assert controller.system_event_rejections == ()
        assert controller.latest_projection is not None
        assert [
            notice.event for notice in controller.latest_projection.notifications
        ].count("songmaster_automatically_changed") == 1
        assert sleep.calls.empty()
    finally:
        await controller.stop()


@pytest.mark.asyncio
async def test_controller_grace_reconnect_cancels_timer_and_next_loss_replaces_it(
    storage: tuple[Engine, Path],
) -> None:
    engine, clock = game_engine()
    sleep = ControlledGraceSleep()
    controller = controller_for(storage, engine, sleep)
    await controller.start()
    try:
        recovery_id = await disconnect_songmaster(controller)
        first_wake = await sleep.next_wait(10.0)

        clock.value = 109.0
        await controller.submit_request(RegisterConnectionRequest(GAME_ID, "sm", "sm-b"))
        game = engine.active_game
        assert game is not None
        assert game.songmaster_browser_token == "sm"
        assert game.songmaster_recovery is None
        assert first_wake.cancelled()
        assert not controller.songmaster_reconnect_grace_active

        controller.post_system_event(MemberDisconnectedEvent(GAME_ID, "sm", "sm-b"))
        await controller._queue.join()
        replacement_wake = await sleep.next_wait(10.0)
        recovery = game.songmaster_recovery
        assert recovery is not None and recovery.recovery_id != recovery_id

        clock.value = 111.0
        controller.post_system_event(
            SongmasterReconnectGraceExpiredEvent(GAME_ID, recovery_id)
        )
        await controller._queue.join()
        assert controller.system_event_rejections[-1].error_type == (
            SongmasterRecoveryInapplicableError.__name__
        )
        assert game.songmaster_browser_token == "sm"
        assert game.songmaster_recovery is recovery
        assert controller.songmaster_reconnect_grace_active
        assert not replacement_wake.done()

        clock.value = 119.001
        replacement_wake.set_result(None)
        await asyncio.sleep(0)
        await controller._queue.join()
        assert game.songmaster_browser_token == "p1"
        assert game.songmaster_recovery is None
        assert not controller.songmaster_reconnect_grace_active
        assert len(controller.system_event_rejections) == 1
    finally:
        await controller.stop()


@pytest.mark.asyncio
async def test_controller_routes_manual_transfer_only_outside_recovery(
    storage: tuple[Engine, Path],
) -> None:
    engine, _ = game_engine()
    controller = controller_for(storage, engine, NeverSleep())
    await controller.start()
    recipient = await controller.submit_request(
        TransferSongmasterRequest(GAME_ID, "sm", "p1")
    )
    game = engine.active_game
    assert game is not None
    assert recipient.browser_token == "p1"
    assert game.songmaster_browser_token == "p1"
    await controller.stop()


@pytest.mark.asyncio
async def test_longest_continuously_connected_contestant_is_promoted(
    storage: tuple[Engine, Path],
) -> None:
    engine, clock = game_engine()
    sleep = NeverSleep()
    controller = controller_for(storage, engine, sleep)
    await controller.start()
    # Replacing p1 makes p2's unchanged connection the longest continuous one.
    await controller.submit_request(RegisterConnectionRequest(GAME_ID, "p1", "p1-b"))
    recovery_id = await disconnect_songmaster(controller)

    clock.value = 110.0
    controller.post_system_event(
        SongmasterReconnectGraceExpiredEvent(GAME_ID, recovery_id)
    )
    await controller._queue.join()
    game = engine.active_game
    assert game is not None
    assert game.songmaster_browser_token == "p2"
    assert game.songmaster_recovery is None
    assert game.last_songmaster_recovery_outcome is not None
    assert (
        game.last_songmaster_recovery_outcome.resolution
        is SongmasterRecoveryResolution.AUTOMATIC_FAILOVER
    )
    assert controller.latest_projection is not None
    failover_revision = controller.latest_projection.revision
    assert controller.latest_projection.public is not None
    assert (
        controller.latest_projection.public.songmaster_public_participant_id
        == game.members["p2"].public_participant_id
    )
    assert [
        notice.event for notice in controller.latest_projection.notifications
    ].count("songmaster_automatically_changed") == 1
    assert controller.songmaster_reconnect_grace_active is False

    await controller.submit_request(RegisterConnectionRequest(GAME_ID, "sm", "sm-late"))
    assert game.songmaster_browser_token == "p2"
    assert game.members["sm"].connected is True
    controller.post_system_event(
        SongmasterReconnectGraceExpiredEvent(GAME_ID, recovery_id)
    )
    await controller._queue.join()
    assert (
        controller.system_event_rejections[-1].error_type
        == SongmasterRecoveryInapplicableError.__name__
    )
    assert game.songmaster_browser_token == "p2"
    assert controller.latest_projection is not None
    assert controller.latest_projection.revision > failover_revision
    late_reconnect_revision = controller.latest_projection.revision
    controller.post_system_event(
        SongmasterReconnectGraceExpiredEvent(GAME_ID, recovery_id)
    )
    await controller._queue.join()
    assert controller.latest_projection is not None
    assert controller.latest_projection.revision == late_reconnect_revision
    await controller.stop()


@pytest.mark.asyncio
async def test_exact_deadline_reconnect_loses_privileged_claim(
    storage: tuple[Engine, Path],
) -> None:
    engine, clock = game_engine()
    controller = controller_for(storage, engine, NeverSleep())
    await controller.start()
    await disconnect_songmaster(controller)

    clock.value = 110.0
    await controller.submit_request(
        RegisterConnectionRequest(GAME_ID, "sm", "sm-at-deadline")
    )

    game = engine.active_game
    assert game is not None
    assert game.songmaster_browser_token == "p1"
    assert game.members["sm"].connected is True
    assert game.songmaster_recovery is None
    await controller.stop()


@pytest.mark.asyncio
async def test_zero_connected_expiry_suspends_then_first_new_join_resumes(
    storage: tuple[Engine, Path],
) -> None:
    engine, clock = game_engine(contestants=())
    controller = controller_for(storage, engine, NeverSleep())
    await controller.start()
    recovery_id = await disconnect_songmaster(controller)

    clock.value = 110.0
    controller.post_system_event(
        SongmasterReconnectGraceExpiredEvent(GAME_ID, recovery_id)
    )
    await controller._queue.join()
    game = engine.active_game
    assert game is not None and game.songmaster_recovery is not None
    assert (
        game.songmaster_recovery.status
        is SongmasterRecoveryStatus.INDEFINITE_SUSPENSION
    )
    assert engine.state is GameState.ROUND_COMPLETE
    assert controller.songmaster_reconnect_grace_active is False

    member = await controller.submit_request(
        JoinGameRequest("new", "new-a", "New Player")
    )
    assert member.browser_token == "new"
    assert game.songmaster_browser_token == "new"
    assert game.songmaster_recovery is None
    assert game.last_songmaster_recovery_outcome is not None
    assert (
        game.last_songmaster_recovery_outcome.resolution
        is SongmasterRecoveryResolution.RESUMED_AFTER_INDEFINITE_SUSPENSION
    )
    await controller.stop()


@pytest.mark.asyncio
async def test_solo_game_can_resume_after_indefinite_suspension(
    storage: tuple[Engine, Path],
) -> None:
    engine, clock = game_engine(contestants=())
    controller = controller_for(storage, engine, NeverSleep())
    await controller.start()
    recovery_id = await disconnect_songmaster(controller)
    clock.value = 110.0
    controller.post_system_event(
        SongmasterReconnectGraceExpiredEvent(GAME_ID, recovery_id)
    )
    await controller._queue.join()

    await controller.submit_request(JoinGameRequest("sm", "sm-returned"))
    game = engine.active_game
    assert game is not None
    assert game.songmaster_browser_token == "sm"
    assert game.songmaster.connected
    assert game.songmaster_recovery is None
    await controller.stop()


@pytest.mark.asyncio
async def test_songmaster_replacement_normalizes_without_wait_and_stale_loss_is_ignored(
    storage: tuple[Engine, Path],
) -> None:
    engine, _ = game_engine()
    engine.set_audio_preference("sm", True)
    engine.set_browser_audio_capability("sm", True)
    pending = engine.play_song("sm")
    engine.record_audio_preparation_ready(GAME_ID, pending.preparation_id, "sm")
    controller = controller_for(storage, engine, NeverSleep())
    await controller.start()

    await controller.submit_request(RegisterConnectionRequest(GAME_ID, "sm", "sm-b"))
    game = engine.active_game
    assert game is not None
    assert engine.state is GameState.ROUND_COMPLETE
    assert game.deck_pointer == 1
    assert game.last_voided_round is not None
    assert game.last_voided_round.reason is RoundVoidReason.SONGMASTER_DISCONNECTED
    assert game.songmaster_browser_token == "sm"
    assert game.songmaster_recovery is None
    assert controller.songmaster_reconnect_grace_active is False

    controller.post_system_event(MemberDisconnectedEvent(GAME_ID, "sm", "sm-a"))
    await controller._queue.join()
    assert (
        controller.system_event_rejections[-1].error_type
        == StaleConnectionError.__name__
    )
    assert game.deck_pointer == 1
    await controller.stop()


@pytest.mark.asyncio
async def test_disconnect_retires_preparation_timer_and_old_ready_is_stale(
    storage: tuple[Engine, Path],
) -> None:
    engine, _ = game_engine()
    controller = controller_for(storage, engine, NeverSleep())
    await controller.start()
    engine.set_audio_preference("sm", True)
    controller.post_system_event(
        BrowserAudioCapabilityChangedEvent(GAME_ID, "sm", "sm-a", True)
    )
    await controller._queue.join()
    pending = await controller.submit_request(PlaySongRequest(GAME_ID, "sm"))
    assert controller.preparation_timeout_active
    controls = []
    controller.add_audio_control_listener(controls.append)

    recovery_id = await disconnect_songmaster(controller)
    assert controller.preparation_timeout_active is False
    assert controller.songmaster_reconnect_grace_active
    controller.post_system_event(
        AudioPreparationReadyEvent(
            GAME_ID,
            pending.preparation_id,
            "sm",
            "sm-a",
        )
    )
    await controller._queue.join()
    game = engine.active_game
    assert game is not None and game.songmaster_recovery is not None
    assert game.songmaster_recovery.recovery_id == recovery_id
    assert engine.state is GameState.ROUND_COMPLETE
    assert [
        command.reason for command in controls if isinstance(command, StopAudioCommand)
    ] == [AudioStopReason.SONGMASTER_LOSS]
    await controller.stop()


@pytest.mark.asyncio
async def test_disconnect_retires_playback_timer_and_old_timeout_is_stale(
    storage: tuple[Engine, Path],
) -> None:
    engine, _ = game_engine()
    controller = controller_for(storage, engine, NeverSleep())
    await controller.start()
    engine.set_audio_preference("sm", True)
    controller.post_system_event(
        BrowserAudioCapabilityChangedEvent(GAME_ID, "sm", "sm-a", True)
    )
    await controller._queue.join()
    pending = await controller.submit_request(PlaySongRequest(GAME_ID, "sm"))
    controller.post_system_event(
        AudioPreparationReadyEvent(
            GAME_ID,
            pending.preparation_id,
            "sm",
            "sm-a",
        )
    )
    await controller._queue.join()
    game = engine.active_game
    assert game is not None and game.active_round is not None
    round_id = game.active_round.round_id
    assert controller.playback_timeout_active
    controls = []
    controller.add_audio_control_listener(controls.append)

    await disconnect_songmaster(controller)
    assert controller.playback_timeout_active is False
    assert game.deck_pointer == 1
    controller.post_system_event(PlaybackTimeoutEvent(GAME_ID, round_id))
    await controller._queue.join()
    assert game.deck_pointer == 1
    assert game.last_voided_round is not None
    assert game.last_voided_round.reason is RoundVoidReason.SONGMASTER_DISCONNECTED
    assert [
        command.reason for command in controls if isinstance(command, StopAudioCommand)
    ] == [AudioStopReason.SONGMASTER_LOSS]
    await controller.stop()


@pytest.mark.asyncio
async def test_old_expiry_cannot_affect_closed_or_replacement_game(
    storage: tuple[Engine, Path],
) -> None:
    second_game_id = UUID(int=4102)
    engine, clock = game_engine(game_ids=(GAME_ID, second_game_id))
    sleep = ControlledGraceSleep()
    controller = controller_for(storage, engine, sleep)
    await controller.start()
    recovery_id = await disconnect_songmaster(controller)
    old_wake = await sleep.next_wait(10.0)
    clock.value = 109.0
    await controller.submit_request(RegisterConnectionRequest(GAME_ID, "sm", "sm-b"))
    assert old_wake.cancelled()
    await controller.submit_request(EndGameRequest(GAME_ID, "sm"))
    await controller.submit_request(CloseGameRequest(GAME_ID, "sm"))
    second = await controller.submit_request(
        CreateGameRequest("new-sm", "New Songmaster", "new-sm-a")
    )
    assert second.game_session_id == second_game_id

    await controller.submit_request(JoinGameRequest("new-player", "new-player-a", "New Player"))
    controller.post_system_event(
        MemberDisconnectedEvent(second_game_id, "new-sm", "new-sm-a")
    )
    await controller._queue.join()
    new_wake = await sleep.next_wait(10.0)
    recovery = second.songmaster_recovery
    assert recovery is not None

    clock.value = 111.0
    controller.post_system_event(
        SongmasterReconnectGraceExpiredEvent(GAME_ID, recovery_id)
    )
    await controller._queue.join()

    assert engine.active_game is second
    assert second.songmaster_browser_token == "new-sm"
    assert (
        controller.system_event_rejections[-1].error_type
        == SongmasterRecoveryInapplicableError.__name__
    )
    assert second.songmaster_recovery is recovery
    assert not new_wake.done()

    clock.value = 119.0
    new_wake.set_result(None)
    await asyncio.sleep(0)
    await controller._queue.join()
    assert second.songmaster_browser_token == "new-player"
    assert second.songmaster_recovery is None
    assert len(controller.system_event_rejections) == 1
    await controller.stop()


@pytest.mark.parametrize("automatic", [False, True])
def test_songmaster_change_preserves_playlist_deck_and_audio_selection(automatic: bool) -> None:
    engine, _ = game_engine()
    game = engine.active_game
    assert game is not None
    for token in ("sm", "p2"):
        engine.set_audio_preference(token, True)
        engine.set_browser_audio_capability(token, True)
    deck = game.deck
    playlist_ids = game.selected_playlist_ids
    pointer = game.deck_pointer
    if automatic:
        recovery = engine.begin_songmaster_recovery("sm", 100.0, 110.0)
        engine.expire_songmaster_recovery(GAME_ID, recovery.recovery_id, 110.0, "p1")
    else:
        engine.transfer_songmaster("sm", "p1")

    assert game.songmaster_browser_token == "p1"
    assert not game.songmaster.audio_enabled
    assert game.members["sm"].audio_enabled
    assert game.members["p2"].audio_enabled
    assert game.deck is deck and game.deck_pointer == pointer
    assert game.selected_playlist_ids == playlist_ids
    assert not game.playlist_selection_editable
    assert engine.play_song("p1").audio_target_browser_tokens == (
        {"p2"} if automatic else {"sm", "p2"}
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("incumbent_returns", [True, False])
async def test_recovery_after_reveal_keeps_answer_until_next_playback(
    storage: tuple[Engine, Path], incumbent_returns: bool,
) -> None:
    engine, clock = game_engine(contestants=("p1",))
    enter_state(engine, GameState.SCORING)
    game = engine.active_game
    first = engine.accept_score(GAME_ID, game.active_round.round_id, "sm", ScoringChoice.BOTH)
    enter_state(engine, GameState.SCORING)
    interrupted = game.active_round
    revealed = (game.displayed_deck_position, game.displayed_artist, game.displayed_title)

    controller = controller_for(storage, engine, NeverSleep())
    await controller.start()
    try:
        recovery_id = await disconnect_songmaster(controller)
        if incumbent_returns:
            token, connection = "sm", "sm-b"
            await controller.submit_request(RegisterConnectionRequest(GAME_ID, token, connection))
        else:
            token, connection = "p1", "p1-a"
            clock.value = 110.0
            controller.post_system_event(SongmasterReconnectGraceExpiredEvent(GAME_ID, recovery_id))
            await controller._queue.join()
            engine.set_audio_preference(token, True)

        controller.post_system_event(
            BrowserAudioCapabilityChangedEvent(GAME_ID, token, connection, True)
        )
        await controller._queue.join()
        pending = await controller.submit_request(PlaySongRequest(GAME_ID, token))
        assert controller.is_running
        assert engine.state is GameState.AUDIO_PREPARING
        assert (game.displayed_deck_position, game.displayed_artist, game.displayed_title) == revealed
        assert pending.deck_entry.original_position == 3

        controller.post_system_event(
            AudioPreparationReadyEvent(GAME_ID, pending.preparation_id, token, connection)
        )
        await controller._queue.join()
        assert engine.state is GameState.PLAYING
        assert game.active_round.original_deck_position == 3
        assert game.displayed_artist is game.displayed_title is None
        assert game.deck_pointer == 2 and game.skipped_deck_entries == ()
        assert game.completed_rounds == (first,)
        voided, = game.voided_rounds
        assert voided.active_round == interrupted and voided.answer_revealed
        assert game.members["p1"].committed_score == first.awarded_points
        await controller.submit_request(EndGameRequest(GAME_ID, token))
        archived = get_completed_game_history(storage[0], GAME_ID)
        assert archived == game.completed_game_history
        assert [entry.outcome.value for entry in archived.deck_entries][:2] == ["completed", "voided"]
    finally:
        await controller.stop()


@pytest.mark.asyncio
@pytest.mark.parametrize("operation", [
    "start", "play", "reveal_timeout", "acknowledge_failure",
    "songmaster_loss", "songmaster_loss_preparing", "songmaster_replacement",
    "contestant_loss", "contestant_replacement",
])
async def test_availability_read_failure_keeps_transitions_coherent(
    storage: tuple[Engine, Path], monkeypatch: pytest.MonkeyPatch, operation: str,
) -> None:
    engine, clock = game_engine(started=operation != "start")
    game = engine.active_game
    assert game is not None
    if operation == "start":
        engine.select_playlist("sm", playlist())
    engine.set_audio_preference("sm", True)
    engine.set_browser_audio_capability("sm", True)
    if operation.startswith("contestant"):
        engine.set_audio_preference("p1", True)
        engine.set_browser_audio_capability("p1", True)

    controller = controller_for(storage, engine, NeverSleep())
    use_sqlite_lock = operation in {"reveal_timeout", "acknowledge_failure", "contestant_loss"}
    database, _ = storage
    lock = None
    if use_sqlite_lock:
        @event.listens_for(database, "connect")
        def set_busy_timeout(connection, _):
            connection.execute("PRAGMA busy_timeout = 0")
    await controller.start()
    try:
        if operation in {"start", "play"}:
            request_type = StartGameRequest if operation == "start" else PlaySongRequest
            request = request_type(GAME_ID, "sm")
        else:
            pending = await controller.submit_request(PlaySongRequest(GAME_ID, "sm"))
            if operation == "acknowledge_failure":
                controller.post_system_event(
                    AudioPreparationFailedEvent(GAME_ID, pending.preparation_id, "sm", "sm-a")
                )
                await controller._queue.join()
                request = AcknowledgeAudioPreparationFailureRequest(
                    GAME_ID, pending.preparation_id, "sm"
                )
            elif operation != "songmaster_loss_preparing":
                for token in pending.audio_target_browser_tokens:
                    controller.post_system_event(
                        AudioPreparationReadyEvent(GAME_ID, pending.preparation_id, token, f"{token}-a")
                    )
                await controller._queue.join()
                assert game.active_round is not None
                if operation == "reveal_timeout":
                    clock.value = game.active_round.playback_deadline_monotonic
                    round_id = game.active_round.round_id
                    controller.post_system_event(PlaybackTimeoutEvent(GAME_ID, round_id))
                    await controller._queue.join()
                    request = RevealRequest(GAME_ID, round_id, "sm")

        controller.post_system_event(
            BrowserAudioCapabilityChangedEvent(GAME_ID, "sm", "sm-a", True)
        )
        await controller._queue.join()
        source = engine.state
        revision = controller.latest_projection
        active = game.active_round
        responses = game.audio_preparation_responses
        checked_tracks = []

        def unavailable(_database, track_id):
            if operation == "play" and track_id == 1:
                return  # A missing entry precedes the read failure in this scan.
            raise OperationalError("SELECT", {}, RuntimeError("injected catalog read failure"))

        def check_availability(track_id):
            checked_tracks.append(track_id)
            return is_track_available(*storage, track_id)

        if use_sqlite_lock:
            lock = database.connect()
            lock.exec_driver_sql("BEGIN EXCLUSIVE")
        else:
            monkeypatch.setattr("who_sings_that.application.start_game.get_track_by_id", unavailable)
        monkeypatch.setattr(engine, "_track_is_available", check_availability)
        if operation in {"start", "play", "reveal_timeout", "acknowledge_failure"}:
            with pytest.raises(TrackAvailabilityError) as rejected:
                await controller.submit_request(request)
            if lock is not None:
                assert "database is locked" in str(rejected.value.__cause__)
                lock.close()
            assert controller.is_running
            assert engine.state is source and controller.latest_projection is revision
            assert game.deck_pointer == 0
            assert game.active_round is active and game.audio_preparation_responses is responses
            assert game.skipped_deck_entries == game.completed_rounds == ()
            if operation == "start":
                assert game.started_at is None and game.playlist_selection_editable
            elif operation == "reveal_timeout":
                assert game.displayed_artist is game.displayed_title is None

            available_checks = []

            def available(track_id):
                available_checks.append(track_id)
                return True

            monkeypatch.setattr(engine, "_track_is_available", available)
            await controller.submit_request(request)
            assert len(available_checks) == 1
            assert game.deck_pointer == int(operation in {"reveal_timeout", "acknowledge_failure"})
        else:
            token = "p1" if operation.startswith("contestant") else "sm"
            if operation.endswith("replacement"):
                await controller.submit_request(RegisterConnectionRequest(GAME_ID, token, f"{token}-b"))
                assert game.members[token].connected
            else:
                controller.post_system_event(MemberDisconnectedEvent(GAME_ID, token, f"{token}-a"))
                await controller._queue.join()
                assert not game.members[token].connected

            assert controller.is_running and engine.state is GameState.ROUND_COMPLETE
            assert not controller.playback_timeout_active and not controller.preparation_timeout_active
            assert game.pending_audio_preparation is game.active_round is None
            assert game.skipped_deck_entries == () and not game.deck_exhausted
            consumed = int(operation != "songmaster_loss_preparing")
            assert game.deck_pointer == len(game.voided_rounds) == consumed
            if game.songmaster_recovery:
                await controller.submit_request(RegisterConnectionRequest(GAME_ID, "sm", "sm-b"))
            controller.post_system_event(
                BrowserAudioCapabilityChangedEvent(GAME_ID, "sm", "sm-a" if token == "p1" else "sm-b", True)
            )
            await controller._queue.join()
            with pytest.raises(TrackAvailabilityError) as rejected:
                await controller.submit_request(PlaySongRequest(GAME_ID, "sm"))
            if lock is not None:
                assert "database is locked" in str(rejected.value.__cause__)
                lock.close()
            assert game.deck_pointer == consumed and game.skipped_deck_entries == ()
            monkeypatch.setattr(engine, "_track_is_available", lambda _: True)
            next_pending = await controller.submit_request(PlaySongRequest(GAME_ID, "sm"))
            assert next_pending.deck_entry.original_position == consumed + 1
        assert checked_tracks
        assert all(member.committed_score == 0 for member in game.members.values())
    finally:
        if lock is not None:
            lock.close()
        await controller.stop()
