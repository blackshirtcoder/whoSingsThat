#!/usr/bin/python3 -IB
"""Synchronize selected NAS music folders to a local music directory."""

import argparse
import codecs
import fcntl
import grp
import json
import os
import re
import selectors
import shutil
import stat
import subprocess
import sys
import tempfile
import time
from collections import Counter
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass
from pathlib import Path


class SyncError(Exception):
    pass


@dataclass(frozen=True)
class Config:
    source_mount: Path
    source_mount_source: str
    source_root: Path
    destination_mount: Path
    destination_uuid: str
    destination_root: Path
    folders: tuple


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise SyncError(f"Duplicate configuration key {key!r}")
        result[key] = value
    return result


def absolute_path(value):
    if not isinstance(value, str) or not value.startswith("/"):
        raise SyncError(f"Expected an absolute path, got {value!r}")
    if any(part in ("", ".", "..") or "\x00" in part for part in value[1:].split("/")):
        raise SyncError(f"Expected a normalized absolute path, got {value!r}")
    value.encode("utf-8")
    return Path(value)


def exfat_name(name):
    return (
        name not in ("", ".", "..")
        and not name.endswith(".")
        and all(ord(char) >= 32 and char not in '<>:"/\\|?*' for char in name)
        and len(name.encode("utf-16-le")) <= 510
    )


def load_config(path):
    with open(path, encoding="utf-8") as file:
        data = json.load(file, object_pairs_hook=unique_keys)
    if not isinstance(data, dict) or data.keys() != Config.__dataclass_fields__.keys():
        raise SyncError(
            "Configuration must contain exactly the keys in music-sync.example.json"
        )

    source_mount = absolute_path(data["source_mount"])
    source_root = absolute_path(data["source_root"])
    destination_mount = (
        Path("/")
        if data["destination_mount"] == "/"
        else absolute_path(data["destination_mount"])
    )
    destination_root = absolute_path(data["destination_root"])
    source_identity = data["source_mount_source"]
    uuid = data["destination_uuid"]
    if not isinstance(source_identity, str) or not re.fullmatch(
        r"//[^/\x00]+/[^/\x00]+", source_identity
    ):
        raise SyncError(
            "source_mount_source must identify a CIFS share as //host/share"
        )
    if not source_root.is_relative_to(source_mount):
        raise SyncError("Source root must be on the configured NAS mount")
    if source_mount.is_relative_to(destination_root) or destination_root.is_relative_to(
        source_mount
    ):
        raise SyncError("Source and destination must be disjoint")
    if destination_mount == Path("/"):
        if not isinstance(uuid, str) or not re.fullmatch(
            r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}", uuid
        ):
            raise SyncError("Expected a lowercase ext4 UUID")
        if destination_root.parent == destination_mount:
            raise SyncError("Expected a dedicated local music directory")
    else:
        if not isinstance(uuid, str) or not re.fullmatch(
            r"[0-9a-fA-F]{4}-[0-9a-fA-F]{4}", uuid
        ):
            raise SyncError("Expected an exFAT UUID")
        uuid = uuid.upper()
        if destination_root.parent != destination_mount or not exfat_name(
            destination_root.name
        ):
            raise SyncError("Expected a dedicated music directory directly on the SSD")
        if source_mount.is_relative_to(
            destination_mount
        ) or destination_mount.is_relative_to(source_mount):
            raise SyncError("Mount paths overlap")

    raw_folders = data["folders"]
    if not isinstance(raw_folders, list) or not raw_folders:
        raise SyncError("folders must be a nonempty list of relative directory paths")
    folders = {}
    prefixes = {}
    for folder in raw_folders:
        if not isinstance(folder, str):
            raise SyncError(f"Invalid selected folder {folder!r}")
        parts = tuple(folder.split("/"))
        if not all(exfat_name(part) for part in parts):
            raise SyncError(f"Invalid selected folder {folder!r}")
        folded = tuple(part.casefold().upper() for part in parts)
        if folded in folders:
            raise SyncError(f"Duplicate or case-conflicting selected folder {folder!r}")
        folders[folded] = parts
        for length in range(1, len(parts) + 1):
            previous = prefixes.setdefault(folded[:length], parts[:length])
            if previous != parts[:length]:
                raise SyncError(f"Case-conflicting selected folder {folder!r}")
    for folded, parts in folders.items():
        if any(folded[:length] in folders for length in range(1, len(folded))):
            raise SyncError(f"Overlapping selected folder {'/'.join(parts)!r}")
    return Config(
        source_mount,
        source_identity,
        source_root,
        destination_mount,
        uuid,
        destination_root,
        tuple(folders.values()),
    )


