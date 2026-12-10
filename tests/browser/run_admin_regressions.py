"""Exercise playlist management in Firefox against a temporary live WST server."""

import re
import runpy
import socket
from pathlib import Path
from sqlite3 import connect as sqlite_connect
from tempfile import TemporaryDirectory
from urllib.parse import urljoin

from playwright.sync_api import Browser, Page, Route, expect, sync_playwright
from run_live_lifecycle import ROOT, button, connect, identify, server

from who_sings_that.database import (
    create_playlist_with_composition,
    create_sqlite_engine,
)

PLAYLISTS = "/api/admin/playlists"


def seed(database: Path) -> tuple[dict[str, str], int]:
    import_track = runpy.run_path(str(ROOT / "tests/test_application_start_game.py"))["import_track"]
    engine = create_sqlite_engine(database)
    try:
        a, b, c = [import_track(engine, f"Artist - Song {letter}.mp3") for letter in "ABC"]
        ids = {}

        def create(name, **data):
            state = create_playlist_with_composition(engine, name, **data)
            ids[name] = state.playlist.playlist_id
            return ids[name]

        backing = create("Backing", track_ids=[a])
        target = create("Composite", track_ids=[b], child_playlist_ids=[backing])
        parent = create("Direct parent", track_ids=[a], child_playlist_ids=[target])
        create("Indirect parent", child_playlist_ids=[parent])
        create("Retains both", track_ids=[a, b], child_playlist_ids=[target])
        create("Empty")
        create("Ordinary", description="<svg onload=alert(1)>", track_ids=[c])
        bad = create("Cycle A")
        other = create("Cycle B", child_playlist_ids=[bad])
    finally:
        engine.dispose()

    # Deliberately introduce corruption that the public write APIs prohibit.
    with sqlite_connect(database) as connection:
        connection.execute("INSERT INTO playlist_inclusions VALUES (?, ?)", (bad, other))
    return ids, c


def row(page: Page, name: str):
    return page.locator("#playlist-rows tr").filter(
        has=page.get_by_role("rowheader", name=re.compile(rf"^{re.escape(name)}(?:\s*ERROR: Integrity error)?$"))
    )


def select(page: Page, name: str) -> None:
    row(page, name).click()


def check_message(message, severity: str, border: str) -> None:
    expect(message).to_be_visible()
    expect(message.locator("strong")).to_have_text(f"{severity}:")
    expect(message.locator("strong")).to_have_css("font-weight", "700")
    for side in ("top", "right", "bottom", "left"):
        expect(message).to_have_css(f"border-{side}-color", border)
        expect(message).to_have_css(f"border-{side}-width", "8px" if side == "left" else "2px")
        expect(message).to_have_css(f"padding-{side}", "4px" if side in ("top", "bottom") else "12px")
    expect(message).to_have_css("background-color", "rgb(240, 244, 249)")
    expect(message).to_have_css("color", "rgb(54, 91, 136)")
    assert message.evaluate("(el) => parseFloat(getComputedStyle(el).fontSize) > 15")


def remove_elsewhere(page: Page, url: str, playlist_id: str) -> None:
    path = urljoin(url, f"{PLAYLISTS}/{playlist_id}")
    impact = page.request.get(f"{path}/deletion-impact")
    assert impact.ok
    response = page.request.post(
        f"{path}/delete", data={"confirmed_fingerprint": impact.json()["fingerprint"]},
    )
    assert response.ok


def open_admin(page: Page, url: str) -> None:
    page.goto(urljoin(url, "/admin"))
    expect(page.get_by_role("heading", name="Who Sings That? Administration")).to_be_visible()


