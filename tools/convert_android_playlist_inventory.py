"""Convert a legacy Android MP3 inventory without opening any audio files."""

import json
from argparse import ArgumentParser
from collections import defaultdict
from pathlib import Path, PurePosixPath

from who_sings_that.catalog.fingerprint import normalize_recording_text
from who_sings_that.catalog.metadata import parse_filename_metadata
from who_sings_that.database.portable_playlists import FORMAT, parse_document


def convert_inventory(inventory, name):
    """Return validated portable JSON and a per-entry conversion audit."""
    if not isinstance(inventory, dict) or not isinstance(inventory.get("files"), list):
        raise TypeError("The inventory must contain a files array.")

    songs = []
    rejected = []
    sources = defaultdict(list)
    for index, entry in enumerate(inventory["files"], 1):
        path = entry.get("relative_path") if isinstance(entry, dict) else None
        size = entry.get("size_bytes") if isinstance(entry, dict) else None
        try:
            artist, title = interpret_entry(path, size)
        except ValueError as error:
            rejected.append(
                {"entry": index, "relative_path": path, "reason": str(error)}
            )
            continue

        key = (normalize_recording_text(artist), normalize_recording_text(title))
        sources[key].append({"entry": index, "relative_path": path})
        songs.append({"artist": artist, "title": title})

    document = {
        "format": FORMAT,
        "version": 1,
        "playlists": [
            {"name": name, "description": "", "includes": [], "songs": songs}
        ],
    }
    raw = (json.dumps(document, ensure_ascii=False, indent=2) + "\n").encode()
    (definition,) = parse_document(raw).values()
    return raw, {
        "source_entries": len(inventory["files"]),
        "portable_song_rows": len(songs),
        "distinct_import_references": len(definition.songs),
        "duplicate_selections": [
            {
                "artist": definition.songs[key][0],
                "title": definition.songs[key][1],
                "sources": entries,
            }
            for key, entries in sources.items()
            if len(entries) > 1
        ],
        "rejected": rejected,
    }


def interpret_entry(path, size):
    if (
        not isinstance(path, str)
        or "\0" in path
        or any(part in {"", ".", ".."} for part in path.split("/"))
    ):
        raise ValueError(
            "Expected a relative file path with no empty or dot components."
        )
    try:
        path.encode("utf-8")
    except UnicodeEncodeError as error:
        raise ValueError("Relative path must be UTF-8 text.") from error
    if PurePosixPath(path).suffix.lower() != ".mp3":
        raise ValueError("Expected an MP3 filename.")
    if type(size) is not int or size <= 0:
        raise ValueError("Expected a positive integer file size.")
    pair = parse_filename_metadata(PurePosixPath(path).name)
    if pair is None or not all(map(normalize_recording_text, pair)):
        raise ValueError("Expected a usable Artist - Title filename.")
    return pair


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("inventory", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--name", required=True)
    args = parser.parse_args()
    try:
        inventory = json.loads(args.inventory.read_text(encoding="utf-8-sig"))
        raw, audit = convert_inventory(inventory, args.name)
        with args.output.open("xb") as output:
            output.write(raw)
    except (OSError, TypeError, ValueError) as error:
        parser.exit(1, f"{error}\n")
    print(json.dumps(audit, indent=2))


if __name__ == "__main__":
    main()
