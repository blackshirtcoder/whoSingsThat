"""Read-only Discovery for catalog reconciliation."""

import os
import unicodedata
from collections.abc import Callable, Iterator
from contextlib import closing
from dataclasses import dataclass, replace
from enum import Enum
from math import isfinite
from pathlib import Path
from stat import S_ISDIR, S_ISREG
from typing import ClassVar

from sqlalchemy import Engine
from sqlalchemy.exc import SQLAlchemyError

from who_sings_that.database.catalog import StoredTrack, list_tracks

from .fingerprint import recording_fingerprint
from .media_paths import catalog_relative_path
from .metadata import _inspect_track_metadata, _unavailable_file_result
from .models import (
    CatalogProblem,
    CatalogProblemCode,
    MediaStatus,
    MetadataSource,
    MetadataStatus,
    TrackMetadata,
)


class DiscoveryError(RuntimeError):
    """An operational failure prevented a complete Discovery snapshot."""


class RecordingPathError(DiscoveryError):
    """An enumerated recording path cannot be represented in the catalog."""


class DiscoveryCancelled(Exception):
    """The caller requested cancellation before Discovery completed."""


@dataclass(frozen=True, slots=True)
class RecordingObservation:
    """Facts from one physical path and its final inspection attempt.

    Metadata can need review even when I/O prevented inspection of needed tags.
    """

    relative_path: str
    artist: str | None
    title: str | None
    duration_seconds: float | None
    file_size_bytes: int | None
    fingerprint: str | None
    metadata_source: MetadataSource
    metadata_status: MetadataStatus
    media_status: MediaStatus
    problems: tuple[CatalogProblem, ...]
    metadata_unexamined: bool = False

    @property
    def healthy(self) -> bool:
        """Whether metadata and media inspection both succeeded."""
        return (
            self.metadata_status is MetadataStatus.COMPLETE
            and self.media_status is MediaStatus.VALID
        )


@dataclass(frozen=True, slots=True)
class DiscoverySnapshot:
    """Detached catalog rows and sorted physical observations owned by the caller."""

    existing_tracks: tuple[StoredTrack, ...]
    observations: tuple[RecordingObservation, ...]


class DiscoveryStage(Enum):
    ENUMERATION = "enumeration"
    INSPECTION = "inspection"


@dataclass(frozen=True, slots=True)
class EnumerationProgress:
    """Current inventory count, including a distinct successful end event."""

    relative_directory: str
    discovered: int
    complete: bool = False
    stage: ClassVar[DiscoveryStage] = DiscoveryStage.ENUMERATION
    fraction: ClassVar[None] = None


@dataclass(frozen=True, slots=True)
class InspectionProgress:
    """Examined counts against the final, nonzero inventory size."""

    relative_directory: str
    enumerated: int
    examined: int
    healthy: int
    unhealthy: int
    stage: ClassVar[DiscoveryStage] = DiscoveryStage.INSPECTION

    @property
    def fraction(self) -> float:
        return self.examined / self.enumerated


type ProgressCallback = Callable[[EnumerationProgress | InspectionProgress], None]
type CancellationCheck = Callable[[], bool]


def discover_catalog(
    engine: Engine,
    music_root: str | os.PathLike[str],
    *,
    include_existing: bool = True,
    on_progress: ProgressCallback | None = None,
    is_cancelled: CancellationCheck | None = None,
) -> DiscoverySnapshot:
    """Read the entire catalog and inspect the complete physical inventory.

    A true cancellation check raises DiscoveryCancelled. Catalog read and
    traversal failures raise DiscoveryError. Callback errors and unexpected
    implementation errors propagate. Only successful calls return a snapshot.
    """
    _check_cancelled(is_cancelled)
    try:
        existing_tracks = list_tracks(engine) if include_existing else ()
    except (SQLAlchemyError, ValueError, KeyError, TypeError) as error:
        raise DiscoveryError(f"could not read the existing catalog: {error}") from error

    _check_cancelled(is_cancelled)
    if on_progress is not None:
        on_progress(EnumerationProgress(".", 0))
    _check_cancelled(is_cancelled)
    try:
        root = Path(music_root).resolve(strict=True)
    except OSError as error:
        raise DiscoveryError(
            f"could not resolve music root {music_root}: {error}"
        ) from error

    paths = _enumerate_recordings(root, on_progress, is_cancelled)
    paths.sort(key=lambda path: reconciliation_path_sort_key(path.as_posix()))
    if on_progress is not None:
        on_progress(EnumerationProgress(".", len(paths), complete=True))

    observations: list[RecordingObservation] = []
    healthy = 0
    if paths and on_progress is not None:
        on_progress(InspectionProgress(".", len(paths), 0, 0, 0))
    for path in paths:
        _check_cancelled(is_cancelled)
        observation = _observe_recording(root, path, is_cancelled)
        observations.append(observation)
        healthy += observation.healthy
        if on_progress is not None:
            examined = len(observations)
            on_progress(
                InspectionProgress(
                    path.parent.as_posix(),
                    len(paths),
                    examined,
                    healthy,
                    examined - healthy,
                )
            )

    _check_cancelled(is_cancelled)
    return DiscoverySnapshot(existing_tracks, tuple(observations))


