"""Exercise the Catalog Problems workspace in Firefox with an isolated catalog."""

import re
import socket
from pathlib import Path
from subprocess import run
from tempfile import TemporaryDirectory

from firefox_runner import launch_firefox
from playwright.sync_api import Page, expect, sync_playwright
from run_live_lifecycle import APP_PYTHON, ROOT, server

PROBLEMS = "/api/admin/catalog-problems"
MAINTENANCE = "/api/admin/maintenance"
GROUPED = re.compile(r"^[a-f0-9]{4}(?:-[a-f0-9]{4}){3}$")


def exercise(page: Page, url: str, music: Path) -> None:
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.add_init_script("""
      Object.defineProperty(navigator, "clipboard", {value: undefined});
      document.execCommand = (command) => {
        if (command !== "copy") return false;
        window.copiedProblemFact = getSelection().toString();
        return true;
      };
    """)
    page.route(
        f"**{PROBLEMS}",
        lambda route: route.fulfill(
            json={
                "last_successful_reconciliation_at": None,
                "total": 0,
                "problems": [],
            }
        ),
        times=1,
    )
    page.goto(f"{url}admin")
    problems_tab = page.get_by_role("link", name="Catalog Problems")
    playlists_tab = page.get_by_role("link", name="Playlists", exact=True)
    catalog_tab = page.get_by_role("link", name="Catalog Songs", exact=True)
    expect(playlists_tab).to_have_attribute("aria-current", "page")
    expect(page.locator(".admin-header nav a")).to_have_text(
        [
            "Playlists",
            "Catalog Songs",
            "Catalog Problems",
            "Game History",
            "Account",
        ]
    )
    problems_tab.click()
    expect(problems_tab).to_have_attribute("aria-current", "page")
    notice = page.locator("#problems-notice")
    expect(notice).to_have_text("INFO: The catalog has not yet been reconciled.")
    refresh = page.locator("#problems-refresh")
    refresh.click()
    expect(notice).to_have_text("SUCCESS: No outstanding catalog problems.")
    expect(page.locator("#problems-timestamp")).not_to_contain_text("None")

    problem_filter = page.get_by_label("Problem Type", exact=True)
    problem_filter.select_option("missing_recording")
    catalog_tab.click()
    page.get_by_role("button", name="Reconcile Catalog", exact=True).click()
    results = page.get_by_role("dialog", name="Reconciliation Results")
    expect(results).to_be_visible(timeout=12000)
    results.get_by_role("button", name="View Problems").click()
    expect(results).to_be_hidden()
    expect(problem_filter).to_have_value("")
    expect(page.locator("#problems-counts")).to_have_text(
        "10 catalog problems · 10 matching"
    )
    empty = page.locator("#problem-details-status")
    expect(empty).to_have_text("Select a catalog problem to view its details.")

    table = page.locator("#problems-table")
    rows = table.locator("tbody tr")
    details = page.locator("#problem-details-content")
    selected = rows.and_(page.locator('[aria-selected="true"]'))
    label = rows.get_by_role("cell", name="Ambiguous relocation", exact=True)
    expect(label).to_be_visible()
    assert label.evaluate("""cell => {
      const text = document.createRange();
      text.selectNodeContents(cell);
      return text.getClientRects().length === 1 &&
        cell.parentElement.cells[1].offsetWidth > cell.offsetWidth &&
        cell.offsetWidth > cell.parentElement.cells[2].offsetWidth;
    }""")
    assert table.get_by_role("button", name="Problem Type").evaluate(
        "button => button.scrollWidth <= button.clientWidth"
    )
    conflicts = rows.filter(has_text="Fingerprint conflict")
    expect(conflicts.filter(has_text="Assisted")).to_have_count(1)
    assisted = conflicts.filter(has_text="Assisted")
    assisted.click()
    expect(details.get_by_role("cell", name="Catalog", exact=True)).to_have_count(2)
    expect(details.locator("h4").filter(has_text=re.compile(r"^#"))).to_have_text(
        ["#1 — Ada / Owner", "#2 — Ben / Claimant"]
    )
    expect(details.locator(".conflict-claims tbody td").nth(2)).to_have_text("#1")
    expect(details.get_by_role("cell", name="File", exact=True)).to_have_count(2)
    expect(details.get_by_text("Simple/Claimant.mp3", exact=True)).to_have_count(1)
    expect(details.get_by_text("ID3 tags · Valid MP3", exact=True)).to_have_count(2)
    expect(details.get_by_role("cell", name="Proposed", exact=True)).to_have_count(0)
    external = conflicts.filter(has_text="External")
    external.click()
    expect(details.get_by_role("cell", name="Catalog", exact=True)).to_have_count(3)
    expect(details.locator(".conflict-claims tbody td:nth-child(3)")).to_have_text(
        ["#3", "#2"]
    )
    expect(
        details.locator(".conflict-additional-files tbody td:last-child")
    ).to_have_text("#2")
    expect(details.get_by_role("cell", name="File", exact=True)).to_have_count(3)
    expect(details).to_contain_text("Rejected Updates")
    expect(
        details.get_by_role("button", name="Copy conflicting fingerprint")
        .first.locator("..")
        .locator("span")
        .first
    ).to_have_text(GROUPED)
    expect(details).to_contain_text("Connected/Blocked Copy.mp3")
    expect(details).to_contain_text("restored the prior owner's fingerprint")
    expect(details).to_contain_text("Correct the underlying circumstances externally")
    expect(selected).to_have_count(1)
    selection = selected.get_attribute("data-problem-id")

    sort = table.get_by_role("button", name="Resolution")
    sort.click()
    sort.click()
    expect(selected).to_have_attribute("data-problem-id", selection)
    problem_filter.select_option("fingerprint_conflict")
    expect(selected).to_have_attribute("data-problem-id", selection)
    selected.press("Home")
    expect(selected).to_have_count(1)
    selected.press("End")
    expect(selected).to_have_count(1)
    selected.press("Control+a")
    expect(selected).to_have_count(1)
    problem_filter.select_option("missing_recording")
    expect(selected).to_have_count(0)
    expect(empty).to_be_visible()
    rows.first.press("Enter")
    missing_path = "Archive/Zoë - Missing Track 2.mp3"
    expect(details).to_contain_text(missing_path)
    copy = details.get_by_role("button", name="Copy relative path", exact=True)
    expect(copy).to_have_attribute("title", "Copy relative path")
    assert (
        copy.evaluate("(button) => getComputedStyle(button).backgroundColor")
        == "rgba(0, 0, 0, 0)"
    )
    copy.click()
    expect(page.locator("#problem-details-notice")).to_be_empty()
    assert page.evaluate("window.copiedProblemFact") == missing_path
    details.get_by_role("button", name="Copy fingerprint", exact=True).click()
    assert GROUPED.fullmatch(page.evaluate("window.copiedProblemFact"))
    expect(page.locator("#problem-details-notice")).to_be_empty()
    diagnostic = "recording path was absent from the physical inventory"
    expect(details.get_by_text(diagnostic.capitalize(), exact=True)).to_be_visible()
    details.get_by_role("button", name="Copy reconciliation diagnostic").click()
    assert page.evaluate("window.copiedProblemFact") == diagnostic
    expect(details.get_by_text(diagnostic.capitalize(), exact=True)).to_be_visible()
    expect(page.locator("#problem-details-notice")).to_be_empty()

    problem_filter.select_option("duplicate_recording")
    rows.filter(has_text="Unverified Original").click()
    expect(details).to_contain_text("could not verify a healthy match")
    rows.filter(has_text="Élan / Verified Original").click()
    expect(details).to_contain_text("verified a healthy file")
    expect(details).to_contain_text("Copies/Copy 10/Élan - Verified Original.mp3")
    problem_filter.select_option("ambiguous_relocation")
    rows.first.click()
    expect(details).to_contain_text("could not unambiguously select")
    expect(
        details.get_by_role("table").locator("tbody td:first-child > div > span")
    ).to_have_text(
        [
            "Archive/Candidate 2/Björk - Candidate.mp3",
            "Archive/Candidate 10/Björk - Candidate.mp3",
        ]
    )
    problem_filter.select_option("invalid_media")
    rows.filter(has_text="Corrupt").click()
    expect(details).to_contain_text("Repair or replace")
    problem_filter.select_option("invalid_metadata")
    rows.first.click()
    expect(details).to_contain_text("Correct the filename or embedded metadata")

    problem_filter.select_option("")
    external.click()
    expect(details).to_contain_text("Fingerprint Claims")
    divider = page.get_by_role("separator", name="Resize problem table and details")
    table_panel = page.locator("#problems-table-scroll")
    detail_panel = page.locator("#problem-details")
    box = divider.bounding_box()
    page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    page.mouse.down()
    page.mouse.move(
        box["x"] + box["width"] / 2, box["y"] + box["height"] / 2 - 70, steps=5
    )
    page.mouse.up()
    assert int(divider.get_attribute("aria-valuenow")) < 50
    divider.press("ArrowDown")
    share = divider.get_attribute("aria-valuenow")
    assert int(share) > 20
    assert table_panel.evaluate("(panel) => panel.scrollHeight > panel.clientHeight")
    assert detail_panel.evaluate("(panel) => panel.scrollHeight > panel.clientHeight")
    table_panel.evaluate("(panel) => panel.scrollTop = 35")
    assert detail_panel.evaluate("(panel) => panel.scrollTop") == 0
    detail_panel.evaluate("(panel) => panel.scrollTop = 80")
    assert table_panel.evaluate("(panel) => panel.scrollTop") == 35
    playlists_tab.click()
    problems_tab.click()
    assert divider.get_attribute("aria-valuenow") == share
    assert detail_panel.evaluate("(panel) => panel.scrollTop") == 80
    assert table_panel.evaluate("(panel) => panel.scrollTop") == 35
    expect(selected).to_contain_text("Fingerprint conflict")

    problem_filter.select_option("fingerprint_conflict")
    catalog_tab.click()
    page.get_by_role("button", name="Reconciliation Results", exact=True).click()
    results.get_by_role("button", name="View Problems").click()
    expect(problem_filter).to_have_value("")
    expect(table.locator('th[aria-sort="descending"]')).to_have_text("Resolution")
    expect(divider).to_have_attribute("aria-valuenow", share)
    expect(selected).to_have_count(0)
    assert table_panel.evaluate("(panel) => panel.scrollTop") == 0

    # Delay an actual response until after another problem is selected.
    old = rows.filter(has_text="Missing file")
    old_route = f"**{PROBLEMS}/{old.get_attribute('data-problem-id')}"
    held = []
    page.route(old_route, lambda route: held.append(route), times=1)
    with page.expect_request(old_route):
        old.click()
    external.click()
    expect(details).to_contain_text("Fingerprint Claims")
    assert held
    with page.expect_response(old_route):
        held[0].fulfill(response=held[0].fetch())
    expect(details).to_contain_text("Fingerprint Claims")
    expect(selected).to_contain_text("Fingerprint conflict")

    page.route(
        old_route,
        lambda route: route.fulfill(
            status=404,
            json={
                "detail": {
                    "code": "catalog_problem_not_found",
                    "message": "This catalog problem is no longer in the current results.",
                }
            },
        ),
        times=1,
    )
    old.click()
    expect(page.locator("#problem-details-notice")).to_contain_text(
        "no longer in the current results"
    )
    expect(selected).to_have_count(0)
    problem_filter.select_option("fingerprint_conflict")
    external.click()
    refresh.click()
    expect(refresh).to_be_enabled()
    expect(problem_filter).to_have_value("fingerprint_conflict")
    expect(table.locator('th[aria-sort="descending"]')).to_have_text("Resolution")
    expect(selected).to_have_count(0)
    assert table_panel.evaluate("(panel) => panel.scrollTop") == 0

    # Failed and canceled summaries must leave the current persisted view alone.
    state = {"state": "running", "active": True, "operation_id": "scripted"}
    page.route(f"**{MAINTENANCE}", lambda route: route.fulfill(json=state))
    external.click()
    expect(details).to_contain_text("Fingerprint Claims")
    problem_reads = []
    page.on(
        "request",
        lambda request: (
            problem_reads.append(request.url)
            if request.url.endswith(PROBLEMS)
            else None
        ),
    )
    timestamp = page.locator("#problems-timestamp").inner_text()
    for terminal in ("canceled", "failed"):
        state.update(state="running", active=True, operation_id=terminal)
        with page.expect_response(lambda response: response.url.endswith(MAINTENANCE)):
            pass
        expect(selected).to_have_count(1)
        state.update(state=terminal, active=False)
        with page.expect_response(lambda response: response.url.endswith(MAINTENANCE)):
            pass
        expect(selected).to_have_count(1)
        expect(page.locator("#problems-timestamp")).to_have_text(timestamp)
    assert not problem_reads
    page.unroute(f"**{MAINTENANCE}")

    # A real external commit refreshes the visible workspace, with one list read.
    problem_filter.select_option("invalid_metadata")
    rows.first.click()
    for path in music.glob("Archive/Untitled *.mp3"):
        path.unlink()
    with page.expect_response(
        lambda response: response.url.endswith(PROBLEMS), timeout=12000
    ):
        assert page.request.post(f"{url.rstrip('/')}{MAINTENANCE}/reconcile").ok
    expect(page.locator("#problems-empty")).to_have_text(
        "No matching catalog problems."
    )
    expect(notice).to_have_text("")
    expect(selected).to_have_count(0)
    with page.expect_response(
        lambda response: response.url.endswith(MAINTENANCE), timeout=6000
    ):
        pass
    assert len(problem_reads) == 1

    # Offscreen commits refresh on return without losing filtering or sorting.
    problem_filter.select_option("fingerprint_conflict")
    external.click()
    playlists_tab.click()
    assert page.request.post(f"{url.rstrip('/')}{MAINTENANCE}/reconcile").ok
    page.wait_for_function(
        """async () => (await (await fetch('/api/admin/maintenance')).json()).state === 'succeeded'"""
    )
    with page.expect_response(
        lambda response: response.url.endswith(MAINTENANCE), timeout=6000
    ):
        pass
    assert len(problem_reads) == 1
    with page.expect_response(lambda response: response.url.endswith(PROBLEMS)):
        problems_tab.click()
    expect(problem_filter).to_have_value("fingerprint_conflict")
    expect(table.locator('th[aria-sort="descending"]')).to_have_text("Resolution")
    expect(selected).to_have_count(0)
    check_claim_references(page, url, external, details)
    check_changed_conflict_evidence(page, url, music, assisted, conflicts, details)

    page.set_viewport_size({"width": 360, "height": 640})
    assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
    expect(problem_filter).to_be_visible()
    assert table_panel.evaluate("(panel) => panel.scrollWidth > panel.clientWidth")
    assert not errors


