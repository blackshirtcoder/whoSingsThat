from dataclasses import replace
from decimal import Decimal

import pytest
from alembic import command
from sqlalchemy import CheckConstraint, inspect
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from test_database_catalog_problems import FIRST_COMPLETION, PROBLEM
from test_database_fingerprint_migration import legacy_recording
from test_database_history import (
    history_snapshot,
    migration_config,
    save_legacy_history,
    upgrade_to_revision,
)

from who_sings_that.catalog import CatalogProblem, CatalogProblemCode, MediaStatus
from who_sings_that.database import (
    add_tracks_to_playlist,
    create_playlist,
    create_sqlite_engine,
    import_tracks,
)
from who_sings_that.database.catalog_problems import (
    add_problem,
    get_maintenance_state,
    list_problems,
    set_last_successful_reconciliation_at,
)
from who_sings_that.database.models import (
    CatalogMaintenanceStateRow,
    CatalogProblemPathRow,
    CatalogProblemRow,
    CatalogProblemTrackRow,
    PlaybackPreferenceRow,
    PlaylistInclusionRow,
    ScoringConfigurationRow,
)
from who_sings_that.database.playback_preferences import (
    save_remembered_playback_preferences,
)
from who_sings_that.domain import GameSettings

PREDECESSOR = "0010_track_fingerprints"
REVISION = "0011_catalog_problems"
PROBLEM_MODELS = (
    CatalogProblemRow,
    CatalogProblemTrackRow,
    CatalogProblemPathRow,
    CatalogMaintenanceStateRow,
)
PROBLEM_TABLES = {model.__tablename__ for model in PROBLEM_MODELS}


@pytest.fixture
def installation(tmp_path):
    path = tmp_path / "0010.sqlite3"
    upgrade_to_revision(path, PREDECESSOR)
    engine = create_sqlite_engine(path)
    try:
        with engine.begin() as connection:
            connection.exec_driver_sql(
                "INSERT INTO sqlite_sequence VALUES ('tracks', ?)", (2**53,)
            )
        first, second, removed = import_tracks(
            engine,
            [
                legacy_recording("first.mp3"),
                replace(
                    legacy_recording("second.mp3", title="Second"),
                    media_status=MediaStatus.MISSING,
                    problems=(
                        CatalogProblem(CatalogProblemCode.FILE_MISSING, "Missing"),
                    ),
                ),
                legacy_recording("removed.mp3", title="Removed"),
            ],
        )
        parent = create_playlist(engine, "Parent")
        child = create_playlist(engine, "Child")
        add_tracks_to_playlist(engine, parent.playlist_id, [first.track_id])
        add_tracks_to_playlist(engine, child.playlist_id, [second.track_id])
        save_remembered_playback_preferences(
            engine, GameSettings(40, 35, Decimal("12.25"))
        )
        save_legacy_history(engine, history_snapshot())
        with Session(engine) as session, session.begin():
            session.add(
                PlaylistInclusionRow(
                    parent_playlist_id=parent.playlist_id,
                    child_playlist_id=child.playlist_id,
                )
            )
            session.get(ScoringConfigurationRow, 1).artist_base_score = "25"
            session.get(
                PlaybackPreferenceRow, "remembered"
            ).playlist_id = parent.playlist_id
            session.connection().exec_driver_sql(
                "DELETE FROM tracks WHERE track_id = ?", (removed.track_id,)
            )
        yield path, engine, first, removed.track_id
    finally:
        engine.dispose()


def existing_data(engine):
    """Snapshot every existing application table, schema object, and sequence."""
    with engine.connect() as connection:
        tables = (
            set(inspect(connection).get_table_names())
            - PROBLEM_TABLES
            - {"alembic_version"}
        )
        rows = {
            table: connection.exec_driver_sql(
                f'SELECT * FROM "{table}" ORDER BY rowid'
            ).all()
            for table in tables
        }
        schema = [
            row
            for row in connection.exec_driver_sql(
                "SELECT type, name, tbl_name, sql FROM sqlite_schema ORDER BY name"
            )
            if row.tbl_name not in PROBLEM_TABLES
        ]
        sequences = dict(
            connection.exec_driver_sql("SELECT name, seq FROM sqlite_sequence").all()
        )
        sequences.pop("catalog_problems", None)
        return rows, schema, sequences


def assert_revision_and_integrity(engine, revision):
    with engine.connect() as connection:
        assert (
            connection.exec_driver_sql(
                "SELECT version_num FROM alembic_version"
            ).scalar_one()
            == revision
        )
        assert connection.exec_driver_sql("PRAGMA integrity_check").scalar_one() == "ok"
        assert connection.exec_driver_sql("PRAGMA foreign_key_check").all() == []


