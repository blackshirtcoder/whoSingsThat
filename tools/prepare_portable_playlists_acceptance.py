"""Create isolated SQLite, playable tones, and portable playlist review cases."""

import json
from argparse import ArgumentParser
from dataclasses import replace
from pathlib import Path
from subprocess import run

from who_sings_that.catalog import MediaStatus, extract_track_metadata
from who_sings_that.database import (
    create_playlist_with_composition,
    create_sqlite_engine,
    import_tracks,
)
from who_sings_that.database.initialize import initialize_database


def song(artist, title):
    return {"artist": artist, "title": title}


def definition(name, *, description="", songs=(), includes=()):
    return {
        "name": name,
        "description": description,
        "includes": list(includes),
        "songs": list(songs),
    }


def document(*definitions):
    return (
        json.dumps(
            {"format": "wst-playlists", "version": 1, "playlists": definitions},
            indent=2,
            ensure_ascii=False,
        )
        + "\n"
    )


def prepare(root: Path) -> None:
    if not root.is_dir() or any(root.iterdir()):
        raise ValueError("Provide a fresh, empty acceptance directory.")
    music = root / "music"
    music.mkdir()
    database = root / "catalog.sqlite3"
    initialize_database(database)
    engine = create_sqlite_engine(database)
    recordings = [
        ("Clean/Mira - Aurora.mp3", 440),
        ("Clean/Zoë - Lantern.mp3", 520),
        ("Take 2/Nova - Echo.mp3", 310),
        ("Take 10/Nova - Echo.mp3", 850),
        ("Take 2/Nova - Horizon.mp3", 390),
        ("Take 10/Nova - Horizon.mp3", 720),
    ]
    try:
        inspected = []
        for relative, frequency in recordings:
            path = music / relative
            path.parent.mkdir(exist_ok=True)
            duration = 3 if relative.startswith("Take 10/") else 2
            run(
                [
                    "ffmpeg",
                    "-v",
                    "error",
                    "-f",
                    "lavfi",
                    "-i",
                    f"sine=frequency={frequency}:duration={duration}",
                    str(path),
                ],
                check=True,
            )
            inspected.append(extract_track_metadata(music, relative))
        # Stage a known catalog record whose physical file is unavailable.
        missing_path = "Take 10/Nova - Horizon.mp3"
        inspected[-1] = replace(inspected[-1], media_status=MediaStatus.MISSING)
        (music / missing_path).unlink()
        ids = [item.track_id for item in import_tracks(engine, inspected)]

        def saved(name, *, index=(), children=(), description=None):
            return create_playlist_with_composition(
                engine,
                name,
                description,
                track_ids=[ids[i] for i in index],
                child_playlist_ids=children,
            ).playlist.playlist_id

        leaf = saved(
            "Export Shared",
            index=(2, 3, 5),
            description="Two takes and an unavailable song",
        )
        middle = saved("Export Middle", children=(leaf,))
        saved(
            "Élan Export 2",
            index=(0,),
            children=(middle,),
            description="Unicode résumé",
        )
        saved("Export Branch 10", index=(1,), children=(leaf,))
        saved("Export Empty")
        keep = saved("Conflict Keep", index=(0,), description="Keep original")
        replace_id = saved(
            "Conflict Replace", index=(1,), description="Replace original"
        )
        rename = saved("Conflict Rename", index=(1,), description="Rename original")
        saved("Existing Conflict Parent", children=(keep, replace_id, rename))
        cycle_anchor = saved("Cycle Anchor")
        saved("Cycle Existing Child", children=(cycle_anchor,))
    finally:
        engine.dispose()

    aurora = song("Mira", "Aurora")
    lantern = song("ZOË", " Lantern ")
    echo = song("Nova", "Echo")
    horizon = song("Nova", "Horizon")
    missing = song("Absent Artist", "Lost Signal")
    files = {
        "clean.json": document(
            definition("Clean Mix", includes=("Clean Branch", "Clean Leaf")),
            definition("Clean Branch", includes=("Clean Leaf",), songs=[aurora]),
            definition("Clean Leaf", songs=[lantern]),
            definition("Clean Empty"),
        ),
        "missing.json": document(
            definition("Missing One", songs=[missing, aurora]),
            definition("Missing Two", songs=[missing]),
        ),
        "ambiguous.json": document(
            definition(
                "Ambiguous Mix", includes=("Ambiguous Leaf",), songs=[echo, horizon]
            ),
            definition("Ambiguous Leaf", songs=[echo]),
        ),
        "conflicts.json": document(
            definition("Conflict Keep", description="Ignored import", songs=[missing]),
            definition(
                "Conflict Replace", description="New replacement", songs=[aurora]
            ),
            definition(
                "Conflict Rename", description="New renamed definition", songs=[aurora]
            ),
            definition(
                "Imported Conflict Parent",
                includes=("Conflict Keep", "Conflict Replace", "Conflict Rename"),
            ),
        ),
        "conflict-cycle.json": document(
            definition("Cycle Anchor", includes=("Cycle Existing Child",)),
            definition("Cycle Existing Child"),
        ),
        "invalid-cycle.json": document(
            definition("Invalid Parent", includes=("Invalid Child",)),
            definition("Invalid Child", includes=("Invalid Parent",)),
        ),
        "common.json": document(definition("Common Restore", songs=[lantern])),
        "invalid-syntax.json": '{"format": "wst-playlists",',
    }
    for filename, contents in files.items():
        (root / filename).write_text(contents, encoding="utf-8")


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument(
        "root", type=Path, help="Fresh empty temporary acceptance directory"
    )
    prepare(parser.parse_args().root)
