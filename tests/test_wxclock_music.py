"""Real disposable rsync/renameat2, with synthetic devices and service process."""

import os
import stat
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from tools import wxclock_music as w


class Service:
    active = False
    busy = False
    fail_start = False

    def __init__(self):
        self.events = []

    def running(self):
        return self.active

    def stop(self):
        if self.busy:
            raise w.Refused("busy")
        self.events.append("stop")
        self.active = False

    def start(self):
        self.events.append("start")
        if self.fail_start:
            self.fail_start = False
            raise w.Refused("startup failed")
        self.active = True


@pytest.fixture
def mirror(tmp_path, monkeypatch):
    base = tmp_path / "wst"
    base.mkdir()
    for p, mode in [
        (base, 0o750),
        (base / "music", 0o750),
        (base / "music-staging", 0o700),
        (base / "music-previous", 0o700),
    ]:
        p.mkdir(exist_ok=True)
        p.chmod(mode)
    nas = tmp_path / "nas"
    root = nas / "audio/Music"
    for name in w.SELECTIONS:
        folder = root / name / "Ålbum"
        folder.mkdir(parents=True)
        (folder / "1.mp3").write_bytes(b"abc")
        (folder / "2.MP3").write_bytes(b"def")
        (folder / "note.txt").write_text("ignore")
    cfg = {
        "mount": str(nas),
        "source": "audio/Music",
        "share": "//synology01/syn01",
        "folders": list(w.SELECTIONS),
        "local_uuid": "fixture",
        "reserve_gib": 1,
        "initial_metadata": "good",
    }
    # Fake mount identities only. Exercise real descriptor walks and mode checks.
    monkeypatch.setattr(w, "verify_mount", lambda fd, p, k, share=None: None)
    monkeypatch.setattr(w, "local_device", lambda uuid: base.stat().st_dev)
    monkeypatch.setattr(w, "metadata", lambda path, data: "good")
    m = w.Mirror(cfg, base, Service(), os.getgid())
    m.src = root
    m.file = root / "Rock/Ålbum/1.mp3"

    def read(full=False):
        with w.source(m.cfg) as fd:
            return w.inventory(fd, m.folders, hashes=full)

    monkeypatch.setattr(m, "read_source", read)
    cfg["initial_paths"] = w.path_digest(read()[0])
    return m


def apply(m, **kwargs):
    m.sync(m.sync(), **kwargs)


def contents(m):
    return {
        p.relative_to(m.live): p.read_bytes() for p in m.live.rglob("*") if p.is_file()
    }


def test_initial_update_nochange_rollback(mirror):
    m = mirror
    with m.locked():
        assert m.sync() and not list(m.live.iterdir())
        apply(m)
    assert len(m.guard(True)) == 6 and not m.service.events
    before = contents(m)
    m.service.active = True
    apply(m)
    assert contents(m) == before and not m.service.events
    st = m.file.stat()
    m.file.write_bytes(b"ABC")
    os.utime(m.file, ns=(st.st_atime_ns, st.st_mtime_ns))
    m.file.with_name("3.mp3").write_bytes(b"new")
    m.file.with_name("2.MP3").unlink()
    token = m.sync()
    with pytest.raises(w.Refused, match="removal"):
        m.sync(token)
    assert contents(m) == before
    m.sync(token, w.digest(["Rock/Ålbum/2.MP3"]), True)
    assert m.service.events == ["stop", "start"]
    after = contents(m)
    assert after[Path("Rock/Ålbum/1.mp3")] == b"ABC"
    assert Path("Rock/Ålbum/3.mp3") in after and Path("Rock/Ålbum/2.MP3") not in after
    assert (
        stat.S_IMODE(m.prev.stat().st_mode)
        == stat.S_IMODE(m.stage.stat().st_mode)
        == 0o700
    )
    m.publish(True, True)
    assert m.service.running() and contents(m) == before
    m.publish(True, True)
    assert contents(m) == after and m.service.running()


