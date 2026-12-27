import asyncio
from bisect import bisect_right
from collections.abc import Iterator
from dataclasses import fields
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from uuid import UUID

import pytest
from sqlalchemy import Engine, event, text
from sqlalchemy.exc import OperationalError

from who_sings_that.application import (
    AcceptScoreRequest,
    AudioPreparationReadyEvent,
    BuzzRequest,
    CloseGameRequest,
    CorrectScoreRequest,
    CreateGameRequest,
    EndGameRequest,
    FinishGameRequest,
    GameController,
    PlaySongRequest,
    RevealRequest,
    SelectProvisionalScoreRequest,
    StaleGameSessionError,
    SurrenderRequest,
)
from who_sings_that.application.start_game import is_track_available
from who_sings_that.catalog import (
    MediaStatus,
    MetadataSource,
    MetadataStatus,
    TrackMetadata,
)
from who_sings_that.database import (
    create_sqlite_engine,
    get_completed_game_history,
    import_tracks,
)
from who_sings_that.database.initialize import initialize_database
from who_sings_that.database.playback_scoring import (
    read_playback_scoring,
    save_playback_scoring,
)
from who_sings_that.database.scoring_configuration import load_scoring_configuration
from who_sings_that.domain import (
    BuzzNotAllowedError,
    GameEngine,
    GameFinalizationResult,
    GameSettings,
    GameState,
    ResolvedPlaylist,
    ScoreCorrectionNotAllowedError,
    ScoringChoice,
    ScoringNotAllowedError,
    SelectedPlaylistSnapshot,
    TrackReference,
    UnauthorizedScoringError,
    calculate_points,
)
from who_sings_that.domain.engine import (
    PlaySongNotAllowedError,
    TrackAvailabilityError,
    UnauthorizedEndGameError,
)
from who_sings_that.domain.scoring import ScoringConfiguration

GAME_ID = UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")
PLAYLIST_CREATED_AT = datetime(2025, 1, 2, 3, 4, tzinfo=UTC)
TRACKS = (
    TrackReference(10, 180, "First Artist", "First Title"),
    TrackReference(20, 180, "Second Artist", "Second Title"),
    TrackReference(30, 180, "Third Artist", "Third Title"),
)


class AdvancingClock:
    def __init__(self) -> None:
        self.value = datetime(2026, 11, 11, 10, 0, tzinfo=UTC)

    def __call__(self) -> datetime:
        result = self.value
        self.value += timedelta(minutes=1)
        return result


class MutableMonotonicClock:
    def __init__(self) -> None:
        self.value = 100.0

    def __call__(self) -> float:
        return self.value


class UUIDFactory:
    def __init__(self, start: int) -> None:
        self.value = start

    def __call__(self) -> UUID:
        result = UUID(int=self.value)
        self.value += 1
        return result


@pytest.fixture
def controller_storage(tmp_path: Path) -> Iterator[tuple[Engine, Path]]:
    database_path = tmp_path / "controller.sqlite3"
    initialize_database(database_path)
    database_engine = create_sqlite_engine(database_path)
    music_root = tmp_path / "music"
    music_root.mkdir()
    yield database_engine, music_root
    database_engine.dispose()


def resolved_playlist(*tracks: TrackReference) -> ResolvedPlaylist:
    resolved_tracks = tracks or TRACKS
    return ResolvedPlaylist(
        snapshot=SelectedPlaylistSnapshot(
            playlist_id="playlist",
            playlist_name="Playlist",
            playlist_created_at=PLAYLIST_CREATED_AT,
            playlist_song_count=len(resolved_tracks),
        ),
        tracks=resolved_tracks,
    )


