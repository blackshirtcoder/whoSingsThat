"""Exercise Catalog Songs in Firefox with isolated data and real and scripted maintenance."""

import socket
from itertools import pairwise
from pathlib import Path
from sqlite3 import connect
from subprocess import run
from tempfile import TemporaryDirectory
from time import perf_counter

from admin_preview_checks import _playing
from firefox_runner import launch_firefox
from playwright.sync_api import Page, Route, expect, sync_playwright
from run_live_lifecycle import server

from who_sings_that.catalog import (
    MediaStatus,
    MetadataSource,
    MetadataStatus,
    TrackMetadata,
)
from who_sings_that.database import (
    create_playlist_with_composition,
    create_sqlite_engine,
    import_tracks,
)
from who_sings_that.database.initialize import initialize_database

MAINTENANCE = "/api/admin/maintenance"
IDLE = {"state": "idle", "active": False, "operation_id": None}
FIRST = "00000000-0000-4000-8000-000000000001"
SECOND = "00000000-0000-4000-8000-000000000002"
THIRD = "00000000-0000-4000-8000-000000000003"
FOURTH = "00000000-0000-4000-8000-000000000004"
FIFTH = "00000000-0000-4000-8000-000000000005"


def track(path, artist, title, *, media=MediaStatus.VALID, length=30, size=500):
    return TrackMetadata(
        Path(path),
        artist,
        title,
        length,
        size,
        MetadataSource.FILENAME,
        MetadataStatus.COMPLETE,
        media,
    )


def seed(root: Path):
    (root / "music/Rock/Live").mkdir(parents=True)
    recording = root / "music/Rock/Live/Alpha - Anthem.mp3"
    run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=440:duration=30",
            str(recording),
        ],
        check=True,
    )
    database = root / "catalog.sqlite3"
    initialize_database(database)
    engine = create_sqlite_engine(database)
    try:
        anthem, ballad, missing = import_tracks(
            engine,
            [
                track(
                    "Rock/Live/Alpha - Anthem.mp3",
                    "Alpha",
                    "Anthem",
                    size=recording.stat().st_size,
                ),
                track("Rock/Alpha - Ballad.mp3", "Alpha", "Ballad", length=45),
                track(
                    "Vanishing/Beta - Missing.mp3",
                    "Beta",
                    "Missing",
                    media=MediaStatus.MISSING,
                ),
            ],
        )
        recording.rename(root / "music/Rock/Alpha - Ballad.mp3")
        (root / "music/Rock/Live/Alpha - Anthem.mp3").write_bytes(
            (root / "music/Rock/Alpha - Ballad.mp3").read_bytes()
        )
        leaf = create_playlist_with_composition(
            engine, "Leaf", track_ids=[anthem.track_id]
        )
        create_playlist_with_composition(
            engine,
            "Both",
            track_ids=[anthem.track_id],
            child_playlist_ids=[leaf.playlist.playlist_id],
        )
        create_playlist_with_composition(
            engine, "Inherited", child_playlist_ids=[leaf.playlist.playlist_id]
        )
        return database, (anthem.track_id, ballad.track_id, missing.track_id)
    finally:
        engine.dispose()


def locator(page: Page, identifier: str):
    return page.locator(f"#{identifier}")


def count(page: Page, matching: str, selected: int):
    expect(locator(page, "catalog-counts")).to_contain_text(
        f"{matching} matching · {selected:,} selected"
    )


def check_catalog_actions(page: Page) -> None:
    toolbar = locator(page, "catalog-workspace").locator(".toolbar")
    buttons = toolbar.get_by_role("button")
    expect(buttons).to_have_text(
        [
            "Preview Song",
            "Song Details",
            "Replace in Playlists…",
            "Delete Songs…",
            "Reconcile Catalog",
            "Rebuild Catalog…",
            "Reconciliation Results",
            "Refresh Table",
        ]
    )
    for width in (1680, 1600, 600, 360):
        page.set_viewport_size({"width": width, "height": 800})
        geometry = toolbar.evaluate("""(toolbar) => {
          const heading = toolbar.querySelector('h2').getBoundingClientRect();
          const group = toolbar.querySelector('.actions').getBoundingClientRect();
          const rows = new Map();
          for (const button of toolbar.querySelectorAll('button:not([hidden])')) {
            const rect = button.getBoundingClientRect();
            if (!rows.has(rect.top)) rows.set(rect.top, []);
            rows.get(rect.top).push({ left: rect.left, right: rect.right, height: rect.height });
          }
          return { headingRight: heading.right, groupLeft: group.left, groupRight: group.right,
            rows: [...rows.values()], pageWidth: document.documentElement.scrollWidth };
        }""")
        rows = geometry["rows"]
        if width == 1680:
            assert len(rows) == 1, geometry
        elif width <= 600:
            assert len(rows) > 1, geometry
        assert geometry["headingRight"] < geometry["groupLeft"], geometry
        assert geometry["pageWidth"] <= width, geometry
        for row in rows:
            assert abs(row[-1]["right"] - geometry["groupRight"]) <= 1, geometry
            assert row[0]["left"] >= geometry["groupLeft"] - 1, geometry
            assert all(
                left["right"] < right["left"] for left, right in pairwise(row)
            ), geometry
        heights = [button["height"] for row in rows for button in row]
        if width == 1680:
            ordinary_height = min(heights)
        assert all(height >= ordinary_height for height in heights)
    page.set_viewport_size({"width": 1280, "height": 800})


