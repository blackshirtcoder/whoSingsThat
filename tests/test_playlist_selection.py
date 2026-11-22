from copy import deepcopy
from datetime import UTC, datetime

import pytest

from who_sings_that.domain import (
    EmptyDeckError,
    GameEngine,
    GameState,
    InvalidPlaylistIdError,
    InvalidResolvedPlaylistError,
    PlaylistSelectionNotAllowedError,
    ResolvedPlaylist,
    SelectedPlaylistSnapshot,
    TrackReference,
    UnauthorizedPlaylistSelectionError,
)

CREATED_AT = datetime(2026, 11, 1, 12, 30, tzinfo=UTC)
PLAYLIST_CREATED_AT = datetime(2024, 5, 4, 9, 15, tzinfo=UTC)


def playlist(
    playlist_id: str,
    *durations: int,
    tracks: tuple[TrackReference, ...] | None = None,
    song_count: int | None = None,
) -> ResolvedPlaylist:
    resolved_tracks = tracks or tuple(
        TrackReference(index, duration, f"Artist {index}", f"Title {index}")
        for index, duration in enumerate(durations, start=1)
    )
    return ResolvedPlaylist(
        snapshot=SelectedPlaylistSnapshot(
            playlist_id=playlist_id,
            playlist_name=f"Playlist {playlist_id}",
            playlist_created_at=PLAYLIST_CREATED_AT,
            playlist_song_count=(
                len(resolved_tracks) if song_count is None else song_count
            ),
        ),
        tracks=resolved_tracks,
    )


def test_selection_prepares_one_shuffled_deck_at_pointer_zero() -> None:
    shuffled: list[list[int]] = []

    def reverse(values: list[TrackReference]) -> None:
        shuffled.append([track.track_id for track in values])
        values.reverse()

    engine = GameEngine(clock=lambda: CREATED_AT, shuffle=reverse)
    game = engine.create_game("songmaster-token", "Songmaster")

    result = engine.select_playlist(
        "songmaster-token", playlist("rock", 180, 200, 220)
    )

    assert result.game is game
    assert game.selected_playlist_ids == {"rock"}
    assert [entry.track.track_id for entry in game.deck or ()] == [3, 2, 1]
    assert game.deck_pointer == 0
    assert game.original_deck_size == 3
    assert shuffled == [[1, 2, 3]]
    assert result.warning is None
    assert engine.state is GameState.LOBBY


def test_replacement_is_single_and_atomic_when_new_deck_construction_fails() -> None:
    engine = GameEngine(clock=lambda: CREATED_AT, shuffle=lambda values: None)
    game = engine.create_game("songmaster-token", "Songmaster")
    engine.select_playlist("songmaster-token", playlist("first", 180, 200))
    original = deepcopy(game)

    with pytest.raises(EmptyDeckError):
        engine.select_playlist("songmaster-token", playlist("empty"))

    assert game == original

    engine.select_playlist("songmaster-token", playlist("replacement", 240))
    assert game.selected_playlist_ids == {"replacement"}
    assert len(game.selected_playlist_snapshots) == 1
    assert game.selected_playlist_snapshots[0].playlist_name == "Playlist replacement"
    assert [entry.track.duration_seconds for entry in game.deck or ()] == [240]
    assert game.deck_pointer == 0


def test_selection_deduplicates_stable_track_identity() -> None:
    first = TrackReference(7, 180, "First", "First")
    duplicate = TrackReference(7, 999, "Duplicate", "Duplicate")
    engine = GameEngine(clock=lambda: CREATED_AT, shuffle=lambda values: None)
    game = engine.create_game("songmaster-token", "Songmaster")

    engine.select_playlist(
        "songmaster-token",
        playlist("duplicates", tracks=(first, duplicate)),
    )

    assert game.deck is not None
    assert len(game.deck) == 1
    assert game.deck[0].track is first


