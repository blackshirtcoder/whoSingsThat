"""Archive projection, isolation, and read-only HTTP contracts."""

from dataclasses import replace
from uuid import UUID

import pytest
from admin_fixture import create_app
from fastapi.testclient import TestClient
from sqlalchemy import event
from test_admin_api import PLAYLISTS, create, read, save
from test_catalog_metadata import write_test_mp3
from test_catalog_mutations import apply
from test_catalog_mutations import confirm as confirm_mutation
from test_catalog_rebuild import pause_progress, start, wait_finished
from test_maintenance_operations import command

from tools.prepare_game_history_acceptance import BASE, fixture_game
from who_sings_that.catalog.reconciliation import ReconciliationPhase, reconcile_catalog
from who_sings_that.database import (
    get_completed_game_history,
    list_tracks,
    save_completed_game_history,
)
from who_sings_that.database.initialize import initialize_database
from who_sings_that.web import ServerSettings

HISTORY = "/api/admin/game-history"


@pytest.fixture
def archive(tmp_path):
    music = tmp_path / "music"
    music.mkdir()
    initialize_database(tmp_path / "catalog.sqlite3")
    app = create_app(ServerSettings(database_path=tmp_path / "catalog.sqlite3", music_root=music))
    with TestClient(app) as client:
        yield client, app.state.database_engine, music


def test_archived_projection_including_actual_game_members_and_corrections(archive):
    client, engine, _ = archive
    mixed = fixture_game(1, "Friday Night Mix", BASE, mixed=True)
    lobby = fixture_game(2, "", BASE, unstarted=True)
    legacy = replace(fixture_game(3, "Radio Mix 10", BASE), scoring_configuration=None)
    assert read(client.get(HISTORY)) == {"games": []}
    zero_tie = fixture_game(4, "Zero-point Tie", BASE, second_player="Casey Lane")
    for game in (mixed, lobby, legacy, zero_tie):
        assert save_completed_game_history(engine, game)

    statements = []

    @event.listens_for(engine, "before_cursor_execute")
    def record_query(conn, cursor, statement, parameters, context, executemany):
        statements.append(statement)

    try:
        response = client.get(HISTORY)
        games = {game["game_id"]: game for game in read(response)["games"]}
    finally:
        event.remove(engine, "before_cursor_execute", record_query)
    assert response.headers["cache-control"] == "no-store"
    assert len(statements) == 4  # BEGIN and three set-based queries, independent of game count.
    assert "count(" in statements[1] and "completed_game_deck_entries.artist" not in statements[1]
    mixed_id = str(mixed.game_session_id)
    winner_score = mixed.participants[1].final_score
    assert games[mixed_id] == {
        "game_id": mixed_id,
        "started_at": mixed.started_at.isoformat().replace("+00:00", "Z"),
        "playlist_names": ["Friday Night Mix"],
        "player_names": ["Nora Ellis", "Maya Ortiz", "Théo Martin", "Sam Rivera", "Lila Brooks"],
        "rounds_played": 6,
        "winner_names": ["Maya Ortiz", "Théo Martin"],
        "winning_score": winner_score,
    }
    lobby_id = str(lobby.game_session_id)
    assert games[lobby_id]["started_at"] is None and games[lobby_id]["playlist_names"] == []
    assert games[lobby_id]["winner_names"] == [] and games[lobby_id]["winning_score"] is None
    lobby_detail = read(client.get(f"{HISTORY}/{lobby_id}"))
    assert lobby_detail["original_deck_size"] == 0
    assert [(p["display_name"], p["final_score"]) for p in lobby_detail["standings"]] == [("Riley Chen", 0)]
    assert read(client.get(f"{HISTORY}/{lobby_id}/rounds")) == {"rounds": []}
    tie_summary = games[str(zero_tie.game_session_id)]
    assert tie_summary["started_at"] is not None
    assert tie_summary["winner_names"] == ["Riley Chen", "Casey Lane"] and tie_summary["winning_score"] == 0

    detail = read(client.get(f"{HISTORY}/{mixed_id}"))
    assert (detail["original_deck_size"], detail["rounds_played"], detail["songs_skipped"], detail["rounds_voided"]) == (10, 6, 2, 1)
    assert [(p["final_rank"], p["display_name"], p["final_score"]) for p in detail["standings"]] == [
        (1, "Maya Ortiz", winner_score), (1, "Théo Martin", winner_score),
        (3, "Nora Ellis", 0), (3, "Sam Rivera", 0), (3, "Lila Brooks", 0),
    ]
    scoring = ("artist_base_score", "title_base_score", "both_base_score", "maximum_score_multiplier", "neither_base_score")
    assert tuple(detail[key] for key in scoring) == (20, 20, 60, "3.0", 0)
    old = read(client.get(f"{HISTORY}/{legacy.game_session_id}"))
    assert all(old[key] is None for key in scoring)
    assert "playback_duration_seconds" not in detail

    rounds = read(client.get(f"{HISTORY}/{mixed_id}/rounds"))["rounds"]
    assert [row["original_position"] for row in rounds] == list(range(1, 10))
    assert (rounds[0]["scoring_choice"], rounds[0]["awarded_points"]) == ("both", mixed.deck_entries[0].awarded_points)
    assert (rounds[0]["artist"], rounds[0]["title"], rounds[0]["track_duration_seconds"]) == (
        "Neon Harbour", "Your City Lights", "183.625",
    )
    assert (rounds[0]["accepted_player"], rounds[0]["buzz_elapsed_seconds"]) == ("Maya Ortiz", "8.25")
    assert [row["skip_reason"] for row in rounds[1:3]] == ["duration_ineligible", "media_unavailable"]
    assert rounds[4]["scoring_choice"] == "neither" and rounds[4]["awarded_points"] == 0
    assert rounds[5]["round_termination_reason"] == "playback_timeout" and rounds[5]["awarded_points"] == 0
    assert rounds[8]["void_reason"] == "game_ended" and rounds[8]["awarded_points"] is None
    assert get_completed_game_history(engine, mixed.game_session_id) == mixed


