
from sqlalchemy import CheckConstraint, inspect
from sqlalchemy.orm import Session

from who_sings_that.database import (
    create_sqlite_engine,
)
from who_sings_that.database.catalog_problems import (
    get_maintenance_state,
    list_problems,
)
from who_sings_that.database.initialize import initialize_database
from who_sings_that.database.models import (
    CatalogMaintenanceStateRow,
    CatalogProblemPathRow,
    CatalogProblemRow,
    CatalogProblemTrackRow,
)

PROBLEM_MODELS = (
    CatalogProblemRow,
    CatalogProblemTrackRow,
    CatalogProblemPathRow,
    CatalogMaintenanceStateRow,
)
PROBLEM_TABLES = {model.__tablename__ for model in PROBLEM_MODELS}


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




def test_baseline_catalog_problem_schema_indexes_and_initial_state(tmp_path):
    path = tmp_path / "catalog.sqlite3"
    revision = initialize_database(path)
    engine = create_sqlite_engine(path)
    try:
        assert_revision_and_integrity(engine, revision)
        assert_schema_matches_orm(engine)
        assert_initial_collection(engine)
    finally:
        engine.dispose()