def reconciliation_path_sort_key(relative_path: str) -> tuple[tuple[str, ...], str]:
    """Order POSIX path components by NFD, casefold, NFD and removal of marks.

    Compare the resulting strings by Unicode code point and break a full
    normalized tie using the original relative path, also by code point.
    """
    components = tuple(
        "".join(
            character
            for character in unicodedata.normalize(
                "NFD", unicodedata.normalize("NFD", component).casefold()
            )
            if not unicodedata.category(character).startswith("M")
        )
        for component in relative_path.split("/")
    )
    return components, relative_path


def _check_cancelled(is_cancelled: CancellationCheck | None) -> None:
    if is_cancelled is not None and is_cancelled():
        raise DiscoveryCancelled("catalog Discovery was cancelled")


def _enumerate_recordings(
    root: Path,
    on_progress: ProgressCallback | None,
    is_cancelled: CancellationCheck | None,
) -> list[Path]:
    paths: list[Path] = []
    directories: list[tuple[Path, os.stat_result | None]] = [(Path("."), None)]
    while directories:
        _check_cancelled(is_cancelled)
        directory, discovered = directories.pop()
        if directory != Path(".") and on_progress is not None:
            on_progress(EnumerationProgress(directory.as_posix(), len(paths)))
        _check_cancelled(is_cancelled)
        before = _directory_stat(root, directory)
        if discovered is not None and not os.path.samestat(discovered, before):
            raise DiscoveryError(
                f"directory was replaced before it could be enumerated: {root / directory}"
            )
        with closing(_directory_entries(root / directory)) as entries:
            for name, attributes in entries:
                _check_cancelled(is_cancelled)
                relative = directory / name
                if S_ISDIR(attributes.st_mode):
                    directories.append((relative, attributes))
                elif (
                    S_ISREG(attributes.st_mode) and relative.suffix.casefold() == ".mp3"
                ):
                    path = relative.as_posix()
                    try:
                        catalog_relative_path(path)
                    except UnicodeEncodeError as error:
                        raise RecordingPathError(
                            f"The recording path {path!a} cannot be represented as UTF-8. "
                            "Rename the file or the containing directory before retrying."
                        ) from error
                    except ValueError as error:
                        raise RecordingPathError(
                            f"The recording path {path!a} is invalid for catalog media. "
                            "Rename the file or the containing directory before retrying."
                        ) from error
                    paths.append(relative)
                    if on_progress is not None:
                        on_progress(
                            EnumerationProgress(directory.as_posix(), len(paths))
                        )
        _check_cancelled(is_cancelled)
        if not os.path.samestat(before, _directory_stat(root, directory)):
            raise DiscoveryError(
                f"directory was replaced during enumeration: {root / directory}"
            )
    return paths


def _directory_entries(directory: Path) -> Iterator[tuple[str, os.stat_result]]:
    try:
        with os.scandir(directory) as entries:
            for entry in entries:
                # DirEntry.stat() can omit file identity on Windows.
                yield entry.name, os.stat(entry.path, follow_symlinks=False)
    except OSError as error:
        raise DiscoveryError(
            f"could not enumerate directory {directory}: {error}"
        ) from error