@dataclass(frozen=True)
class Mount:
    device: str
    root: str
    point: Path
    filesystem: str
    source: str


def unescape_mount_field(field):
    return re.sub(r"\\([0-7]{3})", lambda match: chr(int(match[1], 8)), field)


def mount_table():
    mounts = {}
    with open(
        "/proc/self/mountinfo", encoding="utf-8", errors="surrogateescape"
    ) as file:
        for line in file:
            left, right = line.rstrip("\n").split(" - ", 1)
            mount_id, _, device, root, point, *_ = left.split()
            filesystem, source, *_ = right.split()
            mounts[int(mount_id)] = Mount(
                device,
                unescape_mount_field(root),
                Path(unescape_mount_field(point)),
                filesystem,
                unescape_mount_field(source),
            )
    return mounts


def mount_id(fd):
    with open(f"/proc/self/fdinfo/{fd}", encoding="ascii") as file:
        for line in file:
            if line.startswith("mnt_id:"):
                return int(line.split()[1])
    raise SyncError("Linux did not report a mount ID for an open directory")


def uuid_device(uuid):
    device = os.stat(Path("/dev/disk/by-uuid") / uuid)
    if not stat.S_ISBLK(device.st_mode):
        raise SyncError(f"UUID {uuid} does not identify a block device")
    return f"{os.major(device.st_rdev)}:{os.minor(device.st_rdev)}"


@contextmanager
def directory(
    parts,
    *,
    parent=None,
    expected_mount=None,
    create=False,
    allow_missing=False,
    gid=None,
):
    """Walk directory components using descriptors so symlinks are never followed."""
    fd = os.open(
        "/" if parent is None else ".", os.O_RDONLY | os.O_DIRECTORY, dir_fd=parent
    )
    try:
        for part in parts:
            flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
            try:
                child = os.open(part, flags, dir_fd=fd)
            except FileNotFoundError:
                if create:
                    os.mkdir(part, mode=0o750, dir_fd=fd)
                    child = os.open(part, flags, dir_fd=fd)
                    if gid is not None:
                        try:
                            os.fchown(child, -1, gid)
                            os.fchmod(child, 0o750)
                        except BaseException:
                            os.close(child)
                            raise
                elif allow_missing:
                    yield None
                    return
                else:
                    raise
            os.close(fd)
            fd = child
            if expected_mount is not None and mount_id(fd) != expected_mount:
                raise SyncError(f"Unexpected mount at directory component {part!r}")
        yield fd
    finally:
        os.close(fd)


def verify_mounts(config, source_id, destination_id):
    # Open the configured paths again to detect unmounts and overmounts.
    with (
        directory(config.source_mount.parts[1:]) as source,
        directory(config.destination_mount.parts[1:]) as destination,
    ):
        if (mount_id(source), mount_id(destination)) != (source_id, destination_id):
            raise SyncError("A configured mount changed during synchronization")
    mounts = mount_table()
    source = mounts.get(source_id)
    destination = mounts.get(destination_id)
    if (
        source is None
        or source.point != config.source_mount
        or source.root != "/"
        or source.filesystem != "cifs"
        or source.source != config.source_mount_source
    ):
        raise SyncError(
            f"Expected CIFS share {config.source_mount_source} at {config.source_mount}"
        )
    if (
        destination is None
        or destination.point != config.destination_mount
        or destination.root != "/"
    ):
        raise SyncError(f"Expected a mounted destination at {config.destination_mount}")
    filesystem = "ext4" if config.destination_mount == Path("/") else "exfat"
    if destination.filesystem != filesystem or destination.device != uuid_device(
        config.destination_uuid
    ):
        raise SyncError(
            f"Expected {filesystem} filesystem with UUID {config.destination_uuid} at {config.destination_mount}"
        )
    if source_id == destination_id or source.device == destination.device:
        raise SyncError("Source and destination must be on distinct filesystems")
    for identity, mount in mounts.items():
        if identity not in (source_id, destination_id) and (
            mount.point.is_relative_to(config.source_root)
            or mount.point.is_relative_to(config.destination_root)
        ):
            raise SyncError(f"Unexpected nested mount at {mount.point}")


STATS = {
    "Number of files": ("Entries", ""),
    "Number of created files": ("Created", ""),
    "Number of deleted files": ("Deleted", ""),
    "Number of regular files transferred": ("Files transferred", ""),
    "Total file size": ("Total file size", "bytes"),
    "Total transferred file size": ("Transferred size", "bytes"),
    "Total bytes sent": ("Sent", "bytes"),
    "Total bytes received": ("Received", "bytes"),
}
DETAIL_STATS = {
    "Literal data",
    "Matched data",
    "File list size",
    "File list generation time",
    "File list transfer time",
}


