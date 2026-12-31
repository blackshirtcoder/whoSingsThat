"""Build, verify and atomically publish an empty WST SQLite database."""

import argparse
import os
import sqlite3
import sys
from contextlib import closing
from os import PathLike
from pathlib import Path
from tempfile import mkstemp

from alembic.script import ScriptDirectory
from alembic.util import CommandError
from sqlalchemy.exc import SQLAlchemyError

from .engine import create_sqlite_engine
from .migration import migrate, migration_config, read_revision, verify_schema

_SQLITE_SIDECARS = ("-journal", "-wal", "-shm")


def _existing_sidecars(path: Path) -> list[Path]:
    return [
        sidecar
        for suffix in _SQLITE_SIDECARS
        if os.path.lexists(sidecar := path.with_name(path.name + suffix))
    ]


def _verify_database(path: Path, scripts: ScriptDirectory, head: str) -> None:
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as database:
        if read_revision(database) != head:
            raise RuntimeError(f"Expected Alembic revision {head}.")
        if database.execute("PRAGMA journal_mode").fetchone() != ("delete",):
            raise RuntimeError("Expected a standalone SQLite database in DELETE journal mode.")
        if database.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
            raise RuntimeError("SQLite integrity check failed.")
        if database.execute("PRAGMA foreign_key_check").fetchone() is not None:
            raise RuntimeError("SQLite foreign-key check failed.")

        verify_schema(database, scripts)
        if database.execute(
            "SELECT * FROM playback_preferences ORDER BY kind"
        ).fetchall() != [("factory", "30", "30", "10", None), ("remembered", "30", "30", "10", None)]:
            raise RuntimeError("Expected factory and remembered playback defaults.")
        if database.execute("SELECT * FROM scoring_configuration").fetchall() != [
            (1, "20", "20", "60", "3", "0")
        ]:
            raise RuntimeError("Expected factory scoring configuration.")
        if database.execute("SELECT * FROM catalog_maintenance_state").fetchall() != [(1, None)]:
            raise RuntimeError("Expected initial catalog maintenance state.")

        if database.execute("SELECT * FROM player_settings").fetchall() != [(1, 30)]:
            raise RuntimeError("Expected initial player threshold.")

        for table in (
            "listeners", "listener_sessions", "personal_tracks", "play_receipts",
            "tracks", "playlists", "playlist_tracks", "playlist_inclusions",
            "catalog_problems", "catalog_problem_paths", "catalog_problem_tracks",
            "completed_games", "completed_game_playlists", "completed_game_participants",
            "completed_game_deck_entries", "completed_game_songmaster_events", "sqlite_sequence",
        ):
            if database.execute(f"SELECT 1 FROM {table} LIMIT 1").fetchone() is not None:
                raise RuntimeError(f"Expected an empty {table} table.")

    if _existing_sidecars(path):
        raise RuntimeError("Temporary database still has SQLite sidecar files.")


def initialize_database(database_path: str | PathLike[str]) -> str:
    """Publish a verified database at a new path and return its Alembic revision."""
    raw_path = os.fspath(database_path)
    if os.path.basename(raw_path) in {"", ".", ".."} or "\x00" in raw_path:
        raise ValueError("Specify a valid database filename, without a trailing slash.")
    path = Path(raw_path).absolute()
    if os.path.lexists(path):
        raise FileExistsError(f"Destination already exists: {path}. Choose a new path.")

    config = migration_config()
    scripts = ScriptDirectory.from_config(config)
    head = scripts.get_current_head()
    if head is None:
        raise RuntimeError("No production migration head is installed.")
    # A requested filename in the normal scratch namespace must not double
    # as a temporary database or any of its SQLite sidecars.
    prefix = ".wst-init_alt-" if path.name.startswith(".wst-init-") else ".wst-init-"
    try:
        descriptor, name = mkstemp(prefix=prefix, suffix=".sqlite3", dir=path.parent)
    except (FileNotFoundError, NotADirectoryError) as error:
        raise ValueError(f"Create a parent directory at {path.parent} first.") from error
    except PermissionError as error:
        raise PermissionError(f"Need write and search permissions in {path.parent}.") from error

    temporary = Path(name)
    try:
        os.close(descriptor)
        engine = create_sqlite_engine(temporary, existing=True)
        try:
            migrate(engine, config)
        finally:
            engine.dispose()
        _verify_database(temporary, scripts, head)

        # link() publishes the verified inode or fails if any entry occupies
        # the final name, including a symlink. Both names share a filesystem.
        if sidecars := _existing_sidecars(path):
            raise FileExistsError(f"SQLite companion file already exists: {sidecars[0]}. Choose a new path.")
        try:
            os.link(temporary, path)
        except FileExistsError as error:
            raise FileExistsError(f"Destination already exists: {path}. Choose a new path.") from error
    finally:
        for suffix in (*_SQLITE_SIDECARS, ""):
            owned_file = temporary.with_name(temporary.name + suffix)
            try:
                owned_file.unlink(missing_ok=True)
            except OSError as error:
                print(f"wst-init-db: Could not remove {owned_file}: {error}", file=sys.stderr)

    return head


def main() -> int:
    parser = argparse.ArgumentParser(
        prog="wst-init-db", description="Create an empty WST database at a new path.",
        allow_abbrev=False,
    )
    parser.add_argument("database_path", metavar="DATABASE_PATH")
    args = parser.parse_args()
    try:
        revision = initialize_database(args.database_path)
    except KeyboardInterrupt:
        print(f"wst-init-db: Initialization interrupted for {args.database_path!r}.", file=sys.stderr)
        return 130
    except (OSError, ValueError, RuntimeError, sqlite3.Error, CommandError, SQLAlchemyError) as error:
        print(f"wst-init-db: Initialization failed for {args.database_path!r}: {error}", file=sys.stderr)
        return 1
    print(f"Initialized WST database at {Path(args.database_path).absolute()} (revision {revision}).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
