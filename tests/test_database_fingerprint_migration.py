from dataclasses import replace
from decimal import Decimal
from pathlib import Path

import pytest
from alembic import command
from sqlalchemy import Engine, inspect
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from test_database_history import (
    history_snapshot,
    migration_config,
    seed_legacy_tracks,
    upgrade_to_revision,
)

from who_sings_that.catalog import (
    CatalogProblem,
    CatalogProblemCode,
    MediaStatus,
    MetadataSource,
    MetadataStatus,
    TrackMetadata,
)
from who_sings_that.catalog.fingerprint import format_recording_fingerprint
from who_sings_that.database import (
    add_tracks_to_playlist,
    create_playlist,
    create_sqlite_engine,
    get_completed_game_history,
    import_tracks,
    list_tracks,
    resolve_playlist,
    save_completed_game_history,
    upgrade_database,
)
from who_sings_that.database.models import (
    PlaybackPreferenceRow,
    PlaylistInclusionRow,
    ScoringConfigurationRow,
)
from who_sings_that.database.playback_preferences import (
    load_playback_preferences,
    save_remembered_playback_preferences,
)
from who_sings_that.domain import GameSettings, SelectedPlaylistSnapshot

FINGERPRINT_PREDECESSOR = "0009_remove_track_enabled"
FINGERPRINT_REVISION = "0010_track_fingerprints"


def legacy_recording(
    path: str, *, artist: str = "Eagles", title: str = "Hotel California"
) -> TrackMetadata:
    return TrackMetadata(
        relative_path=Path(path),
        artist=artist,
        title=title,
        duration_seconds=390.127,
        file_size_bytes=15_600_000,
        metadata_source=MetadataSource.ID3,
        metadata_status=MetadataStatus.COMPLETE,
        media_status=MediaStatus.VALID,
    )


def installation_data(engine: Engine):
    """Read original columns and unrelated schema across fingerprint revisions."""
    with engine.connect() as connection:
        inspector = inspect(connection)
        tables = set(inspector.get_table_names()) - {"tracks", "alembic_version"}
        rows = {
            table: connection.exec_driver_sql(f'SELECT * FROM "{table}"').all()
            for table in tables | {"sqlite_sequence"}
        }
        original_columns = [
            column["name"]
            for column in inspector.get_columns("tracks")
            if column["name"] != "fingerprint"
        ]
        rows["tracks"] = connection.exec_driver_sql(
            f"SELECT {', '.join(original_columns)} FROM tracks ORDER BY track_id"
        ).all()
        unrelated_schema = connection.exec_driver_sql(
            """
            SELECT type, name, tbl_name, sql FROM sqlite_schema
            WHERE name NOT IN ('tracks', 'ux_tracks_fingerprint')
            ORDER BY name
            """
        ).all()
    return rows, unrelated_schema


