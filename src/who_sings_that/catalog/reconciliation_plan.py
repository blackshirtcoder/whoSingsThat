"""Detached values for applying a completed catalog Analysis."""

import json
from dataclasses import dataclass
from math import isfinite

from who_sings_that.database.catalog import StoredTrack
from who_sings_that.database.catalog_problems import JSONObject
from who_sings_that.database.types import CatalogProblemType

from .reconciliation_discovery import RecordingObservation


@dataclass(frozen=True, slots=True)
class PlannedCatalogProblem:
    problem_type: CatalogProblemType
    diagnostic_message: str
    track_ids: tuple[int, ...]
    insertion_paths: tuple[str, ...]
    relative_paths: tuple[str, ...]
    resolution_data_json: str

    @property
    def resolution_data(self) -> JSONObject:
        """Return a fresh strict JSON object for Catalog Problems persistence."""
        return json.loads(self.resolution_data_json)


@dataclass(frozen=True, slots=True)
class RebuildRemovals:
    songs: int
    playlists: int
    problems: int


@dataclass(frozen=True, slots=True)
class ReconciliationSummary:
    unchanged: int
    updated: int
    relocated: int
    newly_cataloged: int
    final_total: int
    physical_recordings_examined: int
    outstanding_problems: int
    problems_by_type: tuple[tuple[CatalogProblemType, int], ...]
    removed: RebuildRemovals | None = None


@dataclass(frozen=True, slots=True)
class ReconciliationPlan:
    """Original catalog preconditions and intended writes, before any commit."""

    original_tracks: tuple[StoredTrack, ...]
    updates: tuple[StoredTrack, ...]
    insertions: tuple[RecordingObservation, ...]
    problems: tuple[PlannedCatalogProblem, ...]
    summary: ReconciliationSummary


def recording_facts(record: StoredTrack | RecordingObservation) -> JSONObject:
    duration = record.duration_seconds
    facts: JSONObject = {
        "relative_path": record.relative_path,
        "artist": record.artist,
        "title": record.title,
        "duration_seconds": duration,
        "file_size_bytes": record.file_size_bytes,
        "fingerprint": record.fingerprint,
        "metadata_source": record.metadata_source.value,
        "metadata_status": record.metadata_status.value,
        "media_status": record.media_status.value,
        "diagnostics": [
            {"code": problem.code.value, "message": problem.message}
            for problem in record.problems
        ],
    }
    if duration is not None and not isfinite(duration):
        facts["duration_seconds"] = None
        facts["nonfinite_duration_seconds"] = str(duration)
    if isinstance(record, StoredTrack):
        facts["track_id"] = record.track_id
        facts["created_at"] = record.created_at.isoformat()
    else:
        facts["metadata_unexamined"] = record.metadata_unexamined
    return facts
