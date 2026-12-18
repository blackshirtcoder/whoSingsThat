"""Run the portable playlist workflow against isolated SQLite and Firefox."""

import json
import socket
from argparse import ArgumentParser
from pathlib import Path
from subprocess import run
from tempfile import TemporaryDirectory

from firefox_runner import launch_firefox
from playwright.sync_api import Page, expect, sync_playwright
from run_live_lifecycle import APP_PYTHON, ROOT, server

REVIEW = "**/api/admin/playlists/import-review"
COMMIT = "**/api/admin/playlists/import"


def assert_numeric_columns(table, headings):
    for name in headings:
        header = table.get_by_role("columnheader", name=name, exact=True)
        expect(header).to_have_css("text-align", "right")
        column = header.evaluate("(element) => element.cellIndex + 1")
        cells = table.locator(f"tbody td:nth-child({column})")
        assert cells.count() > 0
        for value in cells.all():
            expect(value).to_have_css("text-align", "right")


def exercise(page: Page, url: str, fixture: Path) -> None:
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.add_init_script("""
      Object.defineProperty(navigator, "clipboard", {
        value: {writeText: () => Promise.reject(new Error("Exercise HTTP clipboard fallback"))},
      });
      document.execCommand = (action) => {
        if (action !== "copy") throw Error(action);
        window.copiedIssueList = window.getSelection().toString();
        return true;
      };
    """)
    page.goto(f"{url}admin")
    rows = page.locator("#playlist-rows tr")
    review = page.get_by_role("dialog", name="Review Playlist Import")
    results = page.get_by_role("dialog", name="Playlist Import Results")
    issues = page.locator("#portable-issues")
    confirm = page.locator("#portable-confirm")
    notice = page.locator("#portable-review-notice")
    matches = page.locator("#portable-match-dialog")
    conflicts = page.locator("#portable-conflict-dialog")

    def upload(name, *, through_chooser=False):
        if through_chooser:
            with page.expect_file_chooser() as chooser:
                page.locator("#import-playlists").click()
            chooser.value.set_files(fixture / name)
        else:
            page.locator("#portable-file").set_input_files(fixture / name)

    def finish():
        expect(confirm).to_be_enabled()
        confirm.click()
        expect(results).to_be_visible()
        expect(results).to_contain_text("SUCCESS")
        expect(page.locator("#portable-review-progress")).to_be_hidden()

    def close_results():
        page.locator("#portable-close-results").click()
        expect(results).to_be_hidden()
        expect(page.locator("#import-playlists")).to_be_focused()

    left = rows.filter(has_text="Élan Export 2")
    right = rows.filter(has_text="Export Branch 10")
    left.click()
    with page.expect_download() as first:
        page.locator("#export-selected-playlists").click()
    assert first.value.suggested_filename == "WST-Élan Export 2.json"
    one = json.loads(first.value.path().read_text())
    assert {entry["name"] for entry in one["playlists"]} == {
        "Élan Export 2",
        "Export Middle",
        "Export Shared",
    }
    expect(page.locator("#portable-notice")).to_contain_text(
        "1 distinct song membership"
    )
    right.click(modifiers=["Control"])
    expect(rows.locator("xpath=self::tr[@aria-selected='true']")).to_have_count(2)
    expect(page.locator("#edit-playlist")).to_be_disabled()
    with page.expect_download() as selected:
        page.locator("#export-selected-playlists").click()
    assert selected.value.suggested_filename == "WST-Selected-Playlists.json"
    assert len(json.loads(selected.value.path().read_text())["playlists"]) == 4

    page.locator("#new-playlist").click()
    page.locator("#playlist-name").fill("Unsaved portable draft")
    page.locator("#editor-portable").click()
    page.locator("#import-playlists").click()
    expect(page.locator("#portable-notice")).to_contain_text(
        "You have unsaved playlist changes"
    )
    held_exports = []
    page.route(
        "**/api/admin/playlists/export-all",
        lambda route: held_exports.append(route),
        times=1,
    )
    with page.expect_request("**/api/admin/playlists/export-all"):
        page.locator("#export-all-playlists").click()
    expect(page.locator("#portable-progress")).to_contain_text("Exporting Playlists")
    expect(page.locator("#export-all-playlists")).to_be_disabled()
    with page.expect_download() as full:
        held_exports[0].continue_()
    assert full.value.suggested_filename == "WST-All-Playlists.json"
    assert "Unsaved portable draft" not in full.value.path().read_text()
    expect(page.locator("#portable-progress")).to_be_hidden()
    page.keyboard.press("Escape")
    page.locator("#cancel-editor").click()
    page.locator("#discard-draft").click()

    # A completed import refreshes the active order and resets selection and scroll.
    viewport = page.viewport_size
    page.set_viewport_size({"width": 1280, "height": 420})
    listing = page.locator("#listing")
    order = listing.get_by_role("columnheader", name="Direct songs")
    order.get_by_role("button").click(click_count=2)
    expect(order).to_have_attribute("aria-sort", "descending")
    left.click()
    listing.evaluate("(el) => el.scrollTop = el.scrollHeight")
    assert listing.evaluate("(el) => el.scrollTop") > 0

    held_review = []
    page.route(REVIEW, lambda route: held_review.append(route), times=1)
    with page.expect_request(REVIEW):
        upload("clean.json", through_chooser=True)
    expect(page.locator("#portable-progress")).to_contain_text("Analyzing Import")
    expect(page.locator("#import-playlists")).to_be_disabled()
    held_review[0].continue_()
    expect(review).to_be_visible()
    expect(review).to_contain_text("2 automatically matched direct memberships")
    definitions = review.locator("#portable-definitions")
    assert_numeric_columns(
        definitions,
        [
            "Direct song references",
            "Direct songs after import",
            "Direct children after import",
        ],
    )
    expect(confirm).not_to_have_class("danger")
    held_commit = []
    page.route(COMMIT, lambda route: held_commit.append(route), times=1)
    with page.expect_request(COMMIT):
        confirm.click()
    expect(review.locator("progress")).to_be_visible()
    expect(confirm).to_be_disabled()
    expect(page.locator("#portable-cancel")).to_be_disabled()
    page.keyboard.press("Escape")
    expect(review).to_be_visible()
    held_commit[0].fulfill(
        status=503, json={"detail": {"message": "Temporary test failure."}}
    )
    expect(notice).to_contain_text("ERROR: Temporary test failure")
    expect(review.locator("progress")).to_be_hidden()
    finish()
    close_results()
    expect(rows.filter(has_text="Clean Mix")).to_be_visible()
    expect(rows.locator("xpath=self::tr[@aria-selected='true']")).to_have_count(0)
    expect(order).to_have_attribute("aria-sort", "descending")
    expect(rows.locator("td:nth-child(3)")).to_have_text(["3", *["1"] * 7, *["0"] * 7])
    expect(rows.locator("th").nth(1)).to_have_text("Clean Branch")
    expect(rows.locator("th").nth(2)).to_have_text("Clean Leaf")
    assert listing.evaluate("(el) => el.scrollTop") == 0
    page.set_viewport_size(viewport)

    upload("missing.json")
    expect(review).to_contain_text("2 missing and 0 unresolved")
    expect(review).to_contain_text(
        "1 unique missing song pair · 0 unique unresolved song pairs"
    )
    page.locator("#portable-missing").click()
    expect(issues).to_contain_text("1 unique missing artist/title pair.")
    expect(issues).to_contain_text("Missing One, Missing Two")
    page.locator("#portable-copy").click()
    expect(issues).to_contain_text("List copied")
    assert "Absent Artist\tLost Signal\tMissing One, Missing Two" in page.evaluate(
        "window.copiedIssueList"
    )
    page.keyboard.press("Escape")
    expect(page.locator("#portable-missing")).to_be_focused()
    finish()
    page.locator("#portable-result-missing").click()
    expect(issues).to_contain_text("were omitted")
    page.keyboard.press("Escape")
    close_results()

    upload("ambiguous.json")
    page.locator("#portable-ambiguous").click()
    expect(matches).to_contain_text("Song 1 of 2")
    expect(matches).to_contain_text("Take 10/Nova - Echo.mp3")
    expect(matches).to_contain_text("bytes")
    assert_numeric_columns(
        matches.locator("#portable-candidates"), ["Length", "File Size"]
    )
    assert_compact_columns(matches.locator("#portable-candidates"), [4, 5])
    expect(page.locator("#portable-preview")).to_be_disabled()
    candidate = matches.get_by_role("radio", name="Take 2/Nova - Echo.mp3")
    candidate.check()
    with page.expect_popup() as popup:
        page.locator("#portable-preview").click()
    player = popup.value
    expect(player.locator("#preview-title")).to_have_text("Echo")
    expect(player.locator("#preview-error")).to_be_empty()
    source = player.locator("audio").evaluate("(audio) => audio.src")
    page.bring_to_front()
    page.locator("#portable-details").click()
    details = page.get_by_role("dialog", name="Song Details")
    expect(details).to_contain_text("Take 2/Nova - Echo.mp3")
    close = details.get_by_role("button", name="Close")
    expect(close).to_be_focused()
    page.keyboard.press("Tab")
    page.wait_for_function(
        'document.activeElement.closest("#song-details-dialog")'
        ' && document.activeElement.textContent !== "Close"'
    )
    page.keyboard.press("Shift+Tab")
    expect(close).to_be_focused()
    page.keyboard.press("Escape")
    expect(page.locator("#portable-details")).to_be_focused()
    page.locator("#portable-next").click()
    expect(matches).to_contain_text("Song 2 of 2")
    matches.get_by_role("radio", name="Take 10/Nova - Horizon.mp3").check()
    expect(page.locator("#portable-preview")).to_be_disabled()
    page.locator("#portable-clear").click()
    page.locator("#portable-previous").click()
    expect(candidate).to_be_checked()
    page.locator("#portable-done-matches").click()
    expect(review).to_contain_text("2 manually resolved direct memberships")
    expect(review).to_contain_text(
        "1 unique unresolved song pair · 1 unique manually resolved song pair"
    )
    finish()
    expect(results).to_contain_text(
        "0 missing and 1 unresolved direct song membership was omitted."
    )
    page.locator("#portable-result-unresolved").click()
    expect(issues).to_contain_text("1 unique unresolved artist/title pair.")
    expect(issues).to_contain_text("Horizon")
    page.keyboard.press("Escape")
    close_results()
    assert (
        not player.is_closed()
        and player.locator("audio").evaluate("(audio) => audio.src") == source
    )

    upload("conflict-cycle.json")
    expect(confirm).to_be_disabled()
    page.locator("#portable-conflicts").click()
    page.locator("#portable-replace-all").click()
    conflicts.get_by_label("Resolution for Cycle Existing Child").select_option("keep")
    page.locator("#portable-done-conflicts").click()
    expect(notice).to_contain_text("cycle")
    expect(confirm).to_be_disabled()
    page.locator("#portable-cancel").click()

    upload("conflicts.json")
    expect(review).to_contain_text("0 missing")
    page.locator("#portable-conflicts").click()
    expect(conflicts).to_contain_text(
        "has 1 direct song and 0 direct child playlists. "
        "Imported definition has 1 direct song reference and 0 direct child playlists."
    )
    page.locator("#portable-replace-all").click()
    expect(conflicts).to_contain_text("Replacing overwrites")
    page.locator("#portable-keep-all").click()
    conflicts.get_by_label("Resolution for Conflict Replace").select_option("replace")
    conflicts.get_by_label("Resolution for Conflict Rename").select_option("rename")
    conflicts.get_by_role("textbox", name="New playlist name").fill("Rehomed Set")
    page.locator("#portable-done-conflicts").click()
    expect(confirm).to_have_class("danger")
    expect(review).to_contain_text("inherit the changed contents")
    expect(review).to_contain_text("1 playlist created under a new name")
    assert page.viewport_size is not None
    viewport = page.viewport_size
    for width in (900, 1024, 1280, 1440):
        page.set_viewport_size({**viewport, "width": width})
        split_words = review.locator("#portable-definitions thead th").evaluate_all(
            r"""(headings) => headings.flatMap((heading) => {
                const range = document.createRange();
                const walker = document.createTreeWalker(heading, NodeFilter.SHOW_TEXT);
                const broken = [];
                while (walker.nextNode()) {
                    const text = walker.currentNode;
                    for (const {0: word, index} of text.data.matchAll(/\S+/g)) {
                        range.setStart(text, index);
                        range.setEnd(text, index + word.length);
                        if (range.getClientRects().length > 1) broken.push(word);
                    }
                }
                return broken;
            })"""
        )
        assert not split_words, (width, split_words)
    page.set_viewport_size(viewport)
    finish()
    expect(results).to_contain_text("1 playlist created under a new name")
    close_results()
    expect(rows.filter(has_text="Rehomed Set")).to_be_visible()
    expect(rows.filter(has_text="Conflict Replace")).to_contain_text("New replacement")

    upload("invalid-cycle.json")
    expect(page.locator("#portable-notice")).to_contain_text(
        "ERROR: Playlist inclusion would create a cycle"
    )
    expect(review).to_be_hidden()

    upload("clean.json")
    expect(confirm).to_be_disabled()
    page.locator("#portable-cancel").click()
    upload("conflict-cycle.json")
    expect(confirm).to_be_disabled()
    # Change the relevant saved name after review so the formerly kept anchor
    # becomes new and the old token cannot authorize that different action.
    api = f"{url}api/admin/playlists"
    saved = page.request.get(api).json()["playlists"]
    child = next(
        entry["playlist"]
        for entry in saved
        if entry["playlist"]["name"] == "Cycle Existing Child"
    )
    page.locator("#portable-conflicts").click()
    conflicts.get_by_label("Resolution for Cycle Anchor").select_option("rename")
    conflicts.get_by_role("textbox", name="New playlist name").fill("Cycle Independent")
    page.locator("#portable-done-conflicts").click()
    expect(confirm).to_be_enabled()
    target = f"{api}/{child['playlist_id']}"
    state = page.request.get(target).json()
    changed = page.request.put(
        target,
        data={
            "name": "Different Child",
            "description": state["playlist"]["description"],
            "direct_track_ids": state["direct_track_ids"],
            "direct_child_playlist_ids": state["direct_child_playlist_ids"],
            "expected_fingerprint": state["fingerprint"],
        },
    )
    assert changed.ok, changed.text()
    confirm.click()
    expect(notice).to_contain_text("Reanalyze the file")
    expect(confirm).to_be_disabled()
    page.locator("#portable-reanalyze").click()
    expect(review).to_contain_text("1 new playlist without conflicts")
    expect(confirm).to_be_enabled()
    finish()
    close_results()
    expect(rows.filter(has_text="Cycle Independent")).to_be_visible()
    assert not errors, errors