def test_fingerprint_upgrade_downgrade_and_reupgrade_preserve_installation(tmp_path):
    path = tmp_path / "fingerprint-round-trip.sqlite3"
    upgrade_to_revision(path, FINGERPRINT_PREDECESSOR)
    engine = create_sqlite_engine(path)
    healthy = legacy_recording(
        "a.mp3", artist=" ＥＡＧＬＥＳ ", title="Hotel\tCalifornia"
    )
    missing = replace(
        healthy,
        relative_path=Path("b.mp3"),
        title="Other Song",
        metadata_status=MetadataStatus.NEEDS_REVIEW,
        media_status=MediaStatus.MISSING,
        problems=(CatalogProblem(CatalogProblemCode.FILE_MISSING, "Stored missing"),),
    )
    try:
        with engine.begin() as connection:
            connection.exec_driver_sql(
                "INSERT INTO sqlite_sequence VALUES ('tracks', ?)", (2**53,)
            )
        first, second, incomplete, invalid, removed = seed_legacy_tracks(
            engine,
            [
                healthy,
                missing,
                replace(missing, relative_path=Path("c.mp3"), artist=None),
                replace(missing, relative_path=Path("d.mp3"), duration_seconds=0.0004),
                replace(missing, relative_path=Path("e.mp3")),
            ],
        )
        root = create_playlist(engine, "Root")
        middle = create_playlist(engine, "Middle")
        leaf = create_playlist(engine, "Leaf")
        add_tracks_to_playlist(engine, root.playlist_id, [first.track_id])
        add_tracks_to_playlist(
            engine, leaf.playlist_id, [first.track_id, second.track_id]
        )
        playback = GameSettings(40, 35, Decimal("12.25"))
        save_remembered_playback_preferences(engine, playback)
        with Session(engine) as session, session.begin():
            session.add_all(
                [
                    PlaylistInclusionRow(
                        parent_playlist_id=root.playlist_id,
                        child_playlist_id=middle.playlist_id,
                    ),
                    PlaylistInclusionRow(
                        parent_playlist_id=middle.playlist_id,
                        child_playlist_id=leaf.playlist_id,
                    ),
                ]
            )
            session.get(ScoringConfigurationRow, 1).artist_base_score = "25"
            session.get(
                PlaybackPreferenceRow, "remembered"
            ).playlist_id = root.playlist_id
        base = history_snapshot()
        history = replace(
            base,
            selected_playlists=(
                SelectedPlaylistSnapshot(
                    root.playlist_id, root.name, root.created_at, 2
                ),
            ),
            deck_entries=(
                replace(base.deck_entries[0], track_id=first.track_id),
                *base.deck_entries[1:],
            ),
        )
        save_completed_game_history(engine, history)
        with engine.begin() as connection:
            connection.exec_driver_sql(
                "DELETE FROM tracks WHERE track_id = ?", (removed.track_id,)
            )
        original_data = installation_data(engine)
        with engine.connect() as connection:
            original_track_schema = connection.exec_driver_sql(
                "SELECT sql FROM sqlite_schema WHERE name = 'tracks'"
            ).scalar_one()

        for attempt in range(2):
            upgrade_to_revision(path, FINGERPRINT_REVISION)
            assert installation_data(engine) == original_data
            assert list_tracks(engine) == (first, second, incomplete, invalid)
            assert first.track_id == 2**53 + 1
            assert first.fingerprint == "1bad2517c1520cee"
            assert second.fingerprint is not None and not second.is_catalog_eligible
            assert incomplete.fingerprint is invalid.fingerprint is None
            resolution = resolve_playlist(engine, root.playlist_id)
            assert resolution.tracks == (first, second)
            assert resolution.direct_track_ids == (first.track_id,)
            assert [
                (membership.is_direct, membership.inherited_from_child_ids)
                for membership in resolution.provenance
            ] == [
                (True, (middle.playlist_id,)),
                (False, (middle.playlist_id,)),
            ]
            assert (
                get_completed_game_history(engine, history.game_session_id) == history
            )
            assert load_playback_preferences(engine, "remembered") == playback
            with engine.connect() as connection:
                assert (
                    connection.exec_driver_sql("PRAGMA foreign_key_check").all() == []
                )
                assert (
                    connection.exec_driver_sql(
                        "SELECT version_num FROM alembic_version"
                    ).scalar_one()
                    == FINGERPRINT_REVISION
                )
                assert (
                    connection.exec_driver_sql(
                        "SELECT seq FROM sqlite_sequence WHERE name = 'tracks'"
                    ).scalar_one()
                    == removed.track_id
                )

            if attempt == 0:
                command.downgrade(migration_config(path), FINGERPRINT_PREDECESSOR)
                assert installation_data(engine) == original_data
                with engine.connect() as connection:
                    assert (
                        connection.exec_driver_sql("PRAGMA foreign_key_check").all()
                        == []
                    )
                    assert (
                        connection.exec_driver_sql(
                            "SELECT version_num FROM alembic_version"
                        ).scalar_one()
                        == FINGERPRINT_PREDECESSOR
                    )
                    assert (
                        connection.exec_driver_sql(
                            "SELECT sql FROM sqlite_schema WHERE name = 'tracks'"
                        ).scalar_one()
                        == original_track_schema
                    )

        (new_track,) = import_tracks(engine, [legacy_recording("new.mp3", title="New")])
        assert new_track.track_id == removed.track_id + 1
    finally:
        engine.dispose()


