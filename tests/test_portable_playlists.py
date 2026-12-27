"""Exercise portable playlist documents, review, admission, and atomic SQLite writes."""

# ruff: noqa: F811  # Imported pytest fixtures are injected as parameters.

import asyncio
import json
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import event
from sqlalchemy.exc import IntegrityError
from test_admin_api import PLAYLISTS, client, create, error, payload, read, save, tracks  # noqa: F401
from test_catalog_metadata import write_test_mp3
from test_maintenance_operations import (  # noqa: F401
    START,
    PausedWorker,
    app,
    client_and_worker,
)

from tools.prepare_portable_playlists_acceptance import definition, document, song
from who_sings_that.application import (
    CreateGameRequest,
    SelectPlaylistRequest,
    StartGameRequest,
)
from who_sings_that.application.maintenance import MaintenanceRequestError
from who_sings_that.catalog import (
    MediaStatus,
    MetadataSource,
    MetadataStatus,
    TrackMetadata,
    scan_music_library,
)
from who_sings_that.database import import_tracks, list_tracks, update_playlist
from who_sings_that.database.portable_playlists import (
    MAX_DOCUMENT_BYTES,
    PortablePlaylistError,
    export_playlists,
    parse_document,
)

ARTIST = song("Artist", "Title")
MISSING = song("Absent", "Song")
REVIEW = f"{PLAYLISTS}/import-review"
IMPORT = f"{PLAYLISTS}/import"
ALL = f"{PLAYLISTS}/export-all"
SELECTED = f"{PLAYLISTS}/export-selected"


def upload(raw, *, unsaved_changes=False, **options):
    return {
        "files": {"file": ("irrespective-of-extension.txt", raw)},
        "data": {
            "options": json.dumps({"unsaved_changes": unsaved_changes, **options})
        },
    }


def review(client, raw, **options):
    return read(client.post(REVIEW, **upload(raw, **options)))


def execute(client, raw, reviewed, **options):
    return client.post(IMPORT, **upload(raw, token=reviewed["token"], **options))


def existing_id(playlist):
    return playlist["playlist"]["playlist_id"]


def add_record(
    client, path, artist="Artist", title="Title", *, media=MediaStatus.MISSING
):
    (track,) = import_tracks(
        client.app.state.database_engine,
        [
            TrackMetadata(
                relative_path=Path(path),
                artist=artist,
                title=title,
                duration_seconds=23,
                file_size_bytes=1234 + len(path),
                metadata_source=MetadataSource.FILENAME,
                metadata_status=MetadataStatus.COMPLETE,
                media_status=media,
            )
        ],
    )
    return track.track_id


def conflict(state, action, name=""):
    return {"existing_id": existing_id(state), "action": action, "name": name}


def all_playlists(client):
    return {
        entry["playlist"]["name"]: entry["playlist"]
        for entry in read(client.get(PLAYLISTS))["playlists"]
    }


@pytest.mark.parametrize("selected", [False, True], ids=["all", "selected"])
def test_export_and_import_share_serialized_utf8_limit(client, tracks, selected):
    good, _ = tracks
    child = create(client, "Child", tracks=[good])
    child_id = existing_id(child)
    parent_id = existing_id(create(client, "Parent", children=[child_id]))
    engine = client.app.state.database_engine

    def download():
        if selected:
            return client.post(SELECTED, json={"playlist_ids": [parent_id]})
        return client.get(ALL)

    initial = download()
    assert initial.status_code == 200
    # The escaped newline and multibyte character both take two bytes in JSON.
    # All padding lives in the child, even when only the parent is selected.
    assert MAX_DOCUMENT_BYTES == 33_554_432
    padding = MAX_DOCUMENT_BYTES - len(initial.content) - 4
    for offset in (-1, 0, 1):
        description = "é\n" + "x" * (padding + offset)
        update_playlist(engine, child_id, description=description)
        response = download()
        if offset == 1:
            assert response.status_code == 413, (
                response.status_code, len(response.content),
            )
            detail = error(response, 413, "playlist_export_too_large")
            assert "32 MiB" in detail["message"]
            assert "included child playlists" in detail["message"]
            assert "content-disposition" not in response.headers
            saved = read(client.get(f"{PLAYLISTS}/{child_id}"))
            assert saved["playlist"]["description"] == description
            assert saved["direct_track_ids"] == [good]
            parent = read(client.get(f"{PLAYLISTS}/{parent_id}"))
            assert parent["direct_child_playlist_ids"] == [child_id]
            continue

        assert response.status_code == 200
        assert len(response.content) == MAX_DOCUMENT_BYTES + offset
        assert "attachment;" in response.headers["content-disposition"]
        if offset == 0:
            boundary_file = response.content

    options = {
        "conflicts": {
            "child": conflict(child, "rename", "Imported Child"),
            "parent": {
                "existing_id": parent_id, "action": "rename", "name": "Imported Parent",
            },
        },
    }
    reviewed = review(client, boundary_file, **options)
    assert reviewed["can_import"]
    oversized = boundary_file + b" "
    error(client.post(REVIEW, **upload(oversized, **options)), 413, "invalid_portable_playlists")
    error(execute(client, oversized, reviewed, **options), 413, "invalid_portable_playlists")
    read(execute(client, boundary_file, reviewed, **options))
    imported = all_playlists(client)
    imported_child_id = imported["Imported Child"]["playlist_id"]
    imported_parent_id = imported["Imported Parent"]["playlist_id"]
    restored_child = read(client.get(f"{PLAYLISTS}/{imported_child_id}"))
    restored_parent = read(client.get(f"{PLAYLISTS}/{imported_parent_id}"))
    assert restored_child["playlist"]["description"] == "é\n" + "x" * padding
    assert restored_child["direct_track_ids"] == [good]
    assert restored_parent["direct_child_playlist_ids"] == [imported_child_id]


