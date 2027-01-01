#!/usr/bin/python3 -IB
"""wxclock WST backup. Uses only the OS Python standard library."""

import argparse
import fcntl
import hashlib
import io
import json
import os
import pwd
import re
import signal
import sqlite3
import stat
import sys
import syslog
import tarfile
import tempfile
import time
from contextlib import closing, contextmanager, nullcontext
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

DB = "database"
DEP = "deployment"
KEEP = {DB: 10, DEP: 2}
PATTERN = {DB: r"\d{4}-\d\d-\d\d", DEP: r"\d{8}T\d{12}Z"}
PACIFIC = ZoneInfo("America/Los_Angeles")
MOUNT = Path("/mnt/synology01")
SHARE = "//synology01/syn01"
BASE = Path("/var/backups/wst")
SOURCE = Path("/var/lib/wst/wst.sqlite3")
CONFIG = Path("/etc/wst/backup.json")
RELEASE = "1.1.0"
REVISION = "0001_wst_production_baseline"
SCHEMA = "12bccf8170f8c573400218490d8a446e51875544f1d5b87969bcc46d888c76e2"
SCHEMAS = {
    "159146ac353c09d1cdd4e8e8f0740b726bb5bf45e1d997c264f41e2d804ed166": "0005_player",
    "399e84867b1506df3706310b9723af034162d378438997f80283a690409ee943": "0004_deck_release_year",
    SCHEMA: REVISION,
    "3a274f6e9de976ff5241f8475d4c5d7b3c084231e76a690c89852d519cd44f1c": "0003_neither_score",
    "705d11f46e5d72073134cfa702aa17e5dbc15cf9168dfefa8dd57ad7bf037a08": "0002_recording_metadata",
}
ARTIFACTS = {
    RELEASE: {
        "BUNDLE-SHA256SUMS": "ef6be6ce31e39551796aaeac62bb187be830a27e46a2ad21e63ccc65aed54d17",
        "SOURCE-REVISION": "9ff2e44b91fa768143ae2fdc8b0bc118491b718ee89c4852efb44c5566cdefbc",
        "whosingsthat-1.1.0-linux-x86_64-offline.tar.gz": "4415a1ae223aca18a0f700b60d64915c6b403c27c07601964c3b20704048fa10",
    },
    "1.0.0": {
        "BUNDLE-SHA256SUMS": "2ff18e21025556f3b92a318cc0fcb14c307cf598450beb37feb78191cecad98d",
        "SOURCE-REVISION": "9a94f32ee91fd17f9bbbb7cf7a76ee03c9e11e50880bb60f254cd35b060d6060",
        "whosingsthat-1.0.0-linux-x86_64-offline.tar.gz": "ceb77fa8680a1f9c6c19d0951046e174e1b6b1145a16cee11dbab8c82a5e29b1",
    },
    "1.0.0rc3+dbx.16": {
        "BUNDLE-SHA256SUMS": "ca74f7728327db9372e71193cb2dc6ad9e92f9ca4d5dfecbf68109cfa09f9945",
        "SOURCE-REVISION": "fc2b010670d547bad8c678b64089389ea0838ac2dcd74fdfb62ddce55d6c6d26",
        "whosingsthat-1.0.0rc3+dbx.16-linux-x86_64-offline.tar.gz": "9ff955d25443e72ba1497bf197d760d95fcb8c9835dbb03a45126e8aded538f6",
    },
    "1.0.0rc3+dbx.15": {
        "whosingsthat-1.0.0rc3+dbx.15-linux-x86_64-offline.tar.gz": "6368f3430ca89b56c5c6c868d760156ab02d5d809cbbd6442f0c0e4ddae52f6b",
        "SOURCE-REVISION": "c782661fe0d657960544ccf85ffcc931cb2035ab3dae6a884539e258a848fc85",
        "BUNDLE-SHA256SUMS": "8bf885b681abf8c9c8e9eb10002dd49e6423ba3e4ae52b1b8d82ac4ef97422f0",
    },
    "1.0.0rc2+dbx.12": {
        "whosingsthat-1.0.0rc2+dbx.12-linux-x86_64-offline.tar.gz": "8ad49f3d4b732538c0a83ee6cba9901addccfcfa6e9bf2aedb3bf3ac26851758",
        "BUNDLE-SHA256SUMS": "b93799f79417ce0ef233f3ac373815e1853799b40770a88b539bfa1247e9efca",
        "SOURCE-REVISION": "03b35154a429056785b255df04b60783490f6d3e868b9a414e6b4b56bf1ed972",
    },
    "1.0.0rc2+dbx.9": {
        "whosingsthat-1.0.0rc2+dbx.9-linux-x86_64-offline.tar.gz": "a6b10f1bf50c6abda6c51f9126246ba3c1616d4ed0134ebdf0cf20ec9eb42291",
        "BUNDLE-SHA256SUMS": "30dc4e76966236b819a40f20e34bc0c7648243f2e0807fdb023b28b97eeff6b7",
        "SOURCE-REVISION": "71b6082c3e0db6e2666bb8adaca3790af6f7a08ae85f538e1762db118f6f0e7b",
    },
    "1.0.0rc2+notify.1": {
        "whosingsthat-1.0.0rc2+notify.1-linux-x86_64-offline.tar.gz": "af67c5027062f78087617f1294866584b854b745f522cca01dd4178692e42c42",
        "BUNDLE-SHA256SUMS": "209c35d62e6dbbf748ea0a4aa36d84183b5f5140895433dcaafb9395d1327f4e",
        "SOURCE-REVISION": "95aeb721f3d973268ef8ce6347abef4be41122a381c491edd9357850760a94bc",
    },
    "1.0.0rc2": {
        "whosingsthat-1.0.0rc2-linux-x86_64-offline.tar.gz": "e6120684be2646e35d3d1110d018da9d5fd44f6169925fbf9d948ff17bae0853",
        "BUNDLE-SHA256SUMS": "9c060b72732bbdd1d4cbd548e7e6b44d0f60e7bf353d9514010186e8f7bdd295",
        "SOURCE-REVISION": "2437e38fadcec470a27ef98bb17645080cd3b7d08dbec5d79d62388df7c994c9",
    },
    "1.0.0rc1": {
        "whosingsthat-1.0.0rc1-linux-x86_64-offline.tar.gz": "5704c27eba89e163b608836397a46fb860338d7d661ff89c7daca682f3af95f9",
        "BUNDLE-SHA256SUMS": "80f299485f1a9375dd1cb2baa5e736d8b3529a353c411025f209eb509c8b6d6f",
        "SOURCE-REVISION": "570c970db2be78ac0ebfddec8eb64cc83370800e323d2043611c3fabbb3d7b21",
    },
}
HOST_FILES = (
    [
        "etc/wst/" + file
        for file in (
            "wst.conf",
            "input.nft",
            "wxclock-music.json",
            "backup.json",
            "RECOVERY.md",
        )
    ]
    + [
        "etc/systemd/system/" + unit
        for unit in (
            "wst.service",
            "wst-input.service",
            "wst-backup.service",
            "wst-replicate.service",
            "wst-backup.timer",
            "wst-replicate.timer",
        )
    ]
    + ["usr/local/sbin/sync-music", "usr/local/sbin/wst-backup"]
)
MIB = 1024**2
MAX = 128 * MIB
DIR = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
READ = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK


