"""Load and validate developer-managed scoring rules at startup."""

import re
from decimal import Decimal

from sqlalchemy import Engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from who_sings_that.domain.scoring import ScoringConfiguration

from .models import ScoringConfigurationRow


class ScoringConfigurationError(RuntimeError):
    """The installation cannot start with the stored scoring rules."""


def load_scoring_configuration(engine: Engine) -> ScoringConfiguration:
    try:
        with Session(engine) as session:
            row = session.get(ScoringConfigurationRow, 1)
            if row is None:
                raise ScoringConfigurationError("Missing scoring_configuration row with id = 1.")

            return ScoringConfiguration(
                artist_base_score=_read_base_score(row.artist_base_score, "artist_base_score"),
                title_base_score=_read_base_score(row.title_base_score, "title_base_score"),
                both_base_score=_read_base_score(row.both_base_score, "both_base_score"),
                maximum_score_multiplier=_read_multiplier(row.maximum_score_multiplier),
            )
    except ValueError as error:
        raise ScoringConfigurationError(f"Invalid scoring_configuration. {error}.") from error
    except SQLAlchemyError as error:
        raise ScoringConfigurationError("Could not read scoring_configuration.") from error


def _read_base_score(value: str, name: str) -> int:
    if not isinstance(value, str) or re.fullmatch(r"[0-9]{1,3}", value) is None:
        raise ValueError(f"{name} must be written as one to three ASCII digits")
    return int(value)


def _read_multiplier(value: str) -> Decimal:
    if not isinstance(value, str) or re.fullmatch(r"[0-9](\.[0-9]{1,2})?", value) is None:
        raise ValueError("maximum_score_multiplier must be written as plain decimal text")
    return Decimal(value)
