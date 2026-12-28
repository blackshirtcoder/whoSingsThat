"""Real multi-browser surrender, signed scoring and responsive layout checks."""

import socket
import sqlite3
import subprocess
from argparse import ArgumentParser
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from firefox_runner import launch_firefox
from playwright.sync_api import expect, sync_playwright
from run_live_lifecycle import (
    APP_PYTHON,
    SEED,
    button,
    confirm_output,
    connect,
    identify,
    server,
)


def prepare(root: Path, count: int = 2):
    music = root / "music"
    music.mkdir()
    for index in range(count):
        subprocess.run([
            "ffmpeg", "-v", "error", "-f", "lavfi", "-i",
            f"sine=frequency={220 + 30 * index}:duration=90", "-af", "volume=0.15",
            "-c:a", "libmp3lame", str(music / f"Test Tone {index+1}.mp3"),
        ], check=True)
    subprocess.run([str(APP_PYTHON), "-c", SEED, str(root)], check=True)


def capture(page, screenshots, role, phase):
    sizes = [("desktop", 1280, 800), ("phone", 390, 844)]
    if phase == "complete":
        sizes.extend([("pixel", 412, 915), ("narrow", 320, 640)])
    for size, width, height in sizes:
        page.set_viewport_size({"width": width, "height": height})
        page.evaluate("window.scrollTo(0, 0)")
        assert page.locator("#displayed-song").evaluate("""row => {
            const [counter, playlist] = row.children;
            const a = counter.getBoundingClientRect(), b = playlist.getBoundingClientRect();
            const bounds = row.getBoundingClientRect();
            const name = getComputedStyle(playlist), count = getComputedStyle(counter);
            return a.left === bounds.left && a.right < b.left && b.right === bounds.right
                && a.top === b.top && name.textAlign === "right"
                && name.color === getComputedStyle(document.querySelector("#players-title")).color
                && count.color === "rgb(255, 209, 102)"
                && name.fontSize === count.fontSize && name.fontWeight === count.fontWeight
                && playlist.scrollWidth <= playlist.clientWidth + 1
                && playlist.scrollHeight <= playlist.clientHeight + 1;
        }""")
        if size == "narrow":
            # Exercise the longest unbroken name independently of the shuffled fixture.
            assert page.locator(".song-playlist").evaluate("""name => {
                const original = name.textContent;
                name.textContent = "W".repeat(32);
                const fits = name.scrollWidth <= name.clientWidth + 1
                    && name.scrollHeight <= name.clientHeight + 1
                    && name.getBoundingClientRect().bottom <= document.querySelector("#song-answer").getBoundingClientRect().top
                    && document.documentElement.scrollWidth <= innerWidth;
                name.textContent = original;
                return fits;
            }""")
        if phase in ("playing", "surrendered"):
            give_up = page.locator("#surrender").bounding_box()
            graph = page.locator("#live-scoring").bounding_box()
            buzz = page.locator("#buzz").bounding_box()
            assert give_up["height"] >= 44 and give_up["y"] + give_up["height"] <= graph["y"]
            assert graph["y"] + graph["height"] <= buzz["y"] and buzz["y"] + buzz["height"] <= height
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.screenshot(path=screenshots / f"{role}-{size}-{phase}.png", animations="disabled")


PARENT = "Saturday Night Favorites Vol. 14"


