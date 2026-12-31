from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from uuid import UUID

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from who_sings_that.catalog import (
    MediaStatus,
    MetadataSource,
    MetadataStatus,
    TrackMetadata,
)
from who_sings_that.database import (
    CompletedGameHistoryConflictError,
    add_tracks_to_playlist,
    create_playlist,
    create_sqlite_engine,
    delete_playlist,
    get_completed_game_history,
    get_playlist_children,
    import_tracks,
    list_completed_games,
    save_completed_game_history,
)
from who_sings_that.database.initialize import initialize_database
from who_sings_that.database.migration import open_database
from who_sings_that.database.models import (
    CompletedGameRow,
    PlaylistInclusionRow,
    PlaylistRow,
    TrackRow,
)
from who_sings_that.database.playback_preferences import (
    load_playback_preferences,
    save_remembered_playback_preferences,
)
from who_sings_that.database.scoring_configuration import load_scoring_configuration
from who_sings_that.domain import (
    CompletedGameHistory,
    DeckSkipReason,
    GameEndReason,
    GameSettings,
    HistoricalDeckEntry,
    HistoricalDeckOutcome,
    HistoricalParticipant,
    HistoricalSongmasterEvent,
    RoundTerminationReason,
    RoundVoidReason,
    ScoringChoice,
    SelectedPlaylistSnapshot,
    SongmasterEventReason,
)

GAME_ID = UUID("10000000-0000-4000-8000-000000000001")
CREATED = datetime(2026, 11, 11, 10, 0, tzinfo=UTC)


def history_snapshot(
    *,
    game_id: UUID = GAME_ID,
    ended_at: datetime = CREATED + timedelta(hours=1),
) -> CompletedGameHistory:
    return CompletedGameHistory(
        game_session_id=game_id,
        created_at=CREATED,
        started_at=CREATED + timedelta(minutes=1),
        ended_at=ended_at,
        end_reason=GameEndReason.SONGMASTER_ENDED_GAME,
        playback_offset_seconds=30,
        playback_duration_seconds=30,
        speed_bonus_plateau_percent=Decimal(10),
        participants=(
            HistoricalParticipant(1, 0, "Songmaster", 2, 0),
            HistoricalParticipant(2, 1, "Winner", 1, 50),
        ),
        selected_playlists=(
            SelectedPlaylistSnapshot(
                "20000000-0000-4000-8000-000000000001",
                "Original Playlist",
                CREATED - timedelta(days=1),
                5,
            ),
        ),
        songmaster_events=(
            HistoricalSongmasterEvent(
                1,
                CREATED,
                SongmasterEventReason.INITIAL_ASSIGNMENT,
                None,
                1,
            ),
            HistoricalSongmasterEvent(
                2,
                CREATED + timedelta(minutes=20),
                SongmasterEventReason.MANUAL_TRANSFER,
                1,
                2,
            ),
        ),
        deck_entries=(
            HistoricalDeckEntry(
                1,
                10,
                "First Artist",
                "First Title",
                Decimal("183.625"),
                HistoricalDeckOutcome.COMPLETED,
                round_id=UUID("30000000-0000-4000-8000-000000000001"),
                configured_playback_offset_seconds=30,
                effective_playback_offset_seconds=Decimal(30),
                playback_duration_seconds=30,
                speed_bonus_plateau_percent=Decimal(10),
                playback_started_at=CREATED + timedelta(minutes=2),
                round_termination_reason=RoundTerminationReason.BUZZ,
                buzzing_participant_id=2,
                buzz_elapsed_seconds=Decimal("12.125"),
                scoring_multiplier=Decimal("2.324074074074074074074074074"),
                scoring_choice=ScoringChoice.ARTIST,
                base_score=20,
                awarded_points=46,
                answer_revealed=True,
            ),
            HistoricalDeckEntry(
                2,
                11,
                "Second Artist",
                "Second Title",
                Decimal(200),
                HistoricalDeckOutcome.COMPLETED,
                round_id=UUID("30000000-0000-4000-8000-000000000002"),
                configured_playback_offset_seconds=30,
                effective_playback_offset_seconds=Decimal(30),
                playback_duration_seconds=30,
                speed_bonus_plateau_percent=Decimal(10),
                playback_started_at=CREATED + timedelta(minutes=5),
                round_termination_reason=RoundTerminationReason.PLAYBACK_TIMEOUT,
                awarded_points=0,
                answer_revealed=True,
            ),
            HistoricalDeckEntry(
                3,
                12,
                "Skipped Artist",
                "Skipped Title",
                Decimal(8),
                HistoricalDeckOutcome.SKIPPED,
                skip_reason=DeckSkipReason.DURATION_INELIGIBLE,
                configured_playback_offset_seconds=30,
                playback_duration_seconds=30,
                speed_bonus_plateau_percent=Decimal(10),
            ),
            HistoricalDeckEntry(
                4,
                13,
                "Voided Artist",
                "Voided Title",
                Decimal(180),
                HistoricalDeckOutcome.VOIDED,
                round_id=UUID("30000000-0000-4000-8000-000000000004"),
                configured_playback_offset_seconds=30,
                effective_playback_offset_seconds=Decimal(30),
                playback_duration_seconds=30,
                speed_bonus_plateau_percent=Decimal(10),
                playback_started_at=CREATED + timedelta(minutes=8),
                void_reason=RoundVoidReason.PLAYBACK_CLIENT_LOST,
                lost_playback_client_participant_id=2,
                answer_revealed=False,
            ),
            HistoricalDeckEntry(
                5,
                14,
                "Unplayed Artist",
                "Unplayed Title",
                Decimal(180),
                HistoricalDeckOutcome.UNPLAYED,
            ),
        ),
    )


