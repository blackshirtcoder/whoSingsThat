"""Prepare an isolated database and catalog for visual acceptance."""

from argparse import ArgumentParser
from pathlib import Path

from who_sings_that.catalog import (
    MediaStatus,
    MetadataSource,
    MetadataStatus,
    TrackMetadata,
)
from who_sings_that.database import (
    create_playlist_with_composition,
    create_sqlite_engine,
    import_tracks,
)
from who_sings_that.database.initialize import initialize_database


def prepare(root: Path) -> None:
    if not root.is_dir() or any(root.iterdir()):
        raise ValueError("Provide a fresh, empty fixture directory.")
    (root / "music").mkdir()
    path = root / "catalog.sqlite3"
    initialize_database(path)
    engine = create_sqlite_engine(path)
    try:
        tracks = import_tracks(engine, [
            TrackMetadata(
                relative_path=Path(f"Visual/Example Band - Recording {number:02}.mp3"),
                artist="Example Band",
                title=f"Recording {number:02}",
                duration_seconds=120,
                file_size_bytes=100,
                metadata_source=MetadataSource.FILENAME,
                metadata_status=MetadataStatus.COMPLETE,
                media_status=MediaStatus.VALID,
            )
            for number in range(1, 49)
        ])
        create_playlist_with_composition(
            engine, "Example Playlist", track_ids=[track.track_id for track in tracks]
        )
    finally:
        engine.dispose()
    (root / ".wst-playback-scoring-fixture").touch()


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    prepare(parser.parse_args().directory)
