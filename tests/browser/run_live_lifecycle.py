"""Exercise runtime lifecycle on real FastAPI and three Firefox browser contexts.

Run with a Python environment that has Playwright, with Firefox installed,
FFmpeg on PATH, and the repository's application dependencies in .venv.
"""

import json
import os
import socket
import subprocess
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlopen

from playwright.sync_api import Browser, Page, expect, sync_playwright

ROOT = Path(__file__).resolve().parents[2]
APP_PYTHON = ROOT / ".venv/bin/python"
SEED = """
import runpy
import sys
from pathlib import Path
from who_sings_that.database import create_sqlite_engine, upgrade_database

root = Path(sys.argv[1])
database = root / "catalog.sqlite3"
upgrade_database(database)
engine = create_sqlite_engine(database)
helpers = runpy.run_path("tests/test_application_start_game.py")
tracks = [
    helpers["import_track"](engine, track.name)
    for track in sorted((root / "music").iterdir())
]
helpers["catalog_playlist"](engine, "Lifecycle Songs", tracks)
engine.dispose()
"""


@contextmanager
def server(root: Path, port: int) -> Iterator[str]:
    url = f"http://127.0.0.1:{port}/"
    with (root / "server.log").open("w+") as log:
        process = subprocess.Popen(
            [str(APP_PYTHON), "-m", "who_sings_that.web"],
            cwd=ROOT,
            env={
                **os.environ,
                "WST_DATABASE_PATH": str(root / "catalog.sqlite3"),
                "WST_MUSIC_ROOT": str(root / "music"),
                "WST_HOST": "127.0.0.1",
                "WST_PORT": str(port),
                "WST_LOG_LEVEL": "warning",
            },
            stdout=log,
            stderr=log,
        )
        try:
            deadline = time.monotonic() + 10
            while time.monotonic() < deadline and process.poll() is None:
                try:
                    with urlopen(url, timeout=0.2):
                        break
                except OSError:
                    time.sleep(0.05)
            else:
                raise AssertionError("Live server did not start")
            yield url
        except BaseException:
            log.seek(0)
            print(log.read(), flush=True)
            raise
        finally:
            if process.poll() is None:
                process.terminate()
                process.wait(timeout=10)


def button(page: Page, name: str):
    return page.get_by_role("button", name=name, exact=True)


def connect(page: Page) -> None:
    expect(page.locator("#connection-view")).to_be_visible()
    expect(page.locator("#entry-view")).to_be_hidden()
    button(page, "Connect to Game").click()


def identify(page: Page, name: str) -> None:
    expect(page.get_by_role("heading", name="Enter Your Player Name")).to_be_visible()
    page.locator("#display-name").fill(name)
    button(page, "Continue").click()


def confirm_output(page: Page, *, lobby: bool) -> None:
    button(page, "Controls").click()
    toggle = page.locator("#music-toggle")
    if toggle.is_checked():
        button(page, "Test Speaker").click()
    else:
        toggle.check()
    button(page, "I Heard It").click()
    expect(page.locator("#music-status")).to_have_text("Ready")
    button(page, "Back to Lobby" if lobby else "Back to Game").click()


def capture(page: Page) -> list[dict]:
    frames: list[dict] = []
    page.on("websocket", lambda ws: ws.on("framereceived", lambda raw: frames.append(json.loads(raw))))
    return frames


def score_round(songmaster: Page, player: Page) -> None:
    button(songmaster, "Play Song").click()
    expect(player.get_by_role("heading", name="Song Playing")).to_be_visible()
    button(player, "Buzz In!").click()
    button(songmaster, "Reveal Answer").click()
    songmaster.get_by_role("radio", name="Both").check()
    button(songmaster, "Accept Score").click()
    expect(button(songmaster, "Play Song")).to_be_visible()


