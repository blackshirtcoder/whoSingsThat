"""Private sign-in using Authlib and one-use server-side login attempts."""

import time
from html import escape
from pathlib import Path
from secrets import token_urlsafe

from authlib.integrations.starlette_client import OAuth
from fastapi import Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import HTMLResponse, RedirectResponse

from who_sings_that.database import listeners
from who_sings_that.database.listeners import ISSUER

HOST = "wxclock-ts.tail0ef8e2.ts.net"
ORIGIN = "https://" + HOST
CALLBACK = ORIGIN + "/auth/callback"
SESSION = "__Host-wst-session"
FLOW = "__Host-wst-login"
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
    </style><small>WHO SINGS THAT?</small>"""
        + body
        + "</html>"
    )


def button(action, label):
    if action == "start":
        logo = Path(__file__).with_name("static").joinpath("google.svg").read_text()
        return f'<form method=post action="/auth/start"><button style="padding:0;background:none;width:auto" aria-label="{label}">{logo}</button></form>'
    return f'<form method=post action="/auth/{action}"><button>{label}</button></form>'


def install(app, config, clock=time.time):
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

    app.state.google = google

    @app.get("/")
    async def home(request: Request):
        row = request.state.listener
        if not row:
            return page(
                "<h1>WST Music Player</h1>" + button("start", "Sign in with Google")
            )
        return RedirectResponse("/player", 303)

    @app.get("/player")
    async def account(request: Request):
        row = request.state.listener
        admin = '<a href="/admin">Administration</a>' if row.administrator else ""
        return page(
            '<link rel="stylesheet" href="/static/player.css">'
            f"<h1>WST Music Player</h1><p>Signed in as {escape(row.name)}</p>{admin}"
            + button("switch", "Switch account")
            + button("logout", "Sign out")
        )

    @app.post("/auth/start")
    @app.post("/auth/logout")
    @app.post("/auth/switch")
    async def action(request: Request):
        pending.pop(request.cookies.get(FLOW), None)
        if request.url.path == "/auth/start" and request.state.listener:
            return RedirectResponse("/", 303)
        await run_in_threadpool(
            listeners.logout, app.state.database_engine, request.cookies.get(SESSION)
        )
        if request.url.path == "/auth/logout":
            response = RedirectResponse("/", 303)
            response.delete_cookie(FLOW, **COOKIE)
        else:
            request.scope["session"] = {}
            try:
                response = await app.state.google.authorize_redirect(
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

    @app.get("/auth/callback")
    async def callback(request: Request):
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
            result = await app.state.google.authorize_access_token(request, leeway=0)
            if not result.get("id_token"):
                return response
            claims = result["userinfo"]
            if (
                claims["iss"] != ISSUER
                or claims["aud"] != config["client_id"]
                or claims["exp"] <= clock()
            ):
                return response
            token = await run_in_threadpool(
                listeners.enroll, app.state.database_engine, claims, int(clock())
            )
        except Exception:  # noqa: BLE001 - redact all provider failures
            # Never include provider errors, callback URIs or credentials in logs.
            return response
        if token:
            response.headers["location"] = "/"
            response.set_cookie(SESSION, token, max_age=listeners.LIFETIME, **COOKIE)
        return response

    @app.get("/denied")
    async def denied():
        return page(
            '<h1>Sign-in unavailable</h1><p>Choose an approved account or try again later.</p><a href="/">Return to sign in</a>'
        )
