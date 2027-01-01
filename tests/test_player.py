"""Real Authlib flow, disposable SQLite, simulated Google HTTP responses."""

import base64
import hashlib
import socket
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4

import httpx2
import pytest
from joserfc import jwt
from joserfc.jwk import RSAKey
from starlette.testclient import TestClient
from test_maintenance_operations import command
from test_wxclock_backup import job as backup_job
from test_wxclock_backup import nas as backup_nas

from tools import wxclock_backup
from who_sings_that.catalog import (
    MediaStatus,
    MetadataSource,
    MetadataStatus,
    TrackMetadata,
)
from who_sings_that.database import import_tracks, listeners
from who_sings_that.database.initialize import initialize_database
from who_sings_that.database.migration import open_database
from who_sings_that.database.playlist_composition import (
    create_playlist_with_composition,
)
from who_sings_that.web import ServerSettings, create_app, private
from who_sings_that.web import auth as app

job = backup_job
nas = backup_nas

CONFIG = {
    "Charlie": "first@gmail.com",
    "Val": "second@gmail.com",
    "client_id": "test-client",
    "client_secret": "fixture",
}
KEY = RSAKey.generate_key(parameters={"kid": "test"})
OTHER = RSAKey.generate_key(parameters={"kid": "test"})
HEADERS = {"origin": app.ORIGIN, "x-forwarded-proto": "https"}


class Provider:
    def __init__(self, path, game):
        self.game = game
        self.engine = game.app.state.database_engine
        self.path = path
        self.now = int(time.time())
        self.app = private.private_app(game.app.state, CONFIG, lambda: self.now)
        self.app.state.google.client_kwargs["transport"] = httpx2.MockTransport(
            self.reply
        )
        self.signer = KEY
        self.calls = 0
        self.claims = {}

    def reply(self, request):
        if request.url.path == "/.well-known/openid-configuration":
            return httpx2.Response(
                200,
                json={
                    "issuer": app.ISSUER,
                    "authorization_endpoint": app.ISSUER + "/authorize",
                    "token_endpoint": app.ISSUER + "/token",
                    "jwks_uri": app.ISSUER + "/keys",
                    "id_token_signing_alg_values_supported": ["RS256"],
                },
            )
        if request.url.path == "/keys":
            return httpx2.Response(200, json={"keys": [KEY.as_dict(private=False)]})
        self.calls += 1
        assert request.url.path == "/token"
        form = parse_qs(request.content.decode())
        assert form["redirect_uri"] == [app.CALLBACK]
        challenge = (
            base64.urlsafe_b64encode(
                hashlib.sha256(form["code_verifier"][0].encode()).digest()
            )
            .decode()
            .rstrip("=")
        )
        assert [challenge] == self.query["code_challenge"]
        identity = {
            "iss": app.ISSUER,
            "aud": CONFIG["client_id"],
            "iat": int(time.time()),
            "exp": int(time.time()) + 300,
            "sub": "person-one",
            "email": CONFIG["Charlie"],
            "email_verified": True,
            "nonce": self.query["nonce"][0],
            **self.claims,
        }
        signed = jwt.encode({"alg": "RS256", "kid": "test"}, identity, self.signer)
        return httpx2.Response(
            200,
            json={
                "access_token": "fake-access",
                "token_type": "Bearer",
                "id_token": signed,
            },
        )

    def client(self):
        client = TestClient(
            self.app, base_url=app.ORIGIN, headers=HEADERS, follow_redirects=False
        )

        client.portal = self.game.portal
        return client

    def start(self, c, action="start"):
        r = c.post("/auth/" + action)
        assert r.status_code == 302
        self.query = parse_qs(urlsplit(r.headers["location"]).query)
        assert self.query["code_challenge_method"] == ["S256"]
        assert self.query["scope"] == ["openid email"]
        assert self.query["prompt"] == ["select_account"]
        return {"code": "fixture-code", "state": self.query["state"][0]}

    def sign(self, c, action="start"):
        return c.get("/auth/callback", params=self.start(c, action))


ME = "/api/player/me"
LIST = "/api/admin/listeners"
TRACK = "/api/player/tracks/1"


@pytest.fixture
def provider(tmp_path):
    path = tmp_path / "fixture.sqlite3"
    initialize_database(path)
    music = tmp_path / "music"
    (music / "Rock").mkdir(parents=True)
    (music / "Rock/song.mp3").write_bytes(b"abcdefghij")
    with TestClient(
        create_app(ServerSettings(path, music)), follow_redirects=False
    ) as game:
        provider = Provider(path, game)
        with provider.engine.begin() as db:
            listeners.add(db, "Charlie", CONFIG["Charlie"], administrator=True)
            listeners.add(db, "Val", CONFIG["Val"])
        yield provider


