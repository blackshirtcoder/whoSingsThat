#!/opt/wst/venv/bin/python -IB
"""Manual wxclock MP3 publication. Never opens a WST database."""

import argparse
import ctypes
import fcntl
import hashlib
import http.client
import json
import os
import pwd
import shutil
import stat
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path

CONFIG = Path("/etc/wst/wxclock-music.json")
BASE = Path("/srv/wst")
SELECTIONS = ("BigBand & Jazz (mine)", "Ragtime", "Rock")
MANIFEST = ".wst-inventory.json"
DIR = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
START = time.monotonic()


class Refused(Exception):
    pass


def require(condition, message):
    if not condition:
        raise Refused(message)


def log(*args):
    print(f"[{time.monotonic() - START:.1f}s]", *args, flush=True)


def encode(data):
    return json.dumps(
        data, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode()


def digest(data):
    return hashlib.sha256(encode(data)).hexdigest()


def mount_id(fd):
    for line in Path(f"/proc/self/fdinfo/{fd}").read_text().splitlines():
        if line.startswith("mnt_id:"):
            return int(line.split()[1])
    raise Refused("missing mount ID")


@contextmanager
def opened(name, parent=None, flags=DIR):
    fd = os.open(name, flags, dir_fd=parent)
    try:
        yield fd
    finally:
        os.close(fd)


@contextmanager
def directory(path):
    require(path.is_absolute() and ".." not in path.parts, "unsafe directory")
    fd = os.open("/", DIR)
    try:
        for part in path.parts[1:]:
            child = os.open(part, DIR, dir_fd=fd)
            os.close(fd)
            fd = child
        yield fd
    finally:
        os.close(fd)


def identity(fd):
    s = os.fstat(fd)
    return [mount_id(fd), s.st_dev, s.st_ino]


def verify_mount(fd, point, kind, share=None):
    for line in Path("/proc/self/mountinfo").read_text().splitlines():
        fields, details = line.split(" - ", 1)
        left = fields.split()
        if int(left[0]) == mount_id(fd):
            fs, source = details.split()[:2]
            require(
                left[3:5] == ["/", str(point)]
                and fs == kind
                and (share is None or source == share),
                f"wrong mount at {point}",
            )
            return
    raise Refused(f"detached mount {point}")


def local_device(uuid):
    s = (Path("/dev/disk/by-uuid") / uuid).stat()
    require(stat.S_ISBLK(s.st_mode), "invalid destination device")
    return s.st_rdev


def signature(s):
    return [s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns]


def inventory(root, folders, *, hashes=False, local=None, durable=False):
    """Walk pinned directories. Include source directory identities in approvals."""
    files, dirs, content = {}, {}, {}
    mid = mount_id(root)

    def access(s, folder):
        if local is not None:
            mode = 0o750 if folder else 0o640
            require(
                (s.st_uid, s.st_gid, stat.S_IMODE(s.st_mode)) == (*local, mode),
                "unsafe mirror permissions",
            )
            if not folder:
                require(s.st_nlink == 1, "linked mirror file")

    def visit(fd, prefix):
        before = os.fstat(fd)
        require(mount_id(fd) == mid, f"nested mount {prefix!r}")
        access(before, True)
        dirs[prefix] = signature(before)
        for name in sorted(os.listdir(fd)):
            rel = prefix + "/" + name
            rel.encode("utf-8")
            s = os.stat(name, dir_fd=fd, follow_symlinks=False)
            if stat.S_ISDIR(s.st_mode):
                with opened(name, fd) as sub:
                    require(
                        os.path.samestat(s, os.fstat(sub)), f"directory changed {rel!r}"
                    )
                    visit(sub, rel)
                continue
            require(stat.S_ISREG(s.st_mode), f"special file or symlink {rel!r}")
            if not name.casefold().endswith(".mp3"):
                require(local is None, f"unexpected local file {rel!r}")
                continue
            require(s.st_size > 0, f"empty recording {rel!r}")
            access(s, False)
            files[rel] = signature(s)
            with opened(name, fd, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK) as audio:
                require(
                    mount_id(audio) == mid and signature(os.fstat(audio)) == files[rel],
                    f"recording changed {rel!r}",
                )
                if hashes:
                    h = hashlib.sha256()
                    while block := os.read(audio, 1024 * 1024):
                        h.update(block)
                    content[rel] = [s.st_size, h.hexdigest()]
                    if len(content) % 500 == 0:
                        log("hashed", len(content), "MP3s")
                if durable:
                    os.fsync(audio)
                require(
                    signature(os.fstat(audio)) == files[rel], f"unstable file {rel!r}"
                )
        if durable:
            os.fsync(fd)
        require(
            signature(os.fstat(fd)) == dirs[prefix], f"unstable directory {prefix!r}"
        )

    if local is not None:
        access(os.fstat(root), True)
        require(
            set(os.listdir(root)) - {MANIFEST} == set(folders), "invalid mirror root"
        )
    for folder in folders:
        count = len(files)
        with opened(folder, root) as fd:
            visit(fd, folder)
        require(len(files) > count, f"empty selection {folder!r}")
    return {"root": identity(root), "dirs": dirs, "files": files}, content


def path_digest(tree):
    return digest(sorted([p, s[1]] for p, s in tree["files"].items()))


def plan_id(config, old, tree, content):
    return digest([config, old, tree]) + "." + digest(content)


def report(old, new):
    for action, paths in [
        ("ADD", new.keys() - old.keys()),
        ("REMOVE", old.keys() - new.keys()),
        ("REPLACE", {k for k in old.keys() & new.keys() if old[k] != new[k]}),
    ]:
        print(action, len(paths))
        for path in sorted(paths):
            print(action, repr(path), old.get(path), new.get(path))
    log("candidate", len(new), "MP3s", sum(x[0] for x in new.values()), "bytes")


@contextmanager
def source(config):
    point = Path(config["mount"])
    with directory(point) as mount, directory(point / config["source"]) as root:
        verify_mount(mount, point, "cifs", config["share"])
        require(mount_id(root) == mount_id(mount), "source root overmounted")
        yield root


def sync_dir(path):
    with directory(path) as fd:
        os.fsync(fd)


def save(path, data):
    with opened(
        path.with_suffix(".tmp"),
        flags=os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW,
    ) as fd:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "wb", closefd=False) as f:
            f.write(encode(data))
            f.flush()
            os.fsync(fd)
    path.with_suffix(".tmp").replace(path)
    sync_dir(path.parent)


