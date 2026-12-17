"""Exercise runtime lifecycle on real FastAPI and three Firefox browser contexts.

Run with a Python environment that has Playwright, with Firefox installed,
FFmpeg on PATH, and the repository's application dependencies in .venv.
"""

import json
import os
import socket
import sqlite3
import subprocess
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlopen

from firefox_runner import launch_firefox
from playwright.sync_api import Browser, Page, WebSocketRoute, expect, sync_playwright

ROOT = Path(__file__).resolve().parents[2]
APP_PYTHON = ROOT / ".venv/bin/python"
SEED = """
import runpy
import sys
from pathlib import Path
from who_sings_that.database import (
    create_playlist_with_composition, create_sqlite_engine,
)

from who_sings_that.database.initialize import initialize_database

root = Path(sys.argv[1])
database = root / "catalog.sqlite3"
initialize_database(database)
engine = create_sqlite_engine(database)
helpers = runpy.run_path("tests/test_application_start_game.py")
tracks = [
    helpers["import_track"](engine, track.name)
    for track in sorted((root / "music").iterdir())
]
leaf = create_playlist_with_composition(engine, "Nested Songs", track_ids=tracks)
create_playlist_with_composition(
    engine, "Middle Songs", child_playlist_ids=[leaf.playlist.playlist_id],
)
engine.dispose()
"""
EDIT_NESTED_PLAYLIST = """
import sys
from pathlib import Path
from who_sings_that.database import (
    create_playlist, create_sqlite_engine, get_playlist_edit_state, list_playlists,
    list_tracks, save_playlist_composition,
)

root = Path(sys.argv[1])
adjustment = sys.argv[2]
engine = create_sqlite_engine(root / "catalog.sqlite3")
leaf = next(playlist for playlist in list_playlists(engine) if playlist.name == "Nested Songs")
state = get_playlist_edit_state(engine, leaf.playlist_id)
tracks = [track.track_id for track in list_tracks(engine)]
if adjustment == "shrink":
    tracks = tracks[:1]
    create_playlist(engine, "New Playlist")
save_playlist_composition(
    engine, leaf.playlist_id, expected_fingerprint=state.fingerprint, name=leaf.name,
    description=None, track_ids=tracks, child_playlist_ids=state.direct_child_playlist_ids,
)
engine.dispose()
"""


