"""Exercise the protected player with real MP3s in disposable browser profiles."""

import argparse
import signal
import subprocess
from pathlib import Path

from firefox_runner import launch_firefox
from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[2]
ACTIONS = """
window.actions = {};
if (navigator.mediaSession) {
  const original = navigator.mediaSession.setActionHandler.bind(navigator.mediaSession);
  navigator.mediaSession.setActionHandler = (name, handler) => {
    actions[name] = handler;
    original(name, handler);
  };
}
"""


def select(page, kind, name, query=None):
    page.click(f"[data-source={kind}]")
    if query:
        page.fill("#query", query)
    page.locator("#results button").filter(has_text=name).first.click()
    expect(page.locator("#browse")).to_be_hidden()


def seek(page, position):
    page.locator("#seek").evaluate(
        """(e,v) => {
      e.value = v;
      for (const type of ['input','change']) e.dispatchEvent(new Event(type));
    }""",
        position,
    )
    page.wait_for_function("!audio.seeking && audio.readyState > 0")


def cursor(page):
    return page.evaluate("""async () => {
      const me = await (await fetch('/api/player/me')).json();
      const key = 'wst.player.v1.' + me.id;
      return {...JSON.parse(localStorage[key]), queue:JSON.parse(localStorage[key+'.queue'])};
    }""")


def count(page, track, number):
    for _ in range(30):
        actual = page.evaluate(
            """async id => (await (await fetch('/api/player/tracks/'+id)).json()).play_count""",
            track,
        )
        if actual == number:
            return
        page.wait_for_timeout(200)
    raise AssertionError((track, actual, number))