class Refused(Exception):
    pass


def require(ok, message):
    if not ok:
        raise Refused(message)


def log(*args):
    print(*args, flush=True)
    if __name__ == "__main__" and "JOURNAL_STREAM" not in os.environ:
        text = " ".join(map(str, args))
        level = syslog.LOG_INFO
        if text.startswith("WARNING"):
            level = syslog.LOG_WARNING
        elif text.startswith("ERROR"):
            level = syslog.LOG_ERR
        syslog.syslog(level, text)


def encode(obj):
    return json.dumps(
        obj, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(",", ":")
    ).encode()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def day(now=None):
    """Date of the most recent primary UTC slot, including overnight retries."""
    now = now or datetime.now(ZoneInfo("UTC"))
    return (now.astimezone(ZoneInfo("UTC")) - timedelta(hours=9, minutes=45)).date().isoformat()



def read(path, limit=MAX + MIB):
    with os.fdopen(os.open(path, READ), "rb") as f:
        s = os.fstat(f.fileno())
        require(
            stat.S_ISREG(s.st_mode) and 0 < s.st_size <= limit,
            "invalid file or size limit",
        )
        data = f.read(s.st_size + 1)
        require(len(data) == s.st_size, "file changed during read")
        return data


def sync_dir(path):
    fd = (
        os.dup(int(path.name))
        if path.parent == Path("/proc/self/fd")
        else os.open(path, DIR)
    )
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def publish(path, data, verify, *, replace=False):
    """Same-directory unique staging. Verify both sides of the rename."""
    fd, name = tempfile.mkstemp(prefix=".partial-", dir=path.parent)
    temp = Path(name)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        verify(temp)
        require(replace or not os.path.lexists(path), "existing backup conflict")
        os.replace(temp, path)
        sync_dir(path.parent)
        verify(path)
    finally:
        temp.unlink(missing_ok=True)


