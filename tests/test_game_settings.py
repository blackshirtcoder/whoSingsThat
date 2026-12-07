from copy import deepcopy
from datetime import UTC, datetime
from decimal import Decimal

import pytest

from who_sings_that.domain import (
    GameEngine,
    GameSettings,
    GameSettingsNotAllowedError,
    InvalidGameSettingsError,
    ResolvedPlaylist,
    SelectedPlaylistSnapshot,
    TrackReference,
    UnauthorizedGameSettingsError,
    assess_remaining_deck_eligibility,
)

NOW = datetime(2026, 11, 1, tzinfo=UTC)


def playlist(*durations: int) -> ResolvedPlaylist:
    tracks = tuple(
        TrackReference(index, duration) for index, duration in enumerate(durations, 1)
    )
    return ResolvedPlaylist(
        SelectedPlaylistSnapshot("playlist", "Playlist", NOW, len(tracks)),
        tracks,
    )


def lobby(*durations: int) -> tuple[GameEngine, object]:
    engine = GameEngine(clock=lambda: NOW, shuffle=lambda values: None)
    game = engine.create_game("songmaster-token", "Songmaster")
    if durations:
        engine.select_playlist("songmaster-token", playlist(*durations))
    return engine, game


def test_settings_without_a_deck_apply_without_warning() -> None:
    engine, game = lobby()
    result = engine.set_game_settings(
        "songmaster-token",
        GameSettings(10_000, 10_000, Decimal("12.5")),
        confirmed_warnings=("long_offset",),
    )
    assert result.applied is True
    assert result.warning is None
    assert game.settings == result.settings


def test_same_remaining_deck_assessment_is_used_in_lobby_and_round_complete() -> None:
    engine, game = lobby(10, 30, 180)
    assert game.deck is not None
    expected = assess_remaining_deck_eligibility(game.deck, 0, 60)

    lobby_result = engine.set_game_settings(
        "songmaster-token", GameSettings(playback_duration_seconds=60),
        confirmed_warnings=("majority_ineligible",),
    )
    assert lobby_result.warning is not None
    assert (
        lobby_result.warning.total_remaining_entries,
        lobby_result.warning.ineligible_entries,
        lobby_result.warning.eligible_entries,
    ) == (
        expected.total_remaining_entries,
        expected.ineligible_entries,
        expected.eligible_entries,
    )
    assert game.deck_pointer == 0

    engine.set_game_settings(
        "songmaster-token", GameSettings(playback_duration_seconds=30)
    )
    engine.start_game("songmaster-token")
    pointer = game.deck_pointer
    skips = game.skipped_deck_entries
    remaining_expected = assess_remaining_deck_eligibility(game.deck, pointer, 60)
    round_result = engine.set_game_settings(
        "songmaster-token", GameSettings(playback_duration_seconds=60),
        confirmed_warnings=("majority_ineligible",),
    )
    assert round_result.warning is not None
    assert (
        round_result.warning.total_remaining_entries
        == remaining_expected.total_remaining_entries
    )
    assert (
        round_result.warning.ineligible_entries
        == remaining_expected.ineligible_entries
    )
    assert game.deck_pointer == pointer
    assert game.skipped_deck_entries == skips


def test_one_ineligible_warns_zero_does_not_and_repeated_changes_warn_again() -> None:
    engine, _ = lobby(29, 30, 180)

    first = engine.set_game_settings(
        "songmaster-token", GameSettings(playback_duration_seconds=30)
    )
    second = engine.set_game_settings(
        "songmaster-token", GameSettings(playback_duration_seconds=30)
    )
    zero = engine.set_game_settings(
        "songmaster-token", GameSettings(playback_duration_seconds=20)
    )

    assert first.warning is not None and first.warning.ineligible_entries == 1
    assert second.warning is not None and second.warning.ineligible_entries == 1
    assert zero.warning is None


def test_ten_thousand_second_duration_counts_all_normal_tracks() -> None:
    engine, game = lobby(180, 240, 300)
    before_pointer = game.deck_pointer
    result = engine.set_game_settings(
        "songmaster-token",
        GameSettings(playback_duration_seconds=10_000),
        confirmed_warnings=("majority_ineligible",),
    )
    assert result.warning is not None
    assert result.warning.total_remaining_entries == 3
    assert result.warning.ineligible_entries == 3
    assert result.warning.eligible_entries == 0
    assert game.deck_exhausted is True
    assert game.deck_pointer == before_pointer


def test_offset_and_plateau_changes_reassess_but_do_not_change_eligibility() -> None:
    engine, _ = lobby(20, 180)
    duration_change = engine.set_game_settings(
        "songmaster-token", GameSettings(playback_duration_seconds=30)
    )
    offset_change = engine.set_game_settings(
        "songmaster-token",
        GameSettings(10_000, 30, Decimal(75)),
        confirmed_warnings=("long_offset",),
    )
    assert duration_change.warning == offset_change.warning
    assert offset_change.settings.playback_offset_seconds == 10_000


@pytest.mark.parametrize(
    "proposal",
    [
        GameSettings(playback_offset_seconds=-1),
        GameSettings(playback_duration_seconds=0),
        GameSettings(speed_bonus_plateau_percent=-1),
        GameSettings(speed_bonus_plateau_percent=101),
        GameSettings(playback_offset_seconds=True),
    ],
)
def test_invalid_settings_are_rejected_atomically(proposal: GameSettings) -> None:
    engine, game = lobby(180)
    before = deepcopy(game)
    with pytest.raises(InvalidGameSettingsError):
        engine.set_game_settings("songmaster-token", proposal)
    assert game == before


def test_contestants_cannot_change_settings_and_active_rounds_are_locked() -> None:
    engine, game = lobby(180)
    engine.join_game("player-token", "Player")
    before = deepcopy(game)
    with pytest.raises(UnauthorizedGameSettingsError):
        engine.set_game_settings("player-token", GameSettings(1, 1, 1))
    assert game == before

    engine.start_game("songmaster-token")
    engine.set_audio_preference("songmaster-token", True)
    engine.set_browser_audio_capability("songmaster-token", True)
    engine.play_song("songmaster-token")
    with pytest.raises(GameSettingsNotAllowedError):
        engine.set_game_settings("songmaster-token", GameSettings(1, 1, 1))