@pytest.fixture
def admin(provider):
    c = provider.client()
    assert provider.sign(c).headers["location"] == "/"
    return c


@pytest.fixture
def val(provider):
    provider.claims = {"sub": "second", "email": CONFIG["Val"]}
    c = provider.client()
    assert provider.sign(c).headers["location"] == "/"
    provider.claims = {}
    return c


@pytest.fixture
def music(provider):
    return import_tracks(
        provider.engine,
        [
            TrackMetadata(
                Path(path),
                artist,
                title,
                duration,
                10,
                MetadataSource.FILENAME,
                MetadataStatus.COMPLETE,
                MediaStatus.VALID,
            )
            for path, artist, title, duration in [
                ("Rock/song.mp3", "Écho", "Song 10", 100),
                ("Rock/missing.mp3", "Écho", "Song 2", 10),
                ("Pop/3.mp3", "Echo", "Amór", 50),
                ("Pop/4.mp3", "9", "Écho", 50),
                ("5.mp3", "日本", "歌", 100),
            ]
        ],
    )


@pytest.mark.parametrize(
    "claims",
    [
        {"nonce": "wrong"},
        {"nonce": None},
        {"exp": 0},
        {"aud": "another"},
        {"iss": "https://example.org"},
        {"azp": "another"},
        {"email_verified": False},
        {"email": "stranger@gmail.com"},
        {"sub": ""},
        {"iat": 4102444800},
    ],
)
def test_refuse(provider, claims):
    c = provider.client()
    provider.claims = claims
    assert provider.sign(c).headers["location"] == "/denied"
    assert provider.calls == 1
    assert c.get(ME).status_code == 401


def test_signature(provider):
    provider.signer = OTHER
    c = provider.client()
    assert provider.sign(c).headers["location"] == "/denied"
    assert c.get(ME).status_code == 401


def test_binding(provider):
    c = provider.client()
    provider.sign(c)
    c.post("/auth/logout")
    provider.claims = {"sub": "other"}
    assert provider.sign(c).headers["location"] == "/denied"


def test_state(provider):
    c = provider.client()
    params = provider.start(c)

    def denied(client, data):
        assert (
            client.get("/auth/callback", params=data).headers["location"] == "/denied"
        )

    denied(provider.client(), params)
    denied(c, dict(params, state="mismatch"))
    denied(c, params)
    params = provider.start(c)
    provider.now += 601
    denied(c, params)
    provider.now -= 601
    denied(c, dict(provider.start(c), error="access_denied"))
    assert provider.calls == 0
    params = provider.start(c)
    key = c.cookies[app.FLOW]
    assert c.get("/auth/callback", params=params).headers["location"] == "/"
    c.cookies.set(app.FLOW, key)
    denied(c, params)
    assert provider.calls == 1


@pytest.mark.parametrize("periods", [[30], [25, 25, 25, 15]])
def test_timeout(provider, periods):
    c = provider.client()
    provider.sign(c)
    for days in periods:
        assert c.get(ME).status_code == 200
        provider.now += days * 86400
    assert c.get(ME).status_code == 401


def test_devices(provider, admin):
    me = admin.get(ME).json()
    assert me["administrator"]
    two = provider.client()
    provider.claims = {"email": "changed@example.org"}
    response = provider.sign(two)
    cookie = response.headers["set-cookie"].lower()
    for value in ("secure", "httponly", "samesite=lax", "path=/"):
        assert value in cookie
    assert "domain=" not in cookie
    assert two.get(ME).json() == me
    token = admin.cookies[app.SESSION]
    assert token.encode() not in provider.path.read_bytes()
    assert b"fake-access" not in provider.path.read_bytes()
    reopened = open_database(provider.path)
    try:
        assert listeners.current(reopened, token, provider.now).id == me["id"]
    finally:
        reopened.dispose()
    provider.claims = {"sub": "second", "email": CONFIG["Val"]}
    provider.sign(admin, "switch")
    assert not listeners.current(provider.engine, token, provider.now)
    assert admin.get(ME).json()["name"] == "Val"
    admin.post("/auth/logout")
    assert admin.get(ME).status_code == 401
    assert two.get(ME).status_code == 200