def scoring_engine(*tracks: TrackReference, elapsed: float = 8, neither: int = 0):
    monotonic_clock = MutableMonotonicClock()
    engine = GameEngine(
        GameSettings(
            playback_duration_seconds=30,
            speed_bonus_plateau_percent=Decimal(10),
        ),
        scoring_configuration=ScoringConfiguration(neither_base_score=neither),
        clock=AdvancingClock(),
        monotonic_clock=monotonic_clock,
        game_id_factory=lambda: GAME_ID,
        preparation_id_factory=UUIDFactory(100),
        round_id_factory=UUIDFactory(200),
        shuffle=lambda values: None,
    )
    game = engine.create_game("songmaster-token", "Songmaster")
    engine.join_game("winner-token", "Winner")
    engine.set_audio_preference("songmaster-token", True)
    engine.set_browser_audio_capability("songmaster-token", True)
    engine.select_playlist("songmaster-token", resolved_playlist(*tracks))
    engine.start_game("songmaster-token")
    pending = engine.play_song("songmaster-token")
    engine.record_audio_preparation_ready(
        GAME_ID,
        pending.preparation_id,
        "songmaster-token",
    )
    assert game.active_round is not None
    active_round = game.active_round
    engine.accept_buzz(
        GAME_ID,
        active_round.round_id,
        "winner-token",
        active_round.playback_started_monotonic + elapsed,
    )
    engine.reveal_answer(GAME_ID, active_round.round_id, "songmaster-token")
    return engine, game, monotonic_clock, active_round


def make_controller(
    storage: tuple[Engine, Path],
    engine: GameEngine,
) -> GameController:
    database_engine, music_root = storage
    controller = GameController(database_engine, music_root, game_engine=engine)
    controller.connection_registry.register(
        GAME_ID, "songmaster-token", "connection-1"
    )
    controller.connection_registry.register(
        GAME_ID, "winner-token", "winner-connection"
    )
    return controller


def test_scoring_requests_are_small_typed_interfaces() -> None:
    expected_fields = [
        "game_session_id",
        "round_id",
        "requesting_browser_token",
        "scoring_choice",
    ]
    assert [field.name for field in fields(AcceptScoreRequest)] == expected_fields
    assert [field.name for field in fields(CorrectScoreRequest)] == expected_fields


@pytest.mark.asyncio
async def test_controller_dispatches_initial_scoring_and_repeated_corrections(
    controller_storage: tuple[Engine, Path],
) -> None:
    engine, game, _, active_round = scoring_engine()
    controller = make_controller(controller_storage, engine)
    await controller.start()

    initial = await controller.submit_request(
        AcceptScoreRequest(
            GAME_ID,
            active_round.round_id,
            "songmaster-token",
            ScoringChoice.ARTIST,
        )
    )
    corrected_both = await controller.submit_request(
        CorrectScoreRequest(
            GAME_ID,
            active_round.round_id,
            "songmaster-token",
            ScoringChoice.BOTH,
        )
    )
    corrected_neither = await controller.submit_request(
        CorrectScoreRequest(
            GAME_ID,
            active_round.round_id,
            "songmaster-token",
            ScoringChoice.NEITHER,
        )
    )

    assert initial.scoring_choice is ScoringChoice.ARTIST
    assert corrected_both.scoring_choice is ScoringChoice.BOTH
    assert corrected_neither.scoring_choice is ScoringChoice.NEITHER
    assert game.members["winner-token"].committed_score == 0
    assert controller.is_running is True
    await controller.stop()


@pytest.mark.asyncio
async def test_controller_returns_expected_scoring_rejections_and_keeps_running(
    controller_storage: tuple[Engine, Path],
) -> None:
    engine, game, _, active_round = scoring_engine()
    controller = make_controller(controller_storage, engine)
    await controller.start()

    with pytest.raises(UnauthorizedScoringError):
        await controller.submit_request(
            AcceptScoreRequest(
                GAME_ID,
                active_round.round_id,
                "winner-token",
                ScoringChoice.BOTH,
            )
        )
    with pytest.raises(ScoringNotAllowedError):
        await controller.submit_request(
            AcceptScoreRequest(
                UUID(int=999),
                active_round.round_id,
                "songmaster-token",
                ScoringChoice.BOTH,
            )
        )

    assert game.members["winner-token"].committed_score == 0
    result = await controller.submit_request(
        AcceptScoreRequest(
            GAME_ID,
            active_round.round_id,
            "songmaster-token",
            ScoringChoice.BOTH,
        )
    )
    assert result.awarded_points > 0
    assert controller.is_running is True
    await controller.stop()