def check_listing(page: Page, url: str, database: Path) -> tuple[dict[str, str], int]:
    load = page.locator("#listing-status")
    page.add_init_script("""
        const fetchJson = window.fetch;
        window.fetch = async (...args) => {
            const response = await fetchJson(...args);
            if (response.headers.has("X-WST-Test-Stale")) {
                const json = response.json.bind(response);
                response.json = async () => {
                    const body = await json();
                    setTimeout(() => { window.staleListingRead = true; }, 0);
                    return body;
                };
            }
            return response;
        };
    """)
    page.route(f"**{PLAYLISTS}", lambda route: route.abort())
    open_admin(page, url)
    expect(load).to_contain_text("ERROR: Could not load playlists. Network error")
    expect(load).to_have_attribute("role", "status")
    check_message(load, "ERROR", "rgb(181, 41, 53)")
    page.set_viewport_size({"width": 360, "height": 640})
    assert load.evaluate("""el => el.scrollWidth === el.clientWidth &&
        el.clientHeight >= 2 * parseFloat(getComputedStyle(el).lineHeight) + 8""")
    page.set_viewport_size({"width": 1280, "height": 800})
    expect(button(page, "Delete…")).to_be_disabled()
    page.unroute(f"**{PLAYLISTS}")
    button(page, "Refresh").click()
    expect(load).to_have_text("INFO: No playlists yet.")
    check_message(load, "INFO", "rgb(65, 107, 156)")

    ids, extra_track = seed(database)
    button(page, "Refresh").click()
    expect(page.locator("#playlist-rows th")).to_have_text([
        "Backing", "Composite", "Cycle AERROR: Integrity error", "Cycle BERROR: Integrity error",
        "Direct parent", "Empty", "Indirect parent", "Ordinary", "Retains both",
    ])
    for empty_message in (load, page.locator("#feedback")):
        expect(empty_message).to_be_hidden()
        expect(empty_message).to_have_css("margin-top", "0px")
        expect(empty_message).to_have_css("margin-bottom", "0px")
    expect(row(page, "Composite").locator(".number")).to_have_text(["1", "1", "2"])
    expect(row(page, "Empty").locator(".number")).to_have_text(["0", "0", "0"])
    expect(row(page, "Cycle A").locator(".number")).to_have_text(["0", "1", "Unavailable"])
    expect(row(page, "Cycle A").get_by_text("Integrity error")).to_be_visible()
    expect(row(page, "Ordinary").get_by_text("<svg onload=alert(1)>", exact=True)).to_be_visible()
    expect(row(page, "Ordinary").locator("svg")).to_have_count(0)
    expect(page.get_by_role("grid", name="Saved playlists").get_by_role("columnheader")).to_have_count(5)
    trigger = button(page, "Delete…")
    reload_listing = button(page, "Refresh")
    page.mouse.move(0, 0)
    expect(trigger).to_have_css("background-color", "rgb(226, 229, 233)")
    expect(reload_listing).to_have_css("background-color", "rgb(255, 212, 119)")
    reload_listing.hover()
    expect(reload_listing).to_have_css("background-color", "rgb(255, 223, 152)")
    page.mouse.down()
    expect(reload_listing).to_have_css("background-color", "rgb(231, 185, 81)")
    page.mouse.move(0, 0)
    page.mouse.up()

    reload_listing.focus()
    page.keyboard.press("Tab")
    backing = row(page, "Backing")
    expect(backing).to_be_focused()
    expect(backing).to_have_attribute("aria-selected", "false")
    page.keyboard.press("Space")
    expect(backing).to_have_attribute("aria-selected", "true")
    expect(backing).to_have_css("outline-style", "solid")
    expect(backing).to_have_css("outline-color", "rgb(36, 77, 136)")
    page.keyboard.press("Shift+Tab")
    expect(reload_listing).to_be_focused()
    expect(reload_listing).to_have_css("outline-style", "solid")
    expect(reload_listing).to_have_css("outline-color", "rgb(36, 77, 136)")
    page.keyboard.press("Tab")
    page.keyboard.press("ArrowDown")
    expect(row(page, "Composite")).to_be_focused()
    expect(row(page, "Composite")).to_have_attribute("aria-selected", "true")
    page.keyboard.press("End")
    expect(row(page, "Retains both")).to_have_attribute("aria-selected", "true")

    cycle = row(page, "Cycle A")
    cycle.locator(".number").last.click()
    expect(cycle).to_have_attribute("aria-selected", "true")
    expect(trigger).to_be_disabled()
    empty = row(page, "Empty")
    empty.locator(".number").last.hover()
    expect(empty).to_have_css("background-color", "rgb(239, 244, 250)")
    empty.locator(".number").last.click()
    expect(empty).to_have_attribute("aria-selected", "true")
    expect(empty).to_have_css("background-color", "rgb(220, 233, 250)")
    expect(cycle).to_have_attribute("aria-selected", "false")
    expect(trigger).to_be_enabled()
    expect(trigger).to_have_css("background-color", "rgb(255, 212, 119)")
    reload_listing.click()
    expect(empty).to_have_attribute("aria-selected", "true")
    expect(trigger).to_be_enabled()

    # Deliver an old snapshot after a newer request has cleared the selection.
    endpoint = urljoin(url, PLAYLISTS)
    old = page.request.get(endpoint).json()
    held: list[Route] = []
    page.route(f"**{PLAYLISTS}", lambda route: held.append(route), times=1)
    with page.expect_request(endpoint):
        button(page, "Refresh").click()
    expect(load).to_have_text("INFO: Refreshing playlists…")
    remove_elsewhere(page, url, ids["Empty"])
    button(page, "Refresh").click()
    expect(empty).to_have_count(0)
    expect(page.get_by_role("row", selected=True)).to_have_count(0)
    held[0].fulfill(json=old, headers={"X-WST-Test-Stale": "1"})
    page.wait_for_function("window.staleListingRead === true")
    expect(empty).to_have_count(0)
    expect(button(page, "Delete…")).to_be_disabled()

    for width, height in [(1920, 1080), (1280, 800), (600, 640)]:
        page.set_viewport_size({"width": width, "height": height})
        assert page.evaluate("document.documentElement.scrollWidth") == width
        assert page.locator("#listing").bounding_box()["width"] >= width - 70
    page.set_viewport_size({"width": 1280, "height": 800})
    return ids, extra_track