def check_catalog_layout(page: Page) -> None:
    table = locator(page, "catalog-songs")
    headers = table.locator("thead th:visible")

    def widths():
        return headers.evaluate_all(
            "(cells) => cells.map(cell => cell.getBoundingClientRect().width)"
        )

    ordinary = widths()
    page.set_viewport_size({"width": 1920, "height": 800})
    wide = widths()
    for index in (0, 1, 4):  # Artist, Title, Relative Path
        assert wide[index] > ordinary[index], (ordinary, wide)
    for index in (2, 3, 5, 6):  # Length, File Size, Date Added, Status
        assert abs(wide[index] - ordinary[index]) <= 2, (ordinary, wide)
    for index in (2, 3):
        expect(headers.nth(index).locator("button")).to_have_css("text-align", "right")
        expect(
            table.locator("tbody tr").first.locator(":scope > *").nth(index)
        ).to_have_css("text-align", "right")
    expect(table.get_by_text("123,456,789 bytes", exact=True)).to_have_count(1)
    expect(
        table.get_by_text("Available in catalog · Metadata needs review", exact=True)
    ).to_have_count(1)
    assert headers.evaluate_all(
        "(cells) => cells.every(cell => cell.scrollWidth <= cell.clientWidth + 1)"
    )

    help_box = locator(page, "catalog-search-help")
    help_content = help_box.get_by_role("region")
    original_height = table.bounding_box()["height"]
    help_box.locator("summary").click()
    expect(help_content).to_be_visible()
    assert help_content.evaluate("""(content) => {
      const shared = document.querySelector('#shared-song-search-help').content;
      return [...shared.children].every((element, index) => element.isEqualNode(content.children[index]));
    }""")
    for heading in (
        "Searching Artist and Title",
        "Directory",
        "Status",
        "Combined filters",
    ):
        expect(
            help_content.get_by_role("heading", name=heading, exact=True)
        ).to_be_visible()
    assert help_content.bounding_box()["height"] > 800 * 0.30
    compact_height = help_content.bounding_box()["height"]
    assert table.bounding_box()["height"] < original_height
    page.set_viewport_size({"width": 1920, "height": 1440})
    assert help_content.bounding_box()["height"] > compact_height
    assert help_content.evaluate(
        "(content) => content.scrollHeight <= content.clientHeight + 1"
    )
    assert table.evaluate("(element) => element.clientHeight > 0")

    help_toggle = help_box.locator("summary")
    help_toggle.click()
    expect(help_content).to_be_hidden()
    page.set_viewport_size({"width": 1280, "height": 480})
    short_table_height = table.evaluate("(element) => element.clientHeight")
    assert short_table_height > 0
    help_toggle.click()
    assert table.evaluate("(element) => element.clientHeight") == 0
    assert help_content.evaluate(
        "(element) => element.scrollHeight > element.clientHeight && element.clientHeight > 0"
    )
    help_content.focus()
    page.keyboard.press("End")
    page.wait_for_function(
        "() => document.querySelector('#catalog-search-help .search-help-content').scrollTop > 0"
    )
    help_toggle.click()
    expect(help_content).to_be_hidden()
    assert table.evaluate("(element) => element.clientHeight") == short_table_height
    page.set_viewport_size({"width": 1280, "height": 800})


def check_section_bars(dialog, titles):
    headings = dialog.get_by_role("heading", level=3)
    expect(headings).to_have_text(titles)
    for heading in headings.all():
        expect(heading).to_have_css("background-color", "rgb(20, 43, 89)")
        expect(heading).to_have_css("color", "rgb(245, 245, 250)")


