"""Verify key-independent recovery using disposable local and NAS trees."""

import ast
import json
import os
import sqlite3
import threading
from contextlib import closing, nullcontext
from pathlib import Path

import pytest

from tools import wxclock_backup as b


def database(path):
    migration = Path(
        "src/who_sings_that/database/migrations/versions/0001_production_baseline.py"
    )
    schema = next(
        ast.literal_eval(s.value)
        for s in ast.parse(migration.read_text()).body
        if isinstance(s, ast.Assign) and s.targets[0].id == "SCHEMA"
    )
    with closing(sqlite3.connect(path)) as c:
        c.execute(
            "CREATE TABLE alembic_version (\n\tversion_num VARCHAR(32) NOT NULL, \n\tCONSTRAINT alembic_version_pkc PRIMARY KEY (version_num)\n)"
        )
        c.execute("INSERT INTO alembic_version VALUES (?)", (b.REVISION,))
        for sql in schema:
            c.execute(sql.strip())
        c.execute("INSERT INTO catalog_maintenance_state VALUES (1, '0')")
        c.commit()
    path.chmod(0o600)


@pytest.fixture
def job(tmp_path, monkeypatch):
    local = tmp_path / "local"
    remote = tmp_path / "nas"
    for folder in (local, remote):
        for kind in b.KEEP:
            (folder / kind).mkdir(parents=True)
    db = tmp_path / "disposable.sqlite3"
    database(db)
    monkeypatch.setattr(b, "day", lambda: "2026-01-01")
    config = json.loads(Path("deploy/wxclock/backup.json").read_bytes())
    config["reserve_gib"] = 1
    return b.Backup(local, db, (os.getuid(), os.getgid()), config, "trial")


@pytest.fixture
def nas(job, monkeypatch):
    root = job.base.parent / "nas"
    monkeypatch.setattr(
        b, "remote", lambda scope, kind, local: nullcontext(root / kind)
    )
    return root


def first(job):
    return b.entry(job.base / b.DB, "2026-01-01")


def test_online_commits(job):
    with closing(sqlite3.connect(job.source)) as writer:
        writer.execute("PRAGMA journal_mode=WAL")
        writer.execute(
            "UPDATE catalog_maintenance_state SET last_successful_reconciliation_at='1'"
        )
        writer.execute(
            "INSERT INTO playlists VALUES (?,?,?,?,?)",
            ("a" * 36, "a", "a", None, "now"),
        )
        writer.commit()
        # Force multiple backup steps. A commit lands after the first pages.
        writer.execute("UPDATE playlists SET description=?", ("a" * 2_000_000,))
        writer.commit()
        event = threading.Event()
        done = threading.Event()

        def change():
            assert event.wait(5)
            with closing(sqlite3.connect(job.source)) as c:
                c.execute("UPDATE playlists SET name='b'")
                c.execute(
                    "UPDATE catalog_maintenance_state SET last_successful_reconciliation_at='2'"
                )
                c.commit()
            done.set()

        thread = threading.Thread(target=change)
        thread.start()
        original = b.time.monotonic
        calls = 0

        def tick():
            nonlocal calls
            calls += 1
            if calls == 2:
                event.set()
                assert done.wait(5)
            return original()

        from unittest.mock import patch

        with patch.object(
            b, "time", type("Clock", (), {"monotonic": staticmethod(tick)})
        ):
            job.capture(b.DB)
        thread.join(5)
        assert done.is_set()
        restored = job.restore(b.DB, b.day(), False)
        with closing(sqlite3.connect(restored)) as c:
            value = c.execute(
                "SELECT name,last_successful_reconciliation_at FROM playlists,catalog_maintenance_state"
            ).fetchone()
            assert value in {("a", "1"), ("b", "2")}


@pytest.mark.parametrize(
    "bad",
    [
        "missing",
        "symlink",
        "permissions",
        "foreign",
        "revision",
        "corrupt",
        "timeout",
        "schema",
    ],
)
def test_source_refusal(job, bad):
    path = job.source
    if bad == "missing":
        path.unlink()
    elif bad == "symlink":
        path.symlink_to(path.rename(path.with_suffix(".moved")))
    elif bad == "permissions":
        path.chmod(0o644)
    elif bad == "corrupt":
        path.write_bytes(b"not sqlite")
    elif bad == "timeout":
        job.cfg["backup_timeout_seconds"] = 0
    else:
        with closing(sqlite3.connect(path)) as c:
            c.execute(
                {
                    "foreign": "INSERT INTO playlist_tracks VALUES ('missing',1)",
                    "revision": "DELETE FROM alembic_version",
                    "schema": "DROP TABLE tracks",
                }[bad]
            )
            c.commit()
    with pytest.raises((b.Refused, OSError, sqlite3.Error)):
        job.capture(b.DB)
    assert not first(job).exists()
    if bad == "missing":
        assert not path.exists()


