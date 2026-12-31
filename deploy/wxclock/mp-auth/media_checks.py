"""Disposable MP-03 media checks. No production credentials or catalog required."""

import json
from contextlib import closing

import pytest
from starlette.testclient import TestClient

import app
import listener
from proof_checks import CONFIG, HEADERS


def track(path, duration):
    info = path.stat()
    return {
        "title": "Test <track> " + path.stem,
        "artist": "Fixture & Co",
        "size": info.st_size,
        "seconds": duration,
        "inode": info.st_ino,
        "mtime": info.st_mtime_ns,
    }


def session(path, now):
    claims = {
        "iss": app.ISSUER,
        "sub": "fixture-1",
        "email": CONFIG["Charlie"],
        "email_verified": True,
    }
    with closing(listener.connect(path)) as db:
        return listener.enroll(db, claims, CONFIG, now)


@pytest.fixture
def setup(tmp_path):
    db = tmp_path / "test.sqlite3"
    root = tmp_path / "music"
    root.mkdir()
    source = root / "1.mp3"
    source.write_bytes(bytes(range(256)) * 4096)
    server = app.create(
        CONFIG, db, lambda: 100, queue=[track(source, 200)], audio_root=root
    )
    with TestClient(server, base_url=app.ORIGIN, headers=HEADERS) as client:
        yield client, db, source


def test_denied(setup):
    c, db, _ = setup
    assert 'id="player"' not in c.get("/").text
    assert c.post("/events").status_code == 401
    for url in ["/audio/1", "/player.js"]:
        assert c.get(url).status_code == 401
        assert c.head(url).status_code == 401
        assert c.get(url, headers={"range": "bytes=0-9"}).status_code == 401
    c.cookies.set(app.SESSION, session(db, 90))
    assert c.get("/audio/1").status_code == 200
    with closing(listener.connect(db)) as connection:
        listener.operate(connection, "disable", "Charlie")
    assert c.get("/audio/1", headers={"range": "bytes=0-9"}).status_code == 401


def test_ranges(setup):
    c, db, source = setup
    c.cookies.set(app.SESSION, session(db, 90))
    html = c.get("/").text
    assert 'id="player"' in html and "Test &lt;track&gt;" in html
    assert str(source) not in html
    assert c.get("/player.js").status_code == 200
    data = source.read_bytes()
    assert c.get("/audio/1").content == data
    head = c.head("/audio/1")
    assert head.headers["content-type"] == "audio/mpeg" and not head.content
    assert head.headers["accept-ranges"] == "bytes"
    assert int(head.headers["content-length"]) == len(data)
    for header, start, end in [
        ("0-127", 0, 127),
        ("800001-", 800001, len(data) - 1),
        ("-37", len(data) - 37, len(data) - 1),
    ]:
        result = c.get("/audio/1", headers={"Range": "bytes=" + header})
        assert result.status_code == 206 and result.content == data[start : end + 1]
        assert result.headers["content-range"] == f"bytes {start}-{end}/{len(data)}"
    assert c.get("/audio/1", headers={"Range": "bytes=9999999-"}).status_code == 416
    assert c.get("/audio/1", headers={"Range": "oops"}).status_code == 400


def test_containment(setup):
    c, db, source = setup
    c.cookies.set(app.SESSION, session(db, 90))
    for url in (
        "/audio/0",
        "/audio/2",
        "/audio/1.mp3",
        "/audio/%2e%2e%2ftest.sqlite3",
        "/audio/",
    ):
        assert c.get(url).status_code == 404
    outside = source.rename(db.parent / "outside.mp3")
    assert c.get("/audio/1").status_code == 404
    source.symlink_to(outside)
    assert c.get("/audio/1").status_code == 404
    source.unlink()
    source.write_bytes(outside.read_bytes())
    assert c.get("/audio/1").status_code == 404


def test_trace(setup):
    c, db, _ = setup
    c.cookies.set(app.SESSION, session(db, 90))

    def submit(i, seq, event="playing"):
        return c.post(
            "/events",
            json=[f"{i:016x}", "Chrome", 141, [[seq, 10000, event, 1, 500, True, 0]]],
        )

    assert submit(1, 1, "secret-url").status_code == 400
    assert c.post("/events", content=b"x" * 50000).status_code == 413
    assert c.post("/events", headers={"origin": "null"}).status_code == 403
    for i in range(10):
        assert submit(i, 3).status_code == 204
    assert submit(9, 1).status_code == 204
    files = list((db.parent / "traces").glob("*.json"))
    assert len(files) == 8 and all(
        json.loads(p.read_text())[3][0][0] == 3 for p in files
    )