def test_resolved_playlist_metadata_rejects_duplicate_and_impossible_counts() -> None:
    engine = GameEngine(clock=lambda: CREATED_AT, shuffle=lambda values: None)
    game = engine.create_game("songmaster-token", "Songmaster")
    before = deepcopy(game)

    with pytest.raises(InvalidResolvedPlaylistError, match="song count"):
        engine.select_playlist(
            "songmaster-token",
            playlist("rock", 180, song_count=0),
        )

    assert game == before
    engine.validate_invariants()


@pytest.mark.parametrize("track_id", ["1", 0, -1, True])
def test_resolved_tracks_require_positive_integer_catalog_ids(
    track_id: object,
) -> None:
    engine = GameEngine(clock=lambda: CREATED_AT, shuffle=lambda values: None)
    game = engine.create_game("songmaster-token", "Songmaster")
    before = deepcopy(game)

    with pytest.raises(InvalidResolvedPlaylistError, match="positive integers"):
        engine.select_playlist(
            "songmaster-token",
            playlist(
                "rock",
                tracks=(TrackReference(track_id, 180),),  # type: ignore[arg-type]
            ),
        )

    assert game == before
    engine.validate_invariants()


def test_selection_reports_any_ineligible_count_without_exposing_tracks() -> None:
    engine = GameEngine(clock=lambda: CREATED_AT, shuffle=lambda values: None)
    engine.create_game("songmaster-token", "Songmaster")

    result = engine.select_playlist(
        "songmaster-token", playlist("mixed", 29, 30, 180)
    )

    assert result.warning is not None
    assert result.warning.total_remaining_entries == 3
    assert result.warning.ineligible_entries == 1
    assert result.warning.eligible_entries == 2
    assert "track" not in result.warning.__dataclass_fields__


def test_only_songmaster_can_select_and_selection_locks_after_start() -> None:
    engine = GameEngine(clock=lambda: CREATED_AT, shuffle=lambda values: None)
    game = engine.create_game("songmaster-token", "Songmaster")
    engine.join_game("player-token", "Player")
    before = deepcopy(game)

    with pytest.raises(UnauthorizedPlaylistSelectionError):
        engine.select_playlist("player-token", playlist("rock", 180))
    assert game == before

    engine.select_playlist("songmaster-token", playlist("rock", 180))
    engine.start_game("songmaster-token")
    started = deepcopy(game)
    with pytest.raises(PlaylistSelectionNotAllowedError):
        engine.select_playlist("songmaster-token", playlist("other", 180))
    assert game == started


@pytest.mark.parametrize("playlist_id", ["", " ", "\t\n", None, 42])
@pytest.mark.parametrize("method_name", ["select_playlist", "deselect_playlist"])
def test_invalid_playlist_ids_are_rejected_unchanged(
    method_name: str, playlist_id: object
) -> None:
    engine = GameEngine(clock=lambda: CREATED_AT, shuffle=lambda values: None)
    game = engine.create_game("songmaster-token", "Songmaster")
    engine.select_playlist("songmaster-token", playlist("existing", 180))
    before = deepcopy(game)

    with pytest.raises(InvalidPlaylistIdError, match="playlist_id"):
        if method_name == "select_playlist":
            engine.validate_playlist_selection_request(
                "songmaster-token", playlist_id  # type: ignore[arg-type]
            )
        else:
            engine.deselect_playlist(
                "songmaster-token", playlist_id  # type: ignore[arg-type]
            )

    assert engine.active_game is game
    assert game == before
    assert engine.state is GameState.LOBBY
    engine.validate_invariants()


def test_deselecting_current_playlist_removes_prepared_deck() -> None:
    engine = GameEngine(clock=lambda: CREATED_AT, shuffle=lambda values: None)
    game = engine.create_game("songmaster-token", "Songmaster")
    engine.select_playlist("songmaster-token", playlist("rock", 180))

    engine.deselect_playlist("songmaster-token", "rock")

    assert game.selected_playlist_ids == set()
    assert game.selected_playlist_snapshots == ()
    assert game.deck is None
    assert game.deck_pointer == 0
    assert game.original_deck_size == 0
