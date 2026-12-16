"""Verify A2a against a disposable catalog and capture the playlist table."""

import runpy
import socket
from argparse import ArgumentParser
from pathlib import Path
from sqlite3 import connect

from playwright.sync_api import Page, expect, sync_playwright
from run_live_lifecycle import ROOT, button, server

from who_sings_that.database import (
    create_playlist_with_composition,
    create_sqlite_engine,
    upgrade_database,
)

DESCRIPTION = (
    "Session 2 rehearsal recordings from the community hall. This set includes the "
    "opening arrangements, the full group run-through, and alternate takes marked "
    "for review before the next rehearsal."
)
TITLES = ["Encore 02", "Encore 2", "Encore 10"]


def seed(root: Path) -> None:
    (root / "music").mkdir()
    database = root / "catalog.sqlite3"
    upgrade_database(database)
    engine = create_sqlite_engine(database)
    import_track = runpy.run_path(str(ROOT / "tests/test_application_start_game.py"))[
        "import_track"
    ]
    try:
        tracks = [import_track(engine, f"Rehearsal/Cue {i}.mp3") for i in range(10)]

        def saved(name, description=None, songs=(), children=()):
            return create_playlist_with_composition(
                engine,
                name,
                description,
                track_ids=songs,
                child_playlist_ids=children,
            ).playlist.playlist_id

        empty = saved("Empty Set")
        leaf = saved("Mix 3", DESCRIPTION.replace("hall", "studio"), songs=tracks[:2])
        saved("Mix 2", DESCRIPTION, songs=tracks[:3])
        saved(
            "Mix 10",
            DESCRIPTION.replace("Session 2", "Session 10"),
            songs=tracks,
            children=[empty, leaf],
        )
        missing = saved("Archive Check")
        linked = saved("Archive Reference", children=[missing])
    finally:
        engine.dispose()
    with connect(database) as db:
        db.execute("INSERT INTO playlist_inclusions VALUES (?, ?)", (missing, linked))
        db.executemany(
            "UPDATE tracks SET artist = ?, title = ?, duration_seconds = ? WHERE track_id = ?",
            [
                (artist, title, length, track)
                for artist, title, length, track in zip(
                    ["Café 02", "CAFE 2", "Cafe\u0301 10"],
                    TITLES,
                    [120, 2, 10],
                    tracks[:3],
                    strict=True,
                )
            ],
        )


