import asyncio
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from uuid import UUID

import pytest

import who_sings_that.application.controller as controller_module
from who_sings_that.application import (
    AcceptScoreRequest,
    AcknowledgeAudioPreparationFailureRequest,
    AudioPreparationFailedEvent,
    AudioPreparationReadyEvent,
    BuzzRequest,
    CloseGameRequest,
    CorrectScoreRequest,
    CreateGameRequest,
    EndGameRequest,
    FinishGameRequest,
    GameController,
    MemberDisconnectedEvent,
    PlaybackTimeoutEvent,
    PlaySongRequest,
    RetryCompletedGamePersistenceRequest,
    RevealRequest,
)
from who_sings_that.database import (
    CompletedGameHistoryPersistenceError,
    create_sqlite_engine,
    get_completed_game_history,
    list_completed_games,
)
from who_sings_that.database.initialize import initialize_database
from who_sings_that.domain import (
    GameEngine,
    GameSettings,
    GameState,
    HistoricalDeckOutcome,
    ResolvedPlaylist,
    RoundVoidReason,
    ScoringChoice,
    SelectedPlaylistSnapshot,
    SongmasterEventReason,
    SongmasterRecoveryInapplicableError,
    TrackReference,
    UnauthorizedCloseGameError,
)

GAME_IDS = (UUID(int=7001), UUID(int=7002))
PREPARATION_IDS = tuple(UUID(int=value) for value in range(7101, 7110))
ROUND_IDS = tuple(UUID(int=value) for value in range(7201, 7210))


class AdvancingClock:
    def __init__(self) -> None:
        self.value = datetime(2026, 11, 11, 12, 0, tzinfo=UTC)

    def __call__(self) -> datetime:
        current = self.value
        self.value += timedelta(seconds=1)
        return current


class MutableMonotonicClock:
    def __init__(self) -> None:
        self.value = 100.0

    def __call__(self) -> float:
        return self.value


class Values:
    def __init__(self, values: tuple[UUID, ...]) -> None:
        self._values = iter(values)

    def __call__(self) -> UUID:
        return next(self._values)


async def never_sleep(_: float) -> None:
    await asyncio.Event().wait()


def resolved_playlist(*tracks: TrackReference) -> ResolvedPlaylist:
    return ResolvedPlaylist(
        SelectedPlaylistSnapshot(
            "80000000-0000-4000-8000-000000000001",
            "History Playlist",
            datetime(2026, 1, 1, tzinfo=UTC),
            len(tracks),
        ),
        tracks,
    )


def started_game(
    *tracks: TrackReference,
) -> tuple[GameEngine, MutableMonotonicClock]:
    monotonic = MutableMonotonicClock()
    engine = GameEngine(
        GameSettings(playback_duration_seconds=30),
        clock=AdvancingClock(),
        monotonic_clock=monotonic,
        game_id_factory=Values(GAME_IDS),
        preparation_id_factory=Values(PREPARATION_IDS),
        round_id_factory=Values(ROUND_IDS),
        shuffle=lambda values: None,
    )
    engine.create_game("sm", "Songmaster")
    engine.join_game("p1", "Player One")
    engine.set_audio_preference("sm", False)
    engine.set_audio_preference("p1", True)
    engine.set_browser_audio_capability("p1", True)
    engine.select_playlist("sm", resolved_playlist(*tracks))
    engine.start_game("sm")
    return engine, monotonic


def controller_for(engine: GameEngine, database_path: Path, music_root: Path):
    database_engine = create_sqlite_engine(database_path)
    controller = GameController(
        database_engine,
        music_root,
        game_engine=engine,
        preparation_timeout_sleep=never_sleep,
        playback_timeout_sleep=never_sleep,
    )
    game = engine.active_game
    assert game is not None
    controller.connection_registry.register(game.game_session_id, "sm", "sm-conn")
    controller.connection_registry.register(game.game_session_id, "p1", "p1-conn")
    return controller, database_engine


async def ready_current_round(controller: GameController) -> UUID:
    game = controller.game_engine.active_game
    assert game is not None
    pending = await controller.submit_request(PlaySongRequest(GAME_IDS[0], "sm"))
    controller.post_system_event(
        AudioPreparationReadyEvent(
            GAME_IDS[0],
            pending.preparation_id,
            "p1",
            "p1-conn",
        )
    )
    await controller._queue.join()
    assert game.active_round is not None
    return game.active_round.round_id