def check_changed_conflict_evidence(page, url, music, assisted, conflicts, details):
    def reconcile():
        with page.expect_response(
            lambda response: response.url.endswith(PROBLEMS), timeout=12000
        ):
            assert page.request.post(f"{url.rstrip('/')}{MAINTENANCE}/reconcile").ok

    # A unique healthy candidate relocates the continuing owner during the
    # same commit that rejects the claimant. Proposed equals retained.
    relocated = music / "Simple/Relocated/Owner.mp3"
    relocated.parent.mkdir()
    (music / "Simple/Owner.mp3").rename(relocated)
    reconcile()
    assisted.click()
    owner = details.locator("section").filter(
        has=page.get_by_role("heading", name="#1 — Ada / Owner", exact=True)
    )
    expect(owner.locator("tbody tr td:first-child")).to_have_text(
        ["Catalog (orig)", "Catalog (new)", "File"]
    )
    expect(owner.locator(".conflict-path")).to_have_text("Simple/Relocated/Owner.mp3")
    expect(owner.get_by_text("Simple/Owner.mp3", exact=True)).to_be_visible()
    expect(owner.get_by_role("cell", name="Proposed", exact=True)).to_have_count(0)

    # Remove that owner entirely. Reconciliation records the change in catalog
    # health and has no physical observation to substitute for the File row.
    relocated.unlink()
    reconcile()
    conflicts.filter(has_text="Ben / Claimant").click()
    expect(owner.locator("tbody tr td:first-child")).to_have_text(
        ["Catalog (orig)", "Catalog (new)", "File"]
    )
    expect(owner).to_contain_text("Valid MP3 → Missing")
    expect(owner).to_contain_text("No file observation at the catalog path")
    expect(owner.get_by_role("cell", name="Proposed", exact=True)).to_have_count(0)