def test_integrity_error(job):
    with closing(sqlite3.connect(job.source)) as c:
        c.execute("PRAGMA ignore_check_constraints=ON")
        c.execute("INSERT INTO playlists VALUES ('x','x','x',NULL,'now')")
        c.commit()
    with pytest.raises(b.Refused, match="integrity"):
        job.capture(b.DB)


@pytest.mark.parametrize("part", ["payload", "manifest", "scope"])
def test_corrupted_restore(job, part):
    job.capture(b.DB)
    path = first(job)
    header, data = path.read_bytes().split(b"\n", 1)
    m = json.loads(header)
    if part == "payload":
        data = data[:-1]
    elif part == "scope":
        m["scope"] = "production"
    else:
        m["counts"]["tracks"] += 1
    path.write_bytes(b.encode(m) + b"\n" + data)
    with pytest.raises(b.Refused):
        job.restore(b.DB, b.day(), False)
    assert not list(job.base.glob("restore-*"))


@pytest.mark.parametrize("fault", ["online", "publication", "capacity", "pending"])
def test_previous_intact(job, fault, monkeypatch):
    job.capture(b.DB)
    original = first(job).read_bytes()
    monkeypatch.setattr(b, "day", lambda: "2026-01-02")

    def interrupt(*args):
        raise InterruptedError

    if fault == "capacity":
        job.cfg["reserve_gib"] = 10**9
    elif fault == "pending":
        job.cfg["pending_limit_mib"] = 0
    elif fault == "online":
        monkeypatch.setattr(b, "online", interrupt)
    else:
        monkeypatch.setattr(os, "replace", interrupt)
    with pytest.raises((b.Refused, InterruptedError)):
        job.capture(b.DB)
    assert first(job).read_bytes() == original
    assert list((job.base / b.DB).iterdir()) == [first(job)]


def test_locks_independent(job):
    with b.lock(job.base / b.DB), pytest.raises(BlockingIOError):
        job.capture(b.DB)
    with b.lock(job.base):
        with pytest.raises(BlockingIOError):
            job.replicate(b.DB)
        job.capture(b.DB)
    assert first(job).is_file()


@pytest.mark.parametrize("bad", ["missing", "fallback", "wrong-share"])
def test_mount_refusal(job, bad, monkeypatch):
    job.capture(b.DB)
    if bad == "wrong-share":
        monkeypatch.setattr(b, "MOUNT", Path("/"))
        monkeypatch.setattr(
            Path,
            "read_text",
            lambda p: (
                "123 1 0:1 / / rw - cifs //other/share rw"
                if p.name == "mountinfo"
                else "mnt_id: 123"
            ),
        )
    else:
        monkeypatch.setattr(
            b, "MOUNT", job.base if bad == "fallback" else job.base / "absent"
        )
    with pytest.raises((b.Refused, OSError)):
        job.replicate(b.DB)
    assert job.pending(b.DB) and first(job).is_file()


def test_catch_up_and_rotation(job, nas, monkeypatch):
    for i in range(1, 14):
        monkeypatch.setattr(b, "day", lambda i=i: f"2026-01-{i:02}")
        job.capture(b.DB)
        job.capture(b.DB)
    assert len(b.names(job.base / b.DB, b.DB)) == 13
    job.replicate(b.DB)
    assert job.pending(b.DB) == 0
    expected = [f"2026-01-{i:02}" for i in range(4, 14)]
    for folder in [nas, job.base]:
        assert b.names(folder / b.DB, b.DB) == expected
    job.replicate(b.DB)
    assert (
        job.restore(b.DB, b.day(), True).read_bytes()
        == job.restore(b.DB, b.day(), False).read_bytes()
    )
    for date in expected:
        data = b.entry(nas / b.DB, date).read_bytes()
        assert data == b.entry(job.base / b.DB, date).read_bytes()
        header, payload = data.split(b"\n", 1)
        assert payload.startswith(b"SQLite format 3\0")
        assert json.loads(header)["sha256"] == b.sha(payload)