@pytest.mark.asyncio
async def test_complete_game_history_captures_all_outcomes_and_survives_close(
    tmp_path: Path,
) -> None:
    database_path = tmp_path / "complete.sqlite3"
    initialize_database(database_path)
    music_root = tmp_path / "music"
    music_root.mkdir()
    tracks = (
        TrackReference(1, Decimal("180.5"), "Buzz Artist", "Buzz Title"),
        TrackReference(2, 180, "Timeout Artist", "Timeout Title"),
        TrackReference(3, 180, "Failed Artist", "Failed Title"),
        TrackReference(4, 180, "Voided Artist", "Voided Title"),
        TrackReference(5, 5, "Short Artist", "Short Title"),
    )
    engine, monotonic = started_game(*tracks)
    controller, database_engine = controller_for(
        engine,
        database_path,
        music_root,
    )
    await controller.start()

    first_round = await ready_current_round(controller)
    monotonic.value = 105.0
    await controller.submit_request(
        BuzzRequest(GAME_IDS[0], first_round, "p1", "p1-conn")
    )
    await controller.submit_request(RevealRequest(GAME_IDS[0], first_round, "sm"))
    initial = await controller.submit_request(
        AcceptScoreRequest(
            GAME_IDS[0],
            first_round,
            "sm",
            ScoringChoice.BOTH,
        )
    )
    corrected = await controller.submit_request(
        CorrectScoreRequest(
            GAME_IDS[0],
            first_round,
            "sm",
            ScoringChoice.ARTIST,
        )
    )
    assert corrected.awarded_points < initial.awarded_points

    monotonic.value = 200.0
    second_round = await ready_current_round(controller)
    monotonic.value = 230.0
    controller.post_system_event(PlaybackTimeoutEvent(GAME_IDS[0], second_round))
    await controller._queue.join()
    await controller.submit_request(RevealRequest(GAME_IDS[0], second_round, "sm"))

    pending = await controller.submit_request(PlaySongRequest(GAME_IDS[0], "sm"))
    controller.post_system_event(
        AudioPreparationFailedEvent(
            GAME_IDS[0],
            pending.preparation_id,
            "p1",
            "p1-conn",
        )
    )
    await controller._queue.join()
    await controller.submit_request(
        AcknowledgeAudioPreparationFailureRequest(
            GAME_IDS[0],
            pending.preparation_id,
            "sm",
        )
    )

    monotonic.value = 300.0
    await ready_current_round(controller)
    controller.post_system_event(
        MemberDisconnectedEvent(GAME_IDS[0], "p1", "p1-conn")
    )
    await controller._queue.join()
    finalization = await controller.submit_request(FinishGameRequest(GAME_IDS[0], "sm"))

    game = engine.active_game
    assert game is not None
    assert controller.is_completed_history_persisted(GAME_IDS[0]) is True
    assert finalization.final_standings[0].score == corrected.awarded_points
    history = get_completed_game_history(database_engine, GAME_IDS[0])
    assert history is not None
    assert [entry.outcome for entry in history.deck_entries] == [
        HistoricalDeckOutcome.COMPLETED,
        HistoricalDeckOutcome.COMPLETED,
        HistoricalDeckOutcome.SKIPPED,
        HistoricalDeckOutcome.VOIDED,
        HistoricalDeckOutcome.SKIPPED,
    ]
    assert history.deck_entries[0].awarded_points == corrected.awarded_points
    assert history.deck_entries[0].scoring_choice is ScoringChoice.ARTIST
    assert history.deck_entries[1].awarded_points == 0
    assert history.deck_entries[1].buzzing_participant_id is None
    assert history.deck_entries[2].effective_playback_offset_seconds == Decimal(30)
    assert history.deck_entries[3].void_reason is RoundVoidReason.PLAYBACK_CLIENT_LOST
    assert history.deck_entries[4].effective_playback_offset_seconds is None
    assert len({entry.round_id for entry in history.deck_entries if entry.round_id}) == 3
    assert history.selected_playlists[0].playlist_name == "History Playlist"
    assert history.songmaster_events[0].reason is SongmasterEventReason.INITIAL_ASSIGNMENT

    await controller.submit_request(CloseGameRequest(GAME_IDS[0], "sm"))
    assert engine.state is GameState.NO_GAME
    await controller.submit_request(CreateGameRequest("sm", "Fresh", "fresh-conn"))
    assert get_completed_game_history(database_engine, GAME_IDS[0]) == history
    assert list_completed_games(database_engine)[0].game_session_id == GAME_IDS[0]
    await controller.stop()
    database_engine.dispose()

    reopened = create_sqlite_engine(database_path)
    assert get_completed_game_history(reopened, GAME_IDS[0]) == history
    reopened.dispose()


