"""Verify real rebuild and portable recovery in Firefox against disposable data."""

import json
import socket
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
from sqlite3 import connect
from tempfile import TemporaryDirectory

from admin_preview_checks import _playing
from firefox_runner import launch_firefox
from playwright.sync_api import Browser, expect, sync_playwright
from run_live_lifecycle import button, confirm_output, identify, server
from run_live_lifecycle import connect as connect_game

from tools.prepare_rebuild_acceptance import change_collection, prepare
from who_sings_that.database.portable_playlists import MAX_DOCUMENT_BYTES

ADMIN = "/api/admin"
MAINTENANCE = f"{ADMIN}/maintenance"
PLAYLISTS = f"{ADMIN}/playlists"
CATALOG = "admin#catalog-workspace"
HISTORY_TABLES = (
    "completed_games",
    "completed_game_playlists",
    "completed_game_deck_entries",
    "completed_game_participants",
    "completed_game_songmaster_events",
)


def control(page, identifier):
    return page.locator(f"#{identifier}")


def capture(page, destination, filename):
    page.screenshot(path=destination / f"{filename}.png")


def finish_game(browser: Browser, url: str, *, initial=False):
    with browser.new_page() as master, browser.new_page() as player:
        for page, name in ((master, "Songmaster"), (player, "Player")):
            page.goto(url)
            connect_game(page)
            identify(page, name)
            button(page, "Create Game" if page is master else "Join Game").click()
        button(master, "Controls").click()
        if initial:
            button(master, "Playback Settings").click()
            control(master, "settings-offset").fill("2")
            control(master, "settings-duration").fill("7")
            control(master, "settings-plateau").fill("30")
            button(master, "Save Settings").click()
        choice = master.locator(".playlist-choice").filter(has_text="Rebuild Mix")
        expect(choice).to_contain_text("3 songs" if initial else "2 songs")
        choice.locator("input").click()
        expect(choice.locator("input")).to_be_checked()
        button(master, "Back to Lobby").click()
        confirm_output(master, lobby=True)
        button(master, "Start Game").click()
        button(master, "Play Song").click()
        expect(player.get_by_role("heading", name="Song Playing")).to_be_visible()
        button(player, "Buzz In!").click()
        button(master, "Reveal Answer").click()
        master.get_by_role("radio", name="Both").click()
        button(master, "Accept Score").click()
        expect(button(master, "Play Song")).to_be_visible()
        button(master, "End Game…").click()
        control(master, "confirm-action").click()
        expect(master.get_by_role("heading", name="Game Over")).to_be_visible()
        button(master, "Close Game").click()


def history_and_settings(database, game_id=None):
    with connect(database) as connection:
        history = {
            table: connection.execute(
                f"SELECT * FROM {table}" + (" WHERE game_id = ?" if game_id else ""),
                (game_id,) if game_id else (),
            ).fetchall()
            for table in HISTORY_TABLES
        }
        settings = {
            table: connection.execute(f"SELECT * FROM {table} ORDER BY 1").fetchall()
            for table in (
                "playback_preferences",
                "scoring_configuration",
                "alembic_version",
            )
        }
    return history, settings


def open_confirmation(page):
    control(page, "catalog-rebuild").click()
    expect(control(page, "rebuild-confirmation-dialog")).to_be_visible()
    expect(control(page, "rebuild-cancel")).to_be_focused()
    expect(control(page, "rebuild-submit")).to_be_enabled()


def close_progress(page):
    control(page, "maintenance-progress-dialog").get_by_role(
        "button", name="Close"
    ).click()


def close_outcome(page):
    control(page, "maintenance-results-dialog").get_by_role(
        "button", name="Close"
    ).click()


