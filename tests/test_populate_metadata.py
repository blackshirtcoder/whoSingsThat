import sqlite3
from contextlib import closing, nullcontext
from unittest.mock import Mock, call

import pytest
import test_reconciliation_discovery
from alembic import command
from test_catalog_metadata import write_test_mp3

from tools import wxclock_backup
from who_sings_that.catalog import recording_metadata
from who_sings_that.catalog.reconciliation import MetadataProgress, reconcile_catalog
from who_sings_that.database import create_sqlite_engine, list_tracks
from who_sings_that.database.migration import (
    BASELINE_REVISION,
    DECK_YEAR_REVISION,
    METADATA_REVISION,
    migration_config,
    open_database,
)

migrated_library = test_reconciliation_discovery.library


def test_existing_catalog_upgrade_and_backup(tmp_path):
    path = tmp_path / "old.db"
    engine = create_sqlite_engine(path)
    with engine.begin() as connection:
        config = migration_config()
        config.attributes["connection"] = connection
        command.upgrade(config, BASELINE_REVISION)
        connection.exec_driver_sql("""
            INSERT INTO tracks (created_at, relative_path, artist, title, duration_seconds,
                                file_size_bytes, metadata_source, metadata_status, media_status)
            VALUES ('2026-01-01T00:00:00Z', 'Rock/A - B.mp3', 'A', 'B', 20, 100,
                    'filename', 'complete', 'valid')
        """)
    engine.dispose()
    assert wxclock_backup.inventory(path)["revision"] == BASELINE_REVISION
    engine = open_database(path)
    (track,) = list_tracks(engine)
    engine.dispose()
    assert (track.track_id, track.artist, track.title) == (1, "A", "B")
    assert track.release_year is track.sung_language is track.artist_country is None
    assert track.is_catalog_eligible and not track.problems
    assert wxclock_backup.inventory(path)["revision"] == DECK_YEAR_REVISION
    with closing(sqlite3.connect(path, autocommit=True)) as db:
        db.execute("UPDATE alembic_version SET version_num = ?", (BASELINE_REVISION,))
    with pytest.raises(wxclock_backup.Refused, match="wrong revision"):
        wxclock_backup.inventory(path)


def test_partial_results_retries_and_relocation(migrated_library, monkeypatch):
    engine, root = migrated_library
    rock = root / "Rock/Sub/A - One.mp3"
    write_test_mp3(rock, artist="A", title="One")
    write_test_mp3(root / "Country/B - Two.mp3", artist="B", title="Two")
    write_test_mp3(root / "Other/C - Three.mp3", artist="C", title="Three")
    lookup = Mock(
        side_effect=[
            {"year": 1981, "sungLanguage": "eng,deu", "artistCountry": None},
            {"year": None, "sungLanguage": "zxx", "artistCountry": "US"},
            {"year": 1999, "sungLanguage": "eng", "artistCountry": "IE"},
            {"year": None, "sungLanguage": None, "artistCountry": None},
            {"year": 2000, "sungLanguage": None, "artistCountry": None},
            {"year": 2000, "sungLanguage": None, "artistCountry": None},
        ]
    )
    monkeypatch.setattr(recording_metadata, "open_lookup", lambda: nullcontext(lookup))
    progress = []
    first = reconcile_catalog(engine, root, on_progress=progress.append)
    assert first.summary.outstanding_problems == 0
    assert first.metadata.updated == first.metadata.incomplete == 2
    assert [p.fraction for p in progress if isinstance(p, MetadataProgress)] == [0, 0.5]
    second = reconcile_catalog(engine, root)
    assert second.metadata.updated == second.metadata.incomplete == 1
    write_test_mp3(root / "Rock/D - Four.mp3", artist="D", title="Four")
    rock.rename(root / "Rock/A - One.mp3")
    third = reconcile_catalog(engine, root)
    assert third.summary.relocated == 1 and third.summary.outstanding_problems == 0
    assert lookup.call_args_list == [
        call(artist="A", title="One", collection="rock"),
        call(artist="B", title="Two", collection="country"),
    ] * 2 + [
        call(artist="B", title="Two", collection="country"),
        call(artist="D", title="Four", collection="rock"),
    ]
    tracks = list_tracks(engine)
    assert all(t.is_catalog_eligible and not t.problems for t in tracks)
    assert [(t.release_year, t.sung_language, t.artist_country) for t in tracks] == [
        (2000, "zxx", "US"),
        (None, None, None),
        (1981, "eng,deu", "IE"),
        (2000, None, None),
    ]