@contextmanager
def server(root: Path, port: int, *, arguments: list[str] | None = None) -> Iterator[str]:
    url = f"http://127.0.0.1:{port}/"
    with (root / "server.log").open("w+") as log:
        process = subprocess.Popen(
            [str(APP_PYTHON), *(arguments or ["-m", "who_sings_that.web"])],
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
    preview = player.locator("#live-scoring")
    expect(preview).to_be_visible()
    expect(preview.locator("[data-score-value=both]")).to_have_text("180")
    button(player, "Buzz In!").click()
    expect(preview).to_be_hidden()
    button(songmaster, "Reveal Answer").click()
    both = songmaster.get_by_role("radio", name="Both")
    both.click()
    # The UI restores the previous choice while it waits for the server.
    accept = button(songmaster, "Accept Score")
    expect(accept).to_be_enabled()
    expect(both).to_be_checked()
    accept.click()
    expect(button(songmaster, "Play Song")).to_be_visible()


def create_composite(browser: Browser, url: str) -> None:
    with browser.new_page(viewport={"width": 1280, "height": 800}) as admin:
        admin.goto(f"{url}admin")
        button(admin, "New Playlist").click()
        admin.get_by_label("Playlist name", exact=True).fill("Lifecycle Songs")
        admin.locator('#source-songs [title="Artist - Song A.mp3"]').dblclick()
        button(admin, "Playlists").click()
        playlists = admin.locator("#source-playlist-rows")
        playlists.get_by_role("rowheader", name="Middle Songs").click()
        playlists.get_by_role("rowheader", name="Nested Songs").click(modifiers=["Control"])
        button(admin, "Add Selected").click()
        expect(admin.locator("#draft-counts")).to_have_text(
            "Direct songs: 1 · Included playlists: 2 · Resolved songs: 2"
        )
        button(admin, "Save").click()
        composition = admin.locator("#playlist-rows tr").filter(
            has=admin.get_by_role("rowheader", name="Lifecycle Songs", exact=True)
        )
        expect(composition.locator(".number")).to_have_text(["1", "2", "2"])


def run(browser: Browser, root: Path, port: int) -> None:
    contexts = [browser.new_context(viewport={"width": 1280, "height": 800}) for _ in range(3)]
    steve, barney, windows = [context.new_page() for context in contexts]
    for page in (steve, barney, windows):
        page.set_default_timeout(9000)
    windows_frames = capture(windows)
    try:
        with server(root, port) as url:
            create_composite(browser, url)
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
            steve.locator("#settings-plateau").fill("30")
            button(steve, "Save Settings").click()
            expect(button(steve, "Playback Settings")).to_have_attribute("aria-expanded", "false")
            root_choice = steve.locator(".playlist-choice").filter(has_text="Lifecycle Songs")
            expect(root_choice.locator("small")).to_have_text("2 songs")
            playlist = root_choice.locator("input")
            playlist.click()
            expect(playlist).to_be_checked()
            button(steve, "Back to Lobby").click()
            subprocess.run([str(APP_PYTHON), "-c", EDIT_NESTED_PLAYLIST, str(root), "shrink"], cwd=ROOT, check=True)
            button(steve, "Controls").click()
            expect(root_choice.locator("small")).to_have_text("1 song")
            expect(steve.locator(".playlist-choice").filter(has_text="New Playlist")).to_be_visible()
            expect(steve.locator("#playlist-locked")).to_have_text("Prepared selection: Lifecycle Songs · 2 songs")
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
            assert score == "180 pts"
            barney.reload()
            connect(barney)
            expect(original_row.locator(".participant-score")).to_have_text(score)
            expect(barney.locator("#song-position")).to_contain_text("1")
            barney_context = barney.context
            barney.close()

            # A known member absent at round preparation still cannot buzz on resume.
            button(windows, "Controls").click()
            windows.locator("#disconnect").click()
            windows.locator("#confirm-action").click()
            expect(steve.locator("#participant-list .participant").filter(
                has_text="Windows"
            )).to_contain_text("Disconnected")
            button(steve, "Play Song").click()
            live_preview = steve.locator("#live-scoring")
            expect(live_preview).to_be_visible()
            connect(windows)
            expect(windows.get_by_role("heading", name="Song Playing")).to_be_visible()
            expect(button(windows, "Buzz In!")).to_be_disabled()
            expect(windows.locator("#live-scoring")).to_be_hidden()
            button(steve, "End Game…").click()
            steve.locator("#confirm-action").click()
            expect(live_preview).to_be_hidden()
            expect(steve.get_by_role("heading", name="Game Over")).to_be_visible()
            button(steve, "Close Game").click()
            subprocess.run([str(APP_PYTHON), "-c", EDIT_NESTED_PLAYLIST, str(root), "restore"], cwd=ROOT, check=True)
            button(windows, "Create Game").click()
            expect(windows.locator("#selected-playlist")).to_have_text("Lifecycle Songs · 2 songs")
            expect(button(windows, "Start Game")).to_be_enabled()
            button(steve, "Join Game").click()
            button(windows, "Controls").click()
            button(windows, "Playback Settings").click()
            windows.locator("#settings-duration").fill("8")
            windows.locator("#settings-plateau").fill("100")
            button(windows, "Save Settings").click()
            expect(button(windows, "Playback Settings")).to_have_attribute("aria-expanded", "false")
            button(windows, "Back to Lobby").click()
            button(windows, "Scoring Guide").click()
            expect(windows.locator("#guide-curve .scoring-time-label")).to_have_text(
                ["0s (0%)", "8s (100%)"]
            )
            expect(windows.locator("#guide-plateau-duration")).to_have_text("8.00s")
            windows.get_by_role("dialog", name="Scoring Guide").get_by_role("button", name="Close").click()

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
            button(windows, "Transfer Songmaster…").click()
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
            browser = launch_firefox(playwright.firefox)
            try:
                run(browser, root, port)
                with server(root, port) as url:
                    check_audio_test_discard(browser, url)
                    check_cross_game_name_collision(browser, url)
                with server(root, port) as url:
                    check_competing_tabs_during_automatic_restore(browser, url)
                    check_entry_scoring_guide_after_closure(browser, root, url)
            finally:
                browser.close()


def check_audio_test_discard(browser: Browser, url: str) -> None:
    page = browser.new_page()
    sent = []
    page.on("websocket", lambda ws: ws.on("framesent", lambda raw: sent.append(json.loads(raw))))
    try:
        page.goto(f"{url}audio-test")
        button(page, "Connect to Game").click()
        page.locator("#display-name").fill("Diagnostic Songmaster")
        button(page, "Create Game").click()
        expect(page.locator("#game-state")).to_have_text("lobby")
        game_id = page.locator("#game-id").inner_text()
        button(page, "Discard Game").click()
        expect(page.locator("#game-state")).to_have_text("no game")
        discard = next(message for message in sent if message["type"] == "cancel_game")
        assert discard["payload"] == {"game_session_id": game_id}
        button(page, "Create Game").click()
        expect(page.locator("#game-state")).to_have_text("lobby")
        assert page.locator("#game-id").inner_text() != game_id
        button(page, "Discard Game").click()
        expect(page.locator("#game-state")).to_have_text("no game")
        print("PASS live Firefox Audio Test discard and replacement game")
    finally:
        page.close()


def check_cross_game_name_collision(browser: Browser, url: str) -> None:
    original = browser.new_page(viewport={"width": 360, "height": 640})
    current = browser.new_page(viewport={"width": 1280, "height": 800})
    try:
        original.goto(url)
        connect(original)
        identify(original, "Alex")
        button(original, "Create Game").click()
        button(original, "End Game…").click()
        original.locator("#confirm-action").click()
        button(original, "Close Game").click()
        token = original.evaluate("localStorage.getItem('wst.browserToken.v1')")
        original.reload()

        current.goto(url)
        connect(current)
        identify(current, "Alex")
        button(current, "Create Game").click()
        connect(original)
        expect(original.get_by_role("heading", name="Enter Your Player Name")).to_be_visible()
        expect(original.locator("#display-name")).to_have_value("Alex")
        expect(original.locator("#error")).to_have_text("That display name is already in use.")
        button(original, "Continue").click()
        expect(original.locator("#error")).to_be_visible()
        identify(original, "Alecks")
        button(original, "Join Game").click()
        expect(original.get_by_role("heading", name="Game Lobby")).to_be_visible()
        alecks = current.locator("#participant-list .participant").filter(has_text="Alecks")
        expect(alecks.locator(".participant-score")).to_have_text("0 pts")
        expect(button(current, "End Game…")).to_be_visible()
        expect(button(original, "End Game…")).to_be_hidden()
        assert original.evaluate("localStorage.getItem('wst.browserToken.v1')") == token
        assert original.evaluate("localStorage.getItem('wst.lastPlayerName.v1')") == "Alecks"
        original.reload()
        connect(original)
        expect(original.get_by_role("heading", name="Game Lobby")).to_be_visible()
        expect(alecks).to_have_count(1)
        print("PASS live Firefox cross-game name collision and rejoin")
    finally:
        original.close()
        current.close()


def check_competing_tabs_during_automatic_restore(browser: Browser, url: str) -> None:
    with browser.new_context() as context:
        original, replacement = context.new_page(), context.new_page()
        attempts = []
        held_results = []
        close_codes = []
        replacement_states = []

        def route_original(client: WebSocketRoute) -> None:
            server_socket = client.connect_to_server()
            attempts.append((client, server_socket))
            attempt = len(attempts)
            resume_id = None

            def outgoing(raw: str | bytes) -> None:
                nonlocal resume_id
                message = json.loads(raw)
                if message["type"] == "resume_player":
                    resume_id = message["request_id"]
                server_socket.send(raw)

            def incoming(raw: str | bytes) -> None:
                message = json.loads(raw)
                # The actual server has already registered and bound the
                # recovering tab. Hold completion of its browser handshake.
                if attempt == 2 and message["type"] == "result" and message["request_id"] == resume_id:
                    held_results.append(message)
                else:
                    client.send(raw)

            def closed(code: int, reason: str) -> None:
                close_codes.append((attempt, code))
                client.close(code=code, reason=reason)

            client.on_message(outgoing)
            server_socket.on_message(incoming)
            server_socket.on_close(closed)

        def record_replacement_state(raw: str | bytes) -> None:
            message = json.loads(raw)
            if message["type"] == "state_snapshot":
                replacement_states.append(message["payload"])

        original.route_web_socket("**/ws", route_original)
        original.clock.install()
        replacement.on("websocket", lambda ws: ws.on("framereceived", record_replacement_state))
        original.goto(url)
        connect(original)
        identify(original, "Returning Host")
        button(original, "Create Game").click()
        expect(original.locator("#lobby-view")).to_be_visible()
        replacement.goto(url)
        client, server_socket = attempts[0]
        client.close(code=1012)
        server_socket.close(code=1012)
        expect(original.locator("#connection-label")).to_have_text("Reconnecting…")
        deadline = time.monotonic() + 5
        while not held_results and time.monotonic() < deadline:
            original.wait_for_timeout(25)
        assert len(held_results) == 1 and held_results[0]["ok"], held_results
        resumed = held_results[0]["result"]

        connect(replacement)
        expect(replacement.locator("#lobby-view")).to_be_visible()
        expect(original.locator("#error")).not_to_be_empty()
        assert (2, 4001) in close_codes
        original.clock.run_for(8_000)
        assert len(attempts) == 2, "The replaced tab opened another automatic socket."
        expect(original.locator("#error")).to_contain_text("replaced")
        expect(original.locator("#connection-view")).to_be_visible()
        expect(replacement.locator("#lobby-view")).to_be_visible()
        expect(button(replacement, "End Game…")).to_be_visible()
        current = replacement_states[-1]
        assert current["game_session_id"] == resumed["game_session_id"]
        assert current["recipient"]["public_participant_id"] == resumed["public_participant_id"]
        button(replacement, "End Game…").click()
        replacement.locator("#confirm-action").click()
        expect(replacement.locator("#finished-view")).to_be_visible()

        connect(original)
        expect(original.locator("#finished-view")).to_be_visible()
        expect(replacement.locator("#error")).to_contain_text("replaced")
        assert len(attempts) == 3
        # A successful Songmaster command proves explicit Connect restored authority.
        button(original, "Close Game").click()
        expect(button(original, "Create Game")).to_be_enabled()
        print("PASS live Firefox competing tabs during automatic restore and explicit Connect")


def check_entry_scoring_guide_after_closure(browser: Browser, root: Path, url: str) -> None:
    def check_guide(page: Page, both_points: str) -> None:
        page.locator("#entry-scoring-guide-button").click()
        guide = page.get_by_role("dialog", name="Scoring Guide")
        expect(guide.locator('[data-guide-base="both"]')).to_have_text(both_points)
        guide.get_by_role("button", name="Close", exact=True).click()

    pages = [browser.new_page() for _ in range(3)]
    host, guest, observer = pages
    try:
        for page, name in zip(pages, ("Guide Host", "Guide Guest", "Observer"), strict=True):
            page.goto(url)
            connect(page)
            identify(page, name)
            check_guide(page, "60")

        for discard, points in ((True, "73"), (False, "82")):
            button(host, "Create Game").click()
            button(guest, "Join Game").click()
            expect(guest.locator("#lobby-view")).to_be_visible()
            expect(button(observer, "Join Game")).to_be_visible()
            with sqlite3.connect(root / "catalog.sqlite3") as database:
                database.execute(
                    "UPDATE scoring_configuration SET both_base_score = ?", (points,),
                )
            if discard:
                button(host, "Controls").click()
                button(host, "Discard Game…").click()
                host.locator("#confirm-action").click()
            else:
                button(host, "End Game…").click()
                host.locator("#confirm-action").click()
                button(host, "Close Game").click()
            for page in pages:
                expect(button(page, "Create Game")).to_be_enabled()
                check_guide(page, points)
        print("PASS live Firefox entry Scoring Guide after Discard Game and Close Game")
    finally:
        for page in pages:
            page.close()


if __name__ == "__main__":
    main()
