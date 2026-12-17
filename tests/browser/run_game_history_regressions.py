"""Exercise Game History in Firefox using isolated archive and server fixtures."""

import re
import socket
from argparse import ArgumentParser
from contextlib import contextmanager
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory
from time import monotonic
from uuid import UUID

from firefox_runner import launch_firefox
from playwright.sync_api import Page, expect, sync_playwright
from run_live_lifecycle import button, connect, identify, server

from tools.prepare_game_history_acceptance import BASE, fixture_game, prepare
from who_sings_that.database import create_sqlite_engine, save_completed_game_history

HISTORY = "admin#game-history-workspace"
API = "/api/admin/game-history"
VIEWPORT = {"width": 1280, "height": 800}


@contextmanager
def serve(root):
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    with server(root, port) as url:
        yield url


def rows(page, prefix="game-history"):
    return page.locator(f"#{prefix}-table tbody tr")


def open_game(page, playlist):
    rows(page).filter(has=page.get_by_text(playlist, exact=True)).first.dblclick()
    dialog = page.get_by_role("dialog", name="Game Details")
    expect(button(dialog, "Round Details…")).to_be_enabled()
    return dialog


def open_rounds(page, game, *, empty=False):
    button(game, "Round Details…").click()
    dialog = page.get_by_role("dialog", name="Round Details")
    status = expect(dialog.locator("#round-history-status"))
    if empty:
        status.to_contain_text("No rounds or skipped songs were recorded.")
    else:
        status.to_be_empty()
    return dialog


def verify_sorts(page, prefix, names, numeric, missing, initial_index):
    table = page.locator(f"#{prefix}-table")
    for index, name in enumerate(names):
        heading = button(table, name)
        for ascending in (True, False):
            target = "ascending" if ascending else "descending"
            if heading.locator("..").get_attribute("aria-sort") != target:
                heading.click()
            expect(heading.locator("..")).to_have_attribute("aria-sort", target)
            assert rows(page, prefix).evaluate_all("""(rows, options) => {
              const {index, numeric, missing, ascending, gameDate} = options;
              const collator = new Intl.Collator("en-US", {sensitivity: "base", numeric: true});
              const ids = rows.map((row) => row.historyEntry.id);
              const values = rows.map((row) => {
                if (gameDate) return row.historyEntry.startedOrder;
                const text = row.cells[index].textContent;
                if (missing.includes(text)) return null;
                return numeric ? Number(text.replaceAll(",", "")) : text;
              });
              return values.every((value, i) => {
                if (i === 0) return true;
                const previous = values[i - 1];
                if (previous == null && value != null) return false;
                if (previous != null && value == null) return true;
                const order = value == null ? 0 : numeric ? previous - value : collator.compare(previous, value);
                return order === 0 ? ids[i - 1] < ids[i] : (ascending ? order < 0 : order > 0);
              });
            }""", {
                "index": index, "numeric": index in numeric, "missing": missing,
                "ascending": ascending, "gameDate": prefix == "game-history" and index == initial_index,
            }), (prefix, name, target)


def table_state(page, prefix="game-history"):
    return page.locator(f"#{prefix}-table").evaluate("""(table) => ({
      scroll: table.scrollTop,
      left: table.scrollLeft,
      selected: table.querySelector('[aria-selected="true"]')?.historyEntry.id,
      order: table.querySelector('[aria-sort]')?.textContent,
      direction: table.querySelector('[aria-sort]')?.getAttribute('aria-sort'),
    })""")


def check_sticky(page, prefix, controls):
    scroller = page.locator(f"#{prefix}-table")
    heading = scroller.locator("thead")
    control_top = controls.bounding_box()["y"]
    assert scroller.evaluate("(table) => table.scrollHeight > table.clientHeight")
    scroller.evaluate("(table) => table.scrollTop = 320")
    assert scroller.evaluate("(table) => table.scrollTop") == 320
    assert abs(heading.bounding_box()["y"] - scroller.bounding_box()["y"]) < 3
    assert controls.bounding_box()["y"] == control_top


def timed_action(page: Page, action, assertion):
    start = monotonic()
    action()
    assertion()
    page.evaluate("() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))")
    elapsed = monotonic() - start
    assert elapsed < 3, f"History interaction took {elapsed:.2f} s"
    return elapsed


