"""Database state reviewed before a catalog rebuild."""

from dataclasses import dataclass
from hashlib import sha256

from sqlalchemy import Engine
from sqlalchemy.orm import Session

from who_sings_that.database.models import (
    CatalogMaintenanceStateRow,
    CatalogProblemPathRow,
    CatalogProblemRow,
    CatalogProblemTrackRow,
    PlaylistInclusionRow,
    PlaylistRow,
    PlaylistTrackRow,
    TrackRow,
)

_REVIEWED_TABLES = (
    TrackRow.__table__,
    PlaylistRow.__table__,
    CatalogProblemRow.__table__,
    PlaylistTrackRow.__table__,
    PlaylistInclusionRow.__table__,
    CatalogProblemTrackRow.__table__,
    CatalogProblemPathRow.__table__,
    CatalogMaintenanceStateRow.__table__,
)


@dataclass(frozen=True, slots=True)
class RebuildConfirmation:
    songs: int
    playlists: int
    problems: int
    fingerprint: str


def read_rebuild_confirmation(engine: Engine) -> RebuildConfirmation:
    with Session(engine) as session:
        session.connection().exec_driver_sql("BEGIN")
        return read_rebuild_state(session)


def read_rebuild_state(session: Session) -> RebuildConfirmation:
    digest = sha256()
    counts = []
    connection = session.connection()
    for table in _REVIEWED_TABLES:
        # Read raw SQLite values, including stored JSON, without interpretation.
        statement = table.select().order_by(*table.primary_key.columns)
        digest.update(table.name.encode("utf-8") + b"\n")
        count = 0
        with connection.exec_driver_sql(str(statement.compile(connection))) as rows:
            for row in rows:
                digest.update(repr(tuple(row)).encode("utf-8") + b"\n")
                count += 1
        counts.append(count)
    return RebuildConfirmation(*counts[:3], digest.hexdigest())