def run(browser: Browser, root: Path, port: int) -> None:
    contexts = [browser.new_context(viewport={"width": 1280, "height": 800}) for _ in range(3)]
    steve, barney, windows = [context.new_page() for context in contexts]
    for page in (steve, barney, windows):
        page.set_default_timeout(9000)
    windows_frames = capture(windows)
    try:
        with server(root, port) as url:
            steve.goto(url)
            connect(steve)
            identify(steve, "Steve")
            button(steve, "Create Game").click()
            for page, name in ((barney, "Barney"), (windows, "Windows")):
                page.goto(url)
                connect(page)
                identify(page, name)
                expect(page.get_by_role("heading", name="Join the Game")).to_be_visible()
                expect(page.locator("#lobby-view")).to_be_hidden()
                if page is windows:
                    page.reload()
                    connect(page)
                    expect(page.get_by_role("heading", name="Join the Game")).to_be_visible()
                    expect(page.locator("#lobby-view")).to_be_hidden()
                button(page, "Join Game").click()

            button(steve, "Controls").click()
            button(steve, "Playback Settings").click()
            steve.locator("#settings-offset").fill("2")
            steve.locator("#settings-duration").fill("7")
            button(steve, "Save Settings").click()
            expect(button(steve, "Playback Settings")).to_have_attribute("aria-expanded", "false")
            playlist = steve.locator('input[name="game-playlist"]').first
            playlist.click()
            expect(playlist).to_be_checked()
            button(steve, "Back to Lobby").click()
            for page in (steve, barney):
                confirm_output(page, lobby=True)
            button(barney, "Controls").click()
            barney.locator("#sound-toggle").uncheck()
            button(barney, "Back to Lobby").click()

            button(steve, "Start Game").click()
            score_round(steve, barney)
            original_row = barney.locator("#participant-list .participant").filter(has_text="Barney")
            score = original_row.locator(".participant-score").inner_text()
            assert score != "0 pts"
            barney.reload()
            connect(barney)
            expect(original_row.locator(".participant-score")).to_have_text(score)
            expect(barney.locator("#song-position")).to_contain_text("1")
            barney_context = barney.context
            barney.close()

            button(steve, "End Game").click()
            steve.locator("#confirm-action").click()
            button(steve, "Close Game").click()
            button(windows, "Create Game").click()
            expect(windows.locator("#selected-playlist")).to_have_text("Lifecycle Songs · 2 songs")
            expect(button(windows, "Start Game")).to_be_enabled()
            button(steve, "Join Game").click()

            barney = barney_context.new_page()
            barney.set_default_timeout(9000)
            barney.goto(url)
            connect(barney)
            expect(barney.get_by_role("heading", name="Game Lobby")).to_be_visible()
            former_row = barney.locator("#participant-list .participant").filter(has_text="Barney")
            expect(former_row.locator(".participant-score")).to_have_text("0 pts")
            button(barney, "Controls").click()
            expect(barney.locator("#music-toggle")).to_be_checked()
            expect(barney.locator("#music-status")).to_have_text("Check Needed")
            expect(barney.locator("#sound-toggle")).not_to_be_checked()
            button(barney, "Back to Lobby").click()

            # The former host retained a verified audio target across Close/Create/Join.
            button(steve, "Controls").click()
            expect(steve.locator("#music-status")).to_have_text("Ready")
            button(steve, "Back to Lobby").click()
            button(windows, "Start Game").click()
            button(windows, "Controls").click()
            expect(windows.locator("#music-status")).to_have_text("Off")
            windows.locator("#transfer-recipient").select_option(label="Steve")
            button(windows, "Transfer Songmaster").click()
            windows.locator("#confirm-action").click()
            button(windows, "Back to Game").click()
            score_round(steve, barney)
            assert not any(frame["type"] in {"prepare_audio", "play_audio"} for frame in windows_frames)
            awarded = former_row.locator(".participant-score").inner_text()
            assert awarded != "0 pts"

            button(barney, "Controls").click()
            button(barney, "Change Player").click()
            barney.locator("#display-name").fill("Eva")
            button(barney, "Change Player").click()
            expect(former_row).to_contain_text("Disconnected")
            expect(former_row.locator(".participant-score")).to_have_text(awarded)
            eva_row = barney.locator("#participant-list .participant").filter(has_text="Eva")
            expect(eva_row.locator(".participant-score")).to_have_text("0 pts")
            button(barney, "Controls").click()
            expect(barney.locator("#music-status")).to_have_text("Off")
            button(barney, "Change Player").click()
            barney.locator("#display-name").fill("bARNEY")
            expect(barney.locator("#name-guidance")).to_contain_text("belongs to another player")
            expect(button(barney, "Change Player")).to_be_disabled()
            barney.evaluate("localStorage.setItem('wst.songAudioEnabled', 'true')")
            token = barney.evaluate("localStorage.getItem('wst.browserToken.v1')")

        with server(root, port) as url:
            barney.goto(url)
            connect(barney)
            expect(barney.get_by_role("heading", name="Enter Your Player Name")).to_be_visible()
            expect(barney.locator("#display-name")).to_have_value("Eva")
            assert barney.evaluate("localStorage.getItem('wst.browserToken.v1')") != token
            button(barney, "Continue").click()
            button(barney, "Create Game").click()
            expect(barney.locator("#selected-playlist")).to_have_text("None Selected")
            expect(button(barney, "Start Game")).to_be_disabled()
            button(barney, "Controls").click()
            expect(barney.locator("#music-status")).to_have_text("Off")
            expect(barney.locator("#sound-toggle")).not_to_be_checked()
        print("PASS live FastAPI/Firefox lifecycle across three browser contexts and a server restart")
    finally:
        for context in contexts:
            context.close()


def main() -> None:
    with TemporaryDirectory(prefix="wst-live-lifecycle-") as folder:
        root = Path(folder)
        music = root / "music"
        music.mkdir()
        track = music / "Artist - Song A.mp3"
        subprocess.run(
            ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=frequency=440:duration=12",
             "-c:a", "libmp3lame", str(track)],
            check=True,
        )
        (music / "Artist - Song B.mp3").write_bytes(track.read_bytes())
        subprocess.run([str(APP_PYTHON), "-c", SEED, str(root)], cwd=ROOT, check=True)
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            port = listener.getsockname()[1]
        with sync_playwright() as playwright:
            browser = playwright.firefox.launch()
            try:
                run(browser, root, port)
            finally:
                browser.close()


if __name__ == "__main__":
    main()
