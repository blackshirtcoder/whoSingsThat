import inspect
import json
import sqlite3
from contextlib import closing
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

import pytest
from sqlalchemy import event, insert
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session
from test_database_history import history_snapshot
from test_reconciliation_analysis import INVALID_MP3, MISSING_METADATA, observed, stored
from test_reconciliation_plan import extend, final_tracks, recording, snapshot_for

from who_sings_that.catalog import MediaStatus, MetadataSource, MetadataStatus
from who_sings_that.catalog import reconciliation_update as database_update
from who_sings_that.catalog.reconciliation_analysis import analyze_catalog
from who_sings_that.catalog.reconciliation_discovery import DiscoverySnapshot
from who_sings_that.catalog.reconciliation_update import (
    StaleReconciliationPlanError,
    apply_reconciliation_plan,
)
from who_sings_that.database import (
    create_sqlite_engine,
    list_tracks,
    save_completed_game_history,
)
from who_sings_that.database.catalog_problems import (
    NewCatalogProblem,
    add_problem,
    get_maintenance_state,
    list_problems,
    set_last_successful_reconciliation_at,
)
from who_sings_that.database.initialize import initialize_database
from who_sings_that.database.models import TrackRow
from who_sings_that.database.playback_preferences import (
    save_remembered_playback_preferences,
)
from who_sings_that.database.playlist_composition import (
    create_playlist_with_composition,
)
from who_sings_that.database.types import CatalogProblemType as Kind
from who_sings_that.domain import GameSettings

BEFORE = datetime(2026, 12, 12, 1, 2, 3, 456789, UTC)
CREATED = datetime(2026, 12, 13, 1, 2, 3, 456789, UTC)
COMPLETED = datetime(2026, 12, 13, 1, 2, 4, 123456, UTC)


class InjectedFailure(RuntimeError):
    pass


@pytest.fixture
def engine(tmp_path):
    path = tmp_path / "reconciliation.sqlite3"
    initialize_database(path)
    engine = create_sqlite_engine(path)
    try:
        yield engine
    finally:
        engine.dispose()


def seed_tracks(engine, tracks):
    rows = [
        {
            "track_id": track.track_id,
            "created_at": track.created_at,
            "relative_path": track.relative_path,
            "artist": track.artist,
            "title": track.title,
            "duration_seconds": track.duration_seconds,
            "file_size_bytes": track.file_size_bytes,
            "fingerprint": track.fingerprint,
            "metadata_source": track.metadata_source.value,
            "metadata_status": track.metadata_status.value,
            "media_status": track.media_status.value,
            "problems": [
                {"code": problem.code.value, "message": problem.message}
                for problem in track.problems
            ],
        }
        for track in tracks
    ]
    if rows:
        with engine.begin() as connection:
            connection.execute(insert(TrackRow.__table__), rows)


def seed_prior_maintenance(engine, track_id=None):
    with Session(engine) as session, session.begin():
        problem = add_problem(
            session,
            NewCatalogProblem(
                Kind.INVALID_MEDIA,
                "Old problème",
                frozenset() if track_id is None else frozenset({track_id}),
                frozenset({"Old/É.mp3"}),
                {"retained": "old"},
            ),
        )
        set_last_successful_reconciliation_at(session, BEFORE)
    return problem


def maintenance(engine):
    with Session(engine) as session:
        return get_maintenance_state(session).last_successful_reconciliation_at


def problems(engine):
    with Session(engine) as session:
        return list_problems(session)


def dump_database(engine):
    """Read logical state (including sequences) with an independent DBAPI connection."""
    with closing(sqlite3.connect(engine.url.database, timeout=0)) as reader:
        names = reader.execute(
            "SELECT name FROM sqlite_schema WHERE type = 'table'"
        ).fetchall()
        return {
            name: sorted(reader.execute(f'SELECT * FROM "{name}"').fetchall(), key=repr)
            for (name,) in names
        }


def assert_usable(engine, plan):
    with closing(sqlite3.connect(engine.url.database, timeout=0)) as reader:
        assert reader.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        assert reader.execute("PRAGMA foreign_key_check").fetchall() == []
    assert apply_reconciliation_plan(engine, plan) is plan.summary
    assert_applied(engine, plan)


