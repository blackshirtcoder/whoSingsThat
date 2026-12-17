from dataclasses import replace
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path

import pytest
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from who_sings_that.catalog import (
    MediaStatus,
    MetadataSource,
    MetadataStatus,
    TrackMetadata,
)
from who_sings_that.database import (
    create_sqlite_engine,
    import_tracks,
)
from who_sings_that.database.catalog_problems import (
    CatalogMaintenanceState,
    CatalogProblemType,
    NewCatalogProblem,
    add_problem,
    delete_problems,
    find_problems_by_track,
    get_maintenance_state,
    get_problem,
    list_problems,
    replace_problems,
    set_last_successful_reconciliation_at,
)
from who_sings_that.database.initialize import initialize_database
from who_sings_that.database.models import TrackRow


def recording(
    path: str, *, artist: str = "Eagles", title: str = "Hotel California"
) -> TrackMetadata:
    return TrackMetadata(
        relative_path=Path(path),
        artist=artist,
        title=title,
        duration_seconds=390.127,
        file_size_bytes=15_600_000,
        metadata_source=MetadataSource.ID3,
        metadata_status=MetadataStatus.COMPLETE,
        media_status=MediaStatus.VALID,
    )


WIDE_TRACK_ID = 2**53 + 11
FIRST_COMPLETION = datetime(2026, 12, 13, 23, 4, 5, 123456, tzinfo=UTC)
NEXT_COMPLETION = FIRST_COMPLETION + timedelta(days=1)
PROBLEM = NewCatalogProblem(CatalogProblemType.INVALID_MEDIA, "Média illisible 🎵")
INSERT_PROBLEM = """
    INSERT INTO catalog_problems (problem_type, diagnostic_message, resolution_data_json)
    VALUES (?, ?, ?)
"""


@pytest.fixture
def engine(tmp_path):
    path = tmp_path / "problems.sqlite3"
    initialize_database(path)
    engine = create_sqlite_engine(path)
    try:
        yield engine
    finally:
        engine.dispose()


@pytest.fixture
def tracks(engine):
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "INSERT INTO sqlite_sequence VALUES ('tracks', ?)", (WIDE_TRACK_ID - 1,)
        )
    return import_tracks(
        engine,
        [recording("song.mp3"), recording("second.mp3", title="Other")],
    )


@pytest.mark.parametrize("kind", list(CatalogProblemType))
def test_schema_accepts_all_problem_types(engine, kind):
    with engine.begin() as connection:
        problem_id = connection.exec_driver_sql(
            INSERT_PROBLEM, (kind.value, "diagnostic", None)
        ).lastrowid
    with Session(engine) as session:
        assert get_problem(session, problem_id).problem_type is kind


@pytest.mark.parametrize(
    ("kind", "message"),
    [
        ("unknown", "diagnostic"),
        (None, "diagnostic"),
        ("invalid_media", None),
        ("invalid_media", ""),
        ("invalid_media", b"diagnostic"),
        ("invalid_media", "hidden\0text"),
    ],
)
def test_schema_rejects_invalid_required_problem_fields(engine, kind, message):
    with pytest.raises(IntegrityError), engine.begin() as connection:
        connection.exec_driver_sql(INSERT_PROBLEM, (kind, message, None))


@pytest.mark.parametrize(
    "data", [None, "{}", '{"nested":[{"text":"café"},null,true,2]}']
)
def test_schema_accepts_sql_null_and_json_objects(engine, data):
    with engine.begin() as connection:
        connection.exec_driver_sql(
            INSERT_PROBLEM, ("invalid_media", "diagnostic", data)
        )
        assert (
            connection.exec_driver_sql(
                "SELECT resolution_data_json FROM catalog_problems"
            ).scalar_one()
            == data
        )


@pytest.mark.parametrize(
    "data",
    [
        "",
        "{",
        "{unquoted:1}",
        "[]",
        "true",
        '"text"',
        "123",
        "null",
        123,
        b'{"value":1}',
        '{"value":1}\0junk',
        '{"nested":[NaN]}',
        '{"nested":[Infinity]}',
        '{"nested":[-Infinity]}',
    ],
)
def test_schema_rejects_invalid_json_or_storage(engine, data):
    with (
        pytest.raises(IntegrityError, match="ck_catalog_problems_resolution_data_json"),
        engine.begin() as connection,
    ):
        connection.exec_driver_sql(
            INSERT_PROBLEM, ("invalid_media", "diagnostic", data)
        )


