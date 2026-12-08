from collections.abc import Callable, Iterator
from copy import deepcopy
from datetime import UTC, datetime
from pathlib import Path
from typing import NoReturn

import pytest
from sqlalchemy import Engine, text

import who_sings_that.application.start_game as start_game_module
from who_sings_that.application import (
    CloseGameRequest,
    CreateGameRequest,
    EndGameRequest,
    GameController,
    InvalidMusicRootError,
    InvalidSelectedPlaylistIdsError,
    NoStructurallyEligibleTracksError,
    SelectedPlaylistNotFoundError,
    SelectPlaylistRequest,
    StartGameRequest,
    TrackExclusionReason,
    resolve_selected_playlists,
    select_persistent_playlist,
    start_prepared_game,
)
from who_sings_that.catalog import (
    MediaStatus,
    MetadataSource,
    MetadataStatus,
    TrackMetadata,
)
from who_sings_that.database import (
    add_tracks_to_playlist,
    create_playlist,
    create_sqlite_engine,
    delete_playlist,
    get_playlist_tracks,
    import_tracks,
    list_playlists,
    list_tracks,
    upgrade_database,
)
from who_sings_that.domain import (
    GameEngine,
    GameState,
    TrackReference,
)

CREATED_AT = datetime(2026, 11, 10, 12, 0, tzinfo=UTC)
STARTED_AT = datetime(2026, 11, 10, 12, 1, tzinfo=UTC)


class SequenceClock:
    def __init__(self, *values: datetime) -> None:
        self.values = iter(values)

    def __call__(self) -> datetime:
        return next(self.values)


@pytest.fixture
def catalog_database(tmp_path: Path) -> Iterator[tuple[Engine, Path]]:
    database_path = tmp_path / "catalog.sqlite3"
    upgrade_database(database_path)
    engine = create_sqlite_engine(database_path)
    music_root = tmp_path / "music"
    music_root.mkdir()
    yield engine, music_root
    engine.dispose()


def import_track(engine: Engine, relative_path: str) -> int:
    (track,) = import_tracks(
        engine,
        [
            TrackMetadata(
                relative_path=Path(relative_path),
                artist="Stored Artist",
                title="Stored Title",
                duration_seconds=180,
                file_size_bytes=10_000,
                metadata_source=MetadataSource.FILENAME,
                metadata_status=MetadataStatus.COMPLETE,
                media_status=MediaStatus.VALID,
            )
        ],
    )
    return track.track_id


def catalog_playlist(engine: Engine, name: str, track_ids: list[int]) -> str:
    playlist = create_playlist(engine, name)
    add_tracks_to_playlist(engine, playlist.playlist_id, track_ids)
    return playlist.playlist_id


def inspector(
    durations: dict[str, float], calls: list[str] | None = None
) -> Callable[[str | Path, str | Path], TrackMetadata]:
    def inspect(root: str | Path, relative_path: str | Path) -> TrackMetadata:
        relative = Path(relative_path).as_posix()
        if calls is not None:
            calls.append(relative)
        return TrackMetadata(
            relative_path=Path(relative),
            artist="Inspected Artist",
            title="Inspected Title",
            duration_seconds=durations[relative],
            file_size_bytes=20_000,
            metadata_source=MetadataSource.FILENAME,
            metadata_status=MetadataStatus.COMPLETE,
            media_status=MediaStatus.VALID,
        )

    return inspect


def write_test_mp3(path: Path, *, frame_count: int) -> None:
    """Write deterministic MPEG frames that Mutagen can inspect."""

    path.parent.mkdir(parents=True, exist_ok=True)
    header = bytes.fromhex("fffb9064")
    frame = header + bytes(417 - len(header))
    path.write_bytes(frame * frame_count)


def engine(
    shuffle: Callable[[list[TrackReference]], None] = lambda values: None,
) -> GameEngine:
    return GameEngine(
        clock=SequenceClock(CREATED_AT, STARTED_AT),
        shuffle=shuffle,
    )


