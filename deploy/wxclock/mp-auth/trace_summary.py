"""Summarize recent MP-03 diagnostics locally on wxclock without identifying users."""

import json
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

TRACES = Path("/var/lib/mp-auth/traces")


def timestamp(ms):
    return datetime.fromtimestamp(ms / 1000, UTC).strftime("%Y-%m-%d %H:%M:%S UTC")


def summarize(events):
    print(f"{timestamp(events[0][1])} to {timestamp(events[-1][1])}")
    if events[0][0] != 1:
        print("Earlier events outside the retained window")
    finished = {}
    transition = None
    gaps = []
    hidden_tracks = []
    for _, ms, kind, number, pos, hidden, detail in events:
        if kind == "ended":
            finished[number] = ms, hidden
        elif kind == "auto":
            transition = number
        elif kind in ("next", "previous", "seek", "pause"):
            transition = None
        elif kind == "playing" and transition == number:
            transition = None
            if number - 1 in finished:
                end, was_hidden = finished[number - 1]
                gaps.append(ms - end)
                if was_hidden and hidden:
                    hidden_tracks.append(number)
        if kind not in {"loaded", "play", "progress", "waiting", "auto"}:
            print(
                f"  {timestamp(ms)[11:19]} {'hidden' if hidden else 'visible'} "
                f"#{number} {kind} {pos / 1000:.1f}s detail={detail}"
            )
    print("Events:", dict(Counter(event[2] for event in events)))
    print(
        "Completed automatic transitions:",
        len(gaps),
        "hidden destinations:",
        hidden_tracks,
    )
    if gaps:
        print("End to playing event range (ms):", min(gaps), max(gaps))


if __name__ == "__main__":
    for file in sorted(
        TRACES.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True
    ):
        _, browser, version, events = json.loads(file.read_bytes())
        print(browser, version)
        summarize(events)