@pytest.mark.parametrize("relative_path", [None, "", b"music.mp3", "music\0.mp3"])
def test_schema_rejects_invalid_required_path(engine, relative_path):
    with pytest.raises(IntegrityError), engine.begin() as connection:
        problem_id = connection.exec_driver_sql(
            INSERT_PROBLEM, ("invalid_media", "diagnostic", None)
        ).lastrowid
        connection.exec_driver_sql(
            "INSERT INTO catalog_problem_paths VALUES (?, ?)",
            (problem_id, relative_path),
        )


@pytest.mark.parametrize("identity", [0, 2, "unrecognized", 1])
def test_schema_rejects_another_maintenance_row(engine, identity):
    with pytest.raises(IntegrityError), engine.begin() as connection:
        connection.exec_driver_sql(
            "INSERT INTO catalog_maintenance_state (id) VALUES (?)", (identity,)
        )


def test_foreign_keys_uniqueness_and_structural_cascades(engine, tracks):
    first, second = tracks
    draft = replace(
        PROBLEM,
        track_ids=frozenset({first.track_id, second.track_id}),
        relative_paths=frozenset({"only/on/disk.mp3"}),
    )
    with Session(engine) as session, session.begin():
        saved = add_problem(session, draft)

    with engine.begin() as connection:
        for table, params in [
            ("catalog_problem_tracks", (saved.problem_id, first.track_id)),
            ("catalog_problem_tracks", (saved.problem_id, first.track_id - 1)),
            ("catalog_problem_tracks", (saved.problem_id + 1, first.track_id)),
            ("catalog_problem_paths", (saved.problem_id, "only/on/disk.mp3")),
            ("catalog_problem_paths", (saved.problem_id + 1, "other.mp3")),
        ]:
            with pytest.raises(IntegrityError):
                connection.exec_driver_sql(f"INSERT INTO {table} VALUES (?, ?)", params)

        connection.exec_driver_sql(
            "DELETE FROM tracks WHERE track_id = ?", (first.track_id,)
        )
        assert connection.exec_driver_sql("PRAGMA foreign_key_check").all() == []

    with Session(engine) as session:
        # The raw track cascade preserves the problem and its diagnostic.
        assert list_problems(session) == (
            replace(saved, track_ids=frozenset({second.track_id})),
        )

    with engine.begin() as connection:
        connection.exec_driver_sql(
            "DELETE FROM catalog_problems WHERE problem_id = ?", (saved.problem_id,)
        )
        for table in ("catalog_problem_tracks", "catalog_problem_paths"):
            assert connection.exec_driver_sql(f"SELECT * FROM {table}").all() == []
        new_id = connection.exec_driver_sql(
            INSERT_PROBLEM, ("invalid_metadata", "next problem", None)
        ).lastrowid
        assert new_id > saved.problem_id


def test_reads_return_complete_detached_problems_in_identity_order(engine, tracks):
    first, second = tracks
    data = {
        "z": [{"file": "音楽/Été.mp3", "track": second.track_id}, None, True, 1.25],
        "a": {"notes": ["診断", {}]},
    }
    assert first.track_id == WIDE_TRACK_ID
    with Session(engine) as session, session.begin():
        assert list_problems(session) == ()
        assert get_problem(session, 1) is None
        assert find_problems_by_track(session, first.track_id) == ()
        independent = add_problem(session, PROBLEM)
        one_path = add_problem(
            session, replace(PROBLEM, relative_paths=frozenset({"z.mp3"}))
        )
        one_track = add_problem(
            session, replace(PROBLEM, track_ids=frozenset({second.track_id}))
        )
        associated = add_problem(
            session,
            NewCatalogProblem(
                CatalogProblemType.AMBIGUOUS_RELOCATION,
                "候補が複数あります",
                frozenset({second.track_id, first.track_id}),
                frozenset({Path("./音楽/Été.mp3"), "A.mp3", "音楽/Été.mp3"}),
                data,
            ),
        )
        assert independent.track_ids == independent.relative_paths == frozenset()
        assert independent.resolution_data is None
        assert associated.relative_paths == frozenset({"A.mp3", "音楽/Été.mp3"})
        assert associated.track_ids == frozenset({first.track_id, second.track_id})
        assert associated.resolution_data == data
        assert associated.resolution_data is not data
        assert associated.problem_type is CatalogProblemType.AMBIGUOUS_RELOCATION

    with Session(engine) as session:
        assert list_problems(session) == (independent, one_path, one_track, associated)
        assert get_problem(session, associated.problem_id) == associated
        assert find_problems_by_track(session, second.track_id) == (
            one_track,
            associated,
        )
        assert find_problems_by_track(session, first.track_id) == (associated,)
        assert find_problems_by_track(session, first.track_id - 1) == ()
        raw = (
            session.connection()
            .exec_driver_sql(
                "SELECT resolution_data_json FROM catalog_problems WHERE problem_id = ?",
                (associated.problem_id,),
            )
            .scalar_one()
        )
        assert raw.startswith('{"a":{')
        assert '": ' not in raw


