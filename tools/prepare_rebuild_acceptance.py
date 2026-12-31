"""Prepare or serve a disposable rebuild fixture with generated music."""

from argparse import ArgumentParser
from pathlib import Path
from shutil import copyfile
from subprocess import run
from time import monotonic, sleep

import uvicorn

from tests.admin_fixture import create_app
from who_sings_that.application.maintenance import MaintenanceOperationController
from who_sings_that.catalog.reconciliation import DiscoveryProgress, reconcile_catalog
from who_sings_that.catalog.reconciliation_discovery import InspectionProgress
from who_sings_that.database import (
    create_playlist_with_composition,
    create_sqlite_engine,
    list_tracks,
)
from who_sings_that.database.initialize import initialize_database
from who_sings_that.web import ServerSettings

MARKER = ".wst-rebuild-fixture"


def recording(music: Path, relative: str, frequency: int, *, duration: int = 15) -> None:
    destination = music / relative
    destination.parent.mkdir(parents=True, exist_ok=True)
    run(
        [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-f",
            "lavfi",
            "-i",
            f"sine=frequency={frequency}:duration={duration}",
            "-c:a",
            "libmp3lame",
            str(destination),
        ],
        check=True,
    )


def prepare(root: Path) -> None:
    if not root.is_dir() or any(root.iterdir()):
        raise ValueError("Provide a fresh, empty fixture directory.")
    music = root / "music"
    music.mkdir()
    for relative, frequency in (
        ("Original/Mira - Aurora.mp3", 440),
        ("Original/Mira - Fading.mp3", 520),
        ("Original/Nova - Echo.mp3", 310),
    ):
        recording(music, relative, frequency)
    (music / "Original/Damaged - Audio.mp3").write_bytes(b"Invalid MP3 fixture.")
    database = root / "catalog.sqlite3"
    initialize_database(database)
    engine = create_sqlite_engine(database)
    try:
        reconcile_catalog(engine, music)
        tracks = {track.title: track.track_id for track in list_tracks(engine)}
        leaf = create_playlist_with_composition(
            engine, "Rebuild Leaf", track_ids=[tracks["Echo"], tracks["Fading"]]
        )
        middle = create_playlist_with_composition(
            engine, "Rebuild Middle", child_playlist_ids=[leaf.playlist.playlist_id]
        )
        create_playlist_with_composition(
            engine,
            "Rebuild Mix",
            "Restored from portable export",
            track_ids=[tracks["Aurora"]],
            child_playlist_ids=[middle.playlist.playlist_id],
        )
        with engine.begin() as connection:
            connection.exec_driver_sql(
                "UPDATE scoring_configuration SET maximum_score_multiplier = '1.7' WHERE id = 1"
            )
    finally:
        engine.dispose()
    (root / MARKER).touch()


def change_collection(root: Path) -> None:
    music = root / "music"
    (music / "Moved").mkdir()
    aurora = music / "Moved/Mira - Aurora.mp3"
    (music / "Original/Mira - Aurora.mp3").rename(aurora)
    (music / "Original/Mira - Fading.mp3").unlink()
    recording(music, "New/Nova - Echo.mp3", 810, duration=13)
    recording(music, "New/Ora - Skyline.mp3", 670)
    recording(music, "New/Untitled.mp3", 220)
    (music / "Spare").mkdir()
    copyfile(aurora, music / "Spare/Mira - Aurora.mp3")


def serve(root: Path, port: int, visual: bool) -> None:
    if not (root / MARKER).is_file() or not (root / "catalog.sqlite3").is_file():
        raise ValueError("Choose a directory prepared by this fixture tool.")

    publish = MaintenanceOperationController._publish_progress

    def publish_with_pause(controller, progress):
        publish(controller, progress)
        if (
            isinstance(progress, DiscoveryProgress)
            and isinstance(progress.detail, InspectionProgress)
            and progress.detail.examined == 1
            and controller.status().operation_type == "rebuild"
        ):
            deadline = monotonic() + (15 if visual else 30)
            while (
                visual or (root / "hold-inspection").exists()
            ) and monotonic() < deadline:
                if controller.status().cancellation_pending:
                    break
                sleep(0.05)

    MaintenanceOperationController._publish_progress = publish_with_pause
    app = create_app(
        ServerSettings(
            database_path=root / "catalog.sqlite3", music_root=root / "music"
        )
    )
    uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning")


def main() -> None:
    parser = ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    setup = commands.add_parser("prepare")
    setup.add_argument("directory", type=Path)
    launch = commands.add_parser("serve")
    launch.add_argument("directory", type=Path)
    launch.add_argument("--port", type=int, default=8765)
    launch.add_argument("--visual", action="store_true")
    args = parser.parse_args()
    root = args.directory.resolve()
    if args.command == "prepare":
        prepare(root)
        change_collection(root)
    else:
        serve(root, args.port, args.visual)


if __name__ == "__main__":
    main()
