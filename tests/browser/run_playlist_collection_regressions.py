"""Check collection boundaries in the live playlist editor with a disposable catalog."""

import socket
from pathlib import Path
from sqlite3 import connect
from tempfile import TemporaryDirectory
from urllib.parse import urljoin

from firefox_runner import launch_firefox
from playwright.sync_api import Page, expect, sync_playwright
from run_admin_regressions import (
    PLAYLISTS,
    create_state,
    draft_counts,
    open_admin,
    read_state,
)
from run_live_lifecycle import button, server

from who_sings_that.database.initialize import initialize_database

ROCK = set(range(1, 41))
COUNTRY = set(range(41, 101))
DECADE = ROCK | COUNTRY | {101}
ALL_ROCK = ROCK | {102, 103, 104}
CATALOG = DECADE | ALL_ROCK


def seed(database: Path):
    initialize_database(database)
    with connect(database) as db:
        for i in sorted(CATALOG):
            directory = "Country" if i in COUNTRY else "Rockabilly" if i == 101 else "Rock"
            index = (i - 1) % 40
            if index % 2:
                directory += "/Archive"
            year = {102: 1959, 103: 1970, 104: None}.get(i, 1960 + index % 10)
            db.execute(
                "INSERT INTO tracks (track_id, relative_path, artist, title, duration_seconds, "
                "created_at, metadata_source, metadata_status, media_status, problems, "
                "release_year, sung_language, artist_country) VALUES (?, ?, ?, ?, 180, "
                "'2026-01-01T00:00:00Z', 'filename', 'complete', 'valid', '[]', ?, ?, ?)",
                (i, f"{directory}/{i}.mp3", f"Band {index % 3}", f"Hit {index:02}", year,
                 "eng" if index % 2 else "deu", "US" if index % 3 else "DE"),
            )