def verify(browser, url, screenshots, database):
    frames = []
    host, player, third = [browser.new_page(has_touch=True) for _ in range(3)]
    for page, name in [(host, "Alex"), (player, "Casey"), (third, "Sam")]:
        page.on("websocket", lambda socket: socket.on("framereceived", lambda frame: frames.append(frame)))
        page.set_default_timeout(8000)
        page.goto(url)
        connect(page)
        identify(page, name)
        button(page, "Create Game" if page is host else "Join Game").click()
        expect(page.locator("#lobby-view")).to_be_visible()
        expect(page.locator("#surrender")).to_be_hidden()
    button(host, "Controls").click()
    playlist = host.locator(".playlist-choice").filter(has_text=PARENT).locator("input")
    playlist.click()
    expect(playlist).to_be_checked()
    # The selected deck must survive subsequent admin changes, even before Start.
    with closing(sqlite3.connect(database, autocommit=True)) as connection:
        connection.execute("UPDATE tracks SET release_year = 2001")
        connection.execute("UPDATE playlists SET name='Renamed', name_key='renamed' WHERE name=?", (PARENT,))
    button(host, "Back to Lobby").click()
    confirm_output(host, lobby=True)
    button(host, "Start Game").click()
    # Let the welcome notice clear before capturing either viewport.
    expect(player.locator("#notice")).to_be_hidden(timeout=12000)
    for page in (host, player):
        expect(page.locator(".song-playlist")).to_have_text(PARENT)
    button(host, "Play Song").click()
    roles = [(host, "songmaster"), (player, "player")]
    for page, role in roles:
        expect(page.locator("#surrender-count")).to_have_text("0 of 3 gave up")
        expect(button(page, "Buzz In!")).to_be_enabled()
        expect(button(page, "I Give Up!")).to_have_css("background-color", "rgb(161, 43, 54)")
        expect(page.locator("#song-position")).to_have_text("Song 1 of 2")
        expect(page.locator(".song-playlist")).to_have_text(PARENT)
        capture(page, screenshots, role, "playing")
    for index, (page, _) in enumerate(roles, start=1):
        button(page, "I Give Up!").tap()
        expect(button(page, "You gave up")).to_be_disabled()
        expect(button(page, "Buzz In!")).to_be_disabled()
        expect(third.locator("#surrender-count")).to_have_text(f"{index} of 3 gave up")
        expect(button(third, "Buzz In!")).to_be_enabled()
    for page, role in roles:
        expect(page.locator("#surrender-count")).to_have_text("2 of 3 gave up")
        capture(page, screenshots, role, "surrendered")
    player.reload()
    connect(player)
    expect(button(player, "You gave up")).to_be_disabled()
    expect(player.locator("#surrender-count")).to_have_text("2 of 3 gave up")
    button(third, "I Give Up!").click()
    expect(button(host, "Reveal Answer")).to_be_enabled(timeout=2500)
    for page in (host, player, third):
        expect(page.locator("#surrender-row")).to_be_hidden()
    assert frames and all('"release_year"' not in frame for frame in frames)
    button(host, "Reveal Answer").click()
    answers = {"Wang Chung — Games of Power (1989)", "Ambrosia — How Long (----)"}
    expect(player.locator("#song-answer")).to_be_visible()
    first_answer = player.locator("#song-answer").inner_text()
    answers.remove(first_answer)
    player.reload()
    connect(player)
    for page, role in roles:
        expect(page.locator("#song-answer")).to_have_text(first_answer)
        expect(page.locator("#song-position")).to_have_text("Song 1 of 2")
        expect(page.locator(".song-playlist")).to_have_text(PARENT)
        capture(page, screenshots, role, "complete")
    button(host, "Play Song").click()
    expect(player.locator("#surrender-count")).to_have_text("0 of 3 gave up")
    button(host, "I Give Up!").tap()
    button(player, "Buzz In!").tap()
    button(host, "Reveal Answer").click()
    for page, role in roles:
        expect(page.locator("#song-position")).to_have_text("Song 2 of 2")
        expect(page.locator(".song-playlist")).to_have_text(PARENT)
        expect(page.locator("#song-answer")).to_have_text(next(iter(answers)))
        capture(page, screenshots, role, "scoring")
    host.get_by_role("radio", name="Neither").click()
    expect(player.locator(".participant-provisional")).to_have_text("-9 provisional")
    button(host, "Accept Score").click()
    score = player.locator("#participant-list .participant").filter(has_text="Casey").locator(".participant-score")
    expect(score).to_have_text("-9 pts")
    for choice in ("both", "neither"):
        host.locator("#score-correction summary").click()
        host.locator("#correction-choice").select_option(choice)
        button(host, "Save Correction").click()
        expect(host.locator("#correction-choice")).to_be_hidden()
        if choice == "both":
            expect(score).not_to_have_text("-9 pts")
            assert int(score.inner_text().split()[0]) >= 60
        else:
            expect(score).to_have_text("-9 pts")
    button(host, "Finish Game").click()
    expect(host.locator("#final-standings")).to_be_visible()
    history = f"{url}api/admin/game-history"
    summary, = host.request.get(history).json()["games"]
    game_url = f"{history}/{summary['game_id']}"
    details = host.request.get(game_url).json()
    assert details["neither_base_score"] == -9
    assert [row["final_score"] for row in details["standings"]] == [0, 0, -9]
    first, second = host.request.get(f"{game_url}/rounds").json()["rounds"]
    assert first["round_termination_reason"] == "playback_timeout" and first["awarded_points"] == 0
    assert second["scoring_choice"] == "neither" and second["awarded_points"] == -9
    with closing(sqlite3.connect(database)) as connection:
        assert connection.execute(
            "SELECT artist, release_year FROM completed_game_deck_entries ORDER BY artist"
        ).fetchall() == [("Ambrosia", None), ("Wang Chung", 1989)]
    for page in (host, player, third):
        expect(page.locator("#final-standings .participant-score")).to_have_text(["0 pts", "0 pts", "-9 pts"])
        page.close()


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--screenshots", required=True, type=Path)
    args = parser.parse_args()
    with TemporaryDirectory(prefix="wst-gameplay-") as folder:
        root = Path(folder)
        prepare(root)
        with closing(sqlite3.connect(root / "catalog.sqlite3", autocommit=True)) as database:
            database.execute(
                "UPDATE playlists SET name=?, name_key=? WHERE name='Middle Songs'", (PARENT, PARENT.casefold()),
            )
            database.executemany(
                "UPDATE tracks SET artist = ?, title = ?, release_year = ? WHERE track_id = ?",
                [("Wang Chung", "Games of Power", 1989, 1), ("Ambrosia", "How Long", None, 2)],
            )
            database.execute("UPDATE scoring_configuration SET neither_base_score = '-9'")
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            port = listener.getsockname()[1]
        with server(root, port) as url, sync_playwright() as playwright:
            browser = launch_firefox(playwright.firefox)
            try:
                verify(browser, url, args.screenshots, root / "catalog.sqlite3")
            finally:
                browser.close()