@pytest.mark.parametrize(
    "failure",
    [
        "missing",
        "empty",
        "inaccessible",
        "symlink",
        "nested",
        "capacity",
        "stale",
        "rsync",
        "interrupted",
        "during",
        "corrupt",
        "busy",
        "window",
        "restart",
        "exchange",
        "rotation",
    ],
)
def test_failed_update_preserves_active(mirror, monkeypatch, failure):
    m = mirror
    apply(m)
    before = contents(m)
    m.service.active = True
    m.file.write_bytes(b"xyz")
    token = m.sync()
    real = w.rsync
    swap = w.exchange

    def transfer(*args):
        if failure == "rsync":
            raise subprocess.CalledProcessError(23, ["rsync"])
        if failure == "interrupted":
            raise KeyboardInterrupt()
        real(*args)
        if failure == "during":
            m.file.write_bytes(b"ZZZ")
        if failure == "corrupt":
            (m.stage / "music" / m.file.relative_to(m.src)).write_bytes(b"bad")

    monkeypatch.setattr(w, "rsync", transfer)
    if failure == "missing":
        (m.src / "Rock").rename(m.src / "absent")
    if failure == "empty":
        m.file.unlink()
        m.file.with_name("2.MP3").unlink()
    if failure == "inaccessible":
        orig = os.listdir

        def denied(fd):
            if (
                isinstance(fd, int)
                and os.fstat(fd).st_ino == m.file.parent.stat().st_ino
            ):
                raise PermissionError()
            return orig(fd)

        monkeypatch.setattr(os, "listdir", denied)
    if failure == "symlink":
        m.file.with_name("link").symlink_to(m.file)
    if failure == "nested":
        orig_id = w.mount_id
        monkeypatch.setattr(
            w,
            "mount_id",
            lambda fd: (
                orig_id(fd) + int(os.fstat(fd).st_ino == m.file.parent.stat().st_ino)
            ),
        )
    if failure == "capacity":
        monkeypatch.setattr(
            os,
            "statvfs",
            lambda path: SimpleNamespace(f_bavail=0, f_frsize=4096, f_favail=1),
        )
    if failure == "stale":
        m.file.write_bytes(b"alt")
    if failure == "busy":
        m.service.busy = True
    if failure == "restart":
        m.service.fail_start = True
    if failure in ("exchange", "rotation"):

        def failed(a, b):
            swap(a, b)
            if not failed.once and (
                a == m.live if failure == "exchange" else a == m.stage
            ):
                failed.once = True
                raise OSError("injected after exchange")

        failed.once = False
        monkeypatch.setattr(w, "exchange", failed)
    with pytest.raises(
        (w.Refused, OSError, KeyboardInterrupt, subprocess.CalledProcessError)
    ):
        m.sync(token, window=failure != "window")
    assert contents(m) == before and m.service.running()
    assert not m.pending.exists() and not m.resume.exists()
    m.guard(True)


def test_lock(mirror):
    with mirror.locked(), pytest.raises(BlockingIOError), mirror.locked():
        pass


@pytest.mark.parametrize("issue", ["paths", "metadata", "wrongdisk"])
def test_initial_reject(mirror, issue, monkeypatch):
    m = mirror
    if issue == "paths":
        m.file.unlink()
    elif issue == "metadata":
        m.cfg["initial_metadata"] = "other"
    else:
        monkeypatch.setattr(w, "local_device", lambda uuid: 0)
    with pytest.raises(w.Refused), m.locked():
        apply(m)
    assert not os.listdir(m.live)


@pytest.mark.parametrize(
    "issue", ["missing", "other-share", "filesystem", "subtree", "detached"]
)
def test_mount_identity(tmp_path, monkeypatch, issue):
    mount = tmp_path / "nas"
    if issue == "missing":
        with pytest.raises(FileNotFoundError), w.directory(mount):
            pass
        return
    mount.mkdir()
    with w.directory(mount) as fd:
        mid = w.mount_id(fd) + int(issue == "detached")
        root = "/" if issue != "subtree" else "/volume"
        kind = "ext4" if issue == "filesystem" else "cifs"
        share = "//other/data" if issue == "other-share" else "//synology01/syn01"
        monkeypatch.setattr(
            Path,
            "read_text",
            lambda self: (
                f"{mid} 1 0:42 {root} {mount} rw - {kind} {share} rw"
                if self.name == "mountinfo"
                else f"mnt_id: {mid - int(issue == 'detached')}"
            ),
        )
        with pytest.raises(w.Refused):
            w.verify_mount(fd, mount, "cifs", "//synology01/syn01")


@pytest.mark.parametrize(
    "issue",
    ["empty", "missing", "extra", "permissions", "manifest", "same_size", "pending"],
)
def test_startup(mirror, issue):
    m = mirror
    if issue != "empty":
        apply(m)
    p = m.live / m.file.relative_to(m.src)
    if issue == "missing":
        p.unlink()
    elif issue == "extra":
        p.with_name("extra.mp3").write_bytes(b"extra")
    elif issue == "permissions":
        p.chmod(0o660)
    elif issue == "manifest":
        (m.live / w.MANIFEST).write_text("{}")
    elif issue == "same_size":
        s = p.stat()
        p.write_bytes(b"new")
        os.utime(p, ns=(s.st_atime_ns, s.st_mtime_ns))
    elif issue == "pending":
        m.pending.write_text("{}")
    with pytest.raises((w.Refused, OSError, KeyError)):
        m.guard()