@pytest.mark.parametrize(
    ("changes", "error", "message"),
    [
        ({"problem_type": "invalid_media"}, TypeError, "problem_type"),
        ({"diagnostic_message": ""}, ValueError, "diagnostic_message"),
        ({"relative_paths": frozenset({""})}, ValueError, "relative_path"),
        (
            {"relative_paths": frozenset({"/etc/music.mp3"})},
            ValueError,
            "relative_path",
        ),
        (
            {"relative_paths": frozenset({"music/../song.mp3"})},
            ValueError,
            "relative_path",
        ),
        ({"relative_paths": frozenset({"music\0.mp3"})}, ValueError, "relative paths"),
        ({"track_ids": frozenset({True})}, ValueError, "track_ids"),
        ({"track_ids": frozenset({2**63})}, ValueError, "track_ids"),
        ({"resolution_data": []}, TypeError, "JSON object"),
        ({"resolution_data": {"x": [float("nan")]}}, ValueError, "valid JSON"),
        ({"resolution_data": {"x": float("inf")}}, ValueError, "valid JSON"),
        ({"resolution_data": {"x": float("-inf")}}, ValueError, "valid JSON"),
        ({"resolution_data": {"nested": {1: "key"}}}, ValueError, "valid JSON"),
        ({"resolution_data": {"x": object()}}, ValueError, "valid JSON"),
    ],
)
def test_persistence_validates_common_problem_structure(
    engine, changes, error, message
):
    with Session(engine) as session, session.begin():
        with pytest.raises(error, match=message):
            add_problem(session, replace(PROBLEM, **changes))
        assert list_problems(session) == ()


def test_replacement_allocates_new_ids_and_ordinary_mutations_preserve_timestamp(
    engine,
):
    with Session(engine) as session, session.begin():
        assert get_maintenance_state(session) == CatalogMaintenanceState(None)
        set_last_successful_reconciliation_at(
            session, FIRST_COMPLETION.astimezone(timezone(timedelta(hours=-8)))
        )
        original = add_problem(session, PROBLEM)
        other = add_problem(session, PROBLEM)
        delete_problems(
            session, [other.problem_id, other.problem_id, other.problem_id + 1]
        )
        assert list_problems(session) == (original,)
        assert get_problem(session, other.problem_id) is None
        assert get_maintenance_state(session) == CatalogMaintenanceState(
            FIRST_COMPLETION
        )

        first, second = replace_problems(session, iter([PROBLEM, PROBLEM]))
        assert other.problem_id < first.problem_id < second.problem_id
        assert get_problem(session, original.problem_id) is None
        assert list_problems(session) == (first, second)
        assert replace_problems(session, []) == list_problems(session) == ()
        assert add_problem(session, PROBLEM).problem_id > second.problem_id
        assert get_maintenance_state(session) == CatalogMaintenanceState(
            FIRST_COMPLETION
        )

    with Session(engine) as session:
        restored = get_maintenance_state(session).last_successful_reconciliation_at
        assert restored == FIRST_COMPLETION and restored.tzinfo is UTC
        assert (
            session.connection()
            .exec_driver_sql(
                "SELECT last_successful_reconciliation_at FROM catalog_maintenance_state"
            )
            .scalar_one()
            == "2026-12-13T23:04:05.123456Z"
        )
        with pytest.raises(ValueError, match="timezone-aware"):
            set_last_successful_reconciliation_at(session, datetime(2026, 12, 14))


