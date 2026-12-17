"""Exercise the Increment 8 workflows in Firefox with the physical acceptance seed."""

import re
import socket
from pathlib import Path
from subprocess import run
from tempfile import TemporaryDirectory

from firefox_runner import launch_firefox
from playwright.sync_api import Page, expect, sync_playwright
from run_live_lifecycle import APP_PYTHON, ROOT, server

MUTATIONS = "**/api/admin/catalog-mutations"


def check_focus_cycle(page, first, last):
    last.focus()
    page.keyboard.press("Tab")
    expect(first).to_be_focused()
    page.keyboard.press("Shift+Tab")
    expect(last).to_be_focused()


def check_song_details_focus(page):
    details = page.get_by_role("dialog", name="Song Details")
    close = details.get_by_role("button", name="Close")
    expect(close).to_be_focused()
    path = details.get_by_role("button", name="Copy relative path")
    expect(path).to_be_enabled()
    check_focus_cycle(page, path, close)
    page.keyboard.press("Tab")
    page.keyboard.press("Tab")
    expect(details.get_by_role("button", name="Copy fingerprint")).to_be_focused()


def exercise(page: Page, url: str) -> None:
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(f"{url}admin")
    catalog = page.get_by_role("link", name="Catalog Songs")
    problems = page.get_by_role("link", name="Catalog Problems")
    playlists = page.get_by_role("link", name="Playlists", exact=True)
    catalog_rows = page.locator("#catalog-songs tbody tr")
    apply = page.locator("#apply-catalog-mutation")
    cancel = page.locator("#cancel-catalog-mutation")
    catalog_feedback = page.locator("#catalog-mutation-notice")
    problem_feedback = page.locator("#problems-mutation-notice")
    problem_rows = page.locator("#problems-table tbody tr")
    player = None

    # Dirty drafts survive navigation and block mutation entry from both workspaces.
    page.get_by_role("button", name="New Playlist", exact=True).click()
    page.locator("#playlist-name").fill("Unsaved draft")
    catalog.click()
    catalog_rows.filter(has_text="Beacon").click()
    page.get_by_role("button", name="Delete Songs…", exact=True).click()
    expect(catalog_feedback).to_contain_text(
        "WARNING: You have unsaved playlist changes."
    )
    problems.click()
    problem_rows.filter(has_text="Ambiguous relocation").click()
    page.get_by_role("button", name="Resolve Relocation", exact=True).click()
    expect(problem_feedback).to_contain_text(
        "WARNING: You have unsaved playlist changes."
    )
    playlists.click()
    expect(page.locator("#playlist-name")).to_have_value("Unsaved draft")
    page.locator("#cancel-editor").click()
    page.get_by_role("button", name=re.compile("Discard")).click()
    page.get_by_role("row", name=re.compile("Delete Set")).click()
    page.get_by_role("button", name="Edit", exact=True).click()
    expect(page.locator("#direct-songs")).to_contain_text("Beacon")

    catalog.click()
    page.locator("#catalog-artist").fill("Harbor")
    catalog_rows.filter(has_text="Beacon").click()
    song_details = page.locator("#catalog-details")
    detail_requests = []
    page.route(
        "**/api/admin/catalog/*/details",
        lambda route: detail_requests.append(route),
        times=1,
    )
    with page.expect_request("**/api/admin/catalog/*/details"):
        song_details.click()
    details = page.get_by_role("dialog", name="Song Details")
    close = details.get_by_role("button", name="Close")
    expect(details.locator("#song-details-content")).to_be_hidden()
    check_focus_cycle(page, close, close)
    detail_requests[0].continue_()
    check_song_details_focus(page)
    page.keyboard.press("Escape")
    expect(song_details).to_be_focused()
    catalog_rows.filter(has_text="Fog").click(modifiers=["Control"])
    page.locator("#catalog-delete-songs").click()
    dialog = page.get_by_role("dialog", name="Delete Catalog Records")
    expect(dialog).to_contain_text("2 songs selected")
    expect(dialog.get_by_role("region", name="Affected Songs")).to_contain_text(
        "Beacon"
    )
    expect(dialog.get_by_role("region", name="Affected Playlists")).to_contain_text(
        "Delete Encore"
    )
    expect(dialog.get_by_role("region", name="Affected Playlists")).to_contain_text(
        "2 selected songs"
    )
    expect(dialog.locator(".admin-message[data-severity=warning]")).to_contain_text(
        "Physical MP3 files will not be deleted"
    )
    expect(cancel).to_be_focused()
    expect(apply).to_have_class("danger")
    affected_songs = dialog.get_by_role("region", name="Affected Songs")
    check_focus_cycle(page, affected_songs, apply)
    page.keyboard.press("Tab")
    page.keyboard.press("Tab")
    expect(dialog.get_by_role("region", name="Affected Playlists")).to_be_focused()

    # A shorter dialog makes the body itself a native Firefox scroll stop.
    page.set_viewport_size({"width": 1280, "height": 340})
    body = dialog.locator("#catalog-mutation-body")
    assert body.evaluate("(node) => node.scrollHeight > node.clientHeight")
    check_focus_cycle(page, body, apply)
    page.set_viewport_size({"width": 1280, "height": 850})

    # Hold an execution request long enough to exercise keyboard and button guards.
    pending = []
    page.route(MUTATIONS, lambda route: pending.append(route), times=1)
    with page.expect_request(MUTATIONS):
        apply.click()
    expect(apply).to_have_text("Deleting…")
    expect(apply).to_be_disabled()
    expect(cancel).to_be_disabled()
    page.keyboard.press("Tab")
    expect(dialog).to_be_focused()
    page.keyboard.press("Shift+Tab")
    expect(dialog).to_be_focused()
    page.keyboard.press("Escape")
    expect(dialog).to_be_visible()
    assert len(pending) == 1
    pending[0].fulfill(
        status=500,
        json={"detail": {"code": "internal_error", "message": "Injected failure."}},
    )
    expect(dialog.locator("#catalog-mutation-status")).to_contain_text(
        "ERROR: Injected failure."
    )
    expect(apply).to_be_enabled()
    check_focus_cycle(page, affected_songs, apply)
    apply.click()
    expect(dialog).to_be_hidden()
    expect(catalog_feedback).to_contain_text(
        "Deleted 2 catalog records and removed 3 playlist memberships."
    )
    expect(page.locator("#catalog-artist")).to_have_value("Harbor")
    expect(catalog_rows.filter(has_text=re.compile("Beacon|Fog"))).to_have_count(0)
    expect(page.locator("#catalog-counts")).to_contain_text("0 selected")

    playlists.click()
    expect(page.locator("#playlist-name")).to_have_value("Delete Set")
    expect(page.locator("#direct-songs")).to_contain_text("Reference")
    expect(page.locator("#direct-songs")).not_to_contain_text("Beacon")
    page.locator("#cancel-editor").click()
    catalog.click()

    def replacement(original: str, target: str):
        page.locator("#catalog-artist").clear()
        catalog_rows.filter(has_text=original).click()
        page.locator("#catalog-replace-song").click()
        selector = page.get_by_role("dialog", name="Select Replacement Song")
        expect(selector).to_contain_text(original)
        expect(selector.get_by_label("Title")).to_have_value("")
        next_button = selector.get_by_role("button", name="Continue")
        expect(next_button).to_be_disabled()
        artist = selector.get_by_label("Artist")
        expect(artist).to_be_focused()
        copy_path = selector.get_by_role("button", name="Copy relative path")
        check_focus_cycle(
            page, copy_path, selector.get_by_role("button", name="Cancel")
        )
        page.keyboard.press("Tab")
        expect(copy_path).to_be_focused()
        page.keyboard.press("Tab")
        expect(artist).to_be_focused()
        page.keyboard.press("Tab")
        expect(selector.get_by_label("Title")).to_be_focused()
        selector.get_by_label("Title").fill(f'"{target}" AND NOT Demo')
        item = selector.get_by_role("row").filter(has_text=target)
        item.click()
        expect(item).to_have_attribute("aria-selected", "true")
        expect(next_button).to_be_enabled()
        check_focus_cycle(page, copy_path, next_button)
        song_details = selector.get_by_role("button", name="Song Details")
        song_details.click()
        details = page.get_by_role("dialog", name="Song Details")
        expect(details).to_contain_text(target)
        check_song_details_focus(page)
        page.keyboard.press("Escape")
        expect(details).to_be_hidden()
        expect(selector).to_be_visible()
        expect(song_details).to_be_focused()
        check_focus_cycle(page, copy_path, next_button)
        return selector

    selector = replacement("City Lights Studio", "City Lights Live")
    expect(selector.get_by_label("Artist")).to_have_value('"Elan AND Co"')
    with page.expect_popup() as popup:
        selector.get_by_role("button", name="Preview Song").click()
    player = popup.value
    expect(player.locator("#preview-title")).to_have_text("City Lights Live")
    player.wait_for_function("document.querySelector('audio')?.readyState >= 1")
    player.evaluate("window.firstPreview = document.querySelector('audio')")
    selector.get_by_role("button", name="Continue").click()
    dialog = page.get_by_role("dialog", name="Replace Song in All Playlists")
    checkbox = dialog.get_by_role(
        "checkbox", name="Delete original song from catalog after replacement"
    )
    expect(checkbox).not_to_be_checked()
    expect(dialog).to_contain_text("Replacement already belongs")
    expect(dialog).to_contain_text("Transfer original membership")
    expect(apply).to_have_text("Replace Song")
    apply.click()
    expect(catalog_feedback).to_contain_text("Replaced song in 2 playlists.")
    expect(catalog_rows.filter(has_text="City Lights Studio")).to_have_count(1)
    assert player.evaluate("firstPreview === document.querySelector('audio')")

    selector = replacement("Riverside Demo", "Riverside Master")
    selector.get_by_role("button", name="Continue").click()
    expect(checkbox).not_to_be_checked()
    checkbox.check()
    expect(dialog.locator(".admin-message[data-severity=warning]")).to_contain_text(
        "The original catalog record will be deleted"
    )
    expect(apply).to_have_class("danger")
    expect(apply).to_have_text("Replace and Delete")
    page.route(
        MUTATIONS,
        lambda route: route.fulfill(
            status=409,
            json={
                "detail": {
                    "code": "catalog_confirmation_stale",
                    "message": "The affected playlist memberships have changed.",
                }
            },
        ),
        times=1,
    )
    apply.click()
    expect(dialog.locator("#catalog-mutation-status")).to_contain_text(
        "Cancel and review the operation again."
    )
    expect(apply).to_be_disabled()
    expect(cancel).to_be_focused()
    cancel.click()
    selector = replacement("Riverside Demo", "Riverside Master")
    selector.get_by_role("button", name="Continue").click()
    expect(checkbox).not_to_be_checked()
    checkbox.check()
    apply.click()
    expect(catalog_feedback).to_contain_text(
        "Replaced song in 2 playlists and deleted the original catalog record."
    )
    expect(catalog_rows.filter(has_text="Riverside Demo")).to_have_count(0)

    problems.click()
    filter_control = page.locator("#problems-filter")
    filter_control.select_option("ambiguous_relocation")
    problem_rows.filter(has_text="Paper Moon").click()
    page.get_by_role("button", name="Resolve Relocation", exact=True).click()
    dialog = page.get_by_role("dialog", name="Resolve Relocation")
    expect(dialog.locator("label.mutation-choice")).to_have_text(
        [
            "Relocation/Candidate 2/Mira - Paper Moon.mp3",
            "Relocation/Candidate 10/Mira - Paper Moon.mp3",
        ]
    )
    expect(apply).to_be_disabled()
    expect(dialog.get_by_role("button", name="Preview Song")).to_be_disabled()
    candidate = dialog.get_by_role(
        "radio", name="Relocation/Candidate 2/Mira - Paper Moon.mp3"
    )
    candidate.focus()
    page.keyboard.press("Space")
    expect(candidate).to_be_checked()
    dialog.get_by_role("button", name="Preview Song").click()
    expect(player.locator("#preview-title")).to_have_text("Paper Moon")
    player.wait_for_function("document.querySelector('audio')?.readyState >= 1")
    assert "Candidate+2" in player.locator("audio").get_attribute("src")
    player.evaluate("window.relocationPreview = document.querySelector('audio')")
    with page.expect_request(
        lambda request: (
            request.url.endswith("/api/admin/catalog-mutations")
            and request.method == "POST"
        )
    ) as submitted:
        apply.click()
    assert (
        submitted.value.post_data_json["candidate_path"]
        == "Relocation/Candidate 2/Mira - Paper Moon.mp3"
    )
    expect(problem_feedback).to_contain_text("Relocation resolved.")
    expect(filter_control).to_have_value("ambiguous_relocation")
    expect(problem_rows).to_have_count(0)
    assert player.evaluate("relocationPreview === document.querySelector('audio')")
    filter_control.select_option("duplicate_recording")
    problem_rows.filter(has_text="Paper Moon").click()
    expect(page.locator("#problem-details-content")).to_contain_text("Candidate 10")

    filter_control.select_option("fingerprint_conflict")
    catalog_url = f"{url}api/admin/catalog"
    before = {
        track["relative_path"]: str(track["track_id"])
        for track in page.request.get(catalog_url).json()["tracks"]
    }
    problem_rows.first.click()
    page.get_by_role("button", name="Resolve Conflict", exact=True).click()
    dialog = page.get_by_role("dialog", name="Resolve Conflict")
    expect(dialog.get_by_role("heading", name="#1 — Iris / North Star")).to_be_visible()
    expect(dialog.get_by_role("heading", name="#2 — Owen / South Star")).to_be_visible()
    expect(dialog).to_contain_text("Current Physical File")
    expect(dialog).to_contain_text("Observed Fingerprint")
    expect(apply).to_be_disabled()
    for index, path in enumerate(("Owner.mp3", "Claimant.mp3")):
        dialog.get_by_role("button", name="Preview Song").nth(index).click()
        expect(player.locator("audio")).to_have_attribute("src", re.compile(path))
        player.wait_for_function("document.querySelector('audio')?.readyState >= 1")
    dialog.get_by_role("radio", name="Retain record #2").check()
    expect(dialog.get_by_role("heading", name="Resolution Summary")).to_be_visible()
    expect(dialog).to_contain_text("Consolidate both memberships into one")
    expect(apply).to_have_class("danger")
    apply.click()
    expect(problem_feedback).to_contain_text("Fingerprint conflict resolved.")
    expect(problem_rows).to_have_count(0)
    after = {
        track["relative_path"]: str(track["track_id"])
        for track in page.request.get(catalog_url).json()["tracks"]
    }
    assert after["Conflict/Claimant.mp3"] == before["Conflict/Claimant.mp3"]
    assert "Conflict/Owner.mp3" not in after
    filter_control.select_option("duplicate_recording")
    expect(problem_rows).to_have_count(2)

    playlists.click()
    expect(page.get_by_role("row", name=re.compile("City Overlap"))).to_contain_text(
        "1"
    )
    assert not player.is_closed()
    assert not errors, errors


def main() -> None:
    with TemporaryDirectory(prefix="wst-catalog-mutations-browser-") as directory:
        root = Path(directory)
        run(
            [
                str(APP_PYTHON),
                "-m",
                "tools.prepare_catalog_mutations_acceptance",
                directory,
            ],
            cwd=ROOT,
            check=True,
        )
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            port = listener.getsockname()[1]
        with server(root, port) as url, sync_playwright() as playwright:
            browser = launch_firefox(playwright.firefox)
            try:
                exercise(browser.new_page(viewport={"width": 1280, "height": 850}), url)
            finally:
                browser.close()
    print("Firefox catalog mutation regression passed.")


if __name__ == "__main__":
    main()