def assert_applied(engine, plan):
    catalog = {track.track_id: track for track in list_tracks(engine)}
    expected = final_tracks(plan)
    assert {track_id: catalog[track_id] for track_id in expected} == expected
    inserted = sorted(
        (track for track_id, track in catalog.items() if track_id not in expected),
        key=lambda track: track.track_id,
    )
    assert len(inserted) == len(plan.insertions)
    for actual, observation in zip(inserted, plan.insertions, strict=True):
        assert actual == replace(
            stored(observation, actual.track_id), created_at=actual.created_at
        )
    inserted_ids = {track.relative_path: track.track_id for track in inserted}
    for actual, planned in zip(problems(engine), plan.problems, strict=True):
        assert actual.problem_type == planned.problem_type
        assert actual.diagnostic_message == planned.diagnostic_message
        assert actual.relative_paths == frozenset(planned.relative_paths)
        assert actual.track_ids == frozenset(planned.track_ids) | {
            inserted_ids[path] for path in planned.insertion_paths
        }
        facts = planned.resolution_data
        if planned.insertion_paths:
            (path,) = planned.insertion_paths
            facts["retained"]["track_id"] = inserted_ids[path]
        assert actual.resolution_data == facts
    return inserted


@pytest.mark.parametrize("track_count", [0, 2])
def test_empty_and_unchanged_plans_advance_maintenance(
    engine, monkeypatch, track_count
):
    snapshot = snapshot_for(*[(str(i), str(i)) for i in range(track_count)])
    plan = analyze_catalog(snapshot)
    seed_tracks(engine, snapshot.existing_tracks)
    old = seed_prior_maintenance(engine, next(iter(final_tracks(plan)), None))
    before = dump_database(engine)
    calls = iter([CREATED, COMPLETED])

    class Clock:
        @staticmethod
        def now(zone):
            assert zone is UTC
            return next(calls)

    monkeypatch.setattr(database_update, "datetime", Clock)

    @event.listens_for(engine, "before_cursor_execute")
    def reject_track_write(conn, cursor, sql, params, context, many):
        assert not sql.startswith(
            ("UPDATE tracks", "INSERT INTO tracks", "DELETE FROM tracks")
        )

    assert not (plan.updates or plan.insertions or plan.problems)
    for time in (CREATED, COMPLETED):
        assert apply_reconciliation_plan(engine, plan) is plan.summary
        assert maintenance(engine) == time
        assert problems(engine) == ()
    after = dump_database(engine)
    assert after["tracks"] == before["tracks"]
    assert after["catalog_problem_tracks"] == after["catalog_problem_paths"] == []
    assert ("catalog_problems", old.problem_id) in after["sqlite_sequence"]


def test_mixed_success_has_complete_values_and_all_problem_types(engine, monkeypatch):
    initial = (
        observed("new info.mp3", title="before"),
        observed("provenance.mp3", title="unchanged metadata"),
        observed(
            "recovery.mp3",
            title="recovered",
            media=MediaStatus.INVALID,
            problems=(INVALID_MP3,),
        ),
        observed("missing.mp3", title="missing"),
        observed("invalid.mp3", title="damaged"),
        observed("old/É.mp3", title="moves"),
        observed("ambiguous.mp3", title="ambiguous"),
        observed("claimant.mp3", title="claimant"),
        observed("owner.mp3", title="owned"),
        observed("clean.mp3", title="unchanged"),
    )
    tracks = tuple(stored(item, track_id) for track_id, item in enumerate(initial, 31))
    observations = (
        observed(
            "new info.mp3", artist="另一位", title="after", duration=15.125, size=15000
        ),
        replace(initial[1], metadata_source=MetadataSource.ID3),
        observed("recovery.mp3", title="recovered"),
        replace(initial[4], media_status=MediaStatus.INVALID, problems=(INVALID_MP3,)),
        replace(initial[5], relative_path="new/É.mp3"),
        replace(initial[6], relative_path="option one.mp3"),
        replace(initial[6], relative_path="option two.mp3"),
        replace(initial[8], relative_path="claimant.mp3"),
        initial[8],
        initial[9],
        observed("admit.mp3", title="new"),
        observed("duplicate.mp3", title="new"),
        observed("unique.mp3", title="unique"),
        observed(
            "tags.mp3",
            title=None,
            metadata=MetadataStatus.NEEDS_REVIEW,
            problems=(MISSING_METADATA,),
        ),
    )
    plan = analyze_catalog(DiscoverySnapshot(tracks, observations))
    seed_tracks(engine, tracks)
    old = seed_prior_maintenance(engine, tracks[0].track_id)
    writes = []

    @event.listens_for(engine, "after_cursor_execute")
    def record_sql(conn, cursor, sql, params, context, many):
        writes.append(sql)

    class Clock:
        @staticmethod
        def now(zone):
            assert zone is UTC
            if any(
                sql.startswith("INSERT INTO catalog_problem_paths") for sql in writes
            ):
                return COMPLETED
            assert not any(sql.startswith("INSERT INTO tracks") for sql in writes)
            return CREATED

    monkeypatch.setattr(database_update, "datetime", Clock)
    assert apply_reconciliation_plan(engine, plan) is plan.summary
    assert maintenance(engine) == COMPLETED
    inserted = assert_applied(engine, plan)
    assert {track.created_at for track in inserted} == {CREATED}
    assert {track.relative_path for track in inserted} == {"admit.mp3", "unique.mp3"}
    catalog = {track.track_id: track for track in list_tracks(engine)}
    assert catalog[31] == stored(observations[0], 31)
    assert catalog[32].metadata_source is MetadataSource.ID3
    assert catalog[33].media_status is MediaStatus.VALID
    assert catalog[34].media_status is MediaStatus.MISSING
    assert catalog[35].problems == (INVALID_MP3,)
    assert catalog[36] == stored(observations[4], 36)
    assert catalog[37].relative_path == "ambiguous.mp3"
    assert catalog[38] == tracks[7]
    assert {item.problem_type for item in problems(engine)} == set(Kind)
    assert all(item.problem_id > old.problem_id for item in problems(engine))
    data = dump_database(engine)
    assert data["playlist_tracks"] == []
    assert all(row[0] != old.problem_id for row in data["catalog_problem_paths"])
    assert all(row[0] != old.problem_id for row in data["catalog_problem_tracks"])


