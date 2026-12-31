"""Run the real player on loopback HTTPS with two throwaway authenticated browsers."""

import json
import os
import socket
import subprocess
import tempfile
import threading
import time
from pathlib import Path

import uvicorn
from playwright.sync_api import sync_playwright

import app
from media_checks import session, track
from proof_checks import CONFIG


def fixture(root):
    db = root / "test.sqlite3"
    for n in range(1, 5):
        subprocess.run(
            [
                "ffmpeg",
                "-loglevel",
                "error",
                "-f",
                "lavfi",
                "-i",
                f"sine=frequency={300 + n * 60}:duration=2.5",
                "-codec:a",
                "libmp3lame",
                "-b:a",
                "128k",
                str(root / f"{n}.mp3"),
            ],
            check=True,
        )
    subprocess.run(
        [
            "/usr/bin/openssl",
            "req",
            "-x509",
            "-newkey",
            "rsa:2048",
            "-nodes",
            "-days",
            "1",
            "-subj",
            "/CN=localhost",
            "-keyout",
            str(root / "key"),
            "-out",
            str(root / "cert"),
        ],
        check=True,
        stderr=subprocess.DEVNULL,
    )
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    app.HOST = f"127.0.0.1:{sock.getsockname()[1]}"
    app.ORIGIN = "https://" + app.HOST
    queue = [track(root / f"{n}.mp3", 2.5) for n in range(1, 5)]
    server = app.create(CONFIG, db, queue=queue, audio_root=root)

    async def proxy(scope, receive, send):
        if scope["type"] == "http":
            scope["headers"].append((b"x-forwarded-proto", b"https"))
        await server(scope, receive, send)

    uv = uvicorn.Server(
        uvicorn.Config(
            proxy,
            ssl_keyfile=root / "key",
            ssl_certfile=root / "cert",
            access_log=False,
            log_level="error",
            ws="none",
        )
    )
    thread = threading.Thread(target=uv.run, kwargs={"sockets": [sock]}, daemon=True)
    thread.start()
    for _ in range(100):
        if uv.started:
            return db, uv, thread
        time.sleep(0.05)
    raise RuntimeError("Fixture did not start")


