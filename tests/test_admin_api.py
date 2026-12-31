"""HTTP contracts for the administrative catalog and playlists."""

from datetime import datetime, timedelta
from pathlib import Path
from sqlite3 import connect
from uuid import uuid4

import pytest
from admin_fixture import create_app
from fastapi.testclient import TestClient
from sqlalchemy import event

from who_sings_that.catalog import (
    CatalogProblem,
    CatalogProblemCode,
    MediaStatus,
    MetadataSource,
    MetadataStatus,
    TrackMetadata,
)
from who_sings_that.database import import_tracks
from who_sings_that.database.initialize import initialize_database
from who_sings_that.web import ServerSettings

ADMIN = "/api/admin"
PLAYLISTS = f"{ADMIN}/playlists"


@pytest.fixture
def client(tmp_path):
    # An absent music root also verifies that the admin catalog and resolution
    # paths work from stored facts alone.
    initialize_database(tmp_path / "catalog.sqlite3")
    app = create_app(ServerSettings(
        database_path=tmp_path / "catalog.sqlite3", music_root=tmp_path / "absent",
    ))
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def tracks(client):
    good, problem = import_tracks(client.app.state.database_engine, [
        TrackMetadata(
            relative_path=Path("rock/band/Artist - Title.mp3"),
            artist="Artist", title="Title", duration_seconds=120.5, file_size_bytes=100,
            metadata_source=MetadataSource.FILENAME, metadata_status=MetadataStatus.COMPLETE,
            media_status=MediaStatus.VALID,
        ),
        TrackMetadata(
            relative_path=Path("other/Unknown.mp3"),
            artist=None, title=None, duration_seconds=None, file_size_bytes=0,
            metadata_source=MetadataSource.UNAVAILABLE, metadata_status=MetadataStatus.NEEDS_REVIEW,
            media_status=MediaStatus.INVALID,
            problems=(CatalogProblem(CatalogProblemCode.INVALID_MP3, "Invalid MP3 fixture"),),
        ),
    ])
    return good.track_id, problem.track_id


def payload(name, *, tracks=(), children=(), **fields):
    return {
        "name": name, "direct_track_ids": list(tracks),
        "direct_child_playlist_ids": list(children), **fields,
    }


def read(response, status=200):
    assert response.status_code == status, response.text
    assert response.headers["cache-control"] == "no-store"
    return response.json()


def error(response, status, code):
    detail = read(response, status)["detail"]
    assert detail["code"] == code
    assert detail["message"]
    return detail


def create(client, name, **fields):
    return read(client.post(PLAYLISTS, json=payload(name, **fields)), 201)


def save(client, path, state, name, **fields):
    return client.put(path, json=payload(
        name, description=None, expected_fingerprint=state["fingerprint"], **fields,
    ))


def playlist_id(state):
    return state["playlist"]["playlist_id"]


