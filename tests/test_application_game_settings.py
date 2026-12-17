from collections.abc import Iterator
from dataclasses import replace
from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import Engine, text

from who_sings_that.application import (
    CancelGameRequest,
    CreateGameRequest,
    CurrentConnectionRequest,
    EndGameRequest,
    GameController,
    SetGameSettingsRequest,
)
from who_sings_that.database import (
    create_sqlite_engine,
    get_completed_game_history,
)
from who_sings_that.database.initialize import initialize_database
from who_sings_that.database.migration import open_database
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
    initialize_database(database_path)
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
            CreateGameRequest("songmaster-token", None, "connection-1")
        )
        assert next_game.settings == accepted
    finally:
        await controller.stop()

    database_path = Path(database_engine.url.database)
    reopened = open_database(database_path)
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


@pytest.mark.asyncio
async def test_repair_legacy_seconds_and_archive_maximum_accepted_settings(
    storage: tuple[Engine, Path],
) -> None:
    database, music_root = storage
    with database.begin() as connection:
        connection.exec_driver_sql("""
            UPDATE playback_preferences SET playback_offset_seconds = '9223372036854775808'
            WHERE kind = 'remembered'
        """)
    maximum = 2**53 - 1
    accepted = GameSettings(maximum, maximum)
    controller = GameController(database, music_root)
    await controller.start()
    try:
        game = await controller.submit_request(
            CreateGameRequest("sm", "Songmaster", "sm-a")
        )
        assert game.settings == GameSettings()
        before = controller.latest_projection
        for rejected in (maximum + 1, 2**63 - 1, 2**63):
            for field in ("playback_offset_seconds", "playback_duration_seconds"):
                proposed = replace(GameSettings(), **{field: rejected})
                with pytest.raises(InvalidGameSettingsError) as error:
                    await controller.submit_request(
                        SetGameSettingsRequest(game.game_session_id, "sm", proposed)
                    )
                assert error.value.field == field
                assert controller.latest_projection is before
        warning = await controller.submit_request(
            SetGameSettingsRequest(game.game_session_id, "sm", accepted)
        )
        assert warning.confirmations_required == ("long_offset",)
        result = await controller.submit_request(
            SetGameSettingsRequest(game.game_session_id, "sm", accepted, ("long_offset",))
        )
        assert result.applied
        assert load_playback_preferences(database, "remembered") == accepted

        await controller.submit_request(EndGameRequest(game.game_session_id, "sm"))
        archived = get_completed_game_history(database, game.game_session_id)
        assert archived == game.completed_game_history
        assert archived.playback_offset_seconds == archived.playback_duration_seconds == maximum
        assert controller.is_running
    finally:
        await controller.stop()
