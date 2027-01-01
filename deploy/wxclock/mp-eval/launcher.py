"""Temporary MP-06 private-only process. Never serve the game application."""

import asyncio
import json
import os
import socket
from pathlib import Path
from uuid import UUID

import uvicorn
from fastapi import Request, Response

from who_sings_that.catalog import (
    MediaStatus,
    MetadataSource,
    MetadataStatus,
    TrackMetadata,
)
from who_sings_that.database import import_tracks, listeners
from who_sings_that.database.initialize import initialize_database
from who_sings_that.database.playlist_composition import (
    create_playlist_with_composition,
)
from who_sings_that.web import ServerSettings, auth, create_app, private

ROOT = Path("/opt/mp-eval")
STATE = Path("/var/lib/mp-eval")
SOCKET = "/run/mp-eval.sock"


def seed(engine, media, config):
    queue = json.loads((media / "queue.json").read_bytes())
    if len(queue) != 15:
        raise ValueError("Unexpected inventory")
    tracks = []
    for i, item in enumerate(queue, 1):
        path = Path("Rock") / f"{i}.mp3"
        if (media / path).stat().st_size != item["size"]:
            raise ValueError("Invalid copy")
        tracks.append(
            TrackMetadata(
                path,
                item["artist"],
                item["title"],
                item["seconds"],
                item["size"],
                MetadataSource.FILENAME,
                MetadataStatus.COMPLETE,
                MediaStatus.VALID,
            )
        )
    import_tracks(engine, tracks)
    create_playlist_with_composition(
        engine, "Listening test", track_ids=list(range(1, 16))
    )
    with engine.begin() as db:
        listeners.add(db, "Charlie", config["Charlie"], administrator=True)
        listeners.add(db, "Val", config["Val"])


def evaluation(state, config):
    app = private.private_app(
        state, {k: config[k] for k in ("client_id", "client_secret")}
    )

    # An explicit, session-protected action on the evaluation origin only.
    # GET does nothing to storage. The regular logout endpoint revokes the cookie.
    @app.get("/api/player/cleanup")
    async def cleanup(request: Request):
        key = UUID(request.state.listener.id)
        return auth.page(f"""<h1>Finish this listening test</h1>
        <p>Close other player tabs first. Remove this listener’s evaluation queue
        and unsent plays from this browser, then sign out.</p>
        <form method="post" action="/auth/logout" data-listener="{key}">
        <button disabled>Remove evaluation queue and sign out</button></form>
        <p role="alert"></p><script src="/api/player/cleanup.js"></script>""")

    @app.get("/api/player/cleanup.js")
    async def script():
        return Response(
            """const form = document.querySelector('form[data-listener]');
            form.onsubmit = event => {
              const key = 'wst.player.v1.' + form.dataset.listener;
              try {
                for (const name of [key, key + '.queue']) {
                  localStorage.removeItem(name);
                  if (localStorage.getItem(name) !== null) throw new Error();
                }
              } catch {
                event.preventDefault();
                document.querySelector('[role=alert]').textContent =
                  'Unable to verify removal. Check browser storage before signing out.';
              }
            };
            form.querySelector('button').disabled = false;""",
            media_type="text/javascript",
        )

    return app


async def serve(sock, db, media, config):
    first = not db.exists()
    if first:
        initialize_database(db)
    game = create_app(ServerSettings(db, media))
    async with game.router.lifespan_context(game):
        if first:
            seed(game.state.database_engine, media, config)
        server = uvicorn.Server(
            uvicorn.Config(
                evaluation(game.state, config),
                proxy_headers=False,
                access_log=False,
                log_config=None,
                lifespan="off",
                ws="none",
                server_header=False,
                timeout_graceful_shutdown=10,
            )
        )
        await server.serve(sockets=[sock])


if __name__ == "__main__":
    if (
        os.environ.get("LISTEN_PID") != str(os.getpid())
        or os.environ.get("LISTEN_FDS") != "1"
        or os.environ.get("WST_PRIVATE_SOCKET")
    ):
        raise SystemExit(1)
    with socket.socket(fileno=3) as inherited:
        if inherited.family != socket.AF_UNIX or inherited.getsockname() != SOCKET:
            raise SystemExit(1)
        credentials = Path(os.environ["CREDENTIALS_DIRECTORY"]) / "google.json"
        asyncio.run(
            serve(
                inherited,
                STATE / "evaluation.sqlite3",
                ROOT / "media",
                json.loads(credentials.read_bytes()),
            )
        )
