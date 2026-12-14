from dataclasses import FrozenInstanceError, fields, replace
from datetime import UTC, datetime
from pathlib import Path

import pytest
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from who_sings_that.catalog.fingerprint import recording_fingerprint
from who_sings_that.catalog.models import (
    CatalogProblem,
    CatalogProblemCode,
    MediaStatus,
    MetadataSource,
    MetadataStatus,
)
from who_sings_that.catalog.reconciliation_analysis import (
    AnalysisCancelled,
    AnalysisStage,
    ExistingTrackOutcome,
    FoundationalAnalysis,
    analyze_catalog_foundations,
)
from who_sings_that.catalog.reconciliation_discovery import (
    DiscoverySnapshot,
    RecordingObservation,
)
from who_sings_that.database.catalog import StoredTrack
from who_sings_that.database.types import CatalogProblemType

INVALID_MP3 = CatalogProblem(CatalogProblemCode.INVALID_MP3, "bad MPEG header")
MISSING_METADATA = CatalogProblem(CatalogProblemCode.METADATA_MISSING, "missing title")
DISAPPEARED = CatalogProblem(
    CatalogProblemCode.FILE_MISSING, "file vanished during inspection"
)
UNREADABLE = CatalogProblem(CatalogProblemCode.FILE_UNREADABLE, "file changed again")
WIDE_ID = 2**60 + 1


def observed(
    path="Música/Élodie - 夜.mp3",
    *,
    artist="Élodie",
    title="夜",
    duration=8.75,
    size=8291,
    source=MetadataSource.FILENAME,
    metadata=MetadataStatus.COMPLETE,
    media=MediaStatus.VALID,
    problems=(),
):
    return RecordingObservation(
        path,
        artist,
        title,
        duration,
        size,
        recording_fingerprint(artist, title, duration, size),
        source,
        metadata,
        media,
        problems,
    )


def stored(observation, track_id=WIDE_ID):
    return StoredTrack(
        track_id=track_id,
        created_at=datetime(2024, 8, 21, 23, 4, 2, 128, UTC),
        **{
            field.name: getattr(observation, field.name)
            for field in fields(StoredTrack)
            if field.name not in {"track_id", "created_at"}
        },
    )


def analyze(tracks=(), observations=(), **callbacks):
    return analyze_catalog_foundations(
        DiscoverySnapshot(tracks, observations), **callbacks
    )


def assert_retained_recording(original, proposed):
    for field in (
        "track_id",
        "created_at",
        "relative_path",
        "artist",
        "title",
        "duration_seconds",
        "file_size_bytes",
        "fingerprint",
        "metadata_source",
    ):
        assert getattr(proposed, field) == getattr(original, field), field


def test_empty_snapshot():
    assert analyze() == FoundationalAnalysis((), (), ())


def test_unchanged_healthy_exact_path_is_reserved():
    observation = observed()
    track = stored(observation)
    result = analyze((track,), (observation,))
    (match,) = result.existing_tracks
    assert match.original is track
    assert match.proposed == track
    assert match.exact_observation is observation
    assert match.relocation_candidates == match.problems == ()
    assert match.outcome is ExistingTrackOutcome.UNCHANGED
    assert result.reserved_observations == (observation,)
    assert result.unmatched_observations == ()


@pytest.mark.parametrize(
    "changes",
    [
        {"artist": "另一位", "title": "新曲", "duration": 17.25, "size": 96123},
        {"source": MetadataSource.ID3},
        {"duration": 0.0004},
    ],
    ids=[
        "different-recording",
        "provenance-only",
        "healthy-null-fingerprint",
    ],
)
def test_healthy_exact_path_proposes_all_observed_fields(changes):
    before = observed()
    after = observed(**changes)
    track = stored(before)
    (match,) = analyze((track,), (after,)).existing_tracks
    assert match.outcome is ExistingTrackOutcome.UPDATED
    assert match.original is track
    assert match.proposed == stored(after)
    assert match.exact_observation is after
    assert match.problems == ()
    assert match.proposed.is_catalog_eligible