def check_creation(page: Page) -> None:
    trigger = button(page, "New Playlist")
    dialog = page.get_by_role("dialog", name="New Playlist")
    name = dialog.get_by_label("Playlist name")
    description = dialog.get_by_label("Description")
    submit = dialog.get_by_role("button", name="Create Playlist")
    trigger.click()
    expect(name).to_be_focused()
    name.fill("Cancelled")
    page.keyboard.press("Escape")
    expect(dialog).to_be_hidden()
    expect(trigger).to_be_focused()
    expect(row(page, "Cancelled")).to_have_count(0)

    trigger.click()
    expect(page.locator("#create-error")).to_be_hidden()
    description.fill("Keep this description")
    submit.click()
    expect(dialog.get_by_role("alert")).to_contain_text("ERROR: name must not be empty")
    check_message(dialog.get_by_role("alert"), "ERROR", "rgb(181, 41, 53)")
    expect(name).to_have_attribute("aria-invalid", "true")
    expect(description).to_have_value("Keep this description")
    name.fill("  cOmPoSiTe  ")
    submit.click()
    expect(dialog.get_by_role("alert")).to_contain_text("playlist name is already in use")
    expect(name).to_have_value("  cOmPoSiTe  ")
    expect(description).to_have_value("Keep this description")

    name.fill("  New    Empty  ")
    posts: list[Route] = []

    def hold_create(route: Route) -> None:
        if route.request.method == "POST":
            posts.append(route)
        else:
            route.continue_()

    page.route(f"**{PLAYLISTS}", hold_create)
    try:
        with page.expect_request(lambda request: request.url.endswith(PLAYLISTS)
                                 and request.method == "POST"):
            submit.click()
        expect(dialog.get_by_role("button", name="Creating…")).to_be_disabled()
        page.keyboard.press("Escape")
        expect(dialog).to_be_visible()
        page.locator("#create-form").dispatch_event("submit")
        assert len(posts) == 1
        assert posts[0].request.post_data_json == {
            "name": "  New    Empty  ", "description": "Keep this description",
            "direct_track_ids": [], "direct_child_playlist_ids": [],
        }
        posts[0].continue_()
        expect(dialog).to_be_hidden()
        feedback = page.locator("#feedback")
        expect(feedback).to_have_attribute("role", "status")
        expect(feedback).to_have_text("SUCCESS: Created “New Empty”.")
        check_message(feedback, "SUCCESS", "rgb(37, 131, 75)")
        expect(row(page, "New Empty").locator(".number")).to_have_text(["0", "0", "0"])
        expect(row(page, "New Empty")).to_have_attribute("aria-selected", "true")
        expect(row(page, "New Empty").get_by_text("Keep this description")).to_be_visible()
        assert len(posts) == 1
    finally:
        page.unroute(f"**{PLAYLISTS}", hold_create)


