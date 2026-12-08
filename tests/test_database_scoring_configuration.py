from decimal import Decimal
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from starlette.testclient import WebSocketTestSession

from who_sings_that.database import create_sqlite_engine, upgrade_database
from who_sings_that.database.scoring_configuration import (
    ScoringConfigurationError,
    load_scoring_configuration,
)
from who_sings_that.domain.scoring import ScoringConfiguration
from who_sings_that.web import ServerSettings, create_app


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


def test_factory_playback_restore_and_restart_preserve_developer_scores(tmp_path: Path) -> None:
    settings = ServerSettings(database_path=tmp_path / "scoring.sqlite3")
    upgrade_database(settings.database_path)
    database = create_sqlite_engine(settings.database_path)
    with database.begin() as connection:
        row = connection.execute(text("SELECT * FROM scoring_configuration")).mappings().one()
        assert dict(row) == {
            "id": 1, "artist_base_score": "20", "title_base_score": "20",
            "both_base_score": "60", "maximum_score_multiplier": "3",
        }
        connection.execute(text("""
            UPDATE scoring_configuration
            SET artist_base_score = '11', title_base_score = '17',
                both_base_score = '43', maximum_score_multiplier = '2.25'
            WHERE id = 1
        """))
        connection.execute(text("""
            UPDATE playback_preferences SET playback_offset_seconds = '19',
                playback_duration_seconds = '23', speed_bonus_plateau_percent = '12.5'
            WHERE kind = 'remembered'
        """))
    custom = ScoringConfiguration(11, 17, 43, Decimal("2.25"))
    base_points = {"artist": 11, "title": 17, "both": 43, "neither": 0}
    try:
        # The Restore button reads the factory endpoint, and Save applies its form values.
        for expected_duration in (23, 30):
            with (
                TestClient(create_app(settings)) as client,
                client.websocket_connect("/ws") as host,
            ):
                _, discovery = send(host, "establish_identity", projection="game_discovery")
                idle = discovery["scoring"]
                assert idle["base_points"] == base_points
                assert idle["maximum_multiplier"] == 2.25
                _, lobby = send(host, "create_game", projection="state_snapshot", display_name="Host")
                assert lobby["settings"]["playback_duration_seconds"] == expected_duration
                assert lobby["scoring"]["base_points"] == base_points
                assert lobby["scoring"]["maximum_multiplier"] == 2.25

                response = client.get("/api/playback-factory-defaults")
                assert response.status_code == 200
                factory = {
                    "playback_offset_seconds": 30, "playback_duration_seconds": 30,
                    "speed_bonus_plateau_percent": "10",
                }
                assert response.json() == factory
                assert load_scoring_configuration(database) == custom
                restored, _ = send(host, "set_game_settings", **{
                    **factory, "speed_bonus_plateau_percent": 10,
                })
                assert restored["applied"]
                assert restored["settings"] == factory
                assert load_scoring_configuration(database) == custom
    finally:
        database.dispose()


@pytest.mark.parametrize(("change", "error"), [
    ("DELETE FROM scoring_configuration", "Missing scoring_configuration"),
    ("UPDATE scoring_configuration SET artist_base_score = '-1'", "artist_base_score"),
    ("UPDATE scoring_configuration SET title_base_score = '1.5'", "title_base_score"),
    ("UPDATE scoring_configuration SET both_base_score = '251'", "both_base_score"),
    ("UPDATE scoring_configuration SET artist_base_score = x'3131'", "artist_base_score"),
    ("UPDATE scoring_configuration SET maximum_score_multiplier = 'NaN'", "maximum_score_multiplier"),
    ("UPDATE scoring_configuration SET maximum_score_multiplier = 'Infinity'", "maximum_score_multiplier"),
    ("UPDATE scoring_configuration SET maximum_score_multiplier = '0.99'", "maximum_score_multiplier"),
    ("UPDATE scoring_configuration SET maximum_score_multiplier = '5.01'", "maximum_score_multiplier"),
    ("UPDATE scoring_configuration SET maximum_score_multiplier = '2.001'", "maximum_score_multiplier"),
])
def test_invalid_scoring_configuration_fails_startup(tmp_path: Path, change: str, error: str) -> None:
    settings = ServerSettings(database_path=tmp_path / "scoring.sqlite3")
    upgrade_database(settings.database_path)
    database = create_sqlite_engine(settings.database_path)
    with database.begin() as connection:
        connection.execute(text(change))
    database.dispose()

    with pytest.raises(ScoringConfigurationError, match=error), TestClient(create_app(settings)):
        pytest.fail("Startup accepted invalid scoring configuration")
