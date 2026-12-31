"""Exercise playlist management in Firefox against a temporary live WST server."""

import re
import runpy
import socket
import subprocess
from pathlib import Path
from sqlite3 import connect as sqlite_connect
from tempfile import TemporaryDirectory
from time import perf_counter
from urllib.parse import urljoin

from admin_preview_checks import check_admin_preview
from firefox_runner import launch_firefox
from playwright.sync_api import Browser, Page, Route, expect, sync_playwright
from run_live_lifecycle import APP_PYTHON, ROOT, button, connect, identify, server

from who_sings_that.database import (
    create_playlist_with_composition,
    create_sqlite_engine,
)

PLAYLISTS = "/api/admin/playlists"
ADMIN_VIEWPORTS = [(1280, 800), (1920, 1080), (2560, 1440), (600, 640), (640, 480)]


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
        connection.executemany("UPDATE tracks SET title = ? WHERE track_id = ?",
                               [("Song A", a), ("Song B", b), ("<svg onload=alert(1)>", c)])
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


def expect_playlist_count(page: Page, count: int) -> None:
    expect(page.locator("#playlist-heading")).to_have_text(f"Playlists ({count:,})")
    expect(
        page.get_by_role("navigation", name="Administration").get_by_role("link")
    ).to_have_text(["Playlists", "Catalog Songs", "Catalog Problems", "Game History", "Account"])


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
            if (response.headers.has("X-WST-Test-Old-Draft")) {
                const text = response.text.bind(response);
                response.text = async () => {
                    const body = await text();
                    setTimeout(() => { window.oldDraftRead = true; }, 0);
                    return body;
                };
            }
            return response;
        };
    """)
    page.route(f"**{PLAYLISTS}", lambda route: route.abort())
    open_admin(page, url)
    expect(load).to_contain_text("ERROR: Could not load playlists. Network error")
    expect(page.locator("#playlist-heading")).to_have_text("Playlists")
    expect(load).to_have_attribute("role", "status")
    check_message(load, "ERROR", "rgb(181, 41, 53)")
    page.set_viewport_size({"width": 360, "height": 640})
    assert load.evaluate("""el => el.scrollWidth === el.clientWidth &&
        el.clientHeight >= 2 * parseFloat(getComputedStyle(el).lineHeight) + 8""")
    page.set_viewport_size({"width": 1280, "height": 800})
    expect(button(page, "Delete…")).to_be_disabled()
    page.unroute(f"**{PLAYLISTS}")
    button(page, "Refresh Table").click()
    expect(load).to_have_text("INFO: No playlists yet.")
    expect_playlist_count(page, 0)
    check_message(load, "INFO", "rgb(65, 107, 156)")

    ids, extra_track = seed(database)
    button(page, "Refresh Table").click()
    expect(page.locator("#playlist-rows th")).to_have_text([
        "Backing", "Composite", "Cycle AERROR: Integrity error", "Cycle BERROR: Integrity error",
        "Direct parent", "Empty", "Indirect parent", "Ordinary", "Retains both",
    ])
    expect_playlist_count(page, len(ids))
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
    reload_listing = button(page, "Refresh Table")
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
    for label in ("Playlist", "Description", "Direct songs", "Direct child playlists", "Unique resolved songs"):
        page.keyboard.press("Tab")
        expect(page.locator("#listing").get_by_role("button", name=label, exact=True)).to_be_focused()
    page.keyboard.press("Tab")
    backing = row(page, "Backing")
    expect(backing).to_be_focused()
    expect(backing).to_have_attribute("aria-selected", "false")
    page.keyboard.press("Space")
    expect(backing).to_have_attribute("aria-selected", "true")
    expect(backing).to_have_css("outline-style", "solid")
    expect(backing).to_have_css("outline-color", "rgb(36, 77, 136)")
    for _ in range(6):
        page.keyboard.press("Shift+Tab")
    expect(reload_listing).to_be_focused()
    expect(reload_listing).to_have_css("outline-style", "solid")
    expect(reload_listing).to_have_css("outline-color", "rgb(36, 77, 136)")
    for _ in range(6):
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
        button(page, "Refresh Table").click()
    expect(load).to_have_text("INFO: Refreshing playlists…")
    remove_elsewhere(page, url, ids["Empty"])
    button(page, "Refresh Table").click()
    expect(empty).to_have_count(0)
    expect_playlist_count(page, len(ids) - 1)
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


def draft_counts(page: Page, songs: int, children: int, resolved: int | str) -> None:
    expect(page.locator("#draft-counts")).to_have_text(
        f"Direct songs: {songs} · Included playlists: {children} · Resolved songs: {resolved}"
    )


def history_counts(page: Page, undo: int, redo: int) -> None:
    for label, count in (("Undo", undo), ("Redo", redo)):
        control = page.locator(f"#{label.lower()}-membership")
        expect(control).to_have_text(f"{label} ({count})")
        if count:
            expect(control).to_be_enabled()
        else:
            expect(control).to_be_disabled()


def read_state(page: Page, path: str) -> dict:
    response = page.request.get(path)
    assert response.ok
    return response.json()


def write_state(page: Page, path: str, **changes) -> dict:
    state = read_state(page, path)
    data = {
        "name": state["playlist"]["name"], "description": state["playlist"]["description"],
        "direct_track_ids": state["direct_track_ids"], "direct_child_playlist_ids": state["direct_child_playlist_ids"],
        "expected_fingerprint": state["fingerprint"],
    }
    response = page.request.put(path, data=data | changes)
    assert response.ok, response.text()
    return response.json()


def create_state(page: Page, url: str, name: str, **changes) -> str:
    endpoint = urljoin(url, PLAYLISTS)
    response = page.request.post(endpoint, data={
        "name": name, "direct_track_ids": [], "direct_child_playlist_ids": [],
    } | changes)
    assert response.ok, response.text()
    return f"{endpoint}/{response.json()['playlist']['playlist_id']}"


def add_song(page: Page, title: str) -> None:
    page.locator("#source-songs").get_by_role("rowheader", name=title, exact=True).click()
    button(page, "Add Selected").click()


def open_editor(page: Page, label: str, *, timeout: int = 5000) -> None:
    select(page, label)
    button(page, "Edit").click()
    expect(page.locator("#editor-heading")).to_have_text(f"Edit Playlist — {label}", timeout=timeout)


def discard(page: Page) -> None:
    button(page, "Discard Changes").click()
    expect(page.get_by_role("grid", name="Saved playlists")).to_be_visible()


def check_creation(page: Page, url: str) -> None:
    trigger = button(page, "New Playlist")
    name = page.get_by_label("Playlist name", exact=True)
    description = page.get_by_label("Description")
    submit = button(page, "Save")
    status = page.locator("#editor-status")
    endpoint = urljoin(url, PLAYLISTS)
    before = read_state(page, endpoint)
    page.route("**/api/admin/catalog", lambda route: route.abort(), times=1)
    trigger.click()
    expect(status).to_contain_text("Could not load the playlist editor. Network error")
    expect(submit).to_be_disabled()
    with page.expect_request("**/api/admin/catalog"):
        button(page, "Retry Loading").click()
    expect(name).to_be_focused()
    history_counts(page, 0, 0)
    expect(name).to_have_value("")
    expect(description).to_have_value("")
    expect(button(page, "Save As…")).to_be_disabled()
    draft_counts(page, 0, 0, 0)
    page.locator("#cancel-editor").click()
    expect(trigger).to_be_focused()
    assert read_state(page, endpoint) == before

    trigger.click()
    expect(name).to_be_focused()
    description.fill("Keep this description")
    add_song(page, "Song B")
    expect(button(page, "Add Selected")).to_be_disabled()
    draft_counts(page, 1, 0, 1)
    assert read_state(page, endpoint) == before
    submit.click()
    expect(status).to_contain_text("ERROR: name must not be empty")
    check_message(status, "ERROR", "rgb(181, 41, 53)")
    history_counts(page, 1, 0)
    expect(name).to_have_attribute("aria-invalid", "true")
    expect(description).to_have_value("Keep this description")
    name.fill("  cOmPoSiTe  ")
    submit.click()
    expect(status).to_contain_text("playlist name is already in use")
    expect(name).to_have_value("  cOmPoSiTe  ")
    draft_counts(page, 1, 0, 1)
    assert read_state(page, endpoint) == before

    name.fill("  New    Composition  ")
    add_song(page, "Song A")
    button(page, "Undo (2)").click()
    history_counts(page, 1, 1)
    posts: list[Route] = []
    submissions = []
    page.on("request", lambda request: submissions.append(request)
            if request.url == endpoint and request.method == "POST" else None)
    page.route(endpoint, lambda route: posts.append(route), times=1)
    with page.expect_request(lambda request: request.url == endpoint and request.method == "POST"):
        submit.click()
    expect(button(page, "Saving…")).to_be_disabled()
    expect(page.locator("#cancel-editor")).to_be_disabled()
    expect(button(page, "Undo (1)")).to_be_disabled()
    expect(button(page, "Redo (1)")).to_be_disabled()
    for shortcut in ("Control+z", "Control+y", "Control+Shift+Z"):
        page.keyboard.press(shortcut)
    draft_counts(page, 1, 0, 1)
    expect(button(page, "Undo (1)")).to_be_disabled()
    expect(button(page, "Redo (1)")).to_be_disabled()
    page.locator("#save-playlist").dispatch_event("click")
    assert len(posts) == 1
    assert posts[0].request.post_data_json == {
        "name": "  New    Composition  ", "description": "Keep this description",
        "direct_track_ids": [2], "direct_child_playlist_ids": [],
    }
    posts[0].continue_()
    feedback = page.locator("#feedback")
    expect(feedback).to_have_text("SUCCESS: Saved “New Composition”.")
    check_message(feedback, "SUCCESS", "rgb(37, 131, 75)")
    expect(row(page, "New Composition").locator(".number")).to_have_text(["1", "0", "1"])
    expect(row(page, "New Composition")).to_have_attribute("aria-selected", "true")
    expect_playlist_count(page, len(before["playlists"]) + 1)
    assert len(read_state(page, endpoint)["playlists"]) == len(before["playlists"]) + 1
    assert len(submissions) == 1


def check_composition(page: Page, url: str, ids: dict[str, str]) -> None:
    path = urljoin(url, f"{PLAYLISTS}/{ids['Composite']}")
    latest = write_state(page, path, description="<b>Saved outside the listing</b>")
    composite = row(page, "Composite")
    composite.click()
    expect(composite).to_have_attribute("aria-selected", "true")
    expect(page.locator("#playlist-editor")).to_be_hidden()
    composite.dblclick()
    description = page.get_by_label("Description")
    expect(description).to_have_value(latest["playlist"]["description"])
    expect(page.locator("#direct-playlists")).to_contain_text("Backing")
    expect(page.locator("#direct-songs")).to_contain_text("Song B")
    expect(page.locator("#direct-songs")).not_to_contain_text("Song A")
    source = page.locator("#source-songs")
    expect(source.get_by_text("<svg onload=alert(1)>", exact=True)).to_be_visible()
    expect(source.locator("svg")).to_have_count(0)
    draft_counts(page, 1, 1, 2)

    def protected() -> bool:
        return page.evaluate("!window.dispatchEvent(new Event('beforeunload', {cancelable: true}))")

    source.get_by_role("button", name="Length").focus()
    page.keyboard.press("Tab")
    expect(source.locator("tbody tr").first).to_be_focused()
    page.keyboard.press("Space")
    expect(source.locator("tbody tr").first).to_have_attribute("aria-selected", "true")
    expect(source.locator("tbody tr").first).to_have_css("outline-color", "rgb(36, 77, 136)")
    page.keyboard.press("ArrowDown")
    expect(source.locator("tbody tr").nth(1)).to_have_attribute("aria-selected", "true")
    page.keyboard.press("End")
    expect(source.get_by_role("row", name=re.compile("Song B"))).to_have_attribute("aria-selected", "true")
    expect(button(page, "Add Selected")).to_be_disabled()
    assert not protected()
    endpoint = urljoin(url, f"{PLAYLISTS}/resolve-draft")
    requests = []
    page.on("request", lambda request: requests.append(request) if request.url == endpoint else None)
    description.fill("Temporary")
    assert protected()
    description.fill(latest["playlist"]["description"])
    assert not protected()
    assert not requests

    held: list[Route] = []
    page.route(endpoint, lambda route: held.append(route), times=1)
    with page.expect_request(endpoint):
        add_song(page, "<svg onload=alert(1)>")
    draft_counts(page, 2, 1, "Calculating…")
    assert protected()
    button(page, "Undo (1)").click()
    history_counts(page, 0, 1)
    draft_counts(page, 1, 1, 2)
    assert not protected()
    # Read the older composition from the real API, then deliver it after the newer
    # one. Use a distinct count to prove the view did not accept the old result.
    held[0].fulfill(response=held[0].fetch(), headers={"X-WST-Test-Old-Draft": "1"})
    page.wait_for_function("window.oldDraftRead === true")
    draft_counts(page, 1, 1, 2)
    assert read_state(page, path) == latest
    page.locator("#cancel-editor").click()
    expect(composite).to_have_attribute("aria-selected", "true")

    page.route(endpoint, lambda route: route.abort(), times=1)
    open_editor(page, "Composite")
    draft_counts(page, 1, 1, "Unavailable")
    expect(page.locator("#resolution-status")).to_contain_text("Network error")
    button(page, "Retry Count").click()
    draft_counts(page, 1, 1, 2)
    add_song(page, "Song A")
    page.locator("#direct-playlists").get_by_role("rowheader", name="Backing", exact=True).click()
    button(page, "Remove Playlist").click()
    draft_counts(page, 2, 0, 2)
    page.get_by_role("link", name="Playlists", exact=True).click()
    leave = page.get_by_role("dialog", name="Unsaved Playlist Changes")
    leave.get_by_role("button", name="Cancel").click()
    draft_counts(page, 2, 0, 2)
    page.locator("#cancel-editor").click()
    discard(page)
    assert read_state(page, path) == latest

    open_editor(page, "Composite")
    page.get_by_label("Description").fill("Updated description")
    add_song(page, "Song A")
    page.locator("#direct-songs").get_by_role("rowheader", name="Song B", exact=True).click()
    button(page, "Remove Selected").click()
    button(page, "Save").click()
    expect(page.locator("#feedback")).to_have_text("SUCCESS: Saved “Composite”.")
    expect(composite).to_have_attribute("aria-selected", "true")
    saved = read_state(page, path)
    assert saved["playlist"] == latest["playlist"] | {"description": "Updated description"}
    assert saved["direct_track_ids"] == [1]
    assert saved["direct_child_playlist_ids"] == latest["direct_child_playlist_ids"]
    backing = urljoin(url, f"{PLAYLISTS}/{ids['Backing']}")
    backing_before = read_state(page, backing)
    open_editor(page, "Composite")
    page.locator("#direct-playlists").get_by_role("rowheader", name="Backing", exact=True).click()
    button(page, "Remove Playlist").click()
    draft_counts(page, 1, 0, 1)
    button(page, "Save").click()
    expect(composite.locator(".number")).to_have_text(["1", "0", "1"])
    assert read_state(page, backing) == backing_before
    # Restore the fixture through the normal conditional endpoint for deletion tests.
    write_state(page, path, direct_track_ids=latest["direct_track_ids"],
                direct_child_playlist_ids=latest["direct_child_playlist_ids"], description=None)
    button(page, "Refresh Table").click()


def check_membership_history(page: Page, url: str) -> None:
    # Name the children in reverse ID order to distinguish listing order from saved member order.
    zulu, alpha = sorted(create_state(page, url, f"History child {index}") for index in (1, 2))
    write_state(page, zulu, name="Zulu history", direct_track_ids=[2])
    write_state(page, alpha, name="alpha history", direct_track_ids=[1])
    root = create_state(page, url, "History root", direct_track_ids=[1],
                        direct_child_playlist_ids=[zulu.rsplit("/", 1)[1], alpha.rsplit("/", 1)[1]])
    original = read_state(page, root)
    writes = []

    def record_write(request) -> None:
        if request.method in ("POST", "PUT") and request.url in (root, urljoin(url, PLAYLISTS)):
            writes.append(request)

    page.on("request", record_write)
    button(page, "Refresh Table").click()
    open_editor(page, "History root")
    children = page.get_by_role("grid", name="Included playlists")
    expect(children.get_by_role("rowheader")).to_have_text(["alpha history", "Zulu history"])
    draft_counts(page, 1, 2, 2)
    history_counts(page, 0, 0)
    controls = [page.locator(f"#{label}-membership") for label in ("undo", "redo")]
    widths = [control.bounding_box()["width"] for control in controls]

    def protected() -> bool:
        return page.evaluate("!window.dispatchEvent(new Event('beforeunload', {cancelable: true}))")

    def remove_song(title: str) -> None:
        page.locator("#direct-songs").get_by_role("rowheader", name=title, exact=True).click()
        button(page, "Remove Selected").click()

    add_song(page, "Song B")
    history_counts(page, 1, 0)
    draft_counts(page, 2, 2, 2)
    page.keyboard.press("Control+z")
    page.keyboard.press("Control+z")
    history_counts(page, 0, 1)
    draft_counts(page, 1, 2, 2)
    assert not protected()

    description = page.get_by_label("Description")
    description.press("x")
    expect(description).to_have_value("x")
    assert protected()
    description.press("Control+z")
    expect(description).to_have_value("")
    assert not protected()
    description.press("Control+y")
    expect(description).to_have_value("x")
    history_counts(page, 0, 1)
    assert protected()
    description.press("Control+z")
    # Firefox retains control of the shifted shortcut inside text fields.
    assert description.evaluate("""el => el.dispatchEvent(new KeyboardEvent("keydown", {
        key: "Z", ctrlKey: true, shiftKey: true, bubbles: true, cancelable: true,
    }))""")
    history_counts(page, 0, 1)
    page.locator("#source-songs tbody tr").first.focus()
    page.keyboard.press("Control+y")
    draft_counts(page, 2, 2, 2)
    page.keyboard.press("Control+z")
    history_counts(page, 0, 1)
    page.keyboard.press("Control+Shift+Y")
    history_counts(page, 0, 1)
    page.keyboard.press("Control+Shift+Z")
    page.keyboard.press("Control+Shift+Z")
    history_counts(page, 1, 0)
    draft_counts(page, 2, 2, 2)

    remove_song("Song A")
    history_counts(page, 2, 0)
    draft_counts(page, 1, 2, 2)
    button(page, "Undo (2)").click()
    draft_counts(page, 2, 2, 2)
    button(page, "Redo (1)").click()
    draft_counts(page, 1, 2, 2)
    children.get_by_role("rowheader", name="alpha history").click()
    button(page, "Remove Playlist").click()
    draft_counts(page, 1, 1, 1)
    button(page, "Undo (3)").click()
    expect(children.get_by_role("rowheader")).to_have_text(["alpha history", "Zulu history"])
    draft_counts(page, 1, 2, 2)
    button(page, "Redo (1)").click()
    draft_counts(page, 1, 1, 1)
    for available in (3, 2, 1):
        button(page, f"Undo ({available})").click()
    history_counts(page, 0, 3)
    draft_counts(page, 1, 2, 2)
    assert not protected()
    for available in (3, 2):
        button(page, f"Redo ({available})").click()
    history_counts(page, 2, 1)

    page.get_by_role("link", name="Playlists", exact=True).click()
    leave = page.get_by_role("dialog", name="Unsaved Playlist Changes")
    expect(leave).to_contain_text("Discard your unsaved changes and return to Playlists?")
    expect(leave.get_by_role("button")).to_have_text(["Cancel", "Discard Changes"])
    expect(leave.get_by_role("button", name="Cancel")).to_have_css("background-color", "rgb(255, 212, 119)")
    expect(leave.get_by_role("button", name="Discard Changes")).to_have_css("background-color", "rgb(161, 43, 54)")
    for shortcut in ("Control+z", "Control+y", "Control+Shift+Z"):
        page.keyboard.press(shortcut)
        history_counts(page, 2, 1)
    leave.get_by_role("button", name="Cancel").click()
    draft_counts(page, 1, 2, 2)
    history_counts(page, 2, 1)

    children.get_by_role("rowheader", name="Zulu history").click()
    button(page, "Remove Playlist").click()
    history_counts(page, 3, 0)
    for _ in range(4):
        remove_song("Song B")
        add_song(page, "Song B")
    history_counts(page, 11, 0)
    for available in range(11, 1, -1):
        button(page, f"Undo ({available})").click()
    history_counts(page, 1, 10)
    assert [control.bounding_box()["width"] for control in controls] == widths
    draft_counts(page, 2, 2, 2)
    assert read_state(page, root) == original
    page.locator("#cancel-editor").click()
    discard(page)
    assert read_state(page, root) == original
    open_editor(page, "History root")
    history_counts(page, 0, 0)
    page.locator("#cancel-editor").click()
    expect(leave).to_be_hidden()
    assert not writes
    page.remove_listener("request", record_write)


def check_editor_recovery(page: Page, url: str) -> None:
    endpoint = urljoin(url, PLAYLISTS)
    backing = create_state(page, url, "Recovery backing", direct_track_ids=[1])
    path = create_state(page, url, "Recovery root", direct_child_playlist_ids=[backing.rsplit("/", 1)[1]])
    button(page, "Refresh Table").click()
    open_editor(page, "Recovery root")
    name = page.get_by_label("Playlist name", exact=True)
    description = page.get_by_label("Description")
    save = button(page, "Save")
    status = page.locator("#editor-status")
    overwrite = page.get_by_role("button", name="Overwrite Saved Playlist")
    requests = []
    page.on("request", lambda request: requests.append(request.post_data_json)
            if request.url == path and request.method == "PUT" else None)

    name.fill("Working root")
    description.fill("Working notes")
    add_song(page, "Song B")
    first = write_state(page, path, description="External revision one")
    save.click()
    conflict = page.get_by_role("dialog", name="Playlist Modified", exact=True)
    expect(conflict).to_contain_text("External revision one")
    check_message(page.locator("#overwrite-warning"), "WARNING", "rgb(210, 155, 33)")
    expect(overwrite).to_have_css("background-color", "rgb(161, 43, 54)")
    expect(conflict.get_by_role("button", name="Cancel")).to_be_focused()
    conflict.get_by_role("button", name="Cancel").click()
    expect(name).to_have_value("Working root")
    draft_counts(page, 1, 1, 2)
    history_counts(page, 1, 0)
    assert len(requests) == 1 and read_state(page, path) == first

    save.click()
    expect(conflict).to_be_visible()
    second = write_state(page, path, description="External revision two")
    overwrite.click()
    repeated = page.get_by_role("dialog", name="Playlist Modified Again")
    expect(repeated).to_contain_text("modified again while you were reviewing")
    expect(repeated).to_contain_text("External revision two")
    assert [post["expected_fingerprint"] for post in requests][2:] == [first["fingerprint"]]
    assert read_state(page, path) == second
    expect(page.locator("#undo-membership")).to_have_text("Undo (1)")
    overwrite.click()
    expect(row(page, "Working root")).to_have_attribute("aria-selected", "true")
    saved = read_state(page, path)
    assert requests[-1]["expected_fingerprint"] == second["fingerprint"]
    assert saved["playlist"]["created_at"] == first["playlist"]["created_at"]
    assert saved["playlist"]["description"] == "Working notes"
    assert saved["direct_track_ids"] == [2]

    open_editor(page, "Working root")
    history_counts(page, 0, 0)
    description.fill("Copied working notes")
    copy = button(page, "Save As…")
    dialog = page.get_by_role("dialog", name="Save Playlist As")
    new_name = dialog.get_by_label("New playlist name")
    submit = dialog.get_by_role("button", name="Save As", exact=True)
    copy.click()
    new_name.fill("Recovery backing")
    submit.click()
    expect(dialog).to_contain_text("playlist name is already in use")
    expect(new_name).to_have_value("Recovery backing")
    dialog.get_by_role("button", name="Cancel").click()
    expect(description).to_have_value("Copied working notes")
    before_copy = len(read_state(page, endpoint)["playlists"])
    copy.click()
    new_name.fill("Working copy (A&B), [1]!")
    submit.click()
    working_copy = row(page, "Working copy (A&B), [1]!")
    expect(working_copy).to_have_attribute("aria-selected", "true")
    expect_playlist_count(page, before_copy + 1)
    copy_id = working_copy.get_attribute("data-playlist-id")
    assert copy_id != saved["playlist"]["playlist_id"]
    copied = read_state(page, f"{endpoint}/{copy_id}")
    assert copied["playlist"]["description"] == "Copied working notes"
    assert copied["direct_track_ids"] == saved["direct_track_ids"]
    assert copied["direct_child_playlist_ids"] == saved["direct_child_playlist_ids"]
    assert read_state(page, path) == saved
    write_state(page, backing, direct_track_ids=[1, 2])
    copy_tracks = read_state(page, f"{endpoint}/{copy_id}/resolved")["tracks"]
    assert copy_tracks[1]["is_direct"] and copy_tracks[1]["inherited_from_child_ids"] == copied["direct_child_playlist_ids"]

    open_editor(page, "Working root")
    description.fill("Survives deletion")
    add_song(page, "Song A")
    remove_elsewhere(page, url, saved["playlist"]["playlist_id"])
    save.click()
    expect(status).to_contain_text("The original playlist no longer exists")
    expect(save).to_be_disabled()
    expect(description).to_have_value("Survives deletion")
    draft_counts(page, 2, 1, 2)
    history_counts(page, 1, 0)
    button(page, "Undo (1)").click()
    draft_counts(page, 1, 1, 2)
    button(page, "Redo (1)").click()
    draft_counts(page, 2, 1, 2)
    copy.click()
    new_name.fill("Recovered root")
    submit.click()
    recovered = row(page, "Recovered root")
    expect(recovered).to_have_attribute("aria-selected", "true")
    recovered_id = recovered.get_attribute("data-playlist-id")
    assert recovered_id not in {saved["playlist"]["playlist_id"], copy_id}
    recovered_path = f"{endpoint}/{recovered_id}"
    restored = read_state(page, recovered_path)
    assert restored["playlist"]["description"] == "Survives deletion"
    assert restored["direct_track_ids"] == [1, 2]
    assert restored["direct_child_playlist_ids"] == copied["direct_child_playlist_ids"]
    assert page.request.get(path).status == 404

    open_editor(page, "Recovered root")
    history_counts(page, 0, 0)
    description.fill("Committed despite lost response")
    page.locator("#direct-songs").get_by_role("rowheader", name="Song A", exact=True).click()
    button(page, "Remove Selected").click()
    button(page, "Undo (1)").click()
    committed = []

    def lose_response(route: Route) -> None:
        committed.append(route.fetch().status)
        route.abort()

    page.route(recovered_path, lose_response, times=1)
    save.click()
    expect(status).to_contain_text("Save could not be confirmed. Network error")
    expect(save).to_be_disabled()
    expect(description).to_have_value("Committed despite lost response")
    history_counts(page, 0, 1)
    assert committed == [200]
    check = button(page, "Check Saved State…")
    inspection = page.get_by_role("dialog", name="Current Saved State")
    page.route(recovered_path, lambda route: route.abort(), times=1)
    check.click()
    expect(inspection).to_contain_text("Could not check saved state")
    inspection.get_by_role("button", name="Close").click()
    expect(save).to_be_disabled()
    check.click()
    expect(inspection).to_contain_text("Description: Committed despite lost response")
    inspection.get_by_role("button", name="Close").click()
    expect(save).to_be_enabled()
    expect(status).to_contain_text("earlier Save remains unconfirmed")
    page.locator("#cancel-editor").click()
    discard(page)

    # Losing a Save As response leaves the new identity unselected, even
    # after the listing shows a playlist with the requested name.
    open_editor(page, "Recovered root")
    copy.click()
    new_name.fill("Possible copy")
    page.route(endpoint, lose_response, times=1)
    submit.click()
    expect(status).to_contain_text("Save could not be confirmed")
    expect(copy).to_be_disabled()
    check.click()
    expect(inspection).to_contain_text("Possible copy")
    expect(inspection).to_contain_text("earlier request remains unconfirmed")
    inspection.get_by_role("button", name="Close").click()
    expect(copy).to_be_enabled()
    expect(page.locator("#feedback")).to_be_empty()
    expect(description).to_have_value("Committed despite lost response")
    page.locator("#cancel-editor").click()
    expect(page.locator("#leave-editor-dialog")).to_be_hidden()
    expect(page.get_by_role("grid", name="Saved playlists")).to_be_visible()
    expect(row(page, "Possible copy")).to_have_attribute("aria-selected", "false")
    assert committed == [200, 201]


def check_editor_validation(page: Page, url: str, database: Path, ids: dict[str, str]) -> None:
    missing_track = 9007199254740993
    with sqlite_connect(database) as connection:
        connection.execute(
            "INSERT INTO playlist_tracks VALUES (?, ?)", (ids["Cycle A"], missing_track),
        )
    open_editor(page, "Cycle A")
    expect(page.locator("#direct-songs")).to_contain_text(f"Unavailable track (ID {missing_track})")
    draft_counts(page, 1, 1, "Unavailable")
    expect(page.locator("#resolution-status")).to_contain_text("Cycle A → Cycle B → Cycle A")
    name = page.get_by_label("Playlist name", exact=True)
    name.fill("Repair draft")
    button(page, "Save").click()
    expect(page.locator("#editor-status")).to_contain_text(f"catalog tracks do not exist: {missing_track}")
    expect(name).to_have_value("Repair draft")
    # With the dangling direct song removed, conditional Save catches the
    # prospective cycle in the proposed composition.
    page.locator("#direct-songs").get_by_role("rowheader").click()
    button(page, "Remove Selected").click()
    button(page, "Undo (1)").click()
    expect(page.locator("#direct-songs")).to_contain_text(f"Unavailable track (ID {missing_track})")
    button(page, "Redo (1)").click()
    button(page, "Save").click()
    expect(page.locator("#editor-status")).to_contain_text("playlist inclusion cycle")
    page.locator("#cancel-editor").click()
    discard(page)

    damaged = create_state(page, url, "Damaged constituent")
    damaged_id = damaged.rsplit("/", 1)[1]
    damaged_root = create_state(page, url, "Root with damage", direct_child_playlist_ids=[damaged_id])
    with sqlite_connect(database) as connection:
        connection.execute("INSERT INTO playlist_tracks VALUES (?, ?)", (damaged_id, missing_track))
    button(page, "Refresh Table").click()
    open_editor(page, "Root with damage")
    description = page.get_by_label("Description")
    description.fill("Keep this draft")
    add_song(page, "Song A")
    draft_counts(page, 1, 1, "Unavailable")
    expect(page.locator("#resolution-status")).to_contain_text("integrity problem")
    button(page, "Save").click()
    expect(page.locator("#editor-status")).to_contain_text("integrity problem")
    expect(description).to_have_value("Keep this draft")
    draft_counts(page, 1, 1, "Unavailable")
    unchanged = read_state(page, damaged_root)
    assert unchanged["playlist"]["description"] is None and unchanged["direct_track_ids"] == []
    assert unchanged["direct_child_playlist_ids"] == [damaged_id]
    page.locator("#direct-playlists").get_by_role("rowheader", name="Damaged constituent").click()
    button(page, "Remove Playlist").click()
    draft_counts(page, 1, 0, 1)
    button(page, "Save").click()
    expect(page.locator("#feedback")).to_have_text("SUCCESS: Saved “Root with damage”.")
    expect(row(page, "Root with damage")).to_have_attribute("aria-selected", "true")
    corrected = read_state(page, damaged_root)
    assert corrected["playlist"]["description"] == "Keep this draft"
    assert corrected["direct_track_ids"] == [1] and corrected["direct_child_playlist_ids"] == []

    child = create_state(page, url, "Missing child fixture")
    root = create_state(page, url, "Missing root fixture", direct_child_playlist_ids=[child.rsplit("/", 1)[1]])
    button(page, "Refresh Table").click()
    open_editor(page, "Missing root fixture")
    remove_elsewhere(page, url, child.rsplit("/", 1)[1])
    add_song(page, "Song A")
    draft_counts(page, 1, 1, "Unavailable")
    expect(page.locator("#resolution-status")).to_contain_text("included playlist does not exist")
    button(page, "Save As…").click()
    dialog = page.get_by_role("dialog", name="Save Playlist As")
    dialog.get_by_label("New playlist name").fill("Would copy missing member")
    dialog.get_by_role("button", name="Save As", exact=True).click()
    expect(dialog).to_contain_text("included playlist does not exist")
    dialog.get_by_role("button", name="Cancel").click()
    draft_counts(page, 1, 1, "Unavailable")
    page.locator("#cancel-editor").click()
    discard(page)
    assert read_state(page, root)["direct_track_ids"] == []


def check_editor_layout(page: Page, url: str, database: Path) -> None:
    import_track = runpy.run_path(str(ROOT / "tests/test_application_start_game.py"))["import_track"]
    engine = create_sqlite_engine(database)
    try:
        tracks = [import_track(engine, f"Artist - Long List {index:02}.mp3") for index in range(65)]
        children = [create_playlist_with_composition(engine, f"Layout child {index:02}").playlist.playlist_id
                    for index in range(14)]
        state = create_playlist_with_composition(engine, "Long editor fixture", track_ids=tracks,
                                                 child_playlist_ids=children)
    finally:
        engine.dispose()
    with sqlite_connect(database) as connection:
        connection.execute(
            "UPDATE tracks SET artist = NULL, title = NULL, duration_seconds = NULL, "
            "metadata_status = 'needs_review', media_status = 'missing', problems = ? WHERE track_id = ?",
            ('[{"code":"file_missing","message":"Fixture file is missing"}]', tracks[0]),
        )
        connection.executemany("UPDATE tracks SET duration_seconds = ? WHERE track_id = ?",
                               [(12 * 60 + 34, tracks[1]), (123 * 60 + 45, tracks[2])])
        connection.execute(
            "UPDATE tracks SET title = ? WHERE track_id = ?",
            ("Stored Title", tracks[1]),
        )
    button(page, "Refresh Table").click()
    open_editor(page, "Long editor fixture")
    expect(page.locator("#source-songs")).to_contain_text("Artist - Long List 00.mp3")
    expect(page.locator("#direct-songs")).to_contain_text("Fixture file is missing")
    draft_counts(page, 65, 14, 65)
    for selector in ("#source-songs", "#direct-songs"):
        table = page.locator(selector)
        columns = ["Artist", "Title", "Length"]
        if selector == "#direct-songs":
            columns.append("Membership")
        expect(table.get_by_role("columnheader")).to_have_text(columns)
        length = table.get_by_role("columnheader", name="Length")
        expect(length).to_have_css("white-space", "nowrap")
        expect(length).to_have_css("text-align", "right")
        expect(length).to_have_css("font-weight", "700")
        for value in ("12:34", "123:45"):
            expect(table.get_by_text(value, exact=True)).to_have_css("text-align", "right")
        expect(table.get_by_text("Stored Artist", exact=True).first).to_have_css("font-weight", "400")
        expect(table.get_by_role("rowheader", name="Stored Title", exact=True).first).to_have_css("font-weight", "400")
    included = page.get_by_role("region", name="Included playlists", exact=True)
    direct = page.get_by_role("region", name="Direct songs", exact=True)
    source_panel = page.get_by_role("region", name="Source", exact=True)
    destination_column = page.get_by_role("region", name="Destination", exact=True)
    expect(source_panel).to_have_css("background-color", "rgb(255, 255, 255)")
    expect(source_panel).to_have_css("border-top-width", "1px")
    expect(destination_column).to_have_css("background-color", "rgba(0, 0, 0, 0)")
    for property_name in ("border-top-width", "border-top-left-radius", "padding-top", "padding-inline-start"):
        expect(destination_column).to_have_css(property_name, "0px")
    expect(included.get_by_role("button")).to_have_text(["Remove Playlist"])
    expect(direct.locator(".panel-toolbar button")).to_have_text(
        ["Remove Selected", "Remove All Matching", "Preview Song"],
    )
    expect(button(page, "Remove Song")).to_have_count(0)
    for panel in (included, direct):
        expect(panel).to_have_css("background-color", "rgb(255, 255, 255)")
        expect(panel).to_have_css("border-top-width", "1px")
        expect(panel).to_have_css("border-top-color", "rgb(201, 213, 228)")
    expect(direct.locator("#destination-counts")).to_have_count(1)
    expect(direct.locator("#destination-search-help")).to_have_count(1)
    expect(direct.locator("#draft-counts")).to_have_count(0)
    expect(included.locator("#draft-counts")).to_have_count(0)
    for heading_id in ("source", "destination", "direct-playlists", "direct-songs"):
        heading = page.locator(f"#{heading_id}-heading")
        expect(heading).to_have_css("background-color", "rgb(20, 43, 89)")
        expect(heading).to_have_css("color", "rgb(245, 245, 250)")
        assert heading.evaluate("(el) => el.offsetWidth < el.parentElement.clientWidth / 2")
    songs_mode = button(page, "Songs")
    expect(songs_mode).to_have_css("color", "rgb(23, 45, 83)")
    expect(songs_mode).to_have_css("border-bottom-color", "rgb(255, 209, 102)")
    for width, height in [(1280, 800), (1920, 1080), (2560, 1440), (600, 640)]:
        page.set_viewport_size({"width": width, "height": height})
        assert page.evaluate("document.documentElement.scrollWidth") == width
        groups = destination_column.locator(".destination-groups")
        column_gap = page.locator(".editor-panels").evaluate("(el) => parseFloat(getComputedStyle(el).gap)")
        column, child, songs = [panel.bounding_box() for panel in (destination_column, included, direct)]
        assert column["x"] == child["x"] == songs["x"]
        assert column["width"] == child["width"] == songs["width"]
        assert abs(songs["y"] - (child["y"] + child["height"]) - column_gap) < .1
        expect(groups).to_have_css("background-color", "rgba(0, 0, 0, 0)")
        summary = page.locator("#draft-counts").bounding_box()
        assert summary["y"] + summary["height"] <= child["y"]
        for panel, action in (("source", "Add All Matching"), ("destination", "Remove All Matching")):
            fields = [page.locator(f"#{panel}-{name}") for name in ("artist", "title", "directory", "membership")]
            artist, title, directory, membership = [field.bounding_box() for field in fields]
            assert artist["y"] == title["y"] < directory["y"] == membership["y"]
            assert artist["x"] == directory["x"] < title["x"] == membership["x"]
            assert abs(artist["width"] - title["width"]) <= 1
            errors = page.locator(f"#{panel}-filter-errors")
            expect(errors).to_be_hidden()
            fields[0].fill("Atlas OR")
            fields[1].fill('"')
            expect(errors).to_have_text(re.compile(r"ERROR:.*Artist:.*after the last operator.*Title:.*Close the quoted phrase", re.DOTALL))
            expect(errors).to_have_css("border-left-color", "rgb(181, 41, 53)")
            box = errors.bounding_box()
            assert abs(box["width"] - errors.locator("..").bounding_box()["width"]) <= 1
            for name, field in zip(("artist", "title"), fields[:2], strict=True):
                expect(field).to_have_attribute("aria-invalid", "true")
                expect(field).to_have_attribute("aria-describedby", f"{panel}-{name}-error")
                expect(field).to_have_css("border-top-color", "rgb(181, 41, 53)")
            expect(button(page, action)).to_be_disabled()
            fields[0].fill("")
            expect(errors).not_to_contain_text("Artist:")
            expect(errors).to_contain_text("Title:")
            fields[1].fill("")
            expect(errors).to_be_hidden()
            expect(button(page, action)).to_be_enabled()
        page.evaluate("window.scrollTo(0, 0)")
        for container in ("#source-songs", "#direct-songs", "#direct-playlists"):
            assert page.locator(container).evaluate("(el) => el.scrollHeight > el.clientHeight")
        for label in ("Undo (0)", "Redo (0)", "Save", "Save As…", "Cancel"):
            expect(button(page, label)).to_be_in_viewport()
        expect(page.locator(".admin-header")).to_have_css("background-color", "rgb(20, 43, 89)")
        if width >= 1280:
            left, right = [panel.bounding_box() for panel in page.locator(".editor-panel").all()]
            assert left["x"] + left["width"] < right["x"] and left["y"] == right["y"]
            for label in ("Artist", "Title", "Directory", "Membership"):
                expect(page.locator(f"#source-{label.lower()}")).to_be_in_viewport()
            for label in ("Add Selected", "Add All Matching", "Clear Filters"):
                expect(page.locator("#source-songs-view").get_by_role("button", name=label, exact=True)).to_be_in_viewport()
            expect(button(page, "Remove Selected")).to_be_in_viewport()
            expect(button(page, "Remove All Matching")).to_be_in_viewport()
            for field in ("artist", "title", "directory", "membership"):
                expect(page.locator(f"#destination-{field}")).to_be_in_viewport()
    source = page.locator("#source-songs")
    destination = page.locator("#direct-songs")
    for width, height in [(1280, 800), (1920, 1080), (2560, 1440), (600, 640)]:
        page.set_viewport_size({"width": width, "height": height})
        page.mouse.move(0, 0)
        for label, alignment in [("Artist", "left"), ("Title", "left"), ("Length", "right")]:
            heading = source.get_by_role("columnheader", name=label)
            control = heading.get_by_role("button")
            other = destination.get_by_role("columnheader", name=label)
            for prop in ("font-weight", "font-family", "font-size", "color"):
                expect(control).to_have_css(prop, other.evaluate("(el, prop) => getComputedStyle(el)[prop]", prop))
            for prop, value in [
                ("background-color", "rgba(0, 0, 0, 0)"), ("border-top-width", "0px"),
                ("white-space", "nowrap"), ("text-align", alignment),
            ]:
                expect(control).to_have_css(prop, value)
            assert heading.evaluate("(el) => getComputedStyle(el.closest('thead')).backgroundColor") == other.evaluate(
                "(el) => getComputedStyle(el.closest('thead')).backgroundColor"
            )
        summary = page.locator("#source-search-help summary")
        reference = page.get_by_role("region", name="Search reference")
        expect(reference).to_be_hidden()
        table_height = source.evaluate("(el) => el.clientHeight")
        summary.press("Enter")
        expect(reference).to_be_visible()
        assert reference.evaluate("(el) => el.clientHeight > innerHeight * .22 && el.scrollWidth === el.clientWidth")
        expect(reference.locator("h5")).to_have_text(
            ["Searching Artist and Title", "Search expression examples", "Directory", "Membership", "Combined filters"]
        )
        expect(reference.locator("tbody tr")).to_have_count(9)
        expect(reference.locator("dt")).to_have_text(
            ["All songs", "Direct only", "Inherited only", "Direct and inherited", "Not included"]
        )
        summary.press("Tab")
        expect(reference).to_be_focused()
        if reference.evaluate("(el) => el.scrollHeight > el.clientHeight"):
            page.keyboard.press("End")
            page.wait_for_function("document.querySelector('.search-help-content').scrollTop > 0")
        else:
            assert source.evaluate("(el) => el.clientHeight > 0")
        assert page.evaluate("document.documentElement.scrollWidth") == width
        expect(summary).to_be_in_viewport()
        if width >= 1280:
            for label in ("Add Selected", "Add All Matching", "Save"):
                expect(button(page, label)).to_be_in_viewport()
        summary.press("Space")
        expect(reference).to_be_hidden()
        assert source.evaluate("(el) => el.clientHeight") == table_height
        destination_help = page.locator("#destination-search-help summary")
        destination_reference = page.get_by_role("region", name="Destination search reference")
        expect(destination_reference).to_be_hidden()
        destination_height = destination.evaluate("(el) => el.clientHeight")
        destination_help.press("Enter")
        expect(destination_reference).to_contain_text("searches only songs directly included")
        destination_help.press("Tab")
        expect(destination_reference).to_be_focused()
        assert destination_reference.evaluate("(el) => el.clientHeight > 100 && el.scrollWidth === el.clientWidth")
        if destination_reference.evaluate("(el) => el.scrollHeight > el.clientHeight"):
            page.keyboard.press("End")
            page.wait_for_function("document.querySelector('#destination-search-help .search-help-content').scrollTop > 0")
        destination_help.press("Space")
        expect(destination_reference).to_be_hidden()
        assert destination.evaluate("(el) => el.clientHeight") == destination_height
    page.set_viewport_size({"width": 1280, "height": 800})
    artist = source.get_by_role("button", name="Artist")
    title = source.get_by_role("button", name="Title")
    triangle = "(el) => getComputedStyle(el.querySelector('.sort-indicator'), '::before').content"
    assert artist.evaluate(triangle) == '"▲"'
    assert title.evaluate(triangle) == "none"
    artist.hover()
    expect(artist).to_have_css("background-color", "rgb(239, 244, 250)")
    artist.press("Tab")
    expect(title).to_be_focused()
    expect(title).to_have_css("outline-color", "rgb(36, 77, 136)")
    expect(title).to_have_css("outline-style", "solid")
    title.press("Enter")
    assert artist.evaluate(triangle) == "none"
    assert title.evaluate(triangle) == '"▲"'
    title.press("Space")
    assert title.evaluate(triangle) == '"▼"'
    page.set_viewport_size({"width": 1280, "height": 800})
    page.locator("#source-songs tbody tr").first.focus()
    page.keyboard.press("End")
    expect(page.locator("#source-songs tbody tr").last).to_be_focused()
    assert page.locator("#source-songs").evaluate("(el) => el.scrollTop > 0")
    assert page.locator("#direct-songs").evaluate("(el) => el.scrollTop === 0")
    expect(page.locator("#source-artist")).to_be_in_viewport()
    destination.locator("tbody tr").last.focus()
    assert destination.evaluate("(el) => el.scrollTop > 0")
    expect(page.locator("#destination-artist")).to_be_in_viewport()
    included = page.locator("#direct-playlists")
    included.locator("tbody tr").last.focus()
    assert included.evaluate("(el) => el.scrollTop > 0")
    expect(button(page, "Remove All Matching")).to_be_in_viewport()
    expect(button(page, "Save")).to_be_in_viewport()
    path = urljoin(url, f"{PLAYLISTS}/{state.playlist.playlist_id}")
    write_state(page, path, description="External long saved composition")
    page.set_viewport_size({"width": 600, "height": 640})
    button(page, "Save").click()
    conflict = page.get_by_role("dialog", name="Playlist Modified", exact=True)
    expect(conflict.locator("#overwrite-current li")).to_have_count(len(tracks) + len(children))
    body = conflict.locator(".dialog-body")
    assert body.evaluate("(el) => el.scrollHeight > el.clientHeight")
    body.evaluate("(el) => { el.scrollTop = el.scrollHeight; }")
    expect(conflict.locator("#overwrite-current li").last).to_be_in_viewport()
    for label in ("Cancel", "Overwrite Saved Playlist"):
        expect(conflict.get_by_role("button", name=label, exact=True)).to_be_in_viewport()
    conflict.get_by_role("button", name="Cancel", exact=True).click()
    page.locator("#cancel-editor").click()
    page.set_viewport_size({"width": 1280, "height": 800})
    open_editor(page, state.playlist.name)
    assert included.evaluate("(el) => el.scrollTop") == 0
    page.locator("#cancel-editor").click()


def check_source_songs(page: Page, url: str, database: Path) -> None:
    # Adjacent integer IDs above the JavaScript safe range must survive the
    # catalog, selection, resolution, history, and saved HTTP payload.
    first_id = 2**53
    first, second, third, fourth, root_song, accented, plain = range(first_id, first_id + 7)
    with sqlite_connect(database) as connection:
        connection.executemany(
            "INSERT INTO tracks (track_id, relative_path, artist, title, duration_seconds, "
            "created_at, metadata_source, metadata_status, media_status, problems) "
            "VALUES (?, ?, ?, ?, ?, '2026-01-01T00:00:00Z', 'filename', ?, 'valid', ?)",
            [
                (first, "Rock/first.mp3", "Atlas", "First Light", 600, "complete", "[]"),
                (second, "Rock/Archive/second.mp3", "Atlas Live", "Second Light", 120, "complete", "[]"),
                (third, "Rock/Archive/third.mp3", "atlas", "Third Light", 7425, "complete", "[]"),
                (fourth, "Rockabilly/Archive/fourth.mp3", "Zenith", "Fourth Light", 600, "complete", "[]"),
                (root_song, "source-root-song.mp3", None, None, None, "needs_review",
                 '[{"code":"metadata_missing","message":"Fixture catalog problem"}]'),
                (accented, "Café/Artists/accented.mp3", "Ärzte", "Ärzte Theme (Instrumental)", 180, "complete", "[]"),
                (plain, "Cafe/Artists/plain.mp3", "Arzte", "Arzte Theme", 180, "complete", "[]"),
            ],
        )
        connection.executemany(
            "UPDATE tracks SET release_year=?, sung_language=?, artist_country=? WHERE track_id=?",
            [
                (1980, "deu,eng", "DE", first),
                (1989, "eng", "GB", second),
                (1989, "deu", "DE", third),
                (1990, "und", None, fourth),
                (None, "zxx", "DE", accented),
            ],
        )
    left = create_state(page, url, "Source child left", direct_track_ids=[second, third]).rsplit("/", 1)[1]
    right = create_state(page, url, "Source child right", direct_track_ids=[second]).rsplit("/", 1)[1]
    path = create_state(
        page, url, "Source filter fixture", direct_track_ids=[first, third], direct_child_playlist_ids=[left, right],
    )
    saved = read_state(page, path)
    catalog_url = urljoin(url, "/api/admin/catalog")
    catalog = read_state(page, catalog_url)["tracks"]
    catalog_count = len(catalog)
    resolve_url = urljoin(url, f"{PLAYLISTS}/resolve-draft")
    resolves, catalog_reads, writes = [], [], []

    def record(request) -> None:
        if request.url == resolve_url:
            resolves.append(request.post_data_json)
        elif request.url == catalog_url:
            catalog_reads.append(request)
        elif request.method in ("POST", "PUT", "DELETE"):
            writes.append(request)

    page.on("request", record)
    button(page, "Refresh Table").click()
    open_editor(page, "Source filter fixture")
    draft_counts(page, 2, 2, 3)
    source = page.locator("#source-songs")
    rows = source.locator("tbody tr")
    selected = rows.and_(source.locator('[aria-selected="true"]'))
    counts = page.locator("#source-counts")
    artist = page.locator("#source-artist")
    title = page.locator("#source-title")
    directory = page.locator("#source-directory")
    membership = page.locator("#source-membership")
    add = button(page, "Add Selected")
    add_all = button(page, "Add All Matching")
    clear = page.locator("#clear-source-filters")

    def result_count(matches: int | str, selection: int = 0) -> None:
        matching = f"{matches:,}" if isinstance(matches, int) else matches
        expect(counts).to_have_text(f"{catalog_count:,} catalog songs · {matching} matching · {selection:,} selected")

    def row_ids(locator=rows) -> list[int]:
        return [int(value) for value in locator.evaluate_all("(rows) => rows.map(row => row.dataset.memberId)")]

    def song(track_id: int):
        return source.locator(f'tbody tr[data-member-id="{track_id}"]')

    result_count(catalog_count)
    year = page.locator("#source-year")
    language = page.locator("#source-language")
    country = page.locator("#source-country")
    bounds = page.locator("#source-year-range")
    for field in (year, language, country):
        expect(field).to_be_visible()
    assert len({field.bounding_box()["y"] for field in (year, language, country)}) == 1
    expect(bounds).to_be_hidden()
    title.fill("Light")
    year.select_option("range")
    page.locator("#source-year-from").fill("1989")
    page.locator("#source-year-to").fill("1980")
    result_count("—")
    expect(add_all).to_be_disabled()
    page.locator("#source-year-from").fill("1980")
    page.locator("#source-year-to").fill("1989")
    assert row_ids() == [first, third, second]
    language.select_option(label="German")
    country.select_option(label="Germany")
    assert row_ids() == [first, third]
    membership.select_option("both")
    directory.select_option("Rock")
    assert row_ids() == [third]
    expect(bounds).to_be_visible()
    clear.click()
    result_count(catalog_count)
    expect(bounds).to_be_hidden()
    for field in (title, directory, year, language, country,
                  page.locator("#source-year-from"), page.locator("#source-year-to")):
        expect(field).to_have_value("")
    expect(membership).to_have_value("all")
    year.select_option("1980")
    language.select_option(label="Multilingual")
    assert row_ids() == [first]
    language.select_option(label="English")
    assert row_ids() == [first]
    year.select_option("missing")
    language.select_option(label="Instrumental")
    assert row_ids() == [accented]
    year.select_option("")
    language.select_option(label="Unknown")
    country.select_option("missing")
    assert row_ids() == [fourth]
    language.select_option("missing")
    assert plain in row_ids() and fourth not in row_ids()
    clear.click()
    result_count(catalog_count)
    history_counts(page, 0, 0)
    assert not writes and read_state(page, path) == saved
    reference = page.get_by_role("region", name="Search reference")
    expect(reference).to_be_hidden()
    summary = page.locator("#source-search-help summary")
    summary.press("Enter")
    expect(reference).to_contain_text("Search ignores case and accent marks")
    expect(reference).to_contain_text("arz finds Ärzte")
    expect(reference).not_to_contain_text("The search then applies NOT")
    summary.press("Enter")
    artist.fill("arz")
    title.fill('"ärzte theme" NOT live')
    result_count(2)
    expect(song(accented).get_by_text("Ärzte", exact=True)).to_be_visible()
    expect(song(accented).get_by_role("rowheader")).to_have_text("Ärzte Theme (Instrumental)")
    directory.select_option("Café")
    assert row_ids() == [accented]
    artist.fill("A\u0308rz")
    directory.select_option("Cafe")
    assert row_ids() == [plain]
    artist.fill("ärzte OR")
    expect(artist).to_have_attribute("aria-invalid", "true")
    expect(add_all).to_be_disabled()
    clear.click()
    title.fill("Light")
    result_count(4)
    for column, first_order, reverse_order, direction in [
        ("Artist", [fourth, second, first, third], [first, third, second, fourth], "descending"),
        ("Title", [first, fourth, second, third], [third, second, fourth, first], "ascending"),
        ("Length", [second, first, fourth, third], [third, first, fourth, second], "ascending"),
    ]:
        head = source.get_by_role("columnheader", name=column)
        sort = head.get_by_role("button", name=column)
        sort.click()
        expect(head).to_have_attribute("aria-sort", direction)
        assert row_ids() == first_order
        sort.click()
        expect(head).to_have_attribute("aria-sort", "ascending" if direction == "descending" else "descending")
        assert row_ids() == reverse_order

    song(third).click()
    song(fourth).click(modifiers=["Control"])
    assert row_ids(selected) == [third, fourth]
    song(fourth).click(modifiers=["Control"])
    assert row_ids(selected) == [third]
    song(second).click(modifiers=["Shift"])
    assert row_ids(selected) == [fourth, second]
    song(third).click(modifiers=["Control", "Shift"])
    assert row_ids(selected) == [third, first, fourth, second]
    song(first).click()
    page.keyboard.press("Shift+ArrowDown")
    assert row_ids(selected) == [first, fourth]
    page.keyboard.press("Shift+End")
    assert row_ids(selected) == [first, fourth, second]
    page.keyboard.press("Shift+Home")
    assert row_ids(selected) == [third, first]
    page.keyboard.press("ArrowDown")
    assert row_ids(selected) == [first]
    page.keyboard.press("Control+a")
    result_count(4, 4)
    assert row_ids(selected) == row_ids()
    source.get_by_role("button", name="Title").click()
    result_count(4, 4)
    assert row_ids(selected) == [first, fourth, second, third]
    title.focus()
    page.keyboard.press("Control+a")
    assert title.evaluate("(el) => el.selectionStart === 0 && el.selectionEnd === el.value.length")
    result_count(4, 4)
    title.fill('"Light" NOT Fourth')
    result_count(3, 3)
    artist.fill("Third")
    result_count(0)
    expect(add_all).to_be_disabled()
    artist.fill("(ATLAS OR Zenith) NOT Live")
    result_count(2)
    expect(selected).to_have_count(0)
    assert row_ids() == [first, third]
    for value, expected in [("Rock", [first, third]), ("Rock/Archive", [third]), ("Rockabilly/Archive", [])]:
        directory.select_option(value)
        assert row_ids() == expected
    directory.select_option("Rock/Archive")
    membership.select_option("both")
    result_count(1)
    assert row_ids() == [third]
    song(third).click()
    help_summary = page.locator("#source-search-help summary")
    help_summary.press("Enter")
    help_summary.press("Enter")
    result_count(1, 1)
    assert row_ids(selected) == [third]
    expect(artist).to_have_value("(ATLAS OR Zenith) NOT Live")
    expect(title).to_have_value('"Light" NOT Fourth')
    expect(directory).to_have_value("Rock/Archive")
    expect(membership).to_have_value("both")
    expect(source.get_by_role("columnheader", name="Title")).to_have_attribute("aria-sort", "ascending")
    artist.fill("Atlas OR")
    expect(artist).to_have_attribute("aria-invalid", "true")
    expect(page.locator("#source-artist-error")).to_contain_text("after the last operator")
    expect(artist).to_have_value("Atlas OR")
    result_count("—")
    expect(rows).to_have_count(0)
    expect(add).to_be_disabled()
    expect(add_all).to_be_disabled()
    title.fill('"')
    expect(title).to_have_attribute("aria-invalid", "true")
    expect(page.locator("#source-title-error")).to_contain_text("Close the quoted phrase")
    clear.click()
    result_count(catalog_count)
    expect(artist).to_have_value("")
    expect(title).to_have_value("")
    expect(title).not_to_have_attribute("aria-invalid", "true")
    expect(directory).to_have_value("")
    expect(membership).to_have_value("all")
    directory.select_option(".")
    expect(song(root_song)).to_contain_text("Fixture catalog problem")
    expect(song(first)).to_have_count(0)
    clear.click()
    history_counts(page, 0, 0)
    assert len(resolves) == len(catalog_reads) == 1

    title.fill("Light")
    for choice, expected in [("direct", [first]), ("both", [third]), ("absent", [fourth]), ("inherited", [second])]:
        membership.select_option(choice)
        assert row_ids() == expected
    song(second).click()
    held: list[Route] = []
    page.route(resolve_url, lambda route: held.append(route), times=1)
    with page.expect_request(resolve_url):
        add.click()
    draft_counts(page, 3, 2, "Calculating…")
    history_counts(page, 1, 0)
    result_count("—")
    expect(source).to_contain_text("Calculating membership")
    expect(add_all).to_be_disabled()
    membership.select_option("all")
    result_count(4)
    expect(add_all).to_be_enabled()
    membership.select_option("inherited")
    result_count("—")
    button(page, "Undo (1)").click()
    draft_counts(page, 2, 2, 3)
    assert row_ids() == [second]
    page.evaluate("window.oldDraftRead = false")
    held[0].fulfill(response=held[0].fetch(), headers={"X-WST-Test-Old-Draft": "1"})
    page.wait_for_function("window.oldDraftRead === true")
    assert row_ids() == [second]
    history_counts(page, 0, 1)
    page.route(resolve_url, lambda route: route.abort(), times=1)
    button(page, "Redo (1)").click()
    draft_counts(page, 3, 2, "Unavailable")
    expect(source).to_contain_text("Membership is unavailable")
    expect(membership).to_have_value("inherited")
    result_count("—")
    expect(add).to_be_disabled()
    expect(add_all).to_be_disabled()
    button(page, "Retry Count").click()
    draft_counts(page, 3, 2, 3)
    result_count(0)
    membership.select_option("both")
    assert row_ids() == [second, third]
    page.locator(f"#direct-songs tr[data-member-id='{second}']").click()
    button(page, "Remove Selected").click()
    draft_counts(page, 2, 2, 3)
    membership.select_option("inherited")
    assert row_ids() == [second]
    page.locator("#direct-playlists").get_by_role("rowheader", name="Source child left").click()
    button(page, "Remove Playlist").click()
    draft_counts(page, 2, 1, 3)
    assert row_ids() == [second]
    page.locator("#direct-playlists").get_by_role("rowheader", name="Source child right").click()
    page.route(resolve_url, lambda route: held.append(route), times=1)
    with page.expect_request(resolve_url):
        button(page, "Remove Playlist").click()
    draft_counts(page, 2, 0, "Calculating…")
    membership.select_option("direct")
    assert row_ids() == [first, third]
    held[-1].continue_()
    draft_counts(page, 2, 0, 2)
    button(page, "Undo (4)").click()
    draft_counts(page, 2, 1, 3)
    assert row_ids() == [first, third]
    button(page, "Redo (1)").click()
    draft_counts(page, 2, 0, 2)
    assert row_ids() == [first, third]
    assert not writes and read_state(page, path) == saved
    page.locator("#cancel-editor").click()
    discard(page)

    open_editor(page, "Source filter fixture")
    draft_counts(page, 2, 2, 3)
    title.fill("Light")
    song(second).click()
    song(fourth).click(modifiers=["Control"])
    add.click()
    draft_counts(page, 4, 2, 4)
    history_counts(page, 1, 0)
    assert set(resolves[-1]["direct_track_ids"]) == {first, second, third, fourth}
    button(page, "Undo (1)").click()
    draft_counts(page, 2, 2, 3)
    title.fill('"First Light"')
    before = len(resolves)
    add_all.click()
    expect(page.locator("#source-add-feedback")).to_contain_text("0 added · 1 already directly included")
    history_counts(page, 0, 1)
    assert len(resolves) == before
    title.fill("Light")
    song(second).click()
    song(fourth).click(modifiers=["Control"])
    song(second).dblclick()
    draft_counts(page, 3, 2, 3)
    assert set(resolves[-1]["direct_track_ids"]) == {first, second, third}
    history_counts(page, 1, 0)
    song(second).dblclick()
    history_counts(page, 1, 0)
    button(page, "Undo (1)").click()
    draft_counts(page, 2, 2, 3)
    title.fill("Light NOT First NOT Third")
    song(second).click()
    result_count(2, 1)
    add_all.click()
    draft_counts(page, 4, 2, 4)
    history_counts(page, 1, 0)
    assert set(resolves[-1]["direct_track_ids"]) == {first, second, third, fourth}
    assert len(catalog_reads) == 2 and not writes and read_state(page, path) == saved
    button(page, "Undo (1)").click()
    draft_counts(page, 2, 2, 3)
    page.get_by_label("Playlist name", exact=True).fill("Unsaved fixture name")
    page.locator("#cancel-editor").click()
    song(fourth).dispatch_event("dblclick")
    history_counts(page, 0, 1)
    discard(page)
    page.remove_listener("request", record)
    print("PASS live Source Songs filtering, sorting, exact IDs, selection, membership resolution, and grouped addition")


def check_destination_songs(page: Page, url: str) -> None:
    first, second, third, fourth, root_song, accented, plain = range(2**53, 2**53 + 7)
    source_fixture = row(page, "Source filter fixture").get_attribute("data-playlist-id")
    children = read_state(page, urljoin(url, f"{PLAYLISTS}/{source_fixture}"))["direct_child_playlist_ids"]
    initial_ids = [first, third, fourth, root_song, accented, plain]
    path = create_state(page, url, "Destination filter fixture",
                        direct_track_ids=initial_ids, direct_child_playlist_ids=children)
    saved = read_state(page, path)
    resolve_url = urljoin(url, f"{PLAYLISTS}/resolve-draft")
    resolves = []

    def record(request) -> None:
        if request.url == resolve_url:
            resolves.append(request.post_data_json)

    page.on("request", record)
    button(page, "Refresh Table").click()
    open_editor(page, "Destination filter fixture")
    draft_counts(page, 6, 2, 7)
    grid = page.locator("#direct-songs table")
    rows = grid.locator("tbody tr")
    selected = rows.and_(grid.locator('[aria-selected="true"]'))
    source = page.locator("#source-songs")
    artist, title, directory, member = [page.locator(f"#destination-{name}")
                                      for name in ("artist", "title", "directory", "membership")]
    clear = page.locator("#clear-destination-filters")
    remove = button(page, "Remove Selected")
    remove_all = button(page, "Remove All Matching")

    def result(total: int, matching: int | str, selection: int = 0) -> None:
        expect(page.locator("#destination-counts")).to_have_text(
            f"{total} direct songs · {matching} matching · {selection} selected"
        )

    def ids(locator=rows) -> list[int]:
        return [int(value) for value in locator.evaluate_all("(rows) => rows.map(row => row.dataset.memberId)")]

    def song(track_id: int):
        return grid.locator(f'tbody tr[data-member-id="{track_id}"]')

    result(6, 6)
    assert ids() == [plain, accented, first, third, fourth, root_song]
    expect(song(third)).to_contain_text("Direct + inherited")
    expect(song(first)).to_contain_text("Direct only")
    expect(song(second)).to_have_count(0)
    expect(directory.locator("option", has_text="Catalog root only")).to_have_count(1)
    expect(member.locator("option")).to_have_text(["All direct songs", "Direct only", "Direct and inherited"])

    artist.fill("(ARZ OR Atlas) NOT Live")
    title.fill('"arzte theme" OR "third light"')
    result(6, 3)
    assert ids() == [plain, accented, third]
    expect(song(accented).get_by_role("rowheader")).to_have_text("Ärzte Theme (Instrumental)")
    directory.select_option("Café")
    assert ids() == [accented]
    directory.select_option("Cafe")
    assert ids() == [plain]
    directory.select_option("Rock")
    assert ids() == [third]
    member.select_option("direct")
    result(6, 0)
    member.select_option("both")
    assert ids() == [third]
    song(third).click()
    artist.fill("Atlas OR")
    result(6, "—")
    expect(artist).to_have_value("Atlas OR")
    expect(artist).to_have_attribute("aria-invalid", "true")
    expect(page.locator("#destination-artist-error")).to_contain_text("after the last operator")
    title.fill('"')
    expect(page.locator("#destination-title-error")).to_contain_text("Close the quoted phrase")
    for control in (remove, remove_all):
        expect(control).to_be_disabled()
    clear.click()
    result(6, 6)
    expect(member).to_have_value("all")
    directory.select_option(".")
    assert ids() == [root_song]
    directory.select_option("Rock")
    assert ids() == [first, third]
    directory.select_option("Rock/Archive")
    assert ids() == [third]
    clear.click()
    history_counts(page, 0, 0)
    assert len(resolves) == 1

    page.locator("#source-title").fill("Second Light")
    source_song = source.get_by_role("rowheader", name="Second Light")
    source_song.click()
    source_selected = source.locator('tr[aria-selected="true"]')
    song(plain).click()
    song(first).click(modifiers=["Control"])
    assert ids(selected) == [plain, first]
    song(first).click(modifiers=["Control"])
    assert ids(selected) == [plain]
    song(fourth).click(modifiers=["Shift"])
    assert ids(selected) == [first, third, fourth]
    song(plain).click(modifiers=["Control", "Shift"])
    assert ids(selected) == [plain, accented, first, third, fourth]
    song(first).click()
    page.keyboard.press("Shift+ArrowDown")
    assert ids(selected) == [first, third]
    page.keyboard.press("Shift+End")
    assert ids(selected) == [first, third, fourth, root_song]
    page.keyboard.press("Shift+Home")
    assert ids(selected) == [plain, accented, first]
    page.keyboard.press("End")
    page.keyboard.press("ArrowUp")
    assert ids(selected) == [fourth]
    title.fill("Light")
    song(fourth).click()
    page.keyboard.press("Control+a")
    result(6, 3, 3)
    expect(source_selected).to_have_count(1)
    title.press("Control+a")
    assert title.evaluate("(el) => el.selectionStart === 0 && el.selectionEnd === el.value.length")
    result(6, 3, 3)
    title.press("Control+z")
    history_counts(page, 0, 0)
    title.fill("Light")
    for column, order in [
        ("Artist", [fourth, first, third]),
        ("Title", [first, fourth, third]),
        ("Length", [first, fourth, third]),
    ]:
        grid.get_by_role("button", name=column).press("Enter")
        assert ids() == order and ids(selected) == order
    grid.get_by_role("button", name="Length").click()
    assert ids() == [third, first, fourth]
    title.fill("Light NOT Fourth")
    result(6, 2, 2)
    title.fill("Light")
    result(6, 3, 2)
    song(third).dblclick()
    result(6, 3, 1)
    history_counts(page, 0, 0)

    # Work in the saved Source browser while changing Destination filters.
    button(page, "Playlists").click()
    page.locator("#source-playlist-rows").get_by_role("rowheader", name="Source filter fixture").dblclick()
    saved_source = page.locator("#source-playlist-rows")
    expect(saved_source.get_by_role("rowheader", name="Third Light")).to_be_visible()
    saved_source.get_by_role("rowheader", name="Third Light").click()
    clear.click()
    expect(saved_source.locator('tr[aria-selected="true"]')).to_have_count(1)
    assert ids(selected) == [third]
    button(page, "Songs").click()
    expect(page.locator("#source-title")).to_have_value("Second Light")
    expect(source_selected).to_have_count(1)

    # A Source add updates the Destination membership filter through the same request.
    member.select_option("both")
    assert ids() == [third]
    held: list[Route] = []
    page.route(resolve_url, lambda route: held.append(route), times=1)
    with page.expect_request(resolve_url):
        button(page, "Add Selected").click()
    result(7, "—")
    expect(grid.locator("tbody tr")).to_have_count(0)
    expect(page.locator("#direct-songs")).to_contain_text("Calculating membership")
    expect(remove_all).to_be_disabled()
    member.select_option("all")
    expect(song(first)).to_contain_text("Checking…")
    expect(remove_all).to_be_enabled()
    member.select_option("both")
    button(page, "Undo (1)").click()
    draft_counts(page, 6, 2, 7)
    assert ids() == [third]
    page.evaluate("window.oldDraftRead = false")
    held[0].fulfill(response=held[0].fetch(), headers={"X-WST-Test-Old-Draft": "1"})
    page.wait_for_function("window.oldDraftRead === true")
    assert ids() == [third]
    history_counts(page, 0, 1)

    page.route(resolve_url, lambda route: route.abort(), times=1)
    button(page, "Redo (1)").click()
    draft_counts(page, 7, 2, "Unavailable")
    expect(member).to_have_value("both")
    result(7, "—")
    expect(remove_all).to_be_disabled()
    expect(page.locator("#direct-songs")).to_contain_text("Membership is unavailable")
    member.select_option("all")
    expect(song(third)).to_contain_text("Unavailable")
    expect(remove_all).to_be_enabled()
    member.select_option("both")
    button(page, "Retry Count").click()
    draft_counts(page, 7, 2, 7)
    assert ids() == [third, second]
    expect(song(second)).to_contain_text("Direct + inherited")
    assert len(resolves) == 5

    # Remove one contributing child, then the last, and verify history updates both tables.
    page.locator("#source-membership").select_option("both")
    for index, name in enumerate(("Source child left", "Source child right"), start=2):
        page.locator("#direct-playlists").get_by_role("rowheader", name=name).click()
        button(page, "Remove Playlist").click()
        draft_counts(page, 7, 3-index, 7)
        assert ids() == ([second] if index == 2 else [])
        expect(source_song).to_have_count(1 if index == 2 else 0)
    member.select_option("direct")
    result(7, 7)
    expect(song(second)).to_contain_text("Direct only")
    button(page, "Undo (3)").click()
    draft_counts(page, 7, 1, 7)
    result(7, 6)
    button(page, "Redo (1)").click()
    draft_counts(page, 7, 0, 7)
    result(7, 7)
    button(page, "Undo (3)").click()
    button(page, "Undo (2)").click()
    draft_counts(page, 7, 2, 7)
    history_counts(page, 1, 2)

    # Group removal preserves inherited contributions and affects only selected direct IDs.
    clear.click()
    song(second).click()
    song(first).click(modifiers=["Control"])
    before = len(resolves)
    remove.click()
    draft_counts(page, 5, 2, 6)
    history_counts(page, 2, 0)
    assert len(resolves) == before + 1
    expect(page.locator("#destination-removal-feedback")).to_contain_text("2 direct songs removed.")
    expect(page.locator("dialog[open]")).to_have_count(0)
    expect(source_song).to_have_count(0)
    page.locator("#source-membership").select_option("inherited")
    expect(source_song).to_have_count(1)
    assert set(ids()) == set(initial_ids) - {first}
    button(page, "Undo (2)").click()
    draft_counts(page, 7, 2, 7)
    assert ids(selected) == []
    title.fill("no matches")
    expect(remove_all).to_be_disabled()
    remove_all.evaluate("(button) => button.click()")
    history_counts(page, 1, 1)
    assert read_state(page, path) == saved
    page.locator("#cancel-editor").click()
    discard(page)
    page.remove_listener("request", record)
    print("PASS Destination direct filters, exact sorting, desktop selection, current inheritance, and grouped removal")


def check_source_playlists(page: Page, url: str, database: Path) -> None:
    endpoint = urljoin(url, PLAYLISTS)
    a, b, c, d = [track["track_id"] for track in read_state(page, urljoin(url, "/api/admin/catalog"))["tracks"][:4]]

    def make(name, songs=(), children=()):
        return create_state(page, url, name, direct_track_ids=list(songs),
                            direct_child_playlist_ids=[child.rsplit("/", 1)[1] for child in children])

    dest = make("6D Destination")
    leaf = make("6D Leaf With A Long Display Name", [a])
    middle = make("6D Middle Shared Path Reference", [b], [leaf])
    branch = make("6D Beta", [c], [leaf])
    root = make("6D Älbum", [a], [middle, branch])
    intermediate = make("6D Intermediate", [], [dest])
    cycle = make("6D Cycle Candidate", [b], [intermediate, leaf])
    mixed_cycle = make("6D Mixed Cycle", [b], [cycle, leaf])
    ordinary = make("6D Unrelated", [d])
    missing = make("6D Deleted")
    corrupt = make("6D Corrupt", [c], [leaf])
    corrupt_peer = make("6D Corrupt Peer", [], [corrupt])
    with sqlite_connect(database) as connection:
        connection.execute("INSERT INTO playlist_inclusions VALUES (?, ?)",
                           (corrupt.rsplit("/", 1)[1], corrupt_peer.rsplit("/", 1)[1]))
    requests = []
    page.on("request", lambda request: requests.append(request.url))
    draft_url = f"{endpoint}/resolve-draft"
    initial = read_state(page, dest)
    button(page, "Refresh Table").click()
    row(page, "6D Destination").dblclick()
    draft_counts(page, 0, 0, 0)

    songs = page.locator("#source-songs")
    title = page.locator("#source-title")
    title.fill("NOT unused6d")
    page.locator("#source-directory").select_option("")
    page.locator("#source-membership").select_option("absent")
    songs.get_by_role("button", name="Length").click()
    song_rows = songs.locator("tbody tr")
    song_rows.nth(1).click()
    song_rows.nth(2).click(modifiers=["Shift"])
    song_selected = songs.locator('[aria-selected="true"]').evaluate_all("(rows) => rows.map(row => row.dataset.memberId)")

    songs_mode = button(page, "Songs")
    playlists_mode = button(page, "Playlists")
    expect(songs_mode).to_have_attribute("aria-pressed", "true")
    expect(playlists_mode).to_have_attribute("aria-pressed", "false")
    for selector in (songs_mode, playlists_mode):
        expect(selector).to_have_css("background-color", "rgba(0, 0, 0, 0)")
        expect(selector).to_have_css("border-top-width", "0px")
        expect(selector).to_have_css("color", "rgb(23, 45, 83)")
    expect(songs_mode).to_have_css("border-bottom-color", "rgb(255, 209, 102)")
    expect(playlists_mode).to_have_css("border-bottom-color", "rgba(0, 0, 0, 0)")
    playlists_mode.hover()
    expect(playlists_mode).to_have_css("background-color", "rgb(239, 244, 250)")
    songs_mode.focus()
    page.keyboard.press("Tab")
    expect(playlists_mode).to_be_focused()
    expect(playlists_mode).to_have_css("outline-color", "rgb(36, 77, 136)")
    expect(playlists_mode).to_have_css("outline-style", "solid")
    page.keyboard.press("Enter")
    expect(playlists_mode).to_have_attribute("aria-pressed", "true")
    expect(songs_mode).to_have_attribute("aria-pressed", "false")
    expect(playlists_mode).to_have_css("border-bottom-color", "rgb(255, 209, 102)")
    mode = page.locator("#source-playlists-view")
    browser_rows = mode.locator("tbody tr")
    scroller = page.locator("#source-playlist-rows")
    breadcrumbs = page.locator("#source-path")
    status = page.locator("#source-playlist-status")
    resolved = page.locator("#source-resolved-count")
    feedback = page.locator("#source-playlist-add-feedback")
    up = button(page, "Up one level")
    current_crumb = breadcrumbs.locator("[aria-current]")
    crumb_labels = breadcrumbs.locator("li > :is(a, [aria-current])")
    path_status = page.locator("#source-path-status")
    scroll_left = page.get_by_role("button", name="Scroll breadcrumbs left", include_hidden=True)
    scroll_right = page.get_by_role("button", name="Scroll breadcrumbs right", include_hidden=True)
    root_link = breadcrumbs.get_by_role("link", name="Playlists", exact=True)
    leaf_name = "6D Leaf With A Long Display Name"
    middle_name = "6D Middle Shared Path Reference"
    copy = button(page, "Add All Resolved Songs")
    add = button(page, "Add Selected")

    def source_row(path):
        return browser_rows.locator(f'xpath=self::tr[@data-source-key="playlist:{path.rsplit("/", 1)[1]}"]')

    def song_row(id):
        return browser_rows.locator(f'xpath=self::tr[@data-source-key="song:{id}"]')

    def browse(path, crumbs, count):
        source_row(path).dblclick()
        expect(current_crumb).to_have_text(crumbs[-1])
        expect(crumb_labels.nth(len(crumbs) - 1)).to_have_attribute("aria-current", "location")
        assert crumb_labels.all_text_contents()[:len(crumbs)] == crumbs
        expect(browser_rows).to_have_count(count)

    def go_root():
        if current_crumb.text_content() != "Playlists":
            root_link.click()
        expect(up).to_be_disabled()
        expect(source_row(root)).to_be_visible()

    def types():
        return browser_rows.evaluate_all("(rows) => rows.map(row => row.dataset.sourceType)")

    def selected():
        return browser_rows.locator('xpath=self::tr[@aria-selected="true"]')

    expect(up).to_be_disabled()
    expect(up).to_have_text("↑")
    expect(up).to_have_attribute("title", "Up one level")
    expect(current_crumb).to_have_text("Playlists")
    expect(scroll_left).to_be_hidden()
    expect(scroll_right).to_be_hidden()
    expect(copy).to_be_hidden()
    expect(browser_rows.first.locator("th")).to_contain_text("6D Älbum")
    assert all(row_type == "playlist" for row_type in types())
    root_crumbs = ["Playlists", "6D Älbum"]
    browse(root, root_crumbs, 3)
    expect(up).to_have_css("background-color", "rgb(255, 212, 119)")
    expect(current_crumb).to_have_css("font-weight", "700")
    expect(root_link).to_have_css("background-color", "rgba(0, 0, 0, 0)")
    expect(root_link).to_have_css("border-top-width", "0px")
    expect(breadcrumbs.locator(".breadcrumb-separator")).to_have_text(["/"])
    expect(breadcrumbs.locator(".breadcrumb-separator")).to_have_attribute("aria-hidden", "true")
    assert types() == ["playlist", "playlist", "song"]
    expect(resolved).to_have_text("3 resolved songs")
    expect(browser_rows.first.locator("th")).to_contain_text("6D Beta")
    source_row(branch).click()
    song_row(a).click(modifiers=["Shift"])
    expect(selected()).to_have_count(3)
    source_row(middle).click()
    page.keyboard.press("Shift+ArrowDown")
    expect(selected()).to_have_count(2)
    page.keyboard.press("Control+Shift+Home")
    expect(selected()).to_have_count(3)
    page.keyboard.press("Control+a")
    expect(selected()).to_have_count(3)
    expect(page.locator("#source-playlist-counts")).to_contain_text("2 playlists and 1 song selected")
    source_row(middle).press("Enter")
    expect(breadcrumbs.locator("[aria-current]")).to_have_text("6D Middle Shared Path Reference")
    expect(browser_rows).to_have_count(2)
    expect(selected()).to_have_count(0)
    left_trail = [*root_crumbs, middle_name, leaf_name]
    browse(leaf, left_trail, 1)
    expect(resolved).to_have_text("1 resolved song")
    song_row(a).click()
    expect(scroll_left).to_be_visible()
    expect(scroll_right).to_be_visible()
    expect(scroll_left).to_be_enabled()
    expect(scroll_right).to_be_disabled()
    assert current_crumb.evaluate("""el => {
        const bounds = el.getBoundingClientRect();
        const viewport = el.closest('#source-path').getBoundingClientRect();
        return bounds.left >= viewport.left && bounds.right <= viewport.right + 1;
    }""")
    start_scroll = breadcrumbs.evaluate("el => el.scrollLeft")
    scroll_left.press("Enter")
    expect(scroll_right).to_be_enabled()
    assert breadcrumbs.evaluate("el => el.scrollLeft") < start_scroll
    for _ in range(4):
        if not scroll_left.is_enabled():
            break
        scroll_left.click()
    expect(scroll_left).to_be_disabled()
    assert breadcrumbs.evaluate("el => el.scrollLeft") == 0
    for _ in range(4):
        if not scroll_right.is_enabled():
            break
        scroll_right.click()
    expect(scroll_right).to_be_disabled()
    expect(current_crumb).to_have_text(leaf_name)
    for width, height in ((2560, 1440), (600, 640), (1280, 800)):
        page.set_viewport_size({"width": width, "height": height})
        if width == 2560:
            expect(scroll_left).to_be_hidden()
            expect(scroll_right).to_be_hidden()
        else:
            expect(scroll_left).to_be_visible()
            expect(scroll_right).to_be_disabled()
        expect(up).to_be_in_viewport()
        expect(button(page, "Refresh Source")).to_be_in_viewport()
    up.click()
    expect(current_crumb).to_have_text(middle_name)
    expect(crumb_labels).to_have_text(left_trail)
    breadcrumbs.get_by_role("link", name="6D Älbum").press("Enter")
    expect(current_crumb).to_have_text("6D Älbum")
    expect(crumb_labels).to_have_text(left_trail)
    expect(browser_rows).to_have_count(3)
    expect(selected()).to_have_count(3)

    # A transient failure preserves the trail and a second attempt restores the leaf selection.
    page.route(middle, lambda route: route.abort(), times=1)
    breadcrumbs.get_by_role("link", name=leaf_name).click()
    expect(path_status).to_contain_text("Network error")
    expect(current_crumb).to_have_text("6D Älbum")
    expect(crumb_labels).to_have_text(left_trail)
    breadcrumbs.get_by_role("link", name=leaf_name).click()
    expect(current_crumb).to_have_text(leaf_name)
    expect(song_row(a)).to_have_attribute("aria-selected", "true")
    breadcrumbs.get_by_role("link", name="6D Älbum").click()
    browse(middle, [*root_crumbs, middle_name], 2)
    expect(crumb_labels).to_have_text(left_trail)
    up.click()
    browse(branch, [*root_crumbs, "6D Beta"], 2)
    expect(crumb_labels).to_have_text([*root_crumbs, "6D Beta"])
    source_row(leaf).click()
    page.keyboard.press("Enter")
    right_trail = [*root_crumbs, "6D Beta", leaf_name]
    expect(crumb_labels).to_have_text(right_trail)
    expect(song_row(a)).to_have_attribute("aria-selected", "false")
    up.click()
    expect(current_crumb).to_have_text("6D Beta")
    expect(source_row(leaf)).to_have_attribute("aria-selected", "true")
    songs_mode.press("Space")
    expect(title).to_have_value("NOT unused6d")
    expect(page.locator("#source-membership")).to_have_value("absent")
    expect(songs.locator("[aria-sort]")).to_have_text("Length")
    assert songs.locator('[aria-selected="true"]').evaluate_all("(rows) => rows.map(row => row.dataset.memberId)") == song_selected
    song_rows.nth(2).focus()
    page.keyboard.press("Shift+ArrowDown")
    expect(songs.locator('[aria-selected="true"]')).to_have_count(3)
    playlists_mode.press("Space")
    expect(current_crumb).to_have_text("6D Beta")
    expect(crumb_labels).to_have_text(right_trail)
    expect(source_row(leaf)).to_have_attribute("aria-selected", "true")
    write_state(page, branch, direct_child_playlist_ids=[])
    breadcrumbs.get_by_role("link", name=leaf_name).click()
    expect(path_status).to_contain_text("no longer included by its parent")
    expect(current_crumb).to_have_text("6D Beta")
    expect(crumb_labels).to_have_text(right_trail[:-1])
    expect(source_row(leaf)).to_have_count(0)
    write_state(page, branch, direct_child_playlist_ids=[leaf.rsplit("/", 1)[1]])
    draft_counts(page, 0, 0, 0)
    history_counts(page, 0, 0)
    assert initial == read_state(page, dest)
    assert page.evaluate("window.dispatchEvent(new Event('beforeunload', {cancelable: true}))")

    go_root()
    for width, height in ((1280, 800), (1920, 1080), (2560, 1440), (600, 640)):
        page.set_viewport_size({"width": width, "height": height})
        expect(mode).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
        assert scroller.evaluate("(el) => el.clientHeight > 80")
        if width > 700:
            expect(scroller).to_be_in_viewport(ratio=0.99)
            expect(page.locator("#destination-heading")).to_be_in_viewport()
    page.set_viewport_size({"width": 1280, "height": 800})
    source_row(ordinary).click()
    scroll_top = scroller.evaluate("(el) => { el.scrollTop = el.scrollHeight; return el.scrollTop; }")
    assert scroll_top > 0
    button(page, "Songs").click()
    button(page, "Playlists").click()
    expect(source_row(ordinary)).to_have_attribute("aria-selected", "true")
    assert scroller.evaluate("(el) => el.scrollTop") == scroll_top

    browse(root, root_crumbs, 3)
    source_row(middle).click()
    song_row(a).click(modifiers=["Control"])
    expect(selected()).to_have_count(2)
    held = []
    page.route(draft_url, lambda route: held.append(route), times=1)
    with page.expect_request(draft_url):
        add.click()
    expect(button(page, "Save")).to_be_disabled()
    draft_counts(page, 0, 0, 0)
    history_counts(page, 0, 0)
    assert held[0].request.post_data_json == {
        "playlist_id": dest.rsplit("/", 1)[1],
        "direct_track_ids": [a],
        "direct_child_playlist_ids": [middle.rsplit("/", 1)[1]],
    }
    held.pop().continue_()
    draft_counts(page, 1, 1, 2)
    history_counts(page, 1, 0)
    assert requests.count(draft_url) == 2  # Initial draft plus the validated candidate.
    assert read_state(page, dest) == initial
    button(page, "Undo (1)").click()
    draft_counts(page, 0, 0, 0)
    button(page, "Redo (1)").click()
    draft_counts(page, 1, 1, 2)
    go_root()
    browse(branch, ["Playlists", "6D Beta"], 2)
    source_row(leaf).click()
    song_row(c).dispatch_event("dblclick")
    draft_counts(page, 2, 1, 3)
    history_counts(page, 2, 0)
    song_row(c).dispatch_event("dblclick")
    history_counts(page, 2, 0)
    button(page, "Undo (2)").click()
    draft_counts(page, 1, 1, 2)
    go_root()
    browse(root, root_crumbs, 3)
    expect(selected()).to_have_count(2)
    before_redundant = requests.count(draft_url)
    add.click()
    expect(feedback).to_contain_text("1 playlist and 1 song already directly included")
    history_counts(page, 1, 1)
    assert requests.count(draft_url) == before_redundant

    go_root()
    source_row(dest).click()
    add.click()
    expect(feedback).to_have_text("ERROR: A playlist cannot include itself. No selected items were added.")
    expect(feedback.locator(".admin-message-detail")).to_have_count(0)
    history_counts(page, 1, 1)
    go_root()
    browse(mixed_cycle, ["Playlists", "6D Mixed Cycle"], 3)
    song_row(b).press("Control+a")
    add.click()
    expect(feedback).to_contain_text("Adding the selected playlists would create a circular reference. "
                                    "No selected items were added.")
    expect(feedback.locator(".admin-message-detail")).to_contain_text("6D Destination → 6D Cycle Candidate")
    draft_counts(page, 1, 1, 2)
    history_counts(page, 1, 1)
    go_root()
    source_row(cycle).click()
    add.click()
    expect(feedback).to_contain_text("ERROR: Adding the selected playlist would create a circular reference. "
                                    "No selected items were added.")
    expect(feedback.locator(".admin-message-detail")).to_have_text(
        "6D Destination → 6D Cycle Candidate → 6D Intermediate → 6D Destination"
    )
    draft_counts(page, 1, 1, 2)
    history_counts(page, 1, 1)

    go_root()
    source_row(leaf).click()
    add.click()
    draft_counts(page, 1, 2, 2)
    history_counts(page, 2, 0)
    browse(dest, ["Playlists", "6D Destination"], 0)
    expect(page.locator("#source-saved-notice")).to_be_visible()
    expect(resolved).to_have_text("0 resolved songs")
    expect(copy).to_be_disabled()
    go_root()
    browse(leaf, ["Playlists", "6D Leaf With A Long Display Name"], 1)
    expect(copy).to_be_enabled()
    copy.click()
    expect(feedback).to_contain_text("0 songs copied · 1 already directly included")
    history_counts(page, 2, 0)
    go_root()
    browse(root, root_crumbs, 3)
    copy.click()
    draft_counts(page, 3, 2, 3)
    history_counts(page, 3, 0)
    button(page, "Undo (3)").click()
    draft_counts(page, 1, 2, 2)
    write_state(page, root, direct_child_playlist_ids=[middle.rsplit("/", 1)[1]])
    button(page, "Refresh Source").click()
    expect(resolved).to_have_text("2 resolved songs")
    button(page, "Redo (1)").click()
    draft_counts(page, 3, 2, 3)
    history_counts(page, 3, 0)
    assert read_state(page, dest) == initial

    go_root()
    page.route(f"{ordinary}/resolved", lambda route: held.append(route), times=1)
    with page.expect_request(f"{ordinary}/resolved"):
        browse(ordinary, ["Playlists", "6D Unrelated"], 1)
    expect(resolved).to_contain_text("Resolving")
    expect(copy).to_be_disabled()
    held.pop().abort()
    expect(page.locator("#source-resolved-status")).to_contain_text("Network error")
    expect(song_row(d)).to_be_visible()
    expect(copy).to_be_disabled()
    button(page, "Refresh Source").click()
    expect(copy).to_be_enabled()

    def hold_source_responses(*paths):
        # Buffer the HTTP responses while their requests are still current.
        # Hold delivery to the application so Firefox can retire the network
        # routes independently of the simulated late responses.
        page.evaluate("""(paths) => {
            const fetchResponse = window.fetch;
            const delayed = new Set(paths.map((path) => new URL(path, document.baseURI).pathname));
            let release;
            const gate = new Promise((resolve) => { release = resolve; });
            window.staleSourceReady = 0;
            window.staleSourceReads = 0;
            window.releaseStaleSource = () => {
                window.fetch = fetchResponse;
                release();
            };
            window.fetch = async (...args) => {
                const hold = delayed.delete(new URL(args[0], document.baseURI).pathname);
                const response = await fetchResponse(...args);
                if (hold) {
                    const body = await response.text();
                    window.staleSourceReady += 1;
                    await gate;
                    response.text = async () => {
                        setTimeout(() => { window.staleSourceReads += 1; }, 0);
                        return body;
                    };
                }
                return response;
            };
        }""", paths)

    go_root()
    browse(leaf, ["Playlists", leaf_name], 1)
    go_root()
    hold_source_responses(ordinary, f"{ordinary}/resolved")
    source_row(ordinary).dblclick()
    expect(status).to_contain_text("Loading")
    page.wait_for_function("window.staleSourceReady === 2")
    go_root()
    browse(leaf, ["Playlists", "6D Leaf With A Long Display Name"], 1)
    expect(resolved).to_have_text("1 resolved song")
    page.evaluate("window.releaseStaleSource()")
    page.wait_for_function("window.staleSourceReads === 2")
    expect(resolved).to_have_text("1 resolved song")
    expect(song_row(a)).to_be_visible()
    expect(song_row(d)).to_have_count(0)

    go_root()
    browse(root, root_crumbs, 2)
    browse(middle, [*root_crumbs, middle_name], 2)
    browse(leaf, [*root_crumbs, middle_name, leaf_name], 1)
    go_root()
    hold_source_responses(root)
    breadcrumbs.get_by_role("link", name=leaf_name).click()
    expect(path_status).to_contain_text("Checking the saved playlist path")
    page.wait_for_function("window.staleSourceReady === 1")
    songs_mode.press("Space")
    playlists_mode.press("Space")
    expect(current_crumb).to_have_text("Playlists")
    expect(crumb_labels).to_have_text(left_trail)
    page.evaluate("window.releaseStaleSource()")
    page.wait_for_function("window.staleSourceReads === 1")
    expect(current_crumb).to_have_text("Playlists")
    expect(path_status).to_be_hidden()
    expect(source_row(root)).to_be_visible()

    doomed_parent = create_state(page, url, "6D Retained Parent", direct_child_playlist_ids=[missing.rsplit("/", 1)[1]])
    button(page, "Refresh Source").click()
    browse(doomed_parent, ["Playlists", "6D Retained Parent"], 1)
    browse(missing, ["Playlists", "6D Retained Parent", "6D Deleted"], 0)
    up.click()
    expect(current_crumb).to_have_text("6D Retained Parent")
    remove_elsewhere(page, url, doomed_parent.rsplit("/", 1)[1])
    breadcrumbs.get_by_role("link", name="6D Deleted").click()
    expect(path_status).to_contain_text("deleted or is unavailable")
    expect(crumb_labels).to_have_text(["Playlists"])
    expect(source_row(missing)).to_be_visible()

    remove_elsewhere(page, url, missing.rsplit("/", 1)[1])
    source_row(missing).dblclick()
    expect(status).to_contain_text("no longer available")
    expect(copy).to_be_disabled()
    up.click()
    expect(source_row(missing)).to_have_count(0)
    expect(source_row(corrupt)).to_contain_text("Integrity error")
    browse(corrupt, ["Playlists", "6D Corrupt"], 3)
    expect(page.locator("#source-resolved-status")).to_contain_text("Could not resolve saved songs")
    expect(copy).to_be_disabled()
    expect(song_row(c)).to_be_visible()
    browse(leaf, ["Playlists", "6D Corrupt", "6D Leaf With A Long Display Name"], 1)
    expect(copy).to_be_enabled()
    history_counts(page, 3, 0)
    write_state(page, leaf, direct_child_playlist_ids=[dest.rsplit("/", 1)[1]])
    button(page, "Save").click()
    expect(page.locator("#editor-status")).to_contain_text("playlist inclusion cycle")
    history_counts(page, 3, 0)
    assert read_state(page, dest) == initial
    write_state(page, leaf, direct_child_playlist_ids=[])
    button(page, "Save").click()
    expect(page.locator("#playlist-editor")).to_be_hidden()
    saved = read_state(page, dest)
    assert saved["direct_track_ids"] == sorted([a, b, c])
    assert saved["direct_child_playlist_ids"] == sorted(child.rsplit("/", 1)[1] for child in [middle, leaf])
    assert read_state(page, f"{dest}/resolved")["resolved_track_count"] == 3
    write_state(page, leaf, direct_track_ids=[a, d])
    assert read_state(page, f"{dest}/resolved")["resolved_track_count"] == 4
    print("PASS hierarchical Sources, atomic validation, grouped copy/history, live references, and layout")


def check_integrated_composition(page: Page, game: Page, url: str) -> None:
    first, second, third, fourth = range(2**53, 2**53 + 4)
    endpoint = urljoin(url, PLAYLISTS)
    left = create_state(page, url, "6F Left", direct_track_ids=[second, third])
    right = create_state(page, url, "6F Right", direct_track_ids=[second])
    left_id, right_id = (path.rsplit("/", 1)[1] for path in (left, right))
    saved_source = create_state(page, url, "6F Source", direct_track_ids=[fourth],
                                direct_child_playlist_ids=[left_id, right_id])
    name, description = "6F Composite", "Live children and a recursive copy"
    source = page.locator("#source-songs")
    destination = page.locator("#direct-songs")
    children = page.locator("#direct-playlists")
    browser = page.locator("#source-playlist-rows")
    breadcrumbs = page.locator("#source-path")
    resolve_url = f"{endpoint}/resolve-draft"
    requests = []

    def record(request) -> None:
        if request.url == resolve_url:
            requests.append(request)

    def member_ids(table, attribute="memberId") -> set:
        return set(table.locator("tbody tr").evaluate_all(
            "(rows, attribute) => rows.map(row => row.dataset[attribute])", attribute,
        ))

    def composition(tracks, includes, resolved) -> None:
        draft_counts(page, len(tracks), len(includes), resolved)
        request = requests[-1]
        assert set(request.post_data_json["direct_track_ids"]) == set(tracks)
        assert set(request.post_data_json["direct_child_playlist_ids"]) == set(includes)
        assert member_ids(children) == set(includes)
        inherited = {left_id: {second, third}, right_id: {second}}
        expected = set(tracks).union(*(inherited[id] for id in includes))
        response = request.response()
        assert response is not None and response.ok
        actual = response.json()["tracks"]
        assert {item["track"]["track_id"] for item in actual} == expected

    page.on("request", record)
    button(page, "New Playlist").click()
    composition([], [], 0)
    page.get_by_label("Playlist name", exact=True).fill(name)
    page.get_by_label("Description").fill(description)
    page.locator("#source-artist").fill("(Atlas OR Zenith) NOT Live")
    title = page.locator("#source-title")
    title.fill('"First Light" OR "Third Light" OR "Fourth Light"')
    directory = page.locator("#source-directory")
    directory.select_option("Rock")
    source_member = page.locator("#source-membership")
    source_member.select_option("absent")
    assert member_ids(source) == {str(first), str(third)}
    source.get_by_role("rowheader", name="First Light").click()
    source.get_by_role("rowheader", name="Third Light").click(modifiers=["Control"])
    button(page, "Add Selected").click()
    composition([first, third], [], 2)
    assert member_ids(source) == set()
    page.locator("#clear-source-filters").click()
    title.fill('"Song A" OR "Song B"')
    button(page, "Add All Matching").click()
    direct = [1, 2, first, third]
    composition(direct, [], 4)

    button(page, "Playlists").click()
    browser.get_by_role("rowheader", name="6F Right").click()
    button(page, "Add Selected").click()
    composition(direct, [right_id], 5)
    browser.get_by_role("rowheader", name="6F Source").dblclick()
    browser.get_by_role("rowheader", name="6F Left").dblclick()
    expect(breadcrumbs.locator("[aria-current]")).to_have_text("6F Left")
    button(page, "Up one level").click()
    expect(breadcrumbs.get_by_role("link", name="6F Left")).to_be_visible()
    browser.get_by_role("rowheader", name="6F Left").click()
    browser.get_by_role("rowheader", name="Fourth Light").click(modifiers=["Control"])
    button(page, "Add Selected").click()
    direct.append(fourth)
    includes = [left_id, right_id]
    composition(direct, includes, 6)
    history_counts(page, 4, 0)
    assert len(requests) == 5

    button(page, "Songs").click()
    expect(title).to_have_value('"Song A" OR "Song B"')
    title.fill("Light")
    source_member.select_option("inherited")
    destination_member = page.locator("#destination-membership")
    destination_member.select_option("both")
    assert member_ids(source) == {str(second)}
    assert member_ids(destination) == {str(third)}
    source.get_by_role("rowheader", name="Second Light").dblclick()
    composition([*direct, second], includes, 6)
    assert member_ids(source) == set()
    assert member_ids(destination) == {str(second), str(third)}
    destination.get_by_role("rowheader", name="Second Light").click()
    button(page, "Remove Selected").click()
    composition(direct, includes, 6)
    assert member_ids(source) == {str(second)}
    assert member_ids(destination) == {str(third)}

    # Destination changes while Source Playlists retains its route and mixed selection.
    button(page, "Playlists").click()
    expect(breadcrumbs.locator("[aria-current]")).to_have_text("6F Source")
    expect(browser.locator('tr[aria-selected="true"]')).to_have_count(2)
    destination_member.select_option("all")
    destination_title = page.locator("#destination-title")
    destination_title.fill('"Song A" OR "Song B"')
    button(page, "Remove All Matching").click()
    remaining = [first, third, fourth]
    composition(remaining, includes, 4)
    for child, retained, count in (("6F Left", [right_id], 4), ("6F Right", [], 3)):
        children.get_by_role("rowheader", name=child).click()
        button(page, "Remove Playlist").click()
        composition(remaining, retained, count)
    expect(browser.locator('tr[aria-selected="true"]')).to_have_count(2)
    button(page, "Songs").click()
    expect(source_member).to_have_value("inherited")
    assert member_ids(source) == set()
    button(page, "Undo (9)").click()
    composition(remaining, [right_id], 4)
    assert member_ids(source) == {str(second)}
    button(page, "Undo (8)").click()
    composition(remaining, includes, 4)
    button(page, "Undo (7)").click()
    composition(direct, includes, 6)
    destination_title.fill("Light")
    button(page, "Redo (3)").click()
    composition(remaining, includes, 4)
    assert member_ids(destination) == {str(id) for id in remaining}

    button(page, "Playlists").click()
    button(page, "Add All Resolved Songs").click()
    final = [*remaining, second]
    composition(final, includes, 4)
    history_counts(page, 8, 0)
    assert len(requests) == 15
    button(page, "Save").click()
    result = row(page, name)
    expect(result.locator(".number")).to_have_text(["4", "2", "4"])
    path = f"{endpoint}/{result.get_attribute('data-playlist-id')}"
    saved = read_state(page, path)
    assert saved["direct_track_ids"] == sorted(final)
    assert saved["direct_child_playlist_ids"] == sorted(includes)
    assert {entry["track"]["track_id"] for entry in read_state(page, f"{path}/resolved")["tracks"]} == set(final)
    open_editor(page, name)
    draft_counts(page, 4, 2, 4)
    history_counts(page, 0, 0)
    expect(page.get_by_label("Playlist name", exact=True)).to_have_value(name)
    notes = page.get_by_label("Description")
    expect(notes).to_have_value(description)
    expect(button(page, "Songs")).to_have_attribute("aria-pressed", "true")
    for field in (title, destination_title):
        expect(field).to_have_value("")
    for field in (source_member, destination_member):
        expect(field).to_have_value("all")
    for table in (source, destination):
        expect(table.locator('[aria-sort="ascending"]')).to_have_text("Artist")
        expect(table.locator('tr[aria-selected="true"]')).to_have_count(0)
    expect(page.locator("#destination-removal-feedback")).to_be_hidden()
    assert member_ids(destination) == {str(id) for id in final}

    controls = button(game, "Controls")
    choice = game.locator(".playlist-choice").filter(has=game.get_by_text(name, exact=True)).locator("small")
    controls.click()
    expect(choice).to_have_text("4 songs")
    button(game, "Back to Lobby").click()
    write_state(page, left, direct_track_ids=[1])
    assert read_state(page, path) == saved
    notes.fill("Saved after a concurrent child edit")
    button(page, "Save").click()
    expect(result.locator(".number")).to_have_text(["4", "2", "5"])
    resolved = read_state(page, f"{path}/resolved")["tracks"]
    assert {entry["track"]["track_id"] for entry in resolved} == {1, *final}
    copied = next(entry for entry in resolved if entry["track"]["track_id"] == third)
    assert copied["is_direct"] and copied["inherited_from_child_ids"] == []
    controls.click()
    expect(choice).to_have_text("5 songs")
    button(game, "Back to Lobby").click()

    # Deliver outstanding draft and saved Source reads after a new session
    # has opened, with its own authoritative result and Source navigation.
    held: dict[str, Route] = {}
    source_resolution = f"{saved_source}/resolved"

    def hold_first(route: Route) -> None:
        if route.request.url in held:
            route.continue_()
        else:
            held[route.request.url] = route

    page.route(resolve_url, hold_first)
    page.route(source_resolution, hold_first)
    open_editor(page, name)
    draft_counts(page, 4, 2, "Calculating…")
    button(page, "Playlists").click()
    with page.expect_request(source_resolution):
        browser.get_by_role("rowheader", name="6F Source").dblclick()
    expect(breadcrumbs.locator("[aria-current]")).to_have_text("6F Source")
    page.locator("#cancel-editor").click()
    expect(page.locator("#playlist-editor")).to_be_hidden()
    expect(page.locator("dialog[open]")).to_have_count(0)
    button(page, "New Playlist").click()
    composition([], [], 0)
    history_counts(page, 0, 0)
    expect(button(page, "Songs")).to_have_attribute("aria-pressed", "true")
    expect(notes).to_have_value("")
    button(page, "Playlists").click()
    expect(breadcrumbs.locator("li")).to_have_text(["Playlists"])
    expect(page.locator("#source-playlist-add-feedback")).to_be_hidden()
    assert set(held) == {resolve_url, source_resolution}
    for route in held.values():
        page.evaluate("window.oldDraftRead = false")
        route.fulfill(response=route.fetch(), headers={"X-WST-Test-Old-Draft": "1"})
        page.wait_for_function("window.oldDraftRead === true")
    draft_counts(page, 0, 0, 0)
    expect(breadcrumbs.locator("[aria-current]")).to_have_text("Playlists")
    expect(page.locator("#source-resolved-count")).to_be_empty()
    page.locator("#cancel-editor").click()
    page.unroute(resolve_url, hold_first)
    page.unroute(source_resolution, hold_first)
    page.remove_listener("request", record)
    print("PASS integrated composition, shared resolution, persistence, and live gameplay discovery")


def measure_song_operation(page: Page, selector: str, event: str, value: str = "") -> list[float]:
    measure = """async ([selector, event, value]) => {
        const element = document.querySelector(selector);
        const start = performance.now();
        if (event === "input" || event === "change") {
            element.value = value;
            element.dispatchEvent(new Event(event, {bubbles: true}));
        } else if (event === "select") {
            element.focus();
            element.dispatchEvent(new KeyboardEvent("keydown", {key: "a", ctrlKey: true, bubbles: true}));
        } else {
            element.click();
        }
        const synchronous = performance.now() - start;
        await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
        return [synchronous, performance.now() - start];
    }"""
    return page.evaluate(measure, [selector, event, value])


def check_source_bulk(page: Page, url: str, database: Path) -> None:
    catalog_url = urljoin(url, "/api/admin/catalog")
    total = 4100
    with sqlite_connect(database) as connection:
        count = connection.execute("SELECT count(*) FROM tracks").fetchone()[0]
        connection.executemany(
            "INSERT INTO tracks (relative_path, artist, title, duration_seconds, created_at, "
            "metadata_source, metadata_status, media_status) "
            "VALUES (?, ?, ?, ?, '2026-01-01T00:00:00Z', 'filename', 'complete', 'valid')",
            [
                (f"Bulk/Disc {index % 18}/Song {index:04}.mp3", f"Bulk Artist {index % 80:02}",
                 f"Bulk Song {index:04}", 90 + index % 700)
                for index in range(total - count)
            ],
        )
    catalog_ids = {track["track_id"] for track in read_state(page, catalog_url)["tracks"]}
    assert len(catalog_ids) == total
    path = create_state(page, url, "Bulk source fixture")
    initial = read_state(page, path)
    resolve_url = urljoin(url, f"{PLAYLISTS}/resolve-draft")
    requests = []
    page.on("request", lambda request: requests.append(request))
    button(page, "Refresh Table").click()
    open_editor(page, "Bulk source fixture")
    draft_counts(page, 0, 0, 0)
    rows = page.locator("#source-songs tbody tr")
    expect(rows).to_have_count(total)
    samples = {}
    for label, selector, event, value in [
        ("filter", "#source-title", "input", '"Bulk Song" AND NOT "Bulk Song 0"'),
        ("clear", "#clear-source-filters", "click", ""),
        ("artist sort", "#source-songs th.sortable-heading:nth-child(1) button", "click", ""),
        ("title sort", "#source-songs th.sortable-heading:nth-child(2) button", "click", ""),
        ("length sort", "#source-songs th.song-length button", "click", ""),
        ("select", "#source-songs tbody tr", "select", ""),
        ("add", "#add-all-matching", "click", ""),
    ]:
        samples[label] = measure_song_operation(page, selector, event, value)
    counts = page.locator("#source-counts")
    expect(counts).to_have_text("4,100 catalog songs · 4,100 matching · 4,100 selected")
    draft_counts(page, total, 0, total)
    history_counts(page, 1, 0)
    assert len([request for request in requests if request.url == resolve_url]) == 2
    assert len([request for request in requests if request.url == catalog_url]) == 1
    assert not [request for request in requests if request.method != "GET" and request.url != resolve_url]
    assert read_state(page, path) == initial
    assert page.evaluate("!window.dispatchEvent(new Event('beforeunload', {cancelable: true}))")
    page.locator("#source-title").fill('"Bulk Song 0000"')
    expect(counts).to_have_text("4,100 catalog songs · 1 matching · 1 selected")
    samples["undo"] = measure_song_operation(page, "#undo-membership", "click")
    draft_counts(page, 0, 0, 0)
    history_counts(page, 0, 1)
    assert page.evaluate("window.dispatchEvent(new Event('beforeunload', {cancelable: true}))")
    samples["redo"] = measure_song_operation(page, "#redo-membership", "click")
    draft_counts(page, total, 0, total)
    history_counts(page, 1, 0)
    expect(counts).to_have_text("4,100 catalog songs · 1 matching · 1 selected")
    assert page.evaluate("!window.dispatchEvent(new Event('beforeunload', {cancelable: true}))")
    assert len([request for request in requests if request.url == resolve_url]) == 4
    assert read_state(page, path) == initial
    timings = ", ".join(f"{label} {sync:.0f}/{frames:.0f}" for label, (sync, frames) in samples.items())
    print(f"4,100-song Firefox sync/two-frame ms: {timings}", flush=True)
    started = perf_counter()
    with page.expect_response(lambda result: result.url == path and result.request.method == "PUT",
                              timeout=15000) as saved_response:
        button(page, "Save").click()
    assert saved_response.value.ok, saved_response.value.text()
    expect(page.locator("#playlist-editor")).to_be_hidden(timeout=15000)
    save_ms = (perf_counter() - started) * 1000
    final = read_state(page, path)
    assert set(final["direct_track_ids"]) == catalog_ids
    assert len(final["direct_track_ids"]) == total and final["direct_child_playlist_ids"] == []
    assert [request.method for request in requests if request.url == path and request.method != "GET"] == ["PUT"]
    print(f"PASS 4,100-song Firefox bulk add, exact Undo/Redo, and Save ({save_ms:.0f} ms to close editor)")

    ordered_ids = sorted(catalog_ids)
    left = create_state(page, url, "Bulk nested left", direct_track_ids=ordered_ids[:3000])
    right = create_state(page, url, "Bulk nested right", direct_track_ids=ordered_ids[2000:],
                         direct_child_playlist_ids=[left.rsplit("/", 1)[1]])
    create_state(page, url, "Bulk recursive root",
                 direct_child_playlist_ids=[left.rsplit("/", 1)[1], right.rsplit("/", 1)[1]])
    button(page, "Refresh Table").click()
    button(page, "New Playlist").click()
    draft_counts(page, 0, 0, 0)
    page.get_by_label("Playlist name", exact=True).fill("Bulk recursive copy")
    expect(rows).to_have_count(total)
    rows.nth(15).click()
    scroller = page.locator("#source-songs")
    song_scroll = scroller.evaluate("(el) => { el.scrollTop = 600; return el.scrollTop; }")
    button(page, "Playlists").click()
    page.locator("#source-playlist-rows").get_by_role("rowheader", name=re.compile("Bulk recursive root")).dblclick()
    expect(page.locator("#source-resolved-count")).to_have_text("4,100 resolved songs")
    expect(page.locator("#source-playlist-rows tbody tr")).to_have_count(2)
    button(page, "Songs").click()
    assert scroller.evaluate("(el) => el.scrollTop") == song_scroll
    expect(rows.nth(15)).to_have_attribute("aria-selected", "true")
    button(page, "Playlists").click()
    expect(button(page, "Add All Resolved Songs")).to_be_enabled()
    before_copy = sum(request.url == resolve_url for request in requests)
    copy_timings = measure_song_operation(page, "#add-resolved-songs", "click")
    draft_counts(page, total, 0, total)
    history_counts(page, 1, 0)
    assert sum(request.url == resolve_url for request in requests) == before_copy + 1
    direct = page.locator("#direct-songs tbody tr")
    destination_title = page.locator("#destination-title")
    destination_title.fill('"Bulk Song 00"')
    selected_for_removal = {int(value) for value in direct.evaluate_all(
        "(rows) => rows.map(row => row.dataset.memberId)",
    )}
    expected_removal = {
        track["track_id"] for track in read_state(page, catalog_url)["tracks"]
        if (track["title"] or "").startswith("Bulk Song 00")
    }
    assert selected_for_removal == expected_removal and expected_removal
    direct.first.click()
    direct.first.press("Control+a")
    button(page, "Remove All Matching").click()
    remaining = catalog_ids - expected_removal
    draft_counts(page, len(remaining), 0, len(remaining))
    history_counts(page, 2, 0)
    expect(direct).to_have_count(0)
    expect(page.locator("#destination-counts")).to_contain_text("0 selected")
    page.locator("#source-path").get_by_role("link", name="Playlists", exact=True).click()
    button(page, "Undo (2)").click()
    draft_counts(page, total, 0, total)
    expect(direct).to_have_count(len(expected_removal))
    expect(page.locator("#destination-counts")).to_contain_text("0 selected")
    button(page, "Undo (1)").click()
    draft_counts(page, 0, 0, 0)
    destination_title.fill("not a catalog song")
    button(page, "Redo (2)").click()
    draft_counts(page, total, 0, total)
    button(page, "Redo (1)").click()
    draft_counts(page, len(remaining), 0, len(remaining))
    history_counts(page, 2, 0)
    assert sum(request.url == resolve_url for request in requests) == before_copy + 6
    destination_title.fill("")
    expect(direct).to_have_count(len(remaining))
    destination_scroll = page.locator("#direct-songs")
    assert destination_scroll.evaluate("(el) => { el.scrollTop = 600; return el.scrollTop; }") > 0
    with page.expect_response(lambda result: result.url == urljoin(url, PLAYLISTS)
                              and result.request.method == "POST", timeout=15000) as copied_response:
        button(page, "Save").click()
    assert copied_response.value.ok, copied_response.value.text()
    expect(page.locator("#playlist-editor")).to_be_hidden(timeout=15000)
    copied_id = row(page, "Bulk recursive copy").get_attribute("data-playlist-id")
    copied = read_state(page, urljoin(url, f"{PLAYLISTS}/{copied_id}"))
    assert set(copied["direct_track_ids"]) == remaining and copied["direct_child_playlist_ids"] == []
    open_editor(page, "Bulk recursive copy", timeout=15000)
    draft_counts(page, len(remaining), 0, len(remaining))
    history_counts(page, 0, 0)
    expect(destination_title).to_have_value("")
    assert {int(value) for value in direct.evaluate_all("(rows) => rows.map(row => row.dataset.memberId)")} == remaining
    for table_scroll in (scroller, destination_scroll):
        assert table_scroll.evaluate("(el) => el.scrollTop") == 0
    assert page.evaluate("window.dispatchEvent(new Event('beforeunload', {cancelable: true}))")
    page.locator("#cancel-editor").click()
    print(f"PASS 4,100-song recursive copy and filtered removal, grouped history and reopen "
          f"({copy_timings[0]:.0f}/{copy_timings[1]:.0f} ms copy sync/two-frame)")



def check_destination_bulk(page: Page, url: str) -> None:
    catalog = read_state(page, urljoin(url, "/api/admin/catalog"))["tracks"]
    catalog_ids = {track["track_id"] for track in catalog}
    total = len(catalog_ids)
    assert total == 4100
    filtered = {track["track_id"] for track in catalog if (track["title"] or "").startswith("Bulk Song ")
                and not track["title"].startswith("Bulk Song 0")}
    remaining = catalog_ids - filtered
    child = row(page, "Bulk nested left").get_attribute("data-playlist-id")
    inherited = set(read_state(page, urljoin(url, f"{PLAYLISTS}/{child}"))["direct_track_ids"])
    path = create_state(page, url, "Bulk Destination fixture",
                        direct_track_ids=sorted(catalog_ids), direct_child_playlist_ids=[child])
    saved = read_state(page, path)
    requests = []
    page.on("request", lambda request: requests.append(request))
    resolve_url = urljoin(url, f"{PLAYLISTS}/resolve-draft")
    button(page, "Refresh Table").click()
    open_editor(page, "Bulk Destination fixture", timeout=15000)
    draft_counts(page, total, 1, total)
    rows = page.locator("#direct-songs tbody tr")
    expect(rows).to_have_count(total)
    counts = page.locator("#destination-counts")
    expression = '"Bulk Song" AND NOT "Bulk Song 0"'
    samples = {}

    def run_sample(label: str, selector: str, event: str = "click", value: str = "") -> None:
        samples[label] = measure_song_operation(page, selector, event, value)

    def save() -> dict:
        with page.expect_response(lambda response: response.url == path and response.request.method == "PUT",
                                  timeout=15000) as saved_response:
            button(page, "Save").click()
        assert saved_response.value.ok, saved_response.value.text()
        expect(page.locator("#playlist-editor")).to_be_hidden(timeout=15000)
        return read_state(page, path)

    run_sample("Boolean filter", "#destination-title", "input", expression)
    expect(rows).to_have_count(len(filtered))
    run_sample("clear", "#clear-destination-filters")
    run_sample("Artist sort", "#direct-songs th.sortable-heading:nth-child(1) button")
    run_sample("Title sort", "#direct-songs th.sortable-heading:nth-child(2) button")
    run_sample("Length sort", "#direct-songs th.song-length button")
    run_sample("Select all", "#direct-songs tbody tr", "select")
    expect(counts).to_have_text("4,100 direct songs · 4,100 matching · 4,100 selected")
    run_sample("Remove Selected", "#remove-selected-songs")
    draft_counts(page, 0, 1, len(inherited))
    history_counts(page, 1, 0)
    expect(counts).to_have_text("0 direct songs · 0 matching · 0 selected")
    run_sample("Undo all", "#undo-membership")
    draft_counts(page, total, 1, total)
    history_counts(page, 0, 1)
    expect(counts).to_have_text("4,100 direct songs · 4,100 matching · 0 selected")

    page.locator("#destination-title").fill(expression)
    expect(rows).to_have_count(len(filtered))
    run_sample("Remove All Matching", "#remove-all-matching")
    draft_counts(page, len(remaining), 1, len(remaining | inherited))
    history_counts(page, 1, 0)
    expect(counts).to_have_text(f"{len(remaining):,} direct songs · 0 matching · 0 selected")
    run_sample("Undo filtered", "#undo-membership")
    draft_counts(page, total, 1, total)
    history_counts(page, 0, 1)
    page.locator("#clear-destination-filters").click()
    page.locator("#direct-songs").get_by_role("button", name="Artist").click()
    run_sample("Redo filtered", "#redo-membership")
    draft_counts(page, len(remaining), 1, len(remaining | inherited))
    history_counts(page, 1, 0)
    assert {int(value) for value in rows.evaluate_all("(rows) => rows.map(row => row.dataset.memberId)")} == remaining
    assert sum(request.url == resolve_url for request in requests) == 6
    assert not [request for request in requests if request.method != "GET" and request.url != resolve_url]
    assert read_state(page, path) == saved
    assert page.evaluate("!window.dispatchEvent(new Event('beforeunload', {cancelable: true}))")
    expect(page.locator("dialog[open]")).to_have_count(0)

    final = save()
    assert set(final["direct_track_ids"]) == remaining and final["direct_child_playlist_ids"] == [child]
    open_editor(page, "Bulk Destination fixture", timeout=15000)
    draft_counts(page, len(remaining), 1, len(remaining | inherited))
    assert {int(value) for value in rows.evaluate_all("(rows) => rows.map(row => row.dataset.memberId)")} == remaining
    button(page, "Remove All Matching").click()
    draft_counts(page, 0, 1, len(inherited))
    assert read_state(page, path) == final
    final = save()
    assert final["direct_track_ids"] == [] and final["direct_child_playlist_ids"] == [child]
    open_editor(page, "Bulk Destination fixture", timeout=15000)
    draft_counts(page, 0, 1, len(inherited))
    page.locator("#direct-playlists tbody tr").click()
    button(page, "Remove Playlist").click()
    draft_counts(page, 0, 0, 0)
    final = save()
    assert final["direct_track_ids"] == final["direct_child_playlist_ids"] == []
    open_editor(page, "Bulk Destination fixture", timeout=15000)
    draft_counts(page, 0, 0, 0)
    page.locator("#cancel-editor").click()
    timings = ", ".join(f"{label} {sync:.0f}/{frames:.0f}" for label, (sync, frames) in samples.items())
    print(f"4,100-song Destination Firefox sync/two-frame ms: {timings}", flush=True)
    print(f"PASS large Destination removal ({len(filtered):,} filtered), exact Redo, and three saved compositions")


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
    before_delete = len(read_state(page, urljoin(url, PLAYLISTS))["playlists"])
    held[0].continue_()
    expect(dialog).to_be_hidden()
    expect(page.locator("#feedback")).to_have_text("SUCCESS: Deleted “Composite revised twice”.")
    expect_playlist_count(page, before_delete - 1)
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
    new_composition = row(page, "New Composition").get_attribute("data-playlist-id")
    assert new_composition

    # Missing at confirmation, followed by a new playlist with an identical name.
    select(page, "New Composition")
    trigger.click()
    expect(confirm).to_be_enabled()
    remove_elsewhere(page, url, new_composition)
    replacement = page.request.post(urljoin(url, PLAYLISTS), data={
        "name": "New Composition", "direct_track_ids": [], "direct_child_playlist_ids": [],
    })
    assert replacement.ok
    confirm.click()
    expect(dialog).to_be_hidden()
    expect(feedback).to_have_text("WARNING: This playlist no longer exists.")
    expect(row(page, "New Composition")).to_have_attribute("aria-selected", "false")
    expect(row(page, "New Composition")).to_have_attribute(
        "data-playlist-id", replacement.json()["playlist"]["playlist_id"]
    )
    expect(trigger).to_be_disabled()

    # Missing before preview follows the same recovery path.
    select(page, "New Composition")
    remove_elsewhere(page, url, replacement.json()["playlist"]["playlist_id"])
    trigger.click()
    expect(dialog).to_be_hidden()
    expect(feedback).to_have_text("WARNING: This playlist no longer exists.")
    expect(row(page, "New Composition")).to_have_count(0)

    # Real integrity error introduced after listing, with recovery for healthy rows.
    select(page, "Backing")
    with sqlite_connect(database) as connection:
        connection.execute("INSERT INTO playlist_tracks VALUES (?, ?)", (ids["Backing"], 999))
    trigger.click()
    expect(page.locator("#delete-status")).to_contain_text("Stored playlist membership has an integrity problem.")
    expect(confirm).to_be_disabled()
    cancel.click()
    button(page, "Refresh Table").click()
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
    button(page, "Refresh Table").click()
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
    button(page, "Refresh Table").click()
    select(page, "Long impact target")
    button(page, "Delete…").click()
    dialog = page.get_by_role("dialog", name="Delete Playlist")
    expect(dialog.locator("tbody tr")).to_have_count(30)
    assert page.locator("#delete-body").evaluate("(el) => el.scrollHeight > el.clientHeight")
    for label in ("Cancel", "Delete Playlist"):
        expect(dialog.get_by_role("button", name=label)).to_be_in_viewport()
    dialog.get_by_role("button", name="Cancel").click()
    assert page.request.get(f"{endpoint}/{target_id}").ok


def editor_inspection_state(page: Page) -> dict:
    return page.evaluate("""() => {
      const ids = [
        "playlist-name", "playlist-description", "editor-status", "draft-counts", "resolution-status",
        "undo-membership", "redo-membership", "source-artist", "source-title", "source-directory",
        "source-membership", "source-add-feedback", "source-playlist-add-feedback", "source-path",
        "source-resolved-count", "source-resolved-status", "destination-artist", "destination-title",
        "destination-directory", "destination-membership", "destination-removal-feedback",
        "source-counts", "destination-counts",
      ];
      return {
        controls: ids.map(id => {
          const element = document.getElementById(id);
          return [element.value, element.textContent, element.disabled, element.hidden];
        }),
        tables: ["source-songs", "source-playlist-rows", "direct-songs", "direct-playlists"].map(id => {
          const table = document.getElementById(id);
          return [table.scrollTop, table.scrollLeft,
            [...table.querySelectorAll("tbody tr")].map(row =>
              [row.dataset.memberId, row.tabIndex, row.getAttribute("aria-selected")]),
            [...table.querySelectorAll("th[aria-sort]")].map(th => [th.textContent, th.ariaSort])];
        }),
        mode: document.getElementById("mode-playlists").getAttribute("aria-pressed"),
        dirty: !window.dispatchEvent(new Event("beforeunload", { cancelable: true })),
      };
    }""")


def membership_column_widths(page: Page, capacity: int) -> list[float]:
    headings = page.locator("#resolved-songs thead th")
    membership = headings.last
    expect(membership).to_have_text("Membership")
    assert membership.evaluate("""(el, capacity) => {
        const style = getComputedStyle(el);
        const width = el.getBoundingClientRect().width;
        const content = width - parseFloat(style.paddingLeft) - parseFloat(style.paddingRight);
        const range = document.createRange();
        range.selectNodeContents(el);
        return Math.abs(content - (18 * capacity - 4)) < 1 && range.getClientRects().length === 1;
    }""", capacity)
    return headings.evaluate_all("(cells) => cells.map(cell => cell.getBoundingClientRect().width)")


def check_resolved_viewer(page: Page, url: str, database: Path) -> None:
    first = 2**60
    tracks = [
        (first, "Rock/Archive/Shared 2.mp3", "Álva 2", "Shared 2", 60, "valid", "[]"),
        (first + 1, "Rock/Missing.mp3", "Alva 2", "Shared 2", None, "missing",
         '[{"code":"file_missing","message":"Stored missing file detail"}]'),
        (first + 2, "Rockabilly/Unreadable.mp3", "Alva 10", "Shared 10", None, "unreadable", "[]"),
        (first + 3, "Invalid.mp3", None, None, None, "invalid", "[]"),
        (first + 4, "Rock/Archive/Short.mp3", "Other", "Short", 4, "valid",
         '[{"code":"metadata_unreadable","message":"Stored ID3 detail"}]'),
        (first + 5, "Rock/New.mp3", "Other", "New addition", 15, "valid", "[]"),
    ]
    with sqlite_connect(database) as connection:
        connection.executemany(
            "INSERT INTO tracks (track_id, relative_path, artist, title, duration_seconds, media_status, "
            "problems, created_at, metadata_source, metadata_status) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, '2026-01-01T00:00:00Z', 'filename', 'complete')", tracks,
        )
        connection.executemany(
            "UPDATE tracks SET release_year=?, sung_language=?, artist_country=? WHERE track_id=?",
            [(1989, "spa", "GB", first), (1975, "eng,fra", "US", first + 1)],
        )
    left = create_state(page, url, "Inspect Left", direct_track_ids=[first, first + 1, first + 2])
    left_id = left.rsplit("/", 1)[1]
    right = create_state(page, url, "Inspect Right", direct_track_ids=[first, first + 3, first + 4],
                         direct_child_playlist_ids=[left_id])
    right_id = right.rsplit("/", 1)[1]
    root = create_state(page, url, "Inspect Root", direct_track_ids=[first],
                        direct_child_playlist_ids=[left_id, right_id])
    disappearing = create_state(page, url, "Inspect Disappearing")
    draft_url = urljoin(url, f"{PLAYLISTS}/resolve-draft")
    saved_url = f"{root}/resolved"
    saved_state = read_state(page, root)
    listing = page.locator("#listing")
    management = page.locator("#view-saved-resolved")
    destination = page.locator("#view-draft-resolved")
    viewer = page.locator("#resolved-dialog")
    close = viewer.get_by_role("button", name="Close", exact=True)
    summary = page.locator("#resolved-summary")
    songs = page.locator("#resolved-songs tbody tr")
    counts = page.locator("#resolved-counts")
    artist = page.locator("#resolved-artist")
    title = page.locator("#resolved-title")
    directory = page.locator("#resolved-directory")
    status = page.locator("#resolved-status-filter")
    clear = page.locator("#clear-resolved-filters")
    requests = []
    page.on("request", lambda request: requests.append(request))

    def ids() -> list[int]:
        return [int(value) for value in songs.evaluate_all("(rows) => rows.map(row => row.dataset.memberId)")]

    def selected() -> list[int]:
        return [int(value) for value in songs.and_(page.locator('[aria-selected="true"]')).evaluate_all(
            "(rows) => rows.map(row => row.dataset.memberId)",
        )]

    button(page, "Refresh Table").click()
    expect(management).to_be_disabled()
    select(page, "Inspect Root")
    listing_scroll = listing.evaluate("(el) => el.scrollLeft")
    with page.expect_response(saved_url) as response:
        management.click()
    expect(close).to_be_focused()
    assert response.value.request.method == "GET"
    shared = next(entry for entry in response.value.json()["tracks"] if entry["track"]["track_id"] == first)
    assert shared["is_direct"] and set(shared["inherited_from_child_ids"]) == {left_id, right_id}
    expect(summary).to_have_text("1 direct song · 2 included playlists · 5 unique resolved songs")
    expect(songs).to_have_count(5)
    membership_column_widths(page, 8)
    assert viewer.locator("#resolved-membership-legend").evaluate("(el) => el.clientHeight < 40")
    page.keyboard.press("Tab")
    expect(artist).to_be_focused()
    assert ids() == [first, first + 1, first + 2, first + 4, first + 3]
    expect(songs.nth(1)).to_contain_text("Missing")
    expect(songs.nth(1)).to_contain_text("Stored missing file detail")
    expect(songs.nth(2)).to_contain_text("Inaccessible")
    expect(songs.nth(3)).to_contain_text("Metadata needs review")
    expect(songs.nth(4)).to_contain_text("Invalid MP3")
    expect(page.locator("#playlist-editor")).to_be_hidden()
    assert not [request for request in requests if request.url.endswith("/api/admin/catalog")]

    legend = viewer.locator("#resolved-membership-legend li")
    expect(legend).to_have_text(["Direct membership (1)", "Inspect Left (3)", "Inspect Right (5)"])
    expect(viewer.get_by_role("columnheader").last).to_have_text("Membership")
    assert viewer.get_by_role("columnheader").last.get_by_role("button").count() == 0
    dots = songs.first.locator(".membership-dot")
    expect(dots).to_have_count(3)
    assert dots.evaluate_all("(dots) => dots.map(dot => dot.title)") == [
        "Direct membership", "Inspect Left", "Inspect Right",
    ]
    expect(dots.first).to_have_css("width", "14px")
    expect(dots.first).to_have_css("height", "14px")
    expect(dots.first).to_have_css("border-top-width", "1px")
    colors = [dot.evaluate("(el) => getComputedStyle(el).backgroundColor") for dot in dots.all()]
    assert colors == legend.locator(".membership-dot").evaluate_all(
        "(dots) => dots.map(dot => getComputedStyle(dot).backgroundColor)",
    )
    expect(songs.first).to_have_accessible_description("Direct membership · Inspect Left · Inspect Right")
    expect(songs.nth(1)).to_have_accessible_description("Inspect Left · Inspect Right")
    dots.last.hover()
    expect(dots.last).to_have_attribute("title", "Inspect Right")
    dots.last.click()
    expect(songs.first).to_be_focused()
    songs.nth(1).click(modifiers=["Control"])
    assert selected() == [first, first + 1]
    songs.nth(2).click(modifiers=["Shift"])
    assert selected() == [first + 1, first + 2]
    songs.nth(2).press("Shift+End")
    assert selected() == [first + 1, first + 2, first + 4, first + 3]
    expect(songs.first.locator("[data-field]")).to_have_text(["1989", "Spanish", "United Kingdom"])
    expect(songs.nth(1).locator("[data-field]")).to_have_text(["1975", "English, French", "United States"])
    expect(songs.nth(2).locator("[data-field]")).to_have_text(["—"] * 3)
    expect(songs.locator("input, [contenteditable], [title^='Edit ']")).to_have_count(0)
    expect(songs.first.locator(".resolved-catalog-status")).to_have_text("Available")
    assert songs.first.locator('[data-field="artist_country"]').evaluate("""cell => {
        const range = document.createRange();
        range.selectNodeContents(cell);
        return range.getClientRects().length === 1 && cell.scrollWidth <= cell.clientWidth;
    }""")
    year = viewer.get_by_role("button", name="Year", exact=True)
    expect(year).to_have_css("text-align", "right")
    for label in ("Year", "Language", "Country"):
        heading = viewer.get_by_role("button", name=label, exact=True)
        pair = [first, first + 1] if label == "Country" else [first + 1, first]
        for order in (pair, pair[::-1]):
            heading.click()
            assert ids() == [*order, first + 2, first + 4, first + 3]
            if label == "Year":
                expect(year).to_have_css("text-align", "right")
                assert year.evaluate("button => button.scrollWidth <= button.clientWidth")
                for song in (songs.first, songs.last):
                    expect(song.locator('[data-field="release_year"]')).to_have_css("text-align", "right")
            assert set(selected()) == {first + 1, first + 2, first + 3, first + 4}
    status_sort = viewer.get_by_role("button", name="Status", exact=True)
    status_sort.click()
    assert ids() == [first, first + 4, first + 3, first + 2, first + 1]
    assert set(selected()) == {first + 1, first + 2, first + 3, first + 4}
    status_sort.click()
    assert ids() == [first + 1, first + 2, first + 3, first + 4, first]
    viewer.get_by_role("button", name="Length", exact=True).click()
    assert ids()[:2] == [first + 4, first]
    viewer.get_by_role("button", name="Title", exact=True).click()
    assert ids()[:3] == [first, first + 1, first + 2]

    artist.fill("(alva OR other) NOT trio")
    title.fill('"shared" NOT live')
    directory.select_option("Rock")
    status.select_option("media")
    assert ids() == [first + 1]
    songs.first.press("Control+a")
    expect(counts).to_have_text("1 matching · 1 selected")
    assert "Disabled" not in status.locator("option").all_text_contents()
    status.select_option("available")
    assert ids() == [first]
    expect(counts).to_have_text("1 matching · 0 selected")
    expect(legend).to_have_text(["Direct membership (1)", "Inspect Left (3)", "Inspect Right (5)"])
    assert [dot.evaluate("(el) => getComputedStyle(el).backgroundColor") for dot in dots.all()] == colors
    directory.select_option(".")
    expect(viewer.get_by_text("No matching songs.")).to_be_visible()
    artist.fill("alva OR")
    title.fill('"shared')
    expect(artist).to_have_attribute("aria-invalid", "true")
    expect(title).to_have_attribute("aria-invalid", "true")
    expect(title).to_have_accessible_description("Title: Close the quoted phrase.")
    errors = page.locator("#resolved-filter-errors")
    expect(errors).to_contain_text("Artist: Enter a search term")
    expect(artist).to_have_css("border-top-color", "rgb(181, 41, 53)")
    assert errors.evaluate("(el) => el.offsetWidth === el.parentElement.offsetWidth")
    expect(counts).to_have_text("— matching · 0 selected")
    clear.click()
    expect(artist).not_to_have_attribute("aria-invalid", "true")
    expect(songs).to_have_count(5)
    songs.first.dblclick()
    expect(viewer).to_be_visible()
    directory.select_option("Rock/Archive")
    expect(songs).to_have_count(2)
    status_sort.click()
    page.keyboard.press("Escape")
    expect(viewer).to_be_hidden()
    expect(management).to_be_focused()
    expect(row(page, "Inspect Root")).to_have_attribute("aria-selected", "true")
    assert listing.evaluate("(el) => el.scrollLeft") == listing_scroll
    assert read_state(page, root) == saved_state

    select(page, "Cycle A")
    management.click()
    expect(page.locator("#resolved-notice")).to_contain_text("Could not resolve playlist membership")
    expect(songs).to_have_count(0)
    close.click()
    select(page, "Inspect Disappearing")
    remove_elsewhere(page, url, disappearing.rsplit("/", 1)[1])
    management.click()
    expect(page.locator("#resolved-notice")).to_contain_text("Could not resolve playlist membership")
    expect(button(page, "Retry Resolution")).to_be_visible()
    close.click()

    select(page, "Inspect Root")
    page.route(saved_url, lambda route: route.abort(), times=1)
    management.click()
    expect(page.locator("#resolved-notice")).to_contain_text("Network error")
    expect(songs).to_have_count(0)
    with page.expect_response(saved_url):
        button(page, "Retry Resolution").click()
    expect(songs).to_have_count(5)
    expect(counts).to_have_text("5 matching · 0 selected")
    expect(viewer.locator("th[aria-sort]")).to_have_text("Artist")
    close.click()

    held: list[Route] = []
    page.route(saved_url, lambda route: held.append(route))
    with page.expect_request(saved_url):
        management.click()
    expect(page.locator("#resolved-notice")).to_contain_text("Resolving")
    expect(songs).to_have_count(0)
    close.click()

    button(page, "New Playlist").click()
    draft_counts(page, 0, 0, 0)
    with page.expect_request(draft_url) as empty_request:
        destination.click()
    assert empty_request.value.post_data_json == {
        "playlist_id": None, "direct_track_ids": [], "direct_child_playlist_ids": [],
    }
    expect(viewer.get_by_role("heading")).to_have_text("Resolved Songs — Unnamed Playlist")
    expect(viewer.get_by_text("This composition contains no songs.")).to_be_visible()
    expect(legend).to_have_text(["Direct membership (0)"])
    with page.expect_response(saved_url) as obsolete:
        held[0].fulfill(response=held[0].fetch())
    assert obsolete.value.finished() is None
    page.evaluate("() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))")
    expect(viewer.get_by_text("This composition contains no songs.")).to_be_visible()
    expect(songs).to_have_count(0)
    expect(viewer.get_by_role("heading")).to_have_text("Resolved Songs — Unnamed Playlist")
    close.click()
    page.unroute(saved_url)
    history_counts(page, 0, 0)

    page.get_by_label("Playlist name", exact=True).fill("Unsaved inspection")
    add_song(page, "New addition")
    button(page, "Playlists").click()
    source_playlists = page.locator("#source-playlist-rows")
    source_playlists.get_by_role("rowheader", name="Inspect Right").click()
    button(page, "Add Selected").click()
    draft_counts(page, 1, 1, 6)
    history_counts(page, 2, 0)
    with page.expect_request(draft_url) as draft_request:
        destination.click()
    assert draft_request.value.post_data_json == {
        "playlist_id": None, "direct_track_ids": [first + 5], "direct_child_playlist_ids": [right_id],
    }
    expect(summary).to_have_text("1 direct song · 1 included playlist · 6 unique resolved songs")
    expect(songs).to_have_count(6)
    expect(legend).to_have_text(["Direct membership (1)", "Inspect Right (5)"])
    expect(songs.locator(f'xpath=self::tr[@data-member-id="{first}"]')).to_have_accessible_description("Inspect Right")
    expect(songs.locator(f'xpath=self::tr[@data-member-id="{first + 5}"]')).to_have_accessible_description(
        "Direct membership",
    )
    close.click()
    history_counts(page, 2, 0)
    page.locator("#cancel-editor").click()
    discard(page)

    open_editor(page, "Inspect Root")
    draft_counts(page, 1, 2, 5)
    page.get_by_label("Playlist name", exact=True).fill("Working name")
    page.get_by_label("Description").fill("Working description")
    add_song(page, "New addition")
    page.locator("#source-title").fill("short")
    page.locator(f'#source-songs tr[data-member-id="{first + 4}"]').click()
    button(page, "Add Selected").click()
    button(page, "Undo (2)").click()
    draft_counts(page, 2, 2, 6)
    page.locator("#source-artist").fill("other")
    page.locator("#source-songs").get_by_role("button", name="Length").click()
    page.locator("#source-songs tbody tr").first.click()
    page.locator("#destination-title").fill('shared OR "new addition"')
    page.locator("#direct-songs").get_by_role("button", name="Title").click()
    page.locator("#direct-songs tbody tr").first.click()
    button(page, "Playlists").click()
    source_playlists.get_by_role("rowheader", name="Inspect Right").dblclick()
    expect(page.locator("#source-resolved-count")).to_have_text("5 resolved songs")
    source_playlists.get_by_role("rowheader", name="Inspect Left").dblclick()
    expect(page.locator("#source-resolved-count")).to_have_text("3 resolved songs")
    before = editor_inspection_state(page)
    with page.expect_request(draft_url) as edited_request:
        destination.click()
    body = edited_request.value.post_data_json
    assert body["playlist_id"] == root.rsplit("/", 1)[1]
    assert set(body["direct_track_ids"]) == {first, first + 5}
    assert set(body["direct_child_playlist_ids"]) == {left_id, right_id}
    expect(viewer.get_by_role("heading")).to_have_text("Resolved Songs — Working name")
    expect(songs).to_have_count(6)
    songs.first.click()
    page.keyboard.press("Control+z")
    page.keyboard.press("Control+y")
    expect(songs).to_have_count(6)
    page.keyboard.press("Escape")
    expect(destination).to_be_focused()
    expect(page.locator("dialog[open]")).to_have_count(0)
    assert editor_inspection_state(page) == before
    history_counts(page, 1, 1)
    assert read_state(page, root) == saved_state
    assert all(request.method == "GET" or request.url == draft_url for request in requests)
    page.locator("#cancel-editor").click()
    discard(page)
    print("PASS saved, empty, new and modified resolved-song inspection, exact IDs, filters, selection and retries")


def wheel_to_offset(page: Page, selector: str, delta: int, target: int, *, max_events: int) -> None:
    """Drive the scrollport with real wheel input and require the expected distance."""
    scroller = page.locator(selector)
    # A single event can move less than its requested delta in a short scrollport.
    for _ in range(max_events):
        previous = scroller.evaluate("(el) => el.scrollTop")
        page.mouse.wheel(0, delta)
        page.wait_for_function(
            "([selector, previous]) => document.querySelector(selector).scrollTop > previous",
            arg=[selector, previous],
        )
        if scroller.evaluate("(el) => el.scrollTop") >= target:
            break
    assert scroller.evaluate("(el) => el.scrollTop") >= target


def check_resolved_membership_overflow(page: Page, url: str) -> None:
    track_id = 2**60
    names = [f"Palette {index:02} " + "W" * 21 for index in range(32)]
    children = [
        create_state(page, url, name, direct_track_ids=[track_id] if index < 31 else []).rsplit("/", 1)[1]
        for index, name in enumerate(names)
    ]
    create_state(page, url, "Inspect Wide Palette", direct_track_ids=[track_id],
                 direct_child_playlist_ids=list(reversed(children)))
    button(page, "Refresh Table").click()
    select(page, "Inspect Wide Palette")
    launch = page.locator("#view-saved-resolved")
    legend = page.locator("#resolved-membership-legend")
    table = page.locator("#resolved-songs")
    dots = table.locator("td .membership-dot")
    song = table.locator("tbody tr")
    close = page.locator("#close-resolved")
    heights = {}
    for width, height in ADMIN_VIEWPORTS:
        page.set_viewport_size({"width": width, "height": height})
        launch.click()
        expect(legend.locator("li")).to_have_text(
            ["Direct membership (1)", *(f"{name} (1)" for name in names[:-1]), f"{names[-1]} (0)"],
        )
        heights[width] = legend.evaluate("(el) => el.clientHeight")
        assert legend.evaluate("(el) => el.scrollWidth === el.clientWidth")
        assert table.evaluate("(el) => el.clientHeight > 80")
        capacity = 7 if width == 600 else 8
        widths = membership_column_widths(page, capacity)
        expect(dots).to_have_count(32)
        assert dots.evaluate_all("""(dots) => [...Map.groupBy(dots, dot => dot.offsetTop).values()]
            .map(line => line.length)""") == [capacity] * (32 // capacity) + ([32 % capacity] if 32 % capacity else [])
        if width == 1280:
            expect(song).to_have_accessible_description(" · ".join(["Direct membership", *names[:-1]]))
            expect(dots.first).to_have_attribute("title", "Direct membership")
            assert dots.evaluate_all("(dots) => dots.map(dot => dot.title)") == ["Direct membership", *names[:-1]]
            assert dots.evaluate_all("""(dots) => {
                const color = dot => dot.style.getPropertyValue('--membership-color');
                return color(dots[1]) === color(dots[16]);
            }""")
            row_height = song.bounding_box()["height"]
            song.press("i")
            expect(song).to_be_focused()
            expect(song).not_to_have_attribute("aria-keyshortcuts", "I")
            assert song.bounding_box()["height"] == row_height
            assert song.locator(".membership-description").evaluate("(el) => el.offsetHeight === 1")
            assert membership_column_widths(page, capacity) == widths
        if width == 640:
            assert legend.evaluate("(el) => el.scrollHeight > el.clientHeight")
            legend.hover()
            bottom = legend.evaluate("(el) => el.scrollHeight - el.clientHeight - 1")
            wheel_to_offset(page, "#resolved-membership-legend", 1000, bottom, max_events=20)
            expect(legend.locator("li").last).to_be_in_viewport()
            expect(page.locator("#clear-resolved-filters")).to_be_in_viewport()
        expect(close).to_be_in_viewport()
        close.click()
    assert 120 < heights[1280] <= 165, heights
    assert 0 < heights[2560] <= heights[1920] <= 165, heights
    assert heights[640] < heights[600] < heights[1280], heights
    page.set_viewport_size({"width": 1280, "height": 800})
    print("PASS fixed membership widths, eight-dot desktop wrapping, accessible descriptions without row expansion, and responsive legend growth")


def check_management_scrolling(page: Page, url: str) -> None:
    endpoint = urljoin(url, PLAYLISTS)
    expected = len(read_state(page, endpoint)["playlists"])
    expect_playlist_count(page, expected)
    heading = page.locator("#playlist-heading")
    listing = page.locator("#listing")
    table_heading = listing.locator("thead")
    refresh = button(page, "Refresh Table")
    page.route(endpoint, lambda route: route.abort(), times=1)
    refresh.click()
    status = page.locator("#listing-status")
    expect(status).to_contain_text("Showing the last loaded listing.")
    expect_playlist_count(page, expected)
    for width, height in ADMIN_VIEWPORTS:
        page.set_viewport_size({"width": width, "height": height})
        listing.evaluate("(el) => { el.scrollTop = 0; }")
        assert listing.evaluate("(el) => el.scrollHeight > el.clientHeight")
        stationary = [element.bounding_box()["y"] for element in (heading, refresh, status, table_heading)]
        listing.hover(position={"x": 40, "y": 110})
        wheel_to_offset(page, "#listing", 420, 201, max_events=3)
        assert [element.bounding_box()["y"] for element in (heading, refresh, status, table_heading)] == stationary
        assert page.evaluate("scrollY") == 0
    refresh.click()
    expect(status).to_be_hidden()
    expect_playlist_count(page, expected)
    select(page, "Inspect Wide Palette")
    listing.evaluate("(el) => { el.scrollTop = 200; }")
    offset = listing.evaluate("(el) => el.scrollTop")
    assert offset > 0
    page.locator("#view-saved-resolved").click()
    close = page.locator("#close-resolved")
    close.hover()
    page.mouse.wheel(0, 420)
    page.wait_for_timeout(200)  # Let Firefox deliver any asynchronous wheel scroll.
    close.click()
    assert listing.evaluate("(el) => el.scrollTop") == offset
    listing.hover(position={"x": 40, "y": 110})
    page.mouse.wheel(0, -420)
    page.wait_for_function("(offset) => document.getElementById('listing').scrollTop < offset", arg=offset)
    print("PASS management count and independent scrolling with stationary controls, messages, and headings")


def check_resolved_scroll_isolation(page: Page) -> None:
    viewer = page.locator("#resolved-dialog")
    close = page.locator("#close-resolved")
    table = page.locator("#resolved-songs")
    legend = page.locator("#resolved-membership-legend")
    help_toggle = page.locator("#resolved-search-help summary")
    help_panel = page.locator("#resolved-search-help .search-help-content")

    def positions() -> list:
        return page.evaluate("""() => [scrollX, scrollY, ...['listing', 'source-songs', 'direct-songs']
            .map(id => {const el = document.getElementById(id); return [el.scrollLeft, el.scrollTop];})]""")

    for editor in (False, True):
        # Management falls back to document scrolling below 420 px.
        page.set_viewport_size({"width": 640, "height": 480 if editor else 400})
        if editor:
            open_editor(page, "Inspect Wide Palette")
            launch = page.locator("#view-draft-resolved")
        else:
            select(page, "Inspect Wide Palette")
            launch = page.locator("#view-saved-resolved")
        launch.scroll_into_view_if_needed()
        if not editor:
            page.evaluate("window.scrollTo(0, 40)")
        before = positions()
        assert before[1] > 0
        launch.click()
        expect(viewer).to_be_visible()
        expect(legend.locator("li")).to_have_count(33)
        assert positions() == before
        # Send wheel input at scroll boundaries and over the non-scrolling Close control.
        for region in (table, legend, close, help_panel):
            if region == help_panel:
                help_toggle.click()
            if region in (legend, help_panel):
                assert region.evaluate("(el) => el.scrollHeight > el.clientHeight")
            if region != close:
                region.evaluate("(el) => { el.scrollTop = el.scrollHeight; }")
            region.hover()
            page.mouse.wheel(0, 410)
        help_panel.evaluate("(el) => [...el.children].slice(1).forEach(child => child.hidden = true)")
        assert help_panel.evaluate("(el) => el.scrollHeight <= el.clientHeight + 1")
        help_panel.hover()
        page.mouse.wheel(0, 410)
        page.wait_for_timeout(200)  # Let Firefox deliver its asynchronous wheel scroll before comparing offsets.
        assert positions() == before
        help_panel.evaluate("(el) => [...el.children].slice(1).forEach(child => child.hidden = false)")
        close.click()
        assert positions() == before
        # Root scrolling resumes at the same position after the modal closes.
        page.mouse.move(5, 200)
        page.mouse.wheel(0, -400)
        page.wait_for_function("(previous) => scrollY < previous", arg=before[1])
        if editor:
            page.locator("#cancel-editor").click()
    page.set_viewport_size({"width": 1280, "height": 800})
    print("PASS viewer wheel isolation and scroll restoration from management and the editor")


def check_resolved_bulk(page: Page) -> None:
    viewer = page.locator("#resolved-dialog")
    songs = page.locator("#resolved-songs tbody tr")
    summary = page.locator("#resolved-summary")
    help_toggle = page.locator("#resolved-search-help summary")
    reference = page.get_by_role("region", name="Resolved song search reference")
    table = page.locator("#resolved-songs")
    close = viewer.get_by_role("button", name="Close", exact=True)
    select(page, "Bulk recursive root")
    samples = {}
    for width, height in ADMIN_VIEWPORTS:
        page.set_viewport_size({"width": width, "height": height})
        started = perf_counter()
        page.locator("#view-saved-resolved").click()
        expect(summary).to_have_text("0 direct songs · 2 included playlists · 4,100 unique resolved songs")
        expect(songs).to_have_count(4100)
        expect(viewer.locator("#resolved-membership-legend li")).to_have_text(
            ["Direct membership (0)", "Bulk nested left (3,000)", "Bulk nested right (4,100)"],
        )
        membership_column_widths(page, 7 if width == 600 else 8)
        samples[f"open {width}×{height}"] = (perf_counter() - started) * 1000
        expect(close).to_be_focused()
        assert page.evaluate("""() => {
          const box = id => document.getElementById(id).getBoundingClientRect();
          const dialog = box("resolved-dialog");
          const [artist, title, directory, status] = ["artist", "title", "directory", "status-filter"]
            .map(name => box("resolved-" + name));
          const aligned = artist.top === title.top && directory.top === status.top;
          const columns = innerWidth >= 1000
            ? artist.top === directory.top && artist.width > directory.width * 1.4
            : directory.top > artist.bottom && Math.abs(artist.width - directory.width) < 1;
          return dialog.width > innerWidth * .85 && dialog.height > innerHeight * .85
            && dialog.left > 0 && dialog.right < innerWidth && dialog.top > 0 && dialog.bottom < innerHeight
            && aligned && columns;
        }""")
        collapsed_height = table.evaluate("(el) => el.clientHeight")
        assert collapsed_height > 80
        controls_top = summary.bounding_box()["y"]
        table.hover(position={"x": 50, "y": 50})
        wheel_to_offset(page, "#resolved-songs", 350, 200, max_events=3)
        assert summary.bounding_box()["y"] == controls_top
        assert table.evaluate("""el => Math.abs(
          el.querySelector("thead").getBoundingClientRect().top - el.getBoundingClientRect().top
        ) <= 2""")
        songs.first.focus()
        table.evaluate("(el) => { el.scrollTop = 0; }")
        page.keyboard.press("PageDown")
        page.wait_for_function("document.getElementById('resolved-songs').scrollTop > 0")
        assert summary.bounding_box()["y"] == controls_top
        if (width, height) == (1280, 800):
            for label, selector, event, value in [
                ("Boolean", "#resolved-title", "input", '"Bulk Song" AND NOT "Bulk Song 0"'),
                ("Directory", "#resolved-directory", "change", "Bulk/Disc 1"),
                ("Status", "#resolved-status-filter", "change", "available"),
                ("Clear", "#clear-resolved-filters", "click", ""),
                ("Sort", "#resolved-songs th:nth-child(4) button", "click", ""),
                ("Select all", "#resolved-songs tbody tr", "select", ""),
                ("Help open", "#resolved-search-help summary", "click", ""),
                ("Help close", "#resolved-search-help summary", "click", ""),
            ]:
                samples[label] = measure_song_operation(page, selector, event, value)
            expect(page.locator("#resolved-counts")).to_have_text("4,100 matching · 4,100 selected")
        if width == 1280:
            page.locator("#resolved-title").fill('"Bulk Song" OR NOT "Bulk Song"')
        state = (
            page.locator("#resolved-title").input_value(),
            viewer.locator("th[aria-sort]").text_content(),
            page.locator("#resolved-counts").text_content(),
        )
        help_toggle.press("Enter")
        expect(reference).to_be_visible()
        if height == 1440:
            assert reference.evaluate("(el) => el.scrollHeight <= el.clientHeight + 1")
            assert table.evaluate("(el) => el.clientHeight") > 80
        if height == 480:
            assert reference.evaluate("(el) => el.scrollHeight > el.clientHeight")
            assert table.evaluate("(el) => el.clientHeight") <= 2
            reference.hover(position={"x": 50, "y": 25})
            page.mouse.wheel(0, 190)
            page.wait_for_function("document.querySelector('#resolved-search-help .search-help-content').scrollTop > 0")
            assert summary.bounding_box()["y"] == controls_top
            # A shorter reference fits and returns the spare height to the song grid.
            reference.evaluate("(el) => [...el.children].slice(1).forEach(child => child.hidden = true)")
            assert reference.evaluate("(el) => el.scrollHeight <= el.clientHeight + 1")
            assert table.evaluate("(el) => el.clientHeight") > 80
        expect(close).to_be_in_viewport()
        help_toggle.press("Enter")
        assert table.evaluate("(el) => el.clientHeight") == collapsed_height
        assert state == (
            page.locator("#resolved-title").input_value(),
            viewer.locator("th[aria-sort]").text_content(),
            page.locator("#resolved-counts").text_content(),
        )
        started = perf_counter()
        close.click()
        expect(viewer).to_be_hidden()
        samples[f"close {width}×{height}"] = (perf_counter() - started) * 1000
        expect(row(page, "Bulk recursive root")).to_have_attribute("aria-selected", "true")
        if width == 1280:
            launch = page.locator("#view-saved-resolved")
            launch.press("Enter")
            expect(summary).to_be_visible()
            page.keyboard.press("Escape")
            expect(launch).to_be_focused()
            assert launch.evaluate("(el) => el.matches(':focus-visible')")

    page.set_viewport_size({"width": 1280, "height": 800})
    open_editor(page, "Bulk source fixture", timeout=15000)
    expect(page.locator("#source-songs tbody tr")).to_have_count(4100)
    for selector in ("#source-songs", "#direct-songs"):
        grid = page.locator(selector)
        expect(grid.locator("tbody tr")).to_have_count(4100)
        grid.locator("tbody tr").nth(12).click()
        assert grid.evaluate("(el) => { el.scrollTop = 600; return el.scrollTop; }") == 600
    before = editor_inspection_state(page)
    page.locator("#view-draft-resolved").click()
    expect(songs).to_have_count(4100)
    assert page.locator("#resolved-songs").evaluate("(el) => el.scrollTop") == 0
    expect(page.locator("#resolved-counts")).to_have_text("4,100 matching · 0 selected")
    page.keyboard.press("Escape")
    expect(page.locator("#view-draft-resolved")).to_be_focused()
    assert editor_inspection_state(page) == before
    page.locator("#cancel-editor").click()
    timings = ", ".join(f"{label} {value[0]:.0f}/{value[1]:.0f}" if isinstance(value, list)
                        else f"{label} {value:.0f}" for label, value in samples.items())
    print(f"PASS 4,100-song resolved viewer Firefox, five viewports. Wall or sync/two-frame ms: {timings}", flush=True)


def run(browser: Browser, url: str, database: Path) -> None:
    page = browser.new_page(viewport={"width": 1280, "height": 800})
    sockets, errors, catalog_requests = [], [], []
    page.on("websocket", lambda socket: sockets.append(socket))
    page.on("pageerror", lambda error: errors.append(error))
    page.on("request", lambda request: catalog_requests.append(request.url)
            if "/api/admin/catalog" in request.url else None)
    ids, extra_track = check_listing(page, url, database)
    button(page, "Music Player Listeners").click()
    listeners = page.locator("#listeners")
    listeners.get_by_label("Google email").fill("fixture@gmail.com")
    listeners.get_by_label("Display name").fill("Fixture")
    page.once("dialog", lambda prompt: prompt.accept())
    listeners.get_by_role("button", name="Add listener").click()
    expect(listeners.locator("li")).to_contain_text("Awaiting sign-in")
    listeners.get_by_label("Display name for fixture").fill("Updated")
    listeners.get_by_role("button", name="Save name").click()
    expect(listeners.get_by_role("status")).to_have_text("Display name saved.")
    for action, result in (("Disable","Disabled"), ("Enable","Awaiting sign-in")):
        page.once("dialog", lambda prompt: prompt.accept())
        listeners.get_by_role("button", name=action, exact=True).click()
        expect(listeners.locator("li")).to_contain_text(result)
    page.once("dialog", lambda prompt: prompt.accept())
    listeners.get_by_role("button", name="Revoke sessions").click()
    expect(listeners.get_by_role("status")).to_have_text("Sessions revoked.")
    listeners.get_by_role("button", name="Close").click()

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
    assert not catalog_requests
    check_creation(page, url)
    check_composition(page, url, ids)
    check_membership_history(page, url)
    check_editor_recovery(page, url)
    check_editor_validation(page, url, database, ids)
    check_editor_layout(page, url, database)
    check_composite_deletion(page, url, ids, extra_track)
    controls.click()
    parent_choice = choices.filter(has=game.get_by_text("Direct parent", exact=True))
    expect(parent_choice.locator("small")).to_have_text("1 song")
    expect(composite_choice).to_have_count(0)
    empty_choice = choices.filter(has=game.get_by_text("New Composition", exact=True))
    expect(empty_choice.locator("small")).to_have_text("1 song")
    button(game, "Back to Lobby").click()
    check_deletion_failures(page, url, database, ids)
    check_long_impact(page, url)
    check_source_songs(page, url, database)
    check_destination_songs(page, url)
    check_source_playlists(page, url, database)
    check_integrated_composition(page, game, url)
    # Measure each bulk workflow in a fresh context with un-intercepted traffic.
    for check_bulk in (lambda bulk_page: check_source_bulk(bulk_page, url, database),
                       lambda bulk_page: check_destination_bulk(bulk_page, url)):
        with browser.new_page(viewport={"width": 1280, "height": 800}) as bulk_page:
            bulk_page.on("websocket", lambda socket: sockets.append(socket))
            bulk_page.on("pageerror", lambda error: errors.append(error))
            open_admin(bulk_page, url)
            check_bulk(bulk_page)
            assert bulk_page.evaluate("localStorage.length + sessionStorage.length") == 0
    with browser.new_page(viewport={"width": 1280, "height": 800}) as viewer_page:
        viewer_page.on("websocket", lambda socket: sockets.append(socket))
        viewer_page.on("pageerror", lambda error: errors.append(error))
        open_admin(viewer_page, url)
        check_resolved_bulk(viewer_page)
        open_admin(viewer_page, url)
        check_resolved_viewer(viewer_page, url, database)
        check_resolved_membership_overflow(viewer_page, url)
        check_management_scrolling(viewer_page, url)
        check_resolved_scroll_isolation(viewer_page)
    expect(game.locator("#lobby-view")).to_be_visible()
    expect(game.locator("#connection-label")).to_have_text("Connected")
    assert not sockets and not errors and catalog_requests
    assert page.evaluate("localStorage.length + sessionStorage.length") == 0
    print("PASS live FastAPI/Firefox administrative listing, editor, conditional saves, deletion, and recovery")
    check_admin_preview(browser, url, database, game, editor_inspection_state)
    game.close()
    page.close()


def main() -> None:
    with TemporaryDirectory(prefix="wst-admin-browser-") as folder:
        root = Path(folder)
        (root / "music").mkdir()
        subprocess.run(
            [str(APP_PYTHON), "-m", "who_sings_that.database.initialize",
             str(root / "catalog.sqlite3")],
            cwd=ROOT, check=True,
        )
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            port = listener.getsockname()[1]
        with server(root, port) as url, sync_playwright() as playwright:
            browser = launch_firefox(playwright.firefox)
            try:
                run(browser, url, root / "catalog.sqlite3")
            finally:
                browser.close()


if __name__ == "__main__":
    main()