def test_boundaries(provider, admin, val, music):
    payload = {
        "name": "Export",
        "direct_track_ids": [1],
        "direct_child_playlist_ids": [],
    }
    assert val.post("/api/admin/playlists", json=payload).status_code == 403
    assert admin.post("/api/admin/playlists", json=payload).status_code == 201
    game = provider.game
    anon = provider.client()
    for path in ("/player", "/static/player.css"):
        assert anon.get(path).status_code == 401
        assert val.get(path).status_code == 200
        assert game.get(path).status_code == 404
    assert game.get("/admin?to=evil").headers["location"] == app.ORIGIN + "/admin"
    assert game.get("/admin").status_code == 307
    for path in (
        LIST,
        "/api/admin/catalog",
        "/api/admin/catalog/1/media",
        "/admin/preview",
        "/static/admin.html",
        "/static/admin.js",
        "/api/admin/game-history",
        "/api/admin/maintenance",
        "/api/admin/playlists/export-all",
    ):
        assert anon.get(path).status_code == 401
        assert val.get(path).status_code == 403
        assert admin.get(path).status_code == 200
    for path in (
        LIST,
        ME,
        TRACK + "/media",
        "/admin/preview",
        "/static/admin.html",
        "/static/sub/%2e%2e/admin.js",
        "/static/%2e%2e/static/admin.html",
        "/auth/callback",
    ):
        assert (
            game.get(
                path,
                headers={
                    **HEADERS,
                    "host": app.HOST,
                    "cookie": f"{app.SESSION}={admin.cookies[app.SESSION]}",
                },
            ).status_code
            == 404
        )
    for path in (
        "/ws",
        "/audio-test",
        "/api/playlists",
        "/docs",
        "/openapi.json",
        "/static/index.html",
    ):
        assert admin.get(path).status_code == 404
    assert admin.get(ME, headers={"host": "evil"}).status_code == 403
    assert admin.get(ME, headers={"x-forwarded-proto": "http"}).status_code == 403
    for path in (
        LIST,
        "/auth/logout",
        TRACK + "/plays",
        "/api/admin/maintenance/rebuild",
    ):
        assert admin.post(path, headers={"origin": "null"}).status_code == 403
    assert val.post(LIST, json={}).status_code == 403
    assert anon.get(TRACK + "/media", headers={"Range": "bytes=0-1"}).status_code == 401
    assert admin.get(TRACK).json()["play_count"] == 0


def test_management(provider, admin, val, music):
    new = {"name": "Third", "email": "third@gmail.com"}
    assert admin.post(LIST, json={**new, "administrator": True}).status_code == 422
    assert admin.post(LIST, json=new).status_code == 201
    assert admin.post(LIST, json=new).status_code == 409
    assert len(admin.get(LIST).json()["listeners"]) == 3
    assert (
        admin.patch(
            LIST + "/" + admin.get(ME).json()["id"], json={"enabled": False}
        ).status_code
        == 409
    )
    key = val.get(ME).json()["id"]
    path = LIST + "/" + key
    assert admin.patch(path, json={"name": "New name"}).status_code == 200
    assert val.get(ME).json()["name"] == "New name"
    val.put(TRACK + "/rating", json={"rating": "liked"})
    assert admin.patch(path, json={"enabled": False}).status_code == 200
    assert val.get(ME).status_code == 401
    provider.claims = {"email": CONFIG["Val"], "sub": "second"}
    assert provider.sign(val).headers["location"] == "/denied"
    admin.patch(path, json={"enabled": True})
    assert val.get(ME).status_code == 401
    provider.sign(val)
    assert val.get(TRACK).json()["rating"] == "liked"
    admin.post(path + "/revoke")
    assert val.get(ME).status_code == 401
    owner = admin.get(ME).json()["id"]
    with provider.engine.begin() as db:
        listeners.recover(db, owner, "new@gmail.com")
    assert admin.get(ME).status_code == 401
    provider.claims = {"sub": "replacement", "email": "new@gmail.com"}
    provider.sign(admin)
    assert admin.get(ME).json()["id"] == owner