@pytest.mark.parametrize(
    "moves",
    [
        (("a", "b"), ("b", "c")),
        (("a", "b"), ("b", "a")),
        (("a", "b"), ("b", "c"), ("c", "d"), ("d", "e")),
        (("a", "b"), ("b", "c"), ("c", "a")),
    ],
    ids=["transfer", "exchange", "chain", "cycle"],
)
def test_fingerprint_releases_are_selective_and_precede_final_acquisition(
    engine, moves
):
    snapshot = snapshot_for(
        *moves,
        ("keeper", "keeper"),
        (None, "from NULL"),
        (None, None),
        (None, None),
        ("release", None),
    )
    tracks = snapshot.existing_tracks
    observations = list(snapshot.observations)
    observations[len(moves)] = replace(
        observations[len(moves)], metadata_source=MetadataSource.ID3
    )
    observations.extend(
        [
            observed(tracks[-1].relative_path, title="release", duration=0.0004),
            recording("released identity.mp3", "release"),
        ]
    )
    seed_tracks(engine, tracks)
    plan = analyze_catalog(DiscoverySnapshot(tracks, tuple(observations)))
    events = []

    @event.listens_for(engine, "after_cursor_execute")
    def inspect_writes(conn, cursor, sql, params, context, many):
        if sql.startswith(
            ("UPDATE tracks", "INSERT INTO tracks", "DELETE FROM tracks")
        ):
            events.append(sql)
        if sql.startswith("UPDATE tracks SET fingerprint="):
            current = dict(
                cursor.connection.execute("SELECT track_id, fingerprint FROM tracks")
            )
            cleared = {
                track.track_id
                for track in tracks
                if track.fingerprint is not None and current[track.track_id] is None
            }
            assert cleared == {
                track.track_id for track in (*tracks[: len(moves)], tracks[-1])
            }

    apply_reconciliation_plan(engine, plan)
    assert [sql.split()[0] for sql in events] == ["UPDATE", "UPDATE", "INSERT"]
    assert events[0].startswith("UPDATE tracks SET fingerprint=")
    after = {track.track_id: track for track in list_tracks(engine)}
    assert [after[track.track_id].fingerprint for track in tracks[: len(moves)]] == [
        observation.fingerprint for observation in observations[: len(moves)]
    ]
    assert (
        after[tracks[len(moves)].track_id].fingerprint == tracks[len(moves)].fingerprint
    )
    assert after[tracks[len(moves) + 1].track_id].fingerprint is not None
    assert all(after[track.track_id].fingerprint is None for track in tracks[-3:])
    (admitted,) = assert_applied(engine, plan)
    assert admitted.fingerprint == tracks[-1].fingerprint
    with (
        pytest.raises(
            IntegrityError, match="UNIQUE constraint failed: tracks.fingerprint"
        ),
        engine.begin() as connection,
    ):
        connection.exec_driver_sql(
            "UPDATE tracks SET fingerprint = ? WHERE track_id = ?",
            (admitted.fingerprint, tracks[0].track_id),
        )


