"""Private HTTP delivery of catalog media authorized by opaque capabilities."""

import logging

from fastapi import Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse
from sqlalchemy.exc import OperationalError
from starlette.responses import (
    FileResponse,
    MalformedRangeHeader,
    RangeNotSatisfiable,
)

from who_sings_that.application import MediaCapabilityUnavailable
from who_sings_that.catalog.media_paths import resolve_readable_music_file
from who_sings_that.database import get_track_by_id

LOGGER = logging.getLogger(__name__)
_PROTECTED_HEADERS = {
    "Cache-Control": "private, no-store, max-age=0",
    "Pragma": "no-cache",
    "X-Content-Type-Options": "nosniff",
}


async def media_response(request: Request, opaque_capability: str):
    """Authorize, resolve, and stream one protected media resource."""

    controller = request.app.state.game_controller
    try:
        capability = controller.authorize_media_capability(opaque_capability)
    except MediaCapabilityUnavailable, ValueError, TypeError:
        return _unavailable_response()

    database_engine = request.app.state.database_engine
    music_root = request.app.state.settings.music_root
    try:
        track = await run_in_threadpool(
            get_track_by_id,
            database_engine,
            capability.track_id,
        )
    except OperationalError:
        LOGGER.warning("Authorized media catalog lookup failed", exc_info=True)
        return JSONResponse(
            {"detail": "Media is temporarily unavailable."},
            status_code=503,
            headers=_PROTECTED_HEADERS,
        )
    if track is None:
        return _unavailable_response()
    return await recording_response(request, music_root, track)


async def recording_response(request, music_root, track):
    """Detached catalog row. No database transaction while reading audio."""
    try:
        path, stat_result = await run_in_threadpool(
            resolve_readable_music_file,
            music_root,
            track.relative_path,
        )
    except OSError, ValueError:
        return _unavailable_response()

    range_header = request.headers.get("range")
    if range_header is not None:
        try:
            FileResponse._parse_range_header(range_header, stat_result.st_size)
        except MalformedRangeHeader:
            return JSONResponse(
                {"detail": "The byte range is malformed."},
                status_code=400,
                headers=_PROTECTED_HEADERS,
            )
        except RangeNotSatisfiable:
            return JSONResponse(
                {"detail": "The byte range is not satisfiable."},
                status_code=416,
                headers={
                    **_PROTECTED_HEADERS,
                    "Content-Range": f"bytes */{stat_result.st_size}",
                },
            )

    return FileResponse(
        path,
        media_type="audio/mpeg",
        headers=_PROTECTED_HEADERS,
        stat_result=stat_result,
    )


def _unavailable_response() -> JSONResponse:
    return JSONResponse(
        {"detail": "Media is unavailable."},
        status_code=404,
        headers=_PROTECTED_HEADERS,
    )


__all__ = ["media_response"]
