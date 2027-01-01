"""Stage only the accepted MP-03 files. Run once as root outside the service."""

import json
import os
import shutil
import stat
from pathlib import Path


def copy(root, manifest, mounts, target):
    queue = json.loads(manifest.read_bytes())
    lines = mounts.read_text().splitlines()
    if len(queue) != 15:
        raise ValueError("Unexpected queue")
    target.mkdir()
    rock = target / "Rock"
    rock.mkdir()
    for number, item in enumerate(queue, 1):
        prefix = 'BindReadOnlyPaths="-'
        suffix = f':/opt/mp-auth/audio/{number}.mp3"'
        (mount,) = [s for s in lines if s.startswith(prefix) and s.endswith(suffix)]
        path = Path(mount[len(prefix) : -len(suffix)])
        if not path.is_relative_to(root) or path.resolve(strict=True) != path:
            raise ValueError("Invalid source")
        with path.open("rb") as src:
            info = os.fstat(src.fileno())
            if not stat.S_ISREG(info.st_mode) or (
                info.st_ino,
                info.st_size,
                info.st_mtime_ns,
            ) != (item["inode"], item["size"], item["mtime"]):
                raise ValueError("Stale source")
            dest = rock / f"{number}.mp3"
            with dest.open("xb") as out:
                shutil.copyfileobj(src, out)
            if (
                dest.stat().st_size != info.st_size
                or os.fstat(src.fileno()).st_mtime_ns != info.st_mtime_ns
            ):
                raise ValueError("Copy failed")
    (target / "queue.json").write_text(
        json.dumps(
            [
                {k: row[k] for k in ("artist", "title", "seconds", "size")}
                for row in queue
            ]
        )
    )


if __name__ == "__main__":
    os.umask(0o022)
    base = Path("/opt/mp-eval/protected")
    base.mkdir(mode=0o700)
    copy(
        Path("/srv/wst/music"),
        Path("/opt/mp-auth/queue.json"),
        Path("/etc/systemd/system/mp-auth.service.d/audio.conf"),
        base / "media",
    )
