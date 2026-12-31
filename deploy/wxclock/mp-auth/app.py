"""MP-03 experiment. One Starlette worker behind the private Caddy Unix socket."""

import json
import os
import time
from contextlib import closing
from pathlib import Path
from secrets import token_urlsafe

from authlib.integrations.starlette_client import OAuth
from starlette.applications import Starlette
from starlette.responses import (
    FileResponse,
    HTMLResponse,
    JSONResponse,
    PlainTextResponse,
    RedirectResponse,
)
from starlette.routing import Route

import listener
import playback

HOST = "wxclock-ts.tail0ef8e2.ts.net"
ORIGIN = "https://" + HOST
CALLBACK = ORIGIN + "/auth/callback"
ISSUER = "https://accounts.google.com"
SESSION = "__Host-mp-session"
FLOW = "__Host-mp-login"
COOKIE = {"secure": True, "httponly": True, "samesite": "lax", "path": "/"}


def page(body):
    return HTMLResponse(
        """<!doctype html><html lang=en><meta charset=utf-8>
    <meta name=viewport content="width=device-width,initial-scale=1">
    <title>WST Music Player</title><style>
    body{background:#142b59;color:#f5f5fa;font:1.1rem/1.5 system-ui;margin:10vh auto;
    max-width:30rem;padding:1.2rem;overflow-wrap:anywhere}h1{line-height:1.2}
    small{color:#bdd2f5}button{font:inherit;font-weight:600;color:#172341;
    background:#ffd166;padding:.8rem;border:0;border-radius:.65rem;width:100%;
    cursor:pointer;margin:.4rem 0}a{color:white}form{margin:0}
    </style><small>WHO SINGS THAT? · PRIVATE LISTENING TEST</small>"""
        + body
        + "</html>"
    )


def button(action, label):
    if action == "start":
        logo = Path(__file__).with_name("google.svg").read_text()
        return f'<form method=post action="/auth/start"><button style="padding:0;background:none;width:auto" aria-label="{label}">{logo}</button></form>'
    return f'<form method=post action="/auth/{action}"><button>{label}</button></form>'