def test_hard_interruption_and_recovery(mirror, monkeypatch):
    m = mirror
    apply(m)
    old = contents(m)
    m.file.write_bytes(b"new")
    m.service.active = True
    real = w.exchange

    def crash(a, b):
        real(a, b)
        if a == m.stage:
            raise SystemExit()

    with monkeypatch.context() as patch:
        patch.setattr(w, "exchange", crash)
        patch.setattr(m, "recover", lambda: None)
        with pytest.raises(SystemExit):
            apply(m, window=True)
    with pytest.raises(w.Refused):
        m.guard()
    m.recover()
    assert m.service.running() and contents(m) == old
    m.guard(True)


def test_empty_subdirectory_preserved(mirror):
    m = mirror
    apply(m)
    (m.src / "Rock/empty").mkdir()
    apply(m)
    assert (m.live / "Rock/empty").is_dir()
    (m.src / "Rock/empty").rmdir()
    with pytest.raises(w.Refused, match="removal"):
        apply(m)
    m.sync(m.sync(), w.digest(["Rock/empty/"]))
    assert not (m.live / "Rock/empty").exists()


@pytest.mark.parametrize(
    "active,allowed", [(True, False), (True, True), (False, False), (False, True)]
)
def test_live_service_idle_contract(monkeypatch, active, allowed):
    import io

    events = []

    class Client:
        def __init__(self, host, port, timeout):
            assert (host, port) == ("127.0.0.1", 8000)

        def request(self, method, url):
            assert (method, url) == ("GET", "/api/admin/maintenance")

        def getresponse(self):
            result = io.BytesIO(
                w.encode({"active": active, "catalog_mutations_allowed": allowed})
            )
            result.status = 200
            return result

        def close(self):
            pass

    def control(*args):
        events.append(args[0])
        return "success" if "Result" in args else "inactive"

    monkeypatch.setattr(w.http.client, "HTTPConnection", Client)
    monkeypatch.setattr(w, "run_system", control)
    if active or not allowed:
        with pytest.raises(w.Refused):
            w.Service().stop()
        assert not events
    else:
        w.Service().stop()
        assert events == ["stop", "show", "show"]


def test_guard_never_reads_source_or_hashes_audio(mirror, monkeypatch):
    m = mirror
    apply(m)

    def unexpected(*args, **kwargs):
        pytest.fail("ordinary startup requested source or audio bytes")

    monkeypatch.setattr(m, "read_source", unexpected)
    monkeypatch.setattr(w.os, "read", unexpected)
    assert len(m.guard()) == 6


def test_old_generation_retained_on_third_publish_and_failed_fourth(
    mirror, monkeypatch
):
    m = mirror
    apply(m)
    m.file.write_bytes(b"two")
    apply(m)
    second = contents(m)
    m.file.write_bytes(b"three")
    apply(m)
    third = contents(m)
    m.file.write_bytes(b"four")
    original = w.exchange

    def fail_once(a, b):
        original(a, b)
        if a == m.stage:
            monkeypatch.setattr(w, "exchange", original)
            raise OSError("power failure after rotation")

    monkeypatch.setattr(w, "exchange", fail_once)
    with pytest.raises(OSError):
        apply(m)
    assert contents(m) == third
    m.publish(True, False)
    assert contents(m) == second
    assert not m.service.events


def test_no_baseline_bypass_with_missing_tree(mirror):
    m = mirror
    apply(m)
    m.file.write_bytes(b"two")
    apply(m)
    m.live.rename(m.base / "misplaced")
    m.live.mkdir()
    with pytest.raises(w.Refused, match="missing published"):
        m.sync()


def test_service_state_changes_during_staging(mirror, monkeypatch):
    m = mirror
    apply(m)
    before = contents(m)
    m.file.write_bytes(b"changed")
    actual = w.rsync

    def changed(*args):
        actual(*args)
        m.service.active = True

    monkeypatch.setattr(w, "rsync", changed)
    with pytest.raises(w.Refused, match="state changed"):
        apply(m)
    assert not m.service.events and contents(m) == before


def test_approved_content_hash_required_even_if_stat_checks_match(mirror, monkeypatch):
    m = mirror
    apply(m)
    before = contents(m)
    m.file.write_bytes(b"new")
    token = m.sync()
    preview = m.read_source()[0]
    m.file.write_bytes(b"bad")
    original = m.read_source
    monkeypatch.setattr(
        m, "read_source", lambda full=False: (preview, original(full)[1])
    )
    with pytest.raises(w.Refused, match="candidate differs"):
        m.sync(token)
    assert contents(m) == before