def check_bulk_metadata(page, database, rows):
    collection = locator(page, "catalog-collection")
    missing = locator(page, "catalog-missing")
    action = locator(page, "catalog-bulk")
    dialog = locator(page, "bulk-dialog")
    value = locator(page, "bulk-value")
    apply = locator(page, "bulk-apply")
    collection.select_option("Bulk")
    missing.select_option("sung_language")
    count(page, "4,100", 0)
    rows.nth(1).get_by_role("rowheader").click()
    rows.nth(4).get_by_role("rowheader").click(modifiers=["Shift"])
    rows.nth(2).get_by_role("rowheader").click(modifiers=["Control"])
    count(page, "4,100", 3)
    chosen = {int(rows.nth(i).get_attribute("data-member-id")) for i in (1, 3, 4)}
    action.click()
    expect(locator(page, "bulk-selected")).to_be_checked()
    expect(locator(page, "bulk-summary")).to_contain_text("3 recordings")
    expect(apply).to_be_disabled()
    value.fill("eng, English")
    apply.click()
    expect(locator(page, "bulk-error")).to_contain_text("once")
    value.fill("English, German")
    apply.click()
    count(page, "4,097", 0)
    with connect(database) as db:
        assert {row[0] for row in db.execute(
            "SELECT track_id FROM tracks WHERE sung_language='eng,deu'"
        )} == chosen
    action.click()
    expect(locator(page, "bulk-selected")).to_be_disabled()
    expect(locator(page, "bulk-matching")).to_be_checked()
    expect(locator(page, "bulk-summary")).to_contain_text("4,097 recordings")
    value.fill("Instrumental")
    apply.click()
    count(page, "0", 0)
    expect(action).to_be_disabled()
    with connect(database) as db:
        assert dict(db.execute(
            "SELECT sung_language, count(*) FROM tracks GROUP BY sung_language"
        )) == {None: 3, "eng,deu": 3, "zxx": 4097}
    missing.select_option("")
    rows.first.get_by_role("rowheader").click()
    action.click()
    locator(page, "bulk-matching").check()
    locator(page, "bulk-field").select_option("sung_language")
    expect(locator(page, "bulk-summary")).to_contain_text("replacing 4,100")
    value.fill("French")
    apply.click()
    expect(dialog).not_to_be_visible()
    with connect(database) as db:
        assert db.execute("SELECT count(*) FROM tracks WHERE sung_language='fra'").fetchone() == (4100,)
    expect(rows.first).to_contain_text("French")
    action.click()
    locator(page, "bulk-matching").check()
    locator(page, "bulk-field").select_option("sung_language")
    locator(page, "bulk-clear").check()
    apply.click()
    expect(dialog).not_to_be_visible()
    with connect(database) as db:
        assert not db.execute("SELECT 1 FROM tracks WHERE sung_language IS NOT NULL").fetchone()
    collection.select_option("Rock")
    count(page, "2", 0)


def check_filter_layout(page: Page):
    fields = ("artist", "title", "collection", "directory", "status-filter",
              "missing", "year", "language", "country")
    for width, columns in [(390, 2), (900, 3), (1050, 5), (1440, 5)]:
        page.set_viewport_size({"width": width, "height": 800})
        boxes = [locator(page, f"catalog-{field}").bounding_box() for field in fields]
        for index, box in enumerate(boxes):
            assert abs(box["width"] - boxes[0]["width"]) < 1
            assert abs(box["x"] - boxes[index % columns]["x"]) < 1
            assert abs(box["y"] - boxes[index - index % columns]["y"]) < 1
            if index >= columns:
                above = boxes[index - columns]
                assert box["y"] >= above["y"] + above["height"]
            if index % columns:
                left = boxes[index - 1]
                assert box["x"] >= left["x"] + left["width"]
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.set_viewport_size({"width": 1280, "height": 800})


def check_catalog_metadata_filters(page, database, rows):
    year = locator(page, "catalog-year")
    start = locator(page, "catalog-year-from")
    end = locator(page, "catalog-year-to")
    language = locator(page, "catalog-language")
    country = locator(page, "catalog-country")
    missing = locator(page, "catalog-missing")
    collection = locator(page, "catalog-collection")
    action = locator(page, "catalog-bulk")
    collection.select_option("Bulk")
    check_filter_layout(page)
    year.select_option("1980")
    count(page, "1", 0)
    expect(rows.first).to_contain_text("Track 0")
    year.select_option("range")
    count(page, "—", 0)
    expect(action).to_be_disabled()
    start.fill("1989")
    end.fill("1980")
    count(page, "—", 0)
    expect(action).to_be_disabled()
    start.fill("1980")
    end.fill("1989")
    count(page, "3", 0)
    status = locator(page, "catalog-status-filter").bounding_box()
    assert abs(start.bounding_box()["x"] - status["x"]) < 1
    assert abs(end.bounding_box()["y"] - country.bounding_box()["y"]) < 1
    assert abs(end.bounding_box()["x"] + end.bounding_box()["width"]
               - status["x"] - status["width"]) < 1
    rows.first.get_by_role("rowheader").click()
    page.keyboard.press("Control+a")
    country.select_option(label="Germany")
    count(page, "2", 2)
    language.select_option("missing")
    missing.select_option("sung_language")
    locator(page, "catalog-artist").fill("Catalog")
    locator(page, "catalog-title").fill("Track")
    locator(page, "catalog-status-filter").select_option("available")
    count(page, "2", 2)
    rows.first.get_by_role("rowheader").click()
    count(page, "2", 1)
    action.click()
    locator(page, "bulk-matching").check()
    expect(locator(page, "bulk-summary")).to_contain_text("2 recordings")
    locator(page, "bulk-value").fill("English, German")
    locator(page, "bulk-apply").click()
    count(page, "0", 0)
    expect(action).to_be_disabled()
    with connect(database) as db:
        assert db.execute(
            "SELECT title FROM tracks WHERE sung_language='eng,deu' ORDER BY title"
        ).fetchall() == [("Track 0",), ("Track 1",)]
    missing.select_option("")
    language.select_option(label="Multilingual")
    count(page, "2", 0)
    language.select_option(label="English")
    count(page, "2", 0)
    locator(page, "catalog-directory").select_option("Bulk/Batch 1")
    count(page, "1", 0)
    locator(page, "catalog-directory").select_option("Bulk")
    language.select_option(label="German")
    count(page, "2", 0)
    action.click()
    locator(page, "bulk-field").select_option("sung_language")
    locator(page, "bulk-clear").check()
    locator(page, "bulk-apply").click()
    count(page, "0", 0)
    expect(language).to_have_value("deu")
    locator(page, "clear-catalog-filters").click()
    count(page, "4,103", 0)
    for field in (year, start, end, language, country, missing, collection):
        expect(field).to_have_value("")
    expect(locator(page, "catalog-year-range")).to_be_hidden()
    expect(language.locator('option[value="deu"]')).to_have_count(0)
    collection.select_option("Rock")


