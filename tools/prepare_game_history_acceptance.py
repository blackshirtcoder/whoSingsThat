"""Prepare populated and empty isolated Game History acceptance databases."""

from argparse import ArgumentParser
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid5

from who_sings_that.database import (
    create_sqlite_engine,
    save_completed_game_history,
)
from who_sings_that.database.initialize import initialize_database
from who_sings_that.domain import (
    CompletedGameHistory,
    GameEndReason,
    GameEngine,
    PendingAudioPreparation,
    ResolvedPlaylist,
    ScoringChoice,
    SelectedPlaylistSnapshot,
    TrackReference,
)

BASE = datetime(2026, 11, 14, 19, 30, tzinfo=UTC)
FIXTURE_MARKER = ".wst-game-history-fixture"
MASTER = "master"
SONGS = (
    ("Neon Harbour", "Your City Lights", 183.625),
    ("The Paper Planets", "Between Stations (Interlude)", 12),
    ("Mira Vale", "Chasing the Tide", 185),
    ("Neon Harbour", "Streetlights in the Rain", 207),
    ("Théo and the Satellites", "Signal 2", 192),
    ("Théo and the Satellites", "Signal 10", 201),
    ("Harbour Quartet", "After the Last Ferry", 236),
    ("Mira Vale", "Second Sunrise", 208),
    ("The Paper Planets", "Postcards from Another Coast", 154),
    ("Golden Hour Assembly", "One More Morning", 211),
)


def fixture_game(game_id: int, name: str, start: datetime, *, mixed=False, unstarted=False, second_player=None):
    clock = start - timedelta(minutes=2)
    elapsed = 100.0

    def tick():
        nonlocal clock
        current = clock
        clock += timedelta(minutes=1)
        return current

    game_uuid = UUID(int=game_id)
    engine = GameEngine(
        clock=tick,
        monotonic_clock=lambda: elapsed,
        game_id_factory=lambda: game_uuid,
        shuffle=lambda tracks: None,
        track_is_available=lambda track_id: track_id != 3,
    )
    game = engine.create_game(MASTER, "Nora Ellis" if mixed else "Riley Chen")
    if second_player is not None:
        engine.join_game("second-player", second_player)
    if unstarted:
        engine.end_game(game_uuid, MASTER)
        assert game.completed_game_history is not None
        return game.completed_game_history
    engine.set_audio_preference(MASTER, True)
    engine.set_browser_audio_capability(MASTER, True)
    if mixed:
        engine.join_game("maya", "Maya Ortiz")
        engine.join_game("theo", "Théo Martin")
        engine.join_game("changing-player", "Sam Rivera")
    tracks = tuple(
        TrackReference(pos, duration, artist, title)
        for pos, (artist, title, duration) in enumerate(SONGS if mixed else SONGS[:1], 1)
    )
    engine.select_playlist(MASTER, ResolvedPlaylist(
        SelectedPlaylistSnapshot(
            str(uuid5(UUID(int=0), name)), name, start - timedelta(days=5), len(tracks),
        ),
        tracks,
    ))
    engine.start_game(MASTER)

    def play(player=None, choice=None, *, correction=None, void=False):
        nonlocal elapsed
        pending = engine.play_song(MASTER)
        assert isinstance(pending, PendingAudioPreparation)
        engine.record_audio_preparation_ready(game_uuid, pending.preparation_id, MASTER)
        active = game.active_round
        assert active is not None
        if player is not None:
            elapsed = active.playback_started_monotonic + 8.25
            engine.accept_buzz(game_uuid, active.round_id, player, elapsed)
        if void:
            return
        if player is None:
            elapsed = active.playback_deadline_monotonic
            engine.playback_timed_out(game_uuid, active.round_id, elapsed)
        engine.reveal_answer(game_uuid, active.round_id, MASTER)
        if choice is not None:
            engine.accept_score(game_uuid, active.round_id, MASTER, choice)
        if correction is not None:
            engine.correct_score(game_uuid, active.round_id, MASTER, correction)

    if mixed:
        play("maya", ScoringChoice.TITLE, correction=ScoringChoice.BOTH)
        engine.disconnect_member("maya")
        engine.join_game("maya")
        late = engine.join_game("changing-player", "Lila Brooks", replace_current=True)
        play("theo", ScoringChoice.BOTH)
        play(late.browser_token, ScoringChoice.NEITHER)
        play()
        play("maya", ScoringChoice.ARTIST)
        play("theo", ScoringChoice.TITLE)
        engine.disconnect_member("theo")
        play("maya", void=True)
    else:
        play()
    engine.end_game(game_uuid, MASTER)
    assert game.completed_game_history is not None
    return game.completed_game_history


def long_game(solo: CompletedGameHistory, count=1200) -> CompletedGameHistory:
    """Expand a genuine no-buzz archive with distinct recordings and round IDs."""
    game_id = UUID(int=5)
    start = BASE - timedelta(days=4)
    source = solo.deck_entries[0]
    entries = tuple(
        replace(
            source,
            original_position=position,
            track_id=2000 + position,
            round_id=uuid5(game_id, str(position)),
            artist=f"Studio Ensemble {1 + position % 34}",
            title=f"Session {1 + (position - 1) // 12} · Take {1 + (position - 1) % 12}",
            playback_started_at=start + timedelta(minutes=position),
        )
        for position in range(1, count + 1)
    )
    return replace(
        solo,
        game_session_id=game_id,
        created_at=start - timedelta(minutes=2),
        started_at=start,
        ended_at=start + timedelta(minutes=count + 1),
        end_reason=GameEndReason.DECK_EXHAUSTED,
        selected_playlists=(SelectedPlaylistSnapshot(
            str(uuid5(game_id, "Listening Marathon")), "Listening Marathon", start - timedelta(days=3), count,
        ),),
        songmaster_events=(replace(solo.songmaster_events[0], occurred_at=start - timedelta(minutes=2)),),
        deck_entries=entries,
    )


def prepare(root: Path, *, extra_games=0) -> None:
    if not root.is_dir() or any(root.iterdir()):
        raise ValueError("Provide a fresh, empty fixture directory.")
    (root / "music").mkdir()
    path = root / "catalog.sqlite3"
    initialize_database(path)
    initialize_database(root / "empty.sqlite3")
    engine = create_sqlite_engine(path)
    try:
        solo = fixture_game(2, "Radio Mix 2", BASE - timedelta(days=1))
        games = (
            fixture_game(1, "Friday Night Mix", BASE, mixed=True),
            solo,
            replace(fixture_game(3, "Radio Mix 10", BASE - timedelta(days=2)), scoring_configuration=None),
            fixture_game(4, "", BASE + timedelta(days=1), unstarted=True),
            long_game(solo),
        )
        for game in games:
            save_completed_game_history(engine, game)
        for index in range(extra_games):
            # Scale verification uses copies of an authentic small archive with
            # a shared start instant so ties exercise deterministic ordering.
            save_completed_game_history(engine, replace(solo, game_session_id=UUID(int=100 + index)))
    finally:
        engine.dispose()
    (root / FIXTURE_MARKER).touch()


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    prepare(parser.parse_args().directory)