def test_healthy_exact_path_clears_stale_diagnostics():
    observation = observed()
    track = replace(stored(observation), problems=(UNREADABLE,))
    (match,) = analyze((track,), (observation,)).existing_tracks
    assert match.proposed == stored(observation)
    assert match.outcome is ExistingTrackOutcome.UPDATED


@pytest.mark.parametrize("prior_media", [MediaStatus.INVALID, MediaStatus.MISSING])
def test_healthy_exact_path_restores_existing_record(prior_media):
    observation = observed(source=MetadataSource.ID3)
    track = replace(
        stored(observation),
        metadata_status=MetadataStatus.NEEDS_REVIEW,
        media_status=prior_media,
        problems=(INVALID_MP3,),
    )
    (match,) = analyze((track,), (observation,)).existing_tracks
    assert match.proposed == stored(observation)
    assert match.outcome is ExistingTrackOutcome.UPDATED
    assert match.proposed.is_catalog_eligible
    assert match.problems == ()


@pytest.mark.parametrize(
    "path",
    [
        "música/Élodie - 夜.mp3",
        "Musica/Élodie - 夜.mp3",
        "Mu\u0301sica/Élodie - 夜.mp3",
    ],
    ids=["case", "accent", "unicode-normalization"],
)
def test_exact_match_compares_original_paths(path):
    track = stored(observed())
    candidate = observed(path)
    (match,) = analyze((track,), (candidate,)).existing_tracks
    assert match.exact_observation is None
    assert match.outcome is ExistingTrackOutcome.RELOCATED
    assert match.proposed.relative_path == path


@pytest.mark.parametrize("failed", [False, True], ids=["healthy", "unhealthy"])
def test_exact_path_relationships_globally_precede_relocation(failed):
    absent = stored(observed("old.mp3", title="Shared"))
    keeper = stored(observed("keeper.mp3"), WIDE_ID + 1)
    exact = observed(
        keeper.relative_path,
        title="Shared",
        media=MediaStatus.UNREADABLE if failed else MediaStatus.VALID,
        problems=(UNREADABLE,) if failed else (),
    )
    assert exact.fingerprint == absent.fingerprint
    result = analyze((absent, keeper), (exact,))
    missing, matched = result.existing_tracks
    assert missing.original is absent
    assert missing.relocation_candidates == ()
    assert missing.problems[0].problem_type is CatalogProblemType.MISSING_RECORDING
    assert matched.exact_observation is exact
    if not failed:
        assert matched.proposed.fingerprint == absent.fingerprint
    assert result.reserved_observations == (exact,)
    assert result.unmatched_observations == ()


@pytest.mark.parametrize(
    ("metadata", "media", "diagnostics", "classifications"),
    [
        (
            MetadataStatus.COMPLETE,
            MediaStatus.INVALID,
            (INVALID_MP3,),
            (CatalogProblemType.INVALID_MEDIA,),
        ),
        (
            MetadataStatus.NEEDS_REVIEW,
            MediaStatus.VALID,
            (MISSING_METADATA,),
            (CatalogProblemType.INVALID_METADATA,),
        ),
        (
            MetadataStatus.NEEDS_REVIEW,
            MediaStatus.INVALID,
            (MISSING_METADATA, INVALID_MP3),
            (CatalogProblemType.INVALID_MEDIA, CatalogProblemType.INVALID_METADATA),
        ),
    ],
    ids=["media", "metadata", "both"],
)
def test_unhealthy_exact_path_retains_coherent_recording(
    metadata, media, diagnostics, classifications
):
    track = stored(observed())
    observation = observed(
        title="partial title",
        duration=None if media is MediaStatus.INVALID else 40.5,
        size=18421,
        source=MetadataSource.ID3,
        metadata=metadata,
        media=media,
        problems=diagnostics,
    )
    (match,) = analyze((track,), (observation,)).existing_tracks
    assert_retained_recording(track, match.proposed)
    assert match.exact_observation is observation
    assert match.proposed.media_status is media
    assert match.proposed.metadata_status is metadata
    assert match.proposed.problems == diagnostics
    assert not match.proposed.is_catalog_eligible
    assert match.outcome is ExistingTrackOutcome.UPDATED
    assert tuple(problem.problem_type for problem in match.problems) == classifications
    assert all(
        problem.relative_paths == (track.relative_path,) for problem in match.problems
    )
    assert {problem.diagnostic_message for problem in match.problems} == {
        diagnostic.message for diagnostic in diagnostics
    }


