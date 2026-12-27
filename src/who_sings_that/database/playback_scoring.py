"""Read and conditionally save both administrative settings sections."""

from dataclasses import dataclass
from hashlib import sha256

from sqlalchemy import Engine
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.orm import Session

from who_sings_that.domain import InvalidGameSettingsError
from who_sings_that.domain.scoring import InvalidScoringValue

from .models import PlaybackPreferenceRow, ScoringConfigurationRow
from .playback_preferences import PLAYBACK_FIELDS, parse_playback_preferences
from .scoring_configuration import SCORING_FIELDS, parse_scoring_configuration


class PlaybackScoringConflictError(RuntimeError):
    """The persisted settings no longer match the editor's original values."""


@dataclass(frozen=True)
class PlaybackScoringState:
    values: dict[str, str]
    fingerprint: str
    field_errors: dict[str, str]


def _read_rows(session: Session) -> tuple[tuple, tuple]:
    factory = session.get(PlaybackPreferenceRow, "factory")
    scoring = session.get(ScoringConfigurationRow, 1)
    return (
        () if factory is None else tuple(getattr(factory, field) for field in PLAYBACK_FIELDS),
        () if scoring is None else tuple(getattr(scoring, field) for field in SCORING_FIELDS),
    )


def _fingerprint(rows: tuple[tuple, tuple]) -> str:
    # Include row presence and raw SQLite types, even if a value cannot be parsed.
    return sha256(repr(rows).encode("utf-8")).hexdigest()


def _validate(values: dict[str, str]) -> dict[str, str]:
    errors = {}
    try:
        parse_playback_preferences(values)
    except InvalidGameSettingsError as error:
        errors[error.field] = str(error)

    try:
        parse_scoring_configuration(values)
    except InvalidScoringValue as error:
        label = {
            "artist_base_score": "Artist base points",
            "title_base_score": "Title base points",
            "neither_base_score": "Neither points",
            "both_base_score": "Both base points",
            "maximum_score_multiplier": "Maximum speed multiplier",
        }[error.field]
        errors[error.field] = f"{label} {error.reason.rstrip('.')}."
    return errors


def read_playback_scoring(engine: Engine) -> PlaybackScoringState:
    with Session(engine) as session, session.begin():
        # sqlite3's legacy transaction mode does not start a read transaction on SELECT.
        session.connection().exec_driver_sql("BEGIN")
        rows = _read_rows(session)
    values = {
        field: row[index] if row and isinstance(row[index], str) else ""
        for fields, row in zip((PLAYBACK_FIELDS, SCORING_FIELDS), rows, strict=True)
        for index, field in enumerate(fields)
    }
    return PlaybackScoringState(values, _fingerprint(rows), _validate(values))


def save_playback_scoring(
    engine: Engine, expected_fingerprint: str, values: dict[str, str]
) -> dict[str, str]:
    values = {field: value.strip() for field, value in values.items()}

    with Session(engine) as session, session.begin():
        # Acquire the writer reservation before comparing either row.
        session.connection().exec_driver_sql("BEGIN IMMEDIATE")
        if _fingerprint(_read_rows(session)) != expected_fingerprint:
            raise PlaybackScoringConflictError(
                "The saved settings changed. Reopen Playback and Scoring to load the current values."
            )
        if errors := _validate(values):
            return errors
        for model, key, value, fields in (
            (PlaybackPreferenceRow, "kind", "factory", PLAYBACK_FIELDS),
            (ScoringConfigurationRow, "id", 1, SCORING_FIELDS),
        ):
            changes = {field: values[field] for field in fields}
            session.execute(
                insert(model).values({key: value, **changes})
                .on_conflict_do_update(index_elements=[key], set_=changes)
            )
    return {}