def color(text, code, stream):
    if stream.isatty() and "NO_COLOR" not in os.environ:
        return f"\033[{code}m{text}\033[0m"
    return text


def message(text, code, stream=None):
    stream = sys.stdout if stream is None else stream
    print(color(text, code, stream), file=stream, flush=True)


def print_stats(stats, elapsed=None):
    rows = [
        (label, f"{stats[key]:,}", unit)
        for key, (label, unit) in STATS.items()
        if key in stats
    ]
    if elapsed is not None:
        rows.append(("Elapsed", f"{elapsed:,.3f}", "s"))
    if not rows:
        return
    label_width = max(len(label) for label, _, _ in rows)
    value_width = max(len(value) for _, value, _ in rows)
    for label, value, unit in rows:
        label = color(f"{label:<{label_width}}", 92, sys.stdout)
        value = color(f"{value:>{value_width}}", 93, sys.stdout)
        suffix = f" {unit}" if unit else ""
        print(f"{label}  {value}{suffix}", flush=True)


def rsync_output_line(line, stats):
    key, _, value = line.partition(": ")
    if key in STATS:
        match = re.match(r"([0-9,]+)(?: |$)", value)
        if match:
            stats[key] = int(match[1].replace(",", ""))
            return
    if key in DETAIL_STATS or re.match(r"(?:sent|total size is) [0-9,]+ ", line):
        return
    if line.startswith(("*deleting", "IO error encountered")):
        message(line, 91)
    elif line.strip():
        print(line, flush=True)


def stream_rsync(process):
    stats = Counter()
    pending = ""
    in_progress = False
    stdout_decoder = codecs.getincrementaldecoder("utf-8")(errors="replace")
    stderr_decoder = codecs.getincrementaldecoder("utf-8")(errors="replace")
    with selectors.DefaultSelector() as selector:
        selector.register(process.stdout, selectors.EVENT_READ)
        selector.register(process.stderr, selectors.EVENT_READ)
        while selector.get_map():
            for key, _ in selector.select():
                stream = key.fileobj
                chunk = stream.read1(8192)
                if not chunk:
                    selector.unregister(stream)
                if stream is process.stderr:
                    diagnostic = stderr_decoder.decode(chunk, final=not chunk)
                    if diagnostic:
                        sys.stderr.write(color(diagnostic, 91, sys.stderr))
                        sys.stderr.flush()
                    continue
                output = stdout_decoder.decode(chunk, final=not chunk)
                for fragment in re.split(r"([\r\n])", output):
                    if in_progress:
                        # A carriage return begins an rsync progress update.
                        # Forward it immediately, even before a newline arrives.
                        sys.stdout.write(fragment)
                        sys.stdout.flush()
                        in_progress = fragment != "\n"
                    elif fragment == "\r":
                        rsync_output_line(pending, stats)
                        pending = ""
                        sys.stdout.write(fragment)
                        sys.stdout.flush()
                        in_progress = True
                    elif fragment == "\n":
                        rsync_output_line(pending, stats)
                        pending = ""
                    else:
                        pending += fragment
    rsync_output_line(pending, stats)
    return stats


def local_group(fd):
    try:
        gid = grp.getgrnam("wst").gr_gid
    except KeyError as error:
        raise SyncError("Missing wst group") from error
    info = os.fstat(fd)
    if os.geteuid() or (info.st_uid, info.st_gid, stat.S_IMODE(info.st_mode)) != (
        0,
        gid,
        0o750,
    ):
        raise SyncError("Run as root with an existing root:wst 0750 music directory")
    return gid


