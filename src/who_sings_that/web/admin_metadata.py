"""Code lists and transactional edits for Catalog Songs."""

from datetime import date
from functools import cache
from typing import Literal, Self

import pycountry
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import Engine, bindparam, update

from who_sings_that.database.models import TrackRow


@cache
def metadata_codes() -> dict[str, dict[str, str]]:
    languages = {entry.alpha_3: entry.name for entry in pycountry.languages}
    languages.update(und="Unknown", zxx="Instrumental", mul="Multiple languages")
    countries = {
        entry.alpha_2: getattr(entry, "common_name", entry.name)
        for entry in pycountry.countries
    }
    return {"sung_language": languages, "artist_country": countries}


class MetadataValue(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    field: Literal["release_year", "sung_language", "artist_country"]
    value: str | int | None

    @model_validator(mode="after")
    def validate_value(self) -> Self:
        value = self.value
        if value is None:
            return self
        if self.field == "release_year":
            if not isinstance(value, int) or not 1000 <= value <= date.today().year:
                raise ValueError("Invalid release year")
        elif not isinstance(value, str):
            raise ValueError("Expected a code")
        elif self.field == "artist_country":
            if value not in metadata_codes()[self.field]:
                raise ValueError("Unknown country")
        else:
            codes = value.split(",")
            if (
                len(set(codes)) != len(codes)
                or any(code not in metadata_codes()[self.field] for code in codes)
                or len(codes) > 1 and {"und", "zxx"}.intersection(codes)
            ):
                raise ValueError("Invalid language combination")
        return self


class MetadataEdit(MetadataValue):
    previous: str | int | None


class MetadataTarget(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    track_id: int = Field(gt=0, le=2**63 - 1)
    previous: str | int | None


class BulkMetadataEdit(MetadataValue):
    targets: list[MetadataTarget] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_targets(self) -> Self:
        if len({target.track_id for target in self.targets}) != len(self.targets):
            raise ValueError("Duplicate recording")
        expected = int if self.field == "release_year" else str
        for target in self.targets:
            previous = target.previous
            if previous is not None and not isinstance(previous, expected):
                raise ValueError("Incorrect previous value type")
            if isinstance(previous, int) and not 1000 <= previous <= 9999:
                raise ValueError("Invalid previous year")
        return self


def save_metadata(engine: Engine, edit: MetadataValue, targets: list[MetadataTarget]) -> bool:
    """Compare each displayed value, including NULL, in one atomic SQLite write."""
    tracks = TrackRow.__table__
    column = tracks.c[edit.field]
    statement = (
        update(tracks)
        .where(tracks.c.track_id == bindparam("recording_id"),
               column.is_not_distinct_from(bindparam("previous")))
        .values({column: edit.value})
    )
    with engine.begin() as connection:
        result = connection.execute(statement, [
            {"recording_id": target.track_id, "previous": target.previous}
            for target in targets
        ])
        if result.rowcount != len(targets):
            connection.rollback()
            return False
        return True
