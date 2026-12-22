"""Exercise audio ordering and cleanup on a live server with isolated media."""

import json
import socket
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from firefox_runner import launch_firefox
from playwright.sync_api import Page, expect, sync_playwright
from run_live_lifecycle import (
    APP_PYTHON,
    ROOT,
    SEED,
    button,
    capture,
    confirm_output,
    connect,
    identify,
    server,
)


def enter_room(page: Page, url: str, name: str, action: str) -> None:
    page.goto(url)
    connect(page)
    identify(page, name)
    button(page, action).click()
    expect(page.locator("#lobby-view")).to_be_visible()


def check_spoken_phrase(page: Page) -> None:
    button(page, "Controls").click()
    page.locator("#music-toggle").click()
    heard = button(page, "I Heard It")
    expect(heard).to_be_enabled()
    audio = page.locator("#output-check-audio")
    first = audio.element_handle()
    button(page, "Play Again").click()
    assert first is not None
    assert first.evaluate(
        "(audio) => !audio.isConnected && audio.paused && !audio.hasAttribute('src')"
    )
    expect(heard).to_be_enabled()
    audio.evaluate("""audio => {
        audio.dataset.ended = String(audio.ended);
        audio.addEventListener("ended", () => { audio.dataset.ended = "true"; }, { once: true });
    }""")
    heard.click()
    expect(page.locator("#music-status")).to_have_text("Ready")
    expect(audio).to_have_attribute("data-ended", "true")
    assert audio.evaluate(
        "(audio) => audio.ended && audio.currentTime >= audio.duration"
    )

    button(page, "Test Speaker").click()
    expect(heard).to_be_enabled()
    button(page, "Cancel").click()
    assert audio.evaluate("(audio) => audio.paused && audio.currentTime === 0")
    expect(page.locator("#music-status")).to_have_text("Ready")
    button(page, "Back to Lobby").click()


def configure_game(host: Page) -> None:
    button(host, "Controls").click()
    button(host, "Playback Settings").click()
    host.locator("#settings-offset").fill("0")
    host.locator("#settings-duration").fill("7")
    button(host, "Save Settings").click()
    host.locator(".playlist-choice").filter(has_text="Nested Songs").locator(
        "input"
    ).click()
    button(host, "Back to Lobby").click()
    button(host, "Start Game").click()
    expect(button(host, "Play Song")).to_be_enabled()


def check_corrupt_recording(browser, url: str) -> None:
    with browser.new_page() as host:
        frames = capture(host)
        enter_room(host, url, "Host", "Create Game")
        confirm_output(host, lobby=True)
        configure_game(host)
        button(host, "Play Song").click()
        skip = button(host, "Skip This Song")
        expect(skip).to_be_enabled(timeout=10000)
        assert any(frame["type"] == "prepare_audio" for frame in frames)
        assert all(frame["type"] != "play_audio" for frame in frames)
        skip.click()
        expect(button(host, "Finish Game")).to_be_enabled()


