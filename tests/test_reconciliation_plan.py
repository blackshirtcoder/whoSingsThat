from dataclasses import FrozenInstanceError, replace
from random import Random

import pytest
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session
from test_reconciliation_analysis import (
    DISAPPEARED,
    INVALID_MP3,
    MISSING_METADATA,
    UNREADABLE,
    WIDE_ID,
    observed,
    stored,
)

from who_sings_that.catalog.models import MediaStatus, MetadataSource, MetadataStatus
from who_sings_that.catalog.reconciliation_analysis import (
    AnalysisCancelled,
    AnalysisStage,
    analyze_catalog,
)
from who_sings_that.catalog.reconciliation_discovery import DiscoverySnapshot
from who_sings_that.database.catalog_problems import _encode_resolution_data
from who_sings_that.database.types import CatalogProblemType as Kind


def recording(path, title):
    return observed(path, title=title)


def snapshot_for(*proposals):
    """Build exact-path proposals as (original title, observed title) pairs."""
    originals = []
    observations = []
    for index, (original, proposal) in enumerate(proposals, WIDE_ID):
        path = f"{index}.mp3"
        track = stored(recording(path, original), index)
        if original is None:
            track = replace(track, fingerprint=None)
        originals.append(track)
        if proposal is not None:
            observations.append(recording(path, proposal))
    return DiscoverySnapshot(tuple(originals), tuple(observations))


def extend(snapshot, *observations):
    return replace(snapshot, observations=(*snapshot.observations, *observations))


def final_tracks(plan):
    return {track.track_id: track for track in (*plan.original_tracks, *plan.updates)}


def problems_of(plan, kind):
    return [problem for problem in plan.problems if problem.problem_type is kind]


def assert_consistent(plan, snapshot):
    final = final_tracks(plan)
    assert set(final) == {track.track_id for track in snapshot.existing_tracks}
    for track in snapshot.existing_tracks:
        assert final[track.track_id].created_at == track.created_at
    intended = (*final.values(), *plan.insertions)
    assert len({item.relative_path for item in intended}) == len(intended)
    fingerprints = [
        item.fingerprint for item in intended if item.fingerprint is not None
    ]
    assert len(set(fingerprints)) == len(fingerprints)
    assert all(item.healthy for item in plan.insertions)
    for problem in plan.problems:
        assert set(problem.track_ids) <= final.keys()
        assert set(problem.insertion_paths) <= {
            item.relative_path for item in plan.insertions
        }
        assert _encode_resolution_data(problem.resolution_data) is not None
    summary = plan.summary
    assert summary.unchanged + summary.updated + summary.relocated == len(final)
    assert summary.updated + summary.relocated == len(plan.updates)
    assert summary.newly_cataloged == len(plan.insertions)
    assert summary.final_total == len(intended)
    assert summary.physical_recordings_examined == len(snapshot.observations)
    assert summary.outstanding_problems == len(plan.problems)
    assert dict(summary.problems_by_type) == {
        kind: len(problems_of(plan, kind)) for kind in Kind
    }


def test_empty_and_unchanged_plans():
    for snapshot in (DiscoverySnapshot((), ()), snapshot_for(("a", "a"), ("b", "b"))):
        plan = analyze_catalog(snapshot)
        assert plan.original_tracks == snapshot.existing_tracks
        assert not (plan.updates or plan.insertions or plan.problems)
        assert plan.summary.unchanged == len(plan.original_tracks)
        assert_consistent(plan, snapshot)


@pytest.mark.parametrize("prior_media", [MediaStatus.MISSING, MediaStatus.INVALID])
def test_recovery_refreshes_complete_existing_record(prior_media):
    initial = observed(media=prior_media, problems=(INVALID_MP3,))
    original = stored(initial)
    replacement = observed(title="New", source=MetadataSource.ID3)
    plan = analyze_catalog(DiscoverySnapshot((original,), (replacement,)))
    assert plan.updates == (stored(replacement),)
    assert plan.original_tracks == (original,)
    assert plan.summary.updated == 1
    assert plan.problems == ()


def test_missing_records_keep_paths_and_multiple_nulls_and_second_pass_omits_writes():
    snapshot = snapshot_for((None, None), (None, None), ("c", None))
    plan = analyze_catalog(snapshot)
    assert plan.summary.updated == 3
    assert [item.fingerprint for item in plan.updates] == [
        track.fingerprint for track in snapshot.existing_tracks
    ]
    assert all(item.media_status is MediaStatus.MISSING for item in plan.updates)
    assert len(problems_of(plan, Kind.MISSING_RECORDING)) == 3
    assert_consistent(plan, snapshot)
    repeated = analyze_catalog(DiscoverySnapshot(plan.updates, ()))
    assert repeated.updates == ()
    assert repeated.summary.unchanged == 3
    assert repeated.problems[0].resolution_data["final"]["media_status"] == "missing"


