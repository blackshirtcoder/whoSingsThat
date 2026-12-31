from decimal import Decimal
from pathlib import Path

import pytest
from admin_fixture import create_app
from fastapi.testclient import TestClient
from sqlalchemy import text
from starlette.testclient import WebSocketTestSession

from who_sings_that.database import create_sqlite_engine
from who_sings_that.database.initialize import initialize_database
from who_sings_that.database.scoring_configuration import (
    ScoringConfigurationError,
    load_scoring_configuration,
)
from who_sings_that.domain.scoring import ScoringConfiguration
from who_sings_that.web import ServerSettings


def send(
    socket: WebSocketTestSession, operation: str, *, projection: str | None = None, **payload: object
) -> tuple[dict, dict]:
    socket.send_json({
        "version": 1, "type": operation, "request_id": operation, "payload": payload,
    })
    result = None
    view = None
    for _ in range(10):
        message = socket.receive_json()
        if message.get("request_id") == operation:
            assert message["ok"], message
            result = message["result"]
        elif message["type"] == projection:
            view = message["payload"]
        if result is not None and (projection is None or view is not None):
            return result, view or {}
    raise AssertionError(f"Missing result or {projection} for {operation}")


def test_factory_playback_restore_lobby_snapshot_and_restart(tmp_path: Path) -> None:
    settings = ServerSettings(database_path=tmp_path / "scoring.sqlite3")
    initialize_database(settings.database_path)
    database = create_sqlite_engine(settings.database_path)
    with database.begin() as connection:
        connection.execute(text("""
            UPDATE playback_preferences SET playback_offset_seconds = '19',
                playback_duration_seconds = '23', speed_bonus_plateau_percent = '12.5'
            WHERE kind = 'remembered'
        """))
    path = "/api/admin/playback-scoring"
    expected = ScoringConfiguration(11, 17, 43, Decimal("2.25001"), -7)
    try:
        with TestClient(create_app(settings)) as client, client.websocket_connect("/ws") as host:
            send(host, "establish_identity", projection="game_discovery")
            _, lobby = send(host, "create_game", projection="state_snapshot", display_name="Host")
            original = client.get(path).json()
            new = original["values"] | {
                "playback_offset_seconds": "3",
                "playback_duration_seconds": "31",
                "speed_bonus_plateau_percent": "24.12345",
                "artist_base_score": "11",
                "title_base_score": "17",
                "both_base_score": "43",
                "neither_base_score": "-7",
                "maximum_score_multiplier": "2.25001",
            }
            committed = client.put(path, json={"fingerprint": original["fingerprint"], "values": new})
            assert committed.is_success, committed.text
            game = client.app.state.game_controller.game_engine.active_game
            assert game.scoring_configuration == ScoringConfiguration()
            assert game.settings.playback_duration_seconds == 23
            assert lobby["settings"]["playback_duration_seconds"] == 23
            with database.connect() as connection:
                assert connection.execute(text("""
                    SELECT playback_offset_seconds, playback_duration_seconds,
                           speed_bonus_plateau_percent
                    FROM playback_preferences WHERE kind = 'remembered'
                """)).one() == ("19", "23", "12.5")

            factory = client.get("/api/playback-factory-defaults").json()
            assert factory == {
                "playback_offset_seconds": 3, "playback_duration_seconds": 31,
                "speed_bonus_plateau_percent": "24.12345",
            }
            assert game.settings.playback_duration_seconds == 23
            restored, _ = send(host, "set_game_settings", **{
                **factory, "speed_bonus_plateau_percent": 24.12345,
            })
            assert restored["applied"] and restored["settings"] == factory
            assert game.scoring_configuration == ScoringConfiguration()
            assert load_scoring_configuration(database) == expected

        with TestClient(create_app(settings)) as client, client.websocket_connect("/ws") as host:
            assert client.get(path).json()["values"] == new
            send(host, "establish_identity", projection="game_discovery")
            _, lobby = send(host, "create_game", projection="state_snapshot", display_name="Next")
            assert lobby["settings"] == factory
            assert lobby["scoring"]["base_points"] == {"artist": 11, "title": 17, "both": 43, "neither": -7}
            assert lobby["scoring"]["maximum_multiplier"] == 2.25001
    finally:
        database.dispose()


@pytest.mark.parametrize(("change", "error"), [
    ("DELETE FROM scoring_configuration", "Missing scoring_configuration"),
    ("UPDATE scoring_configuration SET neither_base_score = '5'", "neither_base_score"),
    ("UPDATE scoring_configuration SET artist_base_score = '-1'", "artist_base_score"),
    ("UPDATE scoring_configuration SET title_base_score = '1.5'", "title_base_score"),
    ("UPDATE scoring_configuration SET both_base_score = '2147483648'", "both_base_score"),
    ("UPDATE scoring_configuration SET artist_base_score = x'3131'", "artist_base_score"),
    ("UPDATE scoring_configuration SET maximum_score_multiplier = 'NaN'", "maximum_score_multiplier"),
    ("UPDATE scoring_configuration SET maximum_score_multiplier = 'Infinity'", "maximum_score_multiplier"),
    ("UPDATE scoring_configuration SET maximum_score_multiplier = '0.99'", "maximum_score_multiplier"),
    ("UPDATE scoring_configuration SET maximum_score_multiplier = '500.01'", "maximum_score_multiplier"),
    ("UPDATE scoring_configuration SET maximum_score_multiplier = '2.0000000000000000001'", "maximum_score_multiplier"),
])
def test_invalid_scoring_configuration_rejects_game_creation(tmp_path: Path, change: str, error: str) -> None:
    settings = ServerSettings(database_path=tmp_path / "scoring.sqlite3")
    initialize_database(settings.database_path)
    database = create_sqlite_engine(settings.database_path)
    with database.begin() as connection:
        connection.execute(text(change))
    database.dispose()

    database = create_sqlite_engine(settings.database_path)
    try:
        with pytest.raises(ScoringConfigurationError, match=error):
            load_scoring_configuration(database)
    finally:
        database.dispose()

    with TestClient(create_app(settings)) as client, client.websocket_connect("/ws") as host:
        _, discovery = send(host, "establish_identity", projection="game_discovery")
        assert "scoring" not in discovery
        host.send_json({
            "version": 1, "type": "create_game", "request_id": "create",
            "payload": {"display_name": "Host"},
        })
        rejection = host.receive_json()
        assert rejection["error"]["code"] == "scoring_configuration_invalid"
        state = client.get("/api/admin/playback-scoring").json()
        assert state["field_errors"]
        state["values"].update(artist_base_score="0", title_base_score="7",
                               neither_base_score="0", both_base_score="23", maximum_score_multiplier="1.0")
        response = client.put("/api/admin/playback-scoring", json={
            "values": state["values"], "fingerprint": state["fingerprint"],
        })
        assert response.status_code == 200, response.text
        _, lobby = send(host, "create_game", projection="state_snapshot", display_name="Host")
        assert lobby["scoring"]["base_points"] == {"artist": 0, "title": 7, "both": 23, "neither": 0}
        assert lobby["scoring"]["maximum_multiplier"] == 1
