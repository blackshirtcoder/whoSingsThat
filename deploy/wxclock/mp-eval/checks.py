"""Run only on Steve with Playwright, fake credentials and a disposable catalog."""

import json
import os
import shlex
import shutil
import socket
import subprocess
import time
from pathlib import Path
from tempfile import TemporaryDirectory

import copy_media
import launcher
from playwright.sync_api import sync_playwright

from who_sings_that.database import listeners
from who_sings_that.database.migration import open_database

HERE = Path(__file__).resolve().parent


def prepare(base):
    original = base / "originals"
    original.mkdir()
    queue = []
    lines = []
    for i in range(1, 16):
        track = original / f"song{i}.mp3"
        track.write_bytes(b"0123456789")
        info = track.stat()
        queue.append(
            {
                "artist": "Test",
                "title": f"Song {i}",
                "seconds": 45,
                "size": 10,
                "inode": info.st_ino,
                "mtime": info.st_mtime_ns,
            }
        )
        lines.append(f'BindReadOnlyPaths="-{track}:/opt/mp-auth/audio/{i}.mp3"')
    manifest = base / "queue.json"
    manifest.write_text(json.dumps(queue))
    mounts = base / "mounts"
    mounts.write_text("\n".join(lines))
    copy_media.copy(original, manifest, mounts, base / "media")
    track.write_bytes(b"replaced")
    try:
        copy_media.copy(original, manifest, mounts, base / "stale")
    except ValueError:
        pass
    else:
        raise AssertionError("Accepted changed media")
    assert (base / "media/Rock/15.mp3").read_bytes() == b"0123456789"


def rollback(base):
    # Exercise the real script with remapped fixture paths and unit commands.
    root = base / "rollback"
    root.mkdir()
    override = root / "override"
    override.write_bytes((HERE / "90-mp-eval.conf").read_bytes())
    shutil.copyfile(override, root / "90-mp-eval.conf")
    (root / "original").write_text("original")
    (root / "armed").touch()
    (root / "app").mkdir()
    (root / "evaluation-id").write_text("disposable")
    (root / "app/evaluation-id").write_text("disposable")
    script = (HERE / "restore.sh").read_text()
    for path, new in [
        ("/run/mp-eval-ingress", str(root)),
        ("/run/systemd/system/mp-https.service.d/90-mp-eval.conf", str(override)),
        ("/etc/mp-https/Caddyfile", str(root / "original")),
        ("/opt/mp-eval", str(root / "app")),
    ]:
        if path not in script:
            raise RuntimeError("Rollback fixture no longer matches deployment")
        script = script.replace(path, shlex.quote(new))
    if any(
        path in script for path in ("/opt/mp-eval", "/run/systemd/", "/etc/mp-https/")
    ):
        raise RuntimeError("Unmapped rollback path")
    stub = 'systemctl() { echo "$*" >>actions; }\ncurl() { return 0; }\n'
    subprocess.run(["bash", "-c", stub + script], check=True, cwd=root)
    assert not override.exists() and not (root / "app").exists()
    assert (root / "completed").exists() and (
        root / "original"
    ).read_text() == "original"
    actions = (root / "actions").read_text()
    assert "restart mp-https.service" in actions and "wst.service" not in actions


def check(base, sock):
    config = {
        "Charlie": "fixture1@gmail.com",
        "Val": "fixture2@gmail.com",
        "client_id": "fixture",
        "client_secret": "fixture",
    }
    db = base / "evaluation.sqlite3"
    import asyncio

    asyncio.run(launcher.serve(sock, db, base / "media", config))