def mixed_snapshot():
    snapshot = snapshot_for(("a", "b"), ("b", "a"), ("move", None), ("same", "same"))
    return extend(
        snapshot,
        recording("moved/É.mp3", "move"),
        recording("admitted/É.mp3", "admit"),
        recording("duplicate.mp3", "admit"),
    )


def seed_unrelated(engine, track):
    direct = create_playlist_with_composition(
        engine, "Direct", track_ids=(track.track_id,)
    ).playlist
    create_playlist_with_composition(
        engine, "Composite", child_playlist_ids=(direct.playlist_id,)
    )
    save_remembered_playback_preferences(engine, GameSettings(10, 15))
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "UPDATE scoring_configuration SET artist_base_score = '78'"
        )
    history = history_snapshot()
    save_completed_game_history(
        engine,
        replace(
            history,
            deck_entries=(
                replace(
                    history.deck_entries[0],
                    track_id=track.track_id,
                    artist=track.artist,
                    title=track.title,
                ),
                *history.deck_entries[1:],
            ),
        ),
    )


def test_unrelated_intervening_writes_and_historical_snapshots_are_preserved(engine):
    snapshot = mixed_snapshot()
    seed_tracks(engine, snapshot.existing_tracks)
    plan = analyze_catalog(snapshot)
    seed_unrelated(engine, snapshot.existing_tracks[2])
    old = seed_prior_maintenance(engine, snapshot.existing_tracks[2].track_id)
    before = dump_database(engine)

    assert apply_reconciliation_plan(engine, plan) is plan.summary
    assert_applied(engine, plan)
    after = dump_database(engine)
    changed = {table for table in before if before[table] != after[table]}
    assert changed == {
        "tracks",
        "catalog_problems",
        "catalog_problem_tracks",
        "catalog_problem_paths",
        "catalog_maintenance_state",
        "sqlite_sequence",
    }
    assert all(
        before[table]
        for table in (
            "playlists",
            "playlist_tracks",
            "playlist_inclusions",
            "playback_preferences",
            "scoring_configuration",
            "completed_games",
            "completed_game_participants",
            "completed_game_playlists",
            "completed_game_songmaster_events",
            "completed_game_deck_entries",
        )
    )
    assert maintenance(engine) != BEFORE
    assert all(problem.problem_id > old.problem_id for problem in problems(engine))


def test_independent_conflicts_ambiguity_and_duplicate_are_persisted(engine):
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
                ("dispute1", "disputed"),
                ("dispute2", "disputed"),
                ("stale a", "a"),
                ("stale c", "c"),
                ("move", "e"),
                ("ambiguous1", "g"),
                ("ambiguous2", "g"),
                ("duplicate", "i"),
                ("stale h", "h"),
                ("released", "j"),
                ("unrelated", "unrelated"),
            ]
        ),
    )
    seed_tracks(engine, snapshot.existing_tracks)
    plan = analyze_catalog(snapshot)
    assert apply_reconciliation_plan(engine, plan) is plan.summary
    new = assert_applied(engine, plan)
    assert {row.relative_path for row in new} == {"released.mp3", "unrelated.mp3"}
    catalog = {track.track_id: track for track in list_tracks(engine)}
    a, b, c, d, e, f, g, h, i, _ = snapshot.existing_tracks
    assert all(catalog[t.track_id] == t for t in (a, b, c, d, f, h, i))
    assert catalog[e.track_id].relative_path == "move.mp3"
    assert catalog[g.track_id].media_status is MediaStatus.MISSING
    conflicts = [
        p for p in problems(engine) if p.problem_type is Kind.FINGERPRINT_CONFLICT
    ]
    assert [p.track_ids for p in conflicts] == [
        {a.track_id, b.track_id, c.track_id},
        {d.track_id, e.track_id},
        {f.track_id, g.track_id},
        {h.track_id, i.track_id},
    ]
    assert {
        entry["reason"] for entry in conflicts[0].resolution_data["blocked_admissions"]
    } == {
        "disputed_unowned",
        "stale_retained_owner",
    }
    assert {"dispute1.mp3", "dispute2.mp3", "stale a.mp3", "stale c.mp3"} <= conflicts[
        0
    ].relative_paths
    assert [
        p.track_ids
        for p in problems(engine)
        if p.problem_type is Kind.AMBIGUOUS_RELOCATION
    ] == [{g.track_id}]
    assert [
        p.track_ids
        for p in problems(engine)
        if p.problem_type is Kind.DUPLICATE_RECORDING
    ] == [{i.track_id}]


