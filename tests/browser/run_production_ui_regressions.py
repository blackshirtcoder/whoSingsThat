"""Run the production UI fixture with native Firefox keyboard and touch input."""

from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from playwright.sync_api import Page, expect, sync_playwright


class FixtureHandler(SimpleHTTPRequestHandler):
    def translate_path(self, path: str) -> str:
        if path.startswith("/static/"):
            path = f"/src/who_sings_that/web{path}"
        return super().translate_path(path)

    def log_message(self, format: str, *args: object) -> None:
        pass


def check_discard(page: Page, url: str, activation: str) -> None:
    page.goto(f"{url}?keyboard")
    results = page.locator("#results")
    expect(results).to_have_text("Ready for keyboard input")
    trigger = page.get_by_role("button", name="Discard Game")
    dialog = page.get_by_role("dialog", name="Discard This Game?")
    back = dialog.get_by_role("button", name="Go Back")
    discard = dialog.get_by_role("button", name="Discard Game")

    trigger.focus()
    page.keyboard.press("Enter")
    expect(back).to_be_focused()
    page.keyboard.press("Enter")
    expect(dialog).to_be_hidden()
    expect(trigger).to_be_focused()
    expect(page.locator("#controls-view")).to_be_visible()
    expect(page.locator("#playlist-options :checked")).to_have_value("99")

    page.keyboard.press("Enter")
    page.keyboard.press("Shift+Tab")
    expect(discard).to_be_focused()
    page.keyboard.press("Tab")
    expect(back).to_be_focused()
    page.keyboard.press("Tab")
    expect(discard).to_be_focused()
    page.keyboard.press("Shift+Tab")
    expect(back).to_be_focused()
    page.keyboard.press("Tab")
    page.keyboard.press("Escape")
    expect(dialog).to_be_hidden()
    expect(trigger).to_be_focused()
    expect(page.locator("#controls-view")).to_be_visible()
    expect(page.locator("#playlist-options :checked")).to_have_value("99")

    if activation == "tap":
        trigger.tap()
        back.tap()
        expect(trigger).to_be_focused()
        trigger.tap()
        discard.tap()
    else:
        page.keyboard.press("Enter")
        page.keyboard.press("Tab")
        expect(discard).to_be_focused()
        page.keyboard.press(activation)
    expect(results).to_have_class("pass")


def check_invitation(page: Page, url: str) -> None:
    page.goto(f"{url}?invitation")
    results = page.locator("#results")
    expect(results).to_have_text("Ready for invitation input")
    trigger = page.get_by_role("button", name="Invite Players")
    dialog = page.get_by_role("dialog", name="Invite Players")
    close = dialog.get_by_role("button", name="Close")

    trigger.focus()
    for activation, dismissal in [
        ("Enter", "Escape"),
        ("Space", "Enter"),
        ("Enter", "Space"),
    ]:
        page.keyboard.press(activation)
        expect(dialog).to_be_visible()
        expect(dialog.get_by_role("img")).to_be_visible()
        expect(dialog.get_by_text("http://steve.local:8000/")).to_be_visible()
        expect(dialog.get_by_role("link")).to_have_count(0)
        expect(close).to_be_focused()
        for key in ("Tab", "Shift+Tab"):
            page.keyboard.press(key)
            expect(close).to_be_focused()
        page.keyboard.press(dismissal)
        expect(dialog).to_be_hidden()
        expect(trigger).to_be_focused()

    page.evaluate("window.finishInvitationTest()")
    expect(results).to_have_class("pass")


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    handler = partial(FixtureHandler, directory=str(root))
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        url = f"http://127.0.0.1:{server.server_port}/tests/browser/production-ui-regressions.html"
        try:
            with sync_playwright() as playwright:
                browser = playwright.firefox.launch()
                for width, height in [(1280, 800), (360, 640)]:
                    page = browser.new_page(viewport={"width": width, "height": height})
                    check_invitation(page, url)
                    print(f"PASS {width}×{height} Firefox (invitation)")
                    page.close()
                    activations = ["Enter", "Space"]
                    if width == 360:
                        activations.append("tap")
                    for activation in activations:
                        page = browser.new_page(
                            viewport={"width": width, "height": height},
                            has_touch=activation == "tap",
                        )
                        check_discard(page, url, activation)
                        print(f"PASS {width}×{height} Firefox ({activation})")
                        page.close()
                browser.close()
        finally:
            server.shutdown()
            thread.join()


if __name__ == "__main__":
    main()