def test_save_list_reload_and_idempotent_retry_are_durable(tmp_path: Path) -> None:
    database_path = tmp_path / "history.sqlite3"
    initialize_database(database_path)
    engine = create_sqlite_engine(database_path)
    history = history_snapshot()

    assert save_completed_game_history(engine, history) is True
    assert save_completed_game_history(engine, history) is False
    assert list_completed_games(engine)[0].game_session_id == GAME_ID
    assert get_completed_game_history(engine, GAME_ID) == history
    engine.dispose()

    reopened = create_sqlite_engine(database_path)
    assert get_completed_game_history(reopened, GAME_ID) == history
    with Session(reopened) as session:
        assert session.scalar(select(func.count()).select_from(CompletedGameRow)) == 1
    reopened.dispose()


def test_list_order_is_newest_first_with_uuid_tie_breaker(tmp_path: Path) -> None:
    database_path = tmp_path / "ordered.sqlite3"
    initialize_database(database_path)
    engine = create_sqlite_engine(database_path)
    later_id = UUID("10000000-0000-4000-8000-000000000003")
    tied_lower_id = UUID("10000000-0000-4000-8000-000000000002")
    save_completed_game_history(engine, history_snapshot())
    save_completed_game_history(
        engine,
        history_snapshot(game_id=later_id, ended_at=CREATED + timedelta(hours=2)),
    )
    save_completed_game_history(
        engine,
        history_snapshot(
            game_id=tied_lower_id,
            ended_at=CREATED + timedelta(hours=2),
        ),
    )

    assert [item.game_session_id for item in list_completed_games(engine)] == [
        tied_lower_id,
        later_id,
        GAME_ID,
    ]
    engine.dispose()


def test_conflicting_duplicate_is_rejected_without_overwrite(tmp_path: Path) -> None:
    database_path = tmp_path / "conflict.sqlite3"
    initialize_database(database_path)
    engine = create_sqlite_engine(database_path)
    history = history_snapshot()
    save_completed_game_history(engine, history)
    conflicting = replace(history, playback_duration_seconds=99)

    with pytest.raises(CompletedGameHistoryConflictError):
        save_completed_game_history(engine, conflicting)

    assert get_completed_game_history(engine, GAME_ID) == history
    engine.dispose()


def test_mid_transaction_failure_rolls_back_every_history_row(tmp_path: Path) -> None:
    database_path = tmp_path / "rollback.sqlite3"
    initialize_database(database_path)
    engine = create_sqlite_engine(database_path)

    def fail_after_participants() -> None:
        raise RuntimeError("injected failure")

    with pytest.raises(RuntimeError, match="injected failure"):
        save_completed_game_history(
            engine,
            history_snapshot(),
            _after_participants=fail_after_participants,
        )

    assert get_completed_game_history(engine, GAME_ID) is None
    with Session(engine) as session:
        assert session.scalar(select(func.count()).select_from(CompletedGameRow)) == 0
    engine.dispose()