def test_provider_failures_leave_successful_reconciliation(
    migrated_library, monkeypatch, tmp_path
):
    engine, root = migrated_library
    write_test_mp3(root / "Rock/A - One.mp3", artist="A", title="One")
    write_test_mp3(root / "Country/B - Two.mp3", artist="B", title="Two")
    monkeypatch.setattr(recording_metadata, "PROVIDER", tmp_path)
    first = reconcile_catalog(engine, root)
    assert first.metadata.interrupted and first.metadata.incomplete == 2
    assert (
        first.summary.newly_cataloged == 2 and first.summary.outstanding_problems == 0
    )
    (tmp_path / "lookupSong.py").write_text("""
import sqlite3
def openDb(path):
    assert path.name == 'musicbrainz.sqlite'
    return sqlite3.connect(':memory:')
def lookupSong(conn, *, artist, title, collection):
    if artist == 'A':
        raise RuntimeError('failed lookup')
    return {'year': 1955, 'sungLanguage': 'eng', 'artistCountry': 'US'}
""")
    second = reconcile_catalog(engine, root)
    assert second.metadata.failed == second.metadata.updated == 1
    assert not second.metadata.interrupted and second.summary.outstanding_problems == 0
    assert [t.release_year for t in list_tracks(engine)] == [1955, None]
    assert all(t.is_catalog_eligible for t in list_tracks(engine))


def test_metadata_revision_upgrades_snapshot_defaults_without_rewriting_history(tmp_path):
    path = tmp_path / "dbx09.db"
    engine = create_sqlite_engine(path)
    with engine.begin() as connection:
        config = migration_config()
        config.attributes["connection"] = connection
        command.upgrade(config, METADATA_REVISION)
        connection.exec_driver_sql("UPDATE scoring_configuration SET artist_base_score = '32'")
        for index, multiplier in enumerate([None, "3.0"]):
            connection.exec_driver_sql("""
                INSERT INTO completed_games (
                    game_id, created_at, ended_at, end_reason, playback_offset_seconds,
                    playback_duration_seconds, speed_bonus_plateau_percent, history_hash,
                    artist_base_score, title_base_score, both_base_score, maximum_score_multiplier
                ) VALUES (?, '2026-12-01', '2026-12-02', 'songmaster_ended_game',
                          30, 30, '10', ?, ?, ?, ?, ?)
            """, (str(index) * 36, str(index) * 64, *([20, 20, 60] if multiplier else [None]*3), multiplier))
    engine.dispose()
    assert wxclock_backup.inventory(path)["revision"] == METADATA_REVISION
    engine = open_database(path)
    with engine.connect() as connection:
        assert connection.exec_driver_sql(
            "SELECT artist_base_score, neither_base_score FROM scoring_configuration"
        ).one() == ("32", "0")
        assert connection.exec_driver_sql(
            "SELECT history_hash, neither_base_score FROM completed_games ORDER BY game_id"
        ).all() == [("0"*64, None), ("1"*64, 0)]
    engine.dispose()
    assert wxclock_backup.inventory(path)["revision"] == DECK_YEAR_REVISION


def test_retry_after_timeout_preserves_manual_fields(migrated_library, monkeypatch):
    engine, root = migrated_library
    write_test_mp3(root / "Ragtime/A - One.mp3", artist="A", title="One")
    lookup = Mock(side_effect=[
        TimeoutError(),
        {"year": 1902, "sungLanguage": "eng", "artistCountry": "US", "rawGenres": ["jazz"]},
    ])
    monkeypatch.setattr(recording_metadata, "open_lookup", lambda: nullcontext(lookup))
    ticks = iter([0, 30, 31, 32])
    monkeypatch.setattr(recording_metadata, "monotonic", lambda: next(ticks))
    first = reconcile_catalog(engine, root)
    assert first.metadata.failed == first.metadata.lookups_at_least_30s == 1
    assert first.metadata.incomplete == 1
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "UPDATE tracks SET release_year = 1899, sung_language = 'zxx'"
        )
    retry = reconcile_catalog(engine, root)
    assert retry.metadata.updated == 1
    assert retry.metadata.incomplete == retry.metadata.lookups_at_least_30s == 0
    (track,) = list_tracks(engine)
    assert (track.release_year, track.sung_language, track.artist_country) == (1899, "zxx", "US")
    assert reconcile_catalog(engine, root).metadata.total == 0
    assert lookup.call_count == 2