def test_catalog(page: Page, url: str, database: Path, ids):
    catalog_requests = []
    page.on(
        "request",
        lambda req: (
            catalog_requests.append(req)
            if req.url.endswith("/api/admin/catalog")
            else None
        ),
    )
    page.goto(f"{url}admin")
    expect(locator(page, "playlists-tab")).to_have_attribute("aria-current", "page")
    started = perf_counter()
    locator(page, "catalog-tab").click()
    count(page, "4,103", 0)
    print(
        f"Firefox loaded/rendered 4,103 persisted rows in {perf_counter() - started:.3f}s",
        flush=True,
    )
    assert len(catalog_requests) == 1
    table = locator(page, "catalog-songs")
    rows = table.locator("tbody tr")
    expect(table.get_by_role("columnheader")).to_have_text(
        ["Artist", "Title", "Length", "Year", "Language", "Country", "Status"]
    )
    missing = locator(page, "catalog-missing")
    check_bulk_metadata(page, database, rows)
    check_catalog_metadata_filters(page, database, rows)
    missing.select_option("any")
    count(page, "2", 0)
    editor = table.locator("input")
    rows.first.locator('[data-field="release_year"]').click()
    editor.fill("203")
    editor.press("Enter")
    expect(editor).to_have_attribute("aria-invalid", "true")
    editor.fill("1981")
    editor.press("Tab")
    expect(locator(page, "catalog-save")).to_contain_text("Saved")
    expect(editor).to_have_accessible_name("Sung language for Alpha – Anthem")
    editor.fill("English, German")
    editor.press("Tab")
    expect(editor).to_have_accessible_name("Artist country for Alpha – Anthem")
    editor.fill("Ireland")
    editor.press("Enter")
    count(page, "1", 0)
    expect(editor).to_have_accessible_name("Artist country for Alpha – Ballad")
    editor.press("Escape")
    for field in ("release_year", "sung_language", "artist_country"):
        missing.select_option(field)
        count(page, "1", 0)
    missing.select_option("")
    expect(rows.first).to_contain_text("English, German")
    expect(rows.first).to_contain_text("Ireland")
    rows.first.press("F2")
    editor.fill("")
    editor.press("Enter")
    expect(editor).to_have_accessible_name("Release year for Alpha – Ballad")
    editor.press("Escape")
    with connect(database) as connection:
        assert connection.execute(
            "SELECT release_year, sung_language, artist_country FROM tracks WHERE title='Anthem'"
        ).fetchone() == (None, "eng,deu", "IE")
    locator(page, "clear-catalog-filters").click()
    locator(page, "catalog-files").click()
    expect(table.get_by_role("columnheader")).to_have_text(
        [
            "Artist",
            "Title",
            "Length",
            "File Size",
            "Relative Path",
            "Date Added",
            "Status",
        ],
    )
    check_catalog_layout(page)
    expect(locator(page, "preview-catalog-song")).to_have_accessible_name(
        "Preview Song"
    )
    expect(rows.first.get_by_role("rowheader")).to_have_text("Anthem")
    expect(rows.first.locator("td").nth(1)).to_have_text("0:30")
    top = table.locator("thead").bounding_box()["y"]
    table.evaluate("(table) => { table.scrollTop = table.scrollHeight; }")
    assert table.evaluate("(table) => table.scrollTop") > 0
    assert abs(table.locator("thead").bounding_box()["y"] - top) < 2
    table.evaluate("(table) => { table.scrollTop = 0; }")
    rows.first.click()
    started = perf_counter()
    page.keyboard.press("Control+a")
    count(page, "4,103", 4103)
    print(
        f"Firefox Ctrl+A selected 4,103 rows in {perf_counter() - started:.3f}s",
        flush=True,
    )

    table.get_by_role("button", name="Date Added", exact=True).click()
    expect(rows.first.get_by_role("rowheader")).to_have_text("Ballad")
    expect(rows.nth(1).get_by_role("rowheader")).to_have_text("Anthem")
    count(page, "4,103", 4103)

    artist = locator(page, "catalog-artist")
    title = locator(page, "catalog-title")
    directory = locator(page, "catalog-directory")
    status = locator(page, "catalog-status-filter")
    started = perf_counter()
    artist.fill('alpha OR "Beta"')
    count(page, "3", 3)
    print(f"Firefox filtered 4,103 rows in {perf_counter() - started:.3f}s", flush=True)
    artist.press("Control+a")
    assert artist.evaluate(
        "(input) => input.selectionEnd - input.selectionStart === input.value.length"
    )
    count(page, "3", 3)
    title.fill("NOT missing")
    count(page, "2", 2)
    directory.select_option("Rock")
    count(page, "2", 2)
    directory.select_option("Rock/Live")
    count(page, "1", 1)
    directory.select_option("Rock")
    count(page, "2", 1)
    table.get_by_role("button", name="Title", exact=True).click()
    table.get_by_role("button", name="Title", exact=True).click()
    expect(rows.first.get_by_role("rowheader")).to_have_text("Ballad")
    expect(rows.nth(1)).to_have_attribute("aria-selected", "true")
    assert len(catalog_requests) == 1
    status.select_option("media")
    count(page, "0", 0)
    status.select_option("available")
    count(page, "2", 0)
    rows.first.click()
    rows.nth(1).click(modifiers=["Shift"])
    count(page, "2", 2)
    rows.first.click(modifiers=["Control"])
    count(page, "2", 1)

    details = locator(page, "song-details-dialog")
    locator(page, "catalog-details").click()
    expect(details.get_by_role("heading")).to_have_text(
        [
            "Song Details",
            "Song Information",
            "Catalog Problems",
            "Playlist Membership",
        ],
    )
    check_section_bars(
        details, ["Song Information", "Catalog Problems", "Playlist Membership"]
    )
    expect(locator(page, "preview-details-song")).to_have_accessible_name(
        "Preview Song"
    )
    for label in ("relative path", "fingerprint"):
        copy = details.get_by_role("button", name=f"Copy {label}")
        expect(copy).to_have_attribute("title", f"Copy {label}")
        expect(copy.locator(".copy-icon")).to_be_visible()
        expect(copy).to_have_text("")
        expect(copy).to_have_css("background-color", "rgba(0, 0, 0, 0)")
        expect(copy).to_have_css("border-top-width", "0px")
    copy_path = details.get_by_role("button", name="Copy relative path")
    copy_fingerprint = details.get_by_role("button", name="Copy fingerprint")
    copy_path.hover()
    expect(copy_path).to_have_css("background-color", "rgb(239, 244, 250)")
    copy_path.focus()
    page.keyboard.press("Tab")
    expect(copy_fingerprint).to_be_focused()
    expect(copy_fingerprint).to_have_css("outline-style", "solid")
    expect(copy_fingerprint).to_have_css("outline-color", "rgb(36, 77, 136)")
    expect(locator(page, "recording-information")).to_contain_text(
        "Rock/Live/Alpha - Anthem.mp3"
    )
    expect(locator(page, "song-playlists").locator("tbody td")).to_have_text(
        ["Both", "Inherited", "Direct"]
    )
    page.evaluate("""() => {
      Object.defineProperty(navigator, 'clipboard', {
        configurable: true,
        value: { writeText: async (value) => { window.copiedFingerprint = value; } },
      });
    }""")
    page.keyboard.press("Space")
    expect(locator(page, "song-details-notice")).to_be_empty()
    assert page.evaluate(
        "() => /^[a-f0-9]{4}(-[a-f0-9]{4}){3}$/.test(window.copiedFingerprint)"
    )
    page.evaluate("""() => {
      Object.defineProperty(navigator, 'clipboard', { value: undefined });
      document.execCommand = () => false;
    }""")
    copy_path.press("Enter")
    expect(locator(page, "song-details-notice")).to_contain_text(
        "selected for manual copying"
    )
    assert (
        page.evaluate("() => String(window.getSelection())")
        == "Rock/Live/Alpha - Anthem.mp3"
    )
    with page.expect_popup() as popup:
        locator(page, "preview-details-song").click()
    player = popup.value
    expect(locator(player, "preview-title")).to_have_text("Anthem")
    _playing(player)
    page.keyboard.press("Escape")
    expect(details).to_be_hidden()
    rows.first.click()
    locator(page, "playlists-tab").click()
    expect(locator(page, "playlist-management")).to_be_visible()
    _playing(player)
    locator(page, "catalog-tab").click()
    count(page, "2", 1)
    assert len(catalog_requests) == 1
    locator(page, "preview-catalog-song").click()
    expect(locator(player, "preview-title")).to_have_text("Ballad")
    _playing(player)
    locator(page, "playlists-tab").click()
    locator(page, "playlist-rows").get_by_role("rowheader", name="Leaf").click()
    locator(page, "view-saved-resolved").click()
    locator(page, "resolved-songs").get_by_role("rowheader", name="Anthem").click()
    locator(page, "preview-resolved-song").click()
    expect(locator(player, "preview-title")).to_have_text("Anthem")
    _playing(player)
    assert len(page.context.pages) == 2
    locator(page, "close-resolved").click()
    locator(page, "catalog-tab").click()
    player.close()

    locator(page, "catalog-refresh").click()
    count(page, "2", 0)
    expect(artist).to_have_value('alpha OR "Beta"')
    expect(title).to_have_value("NOT missing")
    expect(directory).to_have_value("Rock")
    expect(status).to_have_value("available")
    expect(table.get_by_role("columnheader", name="Title")).to_have_attribute(
        "aria-sort", "descending"
    )
    assert table.evaluate("(table) => table.scrollTop") == 0
    assert len(catalog_requests) == 2

    title.fill("")
    directory.select_option("Vanishing")
    status.select_option("media")
    count(page, "1", 0)
    rows.first.click()
    expect(locator(page, "preview-catalog-song")).to_be_disabled()
    locator(page, "catalog-details").click()
    expect(locator(page, "catalog-health")).to_contain_text("Missing")
    diagnostic = details.get_by_role("button", name="Copy diagnostic 1")
    expect(diagnostic.locator(".copy-icon")).to_be_visible()
    expect(diagnostic).to_have_text("")
    expect(diagnostic).to_have_css("background-color", "rgba(0, 0, 0, 0)")
    expect(diagnostic).to_have_css("border-top-width", "0px")
    expect(locator(page, "preview-details-song")).to_be_disabled()
    expect(locator(page, "song-playlists")).to_contain_text("no playlists")
    details.get_by_role("button", name="Close").click()

    with connect(database) as connection:
        connection.execute(
            "UPDATE tracks SET relative_path=? WHERE track_id=?",
            ("Other/Missing.mp3", ids[2]),
        )
    locator(page, "catalog-refresh").click()
    expect(directory).to_have_value("")
    count(page, "1", 0)
    expect(rows.first).to_contain_text("Other/Missing.mp3")
    assert len(catalog_requests) == 3

    # Leaving the playlist editor temporarily keeps the existing draft intact.
    locator(page, "playlists-tab").click()
    locator(page, "new-playlist").click()
    expect(locator(page, "editor-workspace")).to_be_visible()
    locator(page, "playlist-name").fill("Unsubmitted draft")
    locator(page, "catalog-tab").click()
    expect(locator(page, "catalog-workspace")).to_be_visible()
    locator(page, "playlists-tab").click()
    expect(locator(page, "playlist-name")).to_have_value("Unsubmitted draft")
    locator(page, "cancel-editor").click()
    locator(page, "discard-draft").click()