def assert_compact_columns(table, columns):
    widths = table.evaluate(
        """(container, columns) => {
          const table = container.querySelector("table");
          return columns.map(column => {
            const cells = Array.from(table.rows, row => row.cells[column]);
            const required = Math.max(...cells.map(cell => {
              const style = getComputedStyle(cell);
              const walker = document.createTreeWalker(cell, NodeFilter.SHOW_TEXT);
              const range = document.createRange();
              const widths = [];
              while (walker.nextNode()) {
                range.selectNodeContents(walker.currentNode);
                const rects = Array.from(range.getClientRects());
                if (rects.length !== 1) throw Error("Unexpected wrapping: " + cell.textContent);
                widths.push(rects[0].width);
              }
              return Math.max(...widths) + parseFloat(style.paddingLeft)
                + parseFloat(style.paddingRight);
            }));
            return [cells[0].getBoundingClientRect().width, required];
          });
        }""",
        columns,
    )
    for actual, content in widths:
        assert abs(actual - content) <= 2, (actual, content)
    available, used = table.evaluate(
        "(element) => [element.clientWidth, element.scrollWidth]"
    )
    assert used <= available + 1, (available, used, widths)


def exercise_column_sizing(
    page: Page, url: str, fixture: Path, screenshots: Path | None
):
    long_name = "Road Trip Favorites From the Original Collection — Expanded Edition"
    destination = "Road Trip Favorites for Weekend Drives and Summer Get-Togethers"
    path = "Archive/2026/RemasteredConcertRecordingsFromTheOriginalTour/Nova - Echo.mp3"

    def stress_review(route):
        response = route.fetch()
        review = response.json()
        template = review["playlists"][0]
        review["playlists"] = []
        for index, action in enumerate(("new", "keep", "replace", "rename")):
            entry = dict(
                template,
                name=f"{long_name} {index + 1}",
                destination=f"{destination} {index + 1}",
                action=action,
                songs=123_456_789,
                final_songs=123_456_780,
                final_children=1_234_567,
            )
            review["playlists"].append(entry)
        review["ambiguous"][0]["candidates"][0].update(
            relative_path=path,
            duration_seconds=74_074_080,
            file_size_bytes=123_456_789_012,
        )
        route.fulfill(response=response, json=review)

    page.goto(f"{url}admin")
    page.route(REVIEW, stress_review, times=1)
    page.locator("#portable-file").set_input_files(fixture / "ambiguous.json")
    review = page.get_by_role("dialog", name="Review Playlist Import")
    definitions = review.locator("#portable-definitions")
    expect(definitions).to_contain_text(long_name)
    expect(definitions).to_contain_text(destination)
    expect(definitions).to_contain_text("123,456,789")
    rename = definitions.get_by_role("cell", name="Import Under New Name")
    expect(rename.locator("span")).to_have_text("Import Under")
    expect(rename.locator("span")).to_have_css("display", "block")
    for first, second in (
        ("Direct song", "references"),
        ("Direct songs", "after import"),
        ("Direct children", "after import"),
    ):
        heading = definitions.get_by_role("columnheader", name=f"{first} {second}")
        expect(heading.locator("span")).to_have_text(first)
        expect(heading.locator("span")).to_have_css("display", "block")
        expect(heading).to_have_css("white-space", "nowrap")

    matches = page.locator("#portable-match-dialog")
    candidates = matches.locator("#portable-candidates")
    for width in (900, 1024, 1280, 1440):
        page.set_viewport_size({"width": width, "height": 1550})
        assert_compact_columns(definitions, [2, 3, 4, 5])
        split_words = definitions.locator("tbody tr > :nth-child(-n+2)").evaluate_all(
            r"""cells => cells.flatMap(({firstChild}) => {
              const range = document.createRange();
              return Array.from(firstChild.textContent.matchAll(/\p{L}+/gu))
                .filter(({0: word, index}) => {
                  range.setStart(firstChild, index);
                  range.setEnd(firstChild, index + word.length);
                  return range.getClientRects().length > 1;
                })
                .map(([word]) => word);
            })"""
        )
        assert not split_words, (width, split_words)
        if screenshots and width in (900, 1440):
            review.screenshot(
                path=screenshots / f"playlist-definitions-stress-{width}.png"
            )
        page.locator("#portable-ambiguous").click()
        expect(candidates).to_contain_text(path)
        expect(candidates).to_contain_text("1234568:00")
        expect(candidates).to_contain_text("123,456,789,012 bytes")
        assert_compact_columns(candidates, [4, 5])
        page.keyboard.press("Escape")
        expect(matches).to_be_hidden()