def check(page: Page, url: str, database: Path):
    loc = page.locator
    endpoint = urljoin(url, PLAYLISTS)
    leaf = create_state(page, url, "Country leaf", direct_track_ids=[42]).split("/")[-1]
    mixed = create_state(page, url, "Mixed", direct_track_ids=[1, 41],
                         direct_child_playlist_ids=[leaf]).split("/")[-1]
    open_admin(page, url)
    directory = loc("#source-directory")
    add = loc("#add-selected-songs")
    bulk = loc("#add-all-matching")

    def ids(selector):
        return set(loc(selector).evaluate_all("rows => rows.map(r => Number(r.dataset.memberId))"))

    def grid(matches, selected=frozenset(), panel="source"):
        rows = f"#{panel}-songs tbody tr"
        expect(loc(f"#{panel}-counts")).to_have_text(
            f"{len(CATALOG)} catalog songs · {len(matches)} matching · {len(selected)} selected"
        )
        assert ids(rows) == matches
        assert ids(rows + '[aria-selected="true"]') == selected

    def song(i):
        return loc(f'#source-songs tr[data-member-id="{i}"]')

    def decade(panel="source"):
        loc(f"#{panel}-year").select_option("range")
        loc(f"#{panel}-year-from").fill("1960")
        loc(f"#{panel}-year-to").fill("1969")

    def new(name):
        button(page, "New Playlist").click()
        loc("#playlist-name").fill(name)
        draft_counts(page, 0, 0, 0)
        expect(directory).to_have_value("")
        grid(CATALOG)

    def save(direct, children=(), inherited=frozenset()):
        draft_counts(page, len(direct), len(children), len(direct | inherited))
        with page.expect_response(lambda r: r.url == endpoint and r.request.method == "POST") as saved:
            button(page, "Save").click()
        response = saved.value
        assert response.ok
        key = response.json()["playlist"]["playlist_id"]
        path = f"{endpoint}/{key}"
        for state in (response.request.post_data_json, read_state(page, path)):
            assert sorted(state["direct_track_ids"]) == sorted(direct)
            assert state["direct_child_playlist_ids"] == list(children)
        assert {t["track"]["track_id"] for t in read_state(page, path + "/resolved")["tracks"]} == direct | inherited
        with connect(database) as db:
            assert {i for i, in db.execute("SELECT track_id FROM playlist_tracks WHERE playlist_id=?", (key,))} == direct
        print(response.json()["playlist"]["name"], len(direct), "direct,", len(direct | inherited), "resolved")

    loc("#catalog-tab").click()
    loc("#catalog-collection").select_option("Rock")
    grid(ALL_ROCK, panel="catalog")
    decade("catalog")
    grid(ROCK, panel="catalog")
    loc("#playlists-tab").click()
    new("Decade without source directory")
    decade()
    loc("#destination-directory").select_option("Rock")
    song(1).click()
    grid(DECADE, {1})
    bulk.click()
    directory.select_option("Rock")
    grid(ROCK, {1})
    expect(loc("#destination-counts")).to_have_text("101 direct songs · 40 matching · 0 selected")
    assert ids("#direct-songs tbody tr") == ROCK
    save(DECADE)

    new("Broaden after Rock selection")
    directory.select_option("Rock")
    decade()
    song(1).click()
    page.keyboard.press("Control+a")
    directory.select_option("")
    grid(DECADE, ROCK)
    add.click()
    draft_counts(page, 40, 0, 40)
    bulk.click()
    expect(loc("#source-add-feedback")).to_contain_text("61 added · 40 already directly included")
    save(DECADE)

    new("Individual")
    directory.select_option("Rock")
    grid(ALL_ROCK)
    loc("#source-year").select_option("1960")
    grid({1, 11, 21, 31})
    loc("#source-artist").fill("Band 0")
    loc("#source-language").select_option("deu")
    loc("#source-country").select_option("DE")
    grid({1, 31})
    loc("#source-title").fill("Hit 00")
    grid({1})
    song(1).click()
    add.click()
    expect(add).to_be_disabled()
    loc("#source-title").fill("")
    song(31).dblclick()
    save({1, 31})

    new("Narrow then Add Selected")
    decade()
    song(41).click()
    page.keyboard.press("Control+a")
    grid(DECADE, DECADE)
    directory.select_option("Rock")
    grid(ROCK, ROCK)
    directory.select_option("Rock/Archive")
    archive = set(range(2, 41, 2))
    grid(archive, archive)
    directory.select_option("Rock")
    grid(ROCK, archive)
    loc("#source-songs").get_by_role("button", name="Title").click()
    grid(ROCK, archive)
    add.click()
    save(archive)

    new("Filtered Select All")
    directory.select_option("Rock")
    decade()
    song(1).click()
    page.keyboard.press("Control+a")
    grid(ROCK, ROCK)
    assert loc("#source-songs").evaluate("el => el.scrollHeight > el.clientHeight")
    add.click()
    save(ROCK)

    new("Filtered Add All Matching")
    directory.select_option("Rock")
    decade()
    song(1).click()
    grid(ROCK, {1})
    bulk.click()
    draft_counts(page, 40, 0, 40)
    bulk.click()
    expect(loc("#source-add-feedback")).to_contain_text("0 added · 40 already directly included")
    loc("#source-membership").select_option("absent")
    grid(set())
    expect(bulk).to_be_disabled()
    expect(add).to_be_disabled()
    loc("#clear-source-filters").click()
    grid(CATALOG)
    save(ROCK)

    for action in ("Include playlist", "Select songs", "Copy resolved"):
        new(action)
        directory.select_option("Rock")
        decade()
        loc("#mode-playlists").click()
        row = loc(f'[data-source-key="playlist:{mixed}"]')
        if action == "Include playlist":
            row.click()
            loc("#add-selected-playlist-items").click()
            draft_counts(page, 0, 1, 3)
            loc("#mode-songs").click()
            grid(ROCK)
            save(set(), [mixed], {1, 41, 42})
        else:
            row.dblclick()
            loc('[data-source-key="song:1"]').click()
            if action == "Select songs":
                loc('[data-source-key="song:41"]').click(modifiers=["Control"])
                loc("#add-selected-playlist-items").click()
                save({1, 41})
            else:
                loc("#add-resolved-songs").click()
                save({1, 41, 42})


def main():
    with TemporaryDirectory(prefix="wst-collections-") as folder:
        root = Path(folder)
        (root / "music").mkdir()
        database = root / "catalog.sqlite3"
        seed(database)
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            port = listener.getsockname()[1]
        with server(root, port) as url, sync_playwright() as playwright:
            browser = launch_firefox(playwright.firefox)
            try:
                with browser.new_page(viewport={"width": 1280, "height": 800}) as page:
                    check(page, url, database)
            finally:
                browser.close()


if __name__ == "__main__":
    main()