def test_export_dependency_closure_fidelity_and_download(client, tracks):
    good, unidentifiable = tracks
    duplicate = add_record(client, "Copies/2.mp3", " Ａrtist ", "TITLE")
    leaf = create(
        client,
        "Leaf 10",
        tracks=[good, duplicate, unidentifiable],
        description="Résumé",
    )
    leaf_id = existing_id(leaf)
    middle = create(client, "Leaf 2", children=[leaf_id])
    left = create(client, "Élan A", tracks=[duplicate], children=[existing_id(middle)])
    right = create(client, "Branch B", children=[leaf_id])
    create(client, "Empty")

    response = client.post(SELECTED, json={"playlist_ids": [existing_id(left)]})
    assert response.status_code == 200, response.text
    assert response.headers["content-type"] == "application/json; charset=utf-8"
    assert "WST-%C3%89lan%20A.json" in response.headers["content-disposition"]
    assert response.headers["x-wst-collapsed-memberships"] == "1"
    assert response.headers["x-wst-unidentifiable-memberships"] == "1"
    rows = response.json()["playlists"]
    assert [p["name"] for p in rows] == ["Élan A", "Leaf 2", "Leaf 10"]
    assert rows[0] == definition(
        "Élan A", includes=["Leaf 2"], songs=[song(" Ａrtist ", "TITLE")]
    )
    assert rows[1] == definition("Leaf 2", includes=["Leaf 10"])
    assert rows[2]["description"] == "Résumé"
    assert len(rows[2]["songs"]) == 1
    assert b"\\u" not in response.content
    assert len(parse_document(response.content)) == 3
    many = client.post(
        SELECTED, json={"playlist_ids": [existing_id(left), existing_id(right)]}
    )
    assert "WST-Selected-Playlists.json" in many.headers["content-disposition"]
    assert [p["name"] for p in many.json()["playlists"]] == [
        "Branch B",
        "Élan A",
        "Leaf 2",
        "Leaf 10",
    ]
    full = client.get(ALL)
    assert "WST-All-Playlists.json" in full.headers["content-disposition"]
    assert full.json()["playlists"][2] == definition("Empty")
    assert full.content == client.get(ALL).content
    error(
        client.post(SELECTED, json={"playlist_ids": ["absent"]}),
        409,
        "invalid_portable_playlists",
    )


def test_export_reads_one_snapshot_when_membership_changes_between_queries(
    client, tracks
):
    engine = client.app.state.database_engine
    playlist = create(client, "Snapshot", tracks=[tracks[0]], description="before")
    identity = existing_id(playlist)
    with engine.begin() as connection:
        connection.exec_driver_sql("PRAGMA journal_mode=WAL")
    observed = []

    def concurrent_write(conn, cursor, statement, parameters, context, executemany):
        if observed or not statement.startswith("SELECT playlists."):
            return
        observed.append(True)
        with engine.begin() as writer:
            writer.exec_driver_sql("UPDATE playlists SET description = 'after'")
            writer.exec_driver_sql("DELETE FROM playlist_tracks")

    event.listen(engine, "after_cursor_execute", concurrent_write)
    try:
        exported = json.loads(export_playlists(engine, [identity]).content)
    finally:
        event.remove(engine, "after_cursor_execute", concurrent_write)
    assert observed
    assert exported["playlists"] == [
        definition("Snapshot", description="before", songs=[ARTIST])
    ]
    assert json.loads(export_playlists(engine, [identity]).content)["playlists"] == [
        definition("Snapshot", description="after")
    ]