@pytest.mark.asyncio
async def test_fifo_correction_before_play_applies_then_closes_window(
    controller_storage: tuple[Engine, Path],
) -> None:
    engine, game, _, active_round = scoring_engine()
    controller = make_controller(controller_storage, engine)
    await controller.start()
    await controller.submit_request(
        AcceptScoreRequest(
            GAME_ID,
            active_round.round_id,
            "songmaster-token",
            ScoringChoice.ARTIST,
        )
    )

    correction_task = asyncio.create_task(
        controller.submit_request(
            CorrectScoreRequest(
                GAME_ID,
                active_round.round_id,
                "songmaster-token",
                ScoringChoice.BOTH,
            )
        )
    )
    await asyncio.sleep(0)
    play_task = asyncio.create_task(
        controller.submit_request(PlaySongRequest(GAME_ID, "songmaster-token"))
    )
    correction, pending = await asyncio.gather(correction_task, play_task)

    assert correction.scoring_choice is ScoringChoice.BOTH
    assert pending is game.pending_audio_preparation
    assert engine.state is GameState.AUDIO_PREPARING
    assert game.members["winner-token"].committed_score == correction.awarded_points
    assert game.scoring_correction_round_id is None
    await controller.stop()


@pytest.mark.asyncio
async def test_fifo_play_before_correction_makes_correction_stale(
    controller_storage: tuple[Engine, Path],
) -> None:
    engine, game, _, active_round = scoring_engine()
    controller = make_controller(controller_storage, engine)
    await controller.start()
    initial = await controller.submit_request(
        AcceptScoreRequest(
            GAME_ID,
            active_round.round_id,
            "songmaster-token",
            ScoringChoice.ARTIST,
        )
    )

    play_task = asyncio.create_task(
        controller.submit_request(PlaySongRequest(GAME_ID, "songmaster-token"))
    )
    await asyncio.sleep(0)
    correction_task = asyncio.create_task(
        controller.submit_request(
            CorrectScoreRequest(
                GAME_ID,
                active_round.round_id,
                "songmaster-token",
                ScoringChoice.BOTH,
            )
        )
    )
    await play_task
    with pytest.raises(ScoreCorrectionNotAllowedError):
        await correction_task

    assert engine.state is GameState.AUDIO_PREPARING
    assert game.members["winner-token"].committed_score == initial.awarded_points
    assert controller.is_running is True
    await controller.stop()