@pytest.mark.parametrize(
    "moves",
    [
        (("a", "b"), ("b", "c")),
        (("a", "b"), ("b", "a")),
        (("a", "b"), ("b", "c"), ("c", "d"), ("d", "e")),
        (("a", "b"), ("b", "c"), ("c", "d"), ("d", "a")),
    ],
    ids=["transfer", "exchange", "chain", "cycle"],
)
def test_valid_final_state_changes(moves):
    snapshot = snapshot_for(*moves)
    plan = analyze_catalog(snapshot)
    assert plan.updates == tuple(
        stored(observation, original.track_id)
        for original, observation in zip(
            snapshot.existing_tracks, snapshot.observations
        )
    )
    assert plan.problems == ()
    assert_consistent(plan, snapshot)


def test_transfers_cycles_conflicts_and_relinquished_admission_coexist():
    snapshot = snapshot_for(
        ("a", "b"),
        ("b", "c"),
        ("d", "e"),
        ("e", "d"),
        ("f", "g"),
        ("g", "g"),
        ("h", "i"),
        ("j", "j"),
    )
    observations = list(snapshot.observations)
    observations[5] = replace(observations[5], metadata_source=MetadataSource.ID3)
    snapshot = extend(
        replace(snapshot, observations=tuple(observations)), recording("new.mp3", "a")
    )
    plan = analyze_catalog(snapshot)
    assert [track.track_id - WIDE_ID for track in plan.updates] == [0, 1, 2, 3, 5, 6]
    assert final_tracks(plan)[WIDE_ID + 5].metadata_source is MetadataSource.ID3
    assert [item.relative_path for item in plan.insertions] == ["new.mp3"]
    (problem,) = plan.problems
    assert problem.track_ids == (WIDE_ID + 4, WIDE_ID + 5)
    assert problem.resolution_data["assistance_candidate"]
    assert final_tracks(plan)[WIDE_ID + 4] == snapshot.existing_tracks[4]
    assert final_tracks(plan)[WIDE_ID + 4].is_catalog_eligible
    assert_consistent(plan, snapshot)


@pytest.mark.parametrize("originals", [("a", "b"), (None, "b", "c")])
def test_all_competing_established_acquisitions_are_rejected(originals):
    snapshot = snapshot_for(*((original, "target") for original in originals))
    snapshot = replace(
        snapshot,
        observations=tuple(
            replace(observation, metadata_source=MetadataSource.ID3)
            for observation in snapshot.observations
        ),
    )
    plan = analyze_catalog(snapshot)
    assert plan.updates == ()
    assert plan.summary.unchanged == len(originals)
    (problem,) = problems_of(plan, Kind.FINGERPRINT_CONFLICT)
    assert problem.track_ids == tuple(
        track.track_id for track in snapshot.existing_tracks
    )
    (event,) = problem.resolution_data["conflicts"]
    assert event["kind"] == "competing_claims"
    assert event["rejected_track_ids"] == list(problem.track_ids)
    assert event["owner_track_id"] is None
    assert_consistent(plan, snapshot)


def test_simple_dependent_chain_forms_one_conflict():
    snapshot = snapshot_for(("a", "b"), ("b", "c"), ("c", "c"))
    plan = analyze_catalog(snapshot)
    assert plan.updates == ()
    (problem,) = plan.problems
    assert problem.track_ids == (WIDE_ID, WIDE_ID + 1, WIDE_ID + 2)
    direct, dependent = problem.resolution_data["conflicts"]
    assert direct["owner_track_id"] == WIDE_ID + 2
    assert direct["rejected_track_ids"] == [WIDE_ID + 1]
    assert dependent["owner_track_id"] == WIDE_ID + 1
    assert dependent["rejected_track_ids"] == [WIDE_ID]
    assert not problem.resolution_data["assistance_candidate"]


