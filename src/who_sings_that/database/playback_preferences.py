"""Read and write the two application-wide playback settings sets."""

import logging
import re
from decimal import Decimal, InvalidOperation
from typing import Literal

from sqlalchemy import Engine
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from who_sings_that.domain import GameEngine, GameSettings, InvalidGameSettingsError

from .models import PlaybackPreferenceRow

logger = logging.getLogger(__name__)


class PlaybackPreferencesError(RuntimeError):
    """An operational failure reading or writing playback preferences."""


def load_playback_preferences(
    engine: Engine, kind: Literal["remembered", "factory"]
) -> GameSettings:
    try:
        with Session(engine) as session:
            row = session.get(PlaybackPreferenceRow, kind)
            if row is not None:
                offset = row.playback_offset_seconds.strip()
                duration = row.playback_duration_seconds.strip()
                if re.fullmatch(r"[0-9]+", offset) and re.fullmatch(r"[0-9]+", duration):
                    return GameEngine.validate_game_settings(
                        GameSettings(
                            int(offset), int(duration), Decimal(row.speed_bonus_plateau_percent)
                        )
                    )
    except (InvalidGameSettingsError, InvalidOperation, TypeError, ValueError):
        pass
    except SQLAlchemyError as error:
        raise PlaybackPreferencesError("Could not read playback preferences.") from error

    if kind == "remembered":
        logger.warning("Remembered playback preferences are missing or invalid. Using 30/30/10.")
        return GameSettings()
    raise PlaybackPreferencesError("Factory playback defaults are missing or invalid.")


def save_remembered_playback_preferences(engine: Engine, settings: GameSettings) -> None:
    values = {
        "playback_offset_seconds": str(settings.playback_offset_seconds),
        "playback_duration_seconds": str(settings.playback_duration_seconds),
        "speed_bonus_plateau_percent": str(settings.speed_bonus_plateau_percent),
    }
    try:
        with Session(engine) as session, session.begin():
            session.execute(
                insert(PlaybackPreferenceRow)
                .values(kind="remembered", **values)
                .on_conflict_do_update(index_elements=["kind"], set_=values)
            )
    except SQLAlchemyError as error:
        raise PlaybackPreferencesError("Could not save playback preferences.") from error