def exercise(browser, origin, screenshots):
    if screenshots:
        screenshots.mkdir(parents=True, exist_ok=True)
    context = browser.new_context(ignore_https_errors=True)
    context.add_init_script(ACTIONS)
    page = context.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.set_default_timeout(8000)
    page.goto(origin)
    page.click("text=Alex")
    expect(page.locator("#listener")).to_have_text("Alex")
    title = expect(page.locator("#title"))
    status = expect(page.locator("#status"))
    title.to_have_text("Choose music")
    expect(page.locator("#sequential")).to_be_checked()
    expect(page.locator("#skip")).to_be_checked()
    select(page, "playlist", "Road Trip")
    expect(page.locator("#count")).to_have_text("1 of 4")
    if screenshots:
        page.screenshot(path=screenshots / "desktop.png")
    page.click("#toggle")
    status.to_have_text("Playing")
    page.click("[data-source=playlist]")
    page.click("text=Empty")
    expect(page.locator("#browse-message")).to_contain_text("No playable")
    page.click("text=Cancel")
    expect(page.locator("#source")).to_have_text("Road Trip")
    assert page.evaluate("!audio.paused")
    page.click("[data-source=artist]")
    expect(page.locator(".alphabet button")).to_have_count(27)
    page.get_by_role("button", name="#", exact=True).click()
    expect(page.locator("#results button")).to_have_text(["9 North"])
    page.click("#back")
    page.get_by_role("button", name="E", exact=True).click()
    expect(page.locator("#results button")).to_have_text(["Elan", "Élan"])
    page.click("#results button:last-child")
    title.to_have_text("Blue Horizon")
    expect(page.locator("#count")).to_have_text("1 of 3")
    assert page.evaluate("audio.paused")
    page.set_viewport_size({"width": 390, "height": 844})
    page.click("[data-source=search]")
    page.fill("#query", "ELan")
    expect(page.locator("#results h3")).to_have_text(["Artists", "Songs"])
    expect(page.locator("#results button")).to_have_text(
        ["Elan", "Élan", "Élan9 North"]
    )
    if screenshots:
        page.screenshot(path=screenshots / "search.png")
    page.click("#results button:first-of-type")
    title.to_have_text("Quiet Miles")
    select(page, "search", "Café Lights", "CAFE")
    title.to_have_text("Café Lights")
    expect(page.locator("#count")).to_have_text("1 of 2")
    assert page.evaluate("audio.paused")
    page.click("#disliked")
    expect(page.locator("#disliked")).to_have_attribute("aria-pressed", "true")
    select(page, "collection", "Coast")
    expect(page.locator("#count")).to_have_text("1 of 2")
    select(page, "search", "Café Lights", "cafe")
    title.to_have_text("Café Lights")
    page.click("#disliked")
    expect(page.locator("#disliked")).to_have_attribute("aria-pressed", "false")
    select(page, "collection", "Coast")
    expect(page.locator("#count")).to_have_text("1 of 3")
    print("Sources and search passed", flush=True)
    page.click("#toggle")
    status.to_have_text("Playing")
    page.click("#liked")
    expect(page.locator("#liked")).to_have_attribute("aria-pressed", "true")
    page.wait_for_function("audio.currentTime > 1")
    if screenshots:
        page.screenshot(path=screenshots / "playing.png")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.click("[data-source=artist]")
    page.click("text=Cancel")
    assert page.evaluate("!audio.paused && audio.currentTime > 1")
    page.click("#disliked")
    expect(page.locator("#disliked")).to_have_attribute("aria-pressed", "true")
    page.click("#liked")
    expect(page.locator("#liked")).to_have_attribute("aria-pressed", "true")
    page.check("#shuffle")
    assert page.evaluate("!audio.paused && audio.currentTime > 1")
    page.wait_for_function("audio.currentTime > 3.4")
    count(page, 1, 1)
    page.click("#toggle")
    status.to_have_text("Paused")
    before = cursor(page)
    assert before["event"]["credit"], before
    page.evaluate("""fetch('/api/player/preferences',{method:'PATCH',
        headers:{'Content-Type':'application/json'},body:'{"ordering":"lrh"}'}).then(r=>r.ok)""")
    page.reload()
    page.wait_for_function("audio.paused && audio.currentTime > 3")
    expect(page.locator("#shuffle")).to_be_checked()
    after = cursor(page)
    assert before["queue"] == after["queue"] and before["event"] == after["event"]
    page.click("#previous")
    page.wait_for_function("audio.currentTime < .1")
    assert cursor(page)["event"]["uuid"] == before["event"]["uuid"]
    page.check("#lrh")
    assert cursor(page)["queue"]["mode"] == "lrh"
    page.check("#sequential")
    page.click("#next")
    title.to_have_text("Café Lights")
    assert page.evaluate("audio.paused")
    page.click("#previous")
    title.to_have_text("Blue Horizon")
    assert cursor(page)["event"]["uuid"] != before["event"]["uuid"]
    if page.evaluate("!!navigator.mediaSession"):
        page.evaluate("actions.play()")
        status.to_have_text("Playing")
        page.evaluate("actions.seekto({seekTime: 5})")
        page.wait_for_function("audio.currentTime >= 5 && !audio.seeking")
        page.evaluate("actions.pause()")
        status.to_have_text("Paused")
        page.evaluate("actions.nexttrack()")
        title.to_have_text("Café Lights")
        page.evaluate("actions.previoustrack()")
        title.to_have_text("Blue Horizon")
    print("Controls, credit and resume passed", flush=True)
    select(page, "collection", "Shorts")
    page.click("#toggle")
    title.to_have_text("Nightfall")
    status.to_have_text("Queue finished")
    count(page, 6, 1)
    count(page, 7, 1)
    expect(page.locator("#next")).to_be_disabled()
    page.click("#repeat")
    select(page, "search", "Nightfall", "night")
    expect(page.locator("#count")).to_have_text("1 of 1")
    page.click("#toggle")
    title.to_have_text("Daybreak")
    expect(page.locator("#count")).to_have_text("1 of 2")
    page.click("#repeat")
    expect(page.locator("#repeat")).to_have_text("Repeat One")
    count(page, 6, 3)
    page.click("#next")
    title.to_have_text("Nightfall")
    page.click("#toggle")
    page.click("#repeat")
    expect(page.locator("#repeat")).to_have_text("Repeat Off")
    select(page, "collection", "Coast")
    page.wait_for_function("audio.readyState > 0")
    seek(page, 11.5)
    page.click("#toggle")
    title.to_have_text("Café Lights")
    page.click("#toggle")
    count(page, 1, 1)
    print("Repeat, advancement and seek exclusion passed", flush=True)

    # Suppress one acknowledged response. Both submissions must be identical.
    bodies = []

    def lost(route):
        bodies.append(route.request.post_data_json)
        if len(bodies) == 1:
            assert route.fetch().ok
            route.abort()
        else:
            route.continue_()

    page.route("**/tracks/1/plays", lost)
    select(page, "collection", "Coast")
    page.click("#toggle")
    count(page, 1, 2)
    with page.expect_response("**/tracks/1/plays"):
        page.evaluate("dispatchEvent(new Event('online'))")
    page.click("#toggle")
    count(page, 1, 2)
    assert len(bodies) == 2 and bodies[0] == bodies[1]
    page.unroute("**/tracks/1/plays")
    page.click("#account")
    with page.expect_response("**/preferences"):
        page.uncheck("#skip")
    page.click("text=Switch account")
    page.click("text=Sam")
    expect(page.locator("#listener")).to_have_text("Sam")
    title.to_have_text("Choose music")
    expect(page.locator("#skip")).to_be_checked()
    select(page, "collection", "Coast")
    expect(page.locator("#liked")).to_have_attribute("aria-pressed", "false")
    count(page, 1, 0)
    page.click("#account")
    page.click("text=Sign out")
    page.click("text=Alex")
    title.to_have_text("Blue Horizon")
    expect(page.locator("#skip")).not_to_be_checked()
    assert cursor(page)["event"]["credit"] == bodies[0]["occurrence"]
    assert page.evaluate("audio.paused")
    other = browser.new_context(ignore_https_errors=True)
    fresh = other.new_page()
    fresh.goto(origin)
    fresh.click("text=Alex")
    expect(fresh.locator("#app")).to_be_visible()
    expect(fresh.locator("#title")).to_have_text("Choose music")
    other.close()
    print("Lost response, switching and isolation passed", flush=True)

    select(page, "collection", "Unavailable")
    status.to_contain_text("unavailable")
    page.click("#toggle")
    status.to_contain_text("unavailable")
    title.to_have_text("Lost Signal")

    # A temporary media error after progress must retry from that position.
    select(page, "collection", "Coast")
    page.click("#toggle")
    page.wait_for_function("audio.currentTime > 1.3")
    page.evaluate("""() => {
        Object.defineProperty(audio, 'error', {configurable:true, value:{code:2}});
        audio.dispatchEvent(new Event('error'));
        delete audio.error;
    }""")
    status.to_contain_text("Retrying")
    interrupted = cursor(page)
    assert interrupted["position"] > 0.5
    page.evaluate("dispatchEvent(new Event('online'))")
    status.to_have_text("Playing")
    page.wait_for_function(
        "n => !audio.seeking && audio.currentTime > n", arg=interrupted["position"]
    )
    assert cursor(page)["event"]["uuid"] == interrupted["event"]["uuid"]
    title.to_have_text("Blue Horizon")
    page.click("#toggle")
    page.evaluate("dispatchEvent(new Event('online'))")
    assert page.evaluate("audio.paused")
    page.route("**/rating", lambda route: route.fulfill(status=503))
    page.click("#disliked")
    expect(page.locator("#notice")).to_contain_text("could not be saved")
    expect(page.locator("#liked")).to_have_attribute("aria-pressed", "true")
    page.unroute("**/rating")
    context.clear_cookies()
    page.click("[data-source=artist]")
    expect(page.locator("#login")).to_be_visible()
    expect(page.locator("#app")).to_be_hidden()
    page.click("text=Return to sign in")
    page.click("text=Alex")
    title.to_have_text("Blue Horizon")
    print("Recovery passed", flush=True)
    # All disliked at a Repeat All boundary. No implicit replay or loop.
    page.click("#account")
    page.check("#skip")
    page.click("text=Close")
    page.click("#repeat")
    select(page, "search", "Quiet Miles", "quiet")
    page.click("#disliked")
    expect(page.locator("#disliked")).to_have_attribute("aria-pressed", "true")
    page.wait_for_function("audio.readyState > 0")
    seek(page, 4.5)
    page.click("#toggle")
    status.to_contain_text("No playable")
    assert page.evaluate("audio.paused")
    # A stale player tab must not replace the new tab's credit or cursor.
    second = context.new_page()
    second.goto(origin + "/player")
    expect(second.locator("#title")).to_have_text("Quiet Miles")
    select(second, "collection", "Shorts")
    expect(page.locator("#reason")).to_contain_text("Another tab")
    second.close()
    page.goto(origin)
    page.evaluate("Object.keys(localStorage).forEach(key => localStorage[key]='{')")
    page.click("text=Alex")
    expect(page.locator("#storage")).to_contain_text("unavailable")
    title.to_have_text("Choose music")
    print(
        "Missing media, interrupted request, authentication and corrupt storage passed",
        flush=True,
    )
    assert not errors, errors
    context.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--screenshots", type=Path)
    parser.add_argument("--browser", choices=["firefox", "chromium"])
    args = parser.parse_args()
    with sync_playwright() as pw:
        for name in ["firefox", "chromium"]:
            if args.browser and args.browser != name:
                continue
            with subprocess.Popen(
                [
                    ROOT / ".venv/bin/python",
                    "-u",
                    ROOT / "tests/browser/player_fixture.py",
                ],
                stdout=subprocess.PIPE,
                text=True,
            ) as server:
                try:
                    origin = server.stdout.readline().strip()
                    assert origin.startswith("https://127.0.0.1:")
                    browser = (
                        launch_firefox(pw.firefox)
                        if name == "firefox"
                        else pw.chromium.launch()
                    )
                    print(name, browser.version, flush=True)
                    try:
                        exercise(
                            browser,
                            origin,
                            args.screenshots / name if args.screenshots else None,
                        )
                    finally:
                        browser.close()
                finally:
                    server.send_signal(signal.SIGINT)
                    server.wait(timeout=15)


if __name__ == "__main__":
    main()
