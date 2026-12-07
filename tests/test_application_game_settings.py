from collections.abc import Iterator
from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import Engine, text

from who_sings_that.application import (
    CancelGameRequest,
    CreateGameRequest,
    CurrentConnectionRequest,
    GameController,
    SetGameSettingsRequest,
)
from who_sings_that.database import (
    create_sqlite_engine,
    upgrade_database,
)
from who_sings_that.database.playback_preferences import (
    PlaybackPreferencesError,
    load_playback_preferences,
)
from who_sings_that.domain import (
    GameSettings,
    GameSettingsMutationResult,
    InvalidGameSettingsError,
)


@pytest.fixture
def storage(tmp_path: Path) -> Iterator[tuple[Engine, Path]]:
    database_path = tmp_path / "settings.sqlite3"
    upgrade_database(database_path)
    database_engine = create_sqlite_engine(database_path)
    music_root = tmp_path / "music"
    music_root.mkdir()
    yield database_engine, music_root
    database_engine.dispose()


@pytest.mark.asyncio
async def test_serialized_settings_request_updates_authoritative_projection(
    storage: tuple[Engine, Path],
) -> None:
    database_engine, music_root = storage
    controller = GameController(database_engine, music_root)
    await controller.start()
    try:
        game = await controller.submit_request(
            CreateGameRequest("songmaster-token", "Songmaster", "connection-1")
        )
        before = controller.latest_projection
        assert before is not None

        synchronized = await controller.submit_projected_request(
            CurrentConnectionRequest(
                SetGameSettingsRequest(
                    game.game_session_id,
                    "songmaster-token",
                    GameSettings(7, 42, Decimal("12.5")),
                ),
                "connection-1",
            ),
            "songmaster-token",
        )

        assert isinstance(synchronized.result, GameSettingsMutationResult)
        assert synchronized.result.applied is True
        assert synchronized.update.revision == before.revision + 1
        assert synchronized.update.public is not None
        assert synchronized.update.public.settings == {
            "playback_offset_seconds": 7,
            "playback_duration_seconds": 42,
            "speed_bonus_plateau_percent": "12.5",
        }
        assert "set_game_settings" in synchronized.recipient.recipient.available_songmaster_operations
    finally:
        await controller.stop()



@pytest.mark.asyncio
async def test_only_accepted_values_survive_discard_and_restart(
    storage: tuple[Engine, Path],
) -> None:
    database_engine, music_root = storage
    controller = GameController(database_engine, music_root)
    await controller.start()
    try:
        game = await controller.submit_request(
            CreateGameRequest("songmaster-token", "Songmaster", "connection-1")
        )
        assert game.settings == GameSettings(30, 30, Decimal(10))
        accepted = GameSettings(16, 25, Decimal("9.25"))
        await controller.submit_request(
            SetGameSettingsRequest(game.game_session_id, "songmaster-token", accepted)
        )
        before = controller.latest_projection
        unconfirmed = await controller.submit_request(
            SetGameSettingsRequest(game.game_session_id, "songmaster-token", GameSettings(121))
        )
        assert unconfirmed.applied is False
        assert unconfirmed.confirmations_required == ("long_offset",)
        assert controller.latest_projection is before
        with pytest.raises(InvalidGameSettingsError):
            await controller.submit_request(
                SetGameSettingsRequest(game.game_session_id, "songmaster-token", GameSettings(-1))
            )
        assert load_playback_preferences(database_engine, "remembered") == accepted
        assert load_playback_preferences(database_engine, "factory") == GameSettings()
        await controller.submit_request(
            CancelGameRequest(game.game_session_id, "songmaster-token")
        )
        next_game = await controller.submit_request(
            CreateGameRequest("songmaster-token", "Next", "connection-1")
        )
        assert next_game.settings == accepted
    finally:
        await controller.stop()

    database_path = Path(database_engine.url.database)
    upgrade_database(database_path)
    reopened = create_sqlite_engine(database_path)
    restarted = GameController(reopened, music_root)
    await restarted.start()
    try:
        game_after_restart = await restarted.submit_request(
            CreateGameRequest("songmaster-token", "Restarted", "connection-2")
        )
        assert game_after_restart.settings == accepted
    finally:
        await restarted.stop()
        reopened.dispose()


@pytest.mark.asyncio
async def test_failed_sqlite_write_rolls_back_live_settings_and_projection(
    storage: tuple[Engine, Path],
) -> None:
    database_engine, music_root = storage
    with database_engine.begin() as connection:
        connection.execute(text("""
            CREATE TRIGGER fail_remembered_update
            BEFORE UPDATE ON playback_preferences
            WHEN OLD.kind = 'remembered'
            BEGIN
                SELECT RAISE(ABORT, 'simulated write failure');
            END
        """))
    controller = GameController(database_engine, music_root)
    await controller.start()
    try:
        game = await controller.submit_request(
            CreateGameRequest("songmaster-token", "Songmaster", "connection-1")
        )
        before = controller.latest_projection
        request = SetGameSettingsRequest(
            game.game_session_id, "songmaster-token", GameSettings(26, 31, Decimal(15))
        )
        with pytest.raises(PlaybackPreferencesError):
            await controller.submit_request(request)
        assert game.settings == GameSettings()
        assert controller.latest_projection is before
        assert load_playback_preferences(database_engine, "remembered") == GameSettings()

        with database_engine.begin() as connection:
            connection.execute(text("DROP TRIGGER fail_remembered_update"))
        applied = await controller.submit_request(request)
        assert applied.applied
        assert game.settings == request.settings
        assert load_playback_preferences(database_engine, "remembered") == request.settings
    finally:
        await controller.stop()