def test_catalog_listing_edit_state_and_save_as(client, tracks):
    good, bad = tracks
    catalog = read(client.get(f"{ADMIN}/catalog"))["tracks"]
    assert [track["track_id"] for track in catalog] == [bad, good]
    assert datetime.fromisoformat(catalog[0]["created_at"]).utcoffset() == timedelta(0)
    assert catalog[0] == {
        "release_year": None, "sung_language": None, "artist_country": None,
        "track_id": bad, "created_at": catalog[0]["created_at"],
        "relative_path": "other/Unknown.mp3", "artist": None, "title": None,
        "duration_seconds": None, "file_size_bytes": 0,
        "metadata_source": "unavailable", "metadata_status": "needs_review",
        "media_status": "invalid",
        "problems": [{"code": "invalid_mp3", "message": "Invalid MP3 fixture"}],
    }
    assert catalog[1] == {
        "release_year": None, "sung_language": None, "artist_country": None,
        "track_id": good, "created_at": catalog[1]["created_at"],
        "relative_path": "rock/band/Artist - Title.mp3", "artist": "Artist", "title": "Title",
        "duration_seconds": 120.5, "file_size_bytes": 100,
        "metadata_source": "filename", "metadata_status": "complete",
        "media_status": "valid", "problems": [],
    }
    leaf = create(client, "Zulu", tracks=[good, bad])
    empty = create(client, "Empty")
    root = create(
        client, "  alpha   Root  ", description="Private notes",
        tracks=[good, good], children=[playlist_id(leaf)] * 2,
    )
    meta = root["playlist"]
    assert meta == {
        "playlist_id": playlist_id(root), "name": "alpha Root", "description": "Private notes",
        "created_at": meta["created_at"],
    }
    assert datetime.fromisoformat(meta["created_at"]).utcoffset() == timedelta(0)
    assert root["direct_track_ids"] == [good]
    assert root["direct_child_playlist_ids"] == [playlist_id(leaf)]
    assert root["fingerprint"]
    path = f"{PLAYLISTS}/{playlist_id(root)}"
    assert read(client.get(path)) == root

    listing = read(client.get(PLAYLISTS))["playlists"]
    assert listing == [
        {
            "playlist": state["playlist"], "direct_track_count": direct,
            "direct_child_playlist_count": children, "resolved_track_count": resolved,
            "integrity_status": "ok",
        }
        for state, direct, children, resolved in [(root, 1, 1, 2), (empty, 0, 0, 0), (leaf, 2, 0, 2)]
    ]
    copy = create(
        client, "Save As", description=meta["description"],
        tracks=[good], children=[playlist_id(leaf)],
    )
    assert playlist_id(copy) != playlist_id(root)
    assert copy["direct_track_ids"] == root["direct_track_ids"]
    assert copy["direct_child_playlist_ids"] == root["direct_child_playlist_ids"]
    assert read(client.get(path)) == root
    leaf_path = f"{PLAYLISTS}/{playlist_id(leaf)}"
    read(save(client, leaf_path, leaf, "Zulu"))
    for state in (root, copy):
        resolved = read(client.get(f"{PLAYLISTS}/{playlist_id(state)}/resolved"))
        assert resolved["resolved_track_count"] == 1


@pytest.mark.parametrize("changes", [
    {"direct_track_ids": None},
    {"direct_track_ids": ["1"]},
    {"direct_track_ids": [True]},
    {"direct_track_ids": [1.0]},
    {"direct_track_ids": [0]},
    {"direct_track_ids": [2**63]},
    {"direct_child_playlist_ids": [1]},
    {"direct_child_playlist_ids": [""]},
    {"expected_fingerprint": 123},
    {"expected_fingerprint": ""},
    {"name": True},
    {"description": 5},
    {"force": True},
])
def test_save_request_strictly_validates_types(client, changes):
    state = create(client, "Initial")
    path = f"{PLAYLISTS}/{playlist_id(state)}"
    body = payload("Replacement", description=None, expected_fingerprint=state["fingerprint"])
    detail = error(client.put(path, json=body | changes), 422, "invalid_request")
    assert detail["issues"][0]["location"][:2] == ["body", next(iter(changes))]
    assert read(client.get(path)) == state


def test_required_fields_and_invalid_json(client):
    state = create(client, "Initial")
    path = f"{PLAYLISTS}/{playlist_id(state)}"
    body = payload("Replacement", description=None, expected_fingerprint=state["fingerprint"])
    for field in body:
        detail = error(client.put(path, json={k: v for k, v in body.items() if k != field}),
                       422, "invalid_request")
        assert detail["issues"] == [{"location": ["body", field], "type": "missing"}]
    error(client.post(PLAYLISTS, json={"name": "No Composition"}), 422, "invalid_request")
    error(client.post(
        PLAYLISTS, content="{", headers={"content-type": "application/json"},
    ), 422, "invalid_request")
    error(client.post(
        PLAYLISTS, content=b"\xff", headers={"content-type": "application/json"},
    ), 400, "invalid_request")
    detail = error(client.post(
        PLAYLISTS,
        content=r'{"name":"New","description":"\ud800","direct_track_ids":[],"direct_child_playlist_ids":[]}',
        headers={"content-type": "application/json"},
    ), 422, "invalid_request")
    assert detail["issues"][0]["location"] == ["body", "description"]
    error(client.post(f"{PLAYLISTS}/resolve-draft", json={
        "playlist_id": False, "direct_track_ids": [], "direct_child_playlist_ids": [],
    }), 422, "invalid_request")
    assert read(client.get(path)) == state