@pytest.mark.asyncio
@pytest.mark.parametrize("custom_scoring", [False, True])
async def test_one_song_controller_cycle_corrects_then_explicitly_finalizes(
    controller_storage: tuple[Engine, Path],
    custom_scoring: bool,
) -> None:
    database, music_root = controller_storage
    if custom_scoring:
        with database.begin() as connection:
            connection.execute(text("""
                UPDATE scoring_configuration SET artist_base_score = '11',
                    title_base_score = '17', both_base_score = '43', maximum_score_multiplier = '2'
            """))
    rules = load_scoring_configuration(database)
    monotonic_clock = MutableMonotonicClock()
    engine = GameEngine(
        GameSettings(
            playback_duration_seconds=30,
            speed_bonus_plateau_percent=Decimal(10),
        ),
        scoring_configuration=rules,
        clock=AdvancingClock(),
        monotonic_clock=monotonic_clock,
        game_id_factory=lambda: GAME_ID,
        preparation_id_factory=UUIDFactory(100),
        round_id_factory=UUIDFactory(200),
        shuffle=lambda values: None,
    )
    game = engine.create_game("songmaster-token", "Songmaster")
    engine.join_game("winner-token", "Winner")
    engine.set_audio_preference("songmaster-token", True)
    engine.set_browser_audio_capability("songmaster-token", True)
    engine.select_playlist("songmaster-token", resolved_playlist(TRACKS[0]))
    engine.start_game("songmaster-token")
    controller = make_controller(controller_storage, engine)
    await controller.start()

    pending = await controller.submit_request(
        PlaySongRequest(GAME_ID, "songmaster-token")
    )
    assert controller.preparation_timeout_active is True
    controller.post_system_event(
        AudioPreparationReadyEvent(
            GAME_ID,
            pending.preparation_id,
            "songmaster-token",
            "connection-1",
        )
    )
    await controller._queue.join()
    assert game.active_round is not None
    active_round = game.active_round
    assert controller.preparation_timeout_active is False
    assert controller.playback_timeout_active is True

    if custom_scoring:
        playing = controller.latest_projection.public
        assert playing.scoring["base_points"] == {"artist": 11, "title": 17, "both": 43, "neither": 0}
        assert playing.scoring["maximum_multiplier"] == 2
        assert playing.scoring["plateau_end_seconds"] == 3
        artist_preview = playing.round_status["point_drops"]["artist"]
        assert artist_preview["initial_points"] == 22
        assert 22 - bisect_right(artist_preview["drop_times"], 8) == 19

        # Save both sections while the round is playing.
        original = read_playback_scoring(database)
        assert save_playback_scoring(database, original.fingerprint, original.values | {
            "playback_duration_seconds": "10", "artist_base_score": "7",
            "title_base_score": "13", "both_base_score": "65",
            "maximum_score_multiplier": "4.25",
        }) == {}
        assert game.settings.playback_duration_seconds == 30
        assert game.scoring_configuration == rules

    monotonic_clock.value = active_round.playback_started_monotonic + 8
    await controller.submit_request(
        BuzzRequest(
            GAME_ID,
            active_round.round_id,
            "winner-token",
            "winner-connection",
        )
    )
    await controller.submit_request(
        RevealRequest(GAME_ID, active_round.round_id, "songmaster-token")
    )
    if custom_scoring:
        await controller.submit_request(
            SelectProvisionalScoreRequest(
                GAME_ID, active_round.round_id, "songmaster-token", ScoringChoice.TITLE
            )
        )
        assert controller.latest_projection.public.round_status["provisional_points"] == 30
    initial = await controller.submit_request(
        AcceptScoreRequest(
            GAME_ID,
            active_round.round_id,
            "songmaster-token",
            ScoringChoice.ARTIST,
        )
    )

    assert engine.state is GameState.ROUND_COMPLETE
    assert game.deck_exhausted is True
    assert game.final_standings == ()
    assert game.scoring_correction_round_id == active_round.round_id
    assert controller.playback_timeout_active is False
    if custom_scoring:
        assert initial.awarded_points == 19
        for choice, award in [(ScoringChoice.TITLE, 30), (ScoringChoice.NEITHER, 0)]:
            changed = await controller.submit_request(
                CorrectScoreRequest(GAME_ID, active_round.round_id, "songmaster-token", choice)
            )
            assert changed.awarded_points == award
            assert game.members["winner-token"].committed_score == award

    with pytest.raises(StaleGameSessionError):
        await controller.submit_request(
            FinishGameRequest(UUID(int=999), "songmaster-token")
        )
    with pytest.raises(UnauthorizedEndGameError):
        await controller.submit_request(FinishGameRequest(GAME_ID, "winner-token"))
    game.songmaster.connected = False
    with pytest.raises(UnauthorizedEndGameError):
        await controller.submit_request(
            FinishGameRequest(GAME_ID, "songmaster-token")
        )
    game.songmaster.connected = True
    assert game.scoring_correction_round_id == active_round.round_id

    correction_task = asyncio.create_task(
        controller.submit_request(
            CorrectScoreRequest(
                GAME_ID,
                active_round.round_id,
                "songmaster-token",
                ScoringChoice.BOTH,
            )
        )
    )
    await asyncio.sleep(0)
    finalization_task = asyncio.create_task(
        controller.submit_request(FinishGameRequest(GAME_ID, "songmaster-token"))
    )
    corrected, finalization = await asyncio.gather(
        correction_task,
        finalization_task,
    )

    assert initial.awarded_points < corrected.awarded_points
    assert isinstance(finalization, GameFinalizationResult)
    assert engine.state is GameState.FINISHED
    assert game.final_standings[0].score == corrected.awarded_points
    assert game.scoring_correction_round_id is None
    assert game.pending_audio_preparation is None
    assert controller.preparation_timeout_active is False
    assert controller.playback_timeout_active is False
    with pytest.raises(PlaySongNotAllowedError):
        await controller.submit_request(
            PlaySongRequest(GAME_ID, "songmaster-token")
        )
    assert controller.is_running is True
    if custom_scoring:
        assert corrected.awarded_points == 78
        archive = get_completed_game_history(database, GAME_ID)
        assert archive.deck_entries[0].scoring_multiplier == Decimal(2) - Decimal(5) / 27
        assert archive.deck_entries[0].base_score == 43
        assert archive.scoring_configuration == rules
        assert archive.deck_entries[0].awarded_points == 78
        await controller.submit_request(CloseGameRequest(GAME_ID, "songmaster-token"))
        later_game = await controller.submit_request(
            CreateGameRequest("later-token", "Later", "later-connection")
        )
        assert later_game.scoring_configuration == ScoringConfiguration(7, 13, 65, Decimal("4.25"))
    await controller.stop()

    if custom_scoring:
        restarted = GameController(database, music_root)
        await restarted.start()
        try:
            restarted_game = await restarted.submit_request(
                CreateGameRequest("restart-token", "Restarted", "restart-connection")
            )
            assert restarted_game.scoring_configuration == ScoringConfiguration(
                7, 13, 65, Decimal("4.25")
            )
            assert get_completed_game_history(database, GAME_ID) == archive
        finally:
            await restarted.stop()