def check(browser, db):
    errors = []

    def page():
        ctx = browser.new_context(
            ignore_https_errors=True, viewport={"width": 390, "height": 780}
        )
        ctx.add_cookies(
            [
                {
                    "name": app.SESSION,
                    "value": session(db, int(time.time())),
                    "url": app.ORIGIN + "/",
                    "secure": True,
                    "httpOnly": True,
                    "sameSite": "Lax",
                }
            ]
        )
        tab = ctx.new_page()
        tab.on("pageerror", lambda exc: errors.append(str(exc)))
        tab.set_default_timeout(9000)
        tab.goto(app.ORIGIN)
        tab.wait_for_selector("#toggle")
        return tab

    a, b = page(), page()
    try:
        assert a.locator("audio").count() == 1
        assert a.locator("#title").text_content() == "Test <track> 1"
        a.evaluate("window.original=document.querySelector('audio')")
        a.click("#toggle")
        a.wait_for_function("original.currentTime > .2")
        a.click("#toggle")
        assert a.evaluate("original.paused")
        a.locator("#seek").evaluate(
            "s=>{s.value=1.1;s.dispatchEvent(new Event('input'));s.dispatchEvent(new Event('change'))}"
        )
        a.wait_for_function("Math.abs(original.currentTime-1.1)<.12")
        a.click("#next")
        assert a.locator("#title").text_content().endswith("2")
        assert b.locator("#title").text_content().endswith("1")
        a.click("#prev")
        a.click("#toggle")
        a.wait_for_function(
            "document.querySelector('#status').textContent.startsWith('Queue finished')",
            timeout=20000,
        )
        assert a.evaluate("original===document.querySelector('audio')")
        assert b.evaluate("document.querySelector('audio').paused")
        events = a.evaluate("JSON.parse(localStorage.getItem('mp03-recent'))")
        assert [e[3] for e in events if e[2] == "auto"] == [2, 3, 4]
        assert [e[3] for e in events if e[2] == "ended"] == [1, 2, 3, 4]
        assert a.evaluate(
            "!navigator.mediaSession?.metadata || navigator.mediaSession.metadata.title.endsWith('4')"
        )
        a.wait_for_timeout(500)
        assert any(
            json.loads(f.read_bytes())[3][-1][2] == "done"
            for f in (db.parent / "traces").glob("*.json")
        )
        print(
            browser.version,
            "play/pause, seek, independent clients and three automatic transitions passed",
            flush=True,
        )
        missing = db.parent / "2.mp3"
        backup = missing.rename(db.parent / "temp.mp3")
        try:
            b.click("#toggle")
            b.wait_for_function(
                "document.querySelector('#status').textContent.includes('Retrying')"
            )
            assert b.locator("#title").text_content().endswith("2")
        finally:
            backup.rename(missing)
        b.evaluate("window.dispatchEvent(new Event('online'))")
        b.wait_for_function("document.querySelector('audio').currentTime>.3")
        assert b.locator("#title").text_content().endswith("2")
        b.click("#toggle")
        b.evaluate("window.dispatchEvent(new Event('online'))")
        assert b.evaluate("document.querySelector('audio').paused")
        b.evaluate("""() => {
            const el=document.querySelector('audio');
            const real=el.play.bind(el);
            el.play=()=>{el.play=real; return Promise.reject(new DOMException('blocked','NotAllowedError'))};
        }""")
        b.click("#toggle")
        b.wait_for_function(
            "document.querySelector('#status').textContent.includes('Browser paused')"
        )
        b.click("#toggle")
        b.wait_for_function("!document.querySelector('audio').paused")
        # Simulate a network media error in mid-track after actual progress.
        b.wait_for_function("document.querySelector('audio').currentTime > .8")
        b.evaluate("""() => {
            const el=document.querySelector('audio');
            el.dispatchEvent(new Event('timeupdate'));
            Object.defineProperty(el,'error',{value:{code:2},configurable:true});
            el.dispatchEvent(new Event('error'));
            delete el.error;
        }""")
        b.wait_for_function(
            "document.querySelector('#status').textContent.includes('Retrying')"
        )
        b.evaluate("window.dispatchEvent(new Event('online'))")
        b.wait_for_function("document.querySelector('#status').textContent==='Playing'")
        assert b.evaluate("document.querySelector('audio').currentTime >= .75")
        assert b.locator("#title").text_content().endswith("2")
        b.evaluate("""() => {
            const el=document.querySelector('audio');
            el.pause();
        }""")
        b.wait_for_function("document.querySelector('#toggle').textContent==='Play'")
        assert not errors, errors
        print(
            browser.version,
            "missing next track, online recovery, pause, blocked play and manual recovery passed",
            flush=True,
        )
        # Drop real loopback requests, including diagnostic uploads, on a fresh page.
        offline = page()
        offline.click("#toggle")
        offline.wait_for_function("document.querySelector('audio').currentTime > .1")
        # A successful load must supersede a stale offline signal, even if
        # neither the online event nor an upload response arrives first.
        offline.evaluate("""() => {
            window.dispatchEvent(new Event("offline"));
            if (!document.querySelector("#offline").textContent) throw Error("no warning");
            document.querySelector("audio").dispatchEvent(new Event("loadedmetadata"));
            if (document.querySelector("#offline").textContent) throw Error("stale warning");
        }""")
        offline.context.set_offline(True)
        try:
            offline.click("#next")
            offline.wait_for_function(
                "document.querySelector('#status').textContent.includes('Retrying')"
            )
            offline.wait_for_function(
                "document.querySelector('#delivery').textContent.includes('pending')"
            )
        finally:
            offline.context.set_offline(False)
        offline.wait_for_function(
            "document.querySelector('#status').textContent==='Playing'"
        )
        assert offline.locator("#title").text_content().endswith("2")
        offline.click("#toggle")
        offline.locator("#player summary").click()
        offline.wait_for_function(
            "document.querySelector('#delivery').textContent.includes('saved')"
        )
        saved = [
            json.loads(f.read_bytes())[3] for f in (db.parent / "traces").glob("*.json")
        ]
        assert any(
            {"offline", "retry", "online", "playing", "pause"} <= {e[2] for e in events}
            and events[-1][2:4] == ["pause", 2]
            for events in saved
        )
        assert not errors, errors
        print(browser.version, "offline selection, recovery and trace delivery passed")
    except Exception:
        print("errors", errors)
        for tab in (a, b):
            print(
                tab.locator("body").inner_text()[:380],
                tab.evaluate(
                    "JSON.parse(localStorage.getItem('mp03-recent')||'[]').slice(-10)"
                ),
            )
        raise


def main():
    with tempfile.TemporaryDirectory() as directory, sync_playwright() as p:
        db, uv, thread = fixture(Path(directory))
        try:
            for engine, opts in [
                (p.chromium, {}),
                (p.firefox, {"executable_path": os.environ["WST_TEST_FIREFOX"]}),
            ]:
                browser = engine.launch(headless=True, **opts)
                try:
                    check(browser, db)
                finally:
                    browser.close()
        finally:
            uv.should_exit = True
            thread.join(5)


if __name__ == "__main__":
    main()
