"""Exercise the protected player with real MP3s in disposable browser profiles."""

import argparse
import base64
import hashlib
import os
import signal
import ssl
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from cryptography.x509 import load_pem_x509_certificate
from firefox_runner import launch_firefox
from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[2]
ACTIONS = """
window.actions = {};
if (navigator.mediaSession) {
  window.states = [];
  const session = navigator.mediaSession;
  const state = Object.getOwnPropertyDescriptor(Object.getPrototypeOf(session), 'playbackState');
  Object.defineProperty(session, 'playbackState', {
    get() { return state.get.call(this); },
    set(value) { states.push(value); state.set.call(this, value); }
  });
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
    lrp = page.get_by_role("radio", name="LRP (Least Recently Played)", exact=True)
    with page.expect_response(
        lambda r: r.url.endswith("/api/player/preferences") and r.request.method == "PATCH"
    ) as saved:
        lrp.check()
    assert saved.value.ok
    queue = cursor(page)["queue"]
    assert queue["mode"] == "lrh"
    page.reload()
    expect(lrp).to_be_checked()
    assert cursor(page)["queue"] == queue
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
    page.evaluate("if (window.states) states.length = 0")
    page.click("#toggle")
    title.to_have_text("Nightfall")
    status.to_have_text("Queue finished")
    if page.evaluate("!!navigator.mediaSession"):
        states = page.evaluate("window.states")
        assert states.count("playing") >= 2 and states[-1] == "none", states
        assert set(states[:-1]) == {"playing"}, states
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
    with page.expect_response("**/preferences"):
        page.uncheck("#skip")
    page.click("#account")
    page.click("text=Sign out")
    page.click("text=Sam")
    expect(page.locator("#listener")).to_have_text("Sam")
    title.to_have_text("Choose music")
    expect(page.locator("#skip")).to_be_checked()
    select(page, "collection", "Coast")
    expect(page.locator("#liked")).to_have_attribute("aria-pressed", "false")
    count(page, 1, 0)
    page.click("#account")
    expect(page.locator("#admin")).to_be_hidden()
    expect(page.locator("#administrator")).to_be_hidden()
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
    page.check("#skip")
    page.click("#repeat")
    select(page, "search", "Quiet Miles", "quiet")
    page.click("#disliked")
    expect(page.locator("#disliked")).to_have_attribute("aria-pressed", "true")
    page.wait_for_function("audio.readyState > 0")
    seek(page, 4.5)
    page.click("#toggle")
    status.to_contain_text("No playable")
    assert page.evaluate("audio.paused")
    # An outstanding Repeat All refresh must not undo a later order choice.
    select(page, "search", "Nightfall", "night")
    held = []
    page.route("**/api/player/source?*", lambda route: held.append(route), times=1)
    with page.expect_request("**/api/player/source?*"):
        page.click("#next")
    status.to_have_text("Refreshing source…")
    page.check("#shuffle")
    held.pop().continue_()
    expect(page.locator("#count")).to_have_text("1 of 2")
    expect(page.locator("#shuffle")).to_be_checked()
    assert cursor(page)["queue"]["mode"] == "shuffle"
    assert page.evaluate("audio.paused")
    page.check("#sequential")
    select(page, "search", "Quiet Miles", "quiet")
    # A stale player tab must not replace the new tab's credit or cursor.
    second = context.new_page()
    second.goto(origin + "/player")
    expect(second.locator("#title")).to_have_text("Quiet Miles")
    select(second, "collection", "Shorts")
    expect(page.locator("#reason")).to_contain_text("Another tab")
    second.close()
    context.clear_cookies()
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


def credit_warnings(browser, origin):
    """A new queue must not inherit an unrelated play failure."""
    context = browser.new_context(ignore_https_errors=True)
    page = context.new_page()
    page.set_default_timeout(8000)
    page.goto(origin)
    page.click("text=Alex")
    warning = expect(page.locator("#credit-notice"))
    # Hold the first two submissions until the test chooses which pass is active.
    page.evaluate("""() => {
        const send = window.fetch;
        let remaining = 2;
        window.fetch = (url, init) => {
            if (!String(url).endsWith('/plays') || remaining-- <= 0) return send(url, init);
            return new Promise(resolve => {
                window.rejectPlay = () => {
                    delete window.rejectPlay;
                    resolve(new Response(null, {status: 422}));
                };
            });
        };
    }""")

    def start():
        select(page, "collection", "Big Band Favorites")
        page.click("#next")
        expect(page.locator("#title")).to_have_text("In the Mood")
        warning.to_be_empty()
        page.click("#toggle")

    start()
    page.wait_for_function("!!window.rejectPlay")
    page.evaluate("rejectPlay()")
    warning.to_have_text("This play could not be saved.")
    page.click("#toggle")
    warning.to_have_text("This play could not be saved.")
    start()
    page.wait_for_function("!!window.rejectPlay")
    page.click("#toggle")
    start()
    page.evaluate("rejectPlay()")
    warning.to_have_text("An earlier play could not be saved.")
    page.route("**/rating", lambda route: route.fulfill(status=503))
    page.click("#liked")
    expect(page.locator("#notice")).to_contain_text("Rating could not be saved")
    warning.to_be_empty()
    expect(page.locator("#notice")).to_contain_text("Rating could not be saved")
    assert not page.evaluate("audio.paused")
    context.close()
    print("Current, stale and delayed play warnings passed", flush=True)


def presentation(browser, origin, screenshots):
    """Check actual controls and layout without depending on device emulation."""
    context = browser.new_context(ignore_https_errors=True, has_touch=True)
    page = context.new_page()
    page.set_default_timeout(8000)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    if screenshots:
        screenshots.mkdir(parents=True, exist_ok=True)

    def capture(name):
        if screenshots:
            page.screenshot(path=screenshots / (name + ".png"), full_page=True)

    def check_layout():
        issues = page.evaluate("""() => {
          const problems = [];
          const open = document.querySelector('dialog[open]');
          const frame = document.documentElement;
          if (frame.scrollWidth > innerWidth) problems.push('horizontal scroll');
          if (open && (open.getBoundingClientRect().bottom > innerHeight || open.scrollWidth > open.clientWidth))
            problems.push('dialog overflow');
          const root = open || document.getElementById('app');
          for (const el of root.querySelectorAll('button, a, label, #seek, #query')) {
            if (!el.getClientRects().length) continue;
            const r = el.getBoundingClientRect();
            if (r.left < 0 || r.right > innerWidth || r.width < 44 || r.height < 44
                || el.scrollWidth > el.clientWidth + 1 || el.scrollHeight > el.clientHeight + 1)
              problems.push([el.id || el.textContent, r.toJSON()]);
          }
          return problems;
        }""")
        assert not issues, (page.viewport_size, issues)

    page.goto(origin)
    page.get_by_text("Alex").click()
    expect(page.locator("#app")).to_be_visible()
    label = page.get_by_title("Least Recently Played", exact=True)
    expect(label.get_by_role("radio", name="LRP (Least Recently Played)", exact=True)).to_be_visible()
    expect(label).to_have_text("LRP (Least Recently Played)")
    assert page.locator("[action='/auth/switch']").count() == 0
    assert page.evaluate("isSecureContext && !navigator.serviceWorker.controller")
    if browser.browser_type.name == "chromium":
        client = context.new_cdp_session(page)
        manifest = client.send("Page.getAppManifest")
        assert not manifest["errors"], manifest["errors"]
        assert manifest["url"] == origin + "/static/player.webmanifest"
    # Check the full raster against the Android maskable safe circle.
    assert page.evaluate("""async () => {
      const png = new Image();
      png.src = '/static/player-maskable.png';
      await png.decode();
      const canvas = document.createElement('canvas');
      canvas.width = canvas.height = png.width;
      const ctx = canvas.getContext('2d');
      ctx.drawImage(png, 0, 0);
      const {data} = ctx.getImageData(0, 0, png.width, png.height);
      let gold = 0;
      for (let i=0; i<data.length; i+=4) {
        if (data[i+3] !== 255) return false;
        if (data[i] === 255 && data[i+1] === 209 && data[i+2] === 102) gold++;
        if (data[i] === 20 && data[i+1] === 43 && data[i+2] === 89) continue;
        const x = (i/4 % png.width) + .5 - png.width/2;
        const y = Math.floor(i/4 / png.width) + .5 - png.width/2;
        if (Math.hypot(x,y) > png.width * .4) return false;
      }
      return gold > 20000;
    }""")
    select(page, "collection", "Big Band Favorites")
    page.get_by_role("button", name="Next", exact=True).tap()
    expect(page.locator("#title")).to_have_text("In the Mood")
    page.wait_for_function("audio.readyState > 0")
    seek(page, 84)
    for width, height, shot in [
        (320, 568, None),
        (360, 640, "compact"),
        (380, 670, None),
        (412, 915, "mobile"),
        (448, 998, None),
        (600, 960, None),
        (768, 1024, "tablet"),
        (1366, 900, "desktop-main"),
        (1920, 1080, None),
        (640, 360, None),
        (915, 412, "landscape"),
        (412, 780, None),
    ]:
        page.set_viewport_size({"width": width, "height": height})
        check_layout()
        if shot:
            capture(shot)
    page.get_by_role("button", name="Play", exact=True).tap()
    expect(page.locator("#status")).to_have_text("Playing")
    expect(page.locator("#toggle")).to_have_accessible_name("Pause")
    capture("mobile-playback")
    page.get_by_role("button", name="Pause", exact=True).tap()
    page.locator("#seek").press("ArrowRight")
    assert float(page.locator("#seek").input_value()) > 84
    page.get_by_role("button", name="Account").tap()
    expect(page.locator("#administrator")).to_be_visible()
    expect(page.locator("#admin")).to_be_visible()
    check_layout()
    capture("account")
    page.keyboard.press("Escape")
    expect(page.locator("#account")).to_be_focused()
    artist = page.get_by_role("button", name="Artist", exact=True)
    artist.press("Enter")
    expect(page.locator(".alphabet button")).to_have_count(27)
    expect(page.get_by_role("button", name="Z", exact=True)).to_be_disabled()
    check_layout()
    capture("artist-index")
    page.get_by_role("button", name="G", exact=True).press("Enter")
    expect(page.locator("#results button")).to_be_focused()
    page.locator("#back").press("Enter")
    expect(page.get_by_role("button", name="G", exact=True)).to_be_focused()
    page.keyboard.press("Escape")
    expect(artist).to_be_focused()
    page.click("[data-source=search]")
    expect(page.locator("#query")).to_be_focused()
    page.fill("#query", "night")
    expect(page.locator("#results small")).to_have_count(2)
    check_layout()
    capture("long-search")
    page.set_viewport_size({"width": 320, "height": 480})
    page.fill("#query", "a")
    expect(page.locator("#results small").first).to_be_visible()
    assert page.locator("#results").evaluate("e => e.scrollHeight > e.clientHeight")
    page.locator("#results button").last.focus()
    expect(page.get_by_text("Cancel")).to_be_in_viewport()
    check_layout()
    page.keyboard.press("Escape")
    select(page, "collection", "Late Night Jazz")
    expect(page.locator("#title")).to_contain_text("Promenade")
    check_layout()
    page.set_viewport_size({"width": 412, "height": 915})
    capture("long-names")
    page.set_viewport_size({"width": 844, "height": 390})
    page.click("[data-source=artist]")
    expect(page.locator(".alphabet button")).to_have_count(27)
    check_layout()
    page.keyboard.press("Escape")
    assert not errors, errors
    context.close()
    print(
        "Manifest, maskable safe area, responsive layout, touch, focus and navigation passed",
        flush=True,
    )


def installed_player(chromium, origin, screenshots):
    """Use Chromium's actual installer with its own temporary desktop and profile."""
    # The app opens a separate window. Trust this one run's ephemeral TLS key
    # in that browser process, including before Playwright attaches to it.
    certificate = ssl.get_server_certificate(("127.0.0.1", urlsplit(origin).port))
    public_key = load_pem_x509_certificate(certificate.encode()).public_key()
    spki = public_key.public_bytes(Encoding.DER, PublicFormat.SubjectPublicKeyInfo)
    pin = base64.b64encode(hashlib.sha256(spki).digest()).decode()
    with TemporaryDirectory(prefix="wst-pwa-") as home:
        environment = dict(
            os.environ,
            HOME=home,
            XDG_DATA_HOME=home + "/data",
            XDG_CONFIG_HOME=home + "/config",
            XDG_CACHE_HOME=home + "/cache",
            XDG_RUNTIME_DIR=home,
            DBUS_SESSION_BUS_ADDRESS="disabled:",
        )
        with chromium.launch_persistent_context(
            home + "/profile",
            channel="chromium",
            headless=True,
            no_viewport=True,
            args=["--ignore-certificate-errors-spki-list=" + pin],
            env=environment,
        ) as profile:
            page = profile.pages[0]
            page.goto(origin)
            page.click("text=Alex")
            select(page, "collection", "Big Band Favorites")
            page.click("#next")
            expect(page.locator("#title")).to_have_text("In the Mood")
            page.wait_for_function("audio.readyState > 0")
            seek(page, 84)
            client = profile.new_cdp_session(page)
            assert not client.send("Page.getInstallabilityErrors")[
                "installabilityErrors"
            ]
            app_id = {"manifestId": origin + "/player"}
            client.send("PWA.install", app_id)
            try:
                # Desktop CDP can default to opening the installed app in a tab.
                client.send(
                    "PWA.changeAppUserSettings", {**app_id, "displayMode": "standalone"}
                )
                with profile.expect_page(timeout=10000) as launched:
                    client.send("PWA.launch", app_id)
                window = launched.value
                expect(window.locator("#listener")).to_have_text("Alex")
                window.wait_for_function(
                    "matchMedia('(display-mode: standalone)').matches"
                )
                window.wait_for_function(
                    "audio.paused && Math.abs(audio.currentTime - 84) < 1"
                )
                window.click("#toggle")
                window.wait_for_function("!audio.paused && audio.currentTime > 85")
                if screenshots:
                    window.screenshot(
                        path=screenshots / "installed.png", full_page=True
                    )
                window.click("#toggle")
                window.click("#account")
                window.click("text=Sign out")
                window.click("text=Sam")
                expect(window.locator("#title")).to_have_text("Choose music")
                expect(window.locator("#listener")).to_have_text("Sam")
            finally:
                client.send("PWA.uninstall", app_id)
    print(
        "Chromium install, standalone launch, resume, playback, sign-out and uninstall passed",
        flush=True,
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--screenshots", type=Path)
    parser.add_argument("--browser", choices=["firefox", "chromium"])
    parser.add_argument("--presentation-only", action="store_true")
    parser.add_argument(
        "--install",
        action="store_true",
        help="Also install in an isolated Chromium profile",
    )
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
                        output = args.screenshots / name if args.screenshots else None
                        presentation(browser, origin, output)
                        if not args.presentation_only:
                            exercise(browser, origin, output)
                            credit_warnings(browser, origin)
                    finally:
                        browser.close()
                    if args.install and name == "chromium":
                        installed_player(pw.chromium, origin, output)
                finally:
                    server.send_signal(signal.SIGINT)
                    server.wait(timeout=15)


if __name__ == "__main__":
    main()
