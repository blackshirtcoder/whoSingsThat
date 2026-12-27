"""Exercise the Playback and Scoring modal in Firefox against an isolated server."""

import socket
from argparse import ArgumentParser
from pathlib import Path
from tempfile import TemporaryDirectory

from firefox_runner import launch_firefox
from playwright.sync_api import Browser, Page, expect, sync_playwright
from run_live_lifecycle import button, connect, identify, server

from tools.prepare_playback_scoring_acceptance import prepare


def dismiss(dialog, name):
    dialog.get_by_role("button", name=name, exact=True).click()


def open_settings(page: Page):
    opener = page.get_by_role("button", name="Playback and Scoring", exact=True)
    opener.click()
    dialog = page.get_by_role("dialog", name="Playback and Scoring", exact=True)
    expect(dialog.get_by_label("Playback offset (seconds)", exact=True)).to_be_enabled()
    return opener, dialog


def workspace_state(page):
    return page.locator("#catalog-songs").evaluate("""(grid) => ({
      active: document.querySelector('nav [aria-current]').id,
      filter: document.querySelector('#catalog-artist').value,
      selected: [...grid.querySelectorAll('[aria-selected="true"]')].map(row => row.textContent),
      order: grid.querySelector('[aria-sort]').getAttribute('aria-sort'),
      scroll: grid.scrollTop,
      windowScroll: window.scrollY,
    })""")