def running(operation_id, phase="discovery", *, inspection=False, pending=False):
    return {
        "operation_id": operation_id,
        "state": "running",
        "active": True,
        "cancellation_available": phase not in ("database_update", "metadata") and not pending,
        "cancellation_pending": pending,
        "progress": {
            "phase": phase,
            "relative_directory": "Rock/Live",
            "discovered": 20,
            "discovery_stage": "inspection" if inspection else "enumeration",
            "examined": 12,
            "inspection_total": 20,
            "fraction": 0.6 if inspection or phase == "metadata" else None,
            "metadata": {"processed": 6, "total": 10, "updated": 4, "failed": 0},
            "healthy": 10,
            "unhealthy": 2,
        },
    }


def outcome(operation_id, state):
    return {
        "operation_id": operation_id,
        "state": state,
        "active": False,
        "failure": "The music root could not be inspected."
        if state == "failed"
        else None,
        "result": {
            "elapsed_seconds": 1.25,
            "metadata": {"processed": 10, "total": 10, "updated": 8, "incomplete": 3},
            "summary": {
                "physical_recordings_examined": 20,
                "unchanged": 12,
                "updated": 0,
                "relocated": 1,
                "newly_cataloged": 7,
                "final_total": 20,
                "outstanding_problems": 2,
                "problems_by_type": [["invalid_media", 2], ["missing_recording", 0]],
            },
        }
        if state == "succeeded"
        else None,
    }