@contextmanager
def lock(path):
    fd = os.open(path, DIR)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield
    finally:
        os.close(fd)


def check_space(folder, need, cfg):
    v = os.statvfs(folder)
    free = v.f_bavail * v.f_frsize
    reserve = max(1, cfg["reserve_gib"]) * 1024**3
    if free < reserve * 2 + need:
        log("WARNING low space free_bytes", free, "required", need + reserve)
    require(free >= reserve + need, "insufficient storage, no rotation")


def identity(path, uid, gid):
    require(os.path.lexists(path), "database source missing")
    s = path.lstat()
    require(
        path.resolve(strict=True) == path
        and stat.S_ISREG(s.st_mode)
        and s.st_nlink == 1
        and (s.st_uid, s.st_gid, stat.S_IMODE(s.st_mode)) == (uid, gid, 0o600)
        and s.st_dev == path.parent.stat().st_dev
        and 0 < s.st_size <= MAX,
        "invalid source identity, permissions or size",
    )
    return s.st_dev, s.st_ino


def online(source, dest, owner, timeout):
    original = identity(source, *owner)
    deadline = time.monotonic() + timeout

    def progress(*_):
        require(time.monotonic() < deadline, "online backup timeout")

    with closing(
        sqlite3.connect(source.as_uri() + "?mode=ro", uri=True, timeout=1)
    ) as src:
        src.execute("PRAGMA query_only=ON")
        src.execute("PRAGMA trusted_schema=OFF")
        require(
            src.execute("PRAGMA database_list").fetchone()[2] == str(source),
            "wrong SQLite path",
        )
        require(identity(source, *owner) == original, "source changed during open")
        with closing(sqlite3.connect(dest, timeout=1)) as out:
            src.backup(out, pages=128, progress=progress, sleep=0.05)
            # Never resurrect sessions (including subsequently revoked ones).
            out.execute("PRAGMA trusted_schema=OFF")
            if out.execute("SELECT 1 FROM sqlite_schema WHERE type='table' AND name='listener_sessions'").fetchone():
                out.execute("PRAGMA secure_delete=ON")
                out.execute("DELETE FROM listener_sessions")
                out.commit()
            require(
                out.execute("PRAGMA journal_mode=DELETE").fetchone() == ("delete",),
                "sidecar dependence",
            )
        require(identity(source, *owner) == original, "source replaced during backup")
        progress()


