"""Presentation contracts for persisted Catalog Problems."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, JsonValue

from who_sings_that.database.catalog_problems import JSONValue, StoredCatalogProblem
from who_sings_that.database.types import CatalogProblemType


class CatalogProblemSummary(BaseModel):
    problem_id: str
    problem_type: CatalogProblemType
    resolution: Literal["Assisted", "External"]
    artist: str | None
    title: str | None
    relative_path: str | None


class CatalogProblemsResponse(BaseModel):
    last_successful_reconciliation_at: datetime | None
    total: int
    problems: tuple[CatalogProblemSummary, ...]


class CatalogProblemDetails(CatalogProblemSummary):
    diagnostic_message: str
    track_ids: tuple[str, ...]
    relative_paths: tuple[str, ...]
    facts: dict[str, JsonValue]


def _object(value: JSONValue) -> dict[str, JSONValue]:
    return value if isinstance(value, dict) else {}


def _array(value: JSONValue) -> list[JSONValue]:
    return value if isinstance(value, list) else []


def _text(value: JSONValue) -> str | None:
    return value if isinstance(value, str) and value else None


def _assisted_conflict(problem: StoredCatalogProblem) -> bool:
    data = problem.resolution_data or {}
    tracks = _array(data.get("tracks"))
    events = _array(data.get("conflicts"))
    if (
        data.get("assistance_candidate") is not True
        or len(problem.track_ids) != 2
        or len(tracks) != 2
        or len(events) != 1
        or data.get("blocked_admissions") != []
    ):
        return False

    event = _object(events[0])
    claimants = _array(event.get("claimant_track_ids"))
    owner = event.get("owner_track_id")
    if (
        not _text(event.get("fingerprint"))
        or not claimants
        or any(type(track_id) is not int for track_id in claimants)
        or event.get("rejected_track_ids") != claimants
    ):
        return False
    if event.get("kind") == "continuing_owner":
        if type(owner) is not int or len(claimants) != 1 or owner in claimants:
            return False
        involved = {*claimants, owner}
    elif event.get("kind") == "competing_claims" and "owner_track_id" in event:
        if owner is not None or len(claimants) != 2:
            return False
        involved = set(claimants)
    else:
        return False
    if involved != problem.track_ids:
        return False

    # The planner marks candidates. Require the corresponding persisted facts
    # before advertising assistance for older or incomplete problem data.
    recorded_ids = set()
    for entry in tracks:
        track = _object(entry)
        original = _object(track.get("original"))
        final = _object(track.get("final"))
        track_id = original.get("track_id")
        if type(track_id) is not int or final.get("track_id") != track_id:
            return False
        recorded_ids.add(track_id)
        path = _text(final.get("relative_path"))
        observations = [
            track.get("exact_observation"),
            *_array(track.get("relocation_candidates")),
        ]
        if not path or not any(
            obs.get("relative_path") == path
            and obs.get("media_status") == "valid"
            and obs.get("metadata_status") == "complete"
            and obs.get("metadata_unexamined") is False
            for obs in map(_object, observations)
        ):
            return False
    return recorded_ids == problem.track_ids


def problem_summary(problem: StoredCatalogProblem) -> CatalogProblemSummary:
    kind = problem.problem_type
    data = problem.resolution_data or {}
    if kind is CatalogProblemType.DUPLICATE_RECORDING:
        retained = _object(data.get("retained"))
        record = _object(_object(retained.get("track")).get("final")) or _object(
            retained.get("observation")
        )
    elif kind is CatalogProblemType.FINGERPRINT_CONFLICT:
        tracks = _array(data.get("tracks"))
        record = _object(_object(tracks[0]).get("original")) if tracks else {}
    else:
        record = _object(data.get("original")) or _object(data.get("observation"))

    assisted = kind is CatalogProblemType.AMBIGUOUS_RELOCATION or (
        kind is CatalogProblemType.FINGERPRINT_CONFLICT and _assisted_conflict(problem)
    )
    return CatalogProblemSummary(
        problem_id=str(problem.problem_id),
        problem_type=kind,
        resolution="Assisted" if assisted else "External",
        artist=_text(record.get("artist")),
        title=_text(record.get("title")),
        relative_path=_text(record.get("relative_path"))
        or min(problem.relative_paths, default=None),
    )


_ID_FIELDS = {"track_id", "owner_track_id", "claimant_track_ids", "rejected_track_ids"}


def _browser_facts(value: JSONValue, key: str = "") -> JSONValue:
    if isinstance(value, dict):
        return {name: _browser_facts(child, name) for name, child in value.items()}
    if isinstance(value, list):
        return [_browser_facts(child, key) for child in value]
    if type(value) is int and (key in _ID_FIELDS or abs(value) >= 2**53):
        return str(value)
    return value


def problem_details(problem: StoredCatalogProblem) -> CatalogProblemDetails:
    return CatalogProblemDetails(
        **problem_summary(problem).model_dump(),
        diagnostic_message=problem.diagnostic_message,
        track_ids=tuple(map(str, sorted(problem.track_ids))),
        relative_paths=tuple(sorted(problem.relative_paths)),
        facts={
            key: _browser_facts(value, key)
            for key, value in (problem.resolution_data or {}).items()
        },
    )