def test_failed_create_and_save_preserve_composition(client, tracks):
    good, bad = tracks
    state = create(client, "Root", tracks=[good], description="Keep me")
    root_id = playlist_id(state)
    child = create(client, "Child", children=[root_id])
    path = f"{PLAYLISTS}/{root_id}"
    listing = read(client.get(PLAYLISTS))
    missing = str(uuid4())
    cases = [
        (payload(" 　 "), 422, "invalid_playlist_name"),
        (payload(" ｃｈｉｌｄ "), 409, "duplicate_playlist_name"),
        (payload("Replacement", tracks=[bad, 999]), 422, "track_not_found"),
        (payload("Replacement", tracks=[bad], children=[missing]), 422, "playlist_reference_not_found"),
    ]
    for body, status, code in cases:
        created = error(client.post(PLAYLISTS, json=body), status, code)
        assert created == error(client.put(path, json=body | {
            "description": None, "expected_fingerprint": state["fingerprint"],
        }), status, code)
        if code == "track_not_found":
            assert created["track_ids"] == [999]
        if code == "playlist_reference_not_found":
            assert created["playlist_id"] == missing

    detail = error(save(client, path, state, "Changed", tracks=[bad], children=[playlist_id(child)]),
                   422, "playlist_cycle")
    assert detail["cycle"] == [root_id, playlist_id(child), root_id]
    assert read(client.get(path)) == state
    assert read(client.get(PLAYLISTS)) == listing


def test_conditional_save_repeated_overwrite_conflicts_and_deleted_destination(client, tracks):
    good, bad = tracks
    original = create(client, "Original", tracks=[good])
    original_id = playlist_id(original)
    path = f"{PLAYLISTS}/{original_id}"
    first = read(save(client, path, original, "First", tracks=[bad]))
    assert first["playlist"]["created_at"] == original["playlist"]["created_at"]
    assert first["fingerprint"] != original["fingerprint"]
    assert first["direct_track_ids"] == [bad]

    conflict = error(save(client, path, original, "My Draft", tracks=[good, bad]),
                     409, "playlist_edit_conflict")
    assert conflict["current_edit_state"] == first
    second = read(save(client, path, first, "Second"))
    conflict = error(save(client, path, conflict["current_edit_state"], "My Draft", tracks=[good, bad]),
                     409, "playlist_edit_conflict")
    assert conflict["current_edit_state"] == second
    approved = conflict["current_edit_state"]
    error(save(client, path, approved, "My Draft", children=[original_id]), 422, "playlist_cycle")
    overwritten = read(save(client, path, approved, "My Draft", tracks=[good, bad]))
    assert overwritten["playlist"]["name"] == "My Draft"
    assert playlist_id(overwritten) == original_id
    assert overwritten["direct_track_ids"] == [good, bad]

    impact = read(client.get(f"{path}/deletion-impact"))
    read(client.post(f"{path}/delete", json={"confirmed_fingerprint": impact["fingerprint"]}))
    detail = error(save(client, path, overwritten, "Recovered Draft", tracks=[bad]),
                   404, "playlist_save_destination_not_found")
    assert detail["playlist_id"] == original_id
    for suffix in ("", "/resolved"):
        error(client.get(path + suffix), 404, "playlist_not_found")
    recovered = create(client, "Recovered Draft", tracks=[bad])
    assert playlist_id(recovered) != original_id
    assert recovered["direct_track_ids"] == [bad]