def exchange(a, b):
    # Linux renameat2(RENAME_EXCHANGE) leaves both names populated.
    fn = ctypes.CDLL(None, use_errno=True).renameat2
    if fn(-100, os.fsencode(a), -100, os.fsencode(b), 2):
        code = ctypes.get_errno()
        raise OSError(code, os.strerror(code))
    sync_dir(a.parent)
    sync_dir(b.parent)


def run_system(*args):
    return subprocess.run(
        ["/usr/bin/systemctl", *args, "wst.service"],
        check=True,
        text=True,
        stdout=subprocess.PIPE,
    ).stdout.strip()


def status():
    state = run_system("show", "-p", "ActiveState", "--value")
    require(state in ("active", "inactive"), f"unexpected service state {state}")
    return state == "active"


def probe(*, require_idle=True):
    # RC1 sets catalog_mutations_allowed only in NO_GAME, with no mutation,
    # import, rebuild admission or maintenance in progress.
    c = http.client.HTTPConnection("127.0.0.1", 8000, timeout=4)
    try:
        c.request("GET", "/api/admin/maintenance")
        r = c.getresponse()
        require(r.status == 200, "maintenance probe unavailable")
        body = json.load(r)
        if require_idle:
            require(
                body["active"] is False and body["catalog_mutations_allowed"] is True,
                "game or maintenance active",
            )
    finally:
        c.close()


class Service:
    running = staticmethod(status)

    def stop(self):
        probe()
        run_system("stop")
        require(
            not status() and run_system("show", "-p", "Result", "--value") == "success",
            "unclean shutdown",
        )

    def start(self):
        try:
            run_system("start")
            for _ in range(40):
                try:
                    probe(require_idle=False)
                    return
                except OSError, http.client.HTTPException:
                    time.sleep(0.5)
            raise Refused("WST did not become ready")
        except Refused, subprocess.CalledProcessError:
            # Cancel a failed start's automatic retries before rolling back.
            run_system("stop")
            run_system("reset-failed")
            raise


