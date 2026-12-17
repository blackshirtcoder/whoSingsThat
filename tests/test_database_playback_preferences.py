from decimal import Decimal
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import text

from who_sings_that.database import create_sqlite_engine, upgrade_database
from who_sings_that.database.engine import sqlite_url
from who_sings_that.database.playback_preferences import (
    load_playback_preferences,
    save_remembered_playback_preferences,
)
from who_sings_that.domain import GameSettings
from who_sings_that.web import ServerSettings, create_app


def test_migration_seeds_both_rows_and_preserves_custom_values(tmp_path: Path) -> None:
    path = tmp_path / "existing.sqlite3"
    config = Config("alembic.ini")
    config.set_main_option("sqlalchemy.url", sqlite_url(path).render_as_string())
    command.upgrade(config, "0003_create_completed_game_history")
    engine = create_sqlite_engine(path)
    try:
        with engine.begin() as connection:
            connection.execute(text("CREATE TABLE legacy_data (value TEXT)"))
            connection.execute(text("INSERT INTO legacy_data VALUES ('keep')"))
        upgrade_database(path)
        assert load_playback_preferences(engine, "remembered") == GameSettings()
        assert load_playback_preferences(engine, "factory") == GameSettings()
        with engine.begin() as connection:
            assert connection.execute(text("SELECT value FROM legacy_data")).scalar_one() == "keep"
            connection.execute(text("""
                UPDATE playback_preferences
                SET playback_offset_seconds = '45', playback_duration_seconds = '20',
                    speed_bonus_plateau_percent = '8.5'
                WHERE kind = 'factory'
            """))
        save_remembered_playback_preferences(engine, GameSettings(2**53 - 1, 15, Decimal("3.75")))
        upgrade_database(path)
        assert load_playback_preferences(engine, "factory") == GameSettings(45, 20, Decimal("8.5"))
        assert load_playback_preferences(engine, "remembered") == GameSettings(2**53 - 1, 15, Decimal("3.75"))
    finally:
        engine.dispose()


@pytest.mark.parametrize("corrupt", [
    "DELETE FROM playback_preferences",
    "UPDATE playback_preferences SET playback_duration_seconds = '0'",
    "UPDATE playback_preferences SET playback_offset_seconds = '9007199254740992'",
    "UPDATE playback_preferences SET playback_duration_seconds = '9223372036854775808'",
    "UPDATE playback_preferences SET playback_duration_seconds = '1' || printf('%0310d', 0)",
    "UPDATE playback_preferences SET speed_bonus_plateau_percent = 'NaN'",
    "UPDATE playback_preferences SET playback_offset_seconds = '3.5'",
])
def test_invalid_factory_values_fail_safely_and_remembered_values_recover(
    tmp_path: Path, corrupt: str
) -> None:
    settings = ServerSettings(database_path=tmp_path / "fresh.sqlite3")
    app = create_app(settings)
    with TestClient(app) as client:
        response = client.get("/api/playback-factory-defaults")
        assert response.headers["Cache-Control"] == "no-store"
        assert response.json() == {
            "playback_offset_seconds": 30,
            "playback_duration_seconds": 30,
            "speed_bonus_plateau_percent": "10",
        }
        engine = app.state.database_engine
        with engine.begin() as connection:
            connection.execute(text(corrupt))
        assert client.get("/api/playback-factory-defaults").status_code == 503
        assert load_playback_preferences(engine, "remembered") == GameSettings()
        saved = GameSettings(40, 21, Decimal("19.2"))
        save_remembered_playback_preferences(engine, saved)
        assert load_playback_preferences(engine, "remembered") == saved
        assert client.get("/api/playback-factory-defaults").status_code == 503