def inventory(path):
    # Use a private writable copy with query_only. SQLite omits CHECK
    # constraint tests during integrity_check on read-only files.
    with closing(sqlite3.connect(path.as_uri() + "?mode=rw", uri=True)) as db:
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("PRAGMA query_only=ON")
        db.execute("PRAGMA temp_store=MEMORY")
        db.execute("BEGIN")
        schema = db.execute(
            "SELECT type,name,tbl_name,sql FROM sqlite_schema ORDER BY type,name"
        ).fetchall()
        digest = sha(encode(schema))
        require(digest in SCHEMAS, "production schema mismatch")
        require(
            db.execute("SELECT version_num FROM alembic_version").fetchall()
            == [(SCHEMAS[digest],)],
            "wrong revision",
        )
        require(
            db.execute("PRAGMA integrity_check").fetchall() == [("ok",)],
            "integrity check failed",
        )
        require(
            db.execute("PRAGMA foreign_key_check").fetchone() is None,
            "foreign key violation",
        )
        if SCHEMAS[digest] == "0005_player":
            require(db.execute("SELECT id FROM player_settings").fetchall() == [(1,)],
                    "missing player settings")
        tables = {}
        for kind, name, *_ in schema:
            if kind == "table":
                cursor = db.execute(f'SELECT * FROM "{name}"')
                tables[name] = [
                    [c[0] for c in cursor.description],
                    sorted(cursor, key=encode),
                ]
        return {
            "revision": SCHEMAS[digest],
            "schema": digest,
            "logical": sha(encode(tables)),
            "counts": {name: len(t[1]) for name, t in tables.items()},
            "digests": {name: sha(encode({name: t})) for name, t in tables.items()},
        }


def archive(files):
    stream = io.BytesIO()
    with tarfile.open(fileobj=stream, mode="w") as tar:
        for name, (mode, data) in sorted(files.items()):
            item = tarfile.TarInfo(name)
            item.mode = mode
            item.size = len(data)
            tar.addfile(item, io.BytesIO(data))
    return stream.getvalue()


def deployment_files(release):
    # The TLS service and certificate lifecycle remain separately provisioned.
    if release.startswith("1.1."):
        return HOST_FILES + [
            "etc/systemd/system/wst-private.socket",
            "etc/systemd/system/wst.service.d/50-player.conf",
            "etc/systemd/system/mp-https.service.d/ingress.conf",
            "etc/mp-https/Caddyfile",
        ]
    return HOST_FILES


def unpack(data, release=RELEASE):
    files = {}
    current = set(ARTIFACTS[release]) | set(deployment_files(release))
    # Pre-DBX deployments paired the publisher with its systemd condition.
    legacy = (current - {"usr/local/sbin/sync-music"}) | {
        "usr/local/sbin/wst-music",
        "etc/systemd/system/wst.service.d/40-local-music.conf",
    }
    if release.startswith("1.1."):
        legacy = current
    allowed = current | legacy
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:") as tar:
        for item in tar:
            require(
                item.isreg()
                and item.name in allowed - files.keys()
                and item.mode & 0o7022 == 0,
                "unsafe recovery member",
            )
            files[item.name] = (item.mode, tar.extractfile(item).read())
    require(files.keys() in (current, legacy), "incomplete deployment")
    for name, expected in ARTIFACTS[release].items():
        require(sha(files[name][1]) == expected, "release checksum mismatch")
    return files


def details(kind, payload, base, release):
    if kind == DEP:
        return {"files": {n: [m, sha(b)] for n, (m, b) in unpack(payload, release).items()}}
    with tempfile.TemporaryDirectory(dir=base, prefix=".verify-") as work:
        db = Path(work) / "closed.sqlite3"
        db.write_bytes(payload)
        return inventory(db)