def metadata(root, paths):
    from who_sings_that.catalog.fingerprint import recording_fingerprint
    from who_sings_that.catalog.metadata import extract_track_metadata
    from who_sings_that.catalog.models import MediaStatus, MetadataStatus

    rows = []
    for rel in sorted(paths):
        m = extract_track_metadata(root, rel)
        parts = [m.artist, m.title, m.duration_seconds, m.file_size_bytes]
        fp = recording_fingerprint(*parts)
        require(
            m.media_status == MediaStatus.VALID
            and m.metadata_status == MetadataStatus.COMPLETE
            and fp,
            f"invalid MP3 metadata {rel!r}",
        )
        rows.append([rel, *parts, fp])
    return digest(rows)


def rsync(src, dst, files):
    cmd = [
        "/usr/bin/rsync",
        "--dirs",
        "--relative",
        "--times",
        "--one-file-system",
        "--one-file-system",
        "--from0",
        "--files-from=-",
        "--perms",
        "--chmod=D750,F640",
        "--stats",
        "--",
        f"/proc/self/fd/{src}/",
        f"/proc/self/fd/{dst}/",
    ]
    subprocess.run(
        cmd,
        check=True,
        input=b"".join(os.fsencode(p) + b"\0" for p in sorted(files)),
        pass_fds=(src, dst),
        env={"PATH": "/usr/bin:/bin", "LC_ALL": "C.UTF-8"},
    )