def test_inherited_dangling_track_rejects_create_overwrite_and_save_as(client, tracks):
    good, bad = tracks
    child = create(client, "Child", tracks=[good])
    children = [playlist_id(child)]
    opened = create(client, "Original", tracks=[good], children=children)
    root_id = playlist_id(opened)
    path = f"{PLAYLISTS}/{root_id}"
    current = read(save(client, path, opened, "Current", tracks=[bad], children=children))
    with connect(client.app.state.database_engine.url.database) as connection:
        connection.execute("INSERT INTO playlist_tracks VALUES (?, ?)", (children[0], 999))

    listing = read(client.get(PLAYLISTS))
    proposal = {"tracks": [good], "children": children}
    detail = error(save(client, path, current, "Working draft", **proposal),
                   409, "playlist_integrity_error")
    assert detail["playlist_id"] == root_id
    conflict = error(save(client, path, opened, "Working draft", **proposal),
                     409, "playlist_edit_conflict")
    assert conflict["current_edit_state"] == current
    assert error(save(client, path, conflict["current_edit_state"], "Working draft", **proposal),
                 409, "playlist_integrity_error") == detail

    for body in (
        payload("New", tracks=[good], children=children),
        payload("Save As", tracks=current["direct_track_ids"],
                children=current["direct_child_playlist_ids"], description=current["playlist"]["description"]),
    ):
        detail = error(client.post(PLAYLISTS, json=body), 409, "playlist_integrity_error")
        assert detail["playlist_id"] is None
    assert read(client.get(path)) == current
    assert read(client.get(PLAYLISTS)) == listing

    corrected = read(save(client, path, current, "Corrected", tracks=[good]))
    assert playlist_id(corrected) == root_id
    assert read(client.get(f"{path}/resolved"))["resolved_track_count"] == 1
    error(client.get(f"{PLAYLISTS}/{children[0]}/resolved"), 409, "playlist_integrity_error")


def test_saved_and_draft_resolution_share_provenance_contract(client, tracks):
    good, bad = tracks
    leaf = create(client, "Leaf", tracks=[good, bad])
    left = create(client, "Left", children=[playlist_id(leaf)])
    right = create(client, "Right", tracks=[good])
    children = [playlist_id(left), playlist_id(right)]
    root = create(client, "Root", tracks=[good], children=children)
    root_id = playlist_id(root)
    path = f"{PLAYLISTS}/{root_id}"
    resolved = read(client.get(f"{path}/resolved"))
    assert resolved["playlist"] == root["playlist"]
    assert resolved["direct_track_count"] == 1
    assert resolved["direct_child_playlist_count"] == resolved["resolved_track_count"] == 2
    assert resolved["direct_children"] == [
        {"playlist": left["playlist"], "direct_track_count": 0},
        {"playlist": right["playlist"], "direct_track_count": 1},
    ]
    direct, inherited = resolved["tracks"]
    assert direct == {
        "track": direct["track"], "is_direct": True, "inherited_from_child_ids": sorted(children),
    }
    assert direct["track"]["track_id"] == good
    assert inherited == {
        "track": inherited["track"], "is_direct": False,
        "inherited_from_child_ids": [playlist_id(left)],
    }
    assert inherited["track"]["track_id"] == bad
    assert inherited["track"]["media_status"] == "invalid"
    assert "enabled" not in inherited["track"] and "enabled" not in direct["track"]

    engine = client.app.state.database_engine
    statements = []

    def record_statement(_connection, _cursor, statement, _parameters, _context, _many):
        statements.append(statement.split()[0])

    draft_path = f"{PLAYLISTS}/resolve-draft"
    event.listen(engine, "before_cursor_execute", record_statement)
    try:
        proposed = {"direct_track_ids": [bad, bad], "direct_child_playlist_ids": [playlist_id(right)]}
        draft = read(client.post(draft_path, json=proposed | {"playlist_id": root_id}))
        assert draft["playlist"] == root["playlist"]
        assert draft["direct_track_count"] == draft["direct_child_playlist_count"] == 1
        assert draft["resolved_track_count"] == 2
        assert draft["tracks"] == [
            direct | {"is_direct": False, "inherited_from_child_ids": [playlist_id(right)]},
            inherited | {"is_direct": True, "inherited_from_child_ids": []},
        ]
        assert read(client.post(draft_path, json=proposed)) == draft | {"playlist": None}
        error(client.post(draft_path, json=proposed | {
            "direct_track_ids": [999],
        }), 422, "track_not_found")
        error(client.post(draft_path, json=proposed | {
            "direct_child_playlist_ids": ["missing"],
        }), 422, "playlist_reference_not_found")
        error(client.post(draft_path, json=proposed | {
            "playlist_id": "missing",
        }), 404, "playlist_not_found")
        error(client.post(draft_path, json=proposed | {
            "playlist_id": playlist_id(leaf), "direct_child_playlist_ids": [root_id],
        }), 422, "playlist_cycle")
    finally:
        event.remove(engine, "before_cursor_execute", record_statement)
    assert "BEGIN" in statements
    assert set(statements) <= {"BEGIN", "SELECT", "WITH"}
    assert read(client.get(path)) == root
    assert read(client.get(f"{path}/resolved")) == resolved