def test_rejected_recovery_preserves_stored_health_and_describes_present_observation():
    snapshot = snapshot_for(("a", "b"), ("b", "b"))
    recovering, owner = snapshot.existing_tracks
    recovering = replace(recovering, media_status=MediaStatus.MISSING)
    snapshot = replace(snapshot, existing_tracks=(recovering, owner))
    plan = analyze_catalog(snapshot)
    assert plan.updates == ()
    (conflict,) = plan.problems
    assert "is missing" not in conflict.diagnostic_message
    facts = conflict.resolution_data["tracks"][0]
    assert facts["exact_observation"]["media_status"] == "valid"
    assert facts["final"]["media_status"] == "missing"


def test_interconnected_direct_and_dependent_conflicts_are_distinct_from_independent_component():
    snapshot = snapshot_for(
        ("a", "c"),
        ("b", "c"),
        ("c", "d"),
        ("d", "d"),
        ("e", "a"),
        (None, "e"),
        ("f", "g"),
        ("g", "g"),
    )
    plan = analyze_catalog(snapshot)
    main, independent = problems_of(plan, Kind.FINGERPRINT_CONFLICT)
    assert main.track_ids == tuple(range(WIDE_ID, WIDE_ID + 6))
    assert independent.track_ids == (WIDE_ID + 6, WIDE_ID + 7)
    assert plan.updates == ()
    events = main.resolution_data["conflicts"]
    assert {event["kind"] for event in events} == {
        "competing_claims",
        "continuing_owner",
        "restored_owner",
    }
    assert {tuple(event["rejected_track_ids"]) for event in events} == {
        (),
        (WIDE_ID, WIDE_ID + 1),
        (WIDE_ID + 2,),
        (WIDE_ID + 4,),
        (WIDE_ID + 5,),
    }
    assert_consistent(plan, snapshot)


@pytest.mark.parametrize("copies", [0, 1, 2])
def test_conflicting_claim_with_absent_continuing_owner(copies):
    snapshot = snapshot_for(("a", "b"), ("b", None))
    candidates = [
        replace(recording(f"copy{index}.mp3", "b"), metadata_source=MetadataSource.ID3)
        for index in range(copies)
    ]
    snapshot = extend(snapshot, *candidates)
    plan = analyze_catalog(snapshot)
    (owner,) = plan.updates
    original = snapshot.existing_tracks[1]
    assert owner.track_id == original.track_id
    assert owner.fingerprint == original.fingerprint
    assert plan.insertions == ()
    (conflict,) = problems_of(plan, Kind.FINGERPRINT_CONFLICT)
    assert conflict.track_ids == (WIDE_ID, WIDE_ID + 1)
    assert not problems_of(plan, Kind.MISSING_RECORDING)
    assert not problems_of(plan, Kind.DUPLICATE_RECORDING)
    if copies == 1:
        assert owner == stored(candidates[0], original.track_id)
        assert plan.summary.relocated == 1 and plan.summary.updated == 0
        assert not problems_of(plan, Kind.AMBIGUOUS_RELOCATION)
        assert (
            conflict.resolution_data["tracks"][1]["final"]["relative_path"]
            == "copy0.mp3"
        )
    else:
        assert owner.media_status is MediaStatus.MISSING
        assert owner.relative_path == original.relative_path
        assert not conflict.resolution_data["assistance_candidate"]
        assert plan.summary.updated == 1 and plan.summary.relocated == 0
        assert len(problems_of(plan, Kind.AMBIGUOUS_RELOCATION)) == (copies == 2)
        if copies == 2:
            (ambiguity,) = problems_of(plan, Kind.AMBIGUOUS_RELOCATION)
            assert ambiguity.track_ids == (owner.track_id,)
            assert [
                entry["relative_path"]
                for entry in ambiguity.resolution_data["relocation_candidates"]
            ] == [candidate.relative_path for candidate in candidates]
    assert_consistent(plan, snapshot)


