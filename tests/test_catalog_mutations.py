"""Exercise confirmed mutations against SQLite and an isolated physical library."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from os import name as os_name
from threading import Event

import pytest
from sqlalchemy import update
from sqlalchemy.orm import Session
from test_admin_api import ADMIN, error, read
from test_admin_catalog_problems import library, synthetic_song  # noqa: F401
from test_catalog_metadata import write_test_mp3
from test_catalog_rebuild import contents
from test_database_history import history_snapshot
from test_maintenance_operations import command

from tools.prepare_catalog_mutations_acceptance import stage
from who_sings_that.application import catalog_mutations
from who_sings_that.catalog.reconciliation import reconcile_catalog
from who_sings_that.database import (
    add_tracks_to_playlist,
    create_playlist,
    create_playlist_with_composition,
    get_completed_game_history,
    get_playlist_tracks,
    list_playlists,
    list_tracks,
    resolve_playlist,
    save_completed_game_history,
)
from who_sings_that.database.catalog import read_stored_track
from who_sings_that.database.catalog_problems import (
    NewCatalogProblem,
    add_problem,
    get_problem,
    list_problems,
)
from who_sings_that.database.models import CatalogProblemRow
from who_sings_that.database.types import CatalogProblemType as Kind
from who_sings_that.web import admin

ROUTE = f"{ADMIN}/catalog-mutations"
PROBLEMS = f"{ADMIN}/catalog-problems"


@pytest.fixture
def seeded(library):  # noqa: F811
    client, engine, music = library
    stage(engine, music, synthetic_song)
    tracks = {track.title: track for track in list_tracks(engine)}
    playlists = {
        playlist.name: playlist.playlist_id for playlist in list_playlists(engine)
    }
    return client, engine, music, tracks, playlists


def confirm(client, selection):
    return read(client.post(f"{ROUTE}/confirmation", json=selection))


def apply(client, selection, impact, choice="apply", **options):
    return client.post(
        ROUTE,
        json={"selection": selection, "token": impact["tokens"][choice], **options},
    )


def song_ids(engine, playlist_id):
    return {item.track_id for item in get_playlist_tracks(engine, playlist_id)}


def physical_files(music):
    return {p.relative_to(music): p.read_bytes() for p in music.rglob("*.mp3")}


def problems(client):
    return read(client.get(PROBLEMS))


def problem_selection(client, operation):
    kind = {"relocation": "ambiguous_relocation", "conflict": "fingerprint_conflict"}[
        operation
    ]
    (problem,) = [
        item for item in problems(client)["problems"] if item["problem_type"] == kind
    ]
    return {"operation": operation, "problem_id": int(problem["problem_id"])}


@pytest.mark.parametrize(
    "titles, removed", [(("Fog",), 1), (("Fog", "Beacon"), 3), (("Beacon",), 2)]
)
def test_deletion_removes_entire_problems_and_preserves_history(
    seeded, titles, removed
):
    client, engine, music, tracks, playlists = seeded
    ids = {tracks[title].track_id for title in titles}
    with Session(engine) as session, session.begin():
        # A whole multi-record problem must disappear even if one associate survives.
        mixed = add_problem(
            session,
            NewCatalogProblem(
                Kind.INVALID_MEDIA,
                "synthetic diagnostic",
                frozenset({tracks["Fog"].track_id, tracks["Reference"].track_id}),
            ),
        )
    snapshot = history_snapshot()
    snapshot = replace(
        snapshot,
        deck_entries=(
            replace(snapshot.deck_entries[0], track_id=tracks["Beacon"].track_id),
            *snapshot.deck_entries[1:],
        ),
    )
    save_completed_game_history(engine, snapshot)
    baseline = get_completed_game_history(engine, snapshot.game_session_id)
    before = problems(client)
    files = physical_files(music)
    selection = {"operation": "delete", "track_ids": list(ids)}
    impact = confirm(client, selection)
    assert {item["track_id"] for item in impact["tracks"]} == ids
    result = read(apply(client, selection, impact))
    assert result == {
        "deleted_records": len(ids),
        "removed_memberships": removed,
        "affected_playlists": 2 if "Beacon" in titles else 1,
    }
    assert song_ids(engine, playlists["Delete Set"]) == (
        {tracks[title].track_id for title in ("Fog", "Beacon", "Reference")} - ids
    )
    assert ids.isdisjoint(
        track.track_id
        for track in resolve_playlist(engine, playlists["Acceptance Mix"]).tracks
    )
    after = problems(client)
    expected = {item["problem_id"] for item in before["problems"]}
    if "Fog" in titles:
        expected -= {
            str(mixed.problem_id),
            next(
                item["problem_id"]
                for item in before["problems"]
                if item["problem_type"] == "missing_recording"
            ),
        }
    assert {item["problem_id"] for item in after["problems"]} == expected
    assert (
        after["last_successful_reconciliation_at"]
        == before["last_successful_reconciliation_at"]
    )
    assert get_completed_game_history(engine, snapshot.game_session_id) == baseline
    assert physical_files(music) == files


@pytest.mark.parametrize("delete_original", [False, True])
def test_replacement_and_stale_editor(seeded, delete_original):
    client, engine, music, tracks, playlists = seeded
    studio, live = tracks["City Lights Studio"], tracks["City Lights Live"]
    with Session(engine) as session, session.begin():
        add_problem(
            session,
            NewCatalogProblem(
                Kind.INVALID_MEDIA, "synthetic diagnostic", frozenset({studio.track_id})
            ),
        )
    before = problems(client)
    files = physical_files(music)
    city = playlists["City Set"]
    saved = read(client.get(f"{ADMIN}/playlists/{city}"))
    selection = {
        "operation": "replace",
        "original_id": studio.track_id,
        "replacement_id": live.track_id,
    }
    impact = confirm(client, selection)
    assert {item["name"] for item in impact["playlists"]} == {
        "City Set",
        "City Overlap",
    }
    assert read(
        apply(
            client,
            selection,
            impact,
            "delete" if delete_original else "apply",
            delete_original=delete_original,
        )
    ) == {
        "deleted_records": int(delete_original),
        "removed_memberships": 2,
        "affected_playlists": 2,
    }
    assert song_ids(engine, playlists["City Overlap"]) == {live.track_id}
    assert song_ids(engine, city) == {live.track_id, tracks["Reference"].track_id}
    current = {track.track_id: track for track in list_tracks(engine)}
    assert current[live.track_id] == live
    assert current.get(studio.track_id) == (None if delete_original else studio)
    after = problems(client)
    assert after["total"] == before["total"] - int(delete_original)
    assert (
        after["last_successful_reconciliation_at"]
        == before["last_successful_reconciliation_at"]
    )
    error(
        client.put(
            f"{ADMIN}/playlists/{city}",
            json={
                "name": saved["playlist"]["name"],
                "description": saved["playlist"]["description"],
                "direct_track_ids": saved["direct_track_ids"],
                "direct_child_playlist_ids": saved["direct_child_playlist_ids"],
                "expected_fingerprint": saved["fingerprint"],
            },
        ),
        409,
        "playlist_edit_conflict",
    )
    assert physical_files(music) == files


def test_unhealthy_replacement_source_and_invalid_targets(seeded):
    client, engine, _, tracks, playlists = seeded
    source = tracks["Fog"].track_id
    healthy = tracks["Beacon"].track_id
    for original, replacement in (
        (source, source),
        (healthy, source),
        (healthy, 9223372036854775807),
    ):
        error(
            client.post(
                f"{ROUTE}/confirmation",
                json={
                    "operation": "replace",
                    "original_id": original,
                    "replacement_id": replacement,
                },
            ),
            409,
            "catalog_mutation_ineligible",
        )
    selection = {
        "operation": "replace",
        "original_id": source,
        "replacement_id": healthy,
    }
    read(apply(client, selection, confirm(client, selection)))
    assert song_ids(engine, playlists["Delete Set"]) == {
        healthy,
        tracks["Reference"].track_id,
    }
    assert tracks["Fog"] in list_tracks(engine)


def test_confirmation_rejects_relevant_changes_but_accepts_unrelated_changes(seeded):
    client, engine, _, tracks, playlists = seeded
    original = tracks["City Lights Studio"].track_id
    replacement = tracks["City Lights Live"].track_id
    selection = {
        "operation": "replace",
        "original_id": original,
        "replacement_id": replacement,
    }
    impact = confirm(client, selection)
    add_tracks_to_playlist(engine, playlists["City Set"], [replacement])
    error(apply(client, selection, impact), 409, "catalog_confirmation_stale")
    assert original in song_ids(engine, playlists["City Set"])
    impact = confirm(client, selection)
    extra = create_playlist(engine, "Unrelated")
    add_tracks_to_playlist(engine, extra.playlist_id, [replacement])
    read(apply(client, selection, impact))
    assert song_ids(engine, extra.playlist_id) == {replacement}


def test_relocation_updates_existing_record_and_problem_media(seeded, tmp_path):
    client, engine, music, tracks, playlists = seeded
    selection = problem_selection(client, "relocation")
    impact = confirm(client, selection)
    candidates = impact["problem"]["facts"]["relocation_candidates"]
    selected = next(
        item["relative_path"]
        for item in candidates
        if "Candidate 10" in item["relative_path"]
    )
    endpoint = f"{PROBLEMS}/{selection['problem_id']}/media"
    request = {"path": selected}
    data = (music / selected).read_bytes()
    assert client.get(endpoint, params=request).content == data
    assert client.head(endpoint, params=request).headers["content-length"] == str(
        len(data)
    )
    response = client.get(endpoint, params=request, headers={"Range": "bytes=4-9"})
    assert response.status_code == 206 and response.content == data[4:10]
    for path in (
        "../outside.mp3",
        "Conflict/Owner.mp3",
        tracks["Paper Moon"].relative_path,
    ):
        error(client.get(endpoint, params={"path": path}), 404, "media_unavailable")
    error(client.get(endpoint), 422, "invalid_request")
    target = tmp_path / "outside.mp3"
    target.write_bytes(data)
    (music / selected).unlink()
    (music / selected).symlink_to(target)
    error(client.get(endpoint, params=request), 404, "media_unavailable")
    error(
        apply(client, selection, impact, candidate_path=selected),
        409,
        "catalog_resolution_stale",
    )
    (music / selected).unlink()
    (music / selected).write_bytes(data)
    files = physical_files(music)
    before = problems(client)
    read(apply(client, selection, impact, candidate_path=selected))
    original = tracks["Paper Moon"]
    (retained,) = [
        item for item in list_tracks(engine) if item.track_id == original.track_id
    ]
    assert (
        retained.created_at == original.created_at
        and retained.fingerprint == original.fingerprint
    )
    assert retained.relative_path == selected and retained.is_catalog_eligible
    assert song_ids(engine, playlists["Moon Set"]) == {original.track_id}
    after = problems(client)
    assert (
        after["last_successful_reconciliation_at"]
        == before["last_successful_reconciliation_at"]
    )
    (duplicate,) = [
        item
        for item in after["problems"]
        if item["problem_type"] == "duplicate_recording"
    ]
    facts = read(client.get(f"{PROBLEMS}/{duplicate['problem_id']}"))["facts"]
    assert facts["retained"]["track_id"] == str(original.track_id)
    assert [item["relative_path"] for item in facts["redundant_observations"]] == [
        item["relative_path"]
        for item in candidates
        if item["relative_path"] != selected
    ]
    error(client.get(endpoint, params=request), 404, "media_unavailable")
    assert physical_files(music) == files


@pytest.fixture
def overlapping_conflict(library):  # noqa: F811
    client, engine, music = library
    original = music / "Owner.mp3"
    claimant = music / "Claimant.mp3"
    write_test_mp3(original, artist="Alice", title="Song")
    write_test_mp3(claimant, artist="Bobby", title="Song")
    reconcile_catalog(engine, music)
    owner = next(track for track in list_tracks(engine) if track.artist == "Alice")
    leaf = create_playlist_with_composition(engine, "Leaf", track_ids=[owner.track_id])
    parent = create_playlist_with_composition(
        engine, "Parent", child_playlist_ids=[leaf.playlist.playlist_id]
    )
    data = original.read_bytes()
    original.unlink()
    claimant.write_bytes(data)
    for name in ("Copy 1.mp3", "Copy 2.mp3"):
        (music / name).write_bytes(data)
    (music / "Bad - Media.mp3").write_bytes(b"damaged")
    reconcile_catalog(engine, music)
    return client, engine, owner, leaf.playlist.playlist_id, parent.playlist.playlist_id


def test_relocation_refreshes_overlapping_conflict(overlapping_conflict):
    client, engine, owner, leaf, parent = overlapping_conflict
    relocation = problem_selection(client, "relocation")
    conflict = problem_selection(client, "conflict")
    endpoint = f"{PROBLEMS}/{conflict['problem_id']}"
    previous = read(client.get(endpoint))
    assert previous["resolution"] == "External"
    assert "owner is missing" in previous["diagnostic_message"]
    before = problems(client)
    unrelated = next(
        item for item in before["problems"] if item["problem_type"] == "invalid_media"
    )

    selected = "Copy 1.mp3"
    read(
        apply(client, relocation, confirm(client, relocation), candidate_path=selected)
    )
    retained = next(
        item for item in list_tracks(engine) if item.track_id == owner.track_id
    )
    assert (retained.relative_path, retained.created_at, retained.fingerprint) == (
        selected,
        owner.created_at,
        owner.fingerprint,
    )
    assert song_ids(engine, leaf) == {owner.track_id}
    assert resolve_playlist(engine, parent).resolved_track_ids == (owner.track_id,)
    after = problems(client)
    assert unrelated in after["problems"]
    assert (
        after["last_successful_reconciliation_at"]
        == before["last_successful_reconciliation_at"]
    )

    refreshed = read(client.get(endpoint))
    assert refreshed["resolution"] == "Assisted"
    assert "owner is missing" not in refreshed["diagnostic_message"]
    assert refreshed["facts"]["conflicts"] == previous["facts"]["conflicts"]
    assert refreshed["relative_paths"] == ["Claimant.mp3", selected, "Owner.mp3"]
    assert client.get(f"{endpoint}/media", params={"path": selected}).status_code == 200

    # The refreshed conflict is actionable, including the remaining validated copy.
    read(
        apply(
            client,
            conflict,
            confirm(client, conflict),
            str(owner.track_id),
            retained_id=owner.track_id,
        )
    )
    assert (
        next(item for item in list_tracks(engine) if item.track_id == owner.track_id)
        == retained
    )
    assert unrelated in problems(client)["problems"]


def test_relocation_rejects_changed_overlapping_conflict(overlapping_conflict):
    client, engine, _, _, _ = overlapping_conflict
    relocation = problem_selection(client, "relocation")
    impact = confirm(client, relocation)
    conflict = problem_selection(client, "conflict")
    with Session(engine) as session, session.begin():
        session.execute(
            update(CatalogProblemRow)
            .where(CatalogProblemRow.problem_id == int(conflict["problem_id"]))
            .values(diagnostic_message="Revised conflict diagnostic")
        )
    before = list_tracks(engine), problems(client)
    error(
        apply(client, relocation, impact, candidate_path="Copy 1.mp3"),
        409,
        "catalog_confirmation_stale",
    )
    assert (list_tracks(engine), problems(client)) == before


def test_relocation_rolls_back_refreshed_conflict(overlapping_conflict, monkeypatch):
    client, engine, owner, _, _ = overlapping_conflict
    relocation = problem_selection(client, "relocation")
    impact = confirm(client, relocation)
    conflict = problem_selection(client, "conflict")
    before = contents(engine)
    observed = []

    def fail(session, _problem):
        updated = get_problem(session, int(conflict["problem_id"]))
        track = read_stored_track(session, owner.track_id)
        observed.append(
            (updated.resolution_data["assistance_candidate"], track.relative_path)
        )
        raise RuntimeError("injected duplicate insertion failure")

    with monkeypatch.context() as patch:
        patch.setattr(catalog_mutations, "add_problem", fail)
        error(
            apply(client, relocation, impact, candidate_path="Copy 1.mp3"),
            500,
            "internal_error",
        )
    assert observed == [(True, "Copy 1.mp3")]
    assert contents(engine) == before
    read(apply(client, relocation, impact, candidate_path="Copy 1.mp3"))


@pytest.mark.skipif(os_name != "posix", reason="colon is valid in a POSIX filename")
def test_posix_colon_path_is_cataloged_and_served(library):  # noqa: F811
    client, engine, music = library
    original = music / "C:Artist - Song.mp3"
    write_test_mp3(original)
    reconcile_catalog(engine, music)
    (track,) = list_tracks(engine)
    assert track.relative_path == original.name and track.is_catalog_eligible
    catalog = f"{ADMIN}/catalog"
    [entry] = read(client.get(catalog))["tracks"]
    assert entry["relative_path"] == original.name and entry["media_status"] == "valid"
    assert (
        client.get(f"{catalog}/{track.track_id}/media").content == original.read_bytes()
    )
    reconcile_catalog(engine, music)
    assert list_tracks(engine) == (track,)

    first = music / "First" / original.name
    first.parent.mkdir()
    second = music / "Second" / original.name
    second.parent.mkdir()
    original.rename(first)
    second.write_bytes(first.read_bytes())
    reconcile_catalog(engine, music)
    relocation = problem_selection(client, "relocation")
    endpoint = f"{PROBLEMS}/{relocation['problem_id']}/media"
    path = first.relative_to(music).as_posix()
    assert client.get(endpoint, params={"path": path}).content == first.read_bytes()
    read(apply(client, relocation, confirm(client, relocation), candidate_path=path))
    assert list_tracks(engine)[0].track_id == track.track_id


@pytest.mark.parametrize("keep_title", ["North Star", "South Star"])
def test_conflict_either_survivor_gets_validated_file_and_combined_memberships(
    seeded, keep_title
):
    client, engine, music, tracks, playlists = seeded
    before = problems(client)
    files = physical_files(music)
    selection = problem_selection(client, "conflict")
    retained = tracks[keep_title]
    redundant = next(
        tracks[name] for name in ("North Star", "South Star") if name != keep_title
    )
    impact = confirm(client, selection)
    endpoint = f"{PROBLEMS}/{selection['problem_id']}/media"
    assert (
        client.get(endpoint, params={"path": retained.relative_path}).content
        == (music / retained.relative_path).read_bytes()
    )
    read(
        apply(
            client,
            selection,
            impact,
            str(retained.track_id),
            retained_id=retained.track_id,
        )
    )
    stored = {item.track_id: item for item in list_tracks(engine)}
    current = stored[retained.track_id]
    assert redundant.track_id not in stored
    assert (
        current.created_at == retained.created_at
        and current.relative_path == retained.relative_path
    )
    assert current.title == "North Star" and current.artist == "Iris"
    assert current.fingerprint == tracks["North Star"].fingerprint
    assert current.is_catalog_eligible
    assert song_ids(engine, playlists["Stars Overlap"]) == {retained.track_id}
    assert song_ids(engine, playlists["North Set"]) == {retained.track_id}
    assert song_ids(engine, playlists["Stars Set"]) == {
        retained.track_id,
        tracks["Reference"].track_id,
    }
    after = problems(client)
    assert (
        after["last_successful_reconciliation_at"]
        == before["last_successful_reconciliation_at"]
    )
    assert [
        p for p in after["problems"] if p["problem_type"] != "duplicate_recording"
    ] == [p for p in before["problems"] if p["problem_type"] != "fingerprint_conflict"]
    (duplicate,) = [
        item
        for item in after["problems"]
        if item["problem_type"] == "duplicate_recording"
    ]
    assert set(
        read(client.get(f"{PROBLEMS}/{duplicate['problem_id']}"))["relative_paths"]
    ) == {
        retained.relative_path,
        redundant.relative_path,
    }
    assert physical_files(music) == files


@pytest.mark.parametrize(
    "changed", ["original_appears", "candidate_lost", "conflict_file_changed"]
)
def test_assisted_resolution_rejects_changed_files(seeded, changed):
    client, engine, music, tracks, playlists = seeded
    kind = "conflict" if changed.startswith("conflict") else "relocation"
    selection = problem_selection(client, kind)
    impact = confirm(client, selection)
    before = (
        list_tracks(engine),
        problems(client),
        song_ids(engine, playlists["Moon Set"]),
    )
    if kind == "conflict":
        path = music / tracks["South Star"].relative_path
        path.write_bytes(b"damaged MP3")
        keep = tracks["North Star"].track_id
        response = apply(client, selection, impact, str(keep), retained_id=keep)
    else:
        first, second = impact["problem"]["facts"]["relocation_candidates"]
        if changed == "original_appears":
            original = music / tracks["Paper Moon"].relative_path
            original.write_bytes((music / first["relative_path"]).read_bytes())
        else:
            (music / second["relative_path"]).unlink()
        response = apply(
            client, selection, impact, candidate_path=first["relative_path"]
        )
    error(response, 409, "catalog_resolution_stale")
    assert (
        list_tracks(engine),
        problems(client),
        song_ids(engine, playlists["Moon Set"]),
    ) == before


def test_rollback_after_membership_transfer_track_update_and_problem_deletion(
    seeded, monkeypatch
):
    client, engine, _, tracks, playlists = seeded
    selection = problem_selection(client, "conflict")
    impact = confirm(client, selection)
    keep = tracks["South Star"].track_id
    before = (
        list_tracks(engine),
        problems(client),
        song_ids(engine, playlists["Stars Overlap"]),
    )

    def fail(*args):
        raise RuntimeError("injected duplicate insertion failure")

    with monkeypatch.context() as patch:
        patch.setattr(catalog_mutations, "add_problem", fail)
        error(
            apply(client, selection, impact, str(keep), retained_id=keep),
            500,
            "internal_error",
        )
    assert (
        list_tracks(engine),
        problems(client),
        song_ids(engine, playlists["Stars Overlap"]),
    ) == before
    read(apply(client, selection, impact, str(keep), retained_id=keep))


def test_assisted_database_write_revalidation_uses_fresh_snapshot(seeded, monkeypatch):
    client, engine, _, tracks, playlists = seeded
    selection = problem_selection(client, "relocation")
    impact = confirm(client, selection)
    selected = impact["problem"]["facts"]["relocation_candidates"][0]["relative_path"]
    inspect = catalog_mutations._validate_media

    def change_membership(*args):
        assert engine.pool.checkedout() == 0
        observations = inspect(*args)
        add_tracks_to_playlist(
            engine, playlists["Stars Set"], [tracks["Paper Moon"].track_id]
        )
        return observations

    monkeypatch.setattr(catalog_mutations, "_validate_media", change_membership)
    error(
        apply(client, selection, impact, candidate_path=selected),
        409,
        "catalog_confirmation_stale",
    )
    assert tracks["Paper Moon"] in list_tracks(engine)


def test_admitted_mutation_blocks_competing_operations_and_releases_reservation(
    seeded, monkeypatch
):
    client, _, _, tracks, _ = seeded
    selection = {"operation": "delete", "track_ids": [tracks["Fog"].track_id]}
    impact = confirm(client, selection)
    entered, release = Event(), Event()
    execute = admin.execute_mutation

    def pause(*args, **kwargs):
        entered.set()
        assert release.wait(8)
        return execute(*args, **kwargs)

    monkeypatch.setattr(admin, "execute_mutation", pause)
    with ThreadPoolExecutor(max_workers=1) as worker:
        future = worker.submit(apply, client, selection, impact)
        try:
            assert entered.wait(5)
            assert not read(client.get(f"{ADMIN}/maintenance"))[
                "catalog_mutations_allowed"
            ]
            error(apply(client, selection, impact), 409, "catalog_mutation_active")
            error(
                client.post(f"{ADMIN}/maintenance/reconcile"),
                409,
                "catalog_mutation_active",
            )
            with client.websocket_connect("/ws") as socket:
                assert command(socket, "establish_identity")["ok"]
                reply = command(socket, "create_game", display_name="Test Player")
                assert reply["error"]["code"] == "catalog_maintenance_active"
        finally:
            release.set()
        read(future.result(timeout=5))
    assert read(client.get(f"{ADMIN}/maintenance"))["catalog_mutations_allowed"]
    with client.websocket_connect("/ws") as socket:
        assert command(socket, "establish_identity")["ok"]
        assert command(socket, "create_game", display_name="Test Player")["ok"]
        error(apply(client, selection, impact), 409, "game_exists")


def test_maintenance_rejects_catalog_mutations(seeded, monkeypatch):
    from who_sings_that.application import maintenance

    client, _, _, tracks, _ = seeded
    selection = {"operation": "delete", "track_ids": [tracks["Fog"].track_id]}
    impact = confirm(client, selection)
    entered, release = Event(), Event()
    reconcile = maintenance.reconcile_catalog

    def pause(*args, **kwargs):
        entered.set()
        assert release.wait(8)
        return reconcile(*args, **kwargs)

    monkeypatch.setattr(maintenance, "reconcile_catalog", pause)
    try:
        read(client.post(f"{ADMIN}/maintenance/reconcile"), 202)
        assert entered.wait(5)
        error(apply(client, selection, impact), 409, "maintenance_active")
    finally:
        release.set()


@pytest.mark.parametrize("scenario", ["competing_claims", "continuing_owner_with_copy"])
def test_conflict_reuses_planner_eligibility_and_preserves_validated_copies(
    seeded, scenario
):
    from shutil import copyfile

    from tools.prepare_catalog_problems_acceptance import tag

    client, engine, music, tracks, _ = seeded
    owner = tracks["North Star"]
    claimant = tracks["South Star"]
    copies = {owner.relative_path, claimant.relative_path}
    if scenario == "competing_claims":
        for path in copies:
            tag(music / path, "New Artist", "New Title")
        expected_kind = "competing_claims"
    else:
        extra = "Conflict/Extra.mp3"
        copyfile(music / owner.relative_path, music / extra)
        copies.add(extra)
        expected_kind = "continuing_owner"

    reconcile_catalog(engine, music)
    selection = problem_selection(client, "conflict")
    impact = confirm(client, selection)
    assert impact["problem"]["facts"]["conflicts"][0]["kind"] == expected_kind
    keep = claimant.track_id
    read(apply(client, selection, impact, str(keep), retained_id=keep))
    with Session(engine) as session:
        (duplicate,) = [
            p
            for p in list_problems(session)
            if p.problem_type is Kind.DUPLICATE_RECORDING
        ]
        assert duplicate.track_ids == {keep}
        assert duplicate.relative_paths == copies