def check_composite_deletion(page: Page, url: str, ids: dict[str, str], extra_track: int) -> None:
    target = ids["Composite"]
    path = urljoin(url, f"{PLAYLISTS}/{target}")
    dialog = page.get_by_role("dialog", name="Delete Playlist")
    confirm = dialog.get_by_role("button", name="Delete Playlist")
    cancel = dialog.get_by_role("button", name="Cancel")
    status = page.locator("#delete-status")
    posts = []

    def rename(name: str, *, add_track: bool = False) -> None:
        response = page.request.get(path)
        assert response.ok
        state = response.json()
        tracks = state["direct_track_ids"]
        if add_track:
            tracks.append(extra_track)
        response = page.request.put(path, data={
            "expected_fingerprint": state["fingerprint"], "name": name, "description": None,
            "direct_track_ids": tracks, "direct_child_playlist_ids": state["direct_child_playlist_ids"],
        })
        assert response.ok

    page.on("request", lambda request: posts.append(request.post_data_json)
            if request.url == f"{path}/delete" and request.method == "POST" else None)
    select(page, "Ordinary")
    button(page, "Delete…").click()
    expect(cancel).to_be_focused()
    expect(cancel).to_have_css("background-color", "rgb(255, 212, 119)")
    expect(confirm).to_have_css("background-color", "rgb(161, 43, 54)")
    expect(dialog).to_contain_text("You are about to delete “Ordinary,” which contains 1 song.")
    expect(dialog).to_contain_text("No other playlists include this playlist, directly or indirectly.")
    expect(status).to_be_hidden()
    expect(dialog).to_contain_text(
        "References to the deleted playlist will be removed automatically. "
        "No other playlists or music files will be deleted. Games already prepared or completed will not be affected."
    )
    cancel.click()
    expect(dialog).to_be_hidden()
    assert page.request.get(urljoin(url, f"{PLAYLISTS}/{ids['Ordinary']}")).ok

    select(page, "Composite")
    button(page, "Delete…").click()
    expect(dialog).to_contain_text("You are about to delete “Composite,” which contains 2 songs.")
    expect(dialog).to_contain_text(
        "The playlists listed below include this playlist, either directly or through other included playlists. "
        "Deleting it will affect their song counts as shown."
    )
    affected = dialog.get_by_role("table", name="")
    expect(affected.get_by_role("columnheader")).to_have_text([
        "Affected playlist", "Dependency", "Songs before", "Songs after", "Songs lost",
    ])
    expect(affected.locator("tbody tr")).to_have_count(3)
    for label, values in (
        ("Direct parent", ["Direct", "2", "1", "1"]),
        ("Indirect parent", ["Indirect", "2", "1", "1"]),
        ("Retains both", ["Direct", "2", "2", "0"]),
    ):
        ancestor = affected.get_by_role("row", name=re.compile(label))
        expect(ancestor.get_by_role("cell")).to_have_text(values)
    rename("Composite revised")
    confirm.click()
    expect(status).to_have_text(
        "WARNING: The playlist or its deletion consequences changed. Review the revised impact and confirm again."
    )
    expect(status).to_have_attribute("role", "status")
    check_message(status, "WARNING", "rgb(210, 155, 33)")
    assert status.bounding_box()["y"] < page.locator("#delete-target").bounding_box()["y"]
    expect(dialog).to_contain_text("“Composite revised,” which contains 2 songs")
    expect(cancel).to_be_focused()
    assert len(posts) == 1
    assert page.request.get(path).ok
    rename("Composite revised twice", add_track=True)
    confirm.click()
    expect(status).to_contain_text("changed again (2 changes since the first preview)")
    expect(dialog).to_contain_text("“Composite revised twice,” which contains 3 songs")
    expect(affected.get_by_role("row", name=re.compile("Indirect parent")).get_by_role("cell")).to_have_text(
        ["Indirect", "3", "1", "2"]
    )
    assert len(posts) == 2
    assert page.request.get(path).ok

    held: list[Route] = []
    page.route(f"{path}/delete", lambda route: held.append(route), times=1)
    with page.expect_request(f"{path}/delete"):
        confirm.click()
    expect(confirm).to_be_disabled()
    expect(cancel).to_be_disabled()
    bounds = confirm.bounding_box()
    assert bounds
    page.mouse.click(bounds["x"] + bounds["width"] / 2, bounds["y"] + bounds["height"] / 2)
    page.keyboard.press("Escape")
    expect(dialog).to_be_visible()
    assert len(posts) == 3
    assert len({post["confirmed_fingerprint"] for post in posts}) == 3
    held[0].continue_()
    expect(dialog).to_be_hidden()
    expect(page.locator("#feedback")).to_have_text("SUCCESS: Deleted “Composite revised twice”.")
    expect(row(page, "Direct parent").locator(".number")).to_have_text(["1", "0", "1"])
    expect(row(page, "Indirect parent").locator(".number")).to_have_text(["0", "1", "1"])
    expect(row(page, "Retains both").locator(".number")).to_have_text(["2", "0", "2"])
    expect(row(page, "Composite")).to_have_count(0)
    expect(page.get_by_role("row", selected=True)).to_have_count(0)
    assert len(posts) == 3
    assert page.request.get(path).status == 404