def package(kind, name, scope, payload, base, *, release=RELEASE):
    # Older format-1 manifests must reproduce exactly, including their release.
    require(isinstance(release, str) and release in ARTIFACTS, "unsupported release")
    require(len(payload) <= MAX, "payload exceeds capacity limit")
    manifest = {
        "format": 1,
        "kind": kind,
        "generation": name,
        "scope": scope,
        "release": release,
        "sha256": sha(payload),
        "bytes": len(payload),
        **details(kind, payload, base, release),
    }
    return encode(manifest) + b"\n" + payload


def check(kind, name, scope, data, base):
    header, payload = data.split(b"\n", 1)
    m = json.loads(header)
    require(m["sha256"] == sha(payload), "physical checksum failed")
    require(
        data == package(kind, name, scope, payload, base, release=m.get("release")),
        "manifest or logical mismatch",
    )
    return m, payload


def mount_id(fd):
    for line in Path(f"/proc/self/fdinfo/{fd}").read_text().splitlines():
        if line.startswith("mnt_id:"):
            return int(line.split()[1])
    raise Refused("no mount identity")


def mount_check(fd):
    mid = mount_id(fd)
    for line in Path("/proc/self/mountinfo").read_text().splitlines():
        left, right = line.split(" - ", 1)
        if int(left.split()[0]) == mid:
            require(
                left.split()[3:5] == ["/", str(MOUNT)]
                and right.split()[:2] == ["cifs", SHARE],
                "wrong NAS mount",
            )
            return mid
    raise Refused("NAS detached")


@contextmanager
def remote(scope, kind, local):
    fd = os.open(MOUNT, DIR)
    try:
        mid = mount_check(fd)
        device = os.fstat(fd).st_dev
        require(device != local.stat().st_dev, "NAS local fallback")
        parts = ["Other", "backups", "WST"]
        if scope != "production":
            parts.append("." + scope)
        for part in [*parts, kind]:
            child = os.open(part, DIR, dir_fd=fd)
            os.close(fd)
            fd = child
            s = os.fstat(fd)
            require(s.st_dev == device and mount_id(fd) == mid, "nested NAS mount")
            require(
                s.st_uid == pwd.getpwnam("chubbard").pw_uid and not s.st_mode & 0o022,
                "unsafe NAS permissions",
            )
        mount_check(fd)
        yield Path(f"/proc/self/fd/{fd}")
        mount_check(fd)
    finally:
        os.close(fd)


def names(folder, kind):
    return sorted(
        p.name[:-4]
        for p in folder.iterdir()
        if re.fullmatch(PATTERN[kind] + r"\.wst", p.name)
    )


def entry(folder, name):
    return folder / (name + ".wst")


def receipt(folder, name):
    return folder / ("." + name + ".sent")


def confirmed(folder, name, data):
    p = receipt(folder, name)
    return p.exists() and read(p, 64) == sha(data).encode()