def test_sources(provider, admin, val, music):
    child = create_playlist_with_composition(
        provider.engine, "Child", track_ids=[1, 2]
    ).playlist
    parent = create_playlist_with_composition(
        provider.engine, "Parent", track_ids=[1], child_playlist_ids=[child.playlist_id]
    ).playlist
    library = val.get("/api/player/library").json()
    assert library["collections"] == ["Pop", "Rock"]
    assert len(library["artists"]) == 27
    assert library["artists"]["#"] == ["9", "日本"]
    assert library["artists"]["E"] == ["Echo", "Écho"]
    results = val.get("/api/player/search?q=ECHO").json()
    assert results == {
        "artists": ["Echo", "Écho"],
        "songs": [{"artist": "9", "title": "Écho", "track_id": "4"}],
    }
    assert val.get("/api/player/search?q=amor").json()["songs"][0]["title"] == "Amór"
    for kind, value in (
        ("artist", "Écho"),
        ("playlist", parent.playlist_id),
        ("collection", "Rock"),
    ):
        response = val.get("/api/player/source", params={"kind": kind, "value": value})
        assert [t["track_id"] for t in response.json()["tracks"]] == ["2", "1"]
        assert "mp3" not in response.text
    assert val.get(ME).json()["preferences"] == {
        "ordering": "sequential",
        "repeat": "off",
        "skip_disliked": True,
    }
    prefs = {"ordering": "lrh", "repeat": "one", "skip_disliked": False}
    val.put("/api/player/preferences", json=prefs)
    assert (
        val.get(ME).json()["preferences"]
        == prefs
        != admin.get(ME).json()["preferences"]
    )
    for rating in ("liked", "disliked", "unrated"):
        assert (
            val.put(TRACK + "/rating", json={"rating": rating}).json()["rating"]
            == rating
        )
        assert admin.get(TRACK).json()["rating"] == "unrated"


def test_play(provider, admin, val, music, job, nas):
    now = time.time_ns() // 1_000_000

    def play(ms):
        return {
            "occurrence": f"{ms}.{uuid4()}",
            "played_seconds": 30,
            "completed": False,
        }

    url = TRACK + "/plays"
    body = play(now)
    assert val.post(url, json={**body, "played_seconds": 29}).status_code == 422
    with ThreadPoolExecutor(5) as pool:
        assert (
            list(
                pool.map(
                    lambda _: val.post(url, json=body).json()["play_count"], range(5)
                )
            )
            == [1] * 5
        )
    late = val.post(url, json=play(now - 60000)).json()
    assert late["play_count"] == 2 and late["last_heard_ms"] == now
    assert val.post(url, json=play(now - 31 * 86400000)).status_code == 422
    assert admin.get(TRACK).json()["play_count"] == 0
    short = url.replace("/1/", "/2/")
    assert val.post(short, json=play(now)).status_code == 422
    assert (
        val.post(
            short, json={**play(now), "played_seconds": 2, "completed": True}
        ).status_code
        == 422
    )
    assert (
        val.post(
            short, json={**play(now), "played_seconds": 10, "completed": True}
        ).status_code
        == 200
    )
    val.put(TRACK + "/rating", json={"rating": "disliked"})
    val.put(
        "/api/player/preferences",
        json={"ordering": "shuffle", "repeat": "all", "skip_disliked": False},
    )
    job.source = provider.path
    job.capture(wxclock_backup.DB)
    job.replicate(wxclock_backup.DB)
    day = wxclock_backup.day()
    backup = job.restore(wxclock_backup.DB, day, True)
    assert (
        backup.read_bytes() == job.restore(wxclock_backup.DB, day, False).read_bytes()
    )
    assert val.cookies[app.SESSION].encode() not in backup.read_bytes()
    assert val.get(ME).status_code == 200
    assert wxclock_backup.inventory(backup)["counts"]["listener_sessions"] == 0
    restored = open_database(backup)
    with restored.connect() as db:
        assert db.exec_driver_sql(
            "SELECT ordering,repeat,skip_disliked FROM listeners WHERE subject='second'"
        ).one() == ("shuffle", "all", 0)
        assert db.exec_driver_sql(
            "SELECT play_count,rating,last_heard_ms FROM personal_tracks WHERE track_id=1"
        ).one() == (2, "disliked", now)
    restored.dispose()
    with provider.engine.begin() as db:
        db.exec_driver_sql("UPDATE tracks SET release_year=1960 WHERE track_id=1")
    assert val.get(TRACK).json()["play_count"] == 2
    with provider.engine.begin() as db:
        db.exec_driver_sql("DELETE FROM tracks WHERE track_id=1")
        for table in ("play_receipts", "personal_tracks"):
            assert not db.exec_driver_sql(
                f"SELECT * FROM {table} WHERE track_id=1"
            ).first()
        assert not db.exec_driver_sql("PRAGMA foreign_key_check").first()
    assert val.get(TRACK).status_code == 404


