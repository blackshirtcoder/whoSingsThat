"""Generate the isolated Assignment D physical acceptance environment."""

from argparse import ArgumentParser
from collections.abc import Callable
from pathlib import Path

from sqlalchemy import Engine

from tools.prepare_catalog_problems_acceptance import tag, tone
from who_sings_that.catalog.reconciliation import reconcile_catalog
from who_sings_that.database import (
    create_playlist_with_composition,
    create_sqlite_engine,
    list_tracks,
)
from who_sings_that.database.initialize import initialize_database


def stage(
    engine: Engine, music: Path, write_song: Callable[[Path, int], None] = tone
) -> None:
    """Prepare independent mutation cases and overlapping direct memberships."""
    delete = "Delete/Harbor - Beacon.mp3"
    missing = "Delete/Harbor - Fog.mp3"
    studio = "Replace/Elan AND Co - City Lights Studio.mp3"
    live = "Replace/Elan AND Co - City Lights Live.mp3"
    demo = "Replace/Harbor - Riverside Demo.mp3"
    master = "Replace/Harbor - Riverside Master.mp3"
    archive = "Relocation/Archive/Mira - Paper Moon.mp3"
    owner = "Conflict/Owner.mp3"
    claimant = "Conflict/Claimant.mp3"
    anchor = "Reference/Nova - Reference.mp3"

    for index, name in enumerate(
        (delete, missing, studio, live, demo, master, archive, owner, claimant, anchor)
    ):
        path = music / name
        path.parent.mkdir(parents=True, exist_ok=True)
        write_song(path, 320 + 45 * index)
    tag(music / owner, "Iris", "North Star")
    tag(music / claimant, "Owen", "South Star")
    if reconcile_catalog(engine, music).summary.outstanding_problems:
        raise RuntimeError("Unexpected problems in the initial acceptance catalog.")
    ids = {item.relative_path: item.track_id for item in list_tracks(engine)}

    def playlist(name: str, *paths: str):
        return create_playlist_with_composition(
            engine, name, track_ids=[ids[path] for path in paths]
        ).playlist.playlist_id

    children = [
        playlist("Delete Set", delete, missing, anchor),
        playlist("City Set", studio, anchor),
        playlist("Riverside Set", demo, anchor),
        playlist("Moon Set", archive),
        playlist("Stars Set", claimant, anchor),
    ]
    playlist("Delete Encore", delete)
    playlist("City Overlap", studio, live)
    playlist("Riverside Overlap", demo, master)
    playlist("Stars Overlap", owner, claimant)
    playlist("North Set", owner)
    create_playlist_with_composition(
        engine, "Acceptance Mix", child_playlist_ids=children
    )

    (music / missing).unlink()
    (music / archive).unlink()
    for number, frequency in ((2, 440), (10, 880)):
        candidate = music / f"Relocation/Candidate {number}/Mira - Paper Moon.mp3"
        candidate.parent.mkdir()
        write_song(candidate, frequency)

    # Both current files share the version-1 fingerprint inputs. Their
    # independently generated audio makes it possible to verify preview routing.
    (music / claimant).unlink()
    write_song(music / claimant, 990)
    tag(music / claimant, "Iris", "North Star")

    summary = reconcile_catalog(engine, music).summary
    if summary.outstanding_problems != 3:
        raise RuntimeError(f"Unexpected problem inventory: {summary.problems_by_type}")


def prepare(root: Path) -> None:
    if not root.is_dir() or any(root.iterdir()):
        raise ValueError("Provide a fresh, empty acceptance directory.")
    music = root / "music"
    music.mkdir()
    database = root / "catalog.sqlite3"
    initialize_database(database)
    engine = create_sqlite_engine(database)
    try:
        stage(engine, music)
    finally:
        engine.dispose()


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument(
        "root", type=Path, help="An empty directory created for physical acceptance"
    )
    prepare(parser.parse_args().root)