@pytest.mark.parametrize("fingerprint_null", [False, True])
def test_disappearance_is_an_exact_relationship_even_with_observed_fingerprint(
    fingerprint_null,
):
    track = stored(observed())
    if fingerprint_null:
        track = replace(track, fingerprint=None)
    failed = observed(title="new", media=MediaStatus.MISSING, problems=(DISAPPEARED,))
    candidate = observed("possible relocation.mp3")
    assert failed.fingerprint is not None
    result = analyze((track,), (failed, candidate))
    (match,) = result.existing_tracks
    assert_retained_recording(track, match.proposed)
    assert match.exact_observation is failed
    assert match.proposed.media_status is MediaStatus.MISSING
    assert match.proposed.problems == (DISAPPEARED,)
    assert match.relocation_candidates == ()
    (problem,) = match.problems
    assert problem.problem_type is CatalogProblemType.MISSING_RECORDING
    assert DISAPPEARED.message in problem.diagnostic_message
    assert result.reserved_observations == (failed,)
    assert result.unmatched_observations == (candidate,)


def test_media_only_failure_does_not_promote_retained_metadata_status():
    track = stored(observed(title=None, metadata=MetadataStatus.NEEDS_REVIEW))
    observation = observed(media=MediaStatus.UNREADABLE, problems=(UNREADABLE,))
    (match,) = analyze((track,), (observation,)).existing_tracks
    assert_retained_recording(track, match.proposed)
    assert match.proposed.metadata_status is MetadataStatus.NEEDS_REVIEW
    assert [problem.problem_type for problem in match.problems] == [
        CatalogProblemType.INVALID_MEDIA
    ]


def test_repeated_unhealthy_exact_path_reports_problem_without_update():
    observation = observed(media=MediaStatus.UNREADABLE, problems=(UNREADABLE,))
    track = stored(observation)
    (match,) = analyze((track,), (observation,)).existing_tracks
    assert match.outcome is ExistingTrackOutcome.UNCHANGED
    assert match.proposed == track
    assert match.problems[0].problem_type is CatalogProblemType.INVALID_MEDIA


@pytest.mark.parametrize(
    "prior_media", [MediaStatus.VALID, MediaStatus.INVALID, MediaStatus.MISSING]
)
def test_absence_preserves_recording_and_reports_missing(prior_media):
    track = stored(
        observed(
            media=prior_media,
            metadata=MetadataStatus.NEEDS_REVIEW,
            problems=(MISSING_METADATA, INVALID_MP3),
        )
    )
    # Both the basename and most fingerprint components agree.
    similar = observed("elsewhere/Élodie - 夜.mp3", size=8292)
    result = analyze((track,), (similar,))
    (match,) = result.existing_tracks
    assert_retained_recording(track, match.proposed)
    assert match.proposed.media_status is MediaStatus.MISSING
    assert match.proposed.metadata_status is track.metadata_status
    assert not match.proposed.is_catalog_eligible
    kept, missing = match.proposed.problems
    assert kept is MISSING_METADATA
    assert missing.code is CatalogProblemCode.FILE_MISSING
    assert match.outcome is ExistingTrackOutcome.UPDATED
    (problem,) = match.problems
    assert problem.problem_type is CatalogProblemType.MISSING_RECORDING
    assert problem.relative_paths == (track.relative_path,)
    assert problem.diagnostic_message == missing.message
    assert result.reserved_observations == ()
    assert result.unmatched_observations == (similar,)

    (repeated,) = analyze((match.proposed,), (similar,)).existing_tracks
    assert repeated.outcome is ExistingTrackOutcome.UNCHANGED
    assert repeated.proposed == match.proposed
    assert repeated.problems == match.problems


