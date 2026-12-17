"""Prepare a migrated Assignment B catalog and synthetic MP3s in an empty directory."""

from argparse import ArgumentParser
from pathlib import Path
from shutil import copyfile
from subprocess import run

from who_sings_that.catalog import scan_music_library
from who_sings_that.database import (
    create_playlist_with_composition,
    create_sqlite_engine,
    import_tracks,
)
from who_sings_that.database.initialize import initialize_database


def tone(path: Path, frequency: int) -> None:
    run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-f",
            "lavfi",
            "-i",
            f"sine=frequency={frequency}:duration=24",
            str(path),
        ],
        check=True,
    )


def prepare(root: Path) -> None:
    if not root.is_dir() or any(root.iterdir()):
        raise SystemExit("Use a new, empty fixture directory.")

    music = root / "music"
    live = music / "Rock" / "Live"
    jazz = music / "Jazz"
    live.mkdir(parents=True)
    jazz.mkdir()
    anthem = live / "Alpha - Anthem.mp3"
    encore = live / "Alpha - Encore.mp3"
    missing = jazz / "Beta - Ballad.mp3"
    tone(anthem, 440)
    tone(encore, 660)
    copyfile(anthem, missing)
    for index in range(240):
        directory = music / "Synthetic" / f"Set {index // 40 + 1}"
        directory.mkdir(parents=True, exist_ok=True)
        copyfile(anthem, directory / f"Practice - Track {index + 1:03}.mp3")

    database = root / "catalog.sqlite3"
    initialize_database(database)
    engine = create_sqlite_engine(database)
    try:
        tracks = {
            track.relative_path: track
            for track in import_tracks(engine, scan_music_library(music))
        }
        track_id = tracks[anthem.relative_to(music).as_posix()].track_id
        direct = create_playlist_with_composition(
            engine, "Direct Example", track_ids=[track_id]
        )
        child = direct.playlist.playlist_id
        create_playlist_with_composition(
            engine, "Inherited Example", child_playlist_ids=[child]
        )
        create_playlist_with_composition(
            engine, "Both Example", track_ids=[track_id], child_playlist_ids=[child]
        )
    finally:
        engine.dispose()

    # Stage known changes after the initial catalog has been persisted.
    holding = root / "holding"
    holding.mkdir()
    missing.rename(holding / missing.name)
    (music / "Rock" / "Archive").mkdir()
    encore.rename(music / "Rock" / "Archive" / encore.name)
    copyfile(anthem, jazz / "Beta - New Song.mp3")
    (jazz / "Beta - Damaged.mp3").write_bytes(b"Synthetic invalid MP3 fixture\n")


def main() -> None:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="A new, empty fixture directory")
    prepare(parser.parse_args().directory.resolve())


if __name__ == "__main__":
    main()
