"""Stage all six Catalog Problem types using only synthetic MP3s."""

from argparse import ArgumentParser
from collections.abc import Callable
from pathlib import Path
from shutil import copyfile
from subprocess import run

from mutagen.id3 import ID3, TIT2, TPE1
from sqlalchemy import Engine

from who_sings_that.catalog.reconciliation import reconcile_catalog
from who_sings_that.database import create_sqlite_engine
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
            f"sine=frequency={frequency}:duration=2",
            str(path),
        ],
        check=True,
    )


def tag(path: Path, artist: str, title: str | None = None) -> None:
    tags = ID3()
    tags.add(TPE1(encoding=3, text=[artist]))
    if title is not None:
        tags.add(TIT2(encoding=3, text=[title]))
    tags.save(path)


def stage(engine: Engine, music: Path, write_song: Callable[[Path, int], None]) -> None:
    """Establish clean catalog records and then stage changes for reconciliation."""
    missing = music / "Archive/Zoë - Missing Track 2.mp3"
    ambiguous = music / "Archive/Björk - Candidate.mp3"
    verified = music / "Copies/Élan - Verified Original.mp3"
    unverified = music / "Copies/Élan - Unverified Original.mp3"
    simple_owner = music / "Simple/Owner.mp3"
    simple_claim = music / "Simple/Claimant.mp3"
    chain_a = music / "Connected/First.mp3"
    chain_b = music / "Connected/Second.mp3"
    chain_c = music / "Connected/Third.mp3"
    originals = (
        missing,
        ambiguous,
        verified,
        unverified,
        simple_owner,
        simple_claim,
        chain_a,
        chain_b,
        chain_c,
    )
    for index, path in enumerate(originals):
        path.parent.mkdir(parents=True, exist_ok=True)
        write_song(path, 330 + 23 * index)
    for path, artist, title in (
        (simple_owner, "Ada", "Owner"),
        (simple_claim, "Ben", "Claimant"),
        (chain_a, "Cora", "First"),
        (chain_b, "Dan", "Second"),
        (chain_c, "Emi", "Third"),
    ):
        tag(path, artist, title)
    if reconcile_catalog(engine, music).summary.outstanding_problems:
        raise RuntimeError("The initial synthetic catalog has unexpected problems.")

    missing.unlink()
    for source, folder in (
        (ambiguous, "Candidate 2"),
        (ambiguous, "Candidate 10"),
        (verified, "Copy 2"),
        (verified, "Copy 10"),
        (unverified, "Copy 2"),
    ):
        target = source.parent / folder / source.name
        target.parent.mkdir(exist_ok=True)
        copyfile(source, target)
    ambiguous.unlink()
    unverified.write_bytes(b"Synthetic damaged MP3")
    copyfile(simple_owner, simple_claim)
    copyfile(chain_b, chain_a)
    copyfile(chain_b, music / "Connected/Blocked Copy.mp3")
    copyfile(chain_c, chain_b)
    write_song(music / "Archive/Untitled 2.mp3", 750)
    write_song(music / "Archive/Untitled 10.mp3", 773)
    tag(music / "Archive/Untitled 10.mp3", "Only Artist")
    (music / "Archive/Test - Corrupt.mp3").write_bytes(b"Synthetic damaged MP3")


def prepare(root: Path) -> None:
    if not root.is_dir() or any(root.iterdir()):
        raise SystemExit("Use a new, empty fixture directory.")

    database = root / "catalog.sqlite3"
    initialize_database(database)
    engine = create_sqlite_engine(database)
    try:
        stage(engine, root / "music", tone)
    finally:
        engine.dispose()


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="A new, empty fixture directory")
    prepare(parser.parse_args().directory.resolve())