def test_interrupted_replication(job, nas, monkeypatch):
    job.capture(b.DB)
    job.replicate(b.DB)
    old = b.entry(nas / b.DB, b.day())
    original = old.read_bytes()
    monkeypatch.setattr(b, "day", lambda: "2026-01-02")
    job.capture(b.DB)
    with monkeypatch.context() as context:

        def interrupt(*args):
            raise InterruptedError

        context.setattr(os, "replace", interrupt)
        with pytest.raises(InterruptedError):
            job.replicate(b.DB)
    assert job.pending(b.DB) and old.read_bytes() == original
    assert list((nas / b.DB).iterdir()) == [old]
    job.replicate(b.DB)
    assert not job.pending(b.DB)


@pytest.mark.parametrize("part", ["payload", "manifest", "generation", "scope"])
def test_corrupt_replica_without_local_copy(job, nas, part):
    job.capture(b.DB)
    job.replicate(b.DB)
    path = b.entry(nas / b.DB, b.day())
    header, payload = path.read_bytes().split(b"\n", 1)
    manifest = json.loads(header)
    if part == "payload":
        payload = payload[:-1]
    elif part == "manifest":
        manifest["logical"] = "0" * 64
    else:
        manifest[part] = "wrong"
    path.write_bytes(b.encode(manifest) + b"\n" + payload)
    original = first(job).read_bytes()
    with pytest.raises(b.Refused):
        job.replicate(b.DB)
    assert first(job).read_bytes() == original
    first(job).unlink()
    b.receipt(job.base / b.DB, b.day()).unlink()
    with pytest.raises(b.Refused):
        job.restore(b.DB, b.day(), True)
    assert not list(job.base.glob("restore-*"))


def test_nas_alone(job, nas):
    job.capture(b.DB)
    job.replicate(b.DB)
    expected = job.restore(b.DB, b.day(), False).read_bytes()
    for p in (job.base / b.DB).iterdir():
        p.unlink()
    assert job.restore(b.DB, b.day(), True).read_bytes() == expected


def test_replaced_package_conflicts_with_receipt(job, nas):
    job.capture(b.DB)
    job.replicate(b.DB)
    with closing(sqlite3.connect(job.source)) as c:
        c.execute(
            "UPDATE catalog_maintenance_state SET last_successful_reconciliation_at='changed'"
        )
        c.commit()
    replacement = b.package(b.DB, b.day(), job.scope, job.source.read_bytes(), job.base)
    b.entry(nas / b.DB, b.day()).write_bytes(replacement)
    with pytest.raises(b.Refused, match="receipt"):
        job.restore(b.DB, b.day(), True)


def test_deployment(job, nas, monkeypatch):
    release = job.base.parent
    file = release / "unit"
    (release / "bundle").write_bytes(b"offline")
    monkeypatch.setitem(b.ARTIFACTS, b.RELEASE, {"bundle": b.sha(b"offline")})
    monkeypatch.setattr(b, "HOST_FILES", [str(file).lstrip("/")])
    monkeypatch.setattr(b, "deployment_files", lambda release: b.HOST_FILES)
    original = Path.lstat

    def info(path):
        s = original(path)
        if path == file:
            return os.stat_result((*s[:4], 0, *s[5:]))
        return s

    monkeypatch.setattr(Path, "lstat", info)
    for i in range(3):
        file.write_text(str(i))
        file.chmod(0o600)
        job.capture(b.DEP, release if not i else None)
        job.capture(b.DEP)
        job.replicate(b.DEP)
    local = b.names(job.base / b.DEP, b.DEP)
    assert len(local) == 2 and local == b.names(nas / b.DEP, b.DEP)
    for i, name in enumerate(local, 1):
        assert (
            b.entry(nas / b.DEP, name).read_bytes()
            == b.entry(job.base / b.DEP, name).read_bytes()
        )
        restored = job.restore(b.DEP, name, True).read_bytes()
        assert restored == job.restore(b.DEP, name, False).read_bytes()
        files = b.unpack(restored)
        assert files[b.HOST_FILES[0]][1] == str(i).encode()