@pytest.mark.parametrize(
    ("raw", "diagnostic"),
    [
        (b"{", "Invalid UTF-8 JSON"),
        (b"\xff", "Invalid UTF-8 JSON"),
        (b'{"format":"wrong","version":1,"playlists":[]}', "format"),
        (b'{"format":"wst-playlists","version":true,"playlists":[]}', "version"),
        (b'{"format":"wst-playlists","version":2,"playlists":[]}', "version"),
        (b'{"format":"wst-playlists","version":1,"playlists":{}}', "array"),
        (
            b'{"format":"wst-playlists","version":1,"playlists":[{"name":"Good"}]}',
            "description",
        ),
        (document(definition("bad/name")), "Invalid name"),
        (document(definition("Élan 2"), definition(" ÉLAN   ２ ")), "Duplicate"),
        (document(definition("Root", includes=["Only in destination"])), "undefined"),
        (document(definition("Root", includes=["Root"])), "Root → Root"),
        (
            document(definition("A", includes=["B"]), definition("B", includes=["A"])),
            "A → B → A",
        ),
        (
            document(definition("Bad", songs=[{"artist": 3, "title": "Title"}])),
            "Song entry 1",
        ),
        (document(definition("Bad", songs=[song(" ", "Something")])), "Song entry 1"),
        (
            document(definition("Bad", songs=[song("\ud800", "Something")])).encode(
                "utf-8", "backslashreplace"
            ),
            "Song entry 1",
        ),
    ],
)
def test_invalid_documents_are_rejected(raw, diagnostic):
    with pytest.raises(PortablePlaylistError, match=diagnostic):
        parse_document(raw.encode() if isinstance(raw, str) else raw)


def test_review_normalized_pairs_health_duplicates_and_zero_writes(client, tracks):
    ambiguous = add_record(client, "Alt/Artist.mp3", "ａｒｔｉｓｔ", " title")
    unique = add_record(client, "Zoë.mp3", "Zoë", "Night")
    original_catalog = list_tracks(client.app.state.database_engine)
    raw = document(
        definition(
            "Root",
            songs=[ARTIST, song("ARTIST", "TITLE "), MISSING],
            includes=["Leaf", " leaf "],
        ),
        definition("Leaf", songs=[ARTIST, MISSING, song("ZOË", "NIGHT")]),
        definition("Empty"),
    )
    state = review(client, raw)
    assert not all_playlists(client)
    assert state["playlist_counts"] == {
        "new": 3,
        "kept": 0,
        "replaced": 0,
        "renamed": 0,
    }
    assert state["song_counts"] == {
        "automatic": 1,
        "manual": 0,
        "missing": 2,
        "unresolved": 2,
    }
    assert len(state["missing"]) == len(state["ambiguous"]) == 1
    assert state["missing"][0]["playlists"] == ["Leaf", "Root"]
    issue = state["ambiguous"][0]
    assert issue["selected"] is None
    assert {entry["media_status"] for entry in issue["candidates"]} == {
        "valid",
        "missing",
    }
    assert {entry["track_id"] for entry in issue["candidates"]} == {
        tracks[0],
        ambiguous,
    }
    assert any(track.track_id == unique for track in original_catalog)
    assert list_tracks(client.app.state.database_engine) == original_catalog
    root = next(entry for entry in state["playlists"] if entry["name"] == "Root")
    assert root["final_children"] == 1
    assert root["final_songs"] == 0
    error(client.post(REVIEW, **upload("{")), 422, "invalid_portable_playlists")
    assert not all_playlists(client)