@pytest.mark.parametrize("established", [False, True])
@pytest.mark.parametrize(
    ("media", "needs_review", "unexamined", "expected"),
    [
        (MediaStatus.VALID, True, False, {Kind.INVALID_METADATA}),
        (MediaStatus.UNREADABLE, False, False, {Kind.INVALID_MEDIA}),
        (MediaStatus.UNREADABLE, True, True, {Kind.INVALID_MEDIA}),
        (
            MediaStatus.UNREADABLE,
            True,
            False,
            {Kind.INVALID_MEDIA, Kind.INVALID_METADATA},
        ),
        (MediaStatus.INVALID, True, False, {Kind.INVALID_MEDIA, Kind.INVALID_METADATA}),
    ],
)
def test_final_diagnostics_require_evidence(
    established, media, needs_review, unexamined, expected
):
    original = stored(observed())
    diagnostics = []
    if media is not MediaStatus.VALID:
        diagnostics.append(
            UNREADABLE if media is MediaStatus.UNREADABLE else INVALID_MP3
        )
    if needs_review:
        diagnostics.append(MISSING_METADATA)
    failure = replace(
        observed(
            title=None if needs_review else "Healthy metadata",
            media=media,
            metadata=MetadataStatus.NEEDS_REVIEW
            if needs_review
            else MetadataStatus.COMPLETE,
            problems=tuple(diagnostics),
            duration=float("nan"),
        ),
        metadata_unexamined=unexamined,
    )
    snapshot = DiscoverySnapshot((original,) if established else (), (failure,))
    plan = analyze_catalog(snapshot)
    assert {problem.problem_type for problem in plan.problems} == expected
    assert plan.insertions == ()
    for problem in plan.problems:
        assert problem.track_ids == ((original.track_id,) if established else ())
        facts = problem.resolution_data[
            "exact_observation" if established else "observation"
        ]
        assert facts["duration_seconds"] is None
        assert facts["nonfinite_duration_seconds"] == "nan"
        assert facts["metadata_unexamined"] == unexamined
        assert [item["message"] for item in facts["diagnostics"]] == [
            diagnostic.message for diagnostic in diagnostics
        ]
    if established:
        (updated,) = plan.updates
        assert updated.problems == tuple(diagnostics)
        assert updated.metadata_status == failure.metadata_status
        assert updated.fingerprint == original.fingerprint
        assert updated.title == original.title
        assert not updated.is_catalog_eligible
    assert_consistent(plan, snapshot)


def test_disappeared_exact_match_is_not_relocated_and_uncataloged_disappearance_is_ignored():
    original = stored(observed())
    vanished = replace(
        observed(), media_status=MediaStatus.MISSING, problems=(DISAPPEARED,)
    )
    copy = replace(observed(), relative_path="copy.mp3")
    unrelated = replace(vanished, relative_path="vanished.mp3")
    snapshot = DiscoverySnapshot((original,), (vanished, copy, unrelated))
    plan = analyze_catalog(snapshot)
    (updated,) = plan.updates
    assert updated.relative_path == original.relative_path
    assert updated.fingerprint == original.fingerprint
    assert updated.media_status is MediaStatus.MISSING
    assert plan.insertions == ()
    (missing,) = problems_of(plan, Kind.MISSING_RECORDING)
    assert "after enumeration" in missing.diagnostic_message
    assert DISAPPEARED.message in missing.diagnostic_message
    (duplicate,) = problems_of(plan, Kind.DUPLICATE_RECORDING)
    assert not duplicate.resolution_data["retained"]["healthy_physical_match"]
    assert "stored fingerprint" in duplicate.diagnostic_message
    assert plan.summary.outstanding_problems == 2
    assert plan.summary.physical_recordings_examined == 3
    assert_consistent(plan, snapshot)


def test_disappeared_owner_is_in_conflict_and_missing_problem_is_suppressed():
    snapshot = snapshot_for(("a", "b"), ("b", "b"))
    challenger, owner = snapshot.observations
    snapshot = replace(
        snapshot,
        observations=(
            challenger,
            replace(owner, media_status=MediaStatus.MISSING, problems=(DISAPPEARED,)),
        ),
    )
    plan = analyze_catalog(snapshot)
    (problem,) = plan.problems
    assert problem.problem_type is Kind.FINGERPRINT_CONFLICT
    assert (
        problem.resolution_data["tracks"][1]["exact_observation"]["diagnostics"][0][
            "message"
        ]
        == DISAPPEARED.message
    )


def test_duplicate_ordering_and_insertion_reference_and_unhealthy_exclusion():
    paths = ["Music/z.mp3", "MUSIC/Écho.mp3", "Music/echo.mp3", "MUSIC/Echo.mp3"]
    copies = [recording(path, "same") for path in paths]
    bad = replace(
        copies[0],
        relative_path="aa.mp3",
        media_status=MediaStatus.INVALID,
        problems=(INVALID_MP3,),
    )
    unique = recording("solo.mp3", "unique")
    short = replace(
        recording("short.mp3", "short"), duration_seconds=0.0001, fingerprint=None
    )
    shorter = replace(short, relative_path="also-short.mp3")
    snapshot = DiscoverySnapshot((), (*copies, bad, unique, short, shorter))
    plan = analyze_catalog(snapshot)
    assert plan.insertions == (shorter, copies[3], short, unique)
    assert bad.fingerprint == copies[3].fingerprint
    (duplicate,) = problems_of(plan, Kind.DUPLICATE_RECORDING)
    assert duplicate.track_ids == ()
    assert duplicate.insertion_paths == (paths[3],)
    assert duplicate.relative_paths == tuple(paths[index] for index in (3, 1, 2, 0))
    assert duplicate.resolution_data["retained"]["insertion_path"] == paths[3]
    assert [
        item["relative_path"]
        for item in duplicate.resolution_data["redundant_observations"]
    ] == [paths[index] for index in (1, 2, 0)]
    assert len(problems_of(plan, Kind.INVALID_MEDIA)) == 1
    assert_consistent(plan, snapshot)


