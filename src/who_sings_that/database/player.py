"""Read-only source resolution and per-listener recording updates."""

import time
from string import ascii_lowercase, ascii_uppercase

from sqlalchemy.orm import Session

from who_sings_that.catalog.order import fold, natural

from .catalog import list_tracks, read_stored_track
from .playlist_composition import resolve_playlist

RETENTION_MS = 30 * 86400 * 1000


def collection(track):
    name, separator, _ = track.relative_path.partition("/")
    return name if separator else None


def eligible(engine):
    return [t for t in list_tracks(engine) if t.is_catalog_eligible]


def artists(tracks):
    return sorted({t.artist for t in tracks}, key=lambda a: (natural(a), a))


def groups(tracks):
    result = {letter: [] for letter in "#" + ascii_uppercase}
    for artist in artists(tracks):
        first = fold(artist)[:1]
        result[first.upper() if first and first in ascii_lowercase else "#"].append(
            artist
        )
    return result


def song_order(t):
    return natural(t.artist), t.artist, natural(t.title), t.title, t.track_id


def source(engine, kind, value):
    if kind == "playlist":
        tracks = resolve_playlist(engine, value).tracks
    elif kind == "artist":
        tracks = [t for t in eligible(engine) if t.artist == value]
    elif kind == "collection":
        tracks = [t for t in eligible(engine) if collection(t) == value]
    else:
        raise ValueError("Unknown source")
    return sorted((t for t in tracks if t.is_catalog_eligible), key=song_order)


def recording(track, stats=None):
    return {
        "track_id": str(track.track_id),
        "artist": track.artist,
        "title": track.title,
        "duration_seconds": track.duration_seconds,
        "release_year": track.release_year,
        "sung_language": track.sung_language,
        "artist_country": track.artist_country,
        "rating": stats.rating if stats else "unrated",
        "play_count": stats.play_count if stats else 0,
        "last_heard_ms": stats.last_heard_ms if stats else None,
    }


def recordings(engine, listener, tracks):
    with engine.connect() as db:
        stats = {
            r.track_id: r
            for r in db.exec_driver_sql(
                "SELECT * FROM personal_tracks WHERE listener=?", (listener,)
            )
        }
    return [recording(t, stats.get(t.track_id)) for t in tracks]


def update(engine, listener, track_id, *, rating=None, play=None):
    with Session(engine) as session, session.begin():
        sql = session.connection().exec_driver_sql
        sql("BEGIN IMMEDIATE")
        track = read_stored_track(session, track_id)
        if not track or not track.is_catalog_eligible:
            raise LookupError
        key = (listener, track_id)
        sql(
            "INSERT INTO personal_tracks(listener,track_id) VALUES (?,?) ON CONFLICT DO NOTHING",
            key,
        )
        if rating is not None:
            sql(
                "UPDATE personal_tracks SET rating=? WHERE listener=? AND track_id=?",
                (rating, *key),
            )
        elif play is not None:
            now = time.time_ns() // 1_000_000
            cutoff = now - RETENTION_MS
            heard = int(play.occurrence[:13])
            if not cutoff <= heard <= now + 60_000:
                raise ValueError("Occurrence expired or clock incorrect.")
            # The qualification timestamp is part of the immutable retry key.
            sql("DELETE FROM play_receipts WHERE occurrence<?", (str(cutoff),))
            existing = sql(
                "SELECT track_id FROM play_receipts WHERE listener=? AND occurrence=?",
                (listener, play.occurrence),
            ).scalar()
            if existing is not None and existing != track_id:
                raise ValueError("Occurrence belongs to another recording.")
            if existing is None:
                # Two restored tabs can qualify the same saved UUID at different
                # milliseconds before either receives the other's storage event.
                if sql(
                    """SELECT 1 FROM play_receipts
                       WHERE listener=? AND substr(occurrence,15)=? LIMIT 1""",
                    (listener, play.occurrence[14:]),
                ).first():
                    raise ValueError("Occurrence already has a qualification time.")
                threshold = sql(
                    "SELECT threshold_seconds FROM player_settings"
                ).scalar_one()
                if track.duration_seconds < threshold:
                    qualifies = (
                        play.completed
                        and play.played_seconds >= 0.9 * track.duration_seconds
                    )
                else:
                    qualifies = play.played_seconds >= threshold
                if not qualifies:
                    raise ValueError("Insufficient playback.")
                sql(
                    "INSERT INTO play_receipts VALUES (?,?,?)",
                    (listener, play.occurrence, track_id),
                )
                sql(
                    """UPDATE personal_tracks SET play_count=play_count+1,
                    last_heard_ms=max(coalesce(last_heard_ms,0),?)
                    WHERE listener=? AND track_id=?""",
                    (heard, *key),
                )
        return recording(
            track,
            sql(
                "SELECT * FROM personal_tracks WHERE listener=? AND track_id=?", key
            ).one(),
        )
