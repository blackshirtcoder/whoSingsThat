"""Optional local musicMetadata lookups after catalog reconciliation."""

import logging
from collections.abc import Callable
from contextlib import closing, contextmanager
from dataclasses import dataclass, replace
from functools import partial
from importlib.util import module_from_spec, spec_from_file_location
from itertools import batched
from pathlib import Path
from time import monotonic

from sqlalchemy import Engine

_LOG = logging.getLogger(__name__)
PROVIDER = Path("/opt/musicMetadata")
COLLECTIONS = {
    "Rock": "rock",
    "Country": "country",
    "BigBand & Jazz (mine)": "bigBand",
    "Ragtime": "ragtime",
}


@contextmanager
def open_lookup():
    # Load only the trusted local module, without changing the server's import path.
    spec = spec_from_file_location("lookupSong", PROVIDER / "lookupSong.py")
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    with closing(module.openDb(PROVIDER / "musicbrainz.sqlite")) as db:
        yield partial(module.lookupSong, db)


@dataclass(frozen=True, slots=True)
class MetadataStats:
    total: int = 0
    processed: int = 0
    updated: int = 0
    failed: int = 0
    skipped: int = 0
    incomplete: int = 0
    interrupted: bool = False
    canceled: bool = False
    lookups_at_least_30s: int = 0


_UPDATE = """
    UPDATE tracks
    SET release_year = coalesce(release_year, ?),
        sung_language = coalesce(sung_language, ?),
        artist_country = coalesce(artist_country, ?)
    WHERE track_id = ? AND artist = ? AND title = ? AND relative_path = ?
"""


def _lookup_values(lookup, row):
    result = lookup(
        artist=row.artist,
        title=row.title,
        collection=COLLECTIONS[row.relative_path.partition("/")[0]],
    )
    return result["year"], result["sungLanguage"], result["artistCountry"]


def populate_metadata(
    engine: Engine,
    on_progress: Callable[[MetadataStats], None] | None = None,
    is_cancelled: Callable[[], bool] | None = None,
) -> MetadataStats:
    """Retry incomplete rows. A failed enrichment never rolls back the catalog."""
    stats = MetadataStats()
    try:
        with engine.connect() as connection:
            rows = connection.exec_driver_sql(f"""
                SELECT track_id, artist, title, relative_path,
                       release_year, sung_language, artist_country
                FROM tracks
                WHERE substr(relative_path, 1, instr(relative_path, '/') - 1)
                      IN ({", ".join("?" for _ in COLLECTIONS)})
                  AND (release_year IS NULL OR sung_language IS NULL OR artist_country IS NULL)
                ORDER BY artist, title, track_id
            """, tuple(COLLECTIONS)).all()
        if not rows:
            return stats
        stats = MetadataStats(total=len(rows), incomplete=len(rows))
        with open_lookup() as lookup:
            for batch in batched(rows, 25):
                changes = []
                completed = 0
                for row in batch:
                    if on_progress:
                        on_progress(stats)
                    if is_cancelled and is_cancelled():
                        stats = replace(stats, canceled=True)
                        break
                    stats = replace(stats, processed=stats.processed + 1)
                    if not (row.artist or "").strip() or not (row.title or "").strip():
                        stats = replace(stats, skipped=stats.skipped + 1)
                        continue
                    started = monotonic()
                    try:
                        values = _lookup_values(lookup, row)
                    except Exception:  # noqa: BLE001 - isolate external provider failures
                        if not stats.failed:
                            _LOG.error(
                                "Metadata lookup failed for track %s", row.track_id
                            )
                        stats = replace(stats, failed=stats.failed + 1)
                        continue
                    finally:
                        # Includes local I/O. The provider handles network timeouts internally.
                        if monotonic() - started >= 30:
                            stats = replace(
                                stats, lookups_at_least_30s=stats.lookups_at_least_30s + 1
                            )
                    current = (row.release_year, row.sung_language, row.artist_country)
                    merged = tuple(
                        old if old is not None else new
                        for old, new in zip(current, values)
                    )
                    if merged != current:
                        changes.append(
                            (
                                *merged,
                                row.track_id,
                                row.artist,
                                row.title,
                                row.relative_path,
                            )
                        )
                        if None not in merged:
                            completed += 1
                # Never hold the catalog write lock during slow provider reads.
                if changes:
                    with engine.begin() as connection:
                        updated = connection.exec_driver_sql(_UPDATE, changes).rowcount
                    stats = replace(
                        stats,
                        updated=stats.updated + updated,
                        incomplete=stats.incomplete - completed,
                    )
                if stats.canceled:
                    break
    except Exception:  # noqa: BLE001 - catalog commit already succeeded
        _LOG.exception("Metadata population stopped after catalog commit")
        return replace(stats, interrupted=True)
    return stats
