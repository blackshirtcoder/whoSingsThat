"""Code lists and single-cell edits for Catalog Songs."""

from datetime import date
from functools import cache
from typing import Literal, Self

import pycountry
from pydantic import BaseModel, ConfigDict, model_validator
from sqlalchemy import Engine, update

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


class MetadataEdit(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    field: Literal["release_year", "sung_language", "artist_country"]
    previous: str | int | None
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


def save_metadata(engine: Engine, track_id: int, edit: MetadataEdit) -> bool:
    """Only replace the value the editor actually saw."""
    tracks = TrackRow.__table__
    column = tracks.c[edit.field]
    with engine.begin() as connection:
        result = connection.execute(
            update(tracks)
            .where(tracks.c.track_id == track_id, column == edit.previous)
            .values({column: edit.value})
        )
        return result.rowcount == 1