def test_fingerprint_round_trip_preserves_empty_catalog_high_water_mark(tmp_path):
    path = tmp_path / "empty-fingerprints.sqlite3"
    upgrade_to_revision(path, FINGERPRINT_PREDECESSOR)
    engine = create_sqlite_engine(path)
    highest_id = 2**53 + 31
    try:
        with engine.begin() as connection:
            connection.exec_driver_sql(
                "INSERT INTO sqlite_sequence VALUES ('tracks', ?)", (highest_id,)
            )
        upgrade_to_revision(path, FINGERPRINT_REVISION)
        assert list_tracks(engine) == ()
        command.downgrade(migration_config(path), FINGERPRINT_PREDECESSOR)
        upgrade_to_revision(path, FINGERPRINT_REVISION)
        (first,) = import_tracks(engine, [legacy_recording("first.mp3")])
        assert first.track_id == highest_id + 1
    finally:
        engine.dispose()


@pytest.mark.parametrize("failure", ["duplicates", "stamp"])
def test_fingerprint_migration_failures_leave_database_intact(tmp_path, failure):
    path = tmp_path / "fingerprint-failure.sqlite3"
    upgrade_to_revision(path, FINGERPRINT_PREDECESSOR)
    engine = create_sqlite_engine(path)
    first = legacy_recording("first.mp3")
    third = legacy_recording("third.mp3", title="Other Song")
    inputs = [first, third]
    if failure == "duplicates":
        inputs.extend(
            [
                replace(first, relative_path=Path("second.mp3"), artist="ｅａｇｌｅｓ"),
                replace(third, relative_path=Path("fourth.mp3"), title=" OTHER  SONG "),
            ]
        )
    try:
        tracks = seed_legacy_tracks(engine, inputs)
        playlist = create_playlist(engine, "Preserve")
        add_tracks_to_playlist(
            engine, playlist.playlist_id, [track.track_id for track in tracks]
        )
        save_completed_game_history(engine, history_snapshot())
        if failure == "stamp":
            with engine.begin() as connection:
                connection.exec_driver_sql(
                    """
                    CREATE TRIGGER reject_fingerprint_stamp BEFORE UPDATE ON alembic_version
                    WHEN NEW.version_num = '0010_track_fingerprints'
                    BEGIN SELECT RAISE(ABORT, 'injected fingerprint stamp failure'); END
                    """
                )
        original_db = path.read_bytes()

        if failure == "duplicates":
            with pytest.raises(
                RuntimeError, match="Duplicate catalog recording fingerprints"
            ) as raised:
                upgrade_database(path)
            message = str(raised.value)
            for track in tracks:
                assert (
                    f"track_id={track.track_id}, relative_path={track.relative_path!r}"
                    in message
                )
                assert format_recording_fingerprint(track.fingerprint) in message
            assert message.count("identical canonical inputs") == 2
            assert "file_size_bytes=15600000" in message
        else:
            with pytest.raises(
                IntegrityError, match="injected fingerprint stamp failure"
            ):
                upgrade_database(path)

        assert path.read_bytes() == original_db
        assert "fingerprint" not in {
            col["name"] for col in inspect(engine).get_columns("tracks")
        }
        assert inspect(engine).get_indexes("tracks") == []
        with engine.connect() as connection:
            assert (
                connection.exec_driver_sql(
                    "SELECT version_num FROM alembic_version"
                ).scalar_one()
                == FINGERPRINT_PREDECESSOR
            )
            assert connection.exec_driver_sql("PRAGMA foreign_key_check").all() == []
    finally:
        engine.dispose()