def test_media_and_game(provider, val, music, tmp_path):
    url = TRACK + "/media"
    assert val.head(url).headers["content-length"] == "10"
    with provider.game.websocket_connect("/ws") as ws:
        assert command(ws, "establish_identity")["ok"]
        assert command(ws, "create_game", display_name="Player")["ok"]
        result = val.get(url, headers={"range": "bytes=2-4"})
        assert result.status_code == 206 and result.content == b"cde"
        assert result.headers["content-range"] == "bytes 2-4/10"
        assert val.get(url, headers={"range": "bytes=20-"}).status_code == 416
        assert val.get(TRACK).json()["play_count"] == 0
    missing = tmp_path / "music/Rock/missing.mp3"
    assert val.get(url.replace("/1/", "/2/")).status_code == 404
    missing.symlink_to(provider.path)
    assert val.get(url.replace("/1/", "/2/")).status_code == 404


@pytest.mark.asyncio
async def test_socket(provider, tmp_path):
    path = str(tmp_path / "ingress.sock")
    with socket.socket(socket.AF_UNIX) as sock:
        sock.bind(path)
        sock.listen()
        async with (
            private.serve_socket(provider.app, sock),
            httpx2.AsyncClient(
                transport=httpx2.AsyncHTTPTransport(uds=path),
                base_url="http://" + app.HOST,
            ) as c,
        ):
            assert (await c.get("/")).status_code == 403
            assert (await c.get("/", headers=HEADERS)).status_code == 200


def test_threshold_and_retention(provider, val, music):
    url = TRACK + "/plays"
    now = time.time_ns() // 1_000_000
    body = {"occurrence": f"{now}.{uuid4()}", "played_seconds": 5, "completed": False}
    with provider.engine.begin() as db:
        db.exec_driver_sql("UPDATE player_settings SET threshold_seconds=5")
        db.exec_driver_sql(
            "INSERT INTO play_receipts SELECT id, '1000000000000.old',1 FROM listeners"
        )
    assert val.get(ME).json()["threshold_seconds"] == 5
    assert val.post(url, json=body).json()["play_count"] == 1
    with provider.engine.begin() as db:
        assert db.exec_driver_sql("SELECT count(*) FROM play_receipts").scalar() == 1
        db.exec_driver_sql("UPDATE player_settings SET threshold_seconds=30")
    assert val.post(url, json=body).json()["play_count"] == 1
    assert (
        val.post(url, json={**body, "occurrence": f"{now}.{uuid4()}"}).status_code
        == 422
    )


def test_bootstrap(tmp_path, monkeypatch):
    import sys

    path = tmp_path / "owner.db"
    initialize_database(path)
    monkeypatch.setattr(sys, "argv", ["listeners", str(path), "bootstrap"])
    emails = iter(
        ["first@gmail.com", "first@gmail.com", "first@gmail.com", "second@gmail.com"]
    )
    monkeypatch.setattr(listeners, "getpass", lambda _: next(emails))
    with pytest.raises(SystemExit):
        listeners.main()
    listeners.main()
    with pytest.raises(SystemExit):
        listeners.main()
    engine = open_database(path)
    with engine.connect() as db:
        assert db.exec_driver_sql(
            "SELECT name, administrator FROM listeners ORDER BY name"
        ).all() == [("Charlie", 1), ("Val", 0)]
    engine.dispose()


def test_google_authority(provider, admin):
    client = provider.client()
    address = "staff@example.org"
    assert (
        admin.post(LIST, json={"name": "Hosted", "email": address}).status_code == 201
    )
    provider.claims = {"email": address, "sub": "third"}
    assert provider.sign(client).headers["location"] == "/denied"
    provider.claims["hd"] = "example.org"
    assert provider.sign(client).headers["location"] == "/"
    assert not client.get(ME).json()["administrator"]


def test_stream_releases_database_during_game(provider, val, music, monkeypatch):
    import asyncio
    import threading

    from starlette.responses import FileResponse

    started = threading.Event()
    release = threading.Event()
    deliver = FileResponse.__call__

    async def slow_media(self, scope, receive, send):
        async def delayed(message):
            if message["type"] == "http.response.body":
                started.set()
                assert await asyncio.to_thread(release.wait, 10)
            await send(message)

        await deliver(self, scope, receive, delayed)

    monkeypatch.setattr(FileResponse, "__call__", slow_media)
    with ThreadPoolExecutor(1) as pool, provider.game.websocket_connect("/ws") as ws:
        transfer = pool.submit(val.get, TRACK + "/media")
        try:
            assert started.wait(5)
            assert provider.engine.pool.checkedout() == 0
            assert command(ws, "establish_identity")["ok"]
            assert command(ws, "create_game", display_name="Songmaster")["ok"]
            assert (
                val.put(TRACK + "/rating", json={"rating": "liked"}).status_code == 200
            )
        finally:
            release.set()
        assert transfer.result().content == b"abcdefghij"