def check_disable_order(browser, url: str, *, play_first: bool) -> None:
    host, guest = browser.new_page(), browser.new_page()
    held = []
    disable_results = []
    host_frames, guest_frames = capture(host), capture(guest)

    def intercept(client):
        wire = client.connect_to_server()
        disable_id = None

        def outgoing(raw):
            nonlocal disable_id
            record = json.loads(raw)
            if (
                record["type"] == "set_audio_preference"
                and not record["payload"]["audio_enabled"]
            ):
                disable_id = record["request_id"]
                if play_first:
                    held.append(raw)
                    return
            wire.send(raw)

        def incoming(raw):
            record = json.loads(raw)
            if record["type"] == "prepare_audio" and held:
                # The server has already captured its preparation targets.
                wire.send(held.pop())
            if (
                disable_id
                and record["type"] == "result"
                and record["request_id"] == disable_id
            ):
                disable_results.append(record)
            client.send(raw)

        client.on_message(outgoing)
        wire.on_message(incoming)

    guest.route_web_socket("**/ws", intercept)
    try:
        enter_room(host, url, "Host", "Create Game")
        enter_room(guest, url, "Contestant", "Join Game")
        if play_first:
            check_spoken_phrase(guest)
        else:
            confirm_output(host, lobby=True)
            confirm_output(guest, lobby=True)
        configure_game(host)

        button(guest, "Controls").click()
        guest.locator("#music-toggle").click()
        if play_first:
            expect(guest.locator("#music-toggle")).to_be_disabled()
            assert len(held) == 1
        else:
            expect(guest.locator("#music-status")).to_have_text("Off")
            expect(guest.locator("#music-toggle")).to_be_enabled()
            assert disable_results[-1]["ok"]
        button(host, "Play Song").click()
        player = guest if play_first else host
        player.wait_for_function("""() => {
            const audio = document.querySelector("#mystery-audio");
            return audio.currentSrc.includes("/media/") && !audio.paused && audio.currentTime > 0;
        }""")
        expect(host.get_by_role("heading", name="Song Playing")).to_be_visible()

        def audio_frames(frames):
            return [
                record["type"]
                for record in frames
                if record["type"] in {"prepare_audio", "play_audio"}
            ]

        if play_first:
            assert disable_results[-1]["error"]["code"] == "illegal_state"
            assert audio_frames(guest_frames) == ["prepare_audio", "play_audio"]
            assert not audio_frames(host_frames)
        else:
            assert audio_frames(host_frames) == ["prepare_audio", "play_audio"]
            assert not audio_frames(guest_frames)
        assert all(
            record.get("payload", {}).get("event") != "audio_preparation_failed"
            for record in host_frames
        )
    finally:
        guest.context.close()
        host.context.close()


def expose_production_app(page: Page) -> None:
    page.route(
        "**/static/production.js?v=33",
        lambda route: route.fulfill(
            content_type="application/javascript",
            body="""import { ProductionApp } from "./production-ui.js?v=33";
        window.testApp = new ProductionApp();
        window.testApp.start();""",
        ),
    )


def check_late_disable(browser, url: str, boundary: str) -> None:
    host = browser.new_page()
    guest_context = browser.new_context()
    guest = guest_context.new_page()
    expose_production_app(guest)
    try:
        enter_room(host, url, "Host", "Create Game")
        enter_room(guest, url, "Contestant", "Join Game")
        confirm_output(guest, lobby=True)
        guest.evaluate("""() => {
            const { output, player } = window.testApp;
            const send = output.sendCommand;
            const disable = output.disable.bind(output);
            const reset = player.reset.bind(player);
            window.audioResets = 0;
            output.disable = () => window.disableFinished = disable();
            player.reset = (...args) => { window.audioResets++; reset(...args); };
            output.sendCommand = async (type, payload) => {
                const result = await send(type, payload);
                if (type === "set_audio_preference" && !payload.audio_enabled) {
                    output.sendCommand = send;
                    await new Promise(resolve => { window.deliverDisable = resolve; });
                }
                return result;
            };
        }""")
        button(guest, "Controls").click()
        guest.locator("#music-toggle").click()
        guest.wait_for_function("() => typeof window.deliverDisable === 'function'")

        if boundary == "Change Player":
            # Send the valid command directly to exercise a projection arriving
            # while the UI's output controls are busy.
            guest.evaluate("""() => window.testApp.socket.sendCommand(
                "change_player", { display_name: "Replacement" }
            )""")
            expect(guest.locator("#participant-list")).to_contain_text("Replacement")
        elif boundary == "new game":
            button(host, "Controls").click()
            host.locator("#discard-game").click()
            host.locator("#confirm-action").click()
            button(host, "Create Game").click()
            button(guest, "Join Game").click()
        elif boundary == "socket replacement":
            newer = guest.context.new_page()
            newer.goto(url)
            connect(newer)
            expect(newer.locator("#lobby-view")).to_be_visible()
            expect(guest.locator("#connection-view")).to_be_visible()
        else:
            guest.evaluate("() => window.testApp.socket.disconnect()")
            expect(guest.locator("#connection-view")).to_be_visible()
            if boundary == "reconnect":
                connect(guest)
                expect(guest.locator("#lobby-view")).to_be_visible()

        if boundary not in {"disconnect", "socket replacement"}:
            confirm_output(guest, lobby=True)
        result = guest.evaluate("""async () => {
            const { player, output } = window.testApp;
            const before = window.audioResets;
            const capability = player.status.browserAudioUsable;
            window.deliverDisable();
            const accepted = await window.disableFinished;
            return { accepted, resets: window.audioResets - before,
                     capability, after: player.status.browserAudioUsable, pending: output.pending };
        }""")
        expected = boundary not in {"disconnect", "socket replacement"}
        assert result == {
            "accepted": False,
            "resets": 0,
            "capability": expected,
            "after": expected,
            "pending": False,
        }, result
    finally:
        guest.context.close()
        host.context.close()