def exercise_owner_layout(
    page: Page, url: str, fixture: Path, screenshots: Path | None
):
    name = "WST Carol and Jamie"

    def owner_review(route):
        # Reproduce the accepted review counts without loading the owner's JSON.
        response = route.fetch()
        review = response.json()
        review["playlists"] = [
            dict(
                review["playlists"][0],
                name=name,
                destination=name,
                action="new",
                songs=961,
                final_songs=961,
                final_children=0,
            )
        ]
        review["playlist_counts"]["new"] = 1
        review["song_counts"]["automatic"] = 961
        route.fulfill(response=response, json=review)

    page.goto(f"{url}admin")
    page.route(REVIEW, owner_review, times=1)
    page.locator("#portable-file").set_input_files(
        {
            "name": "wst-carol-and-jamie-layout-fixture.json",
            "mimeType": "application/json",
            "buffer": (fixture / "clean.json").read_bytes(),
        }
    )
    review = page.get_by_role("dialog", name="Review Playlist Import")
    definitions = review.locator("#portable-definitions")
    row = definitions.locator("tbody tr")
    expect(row.get_by_role("rowheader")).to_have_text(name)
    expect(row.get_by_role("cell")).to_have_text([name, "Create", "961", "961", "0"])
    for width in (900, 1440):
        page.set_viewport_size({"width": width, "height": 900})
        assert_compact_columns(definitions, [2, 3, 4, 5])
        if screenshots:
            review.screenshot(
                path=screenshots / f"playlist-definitions-carol-jamie-{width}.png"
            )


def main() -> None:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--screenshots", type=Path)
    screenshots = parser.parse_args().screenshots
    if screenshots:
        screenshots.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="wst-portable-firefox-") as directory:
        root = Path(directory)
        run(
            [
                str(APP_PYTHON),
                "-m",
                "tools.prepare_portable_playlists_acceptance",
                str(root),
            ],
            cwd=ROOT,
            check=True,
        )
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]
        with server(root, port) as url, sync_playwright() as playwright:
            browser = launch_firefox(playwright.firefox)
            try:
                exercise_column_sizing(browser.new_page(), url, root, screenshots)
                exercise_owner_layout(browser.new_page(), url, root, screenshots)
                exercise(browser.new_page(accept_downloads=True), url, root)
            finally:
                browser.close()
    print("Firefox portable playlist regressions passed.")


if __name__ == "__main__":
    main()
