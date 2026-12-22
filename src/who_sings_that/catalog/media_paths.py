"""Lexical catalog paths and physical checks for gameplay and media delivery."""

import os
from pathlib import Path, PurePosixPath, PureWindowsPath
from stat import S_ISREG


def catalog_relative_path(relative_path: str | os.PathLike[str]) -> Path:
    """Validate a UTF-8 catalog path using native filesystem semantics."""
    text = os.fspath(relative_path)
    if not isinstance(text, str) or not text:
        raise ValueError("relative_path must identify a file beneath the music root")
    if "\x00" in text:
        raise ValueError("relative paths must not contain NUL")
    text.encode("utf-8")
    posix = PurePosixPath(text)
    windows = PureWindowsPath(text)
    native = Path(text)
    if (
        posix.is_absolute()
        or windows.is_absolute()
        or native.anchor
        or ".." in posix.parts
        or ".." in windows.parts
        or native == Path(".")
    ):
        raise ValueError("relative_path must identify a file beneath the music root")
    return native


def resolve_music_path(
    music_root: str | os.PathLike[str],
    relative_path: str,
    *,
    strict: bool = True,
) -> Path:
    """Resolve a catalog path without permitting traversal or symlink escape."""

    if not isinstance(relative_path, str):
        raise ValueError("invalid catalog media path")  # noqa: TRY004
    relative = catalog_relative_path(relative_path)
    root = Path(music_root).resolve(strict=strict)
    candidate = (root / relative).resolve(strict=strict)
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