class Backup:
    def __init__(self, base, source, owner, cfg, scope="production"):
        self.base, self.source, self.owner = base, source, owner
        self.cfg, self.scope = cfg, scope

    def verify(self, kind, name, data):
        return check(kind, name, self.scope, data, self.base)

    def pending(self, kind):
        folder = self.base / kind
        queued = {}
        for name in names(folder, kind):
            data = read(entry(folder, name))
            if not confirmed(folder, name, data):
                queued[name] = len(data)
        size = sum(queued.values())
        warning = size >= self.cfg["pending_warning_mib"] * MIB or len(queued) > 1
        log(
            "WARNING" if warning else "status",
            kind,
            "pending",
            len(queued),
            "bytes",
            size,
            "oldest",
            min(queued, default="-"),
        )
        return size

    def stage(self, kind, name, payload):
        data = package(kind, name, self.scope, payload, self.base)
        folder = self.base / kind

        def verify(path):
            actual = read(path)
            require(data == actual, "local reread mismatch")
            self.verify(kind, name, actual)

        publish(entry(folder, name), data, verify)
        log("verified local", kind, name, "bytes", len(payload), "sha256", sha(payload))

    def rotate_local(self, kind):
        folder = self.base / kind
        copies = names(folder, kind)
        if len(copies) <= KEEP[kind]:
            return
        victims = []
        for name in copies:
            data = read(entry(folder, name))
            self.verify(kind, name, data)
            if name in copies[: -KEEP[kind]] and confirmed(folder, name, data):
                victims.append(name)
        for name in victims:
            entry(folder, name).unlink()
            receipt(folder, name).unlink()
            log("rotated local", kind, name)
        sync_dir(folder)

    def capture(self, kind, release=None):
        folder = self.base / kind
        with lock(folder):
            queued = self.pending(kind)
            limit = self.cfg["pending_limit_mib"] * MIB
            existing = names(folder, kind)
            if kind == DB:
                name = day()
                identity(self.source, *self.owner)
                if existing:
                    require(existing[-1] <= name, "future backup date")
                    if (
                        existing[-1]
                        < (datetime.fromisoformat(name) - timedelta(days=1))
                        .date()
                        .isoformat()
                    ):
                        log("WARNING stale local database backup", existing[-1])
                if name in existing:
                    self.verify(DB, name, read(entry(folder, name)))
                    log("verified existing daily snapshot", name)
                else:
                    size = self.source.stat().st_size
                    require(
                        queued + size <= limit,
                        "pending capacity limit, retain all pending",
                    )
                    check_space(folder, max(size * 4, MAX * 2), self.cfg)
                    with tempfile.TemporaryDirectory(
                        dir=folder, prefix=".online-"
                    ) as work:
                        dest = Path(work) / "online.sqlite3"
                        online(
                            self.source,
                            dest,
                            self.owner,
                            self.cfg["backup_timeout_seconds"],
                        )
                        payload = read(dest, MAX)
                        require(
                            queued + len(payload) + MIB <= limit,
                            "pending capacity limit",
                        )
                        self.stage(DB, name, payload)
            else:
                check_space(folder, MAX * 2, self.cfg)
                previous = None
                if existing:
                    prior, previous = self.verify(
                        DEP, existing[-1], read(entry(folder, existing[-1]))
                    )
                files = {}
                if release:
                    files = {n: (0o600, read(release / n)) for n in ARTIFACTS[RELEASE]}
                else:
                    require(
                        previous and prior["release"] == RELEASE,
                        "supply original release directory for this version",
                    )
                    files = {
                        n: pair
                        for n, pair in unpack(previous).items()
                        if n in ARTIFACTS[RELEASE]
                    }
                for n in deployment_files(RELEASE):
                    path = Path("/") / n
                    s = path.lstat()
                    require(
                        s.st_uid == 0
                        and stat.S_ISREG(s.st_mode)
                        and not s.st_mode & 0o022,
                        "unsafe deployment file",
                    )
                    files[n] = stat.S_IMODE(s.st_mode), read(path)
                payload = archive(files)
                if payload == previous:
                    log("deployment unchanged")
                else:
                    require(
                        queued + len(payload) + MIB <= limit, "pending capacity limit"
                    )
                    name = datetime.now(ZoneInfo("UTC")).strftime("%Y%m%dT%H%M%S%fZ")
                    require(
                        not existing or name > existing[-1],
                        "deployment clock regression",
                    )
                    self.stage(DEP, name, payload)
            # Never wait behind remote I/O. Replication retries GC on completion.
            try:
                with lock(self.base):
                    self.rotate_local(kind)
            except BlockingIOError:
                log("rotation deferred while replicating")
            self.pending(kind)

    def replica(self, kind, name, path):
        data = read(path)
        # A trusted receipt can detect a replaced package even if its manifest
        # was also rewritten. A fresh recovery host can verify without receipts.
        folder = self.base / kind
        if receipt(folder, name).exists():
            require(confirmed(folder, name, data), "NAS receipt mismatch")
        self.verify(kind, name, data)
        return data

    def replicate(self, kind):
        folder = self.base / kind
        with lock(self.base):
            self.pending(kind)
            local = names(folder, kind)
            require(local, "no verified local backup")
            check_space(folder, MAX, self.cfg)
            with remote(self.scope, kind, folder) as target:
                log("NAS mount verified", kind)
                known = names(target, kind)
                # Verify every remote generation before rotation.
                require(
                    not known or known[-1] <= local[-1],
                    "unexpected newer NAS generation",
                )
                for name in known:
                    if name not in local:
                        self.replica(kind, name, entry(target, name))
                for name in local:
                    data = read(entry(folder, name))
                    self.verify(kind, name, data)
                    dest = entry(target, name)

                    def verify(path, name=name, data=data):
                        require(
                            self.replica(kind, name, path) == data,
                            "NAS content mismatch",
                        )

                    if name in known:
                        verify(dest)
                    else:
                        check_space(target, len(data) + MIB, self.cfg)
                        publish(dest, data, verify)
                        log(
                            "verified NAS publication",
                            kind,
                            name,
                            "package_sha256",
                            sha(data),
                        )
                    if not confirmed(folder, name, data):
                        checksum = sha(data).encode()
                        publish(
                            receipt(folder, name),
                            checksum,
                            lambda p, checksum=checksum: require(
                                read(p) == checksum, "receipt mismatch"
                            ),
                            replace=True,
                        )
                complete = sorted(set(known) | set(local))
                require(names(target, kind) == complete, "NAS inventory changed")
                for name in complete[: -KEEP[kind]]:
                    self.replica(kind, name, entry(target, name))
                    entry(target, name).unlink()
                    log("rotated NAS", kind, name)
                sync_dir(target)
                require(
                    names(target, kind) == complete[-KEEP[kind] :],
                    "NAS retention mismatch",
                )
            try:
                with lock(folder):
                    self.rotate_local(kind)
            except BlockingIOError:
                log("local capture in progress, rotation deferred")
            self.pending(kind)
            log("replication verified", kind, "latest", local[-1])
            if kind == DB:
                require(local[-1] == day(), "stale database backup, check local timer")
            token = day().encode()
            publish(
                folder / ".verified-day",
                token,
                lambda p: require(read(p) == token, "status write failed"),
                replace=True,
            )

    def restore(self, kind, name, nas):
        require(re.fullmatch(PATTERN[kind], name), "invalid generation")
        folder = self.base / kind
        check_space(folder, MAX * 2, self.cfg)
        with lock(self.base):
            context = remote(self.scope, kind, folder) if nas else nullcontext(folder)
            with context as root:
                path = entry(root, name)
                data = self.replica(kind, name, path) if nas else read(path)
            manifest, payload = self.verify(kind, name, data)
            out = Path(tempfile.mkdtemp(prefix="restore-", dir=self.base))
            result = out / ("snapshot.sqlite3" if kind == DB else "deployment.tar")
            result.write_bytes(payload)
            recovered = package(
                kind, name, self.scope, read(result), self.base, release=manifest["release"]
            )
            require(recovered == data, "restore verification failed")
            (out / "manifest.json").write_bytes(encode(manifest))
            log(
                "restore verified",
                "NAS" if nas else "local",
                kind,
                name,
                "sha256",
                manifest["sha256"],
                "logical",
                manifest.get("logical", "-"),
                result,
            )
            return result