def test_new_duplicate_references_use_allocated_ids_and_exact_paths(
    engine, monkeypatch
):
    paths = ["Á/A.mp3", "Á/a.mp3", "A/A.mp3", "A\u0301/A.mp3"]
    snapshot = DiscoverySnapshot(
        (),
        tuple(
            item
            for index, path in enumerate(paths)
            for item in (
                recording(path, f"Élodie 夜 {index}"),
                recording(f"zz/{path}", f"Élodie 夜 {index}"),
            )
        ),
    )
    plan = analyze_catalog(snapshot)
    assert len(plan.problems) == len(plan.insertions) == len(paths)
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "INSERT INTO sqlite_sequence VALUES ('tracks', ?)", (2**60,)
        )
    original_json = [p.resolution_data_json for p in plan.problems]
    before = repr(plan)

    def forbidden(*args, **kwargs):
        pytest.fail("Database Update used a Discovery, Analysis, or physical file API")

    monkeypatch.setattr(
        "who_sings_that.catalog.reconciliation_discovery.discover_catalog", forbidden
    )
    monkeypatch.setattr(
        "who_sings_that.catalog.reconciliation_analysis.analyze_catalog", forbidden
    )
    monkeypatch.setattr(Path, "open", forbidden)
    assert tuple(inspect.signature(apply_reconciliation_plan).parameters) == (
        "engine",
        "plan",
    )
    assert maintenance(engine) is None
    assert apply_reconciliation_plan(engine, plan) is plan.summary
    assert maintenance(engine) is not None
    inserted = assert_applied(engine, plan)
    assert {track.relative_path for track in inserted} == set(paths)
    assert [track.track_id for track in inserted] == list(
        range(2**60 + 1, 2**60 + 1 + len(paths))
    )
    assert all(
        type(p.resolution_data["retained"]["track_id"]) is int for p in problems(engine)
    )
    assert [p.resolution_data_json for p in plan.problems] == original_json
    assert all("track_id" not in p.resolution_data["retained"] for p in plan.problems)
    assert repr(plan) == before


@pytest.mark.parametrize(
    "mutation",
    [
        "DELETE FROM tracks WHERE track_id = :id",
        "UPDATE tracks SET track_id = track_id + 100 WHERE track_id = :id",
        "UPDATE tracks SET artist = 'changed' WHERE track_id = :id",
        "UPDATE tracks SET title = 'changed' WHERE track_id = :id",
        "UPDATE tracks SET relative_path = upper(relative_path) WHERE track_id = :id",
        "UPDATE tracks SET duration_seconds = 48.75 WHERE track_id = :id",
        "UPDATE tracks SET file_size_bytes = 7 WHERE track_id = :id",
        "UPDATE tracks SET fingerprint = NULL WHERE track_id = :id",
        "UPDATE tracks SET metadata_source = 'id3' WHERE track_id = :id",
        "UPDATE tracks SET metadata_status = 'needs_review' WHERE track_id = :id",
        "UPDATE tracks SET media_status = 'unreadable' WHERE track_id = :id",
        "UPDATE tracks SET problems = :diagnostics WHERE track_id = :id",
        "UPDATE tracks SET created_at = '2020-01-01T00:00:00Z' WHERE track_id = :id",
        None,
    ],
    ids=[
        "deleted",
        "identity",
        "artist",
        "title",
        "path",
        "duration",
        "size",
        "fingerprint",
        "source",
        "metadata-status",
        "media-status",
        "diagnostics",
        "creation",
        "added",
    ],
)
def test_any_intervening_catalog_field_change_is_stale(engine, mutation, monkeypatch):
    snapshot = mixed_snapshot()
    seed_tracks(engine, snapshot.existing_tracks)
    plan = analyze_catalog(snapshot)
    seed_prior_maintenance(engine, snapshot.existing_tracks[0].track_id)
    unchanged = snapshot.existing_tracks[-1]
    assert unchanged.track_id not in {track.track_id for track in plan.updates}
    if mutation is None:
        seed_tracks(engine, (stored(observed("intervening.mp3"), 100),))
    else:
        with closing(sqlite3.connect(engine.url.database)) as writer, writer:
            writer.execute(
                mutation,
                {
                    "id": unchanged.track_id,
                    "diagnostics": json.dumps(
                        [
                            {
                                "code": INVALID_MP3.code.value,
                                "message": INVALID_MP3.message,
                            }
                        ]
                    ),
                },
            )
    before = dump_database(engine)
    statements = []

    @event.listens_for(engine, "before_cursor_execute")
    def capture(conn, cursor, sql, params, context, many):
        statements.append(sql)

    def unexpected_analysis(*args, **kwargs):
        pytest.fail("stale plan was reanalyzed")

    monkeypatch.setattr(
        "who_sings_that.catalog.reconciliation_analysis.analyze_catalog",
        unexpected_analysis,
    )
    with pytest.raises(StaleReconciliationPlanError, match="original catalog"):
        apply_reconciliation_plan(engine, plan)
    assert len(statements) == 2
    assert statements[0] == "BEGIN IMMEDIATE"
    assert statements[1].startswith("SELECT tracks.")
    assert dump_database(engine) == before