def test_catalog_edits_and_deletes_cannot_rewrite_history(tmp_path: Path) -> None:
    database_path = tmp_path / "snapshots.sqlite3"
    initialize_database(database_path)
    engine = create_sqlite_engine(database_path)
    imported = import_tracks(
        engine,
        [
            TrackMetadata(
                relative_path=Path("Original Artist - Original Title.mp3"),
                artist="Original Artist",
                title="Original Title",
                duration_seconds=180,
                file_size_bytes=123,
                metadata_source=MetadataSource.FILENAME,
                metadata_status=MetadataStatus.COMPLETE,
                media_status=MediaStatus.VALID,
            )
        ],
    )[0]
    playlist = create_playlist(engine, "Original Playlist")
    parent = create_playlist(engine, "Parent Playlist")
    add_tracks_to_playlist(engine, playlist.playlist_id, [imported.track_id])
    base = history_snapshot()
    saved = replace(
        base,
        selected_playlists=(
            SelectedPlaylistSnapshot(
                playlist.playlist_id,
                playlist.name,
                playlist.created_at,
                1,
            ),
        ),
        deck_entries=(
            replace(
                base.deck_entries[0],
                track_id=imported.track_id,
                artist="Original Artist",
                title="Original Title",
            ),
            *base.deck_entries[1:],
        ),
    )
    save_completed_game_history(engine, saved)

    with Session(engine) as session, session.begin():
        session.add(PlaylistInclusionRow(
            parent_playlist_id=parent.playlist_id,
            child_playlist_id=playlist.playlist_id,
        ))
        track = session.get(TrackRow, imported.track_id)
        stored_playlist = session.get(PlaylistRow, playlist.playlist_id)
        assert track is not None and stored_playlist is not None
        track.artist = "Edited Artist"
        track.title = "Edited Title"
        stored_playlist.name = "Edited Playlist"
    delete_playlist(engine, playlist.playlist_id)
    assert get_playlist_children(engine, parent.playlist_id) == ()
    with Session(engine) as session, session.begin():
        track = session.get(TrackRow, imported.track_id)
        assert track is not None
        session.delete(track)

    loaded = get_completed_game_history(engine, GAME_ID)
    assert loaded == saved
    assert loaded.deck_entries[0].artist == "Original Artist"
    assert loaded.deck_entries[0].title == "Original Title"
    assert loaded.selected_playlists[0].playlist_name == "Original Playlist"
    engine.dispose()


def test_unstarted_history_coexists_with_existing_archive(tmp_path: Path) -> None:
    database_path = tmp_path / "unstarted.sqlite3"
    initialize_database(database_path)
    upgraded = create_sqlite_engine(database_path)
    existing = history_snapshot()
    save_completed_game_history(upgraded, existing)
    assert get_completed_game_history(upgraded, existing.game_session_id) == existing
    unstarted = replace(
        existing,
        game_session_id=UUID(int=77),
        started_at=None,
        deck_entries=(),
        selected_playlists=(),
        songmaster_events=existing.songmaster_events[:1],
    )
    save_completed_game_history(upgraded, unstarted)
    save_completed_game_history(upgraded, unstarted)
    assert get_completed_game_history(upgraded, unstarted.game_session_id) == unstarted
    assert len(list_completed_games(upgraded)) == 2
    upgraded.dispose()