@pytest.mark.parametrize("kind", [b.DB, b.DEP])
def test_previous_release_restores_and_replicates(job, nas, monkeypatch, kind):
    previous = "1.0.0"
    monkeypatch.setattr(b, "deployment_files", lambda release: [])
    monkeypatch.setattr(b, "HOST_FILES", [])
    monkeypatch.setitem(b.ARTIFACTS, previous, {"old": b.sha(b"rc1")})
    monkeypatch.setitem(b.ARTIFACTS, b.RELEASE, {"current": b.sha(b"rc2")})
    name = b.day() if kind == b.DB else "20260101T000000000000Z"
    payload = job.source.read_bytes() if kind == b.DB else b.archive({"old": (0o600, b"rc1")})
    data = b.package(kind, name, job.scope, payload, job.base, release=previous)
    b.entry(job.base / kind, name).write_bytes(data)
    job.replicate(kind)
    for remote in (False, True):
        assert job.restore(kind, name, remote).read_bytes() == payload
    with pytest.raises(b.Refused, match="unsupported release"):
        job.verify(kind, name, data.replace(previous.encode(), b"1.0.0rc9"))
    if kind == b.DB:
        job.capture(kind)
        assert first(job).read_bytes() == data
        monkeypatch.setattr(b, "day", lambda: "2026-01-02")
    else:
        with pytest.raises(b.Refused, match="release directory"):
            job.capture(kind)
        with pytest.raises(b.Refused):
            job.verify(kind, name, data.replace(previous.encode(), b.RELEASE.encode()))
        (job.base.parent / "current").write_bytes(b"rc2")
    job.capture(kind, job.base.parent if kind == b.DEP else None)
    job.replicate(kind)
    old, new = b.names(nas / kind, kind)
    assert old == name
    assert job.restore(kind, old, True).read_bytes() == payload
    assert job.verify(kind, new, b.entry(nas / kind, new).read_bytes())[0]["release"] == b.RELEASE


@pytest.mark.parametrize("slot", ["2027-03-14", "2027-11-07", "2027-07-01"])
def test_utc_backup_day(slot):
    from datetime import datetime, timedelta
    start = datetime.fromisoformat(slot + "T09:45:00+00:00")
    assert b.day(start - timedelta(seconds=1)) == (start.date() - timedelta(days=1)).isoformat()
    for hours in range(0, 24, 4):
        assert b.day(start + timedelta(hours=hours, minutes=5)) == slot


def test_music_transition_archive_layouts(job, nas, monkeypatch):
    release = "1.0.0"
    monkeypatch.setitem(b.ARTIFACTS, release, {"bundle": b.sha(b"offline")})
    current = dict.fromkeys(b.HOST_FILES, (0o600, b"fixture"))
    current["bundle"] = (0o600, b"offline")
    legacy = current.copy()
    legacy.pop("usr/local/sbin/sync-music")
    condition = "etc/systemd/system/wst.service.d/40-local-music.conf"
    publisher = "usr/local/sbin/wst-music"
    assert condition not in current and publisher not in current
    legacy[condition] = legacy[publisher] = (0o600, b"old")
    for index, files in enumerate((legacy, current)):
        name = f"20260101T00000000000{index}Z"
        data = b.package(b.DEP, name, job.scope, b.archive(files), job.base, release=release)
        b.entry(job.base / b.DEP, name).write_bytes(data)
        job.replicate(b.DEP)
    for name, files in zip(b.names(nas / b.DEP, b.DEP), (legacy, current), strict=True):
        assert b.unpack(job.restore(b.DEP, name, True).read_bytes(), release) == files
    for files in (
        current | legacy,
        current | {condition: legacy[condition]},
        {n: v for n, v in legacy.items() if n != condition},
    ):
        with pytest.raises(b.Refused):
            b.unpack(b.archive(files), release)


def test_player_deployment_membership(monkeypatch):
    release = "1.1.0"
    monkeypatch.setitem(b.ARTIFACTS, release, {"bundle": b.sha(b"offline")})
    files = dict.fromkeys(b.deployment_files(release), (0o600, b"fixture"))
    files["bundle"] = (0o600, b"offline")
    assert "etc/systemd/system/wst-private.socket" in files
    assert b.unpack(b.archive(files), release) == files
    for private in ("etc/wst-private/google.json", "run/mp-https-tls/key.pem",
                    "var/lib/mp-auth/listeners.sqlite3"):
        with pytest.raises(b.Refused):
            b.unpack(b.archive(files | {private: (0o600, b"private")}), release)