def test_incidental_read_order_does_not_affect_preconditions(engine, monkeypatch):
    snapshot = mixed_snapshot()
    seed_tracks(engine, snapshot.existing_tracks)
    plan = analyze_catalog(snapshot)
    read = database_update.read_stored_tracks
    monkeypatch.setattr(
        database_update,
        "read_stored_tracks",
        lambda session: tuple(reversed(read(session))),
    )
    assert apply_reconciliation_plan(engine, plan) is plan.summary
    assert_applied(engine, plan)


@pytest.fixture
def seeded_plan(engine):
    snapshot = mixed_snapshot()
    seed_tracks(engine, snapshot.existing_tracks)
    seed_prior_maintenance(engine, snapshot.existing_tracks[0].track_id)
    seed_unrelated(engine, snapshot.existing_tracks[2])
    return analyze_catalog(snapshot)


@pytest.mark.parametrize(
    "sql_prefix",
    [
        "SELECT tracks.",
        "UPDATE tracks SET fingerprint=",
        "UPDATE tracks SET relative_path=",
        "INSERT INTO tracks",
        "DELETE FROM catalog_problems",
        "INSERT INTO catalog_problems",
        "INSERT INTO catalog_problem_tracks",
        "INSERT INTO catalog_problem_paths",
        "UPDATE catalog_maintenance_state",
    ],
    ids=[
        "read",
        "released",
        "updated",
        "inserted",
        "deleted-old-problems",
        "inserted-problems",
        "inserted-track-associations",
        "inserted-path-associations",
        "timestamp-written",
    ],
)
def test_failure_after_real_statement_restores_entire_database(
    engine, seeded_plan, sql_prefix
):
    before = dump_database(engine)
    calls = []

    def fail_after_statement(conn, cursor, sql, params, context, many):
        if sql.startswith(sql_prefix):
            assert cursor.connection.in_transaction
            calls.append(sql)
            raise InjectedFailure(sql_prefix)

    event.listen(engine, "after_cursor_execute", fail_after_statement)
    try:
        with pytest.raises(InjectedFailure):
            apply_reconciliation_plan(engine, seeded_plan)
    finally:
        event.remove(engine, "after_cursor_execute", fail_after_statement)
    assert len(calls) == 1
    assert dump_database(engine) == before
    assert_usable(engine, seeded_plan)


@pytest.mark.parametrize(
    "wrong_reference", ["relational", "structured", "missing-structured"]
)
def test_unresolved_insertion_reference_rolls_back(
    engine, seeded_plan, wrong_reference
):
    (problem,) = seeded_plan.problems
    facts = problem.resolution_data
    if wrong_reference == "relational":
        problem = replace(
            problem, insertion_paths=(problem.insertion_paths[0].upper(),)
        )
    elif wrong_reference == "structured":
        facts["retained"]["insertion_path"] = "ADMITTED/É.MP3"
    else:
        del facts["retained"]["insertion_path"]
    problem = replace(problem, resolution_data_json=json.dumps(facts))
    invalid = replace(seeded_plan, problems=(problem,))
    before = dump_database(engine)
    with pytest.raises(ValueError, match="insertion (path|reference)"):
        apply_reconciliation_plan(engine, invalid)
    assert dump_database(engine) == before
    assert_usable(engine, seeded_plan)


