import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import UUID

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, func, inspect, select
from sqlalchemy.orm import Session

from who_sings_that.application.start_game import resolve_selected_playlists
from who_sings_that.catalog import (
    CatalogProblem,
    CatalogProblemCode,
    MediaStatus,
    MetadataSource,
    MetadataStatus,
    TrackMetadata,
)
from who_sings_that.catalog.fingerprint import recording_fingerprint
from who_sings_that.database import (
    CompletedGameHistoryConflictError,
    StoredTrack,
    add_tracks_to_playlist,
    create_playlist,
    create_sqlite_engine,
    delete_playlist,
    get_completed_game_history,
    get_playlist_children,
    get_playlist_parents,
    get_playlist_tracks,
    import_tracks,
    list_completed_games,
    list_playlists,
    list_tracks,
    resolve_playlist,
    save_completed_game_history,
    upgrade_database,
)
from who_sings_that.database import migration as migration_module
from who_sings_that.database.engine import sqlite_url
from who_sings_that.database.models import (
    CompletedGameRow,
    PlaybackPreferenceRow,
    PlaylistInclusionRow,
    PlaylistRow,
    ScoringConfigurationRow,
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
from who_sings_that.domain.scoring import DEFAULT_SCORING_CONFIGURATION

GAME_ID = UUID("10000000-0000-4000-8000-000000000001")
CREATED = datetime(2026, 11, 11, 10, 0, tzinfo=UTC)


def migration_config(database_path: Path) -> Config:
    migrations_path = Path(migration_module.__file__).with_name("migrations")
    config = Config()
    config.set_main_option("script_location", str(migrations_path))
    config.set_main_option(
        "sqlalchemy.url",
        sqlite_url(database_path)
        .render_as_string(hide_password=False)
        .replace("%", "%%"),
    )
    return config


def upgrade_to_revision(database_path: Path, revision: str) -> None:
    command.upgrade(migration_config(database_path), revision)


def seed_legacy_tracks(
    engine: Engine, metadata_rows: list[TrackMetadata]
) -> tuple[StoredTrack, ...]:
    """Write pre-fingerprint tracks and return their expected post-upgrade values."""
    expected = []
    with engine.begin() as connection:
        for metadata in metadata_rows:
            track_id = connection.exec_driver_sql(
                """
                INSERT INTO tracks (
                    created_at, relative_path, artist, title, duration_seconds,
                    file_size_bytes, metadata_source, metadata_status, media_status, problems
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    CREATED.isoformat().replace("+00:00", "Z"),
                    metadata.relative_path.as_posix(),
                    metadata.artist,
                    metadata.title,
                    metadata.duration_seconds,
                    metadata.file_size_bytes,
                    metadata.metadata_source.value,
                    metadata.metadata_status.value,
                    metadata.media_status.value,
                    json.dumps(
                        [
                            {"code": problem.code.value, "message": problem.message}
                            for problem in metadata.problems
                        ]
                    ),
                ),
            ).lastrowid
            expected.append(
                StoredTrack(
                    track_id=track_id,
                    created_at=CREATED,
                    relative_path=metadata.relative_path.as_posix(),
                    artist=metadata.artist,
                    title=metadata.title,
                    duration_seconds=metadata.duration_seconds,
                    file_size_bytes=metadata.file_size_bytes,
                    metadata_source=metadata.metadata_source,
                    metadata_status=metadata.metadata_status,
                    media_status=metadata.media_status,
                    problems=metadata.problems,
                    fingerprint=recording_fingerprint(
                        metadata.artist,
                        metadata.title,
                        metadata.duration_seconds,
                        metadata.file_size_bytes,
                    ),
                )
            )
    return tuple(expected)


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


def save_legacy_history(engine: Engine, history: CompletedGameHistory) -> None:
    """Seed an older schema with the columns common to both archive layouts."""
    with TemporaryDirectory(prefix="wst-legacy-history-") as root:
        current_path = Path(root) / "history.sqlite3"
        upgrade_database(current_path)
        current = create_sqlite_engine(current_path)
        try:
            save_completed_game_history(current, history)
            with current.connect() as source, engine.begin() as target:
                tables = (
                    "completed_games",
                    "completed_game_participants",
                    "completed_game_playlists",
                    "completed_game_songmaster_events",
                    "completed_game_deck_entries",
                )
                for table in tables:
                    columns = ", ".join(
                        column["name"] for column in inspect(target).get_columns(table)
                    )
                    rows = source.exec_driver_sql(f"SELECT {columns} FROM {table}").all()
                    if rows:
                        placeholders = ", ".join(["?"] * len(rows[0]))
                        target.exec_driver_sql(
                            f"INSERT INTO {table} ({columns}) VALUES ({placeholders})",
                            [tuple(row) for row in rows],
                        )
        finally:
            current.dispose()


def read_legacy_history_rows(engine: Engine) -> dict[str, list]:
    with engine.connect() as connection:
        return {
            table: connection.exec_driver_sql(f"SELECT * FROM {table} ORDER BY rowid").all()
            for table in inspect(connection).get_table_names()
            if table.startswith("completed_game")
        }


def test_save_list_reload_and_idempotent_retry_are_durable(tmp_path: Path) -> None:
    database_path = tmp_path / "history.sqlite3"
    upgrade_database(database_path)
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
    upgrade_database(database_path)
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
    upgrade_database(database_path)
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
    upgrade_database(database_path)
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
    upgrade_database(database_path)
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


def test_upgrade_from_previous_head_preserves_catalog_and_playlists(
    tmp_path: Path,
) -> None:
    database_path = tmp_path / "from-0002.sqlite3"
    upgrade_to_revision(database_path, "0002_create_playlists")
    old_engine = create_sqlite_engine(database_path)
    imported = seed_legacy_tracks(
        old_engine,
        [
            TrackMetadata(
                relative_path=Path("Artist - Title.mp3"),
                artist="Artist",
                title="Title",
                duration_seconds=180,
                file_size_bytes=123,
                metadata_source=MetadataSource.FILENAME,
                metadata_status=MetadataStatus.COMPLETE,
                media_status=MediaStatus.VALID,
            )
        ],
    )
    playlist = create_playlist(old_engine, "Before History")
    add_tracks_to_playlist(old_engine, playlist.playlist_id, [imported[0].track_id])
    old_engine.dispose()

    upgrade_database(database_path)
    upgraded = create_sqlite_engine(database_path)

    assert list_tracks(upgraded) == imported
    assert list_playlists(upgraded) == (replace(playlist, song_count=1),)
    assert "completed_games" in inspect(upgraded).get_table_names()
    assert list_completed_games(upgraded) == ()
    upgraded.dispose()


def test_scoring_migration_preserves_existing_installation(tmp_path: Path) -> None:
    database_path = tmp_path / "from-0006.sqlite3"
    upgrade_to_revision(database_path, "0006_remembered_playlist")
    engine = create_sqlite_engine(database_path)
    existing = history_snapshot()
    playback = GameSettings(40, 35, Decimal("12.25"))
    try:
        tracks = seed_legacy_tracks(
            engine,
            [
                TrackMetadata(
                    relative_path=Path("Artist - Title.mp3"),
                    artist="Artist",
                    title="Title",
                    duration_seconds=180,
                    file_size_bytes=123,
                    metadata_source=MetadataSource.FILENAME,
                    metadata_status=MetadataStatus.COMPLETE,
                    media_status=MediaStatus.VALID,
                )
            ],
        )
        playlist = create_playlist(engine, "Existing Playlist")
        add_tracks_to_playlist(engine, playlist.playlist_id, [tracks[0].track_id])
        save_remembered_playback_preferences(engine, playback)
        factory = load_playback_preferences(engine, "factory")
        save_legacy_history(engine, existing)

        upgrade_database(database_path)

        assert load_scoring_configuration(engine) == DEFAULT_SCORING_CONFIGURATION
        assert load_playback_preferences(engine, "remembered") == playback
        assert load_playback_preferences(engine, "factory") == factory
        assert list_tracks(engine) == tracks
        assert list_playlists(engine) == (replace(playlist, song_count=1),)
        assert get_completed_game_history(engine, existing.game_session_id) == existing
    finally:
        engine.dispose()


def test_playlist_inclusion_migration_preserves_installation(tmp_path: Path) -> None:
    previous_revision = "0007_scoring_configuration"
    database_path = tmp_path / "from-0007.sqlite3"
    upgrade_to_revision(database_path, previous_revision)
    engine = create_sqlite_engine(database_path)
    try:
        tracks = seed_legacy_tracks(
            engine,
            [
                TrackMetadata(
                    relative_path=Path("Artist - Title.mp3"),
                    artist="Artist",
                    title="Title",
                    duration_seconds=183.625,
                    file_size_bytes=123,
                    metadata_source=MetadataSource.FILENAME,
                    metadata_status=MetadataStatus.COMPLETE,
                    media_status=MediaStatus.VALID,
                )
            ],
        )
        parent = create_playlist(engine, "Parent")
        child = create_playlist(engine, "Child", "Existing direct membership")
        child = add_tracks_to_playlist(engine, child.playlist_id, [tracks[0].track_id])
        playback = GameSettings(40, 35, Decimal("12.25"))
        save_remembered_playback_preferences(engine, playback)
        factory = load_playback_preferences(engine, "factory")
        with Session(engine) as session, session.begin():
            scoring = session.get(ScoringConfigurationRow, 1)
            remembered = session.get(PlaybackPreferenceRow, "remembered")
            assert scoring is not None and remembered is not None
            scoring.artist_base_score = "25"
            scoring.maximum_score_multiplier = "2.75"
            remembered.playlist_id = child.playlist_id
        scoring_configuration = load_scoring_configuration(engine)
        base = history_snapshot()
        existing = replace(
            base,
            selected_playlists=(
                SelectedPlaylistSnapshot(child.playlist_id, child.name, child.created_at, 1),
            ),
            deck_entries=(
                replace(base.deck_entries[0], track_id=tracks[0].track_id),
                *base.deck_entries[1:],
            ),
        )
        save_legacy_history(engine, existing)
        historical_rows = read_legacy_history_rows(engine)
        original_tables = set(inspect(engine).get_table_names())

        upgrade_to_revision(database_path, "0010_track_fingerprints")

        assert set(inspect(engine).get_table_names()) == original_tables | {"playlist_inclusions"}
        with Session(engine) as session, session.begin():
            assert session.scalar(select(func.count()).select_from(PlaylistInclusionRow)) == 0
            session.add(PlaylistInclusionRow(
                parent_playlist_id=parent.playlist_id,
                child_playlist_id=child.playlist_id,
            ))
        assert get_playlist_children(engine, parent.playlist_id) == (child,)
        assert get_playlist_parents(engine, child.playlist_id) == (parent,)
        assert list_tracks(engine) == tracks
        assert list_playlists(engine) == (child, parent)
        assert get_playlist_tracks(engine, child.playlist_id) == tracks
        assert get_playlist_tracks(engine, parent.playlist_id) == ()
        assert load_playback_preferences(engine, "remembered") == playback
        assert load_playback_preferences(engine, "factory") == factory
        assert load_scoring_configuration(engine) == scoring_configuration
        assert read_legacy_history_rows(engine) == historical_rows
        with Session(engine) as session:
            remembered = session.get(PlaybackPreferenceRow, "remembered")
            assert remembered is not None and remembered.playlist_id == child.playlist_id

        command.downgrade(migration_config(database_path), previous_revision)

        assert set(inspect(engine).get_table_names()) == original_tables
        assert list_playlists(engine) == (child, parent)
        with engine.connect() as connection:
            assert connection.exec_driver_sql(
                "SELECT track_id FROM playlist_tracks WHERE playlist_id = ?",
                (child.playlist_id,),
            ).all() == [(tracks[0].track_id,)]
        assert read_legacy_history_rows(engine) == historical_rows
        upgrade_to_revision(database_path, "0010_track_fingerprints")
        assert get_playlist_children(engine, parent.playlist_id) == ()
    finally:
        engine.dispose()


def test_track_enabled_migration_preserves_installation_and_rederives_flag_on_downgrade(
    tmp_path: Path,
) -> None:
    previous_revision = "0008_playlist_inclusions"
    database_path = tmp_path / "from-0008.sqlite3"
    upgrade_to_revision(database_path, previous_revision)
    music_root = tmp_path / "music"
    music_root.mkdir()
    healthy = TrackMetadata(
        relative_path=Path("Artist - Healthy.mp3"),
        artist="Artist",
        title="Healthy",
        duration_seconds=183.625,
        file_size_bytes=123,
        metadata_source=MetadataSource.FILENAME,
        metadata_status=MetadataStatus.COMPLETE,
        media_status=MediaStatus.VALID,
    )
    missing = replace(
        healthy,
        relative_path=Path("Artist - Missing.mp3"),
        title="Missing",
        duration_seconds=None,
        file_size_bytes=None,
        media_status=MediaStatus.MISSING,
        problems=(CatalogProblem(CatalogProblemCode.FILE_MISSING, "Previously missing"),),
    )
    engine = create_sqlite_engine(database_path)
    try:
        with engine.begin() as connection:
            connection.exec_driver_sql("INSERT INTO sqlite_sequence VALUES ('tracks', ?)", (2**53,))
        vetoed, unhealthy, deleted = seed_legacy_tracks(
            engine,
            [healthy, missing, replace(healthy, relative_path=Path("Deleted.mp3"))],
        )
        assert vetoed.track_id == 2**53 + 1
        leaf = create_playlist(engine, "Leaf")
        add_tracks_to_playlist(engine, leaf.playlist_id, [unhealthy.track_id])
        root = create_playlist(engine, "Root")
        add_tracks_to_playlist(engine, root.playlist_id, [vetoed.track_id])
        with Session(engine) as session, session.begin():
            session.add(
                PlaylistInclusionRow(
                    parent_playlist_id=root.playlist_id,
                    child_playlist_id=leaf.playlist_id,
                )
            )
        playback = GameSettings(40, 35, Decimal("12.25"))
        save_remembered_playback_preferences(engine, playback)
        with Session(engine) as session, session.begin():
            scoring = session.get(ScoringConfigurationRow, 1)
            remembered = session.get(PlaybackPreferenceRow, "remembered")
            assert scoring is not None and remembered is not None
            scoring.artist_base_score = "25"
            scoring.maximum_score_multiplier = "2.75"
            remembered.playlist_id = root.playlist_id
        base = history_snapshot()
        history = replace(
            base,
            selected_playlists=(SelectedPlaylistSnapshot(root.playlist_id, root.name, root.created_at, 2),),
            deck_entries=(replace(base.deck_entries[0], track_id=vetoed.track_id), *base.deck_entries[1:]),
        )
        save_legacy_history(engine, history)
        with engine.begin() as connection:
            # The healthy member is manually vetoed. The unhealthy member is
            # deliberately set true so downgrade must derive both values.
            connection.exec_driver_sql("UPDATE tracks SET enabled = 1 WHERE track_id = ?", (unhealthy.track_id,))
            connection.exec_driver_sql("DELETE FROM tracks WHERE track_id = ?", (deleted.track_id,))
            assert connection.exec_driver_sql("SELECT track_id, enabled FROM tracks ORDER BY track_id").all() == [
                (vetoed.track_id, 0), (unhealthy.track_id, 1),
            ]

        def retained_data():
            columns = ", ".join(
                column.name
                for column in TrackRow.__table__.columns
                if column.name != "fingerprint"
            )
            with engine.connect() as connection:
                tables = set(inspect(connection).get_table_names()) - {"tracks", "alembic_version"}
                return (
                    connection.exec_driver_sql(
                        f"SELECT {columns} FROM tracks ORDER BY track_id"
                    ).all(),
                    {
                        table: connection.exec_driver_sql(
                            f'SELECT * FROM "{table}"'
                        ).all()
                        for table in tables
                    },
                    connection.exec_driver_sql("SELECT * FROM sqlite_sequence").all(),
                    connection.exec_driver_sql(
                        "SELECT type, name, sql FROM sqlite_schema WHERE name NOT IN ('tracks', 'ux_tracks_fingerprint') ORDER BY name"
                    ).all(),
                )

        retained = retained_data()
        with engine.connect() as connection:
            assert connection.exec_driver_sql("SELECT seq FROM sqlite_sequence WHERE name = 'tracks'").scalar_one() == (
                deleted.track_id
            )

        upgrade_to_revision(database_path, "0010_track_fingerprints")
        original_resolution = resolve_playlist(engine, root.playlist_id)

        def assert_upgraded() -> None:
            assert "enabled" not in {column["name"] for column in inspect(engine).get_columns("tracks")}
            assert retained_data() == retained
            assert resolve_playlist(engine, root.playlist_id) == original_resolution
            with engine.connect() as connection:
                assert connection.exec_driver_sql("PRAGMA foreign_keys").scalar_one() == 1
                assert connection.exec_driver_sql("PRAGMA foreign_key_check").all() == []
                assert "AUTOINCREMENT" in connection.exec_driver_sql(
                    "SELECT sql FROM sqlite_schema WHERE name = 'tracks'"
                ).scalar_one()

        assert_upgraded()

        def inspect_healthy(root_path, relative_path):
            assert (root_path, relative_path) == (music_root, healthy.relative_path.as_posix())
            return healthy

        resolution = resolve_selected_playlists(
            engine, music_root, [root.playlist_id], inspect_media=inspect_healthy,
        )
        assert [track.track_id for track in resolution.resolved_playlists[0].tracks] == [vetoed.track_id]
        assert [exclusion.track_id for exclusion in resolution.exclusions] == [unhealthy.track_id]

        command.downgrade(migration_config(database_path), previous_revision)
        enabled = next(column for column in inspect(engine).get_columns("tracks") if column["name"] == "enabled")
        assert str(enabled["type"]) == "BOOLEAN" and enabled["nullable"] is False and enabled["default"] == "0"
        assert retained_data() == retained
        with engine.connect() as connection:
            assert connection.exec_driver_sql("SELECT track_id, enabled FROM tracks ORDER BY track_id").all() == [
                (vetoed.track_id, 1), (unhealthy.track_id, 0),
            ]
            assert connection.exec_driver_sql("PRAGMA foreign_key_check").all() == []

        upgrade_to_revision(database_path, "0010_track_fingerprints")
        assert_upgraded()
        (new_track,) = import_tracks(
            engine, [replace(healthy, relative_path=Path("New.mp3"), title="New")]
        )
        assert new_track.track_id == deleted.track_id + 1
    finally:
        engine.dispose()


def test_track_enabled_migration_preserves_sequence_with_empty_catalog(tmp_path: Path) -> None:
    database_path = tmp_path / "empty-0008.sqlite3"
    upgrade_to_revision(database_path, "0008_playlist_inclusions")
    engine = create_sqlite_engine(database_path)
    statement = """
        INSERT INTO tracks (track_id, created_at, relative_path, metadata_source, metadata_status, media_status)
        VALUES (?, '2026-12-01T00:00:00Z', 'missing.mp3', 'unavailable', 'needs_review', 'missing')
    """
    try:
        highest_id = 2**53 + 37
        with engine.begin() as connection:
            connection.exec_driver_sql(statement, (highest_id,))
            connection.exec_driver_sql("DELETE FROM tracks")
        upgrade_database(database_path)
        with engine.begin() as connection:
            assert connection.exec_driver_sql("SELECT * FROM tracks").all() == []
            assert connection.exec_driver_sql(statement, (None,)).lastrowid == highest_id + 1
    finally:
        engine.dispose()


def test_history_migration_downgrade_removes_only_history_tables(
    tmp_path: Path,
) -> None:
    database_path = tmp_path / "downgrade.sqlite3"
    upgrade_database(database_path)

    command.downgrade(
        migration_config(database_path),
        "0002_create_playlists",
    )
    engine = create_sqlite_engine(database_path)
    table_names = set(inspect(engine).get_table_names())

    assert table_names == {
        "alembic_version",
        "playlist_tracks",
        "playlists",
        "tracks",
    }
    engine.dispose()


def test_unstarted_history_migration_preserves_existing_archive(tmp_path: Path) -> None:
    database_path = tmp_path / "unstarted.sqlite3"
    upgrade_to_revision(database_path, "0004_playback_preferences")
    old = create_sqlite_engine(database_path)
    existing = history_snapshot()
    save_legacy_history(old, existing)
    old.dispose()

    upgrade_database(database_path)
    upgraded = create_sqlite_engine(database_path)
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


def test_scoring_snapshots_upgrade_keeps_legacy_archive_and_preferences(tmp_path: Path) -> None:
    path = tmp_path / "from-0011.sqlite3"
    upgrade_to_revision(path, "0011_catalog_problems")
    database = create_sqlite_engine(path)
    try:
        legacy = history_snapshot()
        save_legacy_history(database, legacy)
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

        upgrade_database(path)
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