class Mirror:
    def __init__(self, config, base=BASE, service=None, gid=None):
        self.cfg = config
        self.base = base
        self.live = base / "music"
        self.stage = base / "music-staging"
        self.prev = base / "music-previous"
        self.pending = base / ".publishing"
        self.resume = base / ".published"
        self.gid = pwd.getpwnam("wst").pw_gid if gid is None else gid
        self.owner = (os.geteuid(), self.gid)
        self.service = service or Service()
        self.folders = config["folders"]
        require(tuple(self.folders) == SELECTIONS, "unexpected selections")

    def local(self):
        with directory(self.base) as fd:
            verify_mount(fd, Path("/"), "ext4")
            s = os.fstat(fd)
            require(
                s.st_dev == local_device(self.cfg["local_uuid"]),
                "wrong local filesystem",
            )
            require(
                (s.st_uid, s.st_gid, stat.S_IMODE(s.st_mode)) == (*self.owner, 0o750),
                "unsafe WST parent",
            )
            for p in (self.stage, self.prev, self.live):
                with opened(p.name, fd) as sub:
                    require(mount_id(sub) == mount_id(fd), "unexpected local mount")
                    if p != self.live:
                        d = os.fstat(sub)
                        require(
                            d.st_uid == os.geteuid()
                            and stat.S_IMODE(d.st_mode) == 0o700,
                            "unsafe private directory",
                        )
            # No nested mounts, including bind mounts in stale scratch trees.
            for line in Path("/proc/self/mountinfo").read_text().splitlines():
                require(
                    not line.split()[4].startswith(str(self.base) + "/"),
                    "nested local mount",
                )

    @contextmanager
    def locked(self):
        with directory(self.base) as fd:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            self.local()
            yield

    def scan(self, path, full=False, durable=False):
        with directory(path) as fd:
            tree, data = inventory(
                fd, self.folders, local=self.owner, hashes=full, durable=durable
            )
            require(identity(fd)[0] == self.mid, "local mount changed")
            return tree, data

    @property
    def mid(self):
        with directory(self.base) as fd:
            return mount_id(fd)

    def verified(self, path, full=False):
        manifest = path / MANIFEST
        with (
            directory(path) as root,
            opened(MANIFEST, root, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK) as fd,
        ):
            s = os.fstat(fd)
            require(
                stat.S_ISREG(s.st_mode)
                and s.st_uid == os.geteuid()
                and stat.S_IMODE(s.st_mode) == 0o600
                and s.st_nlink == 1
                and mount_id(fd) == self.mid,
                f"unsafe manifest {manifest}",
            )
            with os.fdopen(fd, "rb", closefd=False) as f:
                payload = json.load(f)
        require(payload["digest"] == digest(payload["inventory"]), "corrupt inventory")
        known = payload["inventory"]
        tree, content = self.scan(path, full)
        # Mount IDs change on reboot, directory and file inodes remain local.
        require(
            known["inode"] == tree["root"][2]
            and tree["files"] == known["files"]
            and tree["dirs"] == known["dirs"],
            "local inventory mismatch",
        )
        require(set(known["content"]) == set(tree["files"]), "incomplete manifest")
        if full:
            require(known["content"] == content, "checksum mismatch")
        return known["content"]

    def guard(self, full=False):
        self.local()
        require(not self.pending.exists(), "interrupted publication, run --recover")
        data = self.verified(self.live, full)
        require(not self.pending.exists(), "publication in progress")
        log("verified published inventory", len(data), digest(data))
        return data

    def capacity(self, tree):
        sizes = [s[1] for s in tree["files"].values()]
        st = os.statvfs(self.base)
        reserve = max(1, self.cfg["reserve_gib"]) * 1024**3
        n = len(sizes) + len(tree["dirs"]) + 10
        require(
            st.f_bavail * st.f_frsize >= sum(sizes) + n * st.f_frsize + reserve
            and st.f_favail >= n,
            "insufficient space or inodes",
        )

    def stage_files(self, tree):
        self.local()
        self.capacity(tree)
        path = self.stage / "music"
        require(set(os.listdir(self.stage)) <= {"music"}, "unexpected staging contents")
        if path.exists():
            require(path.is_dir() and not path.is_symlink(), "invalid staging tree")
            shutil.rmtree(path)
        path.mkdir(mode=0o750)
        os.chown(path, -1, self.gid)
        path.chmod(0o750)
        started = time.monotonic()
        with source(self.cfg) as src, directory(path) as dst:
            require(
                identity(src) == tree["root"] and mount_id(dst) == self.mid,
                "changed mount",
            )
            # Explicit directory entries preserve empty subdirectories, without
            # allowing rsync to discover extra files by recursion.
            rsync(src, dst, tree["files"].keys() | tree["dirs"].keys())
        log("rsync seconds", round(time.monotonic() - started, 2))
        for folder, dirs, files, fd in os.fwalk(path, onerror=raise_error):
            for name in dirs + files:
                os.chown(name, -1, self.gid, dir_fd=fd, follow_symlinks=False)
        return path

    def read_source(self, full=False):
        with source(self.cfg) as fd:
            require(
                os.fstat(fd).st_dev != self.base.stat().st_dev,
                "source and destination overlap",
            )
            return inventory(fd, self.folders, hashes=full)

    def sync(self, approval=None, removals=None, window=False):
        require(
            not self.pending.exists() and not self.resume.exists(),
            "run --recover first",
        )
        initial = not os.listdir(self.live)
        if initial:
            require(not os.listdir(self.prev), "missing published generation")
        was_running = self.service.running() if approval else False
        old = {} if initial else self.guard()
        tree, content = self.read_source(full=not approval)
        if initial:
            require(
                path_digest(tree) == self.cfg["initial_paths"],
                "initial M02 paths or sizes differ",
            )
        old_dirs = set() if initial else set(self.scan(self.live)[0]["dirs"])
        new_dirs = set(tree["dirs"])
        removed = sorted(
            (old.keys() - tree["files"].keys()) | {d + "/" for d in old_dirs - new_dirs}
        )
        if not approval:
            require(self.read_source()[0] == tree, "source changed during preview")
            report(old, content)
            for d in sorted(new_dirs ^ old_dirs):
                print("ADD DIR" if d in new_dirs else "REMOVE DIR", repr(d))
            if removed:
                print(
                    "Additional deletion approval required: --remove", digest(removed)
                )
            token = plan_id(self.cfg, old, tree, content)
            print("Approval: --apply", token)
            return token
        require(
            approval.split(".")[0] == digest([self.cfg, old, tree]), "stale preview"
        )
        require(
            not removed or removals == digest(removed), "missing exact removal approval"
        )
        if (
            old
            and new_dirs == old_dirs
            and approval == plan_id(self.cfg, old, tree, old)
        ):
            require(
                self.read_source(True) == (tree, old), "source changed since preview"
            )
            self.guard(True)
            log("no changes")
            return
        require(not was_running or window, "running WST needs --maintenance-window")
        candidate = self.stage_files(tree)
        verify_start = time.monotonic()
        staged, data = self.scan(candidate, True, True)
        require(
            set(staged["dirs"]) == new_dirs, "incomplete staged directory structure"
        )
        require(
            approval == plan_id(self.cfg, old, tree, data),
            "candidate differs from approval",
        )
        log("staged SHA-256", digest(data))
        if initial:
            observed = metadata(candidate, data)
            log("initial catalog metadata", observed)
            require(
                observed == self.cfg["initial_metadata"],
                "initial M02 metadata mismatch",
            )
        require(self.read_source(True) == (tree, data), "source changed during staging")
        require(self.read_source()[0] == tree, "source changed during verification")
        require(
            self.scan(candidate)[0] == staged, "candidate changed during verification"
        )
        record = {
            "inode": staged["root"][2],
            "dirs": staged["dirs"],
            "files": staged["files"],
            "content": data,
        }
        save(candidate / MANIFEST, {"inventory": record, "digest": digest(record)})
        sync_dir(self.stage)
        require(self.verified(candidate) == data, "invalid staged generation")
        if old:
            require(self.guard(True) == old, "published inventory changed")
        require(self.read_source()[0] == tree, "source changed before publication")
        log("verification seconds", round(time.monotonic() - verify_start, 2))
        require(
            self.service.running() == was_running,
            "service state changed during staging",
        )
        self.publish(False, window)

    def publish(self, rollback, window):
        self.local()
        require(
            not self.pending.exists() and not self.resume.exists(), "recovery required"
        )
        other = (self.prev if rollback else self.stage) / "music"
        if rollback:
            self.guard(True)
            self.verified(other, True)
        running = self.service.running()
        require(
            not running or window, "reserve a quiet window and use --maintenance-window"
        )
        record = {
            "was_running": running,
            "old": self.live.stat().st_ino,
            "stage": self.stage.stat().st_ino,
            "rollback": rollback,
            "initial": not os.listdir(self.live),
        }
        save(self.pending, record)
        try:
            if running:
                self.service.stop()
            require(not self.service.running(), "service still running")
            self.local()
            exchange(self.live, other)
            if not rollback and not record["initial"]:
                exchange(self.stage, self.prev)
            self.verified(self.live)
            self.pending.replace(self.resume)
            sync_dir(self.base)
            if running:
                self.service.start()
            self.resume.unlink()
            sync_dir(self.base)
            log("publication complete, service", "running" if running else "stopped")
        except BaseException:
            self.recover()
            raise

    def recover(self):
        """Return to the original inode arrangement, even after a second interruption."""
        self.local()
        require(
            self.pending.exists() != self.resume.exists(),
            "expected one publication record",
        )
        if self.resume.exists():
            self.resume.replace(self.pending)
            sync_dir(self.base)
        r = json.loads(self.pending.read_bytes())
        if self.live.stat().st_ino != r["old"]:
            if self.service.running():
                self.service.stop()
            if self.stage.stat().st_ino != r["stage"]:
                require(
                    self.prev.stat().st_ino == r["stage"], "unknown staging generation"
                )
                exchange(self.stage, self.prev)
            other = (self.prev if r["rollback"] else self.stage) / "music"
            require(
                other.stat().st_ino == r["old"], "cannot identify rollback generation"
            )
            exchange(self.live, other)
        if r["initial"]:
            require(not os.listdir(self.live), "unexpected initial state")
        else:
            self.verified(self.live)
        if r["was_running"] and not self.service.running():
            # The old publication is complete. Permit startup only after validation.
            self.pending.replace(self.resume)
            sync_dir(self.base)
            self.service.start()
            self.resume.unlink()
        else:
            self.pending.unlink()
        sync_dir(self.base)
        log("original publication restored")