@pytest.mark.parametrize("kind", ["relative_path", "fingerprint", "foreign_key"])
def test_constraint_failure_escapes_with_sqlite_cause(engine, seeded_plan, kind):
    (admission,) = seeded_plan.insertions
    (problem,) = seeded_plan.problems
    unchanged = seeded_plan.original_tracks[-1]
    if kind == "foreign_key":
        invalid = replace(seeded_plan, problems=(replace(problem, track_ids=(1,)),))
        match = "FOREIGN KEY constraint failed"
    else:
        invalid = replace(
            seeded_plan,
            insertions=(replace(admission, **{kind: getattr(unchanged, kind)}),),
        )
        match = f"UNIQUE constraint failed: tracks.{kind}"
    before = dump_database(engine)
    with pytest.raises(IntegrityError, match=match) as error:
        apply_reconciliation_plan(engine, invalid)
    assert isinstance(error.value.orig, sqlite3.IntegrityError)
    assert dump_database(engine) == before
    assert_usable(engine, seeded_plan)


def test_failure_preserves_initial_null_timestamp(engine, monkeypatch):
    plan = analyze_catalog(DiscoverySnapshot((), (recording("new.mp3", "new"),)))
    persist = database_update.set_last_successful_reconciliation_at

    def write_then_fail(session, stamp):
        persist(session, stamp)
        raise InjectedFailure("timestamp")

    with monkeypatch.context() as patch:
        patch.setattr(
            database_update, "set_last_successful_reconciliation_at", write_then_fail
        )
        with pytest.raises(InjectedFailure):
            apply_reconciliation_plan(engine, plan)
    assert maintenance(engine) is None
    assert list_tracks(engine) == ()
    assert apply_reconciliation_plan(engine, plan) is plan.summary
    assert maintenance(engine) is not None


@pytest.mark.parametrize("journal_mode", ["delete", "wal"])
@pytest.mark.parametrize("fail_after_release", [False, True])
def test_writer_exclusion_and_reader_isolation(
    engine, seeded_plan, journal_mode, fail_after_release
):
    with engine.connect() as connection:
        assert (
            connection.exec_driver_sql(
                f"PRAGMA journal_mode = {journal_mode}"
            ).scalar_one()
            == journal_mode
        )
    before = dump_database(engine)
    visits = []
    dbapi_connections = set()

    @event.listens_for(engine, "after_cursor_execute")
    def during_write(conn, cursor, sql, params, context, many):
        dbapi_connections.add(id(cursor.connection))
        assert cursor.connection.in_transaction
        visits.append(sql)
        if sql.startswith("UPDATE tracks SET fingerprint="):
            with closing(sqlite3.connect(engine.url.database, timeout=0)) as observer:
                old = {
                    track.track_id: track.fingerprint
                    for track in seeded_plan.original_tracks
                }
                assert (
                    dict(observer.execute("SELECT track_id, fingerprint FROM tracks"))
                    == old
                )
                own = dict(
                    cursor.connection.execute(
                        "SELECT track_id, fingerprint FROM tracks"
                    )
                )
                assert (
                    own != old and own[seeded_plan.original_tracks[0].track_id] is None
                )
                with pytest.raises(
                    sqlite3.OperationalError, match="database is locked"
                ):
                    observer.execute(
                        "UPDATE tracks SET title = 'Intervening writer' WHERE track_id = ?",
                        (seeded_plan.original_tracks[0].track_id,),
                    )
            if fail_after_release:
                raise InjectedFailure("while fingerprints are released")

    commits = []

    @event.listens_for(engine, "commit")
    def record_commit(conn):
        assert conn.connection.driver_connection.in_transaction
        commits.append(conn)

    try:
        if fail_after_release:
            with pytest.raises(InjectedFailure, match="fingerprints are released"):
                apply_reconciliation_plan(engine, seeded_plan)
        else:
            assert apply_reconciliation_plan(engine, seeded_plan) is seeded_plan.summary
    finally:
        event.remove(engine, "after_cursor_execute", during_write)
        event.remove(engine, "commit", record_commit)
    assert visits[0] == "BEGIN IMMEDIATE"
    assert visits[1].startswith("SELECT tracks.")
    assert len(dbapi_connections) == 1
    assert len(commits) == (0 if fail_after_release else 1)
    assert engine.pool.checkedout() == 0
    if fail_after_release:
        assert dump_database(engine) == before
    else:
        assert dump_database(engine) != before
        assert_applied(engine, seeded_plan)