def test_corrupt_playlists_preserve_direct_counts_and_isolate_healthy_roots(client, tracks):
    good, _ = tracks
    corrupt = create(client, "Cycle A", tracks=[good])
    corrupt_id = playlist_id(corrupt)
    other = create(client, "Cycle B", children=[corrupt_id])
    dangling = create(client, "Dangling tracks", tracks=[good])
    dangling_id = playlist_id(dangling)
    healthy = create(client, "Healthy")
    with connect(client.app.state.database_engine.url.database) as connection:
        connection.execute("INSERT INTO playlist_inclusions VALUES (?, ?)", (corrupt_id, playlist_id(other)))
        connection.execute("INSERT INTO playlist_tracks VALUES (?, ?)", (dangling_id, 999))

    entries = read(client.get(PLAYLISTS))["playlists"]
    assert [entry["playlist"] for entry in entries] == [
        state["playlist"] for state in (corrupt, other, dangling, healthy)
    ]
    assert [
        (entry["direct_track_count"], entry["direct_child_playlist_count"],
         entry["resolved_track_count"], entry["integrity_status"])
        for entry in entries
    ] == [
        (1, 1, None, "playlist_integrity_error"), (0, 1, None, "playlist_integrity_error"),
        (2, 0, None, "playlist_integrity_error"), (0, 0, 0, "ok"),
    ]
    path = f"{PLAYLISTS}/{corrupt_id}"
    assert read(client.get(path))["direct_child_playlist_ids"] == [playlist_id(other)]
    for suffix in ("/resolved", "/deletion-impact"):
        error(client.get(path + suffix), 409, "playlist_integrity_error")
    error(client.post(f"{path}/delete", json={"confirmed_fingerprint": "old"}),
          409, "playlist_integrity_error")
    error(client.post(f"{PLAYLISTS}/resolve-draft", json={
        "direct_track_ids": [], "direct_child_playlist_ids": [corrupt_id],
    }), 409, "playlist_integrity_error")
    assert read(client.get(f"{PLAYLISTS}/{playlist_id(healthy)}/resolved"))["tracks"] == []
    assert read(client.get("/api/playlists")) == {
        "playlists": [{"playlist_id": playlist_id(healthy), "name": "Healthy", "song_count": 0}],
        "unavailable_playlists": [
            {"playlist_id": playlist_id(state), "name": state["playlist"]["name"],
             "reason": "playlist_integrity_error"}
            for state in (corrupt, other, dangling)
        ],
    }