def exercise(page: Page, url: str, root: Path) -> None:
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(f"{url}admin")
    listing = page.locator("#listing")
    rows = listing.locator("tbody tr")
    selected = listing.locator('tr[aria-selected="true"] th')
    names = rows.locator("th")

    def flip(label, direction, key=None):
        header = listing.get_by_role("columnheader", name=label, exact=True)
        control = header.get_by_role("button")
        if key:
            for _ in range(5):
                page.keyboard.press("Shift+Tab")
            expect(control).to_be_focused()
            expect(control).to_have_css("outline-style", "solid")
            page.keyboard.press(key)
        else:
            control.click()
        expect(header).to_have_attribute("aria-sort", direction)
        expect(listing.locator("th[aria-sort]")).to_have_count(1)
        glyph = "▲" if direction == "ascending" else "▼"
        assert (
            header.locator(".sort-indicator").evaluate(
                "(span) => getComputedStyle(span, '::before').content"
            )
            == f'"{glyph}"'
        )

    expect(
        listing.get_by_role("columnheader", name="Playlist", exact=True)
    ).to_have_attribute("aria-sort", "ascending")
    expect(names).to_have_text(
        [
            "Archive CheckERROR: Integrity error",
            "Archive ReferenceERROR: Integrity error",
            "Empty Set",
            "Mix 2",
            "Mix 3",
            "Mix 10",
        ]
    )
    mix = names.get_by_text("Mix 2", exact=True)
    names.get_by_text("Mix 3", exact=True).click()
    flip("Playlist", "descending", "Enter")
    expect(selected).to_have_text(["Mix 3"])
    names.get_by_text("Empty Set", exact=True).click(modifiers=["Shift"])
    expect(selected).to_have_text(["Mix 3", "Mix 2", "Empty Set"])
    flip("Description", "ascending")
    expect(names).to_have_text(
        [
            "Mix 2",
            "Mix 3",
            "Mix 10",
            "Archive CheckERROR: Integrity error",
            "Archive ReferenceERROR: Integrity error",
            "Empty Set",
        ]
    )
    page.mouse.move(0, 0)
    page.screenshot(path=root / "01-description-ascending.png")
    flip("Description", "descending")
    expect(names.first).to_have_text("Mix 10")
    expect(names.last).to_have_text("Empty Set")

    for label, column, ascending, descending in [
        (
            "Direct songs",
            3,
            ["0", "0", "0", "2", "3", "10"],
            ["10", "3", "2", "0", "0", "0"],
        ),
        (
            "Direct child playlists",
            4,
            ["0", "0", "0", "1", "1", "2"],
            ["2", "1", "1", "0", "0", "0"],
        ),
        (
            "Unique resolved songs",
            5,
            ["0", "2", "3", "10", "Unavailable", "Unavailable"],
            ["10", "3", "2", "0", "Unavailable", "Unavailable"],
        ),
    ]:
        cells = rows.locator(f"td:nth-child({column})")
        for direction, expected in [
            ("ascending", ascending),
            ("descending", descending),
        ]:
            flip(label, direction)
            expect(cells).to_have_text(expected)
        expect(cells.first).to_have_css("text-align", "right")
    mix.click()
    page.mouse.move(0, 0)
    page.screenshot(path=root / "02-resolved-songs-descending.png")

    def retained():
        expect(listing.locator("th[aria-sort]")).to_have_text("Unique resolved songs")
        expect(listing.locator("th[aria-sort]")).to_have_attribute(
            "aria-sort", "descending"
        )
        expect(selected).to_have_text(["Mix 2"])
        expect(names.first).to_have_text("Mix 10")

    button(page, "Refresh").click()
    expect(page.locator("#listing-status")).to_be_hidden()
    retained()
    button(page, "Edit").click()

    def song_grid(container, *, search=None, mixed=False):
        grid = page.locator(container)
        titles = grid.locator(
            "tbody tr[data-source-key^='song:'] th" if mixed else "tbody tr .song-title"
        )
        expected = [f"♫{title}" for title in TITLES] if mixed else TITLES
        if search:
            page.locator(search).fill("Encore")
        expect(titles).to_have_text(expected)
        titles.first.click()
        grid.get_by_role("button", name="Artist", exact=True).click()
        expect(titles).to_have_text([expected[2], expected[0], expected[1]])
        expect(grid.locator('tbody tr[aria-selected="true"] .song-title')).to_have_text(
            expected[0]
        )
        grid.get_by_role("button", name="Length", exact=True).click()
        expect(titles).to_have_text([expected[1], expected[2], expected[0]])

    song_grid("#source-songs", search="#source-title")
    song_grid("#direct-songs")
    button(page, "Playlists").click()
    page.locator("#source-playlist-rows").get_by_role(
        "rowheader", name="Mix 2", exact=True
    ).dblclick()
    song_grid("#source-playlist-rows", mixed=True)
    page.locator("#cancel-editor").click()
    expect(listing).to_be_visible()
    retained()

    button(page, "Edit").click()
    page.locator("#playlist-description").fill(
        DESCRIPTION + " Bring the printed arrangement."
    )
    button(page, "Save").click()
    expect(page.locator("#feedback")).to_contain_text("Saved")
    expect(mix.locator("xpath=..")).to_contain_text("Bring the printed arrangement.")
    retained()
    button(page, "View Resolved Songs").click()
    song_grid("#resolved-songs")
    page.locator("#close-resolved").click()
    page.locator("#catalog-tab").click()
    song_grid("#catalog-songs", search="#catalog-title")
    assert not errors, errors


def main() -> None:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument(
        "output", type=Path, help="fresh, empty directory for fixture and screenshots"
    )
    root = parser.parse_args().output.resolve()
    if not root.is_dir() or any(root.iterdir()):
        parser.error("provide a fresh, empty directory")
    seed(root)
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    with server(root, port) as url, sync_playwright() as playwright:
        browser = playwright.firefox.launch()
        try:
            exercise(
                browser.new_page(viewport={"width": 1440, "height": 900}), url, root
            )
        finally:
            browser.close()
    print("Firefox A2a playlist sorting regressions passed.")


if __name__ == "__main__":
    main()
