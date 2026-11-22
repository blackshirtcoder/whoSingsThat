from copy import deepcopy
from datetime import UTC, datetime

import pytest

from who_sings_that.domain import (
    DomainInvariantError,
    GameEngine,
    GameState,
    NoPlaylistSelectedError,
    PlaylistSelectionNotAllowedError,
    ResolvedPlaylist,
    SelectedPlaylistSnapshot,
    StartGameNotAllowedError,
    TrackReference,
    UnauthorizedStartGameError,
)

CREATED_AT = datetime(2026, 11, 1, 12, 30, tzinfo=UTC)
STARTED_AT = datetime(2026, 11, 1, 12, 35, tzinfo=UTC)
PLAYLIST_CREATED_AT = datetime(2024, 5, 4, 9, 15, tzinfo=UTC)


class SequenceClock:
    def __init__(self, *values: datetime) -> None:
        self.values = iter(values)

    def __call__(self) -> datetime:
        return next(self.values)


class FailingStartClock:
    def __init__(self) -> None:
        self.calls = 0

    def __call__(self) -> datetime:
        self.calls += 1
        if self.calls == 1:
            return CREATED_AT
        raise RuntimeError("clock failed")


class FailingReplacementShuffle:
    def __init__(self) -> None:
        self.calls = 0

    def __call__(self, tracks: list[TrackReference]) -> None:
        self.calls += 1
        if self.calls > 1:
            raise RuntimeError("shuffle failed")


def playlist(*durations: int) -> ResolvedPlaylist:
    tracks = tuple(
        TrackReference(index, duration, f"Artist {index}", f"Title {index}")
        for index, duration in enumerate(durations, start=1)
    )
    return ResolvedPlaylist(
        SelectedPlaylistSnapshot(
            "playlist", "Prepared Playlist", PLAYLIST_CREATED_AT, len(tracks)
        ),
        tracks,
    )


def test_start_requires_a_prepared_playlist_deck() -> None:
    engine = GameEngine(clock=lambda: CREATED_AT)
    game = engine.create_game("songmaster-token", "Songmaster")
    before = deepcopy(game)

    with pytest.raises(NoPlaylistSelectedError):
        engine.start_game("songmaster-token")

    assert game == before
    assert engine.state is GameState.LOBBY


def test_start_game_rejects_non_songmaster_without_touching_lobby() -> None:
    engine = GameEngine(clock=lambda: CREATED_AT, shuffle=lambda values: None)
    game = engine.create_game("songmaster-token", "Songmaster")
    engine.join_game("player-token", "Player")
    engine.select_playlist("songmaster-token", playlist(180))
    before = deepcopy(game)

    with pytest.raises(UnauthorizedStartGameError):
        engine.start_game("player-token")

    assert game == before
    assert engine.state is GameState.LOBBY


def test_start_game_rejects_request_outside_lobby() -> None:
    engine = GameEngine(clock=lambda: CREATED_AT)

    with pytest.raises(StartGameNotAllowedError, match="only allowed in LOBBY"):
        engine.start_game("songmaster-token")

    assert engine.active_game is None
    assert engine.state is GameState.NO_GAME


def test_start_locks_and_uses_exact_existing_deck_without_reshuffling() -> None:
    shuffle_calls = 0

    def reverse_once(values: list[TrackReference]) -> None:
        nonlocal shuffle_calls
        shuffle_calls += 1
        values.reverse()

    engine = GameEngine(
        clock=SequenceClock(CREATED_AT, STARTED_AT),
        shuffle=reverse_once,
    )
    game = engine.create_game("songmaster-token", "Songmaster")
    engine.select_playlist("songmaster-token", playlist(180, 200, 220))
    prepared_deck = game.deck
    prepared_order = tuple(entry.track.track_id for entry in prepared_deck or ())

    returned = engine.start_game("songmaster-token")

    assert returned is game
    assert game.deck is prepared_deck
    assert tuple(entry.track.track_id for entry in game.deck or ()) == prepared_order
    assert shuffle_calls == 1
    assert game.selected_playlist_ids == frozenset({"playlist"})
    assert game.playlist_selection_editable is False
    assert game.started_at == STARTED_AT
    assert engine.state is GameState.ROUND_COMPLETE

    with pytest.raises(PlaylistSelectionNotAllowedError):
        engine.select_playlist("songmaster-token", playlist(300))


def test_all_ineligible_prepared_entries_warn_and_block_start() -> None:
    engine = GameEngine(clock=lambda: CREATED_AT, shuffle=lambda values: None)
    game = engine.create_game("songmaster-token", "Songmaster")
    result = engine.select_playlist("songmaster-token", playlist(10, 20, 29))
    prepared = game.deck

    assert result.warning is not None
    assert result.warning.ineligible_entries == 3
    assert game.deck_exhausted is True
    with pytest.raises(StartGameNotAllowedError, match="duration-eligible"):
        engine.start_game("songmaster-token")

    assert game.deck is prepared
    assert game.deck_pointer == 0
    assert engine.state is GameState.LOBBY


def test_start_skips_leading_ineligible_entries_only_on_round_complete_entry() -> None:
    engine = GameEngine(
        clock=SequenceClock(CREATED_AT, STARTED_AT),
        shuffle=lambda values: None,
    )
    game = engine.create_game("songmaster-token", "Songmaster")
    engine.select_playlist("songmaster-token", playlist(10, 180))
    assert game.deck_pointer == 0
    assert game.skipped_deck_entries == ()

    engine.start_game("songmaster-token")

    assert game.deck_pointer == 1
    assert [item.original_position for item in game.skipped_deck_entries] == [1]
    assert game.deck_exhausted is False


@pytest.mark.parametrize(
    ("engine_factory", "error_type", "message"),
    [
        (
            lambda: GameEngine(
                clock=SequenceClock(CREATED_AT),
                shuffle=FailingReplacementShuffle(),
            ),
            RuntimeError,
            "shuffle failed",
        ),
        (
            lambda: GameEngine(
                clock=FailingStartClock(),
                shuffle=lambda values: None,
            ),
            RuntimeError,
            "clock failed",
        ),
    ],
)
def test_dependency_preparation_failures_leave_authoritative_lobby_untouched(
    engine_factory,
    error_type: type[Exception],
    message: str | None,
) -> None:
    engine = engine_factory()
    game = engine.create_game("songmaster-token", "Songmaster")
    engine.select_playlist("songmaster-token", playlist(180))
    before = deepcopy(game)

    with pytest.raises(error_type, match=message):
        if message == "shuffle failed":
            engine.select_playlist("songmaster-token", playlist(240))
        else:
            engine.start_game("songmaster-token")

    assert engine.state is GameState.LOBBY
    assert engine.active_game is game
    assert game == before
    engine.validate_invariants()


def test_round_complete_invariant_rejects_unscanned_pointer() -> None:
    engine = GameEngine(
        clock=SequenceClock(CREATED_AT, STARTED_AT),
        shuffle=lambda values: None,
    )
    game = engine.create_game("songmaster-token", "Songmaster")
    engine.select_playlist("songmaster-token", playlist(10, 60))
    engine.start_game("songmaster-token")
    assert game.deck_pointer == 1
    game.deck_pointer = 0

    with pytest.raises(
        DomainInvariantError,
        match="skipped entries must precede|already identify",
    ):
        engine.validate_invariants()