def check_oversized_exports(page, database, screenshots):
    def database_digest():
        digest = sha256()
        with connect(database) as connection:
            for statement in connection.iterdump():
                digest.update((statement + "\n").encode("utf-8"))
        return digest.digest()

    with connect(database) as connection:
        (description,) = connection.execute(
            "SELECT description FROM playlists WHERE name = 'Rebuild Leaf'"
        ).fetchone()
        connection.execute(
            "UPDATE playlists SET description = ? WHERE name = 'Rebuild Leaf'",
            ("é" * (MAX_DOCUMENT_BYTES // 2),),
        )

    downloads = []

    def record_download(download):
        downloads.append(download)

    page.on("download", record_download)
    try:
        saved = database_digest()
        control(page, "playlists-tab").click()
        page.get_by_role("rowheader", name="Rebuild Mix").click()
        for kind in ("selected", "all"):
            export = control(page, f"export-{kind}-playlists")
            with page.expect_response(f"**{PLAYLISTS}/export-{kind}") as response:
                export.click()
            assert response.value.status == 413
            notice = control(page, "portable-notice")
            expect(notice).to_have_attribute("data-severity", "error")
            expect(notice).to_contain_text("exceeds the 32 MiB limit")
            expect(notice).to_contain_text("included child playlists")
            expect(export).to_be_enabled()
            expect(page.get_by_role("row", name="Rebuild Mix", exact=False)).to_have_attribute(
                "aria-selected", "true"
            )
            capture(page, screenshots, f"oversized-export-{kind}")

        control(page, "catalog-tab").click()
        open_confirmation(page)
        with page.expect_response(f"**{PLAYLISTS}/export-all") as response:
            control(page, "rebuild-export").click()
        assert response.value.status == 413
        notice = control(page, "rebuild-export-notice")
        expect(notice).to_have_attribute("data-severity", "error")
        expect(notice).to_contain_text("exceeds the 32 MiB limit")
        expect(notice).to_contain_text("included child playlists")
        expect(control(page, "rebuild-confirmation-dialog")).to_be_visible()
        expect(control(page, "rebuild-export")).to_be_enabled()
        expect(control(page, "rebuild-submit")).to_be_enabled()
        capture(page, screenshots, "oversized-export-rebuild")
        control(page, "rebuild-cancel").click()
        expect(control(page, "rebuild-confirmation-dialog")).to_be_hidden()
        expect(control(page, "catalog-title")).to_have_value("Echo")
        assert page.request.get(MAINTENANCE).json()["state"] == "idle"
        assert not downloads
        assert database_digest() == saved
    finally:
        page.remove_listener("download", record_download)
        with connect(database) as connection:
            connection.execute(
                "UPDATE playlists SET description = ? WHERE name = 'Rebuild Leaf'",
                (description,),
            )


def run_workflow(browser, url, root, screenshots):
    database = root / "catalog.sqlite3"
    finish_game(browser, url, initial=True)
    prior_history, prior_settings = history_and_settings(database)
    (old_game,) = prior_history["completed_games"]
    assert prior_settings["playback_preferences"]
    with connect(database) as connection:
        assert connection.execute(
            "SELECT maximum_score_multiplier FROM scoring_configuration WHERE id = 1"
        ).fetchone() == ("1.7",)
        assert connection.execute(
            "SELECT COUNT(*) FROM completed_game_deck_entries WHERE outcome = 'completed'"
        ).fetchone() == (1,)

    with (
        browser.new_page(base_url=url, viewport={"width": 1280, "height": 850}) as page,
        browser.new_page(
            base_url=url, viewport={"width": 1280, "height": 850}
        ) as other,
    ):
        page_errors = []
        for admin in (page, other):
            admin.on("pageerror", lambda error: page_errors.append(str(error)))
        page.goto(url + CATALOG)
        other.goto(url + "admin")
        saved = other.request.get(PLAYLISTS).json()["playlists"]
        mix = next(
            row["playlist"] for row in saved if row["playlist"]["name"] == "Rebuild Mix"
        )
        mix_path = f"{PLAYLISTS}/{mix['playlist_id']}"
        old_edit = other.request.get(mix_path).json()
        stale_save = {
            "name": mix["name"],
            "description": "Second browser draft",
            "expected_fingerprint": old_edit["fingerprint"],
            "direct_track_ids": old_edit["direct_track_ids"],
            "direct_child_playlist_ids": old_edit["direct_child_playlist_ids"],
        }
        expect(page.locator("#catalog-songs tbody tr")).to_have_count(3)
        control(page, "playlists-tab").click()
        page.get_by_role("rowheader", name="Rebuild Mix").click()
        control(page, "edit-playlist").click()
        control(page, "playlist-description").fill("Initiating browser draft")
        control(page, "catalog-tab").click()
        control(page, "catalog-rebuild").click()
        expect(control(page, "maintenance-notice")).to_contain_text(
            "Please save or discard"
        )
        expect(control(page, "rebuild-confirmation-dialog")).to_be_hidden()
        control(page, "playlists-tab").click()
        control(page, "cancel-editor").click()
        control(page, "discard-draft").click()

        control(page, "problems-tab").click()
        control(page, "problems-filter").select_option("invalid_media")
        control(page, "problems-divider").press("End")
        expect(control(page, "problems-divider")).to_have_attribute(
            "aria-valuenow", "80"
        )
        page.locator("#problems-table tbody tr").first.click()
        control(page, "catalog-tab").click()
        control(page, "catalog-title").fill("Echo")
        page.locator("#catalog-songs").get_by_role(
            "button", name="Title", exact=True
        ).click()

        check_oversized_exports(page, database, screenshots)
        open_confirmation(page)
        assert control(page, "rebuild-confirmation-counts").locator(
            "dd"
        ).all_text_contents() == ["3", "3", "1"]
        capture(page, screenshots, "01-confirmation")
        with page.expect_download() as downloaded:
            control(page, "rebuild-export").click()
        export = root / "exported-playlists.json"
        downloaded.value.save_as(export)
        assert len(json.loads(export.read_text())["playlists"]) == 3
        expect(control(page, "rebuild-export-notice")).to_contain_text(
            "sent to your browser"
        )
        expect(control(page, "rebuild-confirmation-dialog")).to_be_visible()
        capture(page, screenshots, "02-optional-export")
        assert page.request.get(MAINTENANCE).json()["state"] == "idle"
        control(page, "rebuild-cancel").click()
        expect(control(page, "catalog-title")).to_have_value("Echo")

        open_confirmation(page)
        assert other.request.put(mix_path, data=stale_save).ok
        control(page, "rebuild-submit").click()
        expect(control(page, "rebuild-confirmation-notice")).to_contain_text(
            "Review a fresh confirmation"
        )
        expect(control(page, "rebuild-cancel")).to_be_focused()
        control(page, "rebuild-cancel").click()

        hold = root / "hold-inspection"
        hold.touch()
        open_confirmation(page)
        control(page, "rebuild-submit").click()
        expect(control(page, "maintenance-phase")).to_have_text(
            "Inspecting files…"
        )
        page.wait_for_function(
            "document.querySelector('#maintenance-progress').hasAttribute('value')"
        )
        capture(page, screenshots, "03-active-progress")
        close_progress(page)
        control(page, "problems-tab").click()
        control(page, "catalog-tab").click()
        expect(control(page, "catalog-rebuild")).to_have_text("View Progress…")
        other.goto(url + CATALOG)
        other.reload()
        expect(control(other, "catalog-rebuild")).to_have_text("View Progress…")
        control(other, "catalog-rebuild").click()
        expect(control(other, "maintenance-progress-heading")).to_have_text(
            "Rebuild Catalog Progress"
        )
        control(other, "cancel-maintenance").click()
        expect(control(page, "maintenance-outcome")).to_contain_text(
            "Rebuild canceled. The existing catalog, playlists, and Catalog Problems remain unchanged."
        )
        capture(page, screenshots, "04-cancellation")
        close_outcome(page)
        close_outcome(other)
        expect(control(page, "catalog-title")).to_have_value("Echo")
        control(page, "problems-tab").click()
        expect(control(page, "problems-filter")).to_have_value("invalid_media")
        expect(control(page, "problems-divider")).to_have_attribute(
            "aria-valuenow", "80"
        )
        control(page, "catalog-tab").click()
        hold.unlink()

        # A real inaccessible root exercises the failure presentation before replacement.
        music = root / "music"
        music.rename(root / "offline")
        open_confirmation(page)
        control(page, "rebuild-submit").click()
        expect(control(page, "maintenance-outcome")).to_contain_text("Rebuild failed.")
        expect(control(page, "maintenance-outcome")).to_contain_text(
            "could not resolve music root"
        )
        close_outcome(page)
        (root / "offline").rename(music)
        expect(control(page, "catalog-title")).to_have_value("Echo")

        echo = page.locator("#catalog-songs tbody tr").first
        echo.click()
        with page.expect_popup() as popup:
            control(page, "preview-catalog-song").click()
        preview = popup.value
        _playing(preview)
        old_source = preview.locator("audio").evaluate("(audio) => audio.currentSrc")
        changed_state = other.request.get(mix_path).json()
        stale_save["expected_fingerprint"] = changed_state["fingerprint"]
        change_collection(root)

        other.goto(url + "admin")
        other.get_by_role("rowheader", name="Rebuild Mix").click()
        control(other, "edit-playlist").click()
        control(other, "playlist-description").fill("Obsolete unsaved edit")
        hold.touch()
        open_confirmation(page)
        control(page, "rebuild-submit").click()
        expect(control(page, "maintenance-phase")).to_have_text(
            "Inspecting files…"
        )
        close_progress(page)
        assert other.request.put(mix_path, data=stale_save).status == 409
        expect(control(other, "save-playlist")).to_be_disabled()
        hold.unlink()
        expect(control(page, "maintenance-results-heading")).to_have_text(
            "Rebuild Catalog Results"
        )
        expect(control(page, "maintenance-outcome")).to_contain_text(
            "Catalog rebuild completed successfully."
        )
        assert dict(
            zip(
                control(page, "maintenance-summary").locator("dt").all_text_contents(),
                control(page, "maintenance-summary").locator("dd").all_text_contents(),
                strict=True,
            )
        ) | {"Total elapsed time": ""} == {
            "Total elapsed time": "",
            "Previous catalog songs removed": "3",
            "Previous playlists removed": "3",
            "Previous Catalog Problems removed": "1",
            "Physical files inspected": "7",
            "New catalog songs added": "4",
            "New Catalog Problems identified": "3",
        }
        capture(page, screenshots, "05-results")
        assert not preview.is_closed()
        assert (
            preview.locator("audio").evaluate("(audio) => audio.currentSrc")
            == old_source
        )
        assert page.request.get(old_source).status == 404
        assert other.request.put(mix_path, data=stale_save).status == 404
        close_outcome(other)
        expect(control(other, "editor-workspace")).to_be_hidden()
        expect(control(other, "playlist-count")).to_have_text("(0)")
        expect(control(page, "catalog-title")).to_have_value("")
        expect(page.locator("#catalog-songs th[aria-sort=ascending]")).to_have_text(
            "Artist"
        )
        control(page, "results-view-problems").click()
        expect(control(page, "problems-filter")).to_have_value("")
        expect(control(page, "problems-divider")).to_have_attribute(
            "aria-valuenow", "50"
        )
        expect(control(page, "problem-details-status")).to_contain_text(
            "Select a catalog problem"
        )
        data = page.request.get(f"{ADMIN}/catalog-problems").json()
        assert {p["problem_type"] for p in data["problems"]} == {
            "duplicate_recording",
            "invalid_media",
            "invalid_metadata",
        }
        tracks = page.request.get(f"{ADMIN}/catalog").json()["tracks"]
        assert {t["relative_path"] for t in tracks} == {
            "Moved/Mira - Aurora.mp3",
            "Original/Nova - Echo.mp3",
            "New/Nova - Echo.mp3",
            "New/Ora - Skyline.mp3",
        }
        control(page, "catalog-tab").click()
        page.locator("#catalog-songs tbody tr").filter(has_text="Skyline").click()
        control(page, "preview-catalog-song").click()
        expect(control(preview, "preview-title")).to_have_text("Skyline")
        assert (
            preview.locator("audio").evaluate("(audio) => audio.currentSrc")
            != old_source
        )
        preview.close()
        assert history_and_settings(database) == (prior_history, prior_settings)

        control(page, "playlists-tab").click()
        expect(control(page, "playlist-count")).to_have_text("(0)")
        control(page, "portable-file").set_input_files(export)
        expect(control(page, "portable-review")).to_be_visible()
        control(page, "portable-missing").click()
        expect(control(page, "portable-issues-table")).to_contain_text("Fading")
        control(page, "portable-close-issues").click()
        control(page, "portable-ambiguous").click()
        page.get_by_role("radio", name="Original/Nova - Echo.mp3").check()
        control(page, "portable-done-matches").click()
        expect(control(page, "portable-summary")).to_contain_text(
            "1 manually resolved direct membership"
        )
        control(page, "portable-confirm").click()
        expect(control(page, "portable-results-notice")).to_contain_text(
            "Playlist import completed."
        )
        control(page, "portable-close-results").click()
        expect(control(page, "playlist-count")).to_have_text("(3)")
        listings = page.request.get(PLAYLISTS).json()["playlists"]
        ids = {
            entry["playlist"]["name"]: entry["playlist"]["playlist_id"]
            for entry in listings
        }
        by_path = {track["relative_path"]: track["track_id"] for track in tracks}
        for name, expected_tracks, expected_children in (
            (
                "Rebuild Mix",
                [by_path["Moved/Mira - Aurora.mp3"]],
                [ids["Rebuild Middle"]],
            ),
            ("Rebuild Middle", [], [ids["Rebuild Leaf"]]),
            ("Rebuild Leaf", [by_path["Original/Nova - Echo.mp3"]], []),
        ):
            restored = page.request.get(f"{PLAYLISTS}/{ids[name]}").json()
            assert restored["direct_track_ids"] == expected_tracks
            assert restored["direct_child_playlist_ids"] == expected_children
        assert not page_errors, page_errors

    finish_game(browser, url)
    assert history_and_settings(database, old_game[0]) == (
        prior_history,
        prior_settings,
    )
    with connect(database) as connection:
        assert connection.execute(
            "SELECT COUNT(*) FROM completed_games"
        ).fetchone() == (2,)
        recorded = connection.execute(
            """
            SELECT title, outcome, awarded_points FROM completed_game_deck_entries
            WHERE game_id <> ? ORDER BY title
        """,
            (old_game[0],),
        ).fetchall()
        assert [row[0] for row in recorded] == ["Aurora", "Echo"]
        assert (
            sum(
                outcome == "completed" and points > 0 for _, outcome, points in recorded
            )
            == 1
        )


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--screenshots", required=True, type=Path)
    arguments = parser.parse_args()
    arguments.screenshots.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="wst-rebuild-firefox-") as folder:
        root = Path(folder)
        prepare(root)
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            port = listener.getsockname()[1]
        command = [
            "-m",
            "tools.prepare_rebuild_acceptance",
            "serve",
            str(root),
            "--port",
            str(port),
        ]
        with (
            sync_playwright() as playwright,
            server(root, port, arguments=command) as url,
        ):
            browser = launch_firefox(playwright.firefox)
            try:
                run_workflow(browser, url, root, arguments.screenshots)
            finally:
                browser.close()
    print(
        "PASS Firefox rebuild and integrated export, changes, import review, gameplay, and history"
    )


if __name__ == "__main__":
    main()