@pytest.mark.parametrize("operation", ["add", "delete", "replace", "timestamp"])
def test_mutations_do_not_independently_commit(engine, tracks, operation):
    first, _ = tracks
    draft = replace(
        PROBLEM,
        track_ids=frozenset({first.track_id}),
        relative_paths=frozenset({"unmatched.mp3"}),
    )
    with Session(engine) as session, session.begin():
        original = add_problem(session, draft)
        set_last_successful_reconciliation_at(session, FIRST_COMPLETION)

    with Session(engine) as session:
        match operation:
            case "add":
                new = add_problem(session, draft)
                assert list_problems(session) == (original, new)
            case "delete":
                delete_problems(session, [original.problem_id])
                assert list_problems(session) == ()
            case "replace":
                (new,) = replace_problems(session, [draft])
                assert list_problems(session) == (new,)
            case "timestamp":
                set_last_successful_reconciliation_at(session, NEXT_COMPLETION)
                assert get_maintenance_state(session) == CatalogMaintenanceState(
                    NEXT_COMPLETION
                )
        with Session(engine) as observer:
            assert list_problems(observer) == (original,)
            assert get_maintenance_state(observer) == CatalogMaintenanceState(
                FIRST_COMPLETION
            )
        session.rollback()

    with Session(engine) as session:
        assert list_problems(session) == (original,)
        assert get_maintenance_state(session) == CatalogMaintenanceState(
            FIRST_COMPLETION
        )
        for table in ("catalog_problem_tracks", "catalog_problem_paths"):
            assert session.connection().exec_driver_sql(
                f"SELECT problem_id FROM {table}"
            ).scalars().all() == [original.problem_id]


@pytest.mark.parametrize("fail", [False, True])
def test_joint_catalog_problem_and_timestamp_transaction(engine, tracks, fail):
    first, _ = tracks
    draft = replace(PROBLEM, track_ids=frozenset({first.track_id}))
    with Session(engine) as session, session.begin():
        original = add_problem(session, draft)
        set_last_successful_reconciliation_at(session, FIRST_COMPLETION)

    def transact():
        with Session(engine) as session, session.begin():
            session.execute(
                update(TrackRow)
                .where(TrackRow.track_id == first.track_id)
                .values(artist="Revised")
            )
            (revised,) = replace_problems(
                session, [replace(draft, diagnostic_message="Revised")]
            )
            set_last_successful_reconciliation_at(session, NEXT_COMPLETION)
            if fail:
                raise RuntimeError("injected failure after all writes")
            return revised

    if fail:
        with pytest.raises(RuntimeError, match="injected failure"):
            transact()
    else:
        revised = transact()

    with Session(engine) as session:
        assert list_problems(session) == ((original,) if fail else (revised,))
        assert get_maintenance_state(session) == CatalogMaintenanceState(
            FIRST_COMPLETION if fail else NEXT_COMPLETION
        )
        assert session.scalar(
            select(TrackRow.artist).where(TrackRow.track_id == first.track_id)
        ) == (first.artist if fail else "Revised")


def test_failed_replacement_restores_previous_problems_and_timestamp(engine, tracks):
    first, second = tracks
    draft = replace(PROBLEM, track_ids=frozenset({first.track_id}))
    with Session(engine) as session, session.begin():
        original = add_problem(session, draft)
        set_last_successful_reconciliation_at(session, FIRST_COMPLETION)

    with (
        pytest.raises(IntegrityError, match="FOREIGN KEY constraint failed"),
        Session(engine) as session,
        session.begin(),
    ):
        set_last_successful_reconciliation_at(session, NEXT_COMPLETION)
        replace_problems(
            session,
            [draft, replace(draft, track_ids=frozenset({second.track_id + 1}))],
        )

    with Session(engine) as session:
        assert list_problems(session) == (original,)
        assert get_maintenance_state(session) == CatalogMaintenanceState(
            FIRST_COMPLETION
        )
