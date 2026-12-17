"""Verify A2b and capture the sorted views using an isolated synthetic fixture."""

import runpy
import shutil
import socket
import subprocess
from argparse import ArgumentParser
from importlib.metadata import version
from pathlib import Path
from sqlite3 import connect as sqlite_connect
from tempfile import TemporaryDirectory

MARKER = ".wst-a2b-fixture"


def seed(root: Path) -> None:
    from who_sings_that.database import (
        create_playlist_with_composition,
        create_sqlite_engine,
        upgrade_database,
    )

    root.mkdir(parents=True, exist_ok=True)
    if any(root.iterdir()):
        raise SystemExit("Use an empty fixture directory.")
    (root / MARKER).touch()
    music = root / "music"
    music.mkdir()
    paths = [
        "Set 2/Cue 2.mp3",
        "Set 2/Archive/Cue 3.mp3",
        "Set 10/Cue 10.mp3",
        "Root Cue.mp3",
    ]
    audio = music / paths[-1]
    subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-loglevel",
            "error",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=440:duration=45",
            "-codec:a",
            "libmp3lame",
            str(audio),
        ],
        check=True,
    )
    for path in paths[:-1]:
        target = music / path
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(audio, target)

    database = root / "catalog.sqlite3"
    upgrade_database(database)
    engine = create_sqlite_engine(database)
    import_track = runpy.run_path(
        str(Path(__file__).resolve().parents[1] / "test_application_start_game.py")
    )["import_track"]
    try:
        tracks = [import_track(engine, path) for path in paths]

        def save(name, songs=(), children=()):
            return create_playlist_with_composition(
                engine,
                name,
                track_ids=songs,
                child_playlist_ids=children,
            ).playlist.playlist_id

        ten = save("Café Set 10", tracks[1:3])
        two = save("Cafe Set 2", tracks[:2])
        zero = save("CAFE Set 02", tracks[2:])
        save("Rehearsal Mix", tracks[:1], [ten, zero, two])
        broken_ten = save("Unavailable 10")
        broken_two = save("Unavailable 2")
    finally:
        engine.dispose()
    with sqlite_connect(database) as db:
        db.executemany(
            "INSERT INTO playlist_inclusions VALUES (?, ?)",
            [
                (broken_ten, broken_two),
                (broken_two, broken_ten),
            ],
        )
        db.executemany(
            "UPDATE tracks SET artist = ?, duration_seconds = 45 WHERE track_id = ?",
            zip(
                ["Ensemble 2", "Ensemble 2", "Ensemble 10", "Soloist"],
                tracks,
                strict=True,
            ),
        )