def test_conflict_resolution_mapping_and_memberships(client, tracks):
    keep = create(client, "Keep", tracks=[tracks[0]], description="preserved")
    replace = create(client, "Replace", children=[existing_id(keep)], description="old")
    rename = create(client, "Rename", tracks=[tracks[0]])
    existing_parent = create(client, "Existing Parent", children=[existing_id(replace)])
    selected = add_record(client, "Alternative.mp3")
    unique = add_record(client, "Other.mp3", "Björk", "Song")
    another = add_record(
        client, "Other 2.mp3", "Björk", "Song", media=MediaStatus.VALID
    )
    assert another != unique
    raw = document(
        definition("Keep", songs=[MISSING]),
        definition(
            "Replace", songs=[ARTIST, song("Björk", "Song")], description="Updated"
        ),
        definition("Rename", songs=[ARTIST], includes=["Keep"]),
        definition(
            "New Parent",
            songs=[MISSING],
            includes=["Keep", "Replace", "Rename", "Middle"],
        ),
        definition("Middle", includes=["Rename"]),
        definition("Empty"),
    )
    options = {
        "conflicts": {
            "keep": conflict(keep, "keep"),
            "replace": conflict(replace, "replace"),
            "rename": conflict(rename, "rename", "Renamed Copy"),
        }
    }
    first = review(client, raw, **options)
    options["matches"] = {
        issue["key"]: selected
        for issue in first["ambiguous"]
        if issue["artist"] == "Artist"
    }
    reviewed = review(client, raw, **options)
    unknown_choice = {
        **options,
        "matches": {**options["matches"], "unknown pair": selected},
    }
    error(
        execute(client, raw, reviewed, **unknown_choice),
        422,
        "invalid_portable_playlists",
    )
    wrong_candidate = {**options, "matches": dict.fromkeys(options["matches"], another)}
    error(
        execute(client, raw, reviewed, **wrong_candidate), 409, "playlist_import_stale"
    )
    result = read(execute(client, raw, reviewed, **options))
    assert result["playlist_counts"] == {
        "new": 3,
        "kept": 1,
        "replaced": 1,
        "renamed": 1,
    }
    assert result["song_counts"] == {
        "automatic": 0,
        "manual": 2,
        "missing": 1,
        "unresolved": 1,
    }
    assert result["missing"][0]["playlists"] == ["New Parent"]
    assert result["ambiguous"][0]["playlists"] == ["Replace"]
    assert result["elapsed_seconds"] >= 0
    saved = all_playlists(client)
    assert saved["Replace"]["playlist_id"] == existing_id(replace)
    assert saved["Replace"]["created_at"] == replace["playlist"]["created_at"]
    assert saved["Replace"]["description"] == "Updated"
    for unchanged in (keep, rename, existing_parent):
        assert read(client.get(f"{PLAYLISTS}/{existing_id(unchanged)}")) == unchanged
    parent = read(client.get(f"{PLAYLISTS}/{saved['New Parent']['playlist_id']}"))
    assert set(parent["direct_child_playlist_ids"]) == {
        saved[name]["playlist_id"]
        for name in ("Keep", "Replace", "Renamed Copy", "Middle")
    }
    for name in ("Replace", "Renamed Copy"):
        assert read(client.get(f"{PLAYLISTS}/{saved[name]['playlist_id']}"))[
            "direct_track_ids"
        ] == [selected]
    assert (
        read(client.get(f"{PLAYLISTS}/{saved['Empty']['playlist_id']}"))[
            "direct_track_ids"
        ]
        == []
    )
    assert (
        save(
            client, f"{PLAYLISTS}/{existing_id(replace)}", replace, "Replace"
        ).status_code
        == 409
    )


def test_invalid_conflict_choices_and_retained_graph_cycle(client):
    anchor = create(client, "Anchor")
    child = create(client, "Child", children=[existing_id(anchor)])
    raw = document(definition("Anchor", includes=["Child"]), definition("Child"))
    initial = review(client, raw)
    assert not initial["can_import"] and not initial["errors"]
    options = {"conflicts": {"anchor": conflict(anchor, "replace")}}
    cyclic = review(client, raw, **options)
    assert not cyclic["can_import"] and "cycle" in cyclic["errors"][0]
    error(execute(client, raw, cyclic, **options), 422, "invalid_portable_playlists")
    for name in (" child ", "bad/name", ""):
        bad = review(
            client, raw, conflicts={"anchor": conflict(anchor, "rename", name)}
        )
        assert not bad["can_import"] and "New name" in bad["errors"][0]
    shared_name = {
        "anchor": conflict(anchor, "rename", "Copy"),
        "child": conflict(child, "rename", "Ｃopy"),
    }
    assert "reserved" in review(client, raw, conflicts=shared_name)["errors"][0]
    valid = {
        "conflicts": {
            "anchor": conflict(anchor, "replace"),
            "child": conflict(child, "replace"),
        }
    }
    complete = review(client, raw, **valid)
    assert complete["can_import"]
    assert (
        read(execute(client, raw, complete, **valid))["playlist_counts"]["replaced"]
        == 2
    )

    # Change an indirect retained relationship without altering the direct
    # child counts shown for either conflicting playlist.
    middle = create(client, "Intermediate")
    other = create(client, "Other Child", children=[existing_id(middle)])
    new_file = document(
        definition("Child", includes=["Other Child"]), definition("Other Child")
    )
    replacement = {"conflicts": {"child": conflict(child, "replace")}}
    earlier = review(client, new_file, **replacement)
    assert earlier["can_import"]
    read(
        save(
            client,
            f"{PLAYLISTS}/{existing_id(middle)}",
            middle,
            "Intermediate",
            children=[existing_id(child)],
        )
    )
    error(
        execute(client, new_file, earlier, **replacement), 409, "playlist_import_stale"
    )
    current = review(client, new_file, **replacement)
    assert "cycle" in current["errors"][0]
    assert read(client.get(f"{PLAYLISTS}/{existing_id(other)}")) == other


