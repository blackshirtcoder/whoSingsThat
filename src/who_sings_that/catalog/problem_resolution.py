"""Shared persisted-fact eligibility and physical paths for assisted resolution."""

from collections.abc import Collection

from who_sings_that.database.catalog_problems import JSONValue, StoredCatalogProblem
from who_sings_that.database.types import CatalogProblemType


def _object(value: JSONValue) -> dict[str, JSONValue]:
    return value if isinstance(value, dict) else {}


def _array(value: JSONValue) -> list[JSONValue]:
    return value if isinstance(value, list) else []


def _text(value: JSONValue) -> str | None:
    return value if isinstance(value, str) and value else None


def conflict_diagnostic(missing_owner: bool, admission_reasons: Collection[str]) -> str:
    message = "incompatible fingerprint claims caused established recording updates to be rejected"
    if missing_owner:
        message += ". A retained fingerprint owner is missing"
    if "disputed_unowned" in admission_reasons:
        message += ". Additional recordings carry a disputed fingerprint"
    if "stale_retained_owner" in admission_reasons:
        message += ". Retained stale catalog fingerprints prevent additional admissions"
    return message


def conflict_observation(entry: dict) -> dict:
    path = _text(_object(entry.get("final")).get("relative_path"))
    return next(
        (
            observation
            for observation in map(
                _object,
                [
                    entry.get("exact_observation"),
                    *_array(entry.get("relocation_candidates")),
                ],
            )
            if path and observation.get("relative_path") == path
        ),
        {},
    )


def healthy_conflict_observation(observation: dict) -> bool:
    return (
        observation.get("media_status") == "valid"
        and observation.get("metadata_status") == "complete"
        and observation.get("metadata_unexamined") is False
    )


def assisted_conflict(problem: StoredCatalogProblem) -> bool:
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
        if not healthy_conflict_observation(conflict_observation(track)):
            return False
    return recorded_ids == problem.track_ids


def relocation_candidates(problem: StoredCatalogProblem) -> tuple[dict, ...]:
    if (
        problem.problem_type is not CatalogProblemType.AMBIGUOUS_RELOCATION
        or len(problem.track_ids) != 1
    ):
        return ()
    data = problem.resolution_data or {}
    record = _object(data.get("final"))
    fingerprint = _text(record.get("fingerprint"))
    candidates = tuple(map(_object, _array(data.get("relocation_candidates"))))
    paths = {
        candidate["relative_path"]
        for candidate in candidates
        if _text(candidate.get("relative_path"))
    }
    if (
        type(record.get("track_id")) is not int
        or record["track_id"] not in problem.track_ids
        or record.get("media_status") != "missing"
        or not fingerprint
        or len(paths) != len(candidates)
        or len(paths) < 2
        or not paths <= problem.relative_paths
        or record.get("relative_path") in paths
        or not all(
            candidate.get("media_status") == "valid"
            and candidate.get("metadata_status") == "complete"
            and candidate.get("metadata_unexamined") is False
            and candidate.get("fingerprint") == fingerprint
            for candidate in candidates
        )
    ):
        return ()
    return candidates


def preview_paths(problem: StoredCatalogProblem) -> set[str]:
    if (
        problem.problem_type is CatalogProblemType.FINGERPRINT_CONFLICT
        and assisted_conflict(problem)
    ):
        paths = {
            conflict_observation(entry)["relative_path"]
            for entry in problem.resolution_data["tracks"]
        }
    else:
        paths = {
            candidate["relative_path"] for candidate in relocation_candidates(problem)
        }
    return paths & problem.relative_paths