@pytest.mark.asyncio
async def test_close_releases_archive_markers_across_games(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    database_path = tmp_path / "repeated.sqlite3"
    initialize_database(database_path)
    database_engine = create_sqlite_engine(database_path)
    controller = GameController(database_engine, tmp_path)
    real_save = controller_module.save_completed_game_history
    archive_writes = []
    histories = {}

    def record_save(engine, history):
        archive_writes.append(history.game_session_id)
        return real_save(engine, history)

    monkeypatch.setattr(controller_module, "save_completed_game_history", record_save)
    await controller.start()
    try:
        for index in range(5):
            game = await controller.submit_request(
                CreateGameRequest("sm", "Songmaster", f"connection-{index}")
            )
            game_id = game.game_session_id
            assert controller._persisted_completed_game_ids == set()
            await controller.submit_request(EndGameRequest(game_id, "sm"))
            assert controller._persisted_completed_game_ids == {game_id}
            history = get_completed_game_history(database_engine, game_id)
            assert history is not None
            histories[game_id] = history

            with pytest.raises(UnauthorizedCloseGameError):
                await controller.submit_request(CloseGameRequest(game_id, "other"))
            assert controller.game_engine.active_game is game
            assert controller.game_engine.state is GameState.FINISHED
            assert controller._persisted_completed_game_ids == {game_id}

            await controller.submit_request(CloseGameRequest(game_id, "sm"))
            assert controller.game_engine.state is GameState.NO_GAME
            assert controller._persisted_completed_game_ids == set()
            assert archive_writes == list(histories)
    finally:
        await controller.stop()
        database_engine.dispose()

    reopened = create_sqlite_engine(database_path)
    try:
        assert {entry.game_session_id for entry in list_completed_games(reopened)} == set(
            histories
        )
        for game_id, history in histories.items():
            assert get_completed_game_history(reopened, game_id) == history
    finally:
        reopened.dispose()


@pytest.mark.asyncio
async def test_failed_finalization_write_retains_finished_game_for_retry_and_close(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    database_path = tmp_path / "retry.sqlite3"
    initialize_database(database_path)
    music_root = tmp_path / "music"
    music_root.mkdir()
    engine, _ = started_game(TrackReference(1, 30, "Artist", "Title"))
    engine.set_game_settings(
        "sm", GameSettings(playback_duration_seconds=10_000),
        confirmed_warnings=("majority_ineligible",),
    )
    controller, database_engine = controller_for(engine, database_path, music_root)
    real_save = controller_module.save_completed_game_history

    def fail_save(*args, **kwargs):
        raise CompletedGameHistoryPersistenceError("injected write failure")

    monkeypatch.setattr(controller_module, "save_completed_game_history", fail_save)
    await controller.start()

    with pytest.raises(CompletedGameHistoryPersistenceError):
        await controller.submit_request(FinishGameRequest(GAME_IDS[0], "sm"))
    assert engine.state is GameState.FINISHED
    assert engine.active_game is not None
    assert controller.is_completed_history_persisted(GAME_IDS[0]) is False
    assert get_completed_game_history(database_engine, GAME_IDS[0]) is None

    with pytest.raises(CompletedGameHistoryPersistenceError):
        await controller.submit_request(CloseGameRequest(GAME_IDS[0], "sm"))
    assert engine.state is GameState.FINISHED
    assert engine.active_game is not None
    assert controller.is_running is True
    assert controller.is_completed_history_persisted(GAME_IDS[0]) is False
    assert get_completed_game_history(database_engine, GAME_IDS[0]) is None

    monkeypatch.setattr(controller_module, "save_completed_game_history", real_save)
    await controller.submit_request(
        RetryCompletedGamePersistenceRequest(GAME_IDS[0], "sm")
    )
    assert controller.is_completed_history_persisted(GAME_IDS[0]) is True
    monkeypatch.setattr(controller_module, "save_completed_game_history", fail_save)
    await controller.submit_request(CloseGameRequest(GAME_IDS[0], "sm"))
    assert engine.state is GameState.NO_GAME
    assert controller.is_completed_history_persisted(GAME_IDS[0]) is False
    assert get_completed_game_history(database_engine, GAME_IDS[0]) is not None
    await controller.stop()
    database_engine.dispose()


@pytest.mark.asyncio
async def test_end_game_during_playing_persists_unfinished_round_as_void(
    tmp_path: Path,
) -> None:
    database_path = tmp_path / "early-end.sqlite3"
    initialize_database(database_path)
    music_root = tmp_path / "music"
    music_root.mkdir()
    engine, _ = started_game(
        TrackReference(1, 180, "Started Artist", "Started Title"),
        TrackReference(2, 180, "Future Artist", "Future Title"),
    )
    controller, database_engine = controller_for(engine, database_path, music_root)
    await controller.start()
    await ready_current_round(controller)

    await controller.submit_request(EndGameRequest(GAME_IDS[0], "sm"))

    history = get_completed_game_history(database_engine, GAME_IDS[0])
    assert history is not None
    assert history.deck_entries[0].outcome is HistoricalDeckOutcome.VOIDED
    assert history.deck_entries[0].void_reason is RoundVoidReason.GAME_ENDED
    assert history.deck_entries[0].round_termination_reason is None
    assert history.deck_entries[0].awarded_points is None
    assert history.deck_entries[1].outcome is HistoricalDeckOutcome.UNPLAYED
    await controller.stop()
    database_engine.dispose()


def test_songmaster_history_distinguishes_reconnect_and_role_succession() -> None:
    reconnect_engine, _ = started_game(
        TrackReference(1, 180, "Artist", "Title")
    )
    reconnect_game = reconnect_engine.active_game
    assert reconnect_game is not None
    recovery = reconnect_engine.begin_songmaster_recovery("sm", 100.0, 110.0)
    reconnect_engine.recover_original_songmaster("sm", 105.0)

    with pytest.raises(SongmasterRecoveryInapplicableError):
        reconnect_engine.recover_original_songmaster("sm", 106.0)
    assert [event.reason for event in reconnect_game.songmaster_events] == [
        SongmasterEventReason.INITIAL_ASSIGNMENT,
        SongmasterEventReason.ORIGINAL_RECONNECTED,
    ]
    assert reconnect_game.songmaster_events[-1].previous_songmaster_browser_token == (
        reconnect_game.songmaster_events[-1].resulting_songmaster_browser_token
    )
    assert recovery.recovery_id is not None

    reconnect_engine.end_game(GAME_IDS[0], "sm")
    frozen_history = reconnect_game.completed_game_history
    finished_recovery = reconnect_engine.begin_songmaster_recovery(
        "sm",
        120.0,
        130.0,
    )
    reconnect_engine.expire_songmaster_recovery(
        GAME_IDS[0],
        finished_recovery.recovery_id,
        130.0,
        "p1",
    )
    assert reconnect_game.completed_game_history is frozen_history
    assert [event.reason for event in reconnect_game.songmaster_events] == [
        SongmasterEventReason.INITIAL_ASSIGNMENT,
        SongmasterEventReason.ORIGINAL_RECONNECTED,
    ]

    failover_engine, _ = started_game(
        TrackReference(1, 180, "Artist", "Title")
    )
    failover_game = failover_engine.active_game
    assert failover_game is not None
    failover_engine.transfer_songmaster("sm", "p1")
    active = failover_engine.begin_songmaster_recovery("p1", 200.0, 210.0)
    failover_engine.expire_songmaster_recovery(
        GAME_IDS[0],
        active.recovery_id,
        210.0,
        "sm",
    )
    failover_engine.end_game(GAME_IDS[0], "sm")

    history = failover_game.completed_game_history
    assert history is not None
    assert [event.reason for event in history.songmaster_events] == [
        SongmasterEventReason.INITIAL_ASSIGNMENT,
        SongmasterEventReason.MANUAL_TRANSFER,
        SongmasterEventReason.AUTOMATIC_FAILOVER,
    ]
    assert history.songmaster_events[-1].previous_participant_id == 2
    assert history.songmaster_events[-1].resulting_participant_id == 1


@pytest.mark.asyncio
@pytest.mark.parametrize("overflow_at", ["root", "deck_entry"])
async def test_sqlite_history_binding_overflow_uses_recoverable_persistence_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, overflow_at: str,
) -> None:
    database_path = tmp_path / "overflow.sqlite3"
    initialize_database(database_path)
    music_root = tmp_path / "music"
    music_root.mkdir()
    engine, _ = started_game(TrackReference(1, 30, "Artist", "Title"))
    controller, database = controller_for(engine, database_path, music_root)
    persist = controller_module.save_completed_game_history

    def write_with_overflow(database, history):
        # Simulate a conversion failure after producing the valid frozen
        # snapshot, at either the root or a child SQLite integer binding.
        if overflow_at == "root":
            history = replace(history, playback_offset_seconds=2**63)
        else:
            entry, = history.deck_entries
            history = replace(
                history,
                deck_entries=(replace(entry, configured_playback_offset_seconds=2**63),),
            )
        return persist(database, history)

    monkeypatch.setattr(controller_module, "save_completed_game_history", write_with_overflow)
    await controller.start()
    try:
        with pytest.raises(CompletedGameHistoryPersistenceError) as error:
            await controller.submit_request(EndGameRequest(GAME_IDS[0], "sm"))
        assert isinstance(error.value.__cause__, OverflowError)
        assert controller.is_running and engine.state is GameState.FINISHED
        assert list_completed_games(database) == ()
        assert not controller.is_completed_history_persisted(GAME_IDS[0])
        monkeypatch.setattr(controller_module, "save_completed_game_history", persist)
        await controller.submit_request(RetryCompletedGamePersistenceRequest(GAME_IDS[0], "sm"))
        assert get_completed_game_history(database, GAME_IDS[0]) == engine.active_game.completed_game_history
    finally:
        await controller.stop()
        database.dispose()