def test_deletion_confirmation_recomputes_impact_and_preserves_other_records(client, tracks):
    good, bad = tracks
    target = create(client, "Target", tracks=[good, bad])
    target_id = playlist_id(target)
    parent = create(client, "Parent", tracks=[good], children=[target_id])
    parent_id = playlist_id(parent)
    ancestor = create(client, "Ancestor", tracks=[good, bad], children=[parent_id])
    path = f"{PLAYLISTS}/{target_id}"
    preview = read(client.get(f"{path}/deletion-impact"))
    assert preview == {
        "playlist_id": target_id, "name": "Target", "resolved_track_count": 2,
        "affected_playlists": sorted([
            {
                "playlist_id": parent_id, "name": "Parent", "directly_references_target": True,
                "before_track_count": 2, "after_track_count": 1, "lost_track_count": 1,
            },
            {
                "playlist_id": playlist_id(ancestor), "name": "Ancestor",
                "directly_references_target": False,
                "before_track_count": 2, "after_track_count": 2, "lost_track_count": 0,
            },
        ], key=lambda entry: entry["playlist_id"]),
        "fingerprint": preview["fingerprint"],
    }

    for body in ({}, {"confirmed_fingerprint": None}, {"confirmed_fingerprint": ""},
                 {"confirmed_fingerprint": 10}, {"force": True}):
        error(client.post(f"{path}/delete", json=body), 422, "invalid_request")
    assert client.delete(path).status_code == 405
    assert client.get(f"{path}/delete").status_code == 405
    assert read(client.get(path)) == target
    assert not any(path.startswith(("/api/admin", "/api/player")) for path in client.get("/openapi.json").json()["paths"])

    def confirm(impact):
        return client.post(f"{path}/delete", json={"confirmed_fingerprint": impact["fingerprint"]})

    stale = error(confirm({"fingerprint": "opaque but invalid"}), 409, "playlist_deletion_conflict")
    assert stale["current_impact"] == preview
    parent_path = f"{PLAYLISTS}/{parent_id}"
    changed = read(save(client, parent_path, parent, "Parent", tracks=[bad], children=[target_id]))
    first = error(confirm(preview), 409, "playlist_deletion_conflict")["current_impact"]
    assert first["fingerprint"] != preview["fingerprint"]
    assert first["affected_playlists"] == preview["affected_playlists"]

    read(save(client, parent_path, changed, "Parent", tracks=[good, bad], children=[target_id]))
    second = error(confirm(first), 409, "playlist_deletion_conflict")["current_impact"]
    assert second["fingerprint"] != first["fingerprint"]
    assert all(entry["lost_track_count"] == 0 for entry in second["affected_playlists"])
    assert read(confirm(second)) == {"playlist_id": target_id, "deleted": True}
    error(confirm(second), 404, "playlist_deletion_destination_not_found")
    error(client.get(f"{path}/deletion-impact"), 404, "playlist_deletion_destination_not_found")
    assert read(client.get(parent_path))["direct_child_playlist_ids"] == []
    assert read(client.get(f"{PLAYLISTS}/{playlist_id(ancestor)}")) == ancestor
    assert {track["track_id"] for track in read(client.get(f"{ADMIN}/catalog"))["tracks"]} == {good, bad}


def test_unexpected_failures_are_logged_and_sanitized(client, monkeypatch, caplog):
    def fail(_engine):
        raise RuntimeError("private SQL details")

    monkeypatch.setattr("who_sings_that.web.admin.read_stored_tracks", fail)
    response = client.get(f"{ADMIN}/catalog")
    error(response, 500, "internal_error")
    assert "private SQL details" not in response.text
    assert "private SQL details" in caplog.text