def test_deep_composite_import_without_python_recursion(client):
    depth = 1100
    raw = document(
        *[
            definition(
                f"Depth {index}",
                includes=[f"Depth {index + 1}"] if index < depth - 1 else [],
            )
            for index in range(depth)
        ]
    )
    reviewed = review(client, raw)
    assert read(execute(client, raw, reviewed))["playlist_counts"]["new"] == depth


def test_stale_catalog_names_replacement_contents_and_unrelated_changes(client, tracks):
    target = create(client, "Replace", tracks=[tracks[0]], description="before")
    raw = document(definition("Replace", songs=[ARTIST]), definition("New"))
    options = {"conflicts": {"replace": conflict(target, "replace")}}
    analyzed = review(client, raw, **options)
    add_record(client, "Same.mp3")
    error(execute(client, raw, analyzed, **options), 409, "playlist_import_stale")
    analyzed = review(client, raw, **options)
    read(
        client.put(
            f"{PLAYLISTS}/{existing_id(target)}",
            json=payload(
                "Replace",
                description="edited",
                tracks=[tracks[0]],
                expected_fingerprint=target["fingerprint"],
            ),
        )
    )
    error(execute(client, raw, analyzed, **options), 409, "playlist_import_stale")
    analyzed = review(client, raw, **options)
    new = create(client, "NEW")
    error(execute(client, raw, analyzed, **options), 409, "playlist_import_stale")
    options["conflicts"]["new"] = conflict(new, "rename", "Copy")
    analyzed = review(client, raw, **options)
    unrelated = create(client, "Unrelated")
    add_record(client, "Unrelated.mp3", "Other Artist", "Other Song")
    read(execute(client, raw, analyzed, **options))
    assert read(client.get(f"{PLAYLISTS}/{existing_id(unrelated)}")) == unrelated


def test_rollback_after_replacement_and_new_rows_before_inclusion_write(client, tracks):
    target = create(client, "Replace", tracks=[tracks[0]], description="before")
    raw = document(
        definition("Replace", description="after", includes=["New"]),
        definition("New", songs=[ARTIST]),
    )
    options = {"conflicts": {"replace": conflict(target, "replace")}}
    analyzed = review(client, raw, **options)
    engine = client.app.state.database_engine

    def injected_failure(conn, cursor, statement, parameters, context, executemany):
        if statement.startswith("INSERT INTO playlist_inclusions"):
            raise IntegrityError(
                statement, parameters, RuntimeError("injected failure")
            )

    event.listen(engine, "before_cursor_execute", injected_failure)
    try:
        error(execute(client, raw, analyzed, **options), 500, "internal_error")
    finally:
        event.remove(engine, "before_cursor_execute", injected_failure)
    assert list(all_playlists(client)) == ["Replace"]
    assert read(client.get(f"{PLAYLISTS}/{existing_id(target)}")) == target
    assert (
        read(execute(client, raw, analyzed, **options))["playlist_counts"]["new"] == 1
    )