def test_null_fingerprint_cannot_relocate_even_to_healthy_null_fingerprint():
    tiny = observed(duration=0.0004)
    track = stored(tiny)
    candidate = replace(tiny, relative_path="other.mp3")
    assert track.fingerprint is candidate.fingerprint is None
    result = analyze((track,), (candidate,))
    (match,) = result.existing_tracks
    assert_retained_recording(track, match.proposed)
    assert match.relocation_candidates == ()
    assert match.problems[0].problem_type is CatalogProblemType.MISSING_RECORDING
    assert result.unmatched_observations == (candidate,)


def test_unhealthy_observation_with_equal_fingerprint_cannot_relocate():
    track = stored(observed())
    failure = observed("new.mp3", media=MediaStatus.UNREADABLE, problems=(UNREADABLE,))
    assert failure.fingerprint == track.fingerprint
    result = analyze((track,), (failure,))
    (match,) = result.existing_tracks
    assert match.relocation_candidates == ()
    assert match.problems[0].problem_type is CatalogProblemType.MISSING_RECORDING
    assert result.reserved_observations == ()
    assert result.unmatched_observations == (failure,)


@pytest.mark.parametrize(
    "prior_media", [MediaStatus.VALID, MediaStatus.INVALID, MediaStatus.MISSING]
)
def test_unique_healthy_relocation_refreshes_recording_and_reserves_path(prior_media):
    track = stored(observed(media=prior_media, problems=(INVALID_MP3,)))
    candidate = observed(
        "Moved/夜.mp3", artist=" ÉLODIE ", duration=8.7502, source=MetadataSource.ID3
    )
    failed_copy = replace(
        candidate,
        relative_path="unreadable.mp3",
        media_status=MediaStatus.UNREADABLE,
        problems=(UNREADABLE,),
    )
    assert candidate.fingerprint == track.fingerprint
    result = analyze((track,), (failed_copy, candidate))
    (match,) = result.existing_tracks
    assert match.original is track
    assert match.exact_observation is None
    assert match.relocation_candidates == (candidate,)
    assert match.proposed == stored(candidate)
    assert match.proposed.is_catalog_eligible
    assert match.outcome is ExistingTrackOutcome.RELOCATED
    assert match.problems == ()
    assert result.reserved_observations == (candidate,)
    assert result.unmatched_observations == (failed_copy,)


@pytest.mark.parametrize("candidate_count", [2, 3])
def test_ambiguous_relocation_reserves_all_candidates_in_discovery_order(
    candidate_count,
):
    track = stored(observed())
    candidates = tuple(
        observed(path)
        for path in ("Copies/A.mp3", "Copies/á.mp3", "Copies/Z.mp3")[:candidate_count]
    )
    result = analyze((track,), candidates[::-1])
    (match,) = result.existing_tracks
    assert_retained_recording(track, match.proposed)
    assert match.proposed.media_status is MediaStatus.MISSING
    assert match.outcome is ExistingTrackOutcome.UPDATED
    assert match.exact_observation is None
    assert match.relocation_candidates == candidates
    (problem,) = match.problems
    assert problem.problem_type is CatalogProblemType.AMBIGUOUS_RELOCATION
    assert problem.relative_paths == tuple(
        candidate.relative_path for candidate in candidates
    )
    assert result.reserved_observations == candidates
    assert result.unmatched_observations == ()


@pytest.mark.parametrize(
    "titles",
    [("B", "C"), ("B", "A"), ("C", "C")],
    ids=["transfer", "exchange", "multiple-proposals"],
)
def test_ownership_dependent_exact_updates_remain_provisional(titles):
    originals = (
        stored(observed("a.mp3", title="A")),
        stored(observed("b.mp3", title="B"), WIDE_ID + 1),
    )
    observations = (
        observed("a.mp3", title=titles[0]),
        observed("b.mp3", title=titles[1]),
    )
    result = analyze(originals, observations)
    for original, observation, match in zip(
        originals, observations, result.existing_tracks, strict=True
    ):
        assert match.original is original
        assert match.original.fingerprint != observation.fingerprint
        assert match.proposed == stored(observation, original.track_id)
        assert match.outcome is ExistingTrackOutcome.UPDATED
        assert match.problems == ()
    assert result.reserved_observations == observations
    assert result.unmatched_observations == ()