def test_combined_disputed_stale_relocated_ambiguous_and_duplicate_decisions():
    snapshot = snapshot_for(
        ("a", "disputed"),
        ("b", "disputed"),
        ("c", "a"),
        ("d", "e"),
        ("e", None),
        ("f", "g"),
        ("g", None),
        ("h", "i"),
        ("i", "i"),
        ("j", "k"),
    )
    snapshot = extend(
        snapshot,
        *(
            recording(path + ".mp3", title)
            for path, title in [
                ("disputed1", "disputed"),
                ("disputed2", "disputed"),
                ("direct stale", "a"),
                ("dependent stale", "c"),
                ("move", "e"),
                ("ambiguous1", "g"),
                ("ambiguous2", "g"),
                ("duplicate1", "i"),
                ("duplicate2", "i"),
                ("stale elsewhere", "h"),
                ("released", "j"),
                ("unrelated", "unrelated"),
            ]
        ),
    )
    plan = analyze_catalog(snapshot)
    conflicts = problems_of(plan, Kind.FINGERPRINT_CONFLICT)
    assert [item.track_ids for item in conflicts] == [
        tuple(range(WIDE_ID, WIDE_ID + 3)),
        (WIDE_ID + 3, WIDE_ID + 4),
        (WIDE_ID + 5, WIDE_ID + 6),
        (WIDE_ID + 7, WIDE_ID + 8),
    ]
    blocked = conflicts[0].resolution_data["blocked_admissions"]
    assert {
        item["observation"]["relative_path"]: (item["reason"], item["owner_track_id"])
        for item in blocked
    } == {
        "dependent stale.mp3": ("stale_retained_owner", WIDE_ID + 2),
        "direct stale.mp3": ("stale_retained_owner", WIDE_ID),
        "disputed1.mp3": ("disputed_unowned", None),
        "disputed2.mp3": ("disputed_unowned", None),
    }
    assert all(
        item["observation"]["relative_path"] in conflicts[0].relative_paths
        for item in blocked
    )
    assert not conflicts[0].resolution_data["assistance_candidate"]
    assert "stale elsewhere.mp3" in conflicts[3].relative_paths
    (duplicate,) = problems_of(plan, Kind.DUPLICATE_RECORDING)
    assert duplicate.track_ids == (WIDE_ID + 8,)
    assert duplicate.resolution_data["retained"]["healthy_physical_match"]
    assert {"duplicate1.mp3", "duplicate2.mp3"} <= set(duplicate.relative_paths)
    assert len(problems_of(plan, Kind.AMBIGUOUS_RELOCATION)) == 1
    assert not problems_of(plan, Kind.MISSING_RECORDING)
    assert [item.relative_path for item in plan.insertions] == [
        "released.mp3",
        "unrelated.mp3",
    ]
    assert (plan.summary.unchanged, plan.summary.updated, plan.summary.relocated) == (
        7,
        2,
        1,
    )
    assert_consistent(plan, snapshot)
    return_snapshot_order = list(snapshot.existing_tracks)
    observation_order = list(snapshot.observations)
    random = Random(23)
    for _ in range(6):
        random.shuffle(return_snapshot_order)
        random.shuffle(observation_order)
        assert (
            analyze_catalog(
                DiscoverySnapshot(
                    tuple(return_snapshot_order), tuple(observation_order)
                )
            )
            == plan
        )