def test_admission_during_reconciliation_and_unsaved_draft(client_and_worker):
    client, install = client_and_worker
    create(client, "Saved")
    raw = document(definition("Imported"))
    reviewed = review(client, raw)
    error(
        client.post(REVIEW, **upload(raw, unsaved_changes=True)),
        409,
        "unsaved_playlist_changes",
    )
    error(
        execute(client, raw, reviewed, unsaved_changes=True),
        409,
        "unsaved_playlist_changes",
    )
    checkpoint = install()
    read(client.post(START), 202)
    try:
        checkpoint.wait()
        assert "Saved" in client.get(ALL).text
        error(client.post(REVIEW, **upload(raw)), 409, "maintenance_active")
        error(execute(client, raw, reviewed), 409, "maintenance_active")
    finally:
        checkpoint.finish()
    read(execute(client, raw, reviewed))


@pytest.mark.asyncio
async def test_import_reservation_blocks_catalog_mutations_and_reconciliation(app):
    async with app.router.lifespan_context(app):
        controller = app.state.maintenance_controller
        checkpoint = PausedWorker()
        operation = asyncio.create_task(
            controller.run_playlist_import(checkpoint.pause)
        )
        try:
            assert await asyncio.to_thread(checkpoint.ready.wait, 5)
            with pytest.raises(MaintenanceRequestError, match="playlist import"):
                controller.start_reconciliation()
            with pytest.raises(MaintenanceRequestError, match="playlist import"):
                await controller.run_catalog_mutation(lambda: None)
            controller.require_game_creation_available()
        finally:
            checkpoint.release.set()
            await operation

        checkpoint = PausedWorker()
        operation = asyncio.create_task(
            controller.run_catalog_mutation(checkpoint.pause)
        )
        try:
            assert await asyncio.to_thread(checkpoint.ready.wait, 5)
            with pytest.raises(MaintenanceRequestError, match="catalog mutation"):
                await controller.run_playlist_import(lambda: None)
        finally:
            checkpoint.release.set()
            await operation


@pytest.mark.asyncio
async def test_import_preserves_active_game_snapshot_and_deck(app):
    async with (
        app.router.lifespan_context(app),
        AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client,
    ):
        root = app.state.settings.music_root
        path = root / "Artist - Song.mp3"
        write_test_mp3(path)
        path.write_bytes(path.read_bytes() * 350)
        (track,) = import_tracks(app.state.database_engine, scan_music_library(root))
        saved = read(
            await client.post(
                PLAYLISTS,
                json={
                    "name": "Game Set",
                    "direct_track_ids": [track.track_id],
                    "direct_child_playlist_ids": [],
                },
            ),
            201,
        )
        controller = app.state.game_controller
        game = await controller.submit_request(
            CreateGameRequest("host", "Host", "connection")
        )
        await controller.submit_request(
            SelectPlaylistRequest(game.game_session_id, "host", existing_id(saved))
        )
        await controller.submit_request(StartGameRequest(game.game_session_id, "host"))
        deck, state, snapshot = (
            game.deck,
            controller.game_engine.state,
            game.selected_playlist_snapshots,
        )
        raw = document(definition("Game Set", description="Empty after import"))
        options = {"conflicts": {"game set": conflict(saved, "replace")}}
        reviewed = read(await client.post(REVIEW, **upload(raw, **options)))
        read(
            await client.post(IMPORT, **upload(raw, token=reviewed["token"], **options))
        )
        assert game.deck is deck and len(deck) == 1
        assert game.selected_playlist_snapshots is snapshot
        assert controller.game_engine.state is state
        assert (
            read(await client.get(f"{PLAYLISTS}/{existing_id(saved)}"))[
                "direct_track_ids"
            ]
            == []
        )


@pytest.mark.parametrize("name", ["CON", "LPT¹.txt", "...", "Charlie's (A&B), [Été]! #2."])
def test_portable_filename_and_name_round_trip(client, tracks, name):
    from urllib.parse import unquote

    original = create(client, name, tracks=[tracks[0]])
    display = original["playlist"]["name"]
    download = client.post(SELECTED, json={"playlist_ids": [existing_id(original)]})
    filename = unquote(download.headers["content-disposition"].split("UTF-8''")[1])
    assert filename == f"WST-{display.rstrip(' .') or 'Playlist'}.json"
    assert download.json()["playlists"][0]["name"] == display
    options = {"conflicts": {display.casefold(): conflict(original, "rename", "Copy [1] & (2)")}}
    reviewed = review(client, download.content, **options)
    assert reviewed["can_import"]
    read(execute(client, download.content, reviewed, **options))
    restored = all_playlists(client)["Copy [1] & (2)"]
    assert read(client.get(f"{PLAYLISTS}/{restored['playlist_id']}"))["direct_track_ids"] == [tracks[0]]
