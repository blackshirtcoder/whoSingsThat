"""Read and validate the installation's persisted scoring rules."""

import re
from decimal import Decimal

from sqlalchemy import Engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from who_sings_that.domain.scoring import InvalidScoringValue, ScoringConfiguration

from .models import ScoringConfigurationRow

BASE_SCORE_FIELDS = ("artist_base_score", "title_base_score", "both_base_score")
MULTIPLIER_FIELD = "maximum_score_multiplier"
SCORING_FIELDS = (*BASE_SCORE_FIELDS, MULTIPLIER_FIELD)


class ScoringConfigurationError(RuntimeError):
    """A new game cannot use the stored scoring rules."""


def parse_scoring_configuration(values: dict[str, str]) -> ScoringConfiguration:
    bases = []
    for field in BASE_SCORE_FIELDS:
        value = values[field]
        if not isinstance(value, str) or not re.fullmatch(r"[0-9]+", value):
            raise InvalidScoringValue(field, "must be a whole number, zero or more.")
        digits = value.lstrip("0") or "0"
        if len(digits) > 10:
            raise InvalidScoringValue(field, "is too large. Enter a smaller number of points.")
        bases.append(int(digits))

    maximum = values[MULTIPLIER_FIELD]
    if not isinstance(maximum, str) or not re.fullmatch(r"[0-9]+(?:\.[0-9]+)?", maximum):
        raise InvalidScoringValue(MULTIPLIER_FIELD, "must be a number of at least 1, such as 1 or 2.5.")
    return ScoringConfiguration(*bases, Decimal(maximum))


def load_scoring_configuration(engine: Engine) -> ScoringConfiguration:
    try:
        with Session(engine) as session:
            row = session.get(ScoringConfigurationRow, 1)
            if row is None:
                raise ScoringConfigurationError("Missing scoring_configuration row.")

            return parse_scoring_configuration({field: getattr(row, field) for field in SCORING_FIELDS})
    except ValueError as error:
        raise ScoringConfigurationError(f"Invalid scoring_configuration. {error}") from error
    except SQLAlchemyError as error:
        raise ScoringConfigurationError("Could not read scoring_configuration.") from error
