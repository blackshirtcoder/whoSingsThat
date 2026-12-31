"""Authenticated contracts independent of game capabilities and administration."""

from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Path, Query, Request
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, ConfigDict, Field

from who_sings_that.catalog.order import fold, natural
from who_sings_that.database import (
    get_track_by_id,
    list_resolved_playlist_summaries,
    player,
)
from who_sings_that.database.playlist_composition import PlaylistGraphIntegrityError
from who_sings_that.database.playlists import PlaylistNotFoundError

from .media import recording_response

router = APIRouter(prefix="/api/player")
TrackID = Annotated[int, Path(gt=0, le=2**63 - 1)]


class Input(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", allow_inf_nan=False)


class Preferences(Input):
    ordering: Literal["sequential", "shuffle", "lrh"]
    repeat: Literal["off", "one", "all"]
    skip_disliked: bool


class PreferenceChange(Input):
    ordering: Literal["sequential", "shuffle", "lrh"] | None = None
    repeat: Literal["off", "one", "all"] | None = None
    skip_disliked: bool | None = None


class Rating(Input):
    rating: Literal["liked", "disliked", "unrated"]


class Play(Input):
    occurrence: str = Field(
        pattern=r"^[0-9]{13}\.[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$"
    )
    played_seconds: float = Field(gt=0)
    completed: bool


@router.get("/me")
def me(request: Request):
    row = request.state.listener
    return {
        "id": row.id,
        "name": row.name,
        "administrator": bool(row.administrator),
        "threshold_seconds": row.threshold_seconds,
        "preferences": Preferences(
            ordering=row.ordering,
            repeat=row.repeat,
            skip_disliked=bool(row.skip_disliked),
        ),
    }


@router.put("/preferences")
def preferences(request: Request, body: Preferences):
    with request.app.state.database_engine.begin() as db:
        db.exec_driver_sql(
            "UPDATE listeners SET ordering=?,repeat=?,skip_disliked=? WHERE id=?",
            (body.ordering, body.repeat, body.skip_disliked, request.state.listener.id),
        )
    return body


@router.patch("/preferences")
def change_preferences(request: Request, body: PreferenceChange):
    """Leave settings changed on other devices untouched."""
    if (
        not body.model_fields_set
        or None in body.model_dump(exclude_unset=True).values()
    ):
        raise HTTPException(422)
    with request.app.state.database_engine.begin() as db:
        row = db.exec_driver_sql(
            """UPDATE listeners SET ordering=coalesce(?,ordering), repeat=coalesce(?,repeat),
               skip_disliked=coalesce(?,skip_disliked) WHERE id=?
               RETURNING ordering,repeat,skip_disliked""",
            (body.ordering, body.repeat, body.skip_disliked, request.state.listener.id),
        ).one()
    return Preferences(
        ordering=row.ordering, repeat=row.repeat, skip_disliked=bool(row.skip_disliked)
    )


@router.get("/library")
def library(request: Request):
    engine = request.app.state.database_engine
    tracks = player.eligible(engine)
    collections = {name for t in tracks if (name := player.collection(t))}
    return {
        "collections": sorted(collections, key=lambda a: (natural(a), a)),
        "artists": player.groups(tracks),
        "playlists": [
            {"id": p.playlist_id, "name": p.name}
            for p in list_resolved_playlist_summaries(engine)
            if p.resolved_track_count is not None
        ],
    }


@router.get("/search")
def search(request: Request, q: Annotated[str, Query(min_length=1, max_length=256)]):
    term = fold(q.strip())
    if not term:
        raise HTTPException(422)
    tracks = player.eligible(request.app.state.database_engine)
    songs = sorted((t for t in tracks if term in fold(t.title)), key=player.song_order)
    return {
        "artists": [a for a in player.artists(tracks) if term in fold(a)],
        "songs": [
            {"track_id": str(t.track_id), "artist": t.artist, "title": t.title}
            for t in songs
        ],
    }


@router.get("/source")
def source(
    request: Request,
    kind: Literal["artist", "collection", "playlist"],
    value: Annotated[str, Query(min_length=1)],
):
    engine = request.app.state.database_engine
    try:
        tracks = player.source(engine, kind, value)
    except PlaylistNotFoundError:
        raise HTTPException(404)
    except PlaylistGraphIntegrityError:
        raise HTTPException(409)
    return {"tracks": player.recordings(engine, request.state.listener.id, tracks)}


def track(request, track_id):
    item = get_track_by_id(request.app.state.database_engine, track_id)
    if not item or not item.is_catalog_eligible:
        raise HTTPException(404)
    return item


@router.get("/tracks/{track_id}")
def details(request: Request, track_id: TrackID):
    return player.recordings(
        request.app.state.database_engine,
        request.state.listener.id,
        [track(request, track_id)],
    )[0]


def update(request, track_id, **kwargs):
    try:
        return player.update(
            request.app.state.database_engine,
            request.state.listener.id,
            track_id,
            **kwargs,
        )
    except LookupError:
        raise HTTPException(404)
    except ValueError as error:
        raise HTTPException(422, str(error))


@router.put("/tracks/{track_id}/rating")
def rate(request: Request, track_id: TrackID, body: Rating):
    return update(request, track_id, rating=body.rating)


@router.post("/tracks/{track_id}/plays")
def credit(request: Request, track_id: TrackID, body: Play):
    return update(request, track_id, play=body)


@router.api_route("/tracks/{track_id}/media", methods=["GET", "HEAD"])
async def media(request: Request, track_id: TrackID):
    item = await run_in_threadpool(track, request, track_id)
    return await recording_response(
        request, request.app.state.settings.music_root, item
    )