def check_diagnostic(browser, url: str) -> None:
    page = browser.new_page()
    page.add_init_script("""{
        const play = HTMLMediaElement.prototype.play;
        let toneAttempts = 0;
        window.unlockRejections = [];
        window.addEventListener("unhandledrejection", e => window.unlockRejections.push(e.reason.message));
        HTMLMediaElement.prototype.play = function (...args) {
            if (this.src.startsWith("blob:")) {
                toneAttempts++;
                if (toneAttempts === 1) {
                    return Promise.reject(new DOMException("Controlled playback failure", "NotAllowedError"));
                }
                if (toneAttempts === 2) {
                    return new Promise((resolve, reject) => { window.rejectOldUnlock = reject; });
                }
            }
            return play.apply(this, args);
        };
    }""")
    try:
        page.goto(url + "audio-test")
        button(page, "Connect to Game").click()
        page.locator("#display-name").fill("Diagnostic player")
        button(page, "Create Game").click()
        expect(page.locator("#game-state")).to_have_text("lobby")
        button(page, "Enable Local Audio").click()
        expect(page.locator("#audio-state")).to_have_text("failed")
        expect(page.locator("#audio-detail")).to_have_text(
            "Controlled playback failure"
        )
        button(page, "Enable Local Audio").click()
        page.wait_for_function("() => typeof window.rejectOldUnlock === 'function'")
        button(page, "Enable Local Audio").click()
        expect(page.locator("#audio-capability")).to_have_text("true")
        page.evaluate(
            'window.rejectOldUnlock(new DOMException("Obsolete unlock", "AbortError"))'
        )
        # Observe beyond the abandoned evidence timer's original deadline.
        page.wait_for_timeout(2100)
        assert page.evaluate("window.unlockRejections") == []
        expect(page.locator("#error")).to_have_text("")
    finally:
        page.context.close()


def main() -> None:
    with (
        TemporaryDirectory(prefix="wst-audio-lifecycle-") as folder,
        sync_playwright() as playwright,
    ):
        root = Path(folder)
        music = root / "music"
        music.mkdir()
        subprocess.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-f",
                "lavfi",
                "-i",
                "sine=frequency=440:duration=12",
                "-c:a",
                "libmp3lame",
                str(music / "Artist - Song A.mp3"),
            ],
            check=True,
        )
        subprocess.run([str(APP_PYTHON), "-c", SEED, str(root)], cwd=ROOT, check=True)
        browser = launch_firefox(playwright.firefox)
        try:
            cases = [
                (
                    "disable before Play Song",
                    lambda url: check_disable_order(browser, url, play_first=False),
                ),
                (
                    "Play Song before disable and spoken speaker check",
                    lambda url: check_disable_order(browser, url, play_first=True),
                ),
                *[
                    (
                        f"late disable after {boundary}",
                        lambda url, boundary=boundary: check_late_disable(
                            browser, url, boundary
                        ),
                    )
                    for boundary in (
                        "disconnect",
                        "reconnect",
                        "Change Player",
                        "socket replacement",
                        "new game",
                    )
                ],
                (
                    "Audio Test failure and retry",
                    lambda url: check_diagnostic(browser, url),
                ),
            ]
            for label, run in cases:
                with socket.socket() as listener:
                    listener.bind(("127.0.0.1", 0))
                    port = listener.getsockname()[1]
                with server(root, port) as url:
                    run(url)
                print(f"PASS {label}", flush=True)

            # Leave catalog health intact and replace only the disposable recording.
            (music / "Artist - Song A.mp3").write_bytes(b"invalid MPEG data")
            with socket.socket() as listener:
                listener.bind(("127.0.0.1", 0))
                port = listener.getsockname()[1]
            with server(root, port) as url:
                check_corrupt_recording(browser, url)
            print("PASS corrupt recording reaches browser failure and explicit skip", flush=True)
        finally:
            browser.close()


if __name__ == "__main__":
    main()