def check_deletion_failures(page: Page, url: str, database: Path, ids: dict[str, str]) -> None:
    dialog = page.get_by_role("dialog", name="Delete Playlist")
    confirm = dialog.get_by_role("button", name="Delete Playlist")
    cancel = dialog.get_by_role("button", name="Cancel")
    feedback = page.locator("#feedback")
    listing = page.locator("#listing-status")
    trigger = button(page, "Delete…")
    ordinary = urljoin(url, f"{PLAYLISTS}/{ids['Ordinary']}")
    new_empty = row(page, "New Empty").get_attribute("data-playlist-id")
    assert new_empty

    # Missing at confirmation, followed by a new playlist with an identical name.
    select(page, "New Empty")
    trigger.click()
    expect(confirm).to_be_enabled()
    remove_elsewhere(page, url, new_empty)
    replacement = page.request.post(urljoin(url, PLAYLISTS), data={
        "name": "New Empty", "direct_track_ids": [], "direct_child_playlist_ids": [],
    })
    assert replacement.ok
    confirm.click()
    expect(dialog).to_be_hidden()
    expect(feedback).to_have_text("WARNING: This playlist no longer exists.")
    expect(row(page, "New Empty")).to_have_attribute("aria-selected", "false")
    expect(row(page, "New Empty")).to_have_attribute(
        "data-playlist-id", replacement.json()["playlist"]["playlist_id"]
    )
    expect(trigger).to_be_disabled()

    # Missing before preview follows the same recovery path.
    select(page, "New Empty")
    remove_elsewhere(page, url, replacement.json()["playlist"]["playlist_id"])
    trigger.click()
    expect(dialog).to_be_hidden()
    expect(feedback).to_have_text("WARNING: This playlist no longer exists.")
    expect(row(page, "New Empty")).to_have_count(0)

    # Real integrity error introduced after listing, with recovery for healthy rows.
    select(page, "Backing")
    with sqlite_connect(database) as connection:
        connection.execute("INSERT INTO playlist_tracks VALUES (?, ?)", (ids["Backing"], 999))
    trigger.click()
    expect(page.locator("#delete-status")).to_contain_text("Stored playlist membership has an integrity problem.")
    expect(confirm).to_be_disabled()
    cancel.click()
    button(page, "Refresh").click()
    expect(row(page, "Backing").locator(".number").last).to_have_text("Unavailable")
    expect(trigger).to_be_disabled()

    select(page, "Ordinary")
    page.route(f"{ordinary}/deletion-impact", lambda route: route.abort(), times=1)
    trigger.click()
    expect(page.locator("#delete-status")).to_contain_text("Could not preview deletion. Network error")
    expect(confirm).to_be_disabled()
    cancel.click()

    # A server failure is distinct from a successful deletion.
    page.route(f"{ordinary}/delete", lambda route: route.fulfill(status=500, json={
        "detail": {"code": "internal_error", "message": "An unexpected error occurred."},
    }), times=1)
    trigger.click()
    confirm.click()
    expect(dialog).to_be_hidden()
    expect(feedback).to_contain_text("Deletion could not be confirmed. An unexpected error occurred.")
    expect(trigger).to_be_enabled()
    assert page.request.get(ordinary).ok

    # Simulate a dropped confirmation response after the real POST has committed.
    attempts = []

    def lose_response(route: Route) -> None:
        response = route.fetch()
        attempts.append(response.status)
        route.abort()

    page.route(f"{ordinary}/delete", lose_response, times=1)
    page.route(f"**{PLAYLISTS}", lambda route: route.abort(), times=1)
    trigger.click()
    expect(confirm).to_be_enabled()
    confirm.click()
    expect(dialog).to_be_hidden()
    expect(feedback).to_contain_text("Deletion could not be confirmed. Network error")
    expect(listing).to_contain_text("Showing the last loaded listing.")
    expect(trigger).to_be_disabled()
    expect(row(page, "Ordinary")).to_be_visible()
    assert attempts == [200]
    button(page, "Refresh").click()
    expect(row(page, "Ordinary")).to_have_count(0)
    expect(trigger).to_be_disabled()
    assert attempts == [200]