def test_plan_is_detached_immutable_and_requires_no_external_state(monkeypatch):
    from pathlib import Path

    def forbidden(*args, **kwargs):
        pytest.fail("Analysis attempted external access")

    monkeypatch.setattr(Engine, "connect", forbidden)
    monkeypatch.setattr(Session, "execute", forbidden)
    monkeypatch.setattr(Path, "open", forbidden)
    monkeypatch.setattr(Path, "stat", forbidden)
    snapshot = snapshot_for(("a", "b"), ("b", "b"))
    snapshot = extend(
        snapshot, recording("Écho.mp3", "unique"), recording("夜.mp3", "unique")
    )
    plan = analyze_catalog(snapshot)
    assert plan.original_tracks == snapshot.existing_tracks
    (insertion,) = plan.insertions
    assert insertion.relative_path == "Écho.mp3"
    assert not hasattr(insertion, "track_id") and not hasattr(insertion, "created_at")
    with pytest.raises(FrozenInstanceError):
        plan.insertions = ()
    with pytest.raises(FrozenInstanceError):
        insertion.relative_path = "different.mp3"
    (conflict,) = problems_of(plan, Kind.FINGERPRINT_CONFLICT)
    decoded = conflict.resolution_data
    assert decoded["tracks"][0]["original"]["track_id"] == WIDE_ID
    assert decoded["tracks"][0]["original"]["artist"] == "Élodie"
    decoded["tracks"].clear()
    assert conflict.resolution_data["tracks"]


@pytest.mark.parametrize("stage", [None, *AnalysisStage])
def test_cancellation_at_stage_boundaries(stage):
    stages = []
    with pytest.raises(AnalysisCancelled):
        analyze_catalog(
            snapshot_for(("a", "a")),
            on_progress=stages.append,
            is_cancelled=lambda: stage is None or bool(stages and stages[-1] is stage),
        )
    assert stages == (
        []
        if stage is None
        else list(AnalysisStage)[: list(AnalysisStage).index(stage) + 1]
    )


@pytest.mark.parametrize(
    ("stage", "check_number"),
    [
        (AnalysisStage.EXACT_PATHS, 20),
        (AnalysisStage.FINGERPRINT_OWNERSHIP, 20),
        (AnalysisStage.FINGERPRINT_OWNERSHIP, 400),
        (AnalysisStage.FINGERPRINT_OWNERSHIP, 650),
        (AnalysisStage.ADMISSION, 20),
        (AnalysisStage.FINAL_PLAN, 20),
    ],
)
def test_cancellation_during_work(stage, check_number):
    snapshot = snapshot_for(
        *[(str(index), str(min(index + 1, 99))) for index in range(100)]
    )
    snapshot = extend(
        snapshot, *(recording(f"new/{index}.mp3", str(index)) for index in range(100))
    )
    stages = []
    checks = 0

    def cancel():
        nonlocal checks
        if stages and stages[-1] is stage:
            checks += 1
        return checks == check_number

    with pytest.raises(AnalysisCancelled):
        analyze_catalog(snapshot, on_progress=stages.append, is_cancelled=cancel)
    assert stages[-1] is stage
    assert len(snapshot.existing_tracks) == 100
    assert len(snapshot.observations) == 200


def test_cancellation_on_last_check():
    snapshot = snapshot_for(("a", "a"))
    checks = 0
    stop = None

    def cancel():
        nonlocal checks
        checks += 1
        return checks == stop

    stages = []
    analyze_catalog(snapshot, on_progress=stages.append, is_cancelled=cancel)
    assert stages == list(AnalysisStage)
    stop, checks = checks, 0
    with pytest.raises(AnalysisCancelled):
        analyze_catalog(snapshot, is_cancelled=cancel)


def test_long_dependent_chain_and_synthetic_collection_scale():
    size = 4101
    healthy = snapshot_for(*[(str(index), str(index)) for index in range(size)])
    plan = analyze_catalog(healthy)
    assert plan.summary.unchanged == size
    assert plan.summary.outstanding_problems == 0
    assert_consistent(plan, healthy)

    length = 2400
    mixed = snapshot_for(
        *[(str(index), str(min(index + 1, length - 1))) for index in range(length)],
        *[(str(index), str(index)) for index in range(length, size - 3)],
        ("cycle1", "cycle2"),
        ("cycle2", "cycle1"),
        ("release", "new"),
    )
    mixed = extend(
        mixed, recording("released.mp3", "release"), recording("stale.mp3", "0")
    )
    plan = analyze_catalog(mixed)
    (conflict,) = plan.problems
    assert len(conflict.track_ids) == length
    assert len(conflict.resolution_data["conflicts"]) == length - 1
    assert (
        conflict.resolution_data["blocked_admissions"][0]["reason"]
        == "stale_retained_owner"
    )
    assert plan.summary.updated == 3 and plan.summary.unchanged == size - 3
    assert plan.summary.newly_cataloged == 1
    assert_consistent(plan, mixed)