def check_claim_references(page, url, external, details):
    # Start with real persisted connected claims and exercise presentation
    # variants at the HTTP boundary without changing the reconciliation fixture.
    problem_id = external.get_attribute("data-problem-id")
    endpoint = f"{url.rstrip('/')}{PROBLEMS}/{problem_id}"
    data = page.request.get(endpoint).json()
    tracks = data["facts"]["tracks"]
    names = [
        "Cora and the East River Chamber Orchestra / First Movement of the Suite for Strings and Solo Piano",
        "Dan with the Long Island Festival Ensemble / Second Movement from the Complete Concert Recording",
        "Emi and the International Festival Chorus / Third Movement and Extended Orchestral Reprise",
    ]
    for entry, name in zip(tracks, names, strict=True):
        entry["original"]["artist"], entry["original"]["title"] = name.split(" / ")
    ids = [entry["original"]["track_id"] for entry in tracks]
    first, second = data["facts"]["conflicts"]
    first.update(
        kind="competing_claims",
        owner_track_id=None,
        claimant_track_ids=ids,
        rejected_track_ids=ids,
    )
    second["owner_track_id"] = "9007199254740993"
    page.route(endpoint, lambda route: route.fulfill(json=data), times=1)
    external.click()

    claims = details.locator(".conflict-claims")
    expect(claims.locator("tbody td:nth-child(3)")).to_have_text(["—", "—"])
    expect(claims.locator("tbody tr").first.locator("td").nth(3)).to_have_text(
        "#1, #2, #3"
    )
    expect(claims.locator("tbody tr").first.locator("td").nth(4)).to_have_text(
        "#1, #2, #3"
    )
    expect(claims.locator("tbody td:first-child")).to_have_text(
        [
            "Multiple catalog records proposed the same fingerprint",
            "A rejected change restored the prior owner's fingerprint and blocked another claim",
        ]
    )
    expect(
        details.get_by_text("Connected/Blocked Copy.mp3", exact=True)
    ).to_be_visible()
    expect(details.get_by_text("Catalog record IDs", exact=True)).to_be_visible()
    expect(details).to_contain_text("Correct the underlying circumstances externally")
    for width in (1100, 1150, 1200, 1920):
        page.set_viewport_size({"width": width, "height": 800})
        for heading in details.locator(
            ":is(.conflict-claims, .conflict-additional-files) th"
        ).all():
            assert heading.evaluate("""heading => {
                const name = heading.textContent;
                const limit = ["Rejected Updates", "Catalog Owner", "Additional File"]
                    .includes(name) ? 2 : 1;
                const range = document.createRange();
                range.selectNodeContents(heading);
                if (range.getClientRects().length > limit ||
                    heading.scrollWidth > heading.clientWidth ||
                    getComputedStyle(heading).verticalAlign !== "middle") return false;
                const text = heading.firstChild;
                for (const word of name.matchAll(/\\S+/g)) {
                    range.setStart(text, word.index);
                    range.setEnd(text, word.index + word[0].length);
                    if (range.getClientRects().length !== 1) return false;
                }
                return true;
            }"""), (width, heading.inner_text())
        claimant = claims.locator("tbody tr").first.locator(
            "td:nth-child(4) .conflict-reference"
        )
        claimant.first.hover()
        expect(details.locator("[role=tooltip]:popover-open")).to_have_text(names[0])
        claimant.first.focus()
        claimant.first.press("Tab")
        expect(claimant.nth(1)).to_be_focused()
        expect(claimant.nth(1)).to_have_accessible_description(names[1])
        expect(details.locator("[role=tooltip]:popover-open")).to_have_text(names[1])
        claimant.nth(1).press("Escape")
        expect(details.locator("[role=tooltip]:popover-open")).to_have_count(0)
        for fingerprint_cell in details.locator(
            ":is(.conflict-claims, .conflict-additional-files) tbody td:nth-child(2)"
        ).all():
            expect(fingerprint_cell.locator(".copyable-fact > span")).to_have_text(
                GROUPED
            )
            assert fingerprint_cell.evaluate("""cell => {
                const span = cell.querySelector('.copyable-fact > span');
                const range = document.createRange();
                range.selectNodeContents(span);
                return range.getClientRects().length === 1 && cell.scrollWidth <= cell.clientWidth;
            }""")
    tracks[0]["original"]["artist"] = ""
    tracks[0]["original"]["title"] = ""
    data["facts"]["tracks"] = tracks[::-1]
    page.locator("#problems-table tbody tr").filter(has_text="Assisted").click()
    page.route(endpoint, lambda route: route.fulfill(json=data), times=1)
    external.click()
    expect(details.locator("h4").filter(has_text=re.compile(r"^#"))).to_have_text(
        [f"#1 — {names[1]}", f"#2 — {names[2]}", re.compile(r"^#3 — ")]
    )
    expect(claims.locator("tbody td:first-child")).to_have_text(
        [
            "Multiple catalog records proposed the same fingerprint",
            "A rejected change restored the prior owner's fingerprint and blocked another claim",
        ]
    )
    expect(claims.locator("tbody tr").first.locator("td").nth(3)).to_have_text(
        "#3, #1, #2"
    )
    expect(claims.locator("tbody tr").first.locator("td").nth(4)).to_have_text(
        "#3, #1, #2"
    )
    expect(
        details.locator(".conflict-additional-files tbody td:last-child")
    ).to_have_text("#1")
    page.set_viewport_size({"width": 1100, "height": 640})


def main() -> None:
    with TemporaryDirectory(prefix="wst-catalog-problems-firefox-") as temporary:
        root = Path(temporary)
        run(
            [
                str(APP_PYTHON),
                str(ROOT / "tools/prepare_catalog_problems_acceptance.py"),
                str(root),
            ],
            check=True,
        )
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            port = listener.getsockname()[1]
        with server(root, port) as url, sync_playwright() as playwright:
            browser = launch_firefox(playwright.firefox)
            exercise(
                browser.new_page(viewport={"width": 1100, "height": 640}),
                url,
                root / "music",
            )
            browser.close()
    print("Firefox Catalog Problems regression passed.")


if __name__ == "__main__":
    main()