@pytest.mark.asyncio
async def test_fifo_finalization_before_correction_rejects_correction(
    controller_storage: tuple[Engine, Path],
) -> None:
    engine, game, _, active_round = scoring_engine(TRACKS[0])
    controller = make_controller(controller_storage, engine)
    await controller.start()
    initial = await controller.submit_request(
        AcceptScoreRequest(
            GAME_ID,
            active_round.round_id,
            "songmaster-token",
            ScoringChoice.ARTIST,
        )
    )

    finalization_task = asyncio.create_task(
        controller.submit_request(FinishGameRequest(GAME_ID, "songmaster-token"))
    )
    await asyncio.sleep(0)
    correction_task = asyncio.create_task(
        controller.submit_request(
            CorrectScoreRequest(
                GAME_ID,
                active_round.round_id,
                "songmaster-token",
                ScoringChoice.BOTH,
            )
        )
    )

    finalization = await finalization_task
    with pytest.raises(ScoreCorrectionNotAllowedError):
        await correction_task

    assert isinstance(finalization, GameFinalizationResult)
    assert engine.state is GameState.FINISHED
    assert game.final_standings[0].score == initial.awarded_points
    assert controller.preparation_timeout_active is False
    assert controller.playback_timeout_active is False
    assert controller.is_running is True
    await controller.stop()