def test_archive_without_scoring_snapshot_and_settings_survive_restart(tmp_path: Path) -> None:
    path = tmp_path / "history.sqlite3"
    initialize_database(path)
    database = create_sqlite_engine(path)
    try:
        legacy = history_snapshot()
        save_completed_game_history(database, legacy)
        with database.begin() as connection:
            connection.exec_driver_sql("""
                UPDATE playback_preferences SET playback_offset_seconds = '7',
                playback_duration_seconds = '23', speed_bonus_plateau_percent = '5.9'
                WHERE kind = 'factory'
            """)
            connection.exec_driver_sql("""
                UPDATE scoring_configuration SET title_base_score = '42' WHERE id = 1
            """)
        save_remembered_playback_preferences(database, GameSettings(41, 21, Decimal("22.5")))

        database.dispose()
        database = open_database(path)
        assert get_completed_game_history(database, legacy.game_session_id) == legacy
        assert not save_completed_game_history(database, legacy)
        assert load_playback_preferences(database, "factory") == GameSettings(7, 23, Decimal("5.9"))
        assert load_playback_preferences(database, "remembered") == GameSettings(41, 21, Decimal("22.5"))
        assert load_scoring_configuration(database).title_base_score == 42
        with database.connect() as connection:
            assert connection.exec_driver_sql("PRAGMA foreign_key_check").all() == []
            assert connection.exec_driver_sql("""
                SELECT artist_base_score, title_base_score, both_base_score, maximum_score_multiplier
                FROM completed_games
            """).one() == (None, None, None, None)
    finally:
        database.dispose()


def test_pre_year_archive_migrates_without_changing_identity(tmp_path: Path) -> None:
    from tools import wxclock_backup
    from who_sings_that.database.migration import NEITHER_REVISION, PLAYER_REVISION

    path = tmp_path / "archive.sqlite3"
    initialize_database(path)
    engine = create_sqlite_engine(path)
    history = history_snapshot()
    assert save_completed_game_history(engine, history)
    # Recreate the RC3 schema and its original hash for this fixture.
    with engine.begin() as connection:
        for table in ("personal_tracks", "play_receipts", "player_settings", "listener_sessions", "listeners"):
            connection.exec_driver_sql(f"DROP TABLE {table}")
        connection.exec_driver_sql("ALTER TABLE completed_game_deck_entries DROP COLUMN release_year")
        connection.exec_driver_sql("UPDATE alembic_version SET version_num = ?", (NEITHER_REVISION,))
        connection.exec_driver_sql("UPDATE completed_games SET history_hash = ?", (
            "da436a69810a80d38ec265f7383ac65eab70d74e842b37f3f8510aad6c881c63",
        ))
    engine.dispose()
    assert wxclock_backup.inventory(path)["revision"] == NEITHER_REVISION
    engine = open_database(path)
    assert get_completed_game_history(engine, GAME_ID) == history
    assert not save_completed_game_history(engine, history)
    first, *rest = history.deck_entries
    dated = replace(history, deck_entries=(replace(first, release_year=1989), *rest))
    with pytest.raises(CompletedGameHistoryConflictError):
        save_completed_game_history(engine, dated)
    dated = replace(dated, game_session_id=UUID(int=2))
    assert save_completed_game_history(engine, dated)
    assert get_completed_game_history(engine, dated.game_session_id) == dated
    engine.dispose()
    assert wxclock_backup.inventory(path)["revision"] == PLAYER_REVISION


def test_player_upgrade_preserves_0004_snapshot(tmp_path):
    from alembic import command

    from tools import wxclock_backup
    from who_sings_that.database.migration import (
        DECK_YEAR_REVISION,
        PLAYER_REVISION,
        migration_config,
    )
    from who_sings_that.database.playlist_composition import (
        create_playlist_with_composition,
    )

    path = tmp_path/"production-fixture.sqlite3"
    engine = create_sqlite_engine(path)
    config = migration_config()
    with engine.begin() as db:
        config.attributes["connection"] = db
        command.upgrade(config, DECK_YEAR_REVISION)
    track, = import_tracks(engine, [TrackMetadata(
        Path("Rock/Artist - Song.mp3"), "Artist", "Song", 150, 123,
        MetadataSource.FILENAME, MetadataStatus.COMPLETE, MediaStatus.VALID,
    )])
    create_playlist_with_composition(engine, "Preserved", track_ids=[track.track_id])
    assert save_completed_game_history(engine, history_snapshot())
    engine.dispose()
    before = wxclock_backup.inventory(path)
    assert before["revision"] == DECK_YEAR_REVISION
    engine = open_database(path)
    engine.dispose()
    after = wxclock_backup.inventory(path)
    assert after["revision"] == PLAYER_REVISION
    for table,digest in before["digests"].items():
        if table != "alembic_version":
            assert after["digests"][table] == digest
    assert after["counts"]["listeners"] == 0
