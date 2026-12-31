"""Read-only problem snapshots and details through the administrative router."""

from datetime import UTC, datetime
from pathlib import Path

import pytest
from admin_fixture import create_app
from fastapi.testclient import TestClient
from sqlalchemy import event
from sqlalchemy.orm import Session
from test_admin_api import error, read
from test_catalog_metadata import write_test_mp3

from tools.prepare_catalog_problems_acceptance import stage
from who_sings_that.catalog.reconciliation import (
    ReconciliationCancelled,
    reconcile_catalog,
)
from who_sings_that.catalog.reconciliation_discovery import DiscoveryError
from who_sings_that.database.catalog_problems import (
    NewCatalogProblem,
    replace_problems,
    set_last_successful_reconciliation_at,
)
from who_sings_that.database.initialize import initialize_database
from who_sings_that.database.types import CatalogProblemType as Kind
from who_sings_that.web import ServerSettings

PROBLEMS = "/api/admin/catalog-problems"
WIDE_ID = 9007199254740993
MISSING = "Archive/Zoë - Missing Track 2.mp3"


@pytest.fixture
def library(tmp_path):
    music = tmp_path / "music"
    music.mkdir()
    initialize_database(tmp_path / "isolated.sqlite3")
    app = create_app(
        ServerSettings(database_path=tmp_path / "isolated.sqlite3", music_root=music)
    )
    with TestClient(app) as client:
        yield client, app.state.database_engine, music


def synthetic_song(path: Path, _frequency: int):
    write_test_mp3(path)


def test_catalog_problem_snapshot_and_obsolete_identity(library):
    client, engine, music = library
    assert read(client.get(PROBLEMS)) == {
        "last_successful_reconciliation_at": None,
        "total": 0,
        "problems": [],
    }
    broken = music / "A - Broken.mp3"
    broken.write_bytes(b"invalid")
    reconcile_catalog(engine, music)
    snapshot = read(client.get(PROBLEMS))
    (problem,) = snapshot["problems"]
    assert snapshot["last_successful_reconciliation_at"].endswith("Z")
    assert snapshot["total"] == 1
    assert read(client.get(f"{PROBLEMS}/{problem['problem_id']}"))["facts"][
        "observation"
    ]
    broken.unlink()
    # Browse the old commit even after physical changes, cancellation, or a
    # fatal discovery failure. No details route checks whether the file exists.
    with pytest.raises(ReconciliationCancelled):
        reconcile_catalog(engine, music, is_cancelled=lambda _: True)
    with pytest.raises(DiscoveryError):
        reconcile_catalog(engine, music / "absent")
    assert read(client.get(PROBLEMS)) == snapshot
    reconcile_catalog(engine, music)
    finished = read(client.get(PROBLEMS))
    assert finished["total"] == 0
    assert (
        finished["last_successful_reconciliation_at"]
        != snapshot["last_successful_reconciliation_at"]
    )
    error(
        client.get(f"{PROBLEMS}/{problem['problem_id']}"),
        404,
        "catalog_problem_not_found",
    )
    assert client.post(PROBLEMS).status_code == 405