def test_write_lock_acquisition_failure_never_reads_or_retries(engine, seeded_plan):
    before = dump_database(engine)
    visits = []

    def before_statement(conn, cursor, sql, params, context, many):
        visits.append(sql)

    with engine.connect() as connection:
        connection.exec_driver_sql("PRAGMA busy_timeout = 0")
    with closing(sqlite3.connect(engine.url.database, timeout=0)) as writer:
        writer.execute("BEGIN IMMEDIATE")
        event.listen(engine, "before_cursor_execute", before_statement)
        try:
            with pytest.raises(OperationalError, match="database is locked") as error:
                apply_reconciliation_plan(engine, seeded_plan)
            assert error.value.statement == "BEGIN IMMEDIATE"
        finally:
            event.remove(engine, "before_cursor_execute", before_statement)
    assert visits == ["BEGIN IMMEDIATE"]
    assert engine.pool.checkedout() == 0
    assert dump_database(engine) == before
    assert_usable(engine, seeded_plan)


def test_sqlite_commit_busy_rolls_back_writes_before_releasing_connection(
    engine, seeded_plan, monkeypatch
):
    before = dump_database(engine)
    with engine.connect() as connection:
        assert (
            connection.exec_driver_sql("PRAGMA journal_mode = DELETE").scalar_one()
            == "delete"
        )
        connection.exec_driver_sql("PRAGMA busy_timeout = 0")

    commit = engine.dialect.do_commit
    attempts = []
    checkins = []

    def inspect_real_commit(connection):
        assert connection.in_transaction
        staged = connection.execute(
            "SELECT last_successful_reconciliation_at FROM catalog_maintenance_state"
        ).fetchone()[0]
        assert staged != BEFORE.isoformat().replace("+00:00", "Z")
        attempts.append(staged)
        try:
            commit(connection)
        except sqlite3.OperationalError as error:
            assert error.sqlite_errorcode == sqlite3.SQLITE_BUSY
            assert connection.in_transaction
            raise

    @event.listens_for(engine, "checkin")
    def observe_checkin(dbapi_connection, record):
        checkins.append(dbapi_connection.in_transaction)

    with (
        closing(sqlite3.connect(engine.url.database, timeout=0)) as reader,
        monkeypatch.context() as patch,
    ):
        reader.execute("BEGIN")
        original = reader.execute("SELECT * FROM tracks ORDER BY track_id").fetchall()
        patch.setattr(engine.dialect, "do_commit", inspect_real_commit)
        with pytest.raises(OperationalError, match="database is locked") as error:
            apply_reconciliation_plan(engine, seeded_plan)
        assert error.value.orig.sqlite_errorcode == sqlite3.SQLITE_BUSY
        assert (
            reader.execute("SELECT * FROM tracks ORDER BY track_id").fetchall()
            == original
        )
    assert len(attempts) == 1
    assert checkins == [False]
    assert engine.pool.checkedout() == 0
    assert dump_database(engine) == before
    assert_usable(engine, seeded_plan)


def test_secondary_rollback_error_preserves_primary_error_and_discards_connection(
    engine, seeded_plan
):
    before = dump_database(engine)
    original = InjectedFailure("write failed after update")
    invalidations = []

    def fail_after_write(conn, cursor, sql, params, context, many):
        if sql.startswith("UPDATE catalog_maintenance_state"):
            raise original

    def fail_rollback(conn):
        raise InjectedFailure("secondary rollback error")

    @event.listens_for(engine, "invalidate")
    def note_invalidation(connection, record, error):
        invalidations.append(connection.in_transaction)

    event.listen(engine, "after_cursor_execute", fail_after_write)
    event.listen(engine, "rollback", fail_rollback)
    try:
        with pytest.raises(InjectedFailure) as failure:
            apply_reconciliation_plan(engine, seeded_plan)
    finally:
        event.remove(engine, "after_cursor_execute", fail_after_write)
        event.remove(engine, "rollback", fail_rollback)
    assert failure.value is original
    assert "secondary rollback error" in failure.value.__notes__[0]
    assert invalidations == [True]
    assert engine.pool.checkedout() == 0
    assert dump_database(engine) == before
    assert_usable(engine, seeded_plan)


def test_relocation_preserves_original_creation_timestamp_storage(engine):
    original = recording("Old.mp3", "move")
    track = stored(original)
    seed_tracks(engine, (track,))
    alternate_encoding = track.created_at.isoformat()
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "UPDATE tracks SET created_at = ? WHERE track_id = ?",
            (alternate_encoding, track.track_id),
        )
    plan = analyze_catalog(
        DiscoverySnapshot((track,), (replace(original, relative_path="New/É.mp3"),))
    )
    assert plan.summary.relocated == 1
    apply_reconciliation_plan(engine, plan)
    with engine.connect() as connection:
        assert connection.exec_driver_sql(
            "SELECT track_id, relative_path, created_at FROM tracks"
        ).one() == (track.track_id, "New/É.mp3", alternate_encoding)
