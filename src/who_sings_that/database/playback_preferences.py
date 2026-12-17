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


PLAYBACK_FIELDS = (
    "playback_offset_seconds", "playback_duration_seconds", "speed_bonus_plateau_percent"
)


def parse_playback_preferences(values: dict[str, str]) -> GameSettings:
    seconds = []
    for field, label in zip(PLAYBACK_FIELDS[:2], ("Playback offset", "Playback duration"), strict=True):
        value = values[field]
        if isinstance(value, str) and re.fullmatch(r"[0-9]+", value.strip()):
            try:
                seconds.append(int(value.strip().lstrip("0") or "0"))
                continue
            except ValueError:
                pass
        raise InvalidGameSettingsError(f"{label} must be a whole number of seconds.", field=field)

    field = PLAYBACK_FIELDS[2]
    value = values[field]
    if not isinstance(value, str) or not re.fullmatch(
        r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?", value.strip()
    ):
        raise InvalidGameSettingsError("Enter a number from 0 to 100 for the speed bonus plateau.", field=field)
    try:
        plateau = Decimal(value.strip())
    except InvalidOperation as error:
        raise InvalidGameSettingsError(
            "Enter a number from 0 to 100 for the speed bonus plateau.", field=field
        ) from error
    return GameEngine.validate_game_settings(GameSettings(*seconds, plateau))


def load_playback_preferences(
    engine: Engine, kind: Literal["remembered", "factory"]
) -> GameSettings:
    try:
        with Session(engine) as session:
            row = session.get(PlaybackPreferenceRow, kind)
            if row is not None:
                return parse_playback_preferences(
                    {field: getattr(row, field) for field in PLAYBACK_FIELDS}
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
    settings = GameEngine.validate_game_settings(settings)
    values = {field: str(getattr(settings, field)) for field in PLAYBACK_FIELDS}
    try:
        with Session(engine) as session, session.begin():
            session.execute(
                insert(PlaybackPreferenceRow)
                .values(kind="remembered", **values)
                .on_conflict_do_update(index_elements=["kind"], set_=values)
            )
    except SQLAlchemyError as error:
        raise PlaybackPreferencesError("Could not save playback preferences.") from error