def test_history_is_read_only_and_missing_games_have_structured_errors(archive):
    client, engine, _ = archive
    game = fixture_game(1, "Radio Mix 2", BASE)
    save_completed_game_history(engine, game)
    for path in (
        HISTORY, f"{HISTORY}/{game.game_session_id}", f"{HISTORY}/{game.game_session_id}/rounds"
    ):
        for method in ("POST", "PUT", "PATCH", "DELETE"):
            assert client.request(method, path, json={}).status_code == 405
    for suffix in ("", "/rounds"):
        response = client.get(f"{HISTORY}/{UUID(int=99)}{suffix}")
        assert read(response, 404)["detail"]["code"] == "archived_game_not_found"
    assert client.get(f"{HISTORY}/bad-uuid").status_code == 422
    assert get_completed_game_history(engine, game.game_session_id) == game


def test_archived_views_survive_catalog_and_configuration_changes(archive, monkeypatch):
    client, engine, music = archive
    song = music / "Neon Harbour - Your City Lights.mp3"
    write_test_mp3(song)
    song.write_bytes(song.read_bytes() * 140)
    reconcile_catalog(engine, music)
    (track,) = list_tracks(engine)
    playlist = create(client, "Friday Night Mix", tracks=[track.track_id])["playlist"]
    playlist_path = f"{PLAYLISTS}/{playlist['playlist_id']}"
    game = fixture_game(1, "Friday Night Mix", BASE, mixed=True)
    game = replace(
        game,
        selected_playlists=(replace(game.selected_playlists[0], playlist_id=playlist["playlist_id"]),),
        deck_entries=(replace(game.deck_entries[0], track_id=track.track_id), *game.deck_entries[1:]),
    )
    save_completed_game_history(engine, game)
    paths = (HISTORY, f"{HISTORY}/{game.game_session_id}", f"{HISTORY}/{game.game_session_id}/rounds")

    def read_views():
        return tuple(read(client.get(path)) for path in paths)

    expected = read_views()
    edit = read(client.get(playlist_path))
    read(save(client, playlist_path, edit, "Renamed Mix", tracks=[track.track_id]))
    assert read_views() == expected
    selection = {"operation": "delete", "track_ids": [track.track_id]}
    read(apply(client, selection, confirm_mutation(client, selection)))
    impact = read(client.get(f"{playlist_path}/deletion-impact"))
    read(client.post(f"{playlist_path}/delete", json={"confirmed_fingerprint": impact["fingerprint"]}))
    assert read_views() == expected

    checkpoint = pause_progress(monkeypatch, ReconciliationPhase.DATABASE_UPDATE)
    read(client.post("/api/admin/maintenance/reconcile"), 202)
    try:
        checkpoint.wait()
        assert read_views() == expected
    finally:
        checkpoint.release.set()
    assert wait_finished(client)["state"] == "succeeded"

    checkpoint = pause_progress(monkeypatch, ReconciliationPhase.DATABASE_UPDATE)
    read(start(client), 202)
    try:
        checkpoint.wait()
        settings_path = "/api/admin/playback-scoring"
        settings = read(client.get(settings_path))
        read(client.put(settings_path, json={
            "fingerprint": settings["fingerprint"],
            "values": settings["values"] | {"playback_duration_seconds": "55", "artist_base_score": "25"},
        }))
        assert read_views() == expected
    finally:
        checkpoint.release.set()
    assert wait_finished(client)["state"] == "succeeded"

    (fresh_track,) = list_tracks(engine)
    current = create(client, "Play Now", tracks=[fresh_track.track_id])["playlist"]
    with client.websocket_connect("/ws") as socket:
        assert command(socket, "establish_identity")["ok"]
        assert command(socket, "create_game", display_name="Current Songmaster")["ok"]
        assert read_views() == expected
        assert command(socket, "select_playlist", playlist_id=current["playlist_id"])["ok"]
        assert command(socket, "set_audio_preference", audio_enabled=True)["ok"]
        assert command(socket, "set_audio_capability", browser_audio_usable=True)["ok"]
        assert command(socket, "start_game")["ok"]
        assert command(socket, "play_song")["ok"]
        assert read_views() == expected
    assert get_completed_game_history(engine, game.game_session_id) == game