def verify(browser: Browser, url: str, screenshots: Path):
    with (
        browser.new_page(viewport={"width": 1280, "height": 800}) as page,
        browser.new_page(viewport={"width": 640, "height": 480}) as other,
        browser.new_page() as songmaster,
    ):
        page.goto(f"{url}admin#catalog-workspace")
        expect(page.locator("#catalog-counts")).to_contain_text("48")
        page.locator("#catalog-artist").fill("Example")
        page.locator("#catalog-songs").get_by_role("button", name="Title", exact=True).click()
        page.locator("#catalog-songs tbody tr").nth(3).click()
        page.locator("#catalog-songs").evaluate("(grid) => { grid.scrollTop = 270; }")
        presentation = workspace_state(page)
        assert presentation["selected"] and presentation["scroll"] > 0

        opener, dialog = open_settings(page)
        offset = dialog.get_by_label("Playback offset (seconds)", exact=True)
        duration = dialog.get_by_label("Playback duration (seconds)", exact=True)
        multiplier = dialog.get_by_label("Maximum speed multiplier", exact=True)
        save = dialog.get_by_role("button", name="Save Settings")
        cancel = dialog.get_by_role("button", name="Cancel", exact=True)
        expect(offset).to_be_focused()
        expect(offset).to_have_value("30")
        expect(duration).to_have_value("30")
        expect(multiplier).to_have_value("3")
        neither = dialog.get_by_label("Neither points", exact=True)
        expect(neither).to_have_value("0")
        expect(save).to_be_disabled()
        page.screenshot(path=screenshots / "01-initial-dialog.png")

        # Tab wraps at both boundaries even with Save disabled.
        expect(dialog.locator("header button")).to_have_count(0)
        offset.focus()
        page.keyboard.press("Shift+Tab")
        expect(cancel).to_be_focused()
        page.keyboard.press("Tab")
        expect(offset).to_be_focused()
        page.keyboard.press("Escape")
        expect(dialog).to_be_hidden()
        expect(opener).to_be_focused()
        assert workspace_state(page) == presentation

        open_settings(page)
        confirmation = page.get_by_role("dialog", name="Unsaved Playback and Scoring Changes")
        offset.fill("4")
        expect(save).to_be_enabled()
        offset.fill("30")
        expect(save).to_be_disabled()
        offset.fill("4")
        for trigger in (cancel.click, lambda: page.keyboard.press("Escape")):
            trigger()
            expect(confirmation).to_be_visible()
            expect(confirmation.get_by_role("button", name="Keep Editing")).to_be_focused()
            dismiss(confirmation, "Keep Editing")
            expect(confirmation).to_be_hidden()
            expect(offset).to_have_value("4")
        cancel.click()
        dismiss(confirmation, "Discard Changes")
        expect(dialog).to_be_hidden()
        expect(opener).to_be_focused()
        assert workspace_state(page) == presentation

        open_settings(page)
        offset.fill("9")
        duration.fill("0")
        neither.fill("2")
        multiplier.fill("NaN")
        save.click()
        expect(dialog.get_by_role("status")).to_have_text("ERROR: Correct the highlighted settings and try again.")
        expect(duration).to_have_attribute("aria-invalid", "true")
        expect(duration).to_be_focused()
        expect(dialog.locator("#setting-playback-duration-seconds-error")).to_have_text(
            "Playback duration must be greater than zero."
        )
        expect(multiplier).to_have_attribute("aria-invalid", "true")
        expect(offset).to_have_value("9")
        page.screenshot(path=screenshots / "02-validation-feedback.png")

        songmaster.goto(url)
        connect(songmaster)
        identify(songmaster, "Fixture Songmaster")
        button(songmaster, "Create Game").click()
        button(songmaster, "Controls").click()
        button(songmaster, "Playback Settings").click()
        game_duration = songmaster.locator("#settings-duration")
        expect(game_duration).to_have_value("30")

        # Open a second real editor before the first save completes.
        other.goto(f"{url}admin")
        other_opener, other_dialog = open_settings(other)
        other_offset = other_dialog.get_by_label("Playback offset (seconds)", exact=True)
        other_offset.fill("12")
        duration.fill("24")
        multiplier.fill("2.125")
        save.click()
        expect(neither).to_have_attribute("aria-invalid", "true")
        expect(neither).to_be_focused()
        neither.fill("-12")
        page.route("**/api/admin/playback-scoring", lambda route: route.fulfill(
            status=500, json={"detail": {"message": "The administrative operation failed."}},
        ), times=1)
        save.click()
        expect(dialog.get_by_role("status")).to_have_text("ERROR: The administrative operation failed.")
        expect(duration).to_have_value("24")
        expect(multiplier).to_have_value("2.125")
        expect(save).to_be_enabled()
        save.click()
        expect(dialog).to_be_hidden()
        expect(opener).to_be_focused()
        expect(page.locator("#playback-scoring-feedback")).to_have_text(
            "SUCCESS: Playback and scoring settings saved."
        )
        assert workspace_state(page) == presentation
        page.screenshot(path=screenshots / "03-successful-save.png")

        expect(game_duration).to_have_value("30")
        button(songmaster, "Load Factory Defaults").click()
        expect(game_duration).to_have_value("24")
        expect(songmaster.locator("#settings-offset")).to_have_value("9")
        button(songmaster, "Cancel").click()
        button(songmaster, "Playback Settings").click()
        expect(game_duration).to_have_value("30")
        button(songmaster, "Load Factory Defaults").click()
        expect(game_duration).to_have_value("24")
        button(songmaster, "Save Settings").click()
        expect(songmaster.locator("#settings-form")).to_be_hidden()
        button(songmaster, "Playback Settings").click()
        expect(game_duration).to_have_value("24")


        dismiss(other_dialog, "Save Settings")
        expect(other_dialog.get_by_role("status")).to_contain_text("Reopen Playback and Scoring")
        expect(other_offset).to_have_value("12")
        dismiss(other_dialog, "Cancel")
        dismiss(other.get_by_role("dialog", name="Unsaved Playback and Scoring Changes"), "Discard Changes")
        expect(other_opener).to_be_focused()
        open_settings(other)
        expect(other_offset).to_have_value("9")
        expect(other_dialog.get_by_label("Neither points")).to_have_value("-12")
        expect(other_dialog.get_by_label("Maximum speed multiplier")).to_have_value("2.125")
        dismissal = other_dialog.get_by_role("button", name="Cancel", exact=True)
        expect(dismissal).to_be_in_viewport()
        dismissal.click()
        expect(other_dialog).to_be_hidden()


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--screenshots", required=True, type=Path)
    args = parser.parse_args()
    args.screenshots.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="wst-playback-scoring-browser-") as directory:
        root = Path(directory)
        prepare(root)
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            port = listener.getsockname()[1]
        with server(root, port) as url, sync_playwright() as playwright:
            browser = launch_firefox(playwright.firefox)
            verify(browser, url, args.screenshots)
            browser.close()
    print("Firefox Playback and Scoring regressions passed.")
