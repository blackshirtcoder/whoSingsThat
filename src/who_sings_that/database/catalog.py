"""Transactional persistence and retrieval of catalog tracks."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, datetime
from os import PathLike

from sqlalchemy import Engine, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from who_sings_that.catalog import (
    CatalogProblem,
    CatalogProblemCode,
    MediaStatus,
    MetadataSource,
    MetadataStatus,
    TrackMetadata,
)
from who_sings_that.catalog.fingerprint import (
    format_recording_fingerprint,
    recording_fingerprint,
)
from who_sings_that.catalog.media_paths import catalog_relative_path

from .models import TrackRow


class DuplicateTrackPathError(ValueError):
    """Raised when an initial import encounters an already-stored path."""

    def __init__(self, relative_path: str, existing_track_id: int | None = None):
        message = f"relative path is already present in the catalog: {relative_path}"
        if existing_track_id is not None:
            message += f" (track_id={existing_track_id})"
        super().__init__(message)
        self.relative_path = relative_path
        self.existing_track_id = existing_track_id


class DuplicateTrackFingerprintError(ValueError):
    """Raised when an initial import encounters a duplicate recording."""

    def __init__(
        self,
        fingerprint: str | None = None,
        relative_path: str | None = None,
        conflicting_path: str | None = None,
        existing_track_id: int | None = None,
    ):
        message = (
            "recording fingerprint is already present in the catalog or import batch"
        )
        if fingerprint is not None:
            message += (
                f": {format_recording_fingerprint(fingerprint)} "
                f"for {relative_path!r} conflicts with {conflicting_path!r}"
            )
        if existing_track_id is not None:
            message += f" (track_id={existing_track_id})"
        super().__init__(message)
        self.fingerprint = fingerprint
        self.relative_path = relative_path
        self.conflicting_path = conflicting_path
        self.existing_track_id = existing_track_id


@dataclass(frozen=True, slots=True)
class StoredTrack:
    """A detached, filesystem-independent view of one stored track."""

    track_id: int
    created_at: datetime
    relative_path: str
    artist: str | None
    title: str | None
    duration_seconds: float | None
    file_size_bytes: int | None
    metadata_source: MetadataSource
    metadata_status: MetadataStatus
    media_status: MediaStatus
    problems: tuple[CatalogProblem, ...]
    fingerprint: str | None = None
    release_year: int | None = None
    sung_language: str | None = None
    artist_country: str | None = None

    @property
    def is_catalog_eligible(self) -> bool:
        """Return whether stored health permits playlist preparation.

        Gameplay checks current file accessibility when scanning candidates.
        """

        return (
            self.metadata_status is MetadataStatus.COMPLETE
            and self.media_status is MediaStatus.VALID
            and self.artist is not None
            and self.title is not None
            and self.duration_seconds is not None
            and self.file_size_bytes is not None
        )


def import_tracks(
    engine: Engine,
    tracks: Iterable[TrackMetadata],
) -> tuple[StoredTrack, ...]:
    """Atomically insert new tracks, rejecting duplicate paths or fingerprints.

    This initial-import operation never updates or replaces an existing row. A
    duplicate already in the database or repeated within the input raises
    ``DuplicateTrackPathError`` or ``DuplicateTrackFingerprintError`` and rolls
    back every row from this call.
    """

    batch_created_at = datetime.now(UTC)
    imported_rows: list[TrackRow] = []
    with Session(engine) as session, session.begin():
        existing_tracks = session.execute(
            select(TrackRow.relative_path, TrackRow.track_id, TrackRow.fingerprint)
        ).all()
        existing_paths = {path: track_id for path, track_id, _ in existing_tracks}
        fingerprints: dict[str, tuple[str, int | None]] = {
            fingerprint: (path, track_id)
            for path, track_id, fingerprint in existing_tracks
            if fingerprint is not None
        }
        batch_paths: set[str] = set()

        for metadata in tracks:
            relative_path = _portable_relative_path(metadata.relative_path)
            if relative_path in existing_paths:
                raise DuplicateTrackPathError(
                    relative_path,
                    existing_paths[relative_path],
                )
            if relative_path in batch_paths:
                raise DuplicateTrackPathError(relative_path)

            batch_paths.add(relative_path)
            fingerprint = recording_fingerprint(
                metadata.artist,
                metadata.title,
                metadata.duration_seconds,
                metadata.file_size_bytes,
            )
            if fingerprint is not None:
                if fingerprint in fingerprints:
                    conflicting_path, track_id = fingerprints[fingerprint]
                    raise DuplicateTrackFingerprintError(
                        fingerprint, relative_path, conflicting_path, track_id
                    )
                fingerprints[fingerprint] = (relative_path, None)
            row = TrackRow(
                created_at=batch_created_at,
                relative_path=relative_path,
                artist=metadata.artist,
                title=metadata.title,
                duration_seconds=metadata.duration_seconds,
                file_size_bytes=metadata.file_size_bytes,
                fingerprint=fingerprint,
                metadata_source=metadata.metadata_source.value,
                metadata_status=metadata.metadata_status.value,
                media_status=metadata.media_status.value,
                problems=_track_problems_payload(metadata.problems),
            )
            session.add(row)
            imported_rows.append(row)

        try:
            session.flush()
        except IntegrityError as error:
            # The database also guards against a competing import after the
            # preflight read. Preserve unrelated integrity errors.
            if str(error.orig) == "UNIQUE constraint failed: tracks.fingerprint":
                raise DuplicateTrackFingerprintError() from error
            raise
        imported = tuple(_stored_track_from_row(row) for row in imported_rows)

    return imported


def get_track_by_id(engine: Engine, track_id: int) -> StoredTrack | None:
    """Retrieve one stored track by stable identity without touching music files."""

    with Session(engine) as session:
        return read_stored_track(session, track_id)


def read_stored_track(session: Session, track_id: int) -> StoredTrack | None:
    """Retrieve a track in the caller's transaction."""
    row = session.get(TrackRow, track_id)
    return None if row is None else _stored_track_from_row(row)


