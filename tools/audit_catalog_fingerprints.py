"""Report recording fingerprint coverage and conflicts in a SQLite catalog."""

import argparse
import json
import sqlite3
from collections import defaultdict
from contextlib import closing
from pathlib import Path

from who_sings_that.catalog.fingerprint import (
    canonical_recording_bytes,
    format_recording_fingerprint,
    recording_fingerprint,
)

COMPONENTS = ("artist", "title", "duration_seconds", "file_size_bytes")


def audit(database: Path) -> None:
    groups = defaultdict(list)
    invalid = []
    memberships = defaultdict(list)
    with closing(
        sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)
    ) as connection:
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA query_only = ON")
        connection.execute("BEGIN")

        for row in connection.execute(
            """
            SELECT track_id, relative_path, artist, title, duration_seconds,
                   file_size_bytes, metadata_status, media_status
            FROM tracks
            ORDER BY track_id
            """
        ):
            values = tuple(row[name] for name in COMPONENTS)
            fingerprint = recording_fingerprint(*values)
            if fingerprint is None:
                try:
                    canonical_recording_bytes(*values)
                except ValueError as error:
                    invalid.append(dict(row) | {"reasons": str(error).split("; ")})
            else:
                groups[fingerprint].append(row)

        duplicates = {key: rows for key, rows in groups.items() if len(rows) > 1}
        for rows in duplicates.values():
            for track in rows:
                track_id = track["track_id"]
                memberships[track_id] = [
                    row["name"]
                    for row in connection.execute(
                        """
                        SELECT playlists.name
                        FROM playlist_tracks
                        JOIN playlists USING (playlist_id)
                        WHERE playlist_tracks.track_id = ?
                        ORDER BY playlists.name, playlists.playlist_id
                        """,
                        (track_id,),
                    )
                ]

    valid_count = sum(map(len, groups.values()))
    duplicate_count = sum(map(len, duplicates.values()))
    print(f"Database: {database}")
    print(f"Total catalog records: {valid_count + len(invalid)}")
    print(f"Records with valid fingerprints: {valid_count}")
    print(f"Records without valid fingerprints: {len(invalid)}")
    print(f"Distinct valid fingerprints: {len(groups)}")
    print(f"Duplicate fingerprint groups: {len(duplicates)}")
    print(f"Records in duplicate groups: {duplicate_count}")
    print(
        f"Redundant records beyond one per group: {duplicate_count - len(duplicates)}"
    )

    for fingerprint, rows in sorted(duplicates.items()):
        canonical_inputs = {
            canonical_recording_bytes(*(row[name] for name in COMPONENTS))
            for row in rows
        }
        classification = (
            "identical canonical inputs"
            if len(canonical_inputs) == 1
            else "truncated hash collision (distinct canonical inputs)"
        )
        print(f"\n{format_recording_fingerprint(fingerprint)} — {classification}")
        for row in rows:
            names = memberships[row["track_id"]]
            record = dict(row) | {
                "direct_playlist_count": len(names),
                "direct_playlist_names": names,
            }
            if len(canonical_inputs) > 1:
                record["canonical_input"] = canonical_recording_bytes(
                    *(row[name] for name in COMPONENTS)
                ).decode("utf-8")
            print(json.dumps(record, ensure_ascii=False, default=repr))

    print(f"\nInvalid records ({len(invalid)})")
    for record in invalid:
        print(json.dumps(record, ensure_ascii=False, default=repr))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "database", type=Path, help="path to an existing SQLite catalog"
    )
    args = parser.parse_args()
    try:
        audit(args.database.resolve())
    except (OSError, sqlite3.Error) as error:
        parser.exit(1, f"Catalog audit failed: {error}\n")


if __name__ == "__main__":
    main()