@pytest.mark.asyncio
@pytest.mark.parametrize("first_choice, neither", [(ScoringChoice.BOTH, 0), (ScoringChoice.NEITHER, -100)])
async def test_two_successive_rounds_keep_cumulative_scoring_isolated(
    controller_storage: tuple[Engine, Path], first_choice, neither,
) -> None:
    engine, game, monotonic_clock, first_round = scoring_engine(neither=neither)
    controller = make_controller(controller_storage, engine)
    await controller.start()
    first = await controller.submit_request(
        AcceptScoreRequest(
            GAME_ID,
            first_round.round_id,
            "songmaster-token",
            ScoringChoice.ARTIST,
        )
    )
    first = await controller.submit_request(
        CorrectScoreRequest(
            GAME_ID,
            first_round.round_id,
            "songmaster-token",
            first_choice,
        )
    )

    monotonic_clock.value = 200
    pending = await controller.submit_request(
        PlaySongRequest(GAME_ID, "songmaster-token")
    )
    controller.post_system_event(
        AudioPreparationReadyEvent(
            GAME_ID,
            pending.preparation_id,
            "songmaster-token",
            "connection-1",
        )
    )
    await controller._queue.join()
    assert game.active_round is not None
    second_round = game.active_round
    with pytest.raises(BuzzNotAllowedError):
        await controller.submit_request(
            SurrenderRequest(GAME_ID, first_round.round_id, "winner-token", "winner-connection")
        )
    assert game.surrender_counts() == (0, 2)
    monotonic_clock.value = second_round.playback_started_monotonic + 15
    await controller.submit_request(
        BuzzRequest(
            GAME_ID,
            second_round.round_id,
            "winner-token",
            "winner-connection",
        )
    )
    await controller.submit_request(
        RevealRequest(GAME_ID, second_round.round_id, "songmaster-token")
    )
    second = await controller.submit_request(
        AcceptScoreRequest(
            GAME_ID,
            second_round.round_id,
            "songmaster-token",
            ScoringChoice.TITLE,
        )
    )
    second = await controller.submit_request(
        CorrectScoreRequest(
            GAME_ID,
            second_round.round_id,
            "songmaster-token",
            ScoringChoice.NEITHER,
        )
    )

    assert first.awarded_points == calculate_points(
        first_choice, 30, Decimal(".1"), 8, game.scoring_configuration
    )
    assert second.awarded_points == neither
    assert game.members["winner-token"].committed_score == first.awarded_points + neither
    assert game.last_completed_round is second
    assert game.scoring_correction_round_id == second_round.round_id
    await controller.stop()


@pytest.mark.asyncio
async def test_score_acceptance_is_retryable_under_sqlite_exclusive_lock(
    controller_storage: tuple[Engine, Path],
) -> None:
    database, music_root = controller_storage
    relative_path = Path("next.mp3")
    (music_root / relative_path).write_bytes(b"synthetic media")
    stored, = import_tracks(database, [
        TrackMetadata(
            relative_path=relative_path,
            artist="Next Artist",
            title="Next Title",
            duration_seconds=180,
            file_size_bytes=15,
            metadata_source=MetadataSource.FILENAME,
            metadata_status=MetadataStatus.COMPLETE,
            media_status=MediaStatus.VALID,
        )
    ])
    next_track = TrackReference(stored.track_id, 180, "Next Artist", "Next Title")
    engine, game, _, active = scoring_engine(TRACKS[0], next_track)
    controller = make_controller(controller_storage, engine)

    @event.listens_for(database, "connect")
    def set_busy_timeout(connection, _):
        connection.execute("PRAGMA busy_timeout = 0")

    database.dispose()
    engine._track_is_available = lambda track_id: is_track_available(database, music_root, track_id)
    await controller.start()
    try:
        await controller.submit_request(
            SelectProvisionalScoreRequest(GAME_ID, active.round_id, "songmaster-token", ScoringChoice.TITLE)
        )
        request = AcceptScoreRequest(GAME_ID, active.round_id, "songmaster-token", ScoringChoice.BOTH)
        before = controller.latest_projection
        with database.connect() as lock:
            lock.exec_driver_sql("BEGIN EXCLUSIVE")
            with pytest.raises(TrackAvailabilityError) as rejected:
                await controller.submit_request(request)
            assert isinstance(rejected.value.__cause__, OperationalError)
            assert "database is locked" in str(rejected.value.__cause__)
            assert controller.is_running
            assert engine.state is GameState.SCORING and game.active_round is active
            assert game.provisional_scoring_choice is ScoringChoice.TITLE
            assert game.members["winner-token"].committed_score == game.deck_pointer == 0
            assert game.completed_rounds == game.skipped_deck_entries == ()
            assert controller.latest_projection is before

        completed = await controller.submit_request(request)
        assert completed.awarded_points == 157
        assert game.completed_rounds == (completed,)
        assert game.deck_pointer == 1 and game.skipped_deck_entries == ()
        assert game.members["winner-token"].committed_score == 157
        with pytest.raises(ScoringNotAllowedError):
            await controller.submit_request(request)
        assert game.members["winner-token"].committed_score == 157
        assert game.deck_pointer == 1 and game.completed_rounds == (completed,)
    finally:
        await controller.stop()