def get_track_by_relative_path(
    engine: Engine,
    relative_path: str | PathLike[str],
) -> StoredTrack | None:
    """Retrieve one stored track by its portable relative path."""

    portable_path = _portable_relative_path(relative_path)
    with Session(engine) as session:
        row = session.scalar(
            select(TrackRow).where(TrackRow.relative_path == portable_path)
        )
        return None if row is None else _stored_track_from_row(row)


def list_tracks(engine: Engine) -> tuple[StoredTrack, ...]:
    """Return all stored tracks in relative-path order without filesystem access."""

    with Session(engine) as session:
        return read_stored_tracks(session)


def read_stored_tracks(session: Session) -> tuple[StoredTrack, ...]:
    """Read the complete catalog in the caller's transaction."""
    rows = session.scalars(select(TrackRow).order_by(TrackRow.relative_path))
    return tuple(_stored_track_from_row(row) for row in rows)


def _track_problems_payload(
    problems: Iterable[CatalogProblem],
) -> list[dict[str, str]]:
    return [
        {"code": problem.code.value, "message": problem.message} for problem in problems
    ]


def _portable_relative_path(relative_path: str | PathLike[str]) -> str:
    return catalog_relative_path(relative_path).as_posix()


def _stored_track_from_row(row: TrackRow) -> StoredTrack:
    return StoredTrack(
        track_id=row.track_id,
        created_at=row.created_at,
        relative_path=row.relative_path,
        artist=row.artist,
        title=row.title,
        duration_seconds=row.duration_seconds,
        file_size_bytes=row.file_size_bytes,
        fingerprint=row.fingerprint,
        release_year=row.release_year,
        sung_language=row.sung_language,
        artist_country=row.artist_country,
        metadata_source=MetadataSource(row.metadata_source),
        metadata_status=MetadataStatus(row.metadata_status),
        media_status=MediaStatus(row.media_status),
        problems=tuple(
            CatalogProblem(
                code=CatalogProblemCode(problem["code"]),
                message=problem["message"],
            )
            for problem in row.problems
        ),
    )