def test_song_details_reads_stored_facts_and_reverse_composition(
    client, tracks, monkeypatch
):
    from sqlalchemy.orm import Session

    from who_sings_that.database.catalog_problems import NewCatalogProblem, add_problem
    from who_sings_that.database.types import CatalogProblemType

    good, bad = tracks
    leaf = create(client, "Leaf", tracks=[good])
    child = create(client, "Child", children=[playlist_id(leaf)])
    create(
        client, "Both", tracks=[good], children=[playlist_id(leaf), playlist_id(child)]
    )
    create(client, "Indirect", children=[playlist_id(child)])
    create(client, "Unrelated")
    engine = client.app.state.database_engine
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "UPDATE tracks SET fingerprint = ? WHERE track_id = ?",
            ("1234567890abcdef", good),
        )
    with Session(engine) as session, session.begin():
        add_problem(
            session,
            NewCatalogProblem(
                CatalogProblemType.DUPLICATE_RECORDING,
                "Duplicate recording diagnostic",
                track_ids=frozenset({good}),
                relative_paths=frozenset({"other/copy.mp3"}),
            ),
        )

    def inspect_forbidden(*args, **kwargs):
        pytest.fail("A catalog read attempted to inspect the music root")

    monkeypatch.setattr(
        "who_sings_that.web.admin.resolve_readable_music_file", inspect_forbidden
    )
    monkeypatch.setattr(
        "who_sings_that.catalog.fingerprint.recording_fingerprint", inspect_forbidden
    )
    path = f"{ADMIN}/catalog"
    listing = {track["track_id"]: track for track in read(client.get(path))["tracks"]}
    details = read(client.get(f"{path}/{good}/details"))
    assert details["track"] == listing[good]
    assert details["fingerprint"] == "1234-5678-90ab-cdef"
    assert details["diagnostics"] == ["Duplicate recording diagnostic"]
    assert [
        (item["name"], item["is_direct"], item["is_inherited"])
        for item in details["playlists"]
    ] == [
        ("Both", True, True),
        ("Child", False, True),
        ("Indirect", False, True),
        ("Leaf", True, False),
    ]
    unavailable = read(client.get(f"{path}/{bad}/details"))
    assert unavailable["fingerprint"] is None
    assert unavailable["playlists"] == []
    assert unavailable["diagnostics"] == ["Invalid MP3 fixture"]
    error(client.get(f"{path}/{2**63 - 1}/details"), 404, "track_not_found")
    read(client.get(f"{path}/0/details"), 422)


def test_inline_catalog_metadata(client, tracks):
    good, _ = tracks
    path = f"{ADMIN}/catalog/{good}"
    names = read(client.get(f"{ADMIN}/catalog/metadata-options"))
    assert names["sung_language"]["zxx"] == "Instrumental"
    assert names["artist_country"]["IE"] == "Ireland"

    def edit(field, previous, value):
        return client.patch(f"{path}/metadata", json={
            "field": field, "previous": previous, "value": value,
        })

    for field, value in [
        ("artist", "Changed"), ("title", "Changed"), ("release_year", 9999),
        ("release_year", "1981"), ("release_year", True), ("artist_country", "ZZ"),
        ("artist_country", "USA"), ("sung_language", "eng,eng"),
        ("sung_language", "zxx,eng"), ("sung_language", "en"), ("sung_language", ""),
    ]:
        error(edit(field, None, value), 422, "invalid_request")
    leaf = create(client, "Direct", tracks=[good])
    parent = create(client, "Inherited", children=[playlist_id(leaf)])
    values = {"release_year": 1981, "sung_language": "eng,deu", "artist_country": "IE"}
    for field, value in values.items():
        assert read(edit(field, None, value))["value"] == value
    error(edit("release_year", None, 1980), 409, "stale_metadata")
    current = read(client.get(f"{path}/details"))["track"]
    assert all(current[k] == v for k, v in values.items())
    for state in (leaf, parent):
        member, = read(client.get(f"{PLAYLISTS}/{playlist_id(state)}/resolved"))["tracks"]
        assert member["is_direct"] is (state is leaf)
        assert all(member["track"][key] == value for key, value in values.items())
    read(edit("sung_language", "eng,deu", "und"))
    read(edit("sung_language", "und", "zxx"))
    values["sung_language"] = "zxx"
    for field, value in values.items():
        read(edit(field, value, None))
    cleared = read(client.get(f"{path}/details"))["track"]
    assert all(cleared[k] is None for k in values)
    assert cleared["metadata_status"] == "complete" and not cleared["problems"]
    assert (cleared["artist"], cleared["title"]) == ("Artist", "Title")