def test_problem_presentation_contract_for_real_reconciliation(library):
    client, engine, music = library
    with engine.begin() as connection:
        for name in ("tracks", "catalog_problems"):
            connection.exec_driver_sql(
                "DELETE FROM sqlite_sequence WHERE name = ?", (name,)
            )
            connection.exec_driver_sql(
                "INSERT INTO sqlite_sequence VALUES (?, ?)", (name, WIDE_ID)
            )
    stage(engine, music, synthetic_song)
    committed = reconcile_catalog(engine, music)

    # The read-only routes must succeed with an inaccessible music root.
    music.rename(music.with_name("unavailable"))
    listing = read(client.get(PROBLEMS))
    assert listing["total"] == committed.summary.outstanding_problems == 10
    assert {item["problem_type"] for item in listing["problems"]} == {
        kind.value for kind in Kind
    }
    details = {}
    for item in listing["problems"]:
        identity = item["problem_id"]
        assert isinstance(identity, str) and int(identity) > WIDE_ID
        result = read(client.get(f"{PROBLEMS}/{identity}"))
        assert all(result[key] == value for key, value in item.items())
        assert all(
            isinstance(track_id, str) and int(track_id) > WIDE_ID
            for track_id in result["track_ids"]
        )
        details.setdefault(item["problem_type"], []).append(result)

    (missing,) = details[Kind.MISSING_RECORDING]
    assert (missing["artist"], missing["relative_path"], missing["resolution"]) == (
        "Zoë",
        MISSING,
        "External",
    )
    assert len(missing["facts"]["original"]["fingerprint"]) == 16
    assert missing["facts"]["original"]["track_id"] == missing["track_ids"][0]
    assert missing["facts"]["exact_observation"] is None

    (ambiguous,) = details[Kind.AMBIGUOUS_RELOCATION]
    assert ambiguous["resolution"] == "Assisted"
    assert {
        row["relative_path"] for row in ambiguous["facts"]["relocation_candidates"]
    } == {
        "Archive/Candidate 2/Björk - Candidate.mp3",
        "Archive/Candidate 10/Björk - Candidate.mp3",
    }
    assert {
        row["facts"]["retained"]["healthy_physical_match"]
        for row in details[Kind.DUPLICATE_RECORDING]
    } == {True, False}
    verified = next(
        row
        for row in details[Kind.DUPLICATE_RECORDING]
        if row["facts"]["retained"]["healthy_physical_match"]
    )
    assert len(verified["relative_paths"]) == 3
    assert all(
        row["fingerprint"] == verified["facts"]["fingerprint"]
        for row in verified["facts"]["redundant_observations"]
    )

    conflicts = {row["resolution"]: row for row in details[Kind.FINGERPRINT_CONFLICT]}
    assert len(conflicts["Assisted"]["track_ids"]) == 2
    external = conflicts["External"]
    assert len(external["track_ids"]) == 3
    assert [event["kind"] for event in external["facts"]["conflicts"]] == [
        "continuing_owner",
        "restored_owner",
    ]
    assert (
        external["facts"]["blocked_admissions"][0]["reason"] == "stale_retained_owner"
    )
    for claim in external["facts"]["conflicts"]:
        assert claim["owner_track_id"] in external["track_ids"]
        assert set(claim["claimant_track_ids"]) <= set(external["track_ids"])

    for row in details[Kind.INVALID_MEDIA]:
        observation = (
            row["facts"].get("observation") or row["facts"]["exact_observation"]
        )
        assert any(fact["code"] == "invalid_mp3" for fact in observation["diagnostics"])
    for row in details[Kind.INVALID_METADATA]:
        observed = row["facts"]["observation"]
        assert observed["title"] is None
        if row["relative_path"].endswith("10.mp3"):
            assert observed["artist"] == "Only Artist"
            assert observed["metadata_source"] == "id3"
        else:
            assert observed["artist"] is None
            assert observed["metadata_source"] == "unavailable"
    for kind in (Kind.DUPLICATE_RECORDING, Kind.INVALID_MEDIA, Kind.INVALID_METADATA):
        assert all(row["resolution"] == "External" for row in details[kind])


def test_incomplete_conflict_has_external_guidance(library):
    client, engine, _ = library
    with Session(engine) as session, session.begin():
        missing_facts, marker_only = replace_problems(
            session,
            [
                NewCatalogProblem(Kind.FINGERPRINT_CONFLICT, "Diagnostic only"),
                NewCatalogProblem(
                    Kind.FINGERPRINT_CONFLICT,
                    "Incomplete eligibility facts",
                    resolution_data={"assistance_candidate": True},
                ),
            ],
        )
    for problem in (missing_facts, marker_only):
        detail = read(client.get(f"{PROBLEMS}/{problem.problem_id}"))
        assert detail["resolution"] == "External"
        assert detail["track_ids"] == detail["relative_paths"] == []
        assert detail["artist"] is detail["relative_path"] is None


def test_timestamp_and_collection_share_read_snapshot(library):
    client, engine, _ = library
    previous = datetime(2026, 1, 1, tzinfo=UTC)
    following = datetime(2026, 1, 2, tzinfo=UTC)
    with engine.connect() as connection:
        connection.exec_driver_sql("PRAGMA journal_mode = WAL")
    with Session(engine) as session, session.begin():
        replace_problems(
            session, [NewCatalogProblem(Kind.INVALID_MEDIA, "Prior result")]
        )
        set_last_successful_reconciliation_at(session, previous)

    def publish_before_timestamp_read(connection, cursor, statement, *args):
        if "SELECT catalog_maintenance_state." not in statement:
            return
        with Session(engine) as writer, writer.begin():
            replace_problems(writer, [])
            set_last_successful_reconciliation_at(writer, following)

    event.listen(engine, "before_cursor_execute", publish_before_timestamp_read)
    try:
        snapshot = read(client.get(PROBLEMS))
    finally:
        event.remove(engine, "before_cursor_execute", publish_before_timestamp_read)
    assert snapshot["total"] == 1
    assert snapshot["last_successful_reconciliation_at"] == "2026-01-01T00:00:00Z"
    latest = read(client.get(PROBLEMS))
    assert latest["total"] == 0
    assert latest["last_successful_reconciliation_at"] == "2026-01-02T00:00:00Z"