def browser(base, address):
    import http.client
    import ssl

    for _ in range(150):
        if (base / "evaluation.sqlite3").exists():
            break
        time.sleep(0.1)
    ctx = ssl.create_default_context(
        cafile=Path(os.environ["CREDENTIALS_DIRECTORY"]) / "chain.pem"
    )

    def request(path, status):
        c = http.client.HTTPSConnection("localhost", address, context=ctx, timeout=4)
        c.request("GET", path)
        r = c.getresponse()
        assert r.status == status, (path, r.status)
        c.close()

    request("/api/player/cleanup", 401)
    request("/static/player.webmanifest", 200)
    request("/docs", 404)
    engine = open_database(base / "evaluation.sqlite3")
    try:
        with engine.connect() as c:
            assert c.exec_driver_sql("select count(*) from tracks").scalar() == 15
            assert c.exec_driver_sql("select count(*) from listeners").scalar() == 2
        token = listeners.enroll(
            engine,
            {
                "iss": listeners.ISSUER,
                "sub": "fixture",
                "email": "fixture1@gmail.com",
                "email_verified": True,
            },
            int(time.time()),
        )
        assert token
        url = f"https://localhost:{address}"
        with sync_playwright() as pw:
            firefox = pw.firefox.launch(executable_path=os.environ["WST_TEST_FIREFOX"])
            context = firefox.new_context(ignore_https_errors=True)
            context.add_cookies(
                [
                    {
                        "name": "__Host-wst-session",
                        "value": token,
                        "url": url,
                        "httpOnly": True,
                        "secure": True,
                    },
                    {
                        "name": "__Host-mp-session",
                        "value": "untouched",
                        "url": url,
                        "secure": True,
                    },
                ]
            )
            page = context.new_page()
            page.set_default_timeout(6000)
            page.goto(url)
            page.click("[data-source=playlist]")
            page.click("text=Listening test")
            page.wait_for_selector("#browse", state="hidden")
            assert page.locator("#count").text_content() == "1 of 15"
            assert (
                page.evaluate("""async()=> (await fetch('/api/player/tracks/1/media',
               {headers:{Range:'bytes=0-2'}})).status""")
                == 206
            )
            page.evaluate(
                "localStorage['mp03-recent']='keep';localStorage['wst.player.v1.other']='keep'"
            )
            page.goto(url + "/api/player/cleanup")
            assert page.evaluate("localStorage.length") == 4
            page.click("button")
            page.wait_for_selector("button[aria-label='Sign in with Google']")
            assert page.evaluate("Object.keys(localStorage).sort()") == [
                "mp03-recent",
                "wst.player.v1.other",
            ]
            assert [c["name"] for c in context.cookies()] == ["__Host-mp-session"]
            firefox.close()
        assert not listeners.current(engine, token, int(time.time()))
    finally:
        engine.dispose()


def run(base):
    from multiprocessing import get_context

    prepare(base)
    rollback(base)
    sock_path = base / "socket"
    with socket.socket(socket.AF_UNIX) as sock, socket.socket() as addr:
        addr.bind(("127.0.0.1", 0))
        port = addr.getsockname()[1]
        addr.close()
        sock.bind(str(sock_path))
        sock.listen()
        process = get_context("spawn").Process(target=check, args=(base, sock))
        process.start()
        try:
            rules = (HERE.parent / "player/Caddyfile").read_text()
            rules = (
                rules.replace("https://:443", f"https://:{port}")
                .replace("192.168.1.49 100.126.165.88", "127.0.0.1")
                .replace("/run/wst-private.sock", str(sock_path))
            )
            rules = rules.replace(
                "host wxclock-ts.tail0ef8e2.ts.net", "host localhost"
            ).replace(
                f"reverse_proxy unix/{sock_path}",
                f"""reverse_proxy unix/{sock_path} {{
            header_up Host wxclock-ts.tail0ef8e2.ts.net
            header_up Origin https://wxclock-ts.tail0ef8e2.ts.net
        }}""",
            )
            (base / "Caddyfile").write_text(rules)
            with subprocess.Popen(
                [
                    os.environ["CADDY"],
                    "run",
                    "--config",
                    "Caddyfile",
                    "--adapter",
                    "caddyfile",
                ],
                cwd=base,
                env=dict(os.environ, HOME=str(base)),
                stderr=subprocess.DEVNULL,
            ) as proxy:
                try:
                    browser(base, port)
                finally:
                    proxy.terminate()
        finally:
            process.terminate()
            process.join(timeout=15)
    print(
        "PASS 15 copies, stale source refusal, rollback rehearsal, socket, TLS, private playlist, range and scoped Firefox cleanup"
    )


if __name__ == "__main__":
    if os.geteuid() == 0 or not __debug__:
        raise SystemExit("Run unprivileged on Steve with assertions enabled")
    with TemporaryDirectory() as directory:
        run(Path(directory))
