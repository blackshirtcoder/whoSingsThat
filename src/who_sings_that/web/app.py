"""Importable FastAPI application and lifespan construction."""

import logging
import os
from collections.abc import Callable
from contextlib import asynccontextmanager
from html import escape
from importlib.metadata import version
from pathlib import Path

import segno
from fastapi import FastAPI, Request, WebSocket
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import Engine

from who_sings_that.application import GameController
from who_sings_that.application.maintenance import MaintenanceOperationController
from who_sings_that.catalog.music_volume import guard_music_volume
from who_sings_that.database import list_resolved_playlist_summaries
from who_sings_that.database.migration import open_database
from who_sings_that.database.playback_preferences import (
    PlaybackPreferencesError,
    load_playback_preferences,
)

from .auth import ORIGIN
from .config import ServerSettings
from .media import media_response
from .private import serve_private
from .transport import WebSocketTransport

ControllerFactory = Callable[[Engine, ServerSettings], GameController]
_STATIC_DIRECTORY = Path(__file__).with_name("static")


class GameFiles(StaticFiles):
    async def get_response(self, path, scope):
        # Check the normalized path StaticFiles actually opens, including dot segments.
        if os.path.normpath(path).startswith(("..", "admin", "google.svg", "player")):
            return JSONResponse({}, 404)
        return await super().get_response(path, scope)


def create_app(
    settings: ServerSettings | None = None,
    *,
    controller_factory: ControllerFactory | None = None,
) -> FastAPI:
    """Build an app with no database/controller startup side effects."""

    configured = settings if settings is not None else ServerSettings.from_environment()
    build_controller = controller_factory or _default_controller_factory
    public_url = configured.public_url
    invite_qr = (
        segno.make_qr(public_url, error="m").svg_data_uri(
            border=4, dark="#000", light="#fff", omit_charset=True, omitsize=True
        )
        if public_url
        else ""
    )
    production_html = (
        (_STATIC_DIRECTORY / "index.html")
        .read_text(encoding="utf-8")
        .replace("{{invite_qr}}", escape(invite_qr))
        .replace("{{public_url}}", escape(public_url or ""))
    )

    @asynccontextmanager
    async def lifespan(application: FastAPI):
        with guard_music_volume(
            configured.music_root, configured.music_volume_uuid
        ) as require_music_volume:
            database_engine = open_database(configured.database_path)
            try:
                controller = build_controller(database_engine, configured)
                maintenance = MaintenanceOperationController(
                    database_engine,
                    configured.music_root,
                    lambda: controller.game_engine.state,
                    require_music_volume=require_music_volume,
                )
                controller.set_game_creation_guard(
                    maintenance.require_game_creation_available
                )
                transport = WebSocketTransport(
                    controller, configured.max_websocket_message_bytes
                )
                application.state.settings = configured
                application.state.database_engine = database_engine
                application.state.game_controller = controller
                application.state.maintenance_controller = maintenance
                application.state.websocket_transport = transport
                try:
                    await controller.start()
                    async with serve_private(application.state):
                        yield
                finally:
                    try:
                        await maintenance.shutdown()
                    finally:
                        try:
                            await transport.shutdown()
                        finally:
                            await controller.stop()
            finally:
                database_engine.dispose()

    application = FastAPI(
        title="Who Sings That?", version=version("whosingsthat"), lifespan=lifespan
    )

    @application.get("/", include_in_schema=False)
    async def production_page() -> HTMLResponse:
        return HTMLResponse(
            production_html,
            headers={"Cache-Control": "no-store"},
        )

    @application.get("/favicon.ico", include_in_schema=False)
    async def favicon() -> FileResponse:
        return FileResponse(
            _STATIC_DIRECTORY / "favicon.ico",
            media_type="image/vnd.microsoft.icon",
        )

    @application.get("/audio-test", include_in_schema=False)
    async def audio_test_page() -> FileResponse:
        return FileResponse(
            _STATIC_DIRECTORY / "audio-test.html",
            headers={"Cache-Control": "no-store"},
        )

    @application.api_route("/admin", methods=["GET", "HEAD"], include_in_schema=False)
    @application.api_route("/admin/", methods=["GET", "HEAD"], include_in_schema=False)
    async def admin_bookmark():
        return RedirectResponse(ORIGIN + "/admin", 307)

    @application.get("/api/playlists", include_in_schema=False)
    def playlist_metadata(request: Request) -> JSONResponse:
        summaries = list_resolved_playlist_summaries(request.app.state.database_engine)
        playlists = []
        unavailable = []
        for summary in summaries:
            metadata = {"playlist_id": summary.playlist_id, "name": summary.name}
            if summary.resolved_track_count is None:
                unavailable.append({**metadata, "reason": "playlist_integrity_error"})
            else:
                playlists.append({**metadata, "song_count": summary.resolved_track_count})
        payload = {"playlists": playlists}
        if unavailable:
            payload["unavailable_playlists"] = unavailable
        return JSONResponse(
            payload,
            headers={"Cache-Control": "no-store"},
        )

    @application.get("/api/playback-factory-defaults", include_in_schema=False)
    def playback_factory_defaults(request: Request) -> JSONResponse:
        headers = {"Cache-Control": "no-store"}
        try:
            settings = load_playback_preferences(
                request.app.state.database_engine, "factory"
            )
        except PlaybackPreferencesError as error:
            return JSONResponse({"detail": str(error)}, status_code=503, headers=headers)
        return JSONResponse(
            {
                "playback_offset_seconds": settings.playback_offset_seconds,
                "playback_duration_seconds": settings.playback_duration_seconds,
                "speed_bonus_plateau_percent": str(settings.speed_bonus_plateau_percent),
            },
            headers=headers,
        )

    @application.websocket("/ws")
    async def websocket_endpoint(websocket: WebSocket) -> None:
        await websocket.app.state.websocket_transport.handle(websocket)

    @application.get("/media/{opaque_capability}", include_in_schema=False)
    async def protected_media_endpoint(
        request: Request,
        opaque_capability: str,
    ):
        return await media_response(request, opaque_capability)

    application.mount(
        "/static",
        GameFiles(directory=_STATIC_DIRECTORY),
        name="static",
    )

    return application


def _default_controller_factory(
    database_engine: Engine,
    settings: ServerSettings,
) -> GameController:
    return GameController(
        database_engine,
        settings.music_root,
        media_capability_lifetime_seconds=(settings.media_capability_lifetime_seconds),
    )


logging.getLogger(__name__).addHandler(logging.NullHandler())
app = create_app()


__all__ = ["ControllerFactory", "app", "create_app"]