def test_resolution_requires_exactly_one_playlist(
    catalog_database: tuple[Engine, Path],
) -> None:
    database, music_root = catalog_database
    first = create_playlist(database, "First").playlist_id
    second = create_playlist(database, "Second").playlist_id

    with pytest.raises(InvalidSelectedPlaylistIdsError, match="exactly one"):
        resolve_selected_playlists(database, music_root, [])
    with pytest.raises(InvalidSelectedPlaylistIdsError, match="exactly one"):
        resolve_selected_playlists(database, music_root, [first, second])


def test_mixed_members_report_exclusions_and_preserve_full_membership_count(
    catalog_database: tuple[Engine, Path],
) -> None:
    database, music_root = catalog_database
    valid_id = import_track(database, "Rock/A - Valid.mp3")
    disabled_id = import_track(database, "Rock/B - Disabled.mp3")
    missing_id = import_track(database, "Rock/C - Missing.mp3")
    invalid_id = import_track(database, "Rock/D - Invalid.mp3")
    unreadable_id = import_track(database, "Rock/E - Unreadable.mp3")
    playlist_id = catalog_playlist(
        database,
        "Mixed",
        [valid_id, disabled_id, missing_id, invalid_id, unreadable_id],
    )
    with database.begin() as connection:
        connection.execute(
            text("UPDATE tracks SET enabled = 0 WHERE track_id = :track_id"),
            {"track_id": disabled_id},
        )
    calls: list[str] = []

    def inspect_media(root: str | Path, relative_path: str | Path) -> TrackMetadata:
        relative = Path(relative_path).as_posix()
        calls.append(relative)
        if "Missing" in relative:
            raise FileNotFoundError(relative)
        if "Unreadable" in relative:
            raise PermissionError(relative)
        media_status = MediaStatus.INVALID if "Invalid" in relative else MediaStatus.VALID
        return TrackMetadata(
            relative_path=Path(relative),
            artist="Inspected Artist",
            title="Inspected Title",
            duration_seconds=None if media_status is MediaStatus.INVALID else 180,
            file_size_bytes=20_000,
            metadata_source=MetadataSource.FILENAME,
            metadata_status=MetadataStatus.COMPLETE,
            media_status=media_status,
        )

    resolution = resolve_selected_playlists(
        database,
        music_root,
        [playlist_id],
        inspect_media=inspect_media,
    )

    (resolved,) = resolution.resolved_playlists
    assert resolved.snapshot.playlist_song_count == 5
    assert [track.track_id for track in resolved.tracks] == [valid_id]
    exclusions = {exclusion.track_id: exclusion for exclusion in resolution.exclusions}
    assert exclusions[disabled_id].reason is TrackExclusionReason.CATALOG_DISABLED
    assert exclusions[missing_id].reason is TrackExclusionReason.FILE_MISSING
    assert exclusions[invalid_id].reason is TrackExclusionReason.INVALID_MEDIA
    assert exclusions[unreadable_id].reason is TrackExclusionReason.FILE_UNREADABLE
    assert all(exclusion.playlist_ids == (playlist_id,) for exclusion in exclusions.values())
    assert "Rock/B - Disabled.mp3" not in calls
    assert len(calls) == 4


def test_uses_current_inspected_duration_without_updating_stored_duration(
    catalog_database: tuple[Engine, Path],
) -> None:
    database, music_root = catalog_database
    track_id = import_track(database, "Portable/Artist - Song.mp3")
    playlist_id = catalog_playlist(database, "Duration", [track_id])
    before_tracks = list_tracks(database)
    before_playlists = list_playlists(database)
    before_members = get_playlist_tracks(database, playlist_id)

    resolution = resolve_selected_playlists(
        database,
        music_root,
        [playlist_id],
        inspect_media=inspector({"Portable/Artist - Song.mp3": 12.5}),
    )

    (track,) = resolution.resolved_playlists[0].tracks
    assert track.duration_seconds == 12.5
    assert list_tracks(database) == before_tracks
    assert list_playlists(database) == before_playlists
    assert get_playlist_tracks(database, playlist_id) == before_members


