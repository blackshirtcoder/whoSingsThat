"""HTTPS-only ASGI surface on a systemd socket accessible to private ingress."""

import json
import os
import socket
import time
from contextlib import asynccontextmanager
from pathlib import Path

import uvicorn
from fastapi import FastAPI, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse

from who_sings_that.database import listeners

from . import auth
from .admin import router as admin_router
from .listener_admin import router as listener_router
from .player import router as player_router

STATIC = Path(__file__).with_name("static")
PLAYER_ASSETS = {
    "/static/player.css",
    "/static/player.js",
    "/static/player-queue.js",
    "/static/player-audio.js",
    "/static/player-browser.js",
}
# Installers can fetch this non-personal metadata without a session cookie.
INSTALL_ASSETS = {
    "/static/player.webmanifest",
    "/static/player-192.png",
    "/static/player-512.png",
    "/static/player-maskable.png",
}
PUBLIC = {
    *INSTALL_ASSETS,
    "/",
    "/denied",
    "/auth/start",
    "/auth/logout",
    "/auth/switch",
    "/auth/callback",
}


def admin_routes(app):
    app.include_router(admin_router)
    app.include_router(listener_router)

    @app.get("/admin")
    async def admin_page():
        return FileResponse(
            STATIC / "admin.html", headers={"Cache-Control": "no-store"}
        )

    @app.get("/admin/preview")
    async def preview():
        return FileResponse(
            STATIC / "admin-preview.html", headers={"Cache-Control": "no-store"}
        )


def private_app(state, config, clock=time.time):
    app = FastAPI(openapi_url=None, redirect_slashes=False)
    app.state = state
    auth.install(app, config, clock)
    admin_routes(app)
    app.include_router(player_router)

    @app.get("/favicon.ico")
    async def favicon():
        return FileResponse(STATIC / "favicon.ico")

    @app.get("/static/{asset}")
    async def asset(asset: str):
        if f"/static/{asset}" in INSTALL_ASSETS:
            return FileResponse(
                STATIC / asset,
                media_type="image/png"
                if asset.endswith(".png")
                else "application/manifest+json",
            )
        if (
            f"/static/{asset}" in PLAYER_ASSETS
            or asset.startswith("admin")
            or asset == "presentation-order.js"
        ):
            file = STATIC / asset
            if file.is_file():
                return FileResponse(file)
        return JSONResponse({}, 404)

    @app.middleware("http")
    async def boundary(request: Request, call_next):
        headers = request.headers
        path = request.scope["path"]
        if (
            headers.getlist("host") != [auth.HOST]
            or headers.getlist("x-forwarded-proto") != ["https"]
            or (
                request.method not in {"GET", "HEAD"}
                and headers.getlist("origin") != [auth.ORIGIN]
            )
        ):
            return JSONResponse({}, 403)
        request.scope["scheme"] = "https"
        row = None
        if path not in INSTALL_ASSETS and path not in {"/auth/callback", "/denied"}:
            row = await run_in_threadpool(
                listeners.current,
                state.database_engine,
                request.cookies.get(auth.SESSION),
                int(clock()),
            )
        # A second tab can replace the session cookie under a running player.
        # This optional precondition never authorizes a request.
        if (
            row
            and path.startswith("/api/player/")
            and headers.get("x-wst-listener", row.id) != row.id
        ):
            return JSONResponse({}, 401)
        request.state.listener = row
        if path not in PUBLIC and not row:
            response = (
                RedirectResponse("/", 303)
                if path == "/admin"
                else JSONResponse({}, 401)
            )
        elif (
            path not in PUBLIC
            and path != "/player"
            and path not in PLAYER_ASSETS
            and not path.startswith("/api/player/")
            and not row.administrator
        ):
            response = JSONResponse({"detail": "Administrator access required."}, 403)
        else:
            response = await call_next(request)
        response.headers["Cache-Control"] = "private, no-store"
        response.headers["Referrer-Policy"] = (
            "no-referrer" if path == "/auth/callback" else "same-origin"
        )
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    return app


@asynccontextmanager
async def serve_private(state):
    """Share one lifespan, controller and maintenance lock with TCP gameplay."""
    if os.environ.get("WST_PRIVATE_SOCKET") != "1":
        yield
        return
    if os.getenv("LISTEN_PID") != str(os.getpid()) or os.getenv("LISTEN_FDS") != "1":
        raise RuntimeError("Expected the systemd private socket")
    with socket.socket(fileno=3) as sock:
        if (
            sock.family != socket.AF_UNIX
            or sock.getsockname() != "/run/wst-private.sock"
        ):
            raise RuntimeError("Wrong private socket")
        credentials = Path(os.environ["CREDENTIALS_DIRECTORY"]) / "google.json"
        try:
            config = json.loads(credentials.read_bytes())
            if not config["client_id"] or not config["client_secret"]:
                raise ValueError
        except ValueError, KeyError, TypeError, OSError:
            raise RuntimeError("Missing or invalid Google credentials") from None
        async with serve_socket(private_app(state, config), sock):
            yield


@asynccontextmanager
async def serve_socket(app, sock):
    if sock.family != socket.AF_UNIX:
        raise RuntimeError("Private ingress requires a Unix socket")
    config = uvicorn.Config(
        app,
        proxy_headers=False,
        access_log=False,
        log_config=None,
        lifespan="off",
        ws="none",
        log_level="info",
        timeout_graceful_shutdown=15,
    )
    config.load()
    server = uvicorn.Server(config)
    server.lifespan = config.lifespan_class(config)
    await server.startup(sockets=[sock])
    try:
        yield
    finally:
        await server.shutdown()