def assert_schema_matches_orm(engine):
    inspector = inspect(engine)
    for model in PROBLEM_MODELS:
        table = model.__table__
        name = table.name
        assert [
            (column["name"], str(column["type"]), column["nullable"], column["default"])
            for column in inspector.get_columns(name)
        ] == [
            (column.name, str(column.type), column.nullable, None)
            for column in table.columns
        ]
        assert inspector.get_pk_constraint(name)["constrained_columns"] == list(
            table.primary_key.columns.keys()
        )
        assert {
            check["name"]: " ".join(check["sqltext"].split())
            for check in inspector.get_check_constraints(name)
        } == {
            check.name: " ".join(str(check.sqltext).split())
            for check in table.constraints
            if isinstance(check, CheckConstraint)
        }
        assert {
            (
                tuple(key["constrained_columns"]),
                key["referred_table"],
                tuple(key["referred_columns"]),
                key["options"].get("ondelete"),
            )
            for key in inspector.get_foreign_keys(name)
        } == {
            (
                (key.parent.name,),
                key.column.table.name,
                (key.column.name,),
                key.ondelete,
            )
            for key in table.foreign_keys
        }
        assert {
            (index["name"], tuple(index["column_names"]), bool(index["unique"]))
            for index in inspector.get_indexes(name)
        } == {
            (index.name, tuple(index.columns.keys()), bool(index.unique))
            for index in table.indexes
        }

    with engine.connect() as connection:
        sql = connection.exec_driver_sql(
            "SELECT sql FROM sqlite_schema WHERE name = 'catalog_problems'"
        ).scalar_one()
        assert "problem_id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT" in sql
        assert CatalogProblemRow.__table__.dialect_options["sqlite"]["autoincrement"]
        plan = connection.exec_driver_sql(
            "EXPLAIN QUERY PLAN SELECT problem_id FROM catalog_problem_tracks WHERE track_id = ?",
            (2**53 + 1,),
        ).all()
        assert any("ix_catalog_problem_tracks_track_id" in row.detail for row in plan)
        plan = connection.exec_driver_sql(
            "EXPLAIN QUERY PLAN SELECT problem_id FROM catalog_problem_paths WHERE relative_path = ?",
            ("test.mp3",),
        ).all()
        assert any(
            "ix_catalog_problem_paths_relative_path" in row.detail for row in plan
        )


def assert_initial_collection(engine):
    with engine.connect() as connection:
        for name in PROBLEM_TABLES - {"catalog_maintenance_state"}:
            assert connection.exec_driver_sql(f"SELECT * FROM {name}").all() == []
        assert connection.exec_driver_sql(
            "SELECT * FROM catalog_maintenance_state"
        ).all() == [(1, None)]
        assert (
            connection.exec_driver_sql(
                "SELECT seq FROM sqlite_sequence WHERE name = 'catalog_problems'"
            ).all()
            == []
        )
    with Session(engine) as session:
        assert list_problems(session) == ()
        assert get_maintenance_state(session).last_successful_reconciliation_at is None


def test_upgrade_downgrade_and_reupgrade_preserve_existing_data(installation):
    path, engine, track, high_water = installation
    original = existing_data(engine)
    assert track.track_id == 2**53 + 1
    assert track.fingerprint
    assert original[2]["tracks"] == high_water

    upgrade_to_revision(path, REVISION)
    assert_revision_and_integrity(engine, REVISION)
    assert_schema_matches_orm(engine)
    assert_initial_collection(engine)
    assert existing_data(engine) == original

    with Session(engine) as session, session.begin():
        add_problem(
            session,
            replace(
                PROBLEM,
                track_ids=frozenset({track.track_id}),
                relative_paths=frozenset({"extra.mp3"}),
                resolution_data={"candidate": "extra.mp3"},
            ),
        )
        set_last_successful_reconciliation_at(session, FIRST_COMPLETION)

    command.downgrade(migration_config(path), PREDECESSOR)
    assert_revision_and_integrity(engine, PREDECESSOR)
    assert PROBLEM_TABLES.isdisjoint(inspect(engine).get_table_names())
    with engine.connect() as connection:
        assert (
            connection.exec_driver_sql(
                "SELECT seq FROM sqlite_sequence WHERE name = 'catalog_problems'"
            ).all()
            == []
        )
    assert existing_data(engine) == original

    upgrade_to_revision(path, REVISION)
    assert_revision_and_integrity(engine, REVISION)
    assert_schema_matches_orm(engine)
    assert_initial_collection(engine)
    assert existing_data(engine) == original
    (new_track,) = import_tracks(engine, [legacy_recording("new.mp3", title="New")])
    assert new_track.track_id == high_water + 1


@pytest.mark.parametrize("direction", ["upgrade", "downgrade"])
def test_stamp_failure_rolls_back_schema_data_sequences_and_revision(
    installation, direction
):
    path, engine, track, _ = installation
    if direction == "downgrade":
        upgrade_to_revision(path, REVISION)
        with Session(engine) as session, session.begin():
            add_problem(
                session,
                replace(
                    PROBLEM,
                    track_ids=frozenset({track.track_id}),
                    relative_paths=frozenset({"x.mp3"}),
                ),
            )
            set_last_successful_reconciliation_at(session, FIRST_COMPLETION)

    with engine.begin() as connection:
        connection.exec_driver_sql(
            """
            CREATE TRIGGER reject_revision_stamp BEFORE UPDATE ON alembic_version
            BEGIN SELECT RAISE(ABORT, 'injected catalog problems stamp failure'); END
            """
        )
    original = path.read_bytes()

    with pytest.raises(IntegrityError, match="injected catalog problems stamp failure"):
        if direction == "upgrade":
            upgrade_to_revision(path, REVISION)
        else:
            command.downgrade(migration_config(path), PREDECESSOR)

    assert path.read_bytes() == original
    assert_revision_and_integrity(
        engine, PREDECESSOR if direction == "upgrade" else REVISION
    )
