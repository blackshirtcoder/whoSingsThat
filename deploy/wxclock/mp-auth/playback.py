"""Fixed experimental media and temporary, bounded playback traces."""

import json
import re
import stat
from html import escape
from pathlib import Path

from starlette.responses import FileResponse, PlainTextResponse, Response

HERE = Path(__file__).resolve().parent
EVENTS = {
    "open",
    "play",
    "playing",
    "pause",
    "ended",
    "auto",
    "done",
    "next",
    "previous",
    "seek",
    "seeked",
    "waiting",
    "stalled",
    "error",
    "rejected",
    "retry",
    "exhausted",
    "offline",
    "online",
    "hidden",
    "visible",
    "freeze",
    "resume",
    "pagehide",
    "pageshow",
    "stop",
    "loaded",
    "progress",
    "interruption",
}


def controls(queue):
    display = [
        {
            "artist": track["artist"],
            "title": track["title"],
            "seconds": track["seconds"],
        }
        for track in queue
    ]
    return (
        (HERE / "player.html")
        .read_text()
        .replace("QUEUE_DATA", escape(json.dumps(display)))
    )


def media(root, queue, index):
    if not 1 <= index <= len(queue):
        return PlainTextResponse("Unknown track", 404)
    track = queue[index - 1]
    # Only numeric mount points in a root-owned directory. Never follow links.
    path = root / f"{index}.mp3"
    try:
        if path.resolve(strict=True) != path or not path.is_relative_to(root):
            raise ValueError
        info = path.stat()
        if (
            not stat.S_ISREG(info.st_mode)
            or info.st_size != track["size"]
            or info.st_ino != track["inode"]
            or info.st_mtime_ns != track["mtime"]
        ):
            raise ValueError
        with path.open("rb"):
            pass
    except OSError, ValueError, RuntimeError:
        return PlainTextResponse("Recording unavailable", 404)
    return FileResponse(
        path,
        media_type="audio/mpeg",
        stat_result=info,
        headers={
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


async def evidence(request, directory, count):
    """Accept only typed, bounded snapshots. Keep the newest eight page runs."""
    data = bytearray()
    async for chunk in request.stream():
        if len(data) + len(chunk) > 49152:
            return Response(status_code=413)
        data.extend(chunk)
    try:
        run, browser, version, events = json.loads(data)
        if (
            not re.fullmatch("[a-f0-9]{16}", run)
            or browser not in ("Chrome", "Firefox", "Other")
            or type(version) is not int
            or not 0 <= version < 10000
            or not isinstance(events, list)
            or not 1 <= len(events) <= 256
        ):
            raise ValueError
        for seq, ms, event, track, pos, hidden, detail in events:
            if (
                event not in EVENTS
                or type(hidden) is not bool
                or any(type(v) is not int for v in (seq, ms, track, pos, detail))
                or not (
                    0 < seq < 10**8
                    and 0 < ms < 10**13
                    and 1 <= track <= count
                    and 0 <= pos <= 3600000
                    and 0 <= detail <= 255
                )
            ):
                raise ValueError
    except ValueError, TypeError, RecursionError:
        return Response(status_code=400)
    directory.mkdir(mode=0o700, exist_ok=True)
    target = directory / (run + ".json")
    if target.exists() and json.loads(target.read_bytes())[3][-1][0] >= events[-1][0]:
        return Response(status_code=204)
    temp = directory / "pending"
    temp.write_text(json.dumps([run, browser, version, events]))
    temp.replace(target)
    for old in sorted(
        directory.glob("*.json"), key=lambda f: f.stat().st_mtime_ns, reverse=True
    )[8:]:
        old.unlink()
    return Response(status_code=204)