def exercise(browser, url, screenshots):
    from playwright.sync_api import expect
    from run_live_lifecycle import button, connect, identify

    host = browser.new_page(viewport={"width": 1280, "height": 900})
    host.goto(url)
    connect(host)
    identify(host, "Morgan")
    button(host, "Create Game").click()
    button(host, "Controls").click()

    payload = host.request.get(f"{url}api/playlists").json()
    ties = sorted(
        (
            entry
            for entry in payload["playlists"]
            if entry["name"] in ("Cafe Set 2", "CAFE Set 02")
        ),
        key=lambda entry: entry["playlist_id"],
    )
    children = [entry["name"] for entry in ties] + ["Café Set 10"]
    choices = host.locator("#playlist-options .playlist-choice span")
    expect(choices).to_have_text([*children, "Rehearsal Mix"])
    expect(host.locator("#playlist-unavailable")).to_contain_text(
        "Unavailable 2, Unavailable 10"
    )
    selected = host.get_by_role("radio", name="Rehearsal Mix", exact=False)
    selected.click()
    expect(selected).to_be_checked()
    search = host.locator("#playlist-search")
    search.fill("set 10")
    expect(selected).to_be_hidden()
    expect(host.get_by_role("radio")).to_have_count(1)
    search.clear()
    expect(selected).to_be_checked()
    host.locator("#playlist-controls").screenshot(
        path=screenshots / "01-songmaster-playlists.png"
    )

    created = host.request.post(
        f"{url}api/admin/playlists",
        data={
            "name": "Sound Check",
            "direct_track_ids": [],
            "direct_child_playlist_ids": [],
        },
    )
    assert created.status == 201, created.text()
    expect(choices).to_have_count(4)
    button(host, "Back to Lobby").click()
    button(host, "Controls").click()
    expect(choices).to_have_text([*children, "Rehearsal Mix", "Sound Check"])
    expect(selected).to_be_checked()

    def join(name):
        page = browser.new_page()
        page.goto(url)
        connect(page)
        identify(page, name)
        button(page, "Join Game").click()
        return page

    join("Café Player 10")
    first = join("Cafe Player 2")
    chooser = host.locator("#transfer-recipient")
    expect(chooser.locator("option")).to_have_text(
        [
            "Choose a Connected Player",
            "Cafe Player 2",
            "Café Player 10",
        ]
    )
    chooser.select_option(label="Cafe Player 2")
    chosen_id = chooser.input_value()
    join("CAFE Player 02")
    expect(chooser.locator("option")).to_have_count(4)
    options = chooser.locator("option").evaluate_all(
        "(options) => options.slice(1).map(({ value, text }) => [value, text])"
    )
    assert options[-1][1] == "Café Player 10"
    assert sorted(options[:2]) == options[:2]
    assert {text for _, text in options[:2]} == {"Cafe Player 2", "CAFE Player 02"}
    expect(chooser).to_have_value(chosen_id)
    host.locator("#administration").screenshot(
        path=screenshots / "02-transfer-songmaster.png"
    )
    first.close()
    expect(chooser.locator("option")).to_have_count(3)
    expect(chooser).to_have_value("")
    expect(button(host, "Transfer Songmaster")).to_be_disabled()

    diagnostic = browser.new_page()
    diagnostic.goto(f"{url}audio-test")
    expect(diagnostic.locator(".playlist-option")).to_have_text(
        [
            *(f"{name} (2 tracks)" for name in children),
            "Rehearsal Mix (4 tracks)",
            "Sound Check (0 tracks)",
        ]
    )
    expect(diagnostic.locator("#playlist-list > p")).to_have_text(
        [
            "Unavailable 2 is unavailable because of a playlist integrity problem.",
            "Unavailable 10 is unavailable because of a playlist integrity problem.",
        ]
    )

    admin = browser.new_page(viewport={"width": 1440, "height": 1200})
    admin.goto(f"{url}admin")
    admin.get_by_role("rowheader", name="Rehearsal Mix", exact=True).dblclick()
    options = admin.locator("#source-directory option")
    expect(options).to_have_count(5)
    assert options.evaluate_all("(options) => options.map(option => option.value)") == [
        "",
        ".",
        "Set 2",
        "Set 2/Archive",
        "Set 10",
    ]
    button(admin, "Playlists").click()
    source = admin.locator("#source-playlist-rows")
    source.get_by_role("rowheader", name="Rehearsal Mix", exact=True).dblclick()
    expect(source.locator("[data-source-type]")).to_have_count(4)
    folders = source.locator('[data-source-type="playlist"]')
    for index, name in enumerate(children):
        expect(
            folders.nth(index).get_by_role("rowheader", name=name, exact=True)
        ).to_be_visible()
    assert source.locator("[data-source-type]").evaluate_all(
        "(rows) => rows.map(row => row.dataset.sourceType)"
    ) == ["playlist", "playlist", "playlist", "song"]
    included = admin.locator("#direct-playlists tbody tr")
    expect(included.get_by_role("rowheader")).to_have_text(children)
    admin.screenshot(path=screenshots / "03-playlist-editor-browsing.png")
    admin.set_viewport_size({"width": 1440, "height": 660})

    open_resolved = admin.locator("#view-draft-resolved")
    open_resolved.click()
    legend = admin.locator("#resolved-membership-legend .membership-dot")
    rows = admin.locator("#resolved-songs tbody tr")

    def check_membership(labels):
        expect(legend).to_have_count(len(labels))
        palette = legend.evaluate_all(
            "(dots) => Object.fromEntries(dots.map(dot => [dot.title, dot.style.getPropertyValue('--membership-color')]))"
        )
        assert list(palette) == labels
        assert palette["Direct membership"] == "#808080"
        for row in rows.all():
            dots = row.locator(".membership-dot").evaluate_all(
                "(dots) => dots.map(dot => [dot.title, dot.style.getPropertyValue('--membership-color')])"
            )
            assert dots and all(palette[label] == color for label, color in dots)
            assert [label for label, _ in dots] == [
                label for label in labels if label in dict(dots)
            ]
        return palette

    expect(rows).to_have_count(4)
    labels = ["Direct membership", *children]
    palette = check_membership(labels)
    admin.locator("#resolved-dialog").screenshot(
        path=screenshots / "04-membership-legend.png"
    )
    admin.locator("#resolved-artist").fill("Soloist")
    expect(rows).to_have_count(1)
    assert check_membership(labels) == palette
    admin.locator("#resolved-artist").clear()
    expect(rows).to_have_count(4)
    admin.locator("#resolved-songs thead").get_by_role(
        "button", name="Title", exact=True
    ).click()
    assert check_membership(labels) == palette
    admin.locator("#close-resolved").click()
    included.first.click()
    button(admin, "Remove Playlist").click()
    open_resolved.click()
    expect(rows).to_have_count(4 if children[0] == "Cafe Set 2" else 3)
    edited = check_membership(["Direct membership", *children[1:]])
    assert edited[children[1]] == palette[children[0]]


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("fixture", type=Path)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--seed", action="store_true")
    mode.add_argument("--firefox", type=Path)
    args = parser.parse_args()
    if args.seed:
        seed(args.fixture)
        return
    if not (args.fixture / MARKER).is_file():
        parser.error("Run --seed on an empty fixture directory first.")

    from playwright.sync_api import sync_playwright
    from run_live_lifecycle import server

    screenshots = args.fixture / "screenshots"
    screenshots.mkdir(exist_ok=True)
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    with TemporaryDirectory(prefix="wst-a2b-browser-") as directory:
        run_fixture = Path(directory)
        shutil.copyfile(
            args.fixture / "catalog.sqlite3", run_fixture / "catalog.sqlite3"
        )
        shutil.copytree(args.fixture / "music", run_fixture / "music")
        with server(run_fixture, port) as url, sync_playwright() as playwright:
            browser = playwright.firefox.launch(executable_path=args.firefox)
            try:
                print(
                    f"Firefox {browser.version}, Playwright {version('playwright')}",
                    flush=True,
                )
                assert int(browser.version.split(".")[0]) >= 155
                exercise(browser, url, screenshots)
                print("PASS A2b presentation and interaction checks", flush=True)
            finally:
                browser.close()


if __name__ == "__main__":
    main()