def test_playlist_resolution_keeps_in_root_media_and_excludes_missing_or_escaped_media(
    catalog_database: tuple[Engine, Path],
) -> None:
    database, music_root = catalog_database
    regular = music_root / "Artist - Regular.mp3"
    outside = music_root.parent / "Artist - Outside.mp3"
    for track in (regular, outside):
        write_test_mp3(track, frame_count=1_500)
    (music_root / "Artist - Alias.mp3").symlink_to(regular)
    (music_root / "Artist - Escape.mp3").symlink_to(outside)
    regular_id, alias_id, escape_id, missing_id = [
        import_track(database, f"Artist - {name}.mp3")
        for name in ("Regular", "Alias", "Escape", "Missing")
    ]
    playlist_id = catalog_playlist(
        database, "Mixed paths", [regular_id, alias_id, escape_id, missing_id]
    )

    resolution = resolve_selected_playlists(database, music_root, [playlist_id])

    (playlist,) = resolution.resolved_playlists
    assert {track.track_id for track in playlist.tracks} == {regular_id, alias_id}
    assert {item.track_id: item.reason for item in resolution.exclusions} == {
        escape_id: TrackExclusionReason.INVALID_RELATIVE_PATH,
        missing_id: TrackExclusionReason.FILE_MISSING,
    }
    assert "leaves the configured root" in next(
        item.detail for item in resolution.exclusions if item.track_id == escape_id
    )


@pytest.mark.parametrize("duration", [None, 0.0, float("nan")])
def test_valid_media_without_usable_duration_is_excluded(
    catalog_database: tuple[Engine, Path],
    duration: float | None,
) -> None:
    database, music_root = catalog_database
    relative_path = "Rock/Artist - No Duration.mp3"
    track_id = import_track(database, relative_path)
    playlist_id = catalog_playlist(database, "No Duration", [track_id])

    resolution = resolve_selected_playlists(
        database,
        music_root,
        [playlist_id],
        inspect_media=inspector({relative_path: duration}),  # type: ignore[arg-type]
    )

    assert resolution.resolved_playlists[0].tracks == ()
    assert resolution.exclusions[0].track_id == track_id
    assert resolution.exclusions[0].reason is TrackExclusionReason.UNUSABLE_DURATION


def test_same_relative_path_resolves_portably_against_different_music_roots(
    catalog_database: tuple[Engine, Path], tmp_path: Path
) -> None:
    database, first_root = catalog_database
    relative_path = Path("Mirror/Artist - Song.mp3")
    track_id = import_track(database, relative_path.as_posix())
    playlist_id = catalog_playlist(database, "Portable", [track_id])
    second_root = tmp_path / "nas-mirror"
    second_root.mkdir()
    write_test_mp3(first_root / relative_path, frame_count=20)
    write_test_mp3(second_root / relative_path, frame_count=40)

    first = resolve_selected_playlists(database, first_root, [playlist_id])
    second = resolve_selected_playlists(database, second_root, [playlist_id])

    first_duration = first.resolved_playlists[0].tracks[0].duration_seconds
    second_duration = second.resolved_playlists[0].tracks[0].duration_seconds
    assert first_duration == pytest.approx(0.52125)
    assert second_duration == pytest.approx(1.0425)
    assert first_duration != second_duration


def test_empty_playlist_resolves_without_inspection(
    catalog_database: tuple[Engine, Path],
) -> None:
    database, music_root = catalog_database
    playlist_id = create_playlist(database, "Empty").playlist_id

    def unexpected_inspection(*args: object) -> NoReturn:
        raise AssertionError("empty playlists must not inspect media")

    resolution = resolve_selected_playlists(
        database,
        music_root,
        [playlist_id],
        inspect_media=unexpected_inspection,
    )

    (resolved,) = resolution.resolved_playlists
    assert resolved.snapshot.playlist_song_count == 0
    assert resolved.tracks == ()
    assert resolution.exclusions == ()