@pytest.mark.asyncio
async def test_exact_boundary_award_agrees_in_projection_commit_and_history(
    controller_storage: tuple[Engine, Path],
) -> None:
    engine, game, _, active = scoring_engine(TRACKS[0], elapsed=25.5)
    controller = make_controller(controller_storage, engine)
    await controller.start()
    try:
        request_args = (GAME_ID, active.round_id, "songmaster-token", ScoringChoice.BOTH)
        await controller.submit_request(SelectProvisionalScoreRequest(*request_args))
        scoring = controller.latest_projection.public.round_status
        assert scoring["provisional_points"] == 80

        completed = await controller.submit_request(AcceptScoreRequest(*request_args))
        assert completed.awarded_points == game.members["winner-token"].committed_score == 80
        await controller.submit_request(EndGameRequest(GAME_ID, "songmaster-token"))
        archived = get_completed_game_history(controller_storage[0], GAME_ID)
        entry, = archived.deck_entries
        assert entry.awarded_points == 80 and entry.buzz_elapsed_seconds == Decimal("25.5")
        assert entry.scoring_multiplier is not None
        assert archived.scoring_configuration == game.scoring_configuration
    finally:
        await controller.stop()


@pytest.mark.asyncio
@pytest.mark.parametrize("elapsed", [0, 8, 29.99])
async def test_fixed_neither_negative_totals_correction_and_history(controller_storage, elapsed):
    engine, game, _, active = scoring_engine(TRACKS[0], elapsed=elapsed, neither=-17)
    controller = make_controller(controller_storage, engine)
    await controller.start()
    try:
        args = (GAME_ID, active.round_id, "songmaster-token")
        await controller.submit_request(SelectProvisionalScoreRequest(*args, ScoringChoice.NEITHER))
        assert controller.latest_projection.public.round_status["provisional_points"] == -17
        await controller.submit_request(AcceptScoreRequest(*args, ScoringChoice.NEITHER))
        assert game.members["winner-token"].committed_score == -17
        for choice in (ScoringChoice.BOTH, ScoringChoice.NEITHER, ScoringChoice.NEITHER):
            await controller.submit_request(CorrectScoreRequest(*args, choice))
            assert game.members["winner-token"].committed_score == (
                -17 if choice is ScoringChoice.NEITHER else calculate_points(choice, 30, Decimal(".1"), elapsed)
            )
        await controller.submit_request(FinishGameRequest(GAME_ID, "songmaster-token"))
        assert [(row.rank, row.score) for row in game.final_standings] == [(1, 0), (2, -17)]
        saved = get_completed_game_history(controller_storage[0], GAME_ID)
        assert saved.scoring_configuration.neither_base_score == -17
        entry, = saved.deck_entries
        assert entry.base_score == entry.awarded_points == -17
        assert entry.scoring_multiplier == 1
        assert min(p.final_score for p in saved.participants) == -17
    finally:
        await controller.stop()