def raise_error(exc):
    raise exc


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--apply", metavar="APPROVAL")
    action.add_argument("--rollback", action="store_true")
    action.add_argument("--recover", action="store_true")
    action.add_argument("--check", action="store_true")
    action.add_argument("--verify", action="store_true")
    parser.add_argument("--remove", metavar="APPROVAL")
    parser.add_argument("--maintenance-window", action="store_true")
    args = parser.parse_args()
    require(os.geteuid() == 0, "run as administrator")
    os.umask(0o077)
    config = json.loads(CONFIG.read_bytes())
    require(
        (config["mount"], config["share"], config["source"])
        == ("/mnt/synology01", "//synology01/syn01", "audio/Music"),
        "unexpected source configuration",
    )
    mirror = Mirror(config)
    if args.check:
        mirror.guard()
        return
    with mirror.locked():
        if args.recover:
            mirror.recover()
        elif args.rollback:
            mirror.publish(True, args.maintenance_window)
        elif args.verify:
            mirror.guard(True)
        else:
            mirror.sync(args.apply, args.remove, args.maintenance_window)


if __name__ == "__main__":
    try:
        main()
    except (
        OSError,
        Refused,
        ValueError,
        subprocess.SubprocessError,
        http.client.HTTPException,
    ) as error:
        sys.exit(f"wxclock-music: {error}")