@pytest.mark.parametrize("root_kind", ["relative", "missing", "file", "inaccessible"])
def test_invalid_or_inaccessible_music_root_is_an_operational_error(
    catalog_database: tuple[Engine, Path],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    root_kind: str,
) -> None:
    database, valid_root = catalog_database
    playlist_id = create_playlist(database, "Empty").playlist_id
    if root_kind == "relative":
        music_root = Path("relative/music")
    elif root_kind == "missing":
        music_root = tmp_path / "missing"
    elif root_kind == "file":
        music_root = tmp_path / "not-a-directory"
        music_root.write_text("file")
    else:
        music_root = valid_root
        monkeypatch.setattr(start_game_module.os, "access", lambda path, mode: False)

    with pytest.raises(InvalidMusicRootError):
        resolve_selected_playlists(database, music_root, [playlist_id])


def test_selection_resolves_snapshot_and_prepares_deck_immediately(
    catalog_database: tuple[Engine, Path],
) -> None:
    database, music_root = catalog_database
    first_id = import_track(database, "Rock/A - First.mp3")
    second_id = import_track(database, "Rock/B - Second.mp3")
    playlist_id = catalog_playlist(database, "Rock", [first_id, second_id])
    calls: list[str] = []
    shuffle_calls: list[list[int]] = []

    def reverse(values: list[TrackReference]) -> None:
        shuffle_calls.append([track.track_id for track in values])
        values.reverse()

    game_engine = engine(reverse)
    game = game_engine.create_game("songmaster-token", "Songmaster")
    result = select_persistent_playlist(
        game_engine,
        database,
        music_root,
        "songmaster-token",
        playlist_id,
        inspect_media=inspector(
            {"Rock/A - First.mp3": 181, "Rock/B - Second.mp3": 182}, calls
        ),
    )

    assert result.game is game
    assert game_engine.state is GameState.LOBBY
    assert game.deck is not None
    assert [entry.track.track_id for entry in game.deck] == [second_id, first_id]
    assert game.deck_pointer == 0
    assert shuffle_calls == [[first_id, second_id]]
    assert calls == ["Rock/A - First.mp3", "Rock/B - Second.mp3"]
    assert game.selected_playlist_snapshots[0].playlist_name == "Rock"
    assert game.selected_playlist_snapshots[0].playlist_song_count == 2


def test_start_prepared_game_does_not_resolve_or_shuffle_again(
    catalog_database: tuple[Engine, Path],
) -> None:
    database, music_root = catalog_database
    track_id = import_track(database, "Rock/A - Song.mp3")
    playlist_id = catalog_playlist(database, "Rock", [track_id])
    shuffle_calls = 0

    def shuffle(values: list[TrackReference]) -> None:
        nonlocal shuffle_calls
        shuffle_calls += 1

    game_engine = engine(shuffle)
    game_engine.create_game("songmaster-token", "Songmaster")
    select_persistent_playlist(
        game_engine,
        database,
        music_root,
        "songmaster-token",
        playlist_id,
        inspect_media=inspector({"Rock/A - Song.mp3": 180}),
    )
    prepared = game_engine.active_game.deck  # type: ignore[union-attr]

    result = start_prepared_game(game_engine, "songmaster-token")

    assert result.game.deck is prepared
    assert shuffle_calls == 1
    assert game_engine.state is GameState.ROUND_COMPLETE


def test_failed_replacement_preserves_previous_selection_and_deck(
    catalog_database: tuple[Engine, Path],
) -> None:
    database, music_root = catalog_database
    valid_track = import_track(database, "Rock/A - Valid.mp3")
    disabled_track = import_track(database, "Rock/B - Disabled.mp3")
    valid_playlist = catalog_playlist(database, "Valid", [valid_track])
    disabled_playlist = catalog_playlist(database, "Disabled", [disabled_track])
    with database.begin() as connection:
        connection.execute(
            text("UPDATE tracks SET enabled = 0 WHERE track_id = :track_id"),
            {"track_id": disabled_track},
        )
    game_engine = engine()
    game = game_engine.create_game("songmaster-token", "Songmaster")
    select_persistent_playlist(
        game_engine,
        database,
        music_root,
        "songmaster-token",
        valid_playlist,
        inspect_media=inspector({"Rock/A - Valid.mp3": 180}),
    )
    before = deepcopy(game)

    with pytest.raises(NoStructurallyEligibleTracksError) as raised:
        select_persistent_playlist(
            game_engine,
            database,
            music_root,
            "songmaster-token",
            disabled_playlist,
            inspect_media=lambda root, path: pytest.fail("disabled track inspected"),
        )

    assert raised.value.resolution.exclusions[0].reason is (
        TrackExclusionReason.CATALOG_DISABLED
    )
    assert game == before