def setup():
    trial = os.environ.get("WST_BACKUP_TRIAL")
    base, source = BASE, SOURCE
    cfg = json.loads(read(CONFIG))
    if trial is not None:
        require(re.fullmatch(r"wst-m05-[a-f0-9]{16}", trial), "invalid trial")
        root = Path("/run") / trial
        base, source = (
            root / "local",
            root / "data/disposable.sqlite3",
        )
        require(
            root.lstat().st_uid == 0
            and root.resolve() == root
            and not root.stat().st_mode & 0o022,
            "invalid trial root",
        )
        cfg["reserve_gib"] = 1
    else:
        device = (Path("/dev/disk/by-uuid") / cfg["filesystem_uuid"]).stat().st_rdev
        require(base.stat().st_dev == device, "unexpected local device")
    for path in (base, base / DB, base / DEP):
        s = path.lstat()
        require(
            stat.S_ISDIR(s.st_mode)
            and path.resolve() == path
            and s.st_uid == 0
            and stat.S_IMODE(s.st_mode) == 0o700
            and s.st_dev == base.stat().st_dev,
            "unsafe backup directory",
        )
    wst = pwd.getpwnam("wst")
    return Backup(base, source, (wst.pw_uid, wst.pw_gid), cfg, trial or "production")


def main():
    syslog.openlog("wst-backup")
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("snapshot")
    sub.add_parser("status")
    sub.add_parser("capture").add_argument("--release-dir", type=Path)
    rep = sub.add_parser("replicate")
    rep.add_argument("--kind", choices=KEEP)
    rep.add_argument("--scheduled", action="store_true")
    restore = sub.add_parser("restore")
    restore.add_argument("kind", choices=KEEP)
    restore.add_argument("generation")
    restore.add_argument("--nas", action="store_true")
    a = parser.parse_args()
    require(os.geteuid() == 0, "root required")
    os.umask(0o077)
    signal.alarm(1800)
    job = setup()
    if a.action == "snapshot":
        # A persisted trigger after Pacific midnight must not backdate a new copy.
        if day() != datetime.now(PACIFIC).date().isoformat():
            log("next Pacific generation not due")
            return
        s = job.source.parent.lstat()
        require(
            s.st_dev == job.base.stat().st_dev
            and (s.st_uid, s.st_gid) == job.owner
            and stat.S_IMODE(s.st_mode) == 0o700,
            "unsafe WST state directory",
        )
        job.capture(DB)
    elif a.action == "capture":
        job.capture(DEP, a.release_dir)
    elif a.action == "restore":
        job.restore(a.kind, a.generation, a.nas)
    elif a.action == "status":
        check_space(job.base, MAX * 2, job.cfg)
        for kind in KEEP:
            copies = names(job.base / kind, kind)
            log(kind, "local", len(copies), "latest", max(copies, default="-"))
            job.pending(kind)
            if not copies or (kind == DB and copies[-1] < day()):
                log("WARNING stale or missing", kind)
            marker = job.base / kind / ".verified-day"
            if marker.exists():
                verified = read(marker, 10).decode()
                require(re.fullmatch(PATTERN[DB], verified), "bad verification date")
                log(kind, "NAS last verified", verified)
                if verified < day():
                    log("WARNING stale NAS verification", kind)
            else:
                log("WARNING no NAS verification", kind)
    else:
        failures = []
        for kind in [a.kind] if a.kind else KEEP:
            try:
                if a.scheduled and not job.pending(kind):
                    today = day()
                    marker = job.base / kind / ".verified-day"
                    latest = max(names(job.base / kind, kind), default=None)
                    if (
                        latest
                        and (kind != DB or latest == today)
                        and marker.exists()
                        and read(marker) == today.encode()
                    ):
                        log("already verified today", kind)
                        continue
                job.replicate(kind)
            except Exception as error:  # noqa: BLE001 - keep failure details out of journald
                log("ERROR replication", kind, reason(error))
                failures.append(kind)
        require(not failures, "replication incomplete, check NAS and retry")


def reason(exc):
    if isinstance(exc, Refused):
        return str(exc)
    if isinstance(exc, BlockingIOError):
        return "conflicting job active"
    if isinstance(exc, OSError):
        return f"{type(exc).__name__} errno={exc.errno} check path, capacity or mount"
    return type(exc).__name__


if __name__ == "__main__":
    try:
        main()
    except Exception as error:  # noqa: BLE001 - keep failure details out of journald
        log("ERROR wst-backup", reason(error))
        sys.exit(1)