def test_player_modules_and_listener_precondition(provider, admin, val):
    anon = provider.client()
    for name in ("player", "player-browser", "player-queue", "player-audio"):
        path = f"/static/{name}.js"
        assert provider.game.get(path).status_code == 404
        assert anon.get(path).status_code == 401
        assert val.get(path).status_code == 200
    assert val.get("/static/player.html").status_code == 403
    assert admin.get("/static/player.html").status_code == 404
    assert 'src="/static/player.js"' in val.get("/player").text
    path = "/api/player/preferences"
    assert val.patch(path, json={"ordering": "shuffle"}).status_code == 200
    assert val.patch(path, json={"skip_disliked": False}).json() == {
        "ordering": "shuffle",
        "repeat": "off",
        "skip_disliked": False,
    }
    for bad in ({}, {"repeat": None}, {"ordering": "other"}, {"skip_disliked": 1}):
        assert val.patch(path, json=bad).status_code == 422
    stale = {"X-WST-Listener": admin.get(ME).json()["id"]}
    assert val.patch(path, headers=stale, json={"repeat": "one"}).status_code == 401
    assert val.get(ME, headers=stale).status_code == 401
    assert val.get(ME).json()["preferences"]["repeat"] == "off"


def test_standalone_launch_and_install_assets(provider, val):
    anon = provider.client()
    manifest = "/static/player.webmanifest"
    for client, path in ((anon, "/"), (val, "/player")):
        assert f'rel="manifest" href="{manifest}"' in client.get(path).text
    response = anon.get(manifest)
    assert response.headers["content-type"] == "application/manifest+json"
    assert "no-store" in response.headers["cache-control"]
    data = response.json()
    assert data["display"] == "standalone"
    assert data["scope"] == data["start_url"] == "/"
    assert data["id"] == "/player"
    assert data["name"] == "WST Music Player"
    assert data["theme_color"] == data["background_color"] == "#142B59"
    assert val.get("/").headers["location"] == "/player"
    assert anon.get("/player").status_code == 401
    assert anon.get("/static/player-64.png").status_code == 401
    assert provider.game.get(manifest).status_code == 404
    assert {(i["sizes"], i["purpose"]) for i in data["icons"]} == {
        ("192x192", "any"),
        ("512x512", "any"),
        ("512x512", "maskable"),
    }
    for icon in data["icons"]:
        image = anon.get(icon["src"])
        assert image.headers["content-type"] == icon["type"] == "image/png"
        assert image.content.startswith(b"\x89PNG\r\n\x1a\n")
        width = int.from_bytes(image.content[16:20])
        height = int.from_bytes(image.content[20:24])
        assert icon["sizes"] == f"{width}x{height}"
        assert provider.game.get(icon["src"]).status_code == 404


def test_restored_tabs_cannot_retimestamp_one_occurrence(provider, val, music):
    now = time.time_ns() // 1_000_000
    occurrence = uuid4()
    body = {"played_seconds": 31, "completed": False}

    def submit(ms):
        return val.post(
            TRACK + "/plays", json={**body, "occurrence": f"{ms}.{occurrence}"}
        ).status_code

    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(submit, [now - 1, now])) == [200, 422]
    assert val.get(TRACK).json()["play_count"] == 1


def test_every_admin_operation_is_protected(provider, admin, val):
    import re

    anon = provider.client()
    operations = [
        (method, re.sub(r"\{[^}]+\}", "1", route.path))
        for router in (private.admin_router, private.listener_router)
        for route in router.routes
        for method in route.methods
    ]
    assert operations
    for method, path in operations:
        assert path.startswith("/api/admin/")
        assert anon.request(method, path).status_code == 401
        assert val.request(method, path).status_code == 403
        assert (
            provider.game.request(
                method,
                path,
                headers={
                    **HEADERS,
                    "host": app.HOST,
                    "cookie": f"{app.SESSION}={admin.cookies[app.SESSION]}",
                },
            ).status_code
            == 404
        )
        if method not in {"GET", "HEAD"}:
            assert (
                admin.request(method, path, headers={"origin": "null"}).status_code
                == 403
            )