def create(config, path, clock=time.time, *, queue=(), audio_root=None):
    if not config["Charlie"] or not config["Val"] or config["Charlie"] == config["Val"]:
        raise ValueError("Two approved listeners required")
    listener.initialize(path)
    google = OAuth().register(
        "google",
        client_id=config["client_id"],
        client_secret=config["client_secret"],
        issuer=ISSUER,
        server_metadata_url=ISSUER + "/.well-known/openid-configuration",
        client_kwargs={"scope": "openid email", "code_challenge_method": "S256"},
    )
    # Short-lived Authlib state stays in this single process. Pop before exchanging.
    pending = {}

    async def view(request):
        now = int(clock())
        token = request.cookies.get(SESSION)
        with closing(listener.connect(path)) as db:
            row = listener.current(db, token, now)
        protected = request.url.path == "/protected"
        if not row:
            if request.url.path != "/":
                return JSONResponse({"authenticated": False}, 401)
            return page(
                "<h1>WST Music Player</h1><p>Use your approved Google account to test private access.</p>"
                + button("start", "Sign in with Google")
            )
        if protected:
            response = JSONResponse(dict(row))
        elif request.url.path == "/player.js":
            response = FileResponse(
                playback.HERE / "player.js", media_type="text/javascript"
            )
        elif request.url.path == "/events":
            response = await playback.evidence(
                request, path.parent / "traces", len(queue)
            )
        elif "number" in request.path_params:
            response = playback.media(audio_root, queue, request.path_params["number"])
        else:
            response = page(
                (playback.controls(queue) if queue else "")
                + f"""<details><summary>Signed in as {row["name"]}</summary>"""
                + button("switch", "Switch account")
                + button("logout", "Sign out")
                + "</details>"
            )
        response.set_cookie(
            SESSION,
            token,
            max_age=min(listener.IDLE, row["created"] + listener.LIFETIME - now),
            **COOKIE,
        )
        return response

    async def action(request):
        pending.pop(request.cookies.get(FLOW), None)
        token = request.cookies.get(SESSION)
        with closing(listener.connect(path)) as db, db:
            if request.url.path == "/auth/start":
                if listener.current(db, token, int(clock())):
                    return RedirectResponse("/", 303)
            elif token:
                db.execute(
                    "DELETE FROM sessions WHERE digest=?", (listener.digest(token),)
                )
        if request.url.path == "/auth/logout":
            response = RedirectResponse("/", 303)
            response.delete_cookie(FLOW, **COOKIE)
        else:
            request.scope["session"] = {}
            try:
                response = await google.authorize_redirect(
                    request, CALLBACK, prompt="select_account"
                )
            except Exception:  # noqa: BLE001 - redact all provider failures
                response = RedirectResponse("/denied", 303)
            else:
                handle = token_urlsafe(32)
                now = clock()
                for old, (expires, _) in list(pending.items()):
                    if expires <= now or len(pending) >= 64:
                        pending.pop(old)
                pending[handle] = (now + 600, request.session)
                response.set_cookie(FLOW, handle, max_age=600, **COOKIE)
        response.delete_cookie(SESSION, **COOKIE)
        return response

    async def callback(request):
        flow = pending.pop(request.cookies.get(FLOW), None)
        response = RedirectResponse("/denied", 303)
        response.delete_cookie(FLOW, **COOKIE)
        params = request.query_params
        if (
            not flow
            or flow[0] <= clock()
            or "error" in params
            or any(
                len(params.getlist(k)) != 1 or not params[k] for k in ("code", "state")
            )
        ):
            return response
        request.scope["session"] = flow[1]
        try:
            result = await google.authorize_access_token(request, leeway=0)
            if not result.get("id_token"):
                return response
            claims = result["userinfo"]
            if (
                claims["iss"] != ISSUER
                or claims["aud"] != config["client_id"]
                or claims["exp"] <= clock()
            ):
                return response
            with closing(listener.connect(path)) as db:
                token = listener.enroll(db, claims, config, int(clock()))
        except Exception:  # noqa: BLE001 - redact all provider failures
            # Never include provider errors, callback URIs or credentials in logs.
            return response
        if token:
            response.headers["location"] = "/"
            response.set_cookie(SESSION, token, max_age=listener.IDLE, **COOKIE)
        return response

    async def denied(request):
        return page(
            '<h1>Sign-in unavailable</h1><p>Choose an approved account or try again later.</p><a href="/">Return to sign in</a>'
        )

    routes = [
        Route("/", view),
        Route("/protected", view),
        Route("/player.js", view),
        Route("/audio/{number:int}", view),
        Route("/events", view, methods=["POST"]),
        Route("/denied", denied),
        Route("/auth/callback", callback, methods=["GET"]),
    ]
    routes.extend(
        Route("/auth/" + name, action, methods=["POST"])
        for name in ("start", "switch", "logout")
    )
    app = Starlette(routes=routes)
    app.router.redirect_slashes = False
    app.state.google = google
    return Boundary(app)


class Boundary:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            from starlette.datastructures import Headers

            headers = Headers(scope=scope)
            if (
                headers.getlist("host") != [HOST]
                or headers.getlist("x-forwarded-proto") != ["https"]
                or (scope["method"] == "POST" and headers.getlist("origin") != [ORIGIN])
                or (scope["path"] != "/auth/callback" and scope["query_string"])
            ):
                return await PlainTextResponse("Forbidden", 403)(scope, receive, send)
        await self.app(scope, receive, send)


def factory():
    return create(
        json.loads(
            (Path(os.environ["CREDENTIALS_DIRECTORY"]) / "google.json").read_bytes()
        ),
        listener.DATABASE,
        queue=json.loads((playback.HERE / "queue.json").read_bytes()),
        audio_root=playback.HERE / "audio",
    )