def _directory_stat(root: Path, relative: Path) -> os.stat_result:
    try:
        result = _stat_beneath_root(root, relative)
        if not S_ISDIR(result.st_mode):
            raise NotADirectoryError(f"{root / relative} is not an ordinary directory")
        return result
    except OSError as error:
        raise DiscoveryError(
            f"could not enumerate directory {root / relative}: {error}"
        ) from error


def _stat_beneath_root(root: Path, relative: Path) -> os.stat_result:
    """Check existing ancestors without intentionally following new links."""
    directory = root
    for component in relative.parts:
        if not S_ISDIR(directory.lstat().st_mode):
            raise NotADirectoryError(f"{directory} is not an ordinary directory")
        directory /= component
    return directory.lstat()


def _recording_stat(root: Path, relative: Path) -> os.stat_result:
    result = _stat_beneath_root(root, relative)
    if not S_ISREG(result.st_mode):
        raise OSError("path is no longer an ordinary file")
    return result


def _observe_recording(
    root: Path, relative: Path, is_cancelled: CancellationCheck | None
) -> RecordingObservation:
    facts, changed = _inspect_once(root, relative)
    if changed:
        _check_cancelled(is_cancelled)
        facts, changed = _inspect_once(root, relative)
        if changed:
            facts = _media_problem(
                facts,
                MediaStatus.UNREADABLE,
                CatalogProblemCode.FILE_UNREADABLE,
                "file size or modification time changed again during inspection",
            )

    if facts.media_status is MediaStatus.VALID:
        duration = facts.duration_seconds
        if duration is None or not isfinite(duration) or duration <= 0:
            facts = _media_problem(
                facts,
                MediaStatus.INVALID,
                CatalogProblemCode.INVALID_MP3,
                "MP3 inspection did not provide a positive finite duration",
            )
        elif facts.file_size_bytes is None or facts.file_size_bytes <= 0:
            facts = _media_problem(
                facts,
                MediaStatus.INVALID,
                CatalogProblemCode.INVALID_MP3,
                "MP3 inspection did not provide a positive file size",
            )

    return RecordingObservation(
        relative_path=relative.as_posix(),
        artist=facts.artist,
        title=facts.title,
        duration_seconds=facts.duration_seconds,
        file_size_bytes=facts.file_size_bytes,
        fingerprint=recording_fingerprint(
            facts.artist, facts.title, facts.duration_seconds, facts.file_size_bytes
        ),
        metadata_source=facts.metadata_source,
        metadata_status=facts.metadata_status,
        media_status=facts.media_status,
        problems=facts.problems,
        metadata_unexamined=facts.metadata_unexamined,
    )


def _inspect_once(root: Path, relative: Path) -> tuple[TrackMetadata, bool]:
    try:
        before = _recording_stat(root, relative)
    except OSError as error:
        status, code = _file_failure(error)
        return _unavailable_file_result(relative, status, code, str(error)), False

    try:
        with (root / relative).open("rb") as source:
            facts = _inspect_track_metadata(source, relative, before.st_size)
    except OSError as error:
        status, code = _file_failure(error)
        facts = _unavailable_file_result(relative, status, code, str(error))
    # Keep the pre-inspection size with the other facts from this attempt,
    # including when the file vanishes before we can verify them.
    facts = replace(facts, file_size_bytes=before.st_size)

    try:
        after = _recording_stat(root, relative)
    except OSError as error:
        status, code = _file_failure(error)
        return _media_problem(
            facts, status, code, f"post-inspection check failed: {error}"
        ), False
    return facts, (before.st_size, before.st_mtime_ns) != (
        after.st_size,
        after.st_mtime_ns,
    )


def _file_failure(error: OSError) -> tuple[MediaStatus, CatalogProblemCode]:
    if isinstance(error, FileNotFoundError):
        return MediaStatus.MISSING, CatalogProblemCode.FILE_MISSING
    return MediaStatus.UNREADABLE, CatalogProblemCode.FILE_UNREADABLE


def _media_problem(
    facts: TrackMetadata, status: MediaStatus, code: CatalogProblemCode, message: str
) -> TrackMetadata:
    return replace(
        facts,
        media_status=status,
        problems=(*facts.problems, CatalogProblem(code, message)),
    )