def test_missing_playlist_replacement_is_atomic(
    catalog_database: tuple[Engine, Path],
) -> None:
    database, music_root = catalog_database
    game_engine = engine()
    game = game_engine.create_game("songmaster-token", "Songmaster")
    before = deepcopy(game)

    with pytest.raises(SelectedPlaylistNotFoundError):
        select_persistent_playlist(
            game_engine,
            database,
            music_root,
            "songmaster-token",
            "missing",
        )

    assert game == before

@pytest.mark.asyncio
async def test_retained_playlist_prepares_the_next_lobby_deck_and_ignores_legacy_sqlite_value(
    catalog_database: tuple[Engine, Path],
) -> None:
    database, music_root = catalog_database
    path = "Rock/A - Song.mp3"
    write_test_mp3(music_root / path, frame_count=10)
    playlist_id = catalog_playlist(database, "Classic Rock", [import_track(database, path)])
    durations = {path: 180}
    controller = GameController(database, music_root, inspect_media=inspector(durations))
    await controller.start()
    try:
        first = await controller.submit_request(CreateGameRequest("steve", "Steve", "a"))
        assert first.deck is None
        await controller.submit_request(SelectPlaylistRequest(first.game_session_id, "steve", playlist_id))
        await controller.submit_request(EndGameRequest(first.game_session_id, "steve"))
        await controller.submit_request(CloseGameRequest(first.game_session_id, "steve"))

        next_game = await controller.submit_request(CreateGameRequest("windows", "Windows", "b"))
        assert next_game.songmaster_browser_token == "windows"
        assert next_game.selected_playlist_ids == {playlist_id}
        deck = next_game.deck
        assert deck is not None and next_game.original_deck_size == 1
        assert next_game.playlist_selection_editable
        await controller.submit_request(StartGameRequest(next_game.game_session_id, "windows"))
        assert next_game.deck is deck
        assert not next_game.playlist_selection_editable
        await controller.submit_request(EndGameRequest(next_game.game_session_id, "windows"))
        await controller.submit_request(CloseGameRequest(next_game.game_session_id, "windows"))

        # The existing SQLite revision and installation settings may already be in use.
        with database.begin() as connection:
            connection.exec_driver_sql(
                "UPDATE playback_preferences SET playlist_id = ? WHERE kind = 'remembered'",
                (playlist_id,),
            )
        restarted = GameController(database, music_root, inspect_media=inspector(durations))
        await restarted.start()
        try:
            assert restarted.browser_player_name("steve") is None
            game = await restarted.submit_request(CreateGameRequest("barney", "Barney", "c"))
            assert game.deck is None
            assert not game.selected_playlist_ids
        finally:
            await restarted.stop()

        durations[path] = 5
        unavailable = await controller.submit_request(CreateGameRequest("steve", None, "d"))
        assert unavailable.deck is None
        await controller.submit_request(EndGameRequest(unavailable.game_session_id, "steve"))
        await controller.submit_request(CloseGameRequest(unavailable.game_session_id, "steve"))
        durations[path] = 180
        still_unselected = await controller.submit_request(CreateGameRequest("steve", None, "e"))
        assert still_unselected.deck is None
        await controller.submit_request(SelectPlaylistRequest(still_unselected.game_session_id, "steve", playlist_id))
        await controller.submit_request(EndGameRequest(still_unselected.game_session_id, "steve"))
        await controller.submit_request(CloseGameRequest(still_unselected.game_session_id, "steve"))
        delete_playlist(database, playlist_id)
        deleted = await controller.submit_request(CreateGameRequest("steve", None, "f"))
        assert deleted.deck is None
    finally:
        await controller.stop()