def verify(page, browser, url):
    errors = []
    requests = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on("request", lambda request: requests.append(request.url.split(url.rstrip("/"))[-1]) if API in request.url else None)
    page.goto(url + HISTORY)
    expect(page.locator("#game-history-count")).to_have_text("605 games shown")
    expect(rows(page)).to_have_count(605)
    assert requests == [API]
    expect(page.locator("#game-history-table th").first).to_have_attribute("aria-sort", "descending")
    expect(rows(page).first.locator("td").first).to_have_text("Nov 14, 2026, 11:29:00 AM")
    expect(rows(page).last.locator("td").first).to_have_text("Not started")
    expect(rows(page).last.locator("td:nth-child(n+5)")).to_have_text(["—", "—"])
    zero_tie = rows(page).filter(has_text="Zero-point Tie")
    expect(zero_tie.locator("td:nth-child(n+5)")).to_have_text(["Riley Chen, Casey Lane", "0"])
    expect(rows(page).first.locator("td").nth(4)).to_have_text("Maya Ortiz, Théo Martin")
    expect(button(page, "Game Details…")).to_be_disabled()
    verify_sorts(
        page, "game-history", ["Date played", "Playlist", "Players", "Rounds", "Winner(s)", "Winning score"],
        {2, 3, 5}, ["—"], 0,
    )
    assert requests == [API]

    workspace = page.get_by_role("region", name="Game History")
    playlist = workspace.get_by_label("Playlist")
    player = workspace.get_by_label("Player")
    playlist.fill("Mix")
    player.fill("lila")
    expect(page.locator("#game-history-count")).to_have_text("1 game shown")
    player.fill("missing player")
    expect(page.locator("#game-history-count")).to_contain_text("No games match the filters.")
    button(workspace, "Clear Filters").click()
    expect(rows(page)).to_have_count(605)
    initial_date_sort = button(page.locator("#game-history-table"), "Date played")
    initial_date_sort.click()
    initial_date_sort.click()

    game = open_game(page, "Friday Night Mix")
    expect(game.locator("#game-history-info")).to_contain_text("Ended by the Songmaster")
    expect(game.locator("#game-history-standings tr")).to_have_count(5)
    expect(game.locator("#game-history-standings td:nth-child(1)")).to_have_text(["1", "1", "3", "3", "3"])
    assert game.locator("table .number").evaluate_all(
        "(cells) => cells.every(cell => getComputedStyle(cell).whiteSpace === 'nowrap')"
    )
    expect(game.locator("#game-history-scoring")).to_contain_text("3.0×")
    assert len(requests) == 2 and not requests[-1].endswith("/rounds")

    rounds = open_rounds(page, game)
    assert requests[-1].endswith("/rounds")
    expect(rounds.locator("#round-history-count")).to_have_text("6 rounds played · 2 songs skipped · 1 voided round")
    expect(rows(page, "round-history").locator("td:first-child")).to_have_text([str(n) for n in range(1, 10)])
    heading = button(rounds, "Deck Position")
    assert heading.evaluate("(button) => button.firstChild.textContent") == "Deck\nPosition"
    expect(heading).to_have_css("text-align", "left")
    expect(rows(page, "round-history").first.locator("td").first).to_have_css("text-align", "right")
    assert heading.evaluate("""(button) => {
      const range = document.createRange();
      range.selectNode(button.firstChild);
      const lines = [...range.getClientRects()].filter((rect) => rect.width > 0);
      const center = (node) => {
        const rect = node.getBoundingClientRect();
        return rect.y + rect.height / 2;
      };
      const indicator = button.querySelector(".sort-indicator").getBoundingClientRect();
      return lines.length === 2 && Math.abs(lines[0].left - lines[1].left) < 1
        && indicator.left >= lines[1].right && Math.abs(indicator.top - lines[1].top) < 1
        && [...button.closest("tr").querySelectorAll("th:not(:first-child) button")].every(
        (other) => Math.abs(center(other) - center(button)) < 1 && getComputedStyle(other).overflowWrap === "normal"
      );
    }""")
    expect(rows(page, "round-history").locator("td:nth-child(5)")).to_have_text(
        ["Both", "Too short", "Unavailable", "Both", "Incorrect", "No buzz", "Artist", "Title", "Voided"]
    )
    expect(rows(page, "round-history").locator("td:last-child").nth(4)).to_have_text("0")
    expect(rows(page, "round-history").locator("td:last-child").nth(1)).to_have_text("—")
    verify_sorts(
        page,
        "round-history",
        ["Deck Position", "Artist", "Title", "Player", "Result", "Points"],
        {0, 5},
        ["—", ""],
        -1,
    )
    heading.click()
    artist = rounds.get_by_label("Artist", exact=True)
    expect(button(rounds, "Round Information…")).to_be_disabled()
    artist.fill('"neon harbour" OR theo')
    rounds.get_by_label("Title", exact=True).fill("signal NOT 10")
    expect(rows(page, "round-history").locator("td:first-child")).to_have_text(["5"])
    artist.fill("neon OR")
    expect(artist).to_have_attribute("aria-invalid", "true")
    expect(rounds.locator("#round-history-filter-errors")).to_contain_text("Enter a search term")
    button(rounds, "Clear Filters").click()
    rounds.get_by_label("Player", exact=True).fill("theo")
    expect(rows(page, "round-history").locator("td:first-child")).to_have_text(["4", "8"])
    button(rounds, "Clear Filters").click()
    result = rounds.get_by_label("Result", exact=True)
    for value, positions in (
        ("both", ["1", "4"]), ("artist", ["7"]), ("title", ["8"]), ("incorrect", ["5"]),
        ("no-buzz", ["6"]), ("skipped", ["2", "3"]), ("voided", ["9"]),
    ):
        result.select_option(value)
        expect(rows(page, "round-history").locator("td:first-child")).to_have_text(positions)
    result.select_option("")
    expect(artist).not_to_have_attribute("aria-invalid", "true")
    expect(rounds.locator("header button")).to_have_count(0)
    # One Tab wrap in each direction and across the visible modal only.
    artist.focus()
    page.keyboard.press("Shift+Tab")
    expect(button(rounds, "Close")).to_be_focused()
    page.keyboard.press("Tab")
    expect(artist).to_be_focused()

    # Opening child via button keeps the parent selection, sort, and filter.
    result.select_option("both")
    selected = rows(page, "round-history").first
    selected.click()
    open_info = button(rounds, "Round Information…")
    saved = table_state(page, "round-history")
    open_info.click()
    info = page.get_by_role("dialog", name="Round Information")
    expect(info.locator("#round-song-facts")).to_contain_text("183.625 s")
    expect(info.locator("#round-playback-facts")).to_contain_text("30 s")
    expect(info.locator("#round-outcome-facts")).to_contain_text("8.25 s")
    expect(info.locator("#round-outcome-facts")).to_contain_text("Maya Ortiz")
    expect(info.locator("#round-outcome-facts")).to_contain_text("Final points awarded")
    expect(info.locator("header button")).to_have_count(0)
    for key in ("Tab", "Shift+Tab"):
        page.keyboard.press(key)
        expect(button(info, "Close")).to_be_focused()
    page.keyboard.press("Escape")
    expect(info).to_be_hidden()
    expect(open_info).to_be_focused()
    assert table_state(page, "round-history") == saved
    expect(result).to_have_value("both")

    for key, reason in (("skipped", "Too short"), ("voided", "Game ended")):
        result.select_option(key)
        entry = rows(page, "round-history").first
        entry.dblclick()
        expect(info.locator("#round-outcome-facts")).to_contain_text(reason)
        expect(info.locator("#round-outcome-facts")).not_to_contain_text("Final points awarded")
        if key == "skipped":
            expect(info.locator("#round-playback-facts")).to_contain_text("Unavailable")
            expect(info.locator("#round-outcome-facts")).not_to_contain_text("Accepted player")
        else:
            expect(info.locator("#round-outcome-facts")).to_contain_text("Maya Ortiz")
        button(info, "Close").click()
        expect(entry).to_be_focused()

    result.select_option("")
    round_rows = rows(page, "round-history")
    selected_round = round_rows.filter(
        has=page.locator("td:first-child", has_text=re.compile(r"^2$"))
    )
    selected_round.click()
    for column in ("Artist", "Title"):
        for _ in range(2):
            button(rounds, column).click()
            expect(round_rows.locator("td:first-child")).to_have_text(
                [re.compile(r"^[1456789]$")] * 7 + ["2", "3"]
            )
            expect(selected_round).to_have_attribute("aria-selected", "true")
    open_info.click()
    expect(info.locator("#round-song-facts dd")).to_have_text(["", "", "2", "12 s"])
    expect(info.locator("#round-outcome-facts")).to_contain_text("Too short")
    button(info, "Close").click()

    page.keyboard.press("Escape")
    expect(rounds).to_be_hidden()
    expect(button(game, "Round Details…")).to_be_focused()
    page.keyboard.press("Escape")
    expect(game).to_be_hidden()
    expect(rows(page).filter(has_text="Friday Night Mix")).to_be_focused()
    assert len(requests) == 3  # Round Information is already in the selected game's archive response.

    old = open_game(page, "Radio Mix 10")
    expect(old.locator("#game-history-scoring dd")).to_have_text(["Unavailable"] * 4)
    button(old, "Close").click()
    rows(page).filter(has_text="Not started").dblclick()
    expect(game.locator("#game-history-info")).to_contain_text("No playlist recorded")
    expect(game.locator("#game-history-info")).to_contain_text("Not started")
    expect(game.locator("#game-history-standings td:nth-child(n+2)")).to_have_text(["Riley Chen", "0"])
    rounds = open_rounds(page, game, empty=True)
    button(rounds, "Close").click()
    button(game, "Close").click()

    long = open_game(page, "Listening Marathon")
    rounds = open_rounds(page, long)
    expect(rows(page, "round-history")).to_have_count(1200)
    check_sticky(page, "round-history", button(rounds, "Close"))
    page.set_viewport_size({"width": 640, "height": 480})
    expect(button(rounds, "Close")).to_be_in_viewport()
    artist.fill('"Studio Ensemble 2" NOT (20 OR 21 OR 22 OR 23 OR 24 OR 25 OR 26 OR 27 OR 28 OR 29)')
    title = rounds.get_by_label("Title", exact=True)
    filter_time = timed_action(
        page,
        lambda: title.fill('"Take 1" NOT ("Take 10" OR "Take 11" OR "Take 12")'),
        lambda: expect(rows(page, "round-history")).to_have_count(6),
    )
    clear_time = timed_action(page, lambda: button(rounds, "Clear Filters").click(), lambda: expect(rows(page, "round-history")).to_have_count(1200))
    by_title = button(rounds.locator("#round-history-table"), "Title")
    sort_time = timed_action(page, by_title.click, lambda: expect(by_title.locator("..")).to_have_attribute("aria-sort", "ascending"))
    rows(page, "round-history").first.focus()
    page.keyboard.press("End")
    expect(rows(page, "round-history").last).to_be_focused()
    expect(button(rounds, "Close")).to_be_in_viewport()
    button(rounds, "Close").click()
    button(long, "Close").click()
    page.set_viewport_size(VIEWPORT)

    playlist.fill("Radio")
    rows(page).first.click()
    check_sticky(page, "game-history", button(workspace, "Refresh Table"))
    before = table_state(page)
    page.get_by_role("link", name="Playlists").click()
    with page.expect_response(lambda response: response.url.endswith(API)):
        page.get_by_role("link", name="Game History").click()
    expect(page.locator("#game-history-status")).to_be_empty()
    assert table_state(page) == before
    expect(playlist).to_have_value("Radio")

    # A real lobby can be ended while this browser remains on History.
    with browser.new_page() as master:
        master.goto(url)
        connect(master)
        identify(master, "New Songmaster")
        button(master, "Create Game").click()
        with page.expect_response(lambda response: response.url.endswith(API)):
            button(workspace, "Refresh Table").click()
        expect(page.locator("#game-history-status")).to_be_empty()
        assert table_state(page)["scroll"] == 0
        expect(button(workspace, "Game Details…")).to_be_disabled()
        expect(playlist).to_have_value("Radio")
        button(master, "End Game…").click()
        master.locator("#confirm-action").click()
        expect(master.get_by_role("heading", name="Game Over")).to_be_visible()
        button(master, "Close Game").click()
        button(workspace, "Clear Filters").click()
        expect(rows(page)).to_have_count(605)
        button(workspace, "Refresh Table").click()
        expect(rows(page)).to_have_count(606)
        player.fill("New Songmaster")
        expect(rows(page)).to_have_count(1)
        expect(rows(page).locator("td:nth-child(n+5)")).to_have_text(["—", "—"])
        player.clear()

    # Rebuild through the real API and let the admin maintenance monitor
    # observe the new catalog identity while the history listing is open.
    playlist.fill("Radio")
    rows(page).first.click()
    page.locator("#game-history-table").evaluate("(element) => element.scrollTop = 240")
    before = table_state(page)
    confirm = page.request.get(url + "api/admin/maintenance/rebuild-confirmation").json()
    with page.expect_response(lambda response: response.url.endswith("/api/admin/maintenance")
                              and response.ok and response.json()["state"] == "succeeded"):
        assert page.request.post(url + "api/admin/maintenance/rebuild", data={
            "confirmed_fingerprint": confirm["fingerprint"],
        }).status == 202
    page.wait_for_function("!document.querySelector('#game-history-workspace').hidden")
    assert table_state(page) == before
    expect(playlist).to_have_value("Radio")
    assert not errors, errors
    print(f"605-game listing, 1,200-entry game. Filter {filter_time:.3f}s, clear {clear_time:.3f}s, sort {sort_time:.3f}s.")


