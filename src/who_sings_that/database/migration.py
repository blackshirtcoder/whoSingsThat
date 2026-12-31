"""Production Alembic migration and server startup compatibility checks."""

import shutil
import sqlite3
import stat
from contextlib import closing
from os import PathLike
from pathlib import Path
from tempfile import TemporaryDirectory

from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import Engine

from .engine import create_sqlite_engine

PLAYER_REVISION = "0005_player"
DECK_YEAR_REVISION = "0004_deck_release_year"
NEITHER_REVISION = "0003_neither_score"
METADATA_REVISION = "0002_recording_metadata"
BASELINE_REVISION = "0001_wst_production_baseline"


class DatabaseCompatibilityError(RuntimeError):
    """Startup cannot open a supported WST database at the configured path."""


def migration_config() -> Config:
    config = Config()
    migrations = Path(__file__).with_name("migrations")
    config.set_main_option("script_location", str(migrations).replace("%", "%%"))
    return config


def migrate(engine: Engine, config: Config, *, from_revision: str | None = None) -> None:
    """Run DDL, seeds and Alembic stamping in one physical SQLite transaction."""
    with engine.begin() as connection:
        connection.exec_driver_sql("BEGIN IMMEDIATE")
        if from_revision is not None:
            versions = connection.exec_driver_sql(
                "SELECT version_num FROM alembic_version"
            ).scalars().all()
            if versions != [from_revision]:
                raise DatabaseCompatibilityError("Database revision changed during startup. Retry.")
        config.attributes["connection"] = connection
        try:
            command.upgrade(config, "head")
        finally:
            del config.attributes["connection"]


def read_revision(database: sqlite3.Connection) -> str:
    if database.execute(
        "SELECT 1 FROM sqlite_schema WHERE type = 'table' AND name = 'alembic_version'"
    ).fetchone() is None:
        raise DatabaseCompatibilityError("Missing the Alembic version table.")
    rows = database.execute("SELECT version_num FROM alembic_version").fetchall()
    if len(rows) != 1 or not isinstance(rows[0][0], str):
        raise DatabaseCompatibilityError("Expected one production Alembic revision.")
    return rows[0][0]


def verify_schema(database: sqlite3.Connection, scripts: ScriptDirectory) -> None:
    baseline = scripts.get_revision(BASELINE_REVISION).module
    revision = read_revision(database)
    # Reproduce SQLite's exact CREATE TABLE rewrites for each ADD COLUMN.
    with closing(sqlite3.connect(":memory:")) as reference:
        for statement in baseline.SCHEMA:
            reference.execute(statement)
        steps = {
            BASELINE_REVISION: (),
            PLAYER_REVISION: (METADATA_REVISION, NEITHER_REVISION, DECK_YEAR_REVISION, PLAYER_REVISION),
            METADATA_REVISION: (METADATA_REVISION,),
            DECK_YEAR_REVISION: (METADATA_REVISION, NEITHER_REVISION, DECK_YEAR_REVISION),
            NEITHER_REVISION: (METADATA_REVISION, NEITHER_REVISION),
        }
        for step in steps[revision]:
            for sql in scripts.get_revision(step).module.ALTERATIONS:
                reference.execute(sql)
        expected = {
            sql for (sql,) in reference.execute("SELECT sql FROM sqlite_schema WHERE sql IS NOT NULL")
        }
    definitions = {
        sql
        for (sql,) in database.execute("SELECT sql FROM sqlite_schema WHERE sql IS NOT NULL")
    }
    if not expected <= definitions:
        raise DatabaseCompatibilityError("The production schema is incomplete or altered.")


def _inspect_database(path: Path, scripts: ScriptDirectory) -> str:
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as database:
        database.execute("BEGIN")
        revision = read_revision(database)
        if revision in (BASELINE_REVISION, METADATA_REVISION, NEITHER_REVISION, DECK_YEAR_REVISION, PLAYER_REVISION):
            verify_schema(database, scripts)
        return revision


def _inspect_without_recovery_writes(path: Path, scripts: ScriptDirectory) -> str:
    # SQLite can create shared-memory files when reading a WAL database, and
    # recovery of a hot rollback journal requires writes. Inspect a scratch
    # copy in those cases. WST startup assumes exclusive use of its database.
    with path.open("rb") as source:
        header = source.read(20)
    journal = path.with_name(path.name + "-journal")
    wal = path.with_name(path.name + "-wal")
    if header[18:20] != b"\x02\x02" and not journal.exists() and not wal.exists():
        return _inspect_database(path, scripts)

    with TemporaryDirectory(prefix="wst-db-check-") as folder:
        snapshot = Path(folder) / "database.sqlite3"
        shutil.copyfile(path, snapshot)
        for sidecar in (journal, wal):
            if sidecar.exists():
                if not sidecar.is_file():
                    raise DatabaseCompatibilityError(f"Expected a regular SQLite sidecar at {sidecar}.")
                suffix = sidecar.name.removeprefix(path.name)
                shutil.copyfile(sidecar, snapshot.with_name(snapshot.name + suffix))
        # Allow SQLite to recover the private copy before checking its stamp.
        with closing(sqlite3.connect(snapshot)) as database:
            database.execute("PRAGMA schema_version").fetchone()
        return _inspect_database(snapshot, scripts)


def open_database(database_path: str | PathLike[str]) -> Engine:
    """Open an initialized WST database and upgrade recognized production revisions."""
    path = Path(database_path).absolute()
    config = migration_config()
    scripts = ScriptDirectory.from_config(config)
    head = scripts.get_current_head()
    supported = {revision.revision for revision in scripts.walk_revisions()}

    try:
        resolved = path.resolve(strict=True)
        if not stat.S_ISREG(resolved.stat().st_mode):
            raise DatabaseCompatibilityError("Expected a regular SQLite database file.")
        revision = _inspect_without_recovery_writes(resolved, scripts)
        if revision not in supported:
            raise DatabaseCompatibilityError(f"Unsupported Alembic revision {revision!r}.")
    except FileNotFoundError as error:
        raise DatabaseCompatibilityError(
            f"Database {path} is missing. Run wst-init-db \"{path}\" first."
        ) from error
    except (OSError, sqlite3.Error, DatabaseCompatibilityError) as error:
        raise DatabaseCompatibilityError(
            f"Cannot open WST database {path}: {error} "
            "Check the path and permissions or use wst-init-db with a new destination."
        ) from error

    if revision != head:
        # Use a separate migration connection so Alembic can perform future
        # SQLite batch table replacements without runtime FK enforcement.
        migration_engine = create_sqlite_engine(resolved, existing=True, foreign_keys=False)
        try:
            migrate(migration_engine, config, from_revision=revision)
        finally:
            migration_engine.dispose()

    return create_sqlite_engine(resolved, existing=True)
