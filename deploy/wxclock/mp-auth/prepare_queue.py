"""One-time installation helper on wxclock. Run as wst in an empty staging folder."""

import json
import sqlite3
import stat
from contextlib import closing
from pathlib import Path

TRACKS = (
    3444,
    2583,
    1840,
    2455,
    2701,
    3070,
    2091,
    1471,
    1845,
    2829,
    2706,
    3690,
    1476,
    1963,
    5166,
)
ROOT = Path("/srv/wst/music")
DB = "file:/var/lib/wst/wst.sqlite3?mode=ro"


def prepare():
    queue = []
    lines = [
        "[Service]",
        "SupplementaryGroups=wst",
        "InaccessiblePaths=-/mnt/synology01 -/var/backups/wst -/opt/musicMetadata",
    ]
    with closing(sqlite3.connect(DB, uri=True)) as db:
        db.execute("PRAGMA query_only=ON")
        for index, track in enumerate(TRACKS, 1):
            artist, title, relative, duration, size = db.execute(
                """
                SELECT artist,title,relative_path,duration_seconds,file_size_bytes
                FROM tracks WHERE track_id=? AND media_status='valid'
                AND metadata_status='complete'""",
                (track,),
            ).fetchone()
            source = ROOT / relative
            resolved = source.resolve(strict=True)
            if (
                resolved != source
                or not resolved.is_relative_to(ROOT)
                or resolved.suffix.lower() != ".mp3"
                or any(c in str(source) for c in '\n\r"\\%:')
            ):
                raise ValueError("Invalid music path")
            info = source.stat()
            if not stat.S_ISREG(info.st_mode) or info.st_size != size:
                raise ValueError("Stale recording")
            with source.open("rb") as f:
                if not f.read(1):
                    raise ValueError("Empty recording")
            queue.append(
                {
                    "artist": artist,
                    "title": title,
                    "seconds": duration,
                    "size": size,
                    "inode": info.st_ino,
                    "mtime": info.st_mtime_ns,
                }
            )
            lines.append(
                f'BindReadOnlyPaths="-{source}:/opt/mp-auth/audio/{index}.mp3"'
            )
    Path("queue.json").write_text(json.dumps(queue))
    Path("audio.conf").write_text("\n".join(lines) + "\n")
    print(len(queue), "files,", round(sum(row["seconds"] for row in queue)), "seconds")


if __name__ == "__main__":
    prepare()