def capture(browser, fixture, screenshots):
    with serve(fixture) as url, browser.new_page(viewport=VIEWPORT, locale="en-US", timezone_id="America/Los_Angeles") as page:
        page.goto(url + HISTORY)
        expect(rows(page)).to_have_count(5)
        page.screenshot(path=screenshots / "01-game-history.png")
        game = open_game(page, "Friday Night Mix")
        page.screenshot(path=screenshots / "02-game-details.png")
        open_rounds(page, game)
        page.screenshot(path=screenshots / "03-round-details.png")
        rows(page, "round-history").first.dblclick()
        expect(page.get_by_role("dialog", name="Round Information")).to_be_visible()
        page.screenshot(path=screenshots / "04-round-information.png")
    with TemporaryDirectory(prefix="wst-empty-history-") as directory:
        root = Path(directory)
        copyfile(fixture / "empty.sqlite3", root / "catalog.sqlite3")
        (root / "music").mkdir()
        with serve(root) as url, browser.new_page(viewport=VIEWPORT) as page:
            page.goto(url + HISTORY)
            expect(page.locator("#game-history-count")).to_contain_text("No completed games have been recorded.")
            expect(button(page, "Game Details…")).to_be_disabled()
            page.screenshot(path=screenshots / "05-empty-game-history.png")


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--screenshots", required=True, type=Path)
    parser.add_argument("--fixture", type=Path, help="Use a prepared owner fixture for screenshots.")
    args = parser.parse_args()
    args.screenshots.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="wst-game-history-browser-") as directory, sync_playwright() as playwright:
        root = Path(directory)
        scale = root / "scale"
        scale.mkdir()
        prepare(scale, extra_games=599)
        engine = create_sqlite_engine(scale / "catalog.sqlite3")
        try:
            tie = fixture_game(6, "Zero-point Tie", BASE.replace(day=9), second_player="Casey Lane")
            save_completed_game_history(engine, tie)
            with engine.begin() as connection:
                connection.exec_driver_sql(
                    "UPDATE completed_game_deck_entries SET artist = '', title = '' "
                    "WHERE game_id = ? AND original_position IN (2, 3)",
                    (str(UUID(int=1)),),
                )
        finally:
            engine.dispose()
        fixture = args.fixture or root / "screenshots-fixture"
        if args.fixture is None:
            fixture.mkdir()
            prepare(fixture)
        browser = launch_firefox(playwright.firefox)
        capture(browser, fixture, args.screenshots)
        with serve(scale) as url, browser.new_page(viewport=VIEWPORT, locale="en-US", timezone_id="America/Los_Angeles") as page:
            verify(page, browser, url)
        print(f"Firefox {browser.version} Game History regressions passed.")
        browser.close()
