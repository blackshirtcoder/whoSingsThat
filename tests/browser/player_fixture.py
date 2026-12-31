"""Disposable TLS evaluation server. No external paths or identities accepted."""

import asyncio
import socket
import subprocess
import time
from pathlib import Path
from tempfile import TemporaryDirectory

import uvicorn
from fastapi import Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response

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

SONGS = [
    ("Coast", "Élan", "Blue Horizon", 12),
    ("Coast", "Élan", "Café Lights", 8),
    ("Coast", "Élan", "Drift", 6),
    ("Inland", "Elan", "Quiet Miles", 5),
    ("Inland", "9 North", "Élan", 5),
    ("Shorts", "Juniper", "Daybreak", 1.6),
    ("Shorts", "Juniper", "Nightfall", 1.8),
    ("Unavailable", "Violet", "Lost Signal", 5),
    (
        "Late Night Jazz and Big Band Favorites from the Archive",
        "The South Street Orchestra featuring Isabelle Moreau and the Riverside Singers",
        "A Night on the Promenade (Live at the Old Grand Ballroom, Extended Version)",
        10,
    ),
    ("Big Band Favorites", "Glenn Miller", "In the Mood", 216),
    ("Big Band Favorites", "Glenn Miller", "Moonlight Serenade", 8),
    ("Big Band Favorites", "Benny Goodman", "Sing, Sing, Sing", 8),
]


def seed(engine, music):
    tracks = []
    for n, (collection, artist, title, seconds) in enumerate(SONGS):
        name = Path(collection) / "Session" / f"{n}.mp3"
        output = music / name
        output.parent.mkdir(parents=True, exist_ok=True)
        if collection != "Unavailable":
            subprocess.run(
                [
                    "ffmpeg",
                    "-v",
                    "error",
                    "-f",
                    "lavfi",
                    "-i",
                    f"sine=frequency={280 + n * 40}:duration={seconds}",
                    "-af",
                    "volume=0.3",
                    "-codec:a",
                    "libmp3lame",
                    str(output),
                ],
                check=True,
            )
        tracks.append(
            TrackMetadata(
                name,
                artist,
                title,
                seconds,
                output.stat().st_size if output.exists() else 10,
                MetadataSource.FILENAME,
                MetadataStatus.COMPLETE,
                MediaStatus.VALID,
            )
        )
    import_tracks(engine, tracks)
    child = create_playlist_with_composition(
        engine, "Shoreline", track_ids=[1, 2]
    ).playlist
    create_playlist_with_composition(
        engine, "Road Trip", track_ids=[2, 4, 5], child_playlist_ids=[child.playlist_id]
    )
    create_playlist_with_composition(engine, "Empty")
    with engine.begin() as db:
        db.exec_driver_sql("UPDATE player_settings SET threshold_seconds=3")
        for name in ("Alex", "Sam"):
            listeners.add(
                db, name, name.lower() + "@gmail.com", administrator=name == "Alex"
            )


async def serve(root):
    path = root / "fixture.sqlite3"
    initialize_database(path)
    music = root / "music"
    music.mkdir()
    await asyncio.to_thread(
        subprocess.run,
        [
            "openssl",
            "req",
            "-x509",
            "-newkey",
            "rsa:2048",
            "-nodes",
            "-days",
            "1",
            "-subj",
            "/CN=127.0.0.1",
            "-addext",
            "subjectAltName=IP:127.0.0.1",
            "-keyout",
            str(root / "key.pem"),
            "-out",
            str(root / "cert.pem"),
        ],
        check=True,
        stderr=subprocess.DEVNULL,
    )
    game = create_app(ServerSettings(path, music))
    async with game.router.lifespan_context(game):
        engine = game.state.database_engine
        await asyncio.to_thread(seed, engine, music)
        app = private.private_app(
            game.state, {"client_id": "fixture", "client_secret": "fixture"}
        )
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            host = f"127.0.0.1:{sock.getsockname()[1]}"
            origin = "https://" + host

            @app.middleware("http")
            async def local(request: Request, call_next):
                if (
                    request.headers.getlist("host") != [host]
                    or request.url.scheme != "https"
                ):
                    return Response(status_code=403)
                if request.method not in ("GET", "HEAD") and request.headers.getlist(
                    "origin"
                ) != [origin]:
                    return Response(status_code=403)
                url = request.url.path
                if url == "/" and not await asyncio.to_thread(
                    listeners.current,
                    engine,
                    request.cookies.get(auth.SESSION),
                    int(time.time()),
                ):
                    return HTMLResponse("""<title>Disposable player</title><h1>Disposable WST player</h1>
                    <form method=post action="/Alex"><button>Alex</button></form>
                    <form method=post action="/Sam"><button>Sam</button></form>""")
                if url in ("/Alex", "/Sam") and request.method == "POST":
                    name = url[1:].lower()
                    token = listeners.enroll(
                        engine,
                        {
                            "iss": listeners.ISSUER,
                            "sub": name,
                            "email": name + "@gmail.com",
                            "email_verified": True,
                        },
                        int(time.time()),
                    )
                    response = RedirectResponse("/player", 303)
                    response.set_cookie(auth.SESSION, token, **auth.COOKIE)
                    return response
                if url == "/auth/switch":
                    request.scope["path"] = "/auth/logout"
                elif url.startswith("/auth/") and url != "/auth/logout":
                    return Response(status_code=404)
                # Model the private proxy only after checking the real local origin.
                request.scope["headers"] = [
                    (k, v)
                    for k, v in request.scope["headers"]
                    if k not in (b"host", b"origin", b"x-forwarded-proto")
                ] + [
                    (b"host", auth.HOST.encode()),
                    (b"origin", auth.ORIGIN.encode()),
                    (b"x-forwarded-proto", b"https"),
                ]
                return await call_next(request)

            config = uvicorn.Config(
                app,
                proxy_headers=False,
                access_log=False,
                log_level="warning",
                timeout_graceful_shutdown=3,
                ssl_certfile=str(root / "cert.pem"),
                ssl_keyfile=str(root / "key.pem"),
                ws="none",
            )
            sock.listen()
            print(origin, flush=True)
            await uvicorn.Server(config).serve(sockets=[sock])


if __name__ == "__main__":
    with TemporaryDirectory(prefix="wst-player-") as folder:
        try:
            asyncio.run(serve(Path(folder)))
        except KeyboardInterrupt:
            pass