def test_maintenance_snapshots(page: Page, url: str):
    snapshot = IDLE
    starts = []
    cancels = []
    status_reads = []
    catalog_reads = []
    reject_start = True
    reject_cancel = False
    offline_once = False

    def status_route(route: Route):
        nonlocal offline_once
        status_reads.append(snapshot)
        if offline_once:
            offline_once = False
            route.abort()
        else:
            route.fulfill(json=snapshot)

    def start_route(route: Route):
        nonlocal snapshot
        starts.append(route.request.method)
        if reject_start:
            route.fulfill(
                status=409,
                json={"detail": {"code": "game_exists", "message": "A game exists."}},
            )
        else:
            snapshot = running(FIRST)
            route.fulfill(status=202, json={"operation_id": FIRST})

    def cancel_route(route: Route):
        nonlocal snapshot
        cancels.append(route.request.url)
        if reject_cancel:
            snapshot = running(THIRD, "database_update")
            route.fulfill(
                status=409,
                json={
                    "detail": {
                        "code": "maintenance_not_cancelable",
                        "message": "This operation can no longer be canceled.",
                    }
                },
            )
        else:
            snapshot = running(SECOND, pending=True)
            route.fulfill(json=snapshot)

    page.route(f"**{MAINTENANCE}", status_route)
    page.route(f"**{MAINTENANCE}/reconcile", start_route)
    page.route(f"**{MAINTENANCE}/*/cancel", cancel_route)
    page.on(
        "request",
        lambda req: (
            catalog_reads.append(req)
            if req.url.endswith("/api/admin/catalog")
            else None
        ),
    )
    page.goto(f"{url}admin")
    locator(page, "playlist-management").wait_for()
    locator(page, "catalog-tab").click()
    count(page, "3", 0)
    assert status_reads
    action = locator(page, "catalog-maintenance")
    result = locator(page, "maintenance-results-dialog")
    progress = locator(page, "maintenance-progress-dialog")
    phase = locator(page, "maintenance-phase")
    cancel = locator(page, "cancel-maintenance")
    bar = locator(page, "maintenance-progress")

    with page.expect_response(f"**{MAINTENANCE}/reconcile") as rejected:
        action.click()
    assert rejected.value.status == 409
    expect(locator(page, "maintenance-notice")).to_contain_text("A game exists.")
    assert starts == ["POST"]
    reject_start = False
    action.evaluate("(button) => { button.click(); button.click(); }")
    expect(phase).to_have_text("Enumerating files…")
    assert starts == ["POST", "POST"]
    expect(locator(page, "maintenance-counts")).to_contain_text("Rock/Live")
    assert bar.get_attribute("value") is None
    expect(cancel).to_be_enabled()
    snapshot = running(FIRST, inspection=True)
    expect(phase).to_have_text("Inspecting files…")
    expect(locator(page, "maintenance-counts")).to_contain_text("12 of 20 (60%)")
    expect(bar).to_have_attribute("value", "0.6")
    offline_once = True
    expect(locator(page, "maintenance-progress-notice")).to_contain_text(
        "temporarily unavailable"
    )
    snapshot = running(FIRST, "analysis")
    expect(phase).to_have_text("Analyzing catalog…")
    expect(locator(page, "maintenance-progress-notice")).to_be_empty()
    assert bar.get_attribute("value") is None
    snapshot = running(FIRST, "database_update")
    expect(phase).to_have_text("Updating database…")
    expect(cancel).to_be_disabled()

    progress.get_by_role("button", name="Close").click()
    expect(action).to_have_text("Reconciliation Progress")
    action.click()
    expect(phase).to_have_text("Updating database…")
    snapshot = running(FIRST, "metadata")
    expect(phase).to_have_text("Looking up Rock and Country metadata…")
    expect(locator(page, "maintenance-counts")).to_contain_text("6 of 10")
    expect(cancel).to_be_disabled()
    progress.get_by_role("button", name="Close").click()
    locator(page, "catalog-title").fill("Anthem")
    locator(page, "catalog-songs").get_by_role("rowheader", name="Anthem").click()
    count(page, "1", 1)
    snapshot = outcome(FIRST, "succeeded")
    expect(result).to_be_visible()
    check_section_bars(result, ["Reconciliation Summary", "Catalog Problems"])
    expect(locator(page, "maintenance-outcome")).to_have_attribute(
        "data-severity", "success"
    )
    expect(locator(page, "maintenance-summary").locator("dt")).to_have_text(
        [
            "Total elapsed time",
            "Files examined",
            "Unchanged songs",
            "Updated songs",
            "Relocated songs",
            "New songs",
            "Total catalog songs",
            "Metadata checked",
            "Recordings with metadata added",
            "Still missing metadata",
        ]
    )
    expect(locator(page, "maintenance-summary").locator("dd")).to_have_text(
        ["1.25 seconds", "20", "12", "0", "1", "7", "20", "10 of 10", "8", "3"]
    )
    expect(
        locator(page, "maintenance-problems").locator(".catalog-problem-total")
    ).to_have_text("Total outstanding problems · 2")
    expect(result.locator('[data-severity="warning"]')).to_have_count(0)
    expect(locator(page, "maintenance-problems")).to_contain_text("Invalid media · 2")
    expect(locator(page, "maintenance-problems")).not_to_contain_text(
        "Missing file"
    )
    count(page, "1", 0)
    assert len(catalog_reads) == 2
    result.get_by_role("button", name="Close").click()
    check_catalog_actions(page)
    locator(page, "catalog-results").click()
    expect(result).to_be_visible()
    result.get_by_role("button", name="Close").click()

    locator(page, "playlists-tab").click()
    snapshot = running(SECOND)
    # Waiting on the live action text allows the idle poll to observe a run
    # while its workspace is hidden.
    expect(action).to_have_text("Reconciliation Progress")
    assert not result.is_visible()
    locator(page, "catalog-tab").click()
    action.click()
    expect(phase).to_have_text("Enumerating files…")
    cancel.click()
    expect(phase).to_have_text("Canceling…")
    expect(cancel).to_be_disabled()
    assert cancels == [f"{url.rstrip('/')}{MAINTENANCE}/{SECOND}/cancel"]
    progress.get_by_role("button", name="Close").click()
    snapshot = outcome(SECOND, "canceled")
    expect(result).to_be_visible()
    expect(locator(page, "maintenance-outcome")).to_contain_text("was canceled")
    expect(locator(page, "maintenance-summary")).to_be_empty()
    result.get_by_role("button", name="Close").click()
    expect(locator(page, "catalog-results")).to_be_hidden()

    snapshot = running(THIRD)
    expect(action).to_have_text("Reconciliation Progress")
    action.click()
    expect(cancel).to_be_enabled()
    reject_cancel = True
    cancel.click()
    expect(locator(page, "maintenance-progress-notice")).to_contain_text(
        "can no longer be canceled"
    )
    expect(phase).to_have_text("Updating database…")
    expect(cancel).to_be_disabled()
    progress.get_by_role("button", name="Close").click()
    locator(page, "playlists-tab").click()
    snapshot = outcome(THIRD, "failed")
    expect(action).to_have_text("Reconcile Catalog")
    expect(result).to_be_hidden()
    locator(page, "catalog-tab").click()
    expect(locator(page, "maintenance-notice")).to_contain_text(
        "The music root could not be inspected."
    )
    assert len(catalog_reads) == 2

    locator(page, "playlists-tab").click()
    snapshot = running(FOURTH)
    expect(action).to_have_text("Reconciliation Progress")
    snapshot = outcome(FOURTH, "succeeded")
    snapshot["result"]["summary"]["outstanding_problems"] = 0
    snapshot["result"]["summary"]["problems_by_type"] = [["invalid_media", 0]]
    expect(locator(page, "catalog-results")).not_to_have_attribute("hidden", "")
    expect(result).to_be_hidden()
    assert len(catalog_reads) == 2
    with page.expect_response("**/api/admin/catalog"):
        locator(page, "catalog-tab").click()
    expect(locator(page, "catalog-notice")).to_be_empty()
    assert len(catalog_reads) == 3
    assert not result.is_visible()
    page.reload()
    locator(page, "catalog-tab").click()
    expect(locator(page, "catalog-results")).to_be_visible()
    expect(result).to_be_hidden()
    locator(page, "catalog-results").click()
    expect(locator(page, "maintenance-problems")).to_contain_text(
        "No outstanding catalog problems."
    )
    expect(result.get_by_role("button", name="View Problems")).to_be_disabled()
    result.get_by_role("button", name="Close").click()
    expect(
        locator(page, "maintenance-problems").locator(".catalog-problem-total")
    ).to_have_text("Total outstanding problems · 0")
    snapshot = running(FIFTH)
    expect(action).to_have_text("Reconciliation Progress")
    snapshot = outcome(FIFTH, "failed")
    expect(result).to_be_visible()
    expect(locator(page, "maintenance-outcome")).to_contain_text(
        "The music root could not be inspected."
    )
    expect(locator(page, "maintenance-summary")).to_be_empty()


