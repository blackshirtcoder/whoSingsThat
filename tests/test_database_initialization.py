"""Verify initializer failure boundaries and startup compatibility."""

import os
import selectors
import shutil
import sqlite3
import subprocess
import sys
from contextlib import closing, contextmanager
from pathlib import Path

import pytest
from alembic.config import Config
from sqlalchemy import event

from who_sings_that.database import initialize, migration
from who_sings_that.database.initialize import initialize_database
from who_sings_that.database.migration import (
    BASELINE_REVISION,
    DECK_YEAR_REVISION,
    DatabaseCompatibilityError,
)
from who_sings_that.web import ServerSettings, create_app

_PAUSED_INITIALIZER = """
import os
import sys

from sqlalchemy import Engine, event
from who_sings_that.database import initialize

def pause(value):
    print(value, flush=True)
    if not sys.stdin.readline():
        raise RuntimeError("Lost the test process")

stage = sys.argv[1]
if stage == "stamp":
    @event.listens_for(Engine, "before_cursor_execute")
    def pause_before_stamp(connection, cursor, statement, parameters, context, executemany):
        if statement.startswith("INSERT INTO alembic_version"):
            pause("stamping")
else:
    link = os.link
    def pause_at_publish(source, destination):
        if stage == "published":
            link(source, destination)
        pause(source.stat().st_ino)
        if stage == "unpublished":
            link(source, destination)
    initialize.os.link = pause_at_publish

sys.argv = ["wst-init-db", sys.argv[2]]
raise SystemExit(initialize.main())
"""


@contextmanager
def paused_initializer(path, stage):
    with subprocess.Popen(
        [sys.executable, "-c", _PAUSED_INITIALIZER, stage, str(path)],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    ) as process:
        try:
            with selectors.DefaultSelector() as selector:
                selector.register(process.stdout, selectors.EVENT_READ)
                assert selector.select(timeout=15), "Initializer did not reach checkpoint"
                checkpoint = process.stdout.readline().strip()
            assert checkpoint, process.stderr.read()
            yield process, checkpoint
        finally:
            if process.poll() is None:
                process.kill()
                process.wait(timeout=15)


def assert_healthy(path, revision=DECK_YEAR_REVISION):
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as database:
        assert database.execute("SELECT version_num FROM alembic_version").fetchall() == [
            (revision,)
        ]
        assert database.execute("PRAGMA journal_mode").fetchone() == ("delete",)
        assert database.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        assert database.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize("kind", ["file", "directory", "symlink", "dangling", "fifo"])
def test_existing_destination_is_left_alone(tmp_path, kind):
    path = tmp_path / "target"
    referent = tmp_path / "referent"
    if kind == "file":
        path.write_bytes(b"unrelated")
    elif kind == "directory":
        path.mkdir()
    elif kind in {"symlink", "dangling"}:
        if kind == "symlink":
            referent.write_bytes(b"unrelated")
        path.symlink_to(referent)
    else:
        os.mkfifo(path)
    original = path.lstat()
    with pytest.raises(FileExistsError, match="already exists"):
        initialize_database(path)
    assert path.lstat() == original
    if kind == "file":
        assert path.read_bytes() == b"unrelated"
    elif kind == "symlink":
        assert referent.read_bytes() == b"unrelated"
    elif kind == "dangling":
        assert not referent.exists()
    assert not list(tmp_path.glob(".wst-init-*"))


def test_cli_requires_a_path_and_supports_literal_special_characters(tmp_path):
    command = [sys.executable, "-m", "who_sings_that.database.initialize"]
    env = {key: value for key, value in os.environ.items() if not key.startswith("WST_")}
    missing = subprocess.run(command, cwd=tmp_path, env=env, capture_output=True, text=True, check=False)
    assert missing.returncode == 2
    assert "DATABASE_PATH" in missing.stderr
    assert not list(tmp_path.iterdir())

    path = tmp_path / "test ' # ? %.sqlite3"
    result = subprocess.run(
        [*command, path.name], cwd=tmp_path, env=env, capture_output=True, text=True, check=False
    )
    assert result.returncode == 0, result.stderr
    assert str(path) in result.stdout
    assert DECK_YEAR_REVISION in result.stdout
    assert result.stderr == ""
    assert list(tmp_path.iterdir()) == [path]
    assert_healthy(path)

    result = subprocess.run(
        [*command, path.name], cwd=tmp_path, env=env, capture_output=True, text=True, check=False
    )
    assert result.returncode == 1
    assert "already exists" in result.stderr