def test_partition_is_deterministic_immutable_and_pure(monkeypatch):
    exact = observed("a.mp3", title="A")
    relocate = observed("b moved.mp3", title="B")
    copies = (observed("c copy.mp3", title="A"), observed("d copy.mp3", title="A"))
    unhealthy = observed("é.mp3", title=None, metadata=MetadataStatus.NEEDS_REVIEW)
    fresh = observed("f.mp3", title="new")
    tracks = (
        stored(exact),
        stored(replace(relocate, relative_path="old.mp3"), WIDE_ID + 1),
        stored(observed("missing.mp3", title="missing"), WIDE_ID + 2),
    )
    observations = (unhealthy, exact, fresh, copies[1], copies[0], relocate)
    snapshot = DiscoverySnapshot(tracks, observations)

    def forbidden(*args, **kwargs):
        pytest.fail("Analysis attempted external access")

    with monkeypatch.context() as patch:
        for owner, name in (
            (Engine, "connect"),
            (Session, "execute"),
            (Path, "open"),
            (Path, "stat"),
            (Path, "lstat"),
        ):
            patch.setattr(owner, name, forbidden)
        result = analyze_catalog_foundations(snapshot)
        assert result == analyze(tracks[::-1], observations)
        assert result == analyze(tracks, observations[::-1])
        assert result == analyze(
            tracks[1:] + tracks[:1], observations[2:] + observations[:2]
        )

    assert snapshot.existing_tracks is tracks
    assert snapshot.observations is observations
    assert tuple(match.original for match in result.existing_tracks) == tracks
    assert result.reserved_observations == (exact, relocate)
    assert result.unmatched_observations == (*copies, unhealthy, fresh)
    assert set(result.reserved_observations).isdisjoint(result.unmatched_observations)
    with pytest.raises(FrozenInstanceError):
        result.unmatched_observations = ()
    with pytest.raises(FrozenInstanceError):
        result.existing_tracks[0].proposed = tracks[1]
    with pytest.raises(FrozenInstanceError):
        result.existing_tracks[0].proposed.track_id = 42
    with pytest.raises(FrozenInstanceError):
        result.existing_tracks[-1].problems[0].diagnostic_message = "overwritten"


@pytest.mark.parametrize(
    "invalid", ["observation paths", "track IDs", "track paths", "stored fingerprints"]
)
def test_rejects_duplicate_relationship_keys(invalid):
    observation = observed()
    track = stored(observation)
    if invalid == "observation paths":
        tracks, observations = (track,), (observation, observation)
    else:
        second = stored(observed("other.mp3", title="other"), WIDE_ID + 1)
        match invalid:
            case "track IDs":
                second = replace(second, track_id=track.track_id)
            case "track paths":
                second = replace(second, relative_path=track.relative_path)
            case "stored fingerprints":
                second = replace(second, fingerprint=track.fingerprint)
        tracks, observations = (track, second), (observation,)
    with pytest.raises(ValueError, match="duplicate"):
        analyze(tracks, observations)


def test_progress_reports_stage_entry_and_can_cancel_synchronously():
    stages = []
    analyze(on_progress=stages.append)
    assert stages == [AnalysisStage.EXACT_PATHS, AnalysisStage.RELOCATIONS]

    for cancel_at in (AnalysisStage.EXACT_PATHS, AnalysisStage.RELOCATIONS):
        stages.clear()
        with pytest.raises(AnalysisCancelled):
            analyze(
                on_progress=stages.append,
                is_cancelled=lambda stage=cancel_at: stage in stages,
            )
        assert stages[-1] is cancel_at

    stages.clear()
    with pytest.raises(AnalysisCancelled):
        analyze(on_progress=stages.append, is_cancelled=lambda: True)
    assert not stages
