"""Real Authlib flow, disposable SQLite, simulated Google HTTP responses."""

import base64
import hashlib
import time
from contextlib import closing
from urllib.parse import parse_qs, urlsplit

import httpx2
import pytest
from joserfc import jwt
from joserfc.jwk import RSAKey
from starlette.testclient import TestClient

import app
import listener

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
    def __init__(self, path):
        self.path = path
        self.now = int(time.time())
        self.app = app.create(CONFIG, path, lambda: self.now)
        self.app.app.state.google.client_kwargs["transport"] = httpx2.MockTransport(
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
        return TestClient(
            self.app, base_url=app.ORIGIN, headers=HEADERS, follow_redirects=False
        )

    def start(self, c, action="start"):
        r = c.post("/auth/" + action)
        assert r.status_code == 302, r.headers
        self.query = parse_qs(urlsplit(r.headers["location"]).query)
        assert self.query["code_challenge_method"] == ["S256"]
        assert self.query["scope"] == ["openid email"]
        assert self.query["prompt"] == ["select_account"]
        return {"code": "fixture-code", "state": self.query["state"][0]}

    def sign(self, c, action="start"):
        return c.get("/auth/callback", params=self.start(c, action))


@pytest.fixture
def provider(tmp_path):
    return Provider(tmp_path / "test.sqlite3")


def test_devices_and_switch(provider):
    one, two = provider.client(), provider.client()
    assert one.get("/protected").status_code == 401
    response = provider.sign(one)
    assert response.headers["location"] == "/"
    cookie = response.headers["set-cookie"].lower()
    for value in ("secure", "httponly", "samesite=lax", "max-age=2592000", "path=/"):
        assert value in cookie
    assert "domain=" not in cookie
    info = one.get("/protected").json()
    assert info["name"] == "Charlie"
    provider.claims = {"email": "changed@example.org"}
    provider.sign(two)
    other = two.get("/protected").json()
    assert info["id"] == other["id"] and info["device"] != other["device"]
    old = one.cookies[app.SESSION]
    provider.claims = {"sub": "person-two", "email": CONFIG["Val"]}
    provider.sign(one, "switch")
    val = one.get("/protected").json()
    assert val["name"] == "Val" and val["id"] != info["id"]
    assert two.get("/protected").json() == other
    assert (
        provider.client()
        .get("/protected", headers={"cookie": app.SESSION + "=" + old})
        .status_code
        == 401
    )
    one.post("/auth/logout")
    assert one.get("/protected").status_code == 401
    assert old.encode() not in provider.path.read_bytes()
    assert b"fake-access" not in provider.path.read_bytes()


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
    assert c.get("/protected").status_code == 401
    with closing(listener.connect(provider.path)) as db:
        assert (
            db.execute(
                "select count(*) from listeners where subject is not null"
            ).fetchone()[0]
            == 0
        )


def test_signature(provider):
    provider.signer = OTHER
    c = provider.client()
    assert provider.sign(c).headers["location"] == "/denied"
    assert c.get("/protected").status_code == 401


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
        assert c.get("/protected").status_code == 200
        provider.now += days * 86400
    assert c.get("/protected").status_code == 401


def test_revocation(provider):
    c = provider.client()
    provider.sign(c)
    row = c.get("/protected").json()
    restarted = TestClient(
        app.create(CONFIG, provider.path), base_url=app.ORIGIN, headers=HEADERS
    )
    restarted.cookies.update(c.cookies)
    assert restarted.get("/protected").json() == row
    with closing(listener.connect(provider.path)) as db:
        listener.operate(db, "revoke", row["device"])
        assert c.get("/protected").status_code == 401
        provider.sign(c)
        assert c.get("/protected").status_code == 200
        listener.operate(db, "disable", "Charlie")
        assert c.get("/protected").status_code == 401
        assert provider.sign(c).headers["location"] == "/denied"
        listener.operate(db, "enable", "Charlie")
        assert c.get("/protected").status_code == 401


def test_boundary(provider):
    c = provider.client()
    for route in ["start", "switch", "logout"]:
        for origin in ("null", "https://other.invalid"):
            assert (
                c.post("/auth/" + route, headers={"origin": origin}).status_code == 403
            )
    assert c.get("/", headers={"host": "other.invalid"}).status_code == 403
    assert TestClient(provider.app, base_url=app.ORIGIN).get("/").status_code == 403
    assert c.get("/protected?token=bad").status_code == 403
    assert c.get("/docs").status_code == 404


def test_signout_invalidates_copied_cookie(provider):
    c = provider.client()
    provider.sign(c)
    previous = c.cookies[app.SESSION]
    assert previous.encode() not in provider.path.read_bytes()
    assert (
        c.post(
            "/auth/logout", headers={"origin": "https://not-wst.invalid"}
        ).status_code
        == 403
    )
    assert c.get("/protected").status_code == 200
    c.post("/auth/logout")
    assert (
        provider.client()
        .get("/protected", headers={"cookie": app.SESSION + "=" + previous})
        .status_code
        == 401
    )


def test_external_address_needs_google_authority(provider):
    claims = {
        "iss": app.ISSUER,
        "sub": "external",
        "email_verified": True,
        "email": "house@example.org",
    }
    config = {**CONFIG, "Charlie": claims["email"]}
    with closing(listener.connect(provider.path)) as db:
        assert listener.enroll(db, claims, config, provider.now) is None
        assert listener.enroll(db, dict(claims, hd="example.org"), config, provider.now)


def test_installer_handles_no_values_in_arguments(tmp_path, monkeypatch, capsys):
    import json
    from unittest.mock import Mock

    import install_credentials as installer

    file = tmp_path / "test.json"
    file.write_text(json.dumps({"web": {"redirect_uris": [app.CALLBACK], **CONFIG}}))
    monkeypatch.setattr(installer.sys.stdin, "isatty", lambda: True)
    answers = iter([str(file)] + [CONFIG["Charlie"]] * 2 + [CONFIG["Val"]] * 2)
    monkeypatch.setattr(installer.getpass, "getpass", lambda _: next(answers))
    send = Mock()
    monkeypatch.setattr(installer.subprocess, "run", send)
    installer.main()
    assert file.stat().st_mode & 0o777 == 0o600
    assert json.loads(send.call_args.kwargs["input"]) == CONFIG
    output = capsys.readouterr()
    for value in CONFIG.values():
        assert value not in str(send.call_args.args) + output.out + output.err