def test_bulk_metadata_is_atomic_and_field_specific(client, tracks):
    good, problem = tracks
    create(client, "Charlie's Mix (1)", tracks=[good])
    path = f"{ADMIN}/catalog"

    def snapshot():
        return [read(client.get(f"{path}/{key}/details")) for key in tracks]

    def change(field, value, previous=(None, None), ids=tracks):
        return client.patch(f"{path}/metadata", json={
            "field": field, "value": value,
            "targets": [{"track_id": key, "previous": old}
                        for key, old in zip(ids, previous, strict=True)],
        })

    before = snapshot()
    for field, value in [("artist", "x"), ("title", "x"), ("release_year", 9999),
                         ("sung_language", "eng,eng"), ("artist_country", "ZZ")]:
        error(change(field, value), 422, "invalid_request")
    error(change("release_year", 1980, (), ()), 422, "invalid_request")
    error(change("release_year", 1980, ids=(good, good)), 422, "invalid_request")
    error(change("release_year", 1980, ids=(good, 999)), 409, "stale_metadata")
    error(change("release_year", 1980, (None, 1970)), 409, "stale_metadata")
    assert snapshot() == before
    for field, value in [("release_year", 1980), ("artist_country", "CA"),
                         ("sung_language", "eng,deu")]:
        assert read(change(field, value)) == {"count": 2}
        for details in before:
            details["track"][field] = value
        assert snapshot() == before
    read(change("sung_language", "zxx", ("eng,deu",), (problem,)))
    read(change("sung_language", "fra", ("eng,deu", "zxx")))
    read(change("sung_language", None, ("fra", "fra")))
    for details in before:
        details["track"]["sung_language"] = None
    assert snapshot() == before


def test_bulk_metadata_crosses_collection_boundaries(client):
    collections = ("Rock", "Country", "BigBand & Jazz (mine)", "Ragtime")
    imported = import_tracks(client.app.state.database_engine, [
        TrackMetadata(
            relative_path=Path(collection, f"Artist - Tune {index}.mp3"),
            artist="Artist", title=f"Tune {index}", duration_seconds=120, file_size_bytes=100,
            metadata_source=MetadataSource.FILENAME, metadata_status=MetadataStatus.COMPLETE,
            media_status=MediaStatus.VALID,
        )
        for index, collection in enumerate(collections)
    ])
    path = f"{ADMIN}/catalog"
    before = read(client.get(path))
    assert read(client.patch(f"{path}/metadata", json={
        "field": "sung_language", "value": "eng",
        "targets": [{"track_id": track.track_id, "previous": None} for track in imported],
    })) == {"count": 4}
    for track in before["tracks"]:
        track["sung_language"] = "eng"
    assert read(client.get(path)) == before


def test_playlist_punctuation_on_rename_and_copy(client, tracks):
    original = create(client, "Original", tracks=tracks)
    path = f"{PLAYLISTS}/{playlist_id(original)}"
    name = "Charlie's (Rock & Roll), [1]!"
    renamed = read(save(client, path, original, f"  {name}  ", tracks=tracks))
    assert renamed["playlist"]["name"] == name
    error(client.post(PLAYLISTS, json=payload(name.upper())), 409, "duplicate_playlist_name")
    copy = create(client, name + " #2", tracks=tracks)
    assert copy["direct_track_ids"] == renamed["direct_track_ids"]
    error(save(client, path, renamed, "Bad|name"), 422, "invalid_playlist_name")
    assert read(client.get(path)) == renamed
