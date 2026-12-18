"""Optional Linux volume identity checks for a removable music library."""

import os
import stat
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path

from .reconciliation_discovery import DiscoveryError


@contextmanager
def guard_music_volume(
    root: Path, uuid: str | None
) -> Iterator[Callable[[], None] | None]:
    """Keep the startup mount pinned and check that the music path still uses it."""
    if uuid is None:
        yield None
        return

    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    description = f"Music root {root} requires the mounted volume UUID {uuid}"
    try:
        startup = os.open(root, flags)
    except OSError as error:
        raise DiscoveryError(f"{description}: {error}") from error

    try:

        def check() -> None:
            try:
                device = _volume_device(uuid)
                current = os.open(root, flags)
                try:
                    attributes = os.fstat(current)
                    if attributes.st_dev != device:
                        raise OSError("the music directory is on a different device")
                    if not os.path.samestat(os.fstat(startup), attributes) or _mount_id(
                        startup
                    ) != _mount_id(current):
                        raise OSError("the music directory or mount changed")
                    # Probe directory access too. An attached device can report I/O errors.
                    with os.scandir(current) as entries:
                        next(entries, None)
                finally:
                    os.close(current)
            except OSError as error:
                raise DiscoveryError(f"{description}: {error}") from error

        check()
        yield check
    finally:
        os.close(startup)


def _volume_device(uuid: str) -> int:
    # DevicePolicy=closed permits stat without permitting raw device I/O.
    device = (Path("/dev/disk/by-uuid") / uuid).stat()
    if not stat.S_ISBLK(device.st_mode):
        raise OSError("UUID link does not identify a block device")
    return device.st_rdev


def _mount_id(fd: int) -> str:
    # The descriptor pins its mount ID until close, even after a lazy unmount.
    with Path(f"/proc/self/fdinfo/{fd}").open(encoding="utf-8") as info:
        for line in info:
            if line.startswith("mnt_id:"):
                return line.split()[1]
    raise OSError("Linux did not report a mount ID for the music directory")