def run_sync(config, apply, *, checksum=False):
    start = time.monotonic()
    action = "APPLY" if apply else "PREVIEW"
    comparison = "full-content checksums" if checksum else "size and modification time"
    message(f"{action} comparison: {comparison}", 96)
    totals = Counter()
    rsync = shutil.which("rsync")
    if rsync is None:
        raise SyncError("rsync is required on PATH")
    with ExitStack() as stack:
        source_mount = stack.enter_context(directory(config.source_mount.parts[1:]))
        destination_mount = stack.enter_context(
            directory(config.destination_mount.parts[1:])
        )
        source_id, destination_id = mount_id(source_mount), mount_id(destination_mount)
        verify_mounts(config, source_id, destination_id)

        source_prefix = config.source_root.relative_to(config.source_mount).parts

        def selected_source(parts):
            return directory(
                source_prefix + parts, parent=source_mount, expected_mount=source_id
            )

        relative = config.destination_root.relative_to(config.destination_mount).parts
        # Lock the parent of the dedicated music root on both hosts.
        parent = stack.enter_context(
            directory(
                relative[:-1], parent=destination_mount, expected_mount=destination_id
            )
        )
        lock = fcntl.LOCK_EX if apply else fcntl.LOCK_SH
        try:
            fcntl.flock(parent, lock | fcntl.LOCK_NB)
        except BlockingIOError as error:
            raise SyncError("Another synchronization is running") from error

        gid = None
        root = parent
        prefix = relative[-1:]
        if config.destination_mount == Path("/"):
            root = stack.enter_context(
                directory(prefix, parent=parent, expected_mount=destination_id)
            )
            gid = local_group(root)
            prefix = ()

        def selected_destination(parts, create=False):
            return directory(
                prefix + parts,
                parent=root,
                expected_mount=destination_id,
                create=create,
                gid=gid,
                allow_missing=not create,
            )

        # Validate every mapping before creating even the first directory.
        for parts in config.folders:
            with selected_source(parts), selected_destination(parts):
                pass

        for parts in config.folders:
            verify_mounts(config, source_id, destination_id)
            with (
                selected_source(parts) as source,
                selected_destination(parts, create=apply) as destination,
                ExitStack() as preview,
            ):
                message(f"\n{action} {'/'.join(parts)!r}", 96)
                if destination is None:
                    empty = preview.enter_context(
                        tempfile.TemporaryDirectory(dir="/tmp")
                    )
                    destination = preview.enter_context(
                        directory(Path(empty).parts[1:])
                    )
                verify_mounts(config, source_id, destination_id)
                stats = run_rsync(rsync, source, destination, apply, gid, checksum)
                verify_mounts(config, source_id, destination_id)
                print_stats(stats)
                totals.update(stats)

    message(f"\n{action} totals ({len(config.folders)} selected directories)", 96)
    print_stats(totals, time.monotonic() - start)
    message(f"{action} complete", 92)


def run_rsync(rsync, source, destination, apply, gid, checksum):
    command = [
        rsync,
        "--recursive",
        "--times",
        "--one-file-system",
        "--one-file-system",
        "--delete-after",
        "--itemize-changes",
        "--info=progress2,stats2",
        "--outbuf=N",
    ]
    if gid is not None:
        command.extend(("--perms", "--group", f"--chown=:{gid}", "--chmod=D0750,F0640"))
    else:
        command.append("--chmod=Du=rwx,Dgo=rx,Fu=rw,Fgo=r")
    if checksum:
        command.append("--checksum")
    if not apply:
        command.append("--dry-run")
    command.extend(("--", f"/proc/self/fd/{source}/", f"/proc/self/fd/{destination}/"))
    # Discard inherited rsync overrides, including RSYNC_PROTECT_ARGS and
    # RSYNC_OLD_ARGS. All transfers are local paths with explicit arguments.
    environment = {
        key: value for key, value in os.environ.items() if not key.startswith("RSYNC_")
    }
    environment["LC_ALL"] = "C.UTF-8"
    with subprocess.Popen(
        command,
        pass_fds=(source, destination),
        env=environment,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    ) as process:
        try:
            stats = stream_rsync(process)
            status = process.wait()
        except BaseException:
            process.kill()
            raise
    if status:
        raise subprocess.CalledProcessError(status, command)
    return stats


def main():
    parser = argparse.ArgumentParser(
        prog="sync-music", allow_abbrev=False, description=__doc__
    )
    parser.add_argument("config_path", type=Path)
    parser.add_argument(
        "--apply", action="store_true", help="write changes to local music"
    )
    parser.add_argument(
        "--checksum",
        action="store_true",
        help="read equal-size files on both sides to compare content (default: size and modification time)",
    )
    args = parser.parse_args()
    try:
        run_sync(load_config(args.config_path), args.apply, checksum=args.checksum)
    except subprocess.CalledProcessError as error:
        message(
            f"sync-music: rsync failed with status {error.returncode}", 91, sys.stderr
        )
        return error.returncode if error.returncode > 0 else 128 - error.returncode
    except (OSError, ValueError, SyncError) as error:
        message(f"sync-music: {error}", 91, sys.stderr)
        return 1
    except KeyboardInterrupt:
        message("sync-music: interrupted", 91, sys.stderr)
        return 130
    return 0


if __name__ == "__main__":
    sys.exit(main())