def test_real_reconciliation(page: Page, url: str):
    page.goto(f"{url}admin")
    locator(page, "catalog-tab").click()
    count(page, "3", 0)
    with page.expect_response(f"**{MAINTENANCE}/reconcile") as accepted:
        locator(page, "catalog-maintenance").click()
    assert accepted.value.status == 202
    result = locator(page, "maintenance-results-dialog")
    expect(result).to_be_visible()
    expect(locator(page, "maintenance-outcome")).to_contain_text(
        "completed successfully"
    )
    expect(locator(page, "maintenance-problems")).to_contain_text(
        "Missing file · 1"
    )
    snapshot = page.request.get(f"{url.rstrip('/')}{MAINTENANCE}").json()
    assert snapshot["operation_id"] == accepted.value.json()["operation_id"]
    assert snapshot["result"]["summary"]["physical_recordings_examined"] == 2
    if snapshot["result"]["metadata"]["interrupted"]:
        expect(locator(page, "maintenance-summary")).to_contain_text("Stopped early")
    result.get_by_role("button", name="Close").click()
    expect(
        locator(page, "catalog-songs").get_by_role(
            "row", name="Beta Missing", exact=False
        )
    ).to_contain_text("Missing")


def main():
    with TemporaryDirectory(prefix="wst-catalog-browser-") as directory:
        root = Path(directory)
        database, ids = seed(root)
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            port = listener.getsockname()[1]
        with sync_playwright() as playwright, server(root, port) as url:
            browser = launch_firefox(playwright.firefox)
            try:
                with browser.new_context(
                    viewport={"width": 1280, "height": 800}
                ) as context:
                    errors = []
                    context.on("weberror", lambda error: errors.append(error.error))
                    test_real_reconciliation(context.new_page(), url)
                    assert not errors, errors
                with browser.new_context(
                    viewport={"width": 1280, "height": 800}
                ) as context:
                    errors = []
                    context.on("weberror", lambda error: errors.append(error.error))
                    test_maintenance_snapshots(context.new_page(), url)
                    assert not errors, errors
                engine = create_sqlite_engine(database)
                try:
                    import_tracks(
                        engine,
                        [
                            track(
                                f"Bulk/Batch {index % 7}/Catalog - Track {index}.mp3",
                                "Catalog",
                                f"Track {index}",
                            )
                            for index in range(4100)
                        ],
                    )
                finally:
                    engine.dispose()
                with connect(database) as connection:
                    connection.executemany(
                        "UPDATE tracks SET release_year=?, artist_country=? WHERE title=?",
                        [(1980, "DE", "Track 0"), (1989, "DE", "Track 1"),
                         (1990, "DE", "Track 2"), (1984, "GB", "Track 3"),
                         (1979, "DE", "Track 4")],
                    )
                    connection.execute(
                        "UPDATE tracks SET file_size_bytes = ?, metadata_status = ? WHERE relative_path = ?",
                        (
                            123_456_789,
                            "needs_review",
                            "Bulk/Batch 0/Catalog - Track 0.mp3",
                        ),
                    )
                    connection.executemany(
                        "UPDATE tracks SET created_at = ? WHERE track_id = ?",
                        [
                            ("2025-01-01T00:00:00.100000Z", ids[0]),
                            ("2025-01-01T00:00:00Z", ids[1]),
                        ],
                    )
                with browser.new_context(
                    viewport={"width": 1280, "height": 800}
                ) as context:
                    errors = []
                    context.on("weberror", lambda error: errors.append(error.error))
                    test_catalog(context.new_page(), url, database, ids)
                    assert not errors, errors
            finally:
                browser.close()
    print("Catalog Songs Firefox regressions passed.", flush=True)


if __name__ == "__main__":
    main()