@pytest.mark.parametrize("parent_kind", ["missing", "file", "unwritable"])
def test_unusable_parent_has_actionable_error(tmp_path, parent_kind):
    parent = tmp_path / "parent"
    if parent_kind == "file":
        parent.touch()
    elif parent_kind == "unwritable":
        parent.mkdir(mode=0o500)
        if os.access(parent, os.W_OK):
            pytest.skip("The test account can write to a read-only directory")
    expected = "write and search permissions" if parent_kind == "unwritable" else "parent directory"
    with pytest.raises((ValueError, PermissionError), match=expected):
        initialize_database(parent / "target.sqlite3")
    assert not (parent / "target.sqlite3").exists()


@pytest.mark.parametrize("name", ["target.sqlite3/", "target/.", "target/..", "target\x00.sqlite3"])
def test_invalid_filename_is_rejected(tmp_path, name):
    with pytest.raises(ValueError, match="filename"):
        initialize_database(f"{tmp_path}/{name}")
    assert not list(tmp_path.iterdir())


def test_stamp_failure_rolls_back_schema_and_seeds_then_allows_retry(tmp_path, monkeypatch):
    path = tmp_path / "target.sqlite3"
    create_engine = initialize.create_sqlite_engine
    migrate = initialize.migrate

    def failing_engine(*args, **kwargs):
        engine = create_engine(*args, **kwargs)

        @event.listens_for(engine, "before_cursor_execute")
        def fail_stamp(connection, cursor, statement, parameters, context, executemany):
            if statement.startswith("INSERT INTO alembic_version"):
                assert cursor.connection.in_transaction
                assert cursor.connection.execute(
                    "SELECT COUNT(*) FROM playback_preferences"
                ).fetchone() == (2,)
                raise RuntimeError("injected stamp failure")

        return engine

    def verify_rollback(engine, config):
        try:
            migrate(engine, config)
        except RuntimeError:
            with engine.connect() as connection:
                assert connection.exec_driver_sql("SELECT name FROM sqlite_schema").all() == []
            raise

    with monkeypatch.context() as patch:
        patch.setattr(initialize, "create_sqlite_engine", failing_engine)
        patch.setattr(initialize, "migrate", verify_rollback)
        with pytest.raises(RuntimeError, match="injected stamp failure"):
            initialize_database(path)
    assert not list(tmp_path.iterdir())
    initialize_database(path)
    assert_healthy(path)


@pytest.mark.parametrize("boundary", ["verification", "publication"])
def test_failure_after_migration_cleans_only_owned_files_and_allows_retry(
    tmp_path, monkeypatch, boundary
):
    path = tmp_path / "target.sqlite3"
    other = tmp_path / ".wst-init-unrelated.sqlite3"
    other.write_bytes(b"other invocation")

    def fail_verification(temporary, scripts, head):
        assert_healthy(temporary)
        raise RuntimeError("injected verification failure")

    def fail_publication(temporary, destination):
        assert_healthy(temporary)
        assert destination == path
        raise OSError("injected publication failure")

    with monkeypatch.context() as patch:
        if boundary == "verification":
            patch.setattr(initialize, "_verify_database", fail_verification)
        else:
            patch.setattr(os, "link", fail_publication)
        with pytest.raises((RuntimeError, OSError), match=f"injected {boundary} failure"):
            initialize_database(path)
    assert list(tmp_path.iterdir()) == [other]
    assert other.read_bytes() == b"other invocation"
    initialize_database(path)
    assert_healthy(path)


@pytest.mark.parametrize("stage", ["stamp", "unpublished", "published"])
def test_sigkill_at_initialization_boundaries(tmp_path, stage):
    path = tmp_path / "target.sqlite3"
    with paused_initializer(path, stage) as (process, _):
        assert path.is_file() == (stage == "published")
        process.kill()
        assert process.wait(timeout=15) == -9

    orphan, = tmp_path.glob(".wst-init-*.sqlite3")
    if stage == "published":
        assert_healthy(path)
        assert path.stat().st_ino == orphan.stat().st_ino
        with pytest.raises(FileExistsError):
            initialize_database(path)
    else:
        assert not path.exists()
        initialize_database(path)
        assert_healthy(path)
    assert orphan.is_file()


def test_concurrent_initializers_publish_exactly_one_database(tmp_path):
    path = tmp_path / "target.sqlite3"
    with (
        paused_initializer(path, "unpublished") as (first, first_inode),
        paused_initializer(path, "unpublished") as (second, second_inode),
    ):
        assert first_inode != second_inode
        assert not path.exists()
        for process in (first, second):
            process.stdin.write("publish\n")
            process.stdin.flush()
        first_output = first.communicate(timeout=15)
        second_output = second.communicate(timeout=15)
        assert sorted([first.returncode, second.returncode]) == [0, 1]
        winner, loser, inode = (
            (first_output, second_output, first_inode)
            if first.returncode == 0
            else (second_output, first_output, second_inode)
        )
        assert "Initialized WST database" in winner[0]
        assert "already exists" in loser[1]
        assert path.stat().st_ino == int(inode)
    assert list(tmp_path.iterdir()) == [path]
    assert_healthy(path)



