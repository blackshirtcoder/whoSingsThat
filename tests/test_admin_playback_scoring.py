"""Playback and Scoring HTTP validation, transactions, and game admission."""

from concurrent.futures import ThreadPoolExecutor
from threading import Event

import pytest
from sqlalchemy import event
from test_admin_api import client as shared_client
from test_maintenance_operations import command

admin_client = shared_client

PATH = "/api/admin/playback-scoring"
DEFAULTS = {
    "playback_offset_seconds": "30",
    "playback_duration_seconds": "30",
    "speed_bonus_plateau_percent": "10",
    "artist_base_score": "20",
    "title_base_score": "20",
    "both_base_score": "60",
    "neither_base_score": "0",
    "maximum_score_multiplier": "3",
}
CUSTOM = {
    "playback_offset_seconds": "0",
    "playback_duration_seconds": "41",
    "speed_bonus_plateau_percent": "12.3456789",
    "artist_base_score": "0",
    "title_base_score": "31",
    "both_base_score": "0",
    "neither_base_score": "-11",
    "maximum_score_multiplier": "1.125000000000000001",
}


def save(admin_client, original, values):
    return admin_client.put(PATH, json={"fingerprint": original["fingerprint"], "values": values})


@pytest.mark.parametrize(("field", "value", "wording"), [
    ("playback_offset_seconds", "-1", "whole number of seconds"),
    ("playback_duration_seconds", "0", "Playback duration must be greater than zero."),
    ("playback_duration_seconds", "1.5", "Playback duration must be a whole number of seconds."),
    ("playback_duration_seconds", "1" + "0" * 309, "Enter a smaller number of seconds."),
    ("playback_duration_seconds", "9007199254740992", "Enter a smaller number of seconds."),
    ("playback_offset_seconds", "9223372036854775807", "Enter a smaller number of seconds."),
    ("playback_offset_seconds", "9223372036854775808", "Enter a smaller number of seconds."),
    ("speed_bonus_plateau_percent", "100.001", "from 0 to 100 percent"),
    ("speed_bonus_plateau_percent", "NaN", "Enter a number from 0 to 100"),
    ("speed_bonus_plateau_percent", "1_0", "Enter a number from 0 to 100"),
    ("artist_base_score", "-1", "a whole number, zero or more"),
    ("artist_base_score", "2147483648", "a whole number from 0 to 2,147,483,647"),
    ("title_base_score", "1.25", "a whole number, zero or more"),
    ("both_base_score", "1e2", "a whole number, zero or more"),
    ("neither_base_score", "-2147483648", "to 0"),
    ("neither_base_score", "1", "to 0"),
    ("neither_base_score", "-1.5", "negative integer"),
    ("maximum_score_multiplier", "Infinity", "a number of at least 1"),
    ("maximum_score_multiplier", "0.999999999", "a number from 1 to 2,147,483,647"),
    ("maximum_score_multiplier", "1.0000000000000000001", "18 digits after the decimal point"),
    ("maximum_score_multiplier", "4000", "Lower the multiplier or base points."),
])
def test_invalid_field_rejects_both_sections(admin_client, field, value, wording):
    original = admin_client.get(PATH).json()
    response = save(admin_client, original, CUSTOM | {field: value})
    assert response.status_code == 422, response.text
    assert wording in response.json()["detail"]["field_errors"][field]
    assert admin_client.get(PATH).json() == original


def test_boundary_values_and_stale_save(admin_client):
    original = admin_client.get(PATH).json()
    assert original["values"] == DEFAULTS
    assert not original["field_errors"]
    boundary = CUSTOM | {
        "playback_duration_seconds": "1",
        "speed_bonus_plateau_percent": "100",
        "neither_base_score": "-2147483647",
        "artist_base_score": "2147483647",
        "title_base_score": "0",
        "both_base_score": "1",
        "maximum_score_multiplier": "1.0",
    }
    assert save(admin_client, original, boundary).json() == {"saved": True}
    stale = save(admin_client, original, CUSTOM)
    assert stale.status_code == 409
    assert "Reopen Playback and Scoring" in stale.json()["detail"]["message"]
    assert admin_client.get(PATH).json()["values"] == boundary


def test_failure_in_second_write_rolls_back_factory_and_allows_retry(admin_client):
    engine = admin_client.app.state.database_engine
    with engine.begin() as connection:
        connection.exec_driver_sql("""
            CREATE TRIGGER fail_scoring BEFORE UPDATE ON scoring_configuration
            BEGIN SELECT RAISE(ABORT, 'injected scoring update failure'); END
        """)
    original = admin_client.get(PATH).json()
    assert save(admin_client, original, CUSTOM).status_code == 500
    assert admin_client.get(PATH).json() == original
    with engine.begin() as connection:
        connection.exec_driver_sql("DROP TRIGGER fail_scoring")
    assert save(admin_client, original, CUSTOM).status_code == 200
    assert admin_client.get(PATH).json()["values"] == CUSTOM


def test_game_creation_and_editor_read_during_uncommitted_save(admin_client):
    original = admin_client.get(PATH).json()
    started, release = Event(), Event()
    engine = admin_client.app.state.database_engine

    def pause_after_factory(_connection, _cursor, statement, *_):
        if statement.startswith("INSERT INTO playback_preferences"):
            started.set()
            assert release.wait(10), "writer was not released"

    event.listen(engine, "after_cursor_execute", pause_after_factory)
    with ThreadPoolExecutor(max_workers=1) as pool, admin_client.websocket_connect("/ws") as host:
        assert command(host, "establish_identity")["ok"]
        pending = pool.submit(save, admin_client, original, CUSTOM)
        try:
            assert started.wait(5)
            assert admin_client.get(PATH).json() == original
            assert command(host, "create_game", display_name="Host")["ok"]
            game = admin_client.app.state.game_controller.game_engine.active_game
            assert game.scoring_configuration.artist_base_score == 20
            assert game.scoring_configuration.title_base_score == 20
            assert game.scoring_configuration.both_base_score == 60
            assert game.scoring_configuration.maximum_score_multiplier == 3
        finally:
            release.set()
        assert pending.result(timeout=5).status_code == 200
        assert admin_client.get(PATH).json()["values"] == CUSTOM
        assert game.scoring_configuration.artist_base_score == 20


def test_factory_invalid_seconds_are_editable_and_repairable(admin_client):
    database = admin_client.app.state.database_engine
    with database.begin() as connection:
        connection.exec_driver_sql("""
            UPDATE playback_preferences SET playback_duration_seconds = '9223372036854775808'
            WHERE kind = 'factory'
        """)
    original = admin_client.get(PATH).json()
    assert original["values"]["playback_duration_seconds"] == "9223372036854775808"
    assert "playback_duration_seconds" in original["field_errors"]
    maximum = "9007199254740991"
    repaired = original["values"] | {
        "playback_duration_seconds": maximum, "playback_offset_seconds": maximum,
    }
    assert save(admin_client, original, repaired).json() == {"saved": True}
    assert admin_client.get(PATH).json()["field_errors"] == {}
    factory = admin_client.get("/api/playback-factory-defaults")
    assert factory.json()["playback_offset_seconds"] == int(maximum)
    assert factory.json()["playback_duration_seconds"] == int(maximum)
