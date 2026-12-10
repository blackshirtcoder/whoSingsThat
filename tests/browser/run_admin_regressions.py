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
    button(page, "Add Song").click()


def open_editor(page: Page, label: str) -> None:
    select(page, label)
    button(page, "Edit").click()
    expect(page.get_by_role("heading", name=f"Edit Playlist — {label}", exact=True)).to_be_visible()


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
        button(page, "Retry loading").click()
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
    expect(button(page, "Add Song")).to_be_disabled()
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

    page.get_by_label("Description").focus()
    page.keyboard.press("Tab")
    expect(source.locator("tbody tr").first).to_be_focused()
    page.keyboard.press("Space")
    expect(source.locator("tbody tr").first).to_have_attribute("aria-selected", "true")
    expect(source.locator("tbody tr").first).to_have_css("outline-color", "rgb(36, 77, 136)")
    page.keyboard.press("ArrowDown")
    expect(source.locator("tbody tr").nth(1)).to_have_attribute("aria-selected", "true")
    expect(button(page, "Add Song")).to_be_disabled()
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
    button(page, "Retry count").click()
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
    button(page, "Remove Song").click()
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
    button(page, "Refresh").click()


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
    button(page, "Refresh").click()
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
        button(page, "Remove Song").click()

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
    button(page, "Refresh").click()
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
    copy.click()
    new_name.fill("Working copy")
    submit.click()
    working_copy = row(page, "Working copy")
    expect(working_copy).to_have_attribute("aria-selected", "true")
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
    button(page, "Remove Song").click()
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
    check = button(page, "Check saved state…")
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
    button(page, "Remove Song").click()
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
    button(page, "Refresh").click()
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
    button(page, "Refresh").click()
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
        state = create_playlist_with_composition(engine, "Long editor fixture", track_ids=tracks)
    finally:
        engine.dispose()
    with sqlite_connect(database) as connection:
        connection.execute(
            "UPDATE tracks SET artist = NULL, title = NULL, duration_seconds = NULL, enabled = 0, "
            "media_status = 'missing' WHERE track_id = ?", (tracks[0],),
        )
        connection.executemany("UPDATE tracks SET duration_seconds = ? WHERE track_id = ?",
                               [(12 * 60 + 34, tracks[1]), (123 * 60 + 45, tracks[2])])
    button(page, "Refresh").click()
    open_editor(page, "Long editor fixture")
    expect(page.locator("#source-songs")).to_contain_text("Artist - Long List 00.mp3")
    expect(page.locator("#direct-songs")).to_contain_text("Disabled")
    draft_counts(page, 65, 0, 65)
    for selector in ("#source-songs", "#direct-songs"):
        table = page.locator(selector)
        expect(table.get_by_role("columnheader")).to_have_text(["Artist", "Title", "Length"])
        length = table.get_by_role("columnheader", name="Length")
        expect(length).to_have_css("white-space", "nowrap")
        expect(length).to_have_css("text-align", "right")
        expect(length).to_have_css("font-weight", "700")
        for value in ("12:34", "123:45"):
            expect(table.get_by_text(value, exact=True)).to_have_css("text-align", "right")
        expect(table.get_by_text("Stored Artist", exact=True).first).to_have_css("font-weight", "400")
        expect(table.get_by_role("rowheader", name="Stored Title", exact=True).first).to_have_css("font-weight", "400")
    for width, height in [(1280, 800), (1920, 1080), (2560, 1440), (600, 640)]:
        page.set_viewport_size({"width": width, "height": height})
        assert page.evaluate("document.documentElement.scrollWidth") == width
        for container in ("#source-songs", "#direct-songs"):
            assert page.locator(container).evaluate("(el) => el.scrollHeight > el.clientHeight")
        for label in ("Undo (0)", "Redo (0)", "Save", "Save As…", "Cancel"):
            expect(button(page, label)).to_be_in_viewport()
        expect(page.locator(".admin-header")).to_have_css("background-color", "rgb(20, 43, 89)")
        if width >= 1280:
            left, right = [panel.bounding_box() for panel in page.locator(".editor-panel").all()]
            assert left["x"] + left["width"] < right["x"] and left["y"] == right["y"]
            expect(button(page, "Add Song")).to_be_in_viewport()
            expect(button(page, "Remove Song")).to_be_in_viewport()
    page.set_viewport_size({"width": 1280, "height": 800})
    page.locator("#source-songs tbody tr").first.focus()
    page.keyboard.press("End")
    expect(page.locator("#source-songs tbody tr").last).to_be_focused()
    assert page.locator("#source-songs").evaluate("(el) => el.scrollTop > 0")
    assert page.locator("#direct-songs").evaluate("(el) => el.scrollTop === 0")
    expect(button(page, "Save")).to_be_in_viewport()
    path = urljoin(url, f"{PLAYLISTS}/{state.playlist.playlist_id}")
    write_state(page, path, description="External long saved composition")
    page.set_viewport_size({"width": 600, "height": 640})
    button(page, "Save").click()
    conflict = page.get_by_role("dialog", name="Playlist Modified", exact=True)
    expect(conflict.locator("#overwrite-current li")).to_have_count(65)
    body = conflict.locator(".dialog-body")
    assert body.evaluate("(el) => el.scrollHeight > el.clientHeight")
    body.evaluate("(el) => { el.scrollTop = el.scrollHeight; }")
    expect(conflict.locator("#overwrite-current li").last).to_be_in_viewport()
    for label in ("Cancel", "Overwrite Saved Playlist"):
        expect(conflict.get_by_role("button", name=label, exact=True)).to_be_in_viewport()
    conflict.get_by_role("button", name="Cancel", exact=True).click()
    page.locator("#cancel-editor").click()
    page.set_viewport_size({"width": 1280, "height": 800})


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
    expect(game.locator("#lobby-view")).to_be_visible()
    expect(game.locator("#connection-label")).to_have_text("Connected")
    assert not sockets and not errors and catalog_requests
    assert page.evaluate("localStorage.length + sessionStorage.length") == 0
    print("PASS live FastAPI/Firefox administrative listing, editor, conditional saves, deletion, and recovery")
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