def check_long_impact(page: Page, url: str) -> None:
    endpoint = urljoin(url, PLAYLISTS)
    target = page.request.post(endpoint, data={
        "name": "Long impact target", "direct_track_ids": [], "direct_child_playlist_ids": [],
    })
    assert target.ok
    target_id = target.json()["playlist"]["playlist_id"]
    for index in range(30):
        ancestor = page.request.post(endpoint, data={
            "name": f"Long impact parent {index:02}", "direct_track_ids": [],
            "direct_child_playlist_ids": [target_id],
        })
        assert ancestor.ok
    button(page, "Refresh").click()
    select(page, "Long impact target")
    button(page, "Delete…").click()
    dialog = page.get_by_role("dialog", name="Delete Playlist")
    expect(dialog.locator("tbody tr")).to_have_count(30)
    assert page.locator("#delete-body").evaluate("(el) => el.scrollHeight > el.clientHeight")
    for label in ("Cancel", "Delete Playlist"):
        expect(dialog.get_by_role("button", name=label)).to_be_in_viewport()
    dialog.get_by_role("button", name="Cancel").click()
    assert page.request.get(f"{endpoint}/{target_id}").ok


def run(browser: Browser, url: str, database: Path) -> None:
    page = browser.new_page(viewport={"width": 1280, "height": 800})
    sockets, errors, catalog_requests = [], [], []
    page.on("websocket", lambda socket: sockets.append(socket))
    page.on("pageerror", lambda error: errors.append(error))
    page.on("request", lambda request: catalog_requests.append(request.url)
            if "/api/admin/catalog" in request.url else None)
    ids, extra_track = check_listing(page, url, database)

    # Keep a real production game open in an independent browser context.
    game = browser.new_page()
    game.goto(url)
    connect(game)
    identify(game, "Host")
    button(game, "Create Game").click()
    expect(game.locator("#lobby-view")).to_be_visible()
    controls = button(game, "Controls")
    choices = game.locator(".playlist-choice")
    composite_choice = choices.filter(has=game.get_by_text("Composite", exact=True))
    controls.click()
    expect(composite_choice.locator("small")).to_have_text("2 songs")
    button(game, "Back to Lobby").click()
    check_creation(page)
    check_composite_deletion(page, url, ids, extra_track)
    controls.click()
    parent_choice = choices.filter(has=game.get_by_text("Direct parent", exact=True))
    expect(parent_choice.locator("small")).to_have_text("1 song")
    expect(composite_choice).to_have_count(0)
    empty_choice = choices.filter(has=game.get_by_text("New Empty", exact=True))
    expect(empty_choice.locator("small")).to_have_text("0 songs")
    button(game, "Back to Lobby").click()
    check_deletion_failures(page, url, database, ids)
    check_long_impact(page, url)
    expect(game.locator("#lobby-view")).to_be_visible()
    expect(game.locator("#connection-label")).to_have_text("Connected")
    assert not sockets and not errors and not catalog_requests
    assert page.evaluate("localStorage.length + sessionStorage.length") == 0
    print("PASS live FastAPI/Firefox administrative listing, creation, deletion, and recovery")
    game.close()
    page.close()


def main() -> None:
    with TemporaryDirectory(prefix="wst-admin-browser-") as folder:
        root = Path(folder)
        (root / "music").mkdir()
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            port = listener.getsockname()[1]
        with server(root, port) as url, sync_playwright() as playwright:
            browser = playwright.firefox.launch()
            try:
                run(browser, url, root / "catalog.sqlite3")
            finally:
                browser.close()


if __name__ == "__main__":
    main()
