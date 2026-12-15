"""Presentation contracts for persisted Catalog Problems."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, JsonValue

from who_sings_that.catalog.problem_resolution import (
    _array,
    _object,
    _text,
    assisted_conflict,
    relocation_candidates,
)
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

    assisted = bool(relocation_candidates(problem)) or (
        kind is CatalogProblemType.FINGERPRINT_CONFLICT and assisted_conflict(problem)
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