def test_existing_sqlite_companion_prevents_publication(tmp_path):
    path = tmp_path / "target.sqlite3"
    companion = tmp_path / "target.sqlite3-journal"
    companion.write_bytes(b"unrelated journal")
    with pytest.raises(FileExistsError, match="companion file already exists"):
        initialize_database(path)
    assert list(tmp_path.iterdir()) == [companion]
    assert companion.read_bytes() == b"unrelated journal"


def test_concurrently_created_dangling_symlink_is_never_followed(tmp_path):
    path = tmp_path / "target.sqlite3"
    referent = tmp_path / "unrelated"
    with paused_initializer(path, "unpublished") as (process, _):
        path.symlink_to(referent)
        _, stderr = process.communicate(input="publish\n", timeout=15)
        assert process.returncode == 1
        assert "already exists" in stderr
    assert path.readlink() == referent
    assert not referent.exists()
    assert list(tmp_path.iterdir()) == [path]


@pytest.mark.asyncio
@pytest.mark.parametrize("kind", [
    "missing", "directory", "empty", "non_sqlite", "uninitialized", "retired",
    "unknown", "spoofed_baseline", "altered_baseline", "clean_wal", "pending_wal",
])
async def test_failed_server_start_preserves_target_and_surroundings(tmp_path, kind):
    path = tmp_path / "target.sqlite3"
    (tmp_path / "unrelated").write_bytes(b"keep")
    with closing(sqlite3.connect(":memory:" if kind in {
        "missing", "directory", "empty", "non_sqlite", "altered_baseline"
    } else path, autocommit=True)) as database:
        if kind == "directory":
            path.mkdir()
        elif kind == "empty":
            path.touch()
        elif kind == "non_sqlite":
            path.write_bytes(b"not SQLite")
        elif kind == "altered_baseline":
            initialize_database(path)
            with closing(sqlite3.connect(path, autocommit=True)) as edited:
                edited.execute("DROP INDEX ux_tracks_fingerprint")
        elif kind != "missing":
            database.execute("CREATE TABLE unrelated (value TEXT)")
            if kind != "uninitialized":
                database.execute("CREATE TABLE alembic_version (version_num TEXT)")
                revision = {
                    "retired": "0012_scoring_snapshots", "spoofed_baseline": BASELINE_REVISION,
                }.get(kind, "other")
                database.execute("INSERT INTO alembic_version VALUES (?)", (revision,))
            if kind in {"clean_wal", "pending_wal"}:
                assert database.execute("PRAGMA journal_mode=WAL").fetchone() == ("wal",)
                database.execute("INSERT INTO unrelated VALUES ('in WAL')")
                if kind == "clean_wal":
                    database.close()

        def snapshot():
            return {
                entry.name: entry.read_bytes() if entry.is_file() else None
                for entry in tmp_path.iterdir()
            }

        before = snapshot()
        settings = ServerSettings(database_path=path)
        app = create_app(settings)
        with pytest.raises(DatabaseCompatibilityError, match="wst-init-db"):
            async with app.router.lifespan_context(app):
                pytest.fail("Incompatible database started the application")
        assert snapshot() == before


@pytest.mark.asyncio
async def test_recognized_future_production_upgrade_preserves_data(tmp_path, monkeypatch):
    database_path = tmp_path / "production.sqlite3"
    initialize_database(database_path)
    with closing(sqlite3.connect(database_path, autocommit=True)) as database:
        database.execute("UPDATE scoring_configuration SET title_base_score = '42'")

    source = Path(migration.__file__).with_name("migrations")
    directory = tmp_path / "migrations"
    shutil.copytree(source, directory, ignore=shutil.ignore_patterns("__pycache__"))
    (directory / "versions" / "0005_example.py").write_text(
        '''from alembic import op

revision = "0005_example"
down_revision = "0004_deck_release_year"

def upgrade():
    op.execute("CREATE TABLE future_feature (id INTEGER PRIMARY KEY)")
'''
    )

    def future_config():
        config = Config()
        config.set_main_option("script_location", str(directory))
        return config

    monkeypatch.setattr(migration, "migration_config", future_config)
    app = create_app(ServerSettings(database_path=database_path))
    for _ in range(2):
        async with app.router.lifespan_context(app):
            with app.state.database_engine.connect() as connection:
                assert connection.exec_driver_sql("PRAGMA foreign_keys").scalar_one() == 1
    assert_healthy(database_path, revision="0005_example")
    with closing(sqlite3.connect(database_path)) as database:
        assert database.execute("SELECT title_base_score FROM scoring_configuration").fetchone() == (
            "42",
        )
        assert database.execute("SELECT * FROM future_feature").fetchall() == []
