"""Shared filesystem checks for playlist preparation and media delivery."""

import os
from pathlib import Path, PurePosixPath, PureWindowsPath
from stat import S_ISREG


def resolve_music_path(
    music_root: str | os.PathLike[str],
    relative_path: str,
    *,
    strict: bool = True,
) -> Path:
    """Resolve a catalog path without permitting traversal or symlink escape."""

    if (
        not isinstance(relative_path, str)
        or not relative_path
        or "\x00" in relative_path
    ):
        raise ValueError("invalid catalog media path")
    posix = PurePosixPath(relative_path)
    windows = PureWindowsPath(relative_path)
    if (
        posix.is_absolute()
        or windows.is_absolute()
        or windows.drive
        or ".." in posix.parts
        or ".." in windows.parts
        or posix == PurePosixPath(".")
    ):
        raise ValueError("invalid catalog media path")

    root = Path(music_root).resolve(strict=strict)
    candidate = (root / Path(*posix.parts)).resolve(strict=strict)
    try:
        candidate.relative_to(root)
    except ValueError as error:
        raise ValueError("catalog media leaves the configured root") from error
    return candidate


def resolve_readable_music_file(
    music_root: str | os.PathLike[str],
    relative_path: str,
) -> tuple[Path, os.stat_result]:
    """Resolve and check that a catalog file can be opened for reading."""

    candidate = resolve_music_path(music_root, relative_path)
    stat_result = candidate.stat()
    if not S_ISREG(stat_result.st_mode) or not os.access(candidate, os.R_OK):
        raise OSError("catalog media is not a readable regular file")
    with candidate.open("rb"):
        pass
    return candidate, stat_result
