"""Run the production UI fixture with native Firefox keyboard and touch input."""

import json
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from playwright.sync_api import Browser, Page, WebSocketRoute, expect, sync_playwright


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
    back = dialog.get_by_role("button", name="Cancel")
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


def check_gameplay(browser: Browser, origin: str, width: int, height: int) -> None:
    page = browser.new_page(
        viewport={"width": width, "height": height}, has_touch=width == 360
    )
    commands: list[str] = []
    phase = "lobby"
    is_songmaster = True
    solo = False
    preparation_failed = False
    contestant_audio_ready = False
    audio_enabled = False
    audio_usable = False
    displayed_song: dict | None = None
    deferred_play_result: dict | None = None
    deferred_buzz_result: dict | None = None
    eligible_to_buzz = False
    termination_reason = None
    long_name = "W" * 23 + "w"
    socket: WebSocketRoute

    def project(message_type: str) -> None:
        socket.send(
            json.dumps(
                {
                    "version": 1,
                    "type": message_type,
                    "request_id": None,
                    "payload": {
                        "active": True,
                        "game_session_id": "game",
                        "state": phase,
                        "songmaster_public_participant_id": "host",
                        "selected_playlist_ids": ["playlist"],
                        "scoreboard_order": ["host"]
                        if solo
                        else ["guest", "host", "third"],
                        "participants": [
                            {
                                "public_participant_id": "host",
                                "display_name": "hOST",
                                "committed_score": 0,
                                "connected": True,
                                "is_songmaster": True,
                            },
                            {
                                "public_participant_id": "guest",
                                "display_name": long_name,
                                "committed_score": 12,
                                "connected": not is_songmaster,
                            },
                            {
                                "public_participant_id": "third",
                                "display_name": "tHIRD",
                                "committed_score": 0,
                                "connected": True,
                                "music_output_ready": contestant_audio_ready,
                            },
                        ][: 1 if solo else 3],
                        "deck": {"original_size": 3},
                        "displayed_song": displayed_song,
                        "current_round": {
                            "has_played_song": displayed_song is not None,
                            "preparation_id": "sample-preparation",
                            "round_id": "actual-round",
                            "termination_reason": termination_reason,
                            "buzzer_public_participant_id": "host"
                            if termination_reason == "buzz"
                            else None,
                            "buzz_elapsed_seconds": 4.267
                            if termination_reason == "buzz"
                            else None,
                            "audio_preparation": {
                                "failure_acknowledgement_pending": preparation_failed,
                            },
                        },
                        "recipient": {
                            "public_participant_id": "host"
                            if is_songmaster
                            else "guest",
                            "is_songmaster": is_songmaster,
                            "audio_enabled": audio_enabled,
                            "browser_audio_usable": audio_usable,
                            "has_authoritative_connection": True,
                            "eligible_to_buzz": eligible_to_buzz,
                            "available_songmaster_operations": {
                                "lobby": ["start_game"],
                                "round_complete": ["play_song"],
                                "audio_preparing": [
                                    "acknowledge_audio_preparation_failure"
                                ]
                                if preparation_failed
                                else [],
                            }.get(phase, [])
                            if is_songmaster
                            else [],
                        },
                    },
                }
            )
        )

    def on_socket(route: WebSocketRoute) -> None:
        nonlocal socket
        socket = route

        def on_command(raw: str | bytes) -> None:
            nonlocal deferred_play_result, deferred_buzz_result, audio_enabled, audio_usable
            request = json.loads(raw)
            operation = request["type"]
            commands.append(operation)
            response = {
                "version": 1,
                "type": "result",
                "request_id": request["request_id"],
            }
            if operation == "establish_identity":
                response.update(ok=True, result={"browser_token": "token"})
            elif operation == "reconnect":
                response.update(ok=True, result={"game_session_id": "game"})
                project("state_snapshot")
            elif operation == "start_game" and commands.count("start_game") == 1:
                response.update(ok=False, error={"message": "Start rejected."})
            elif operation == "play_song" and commands.count("play_song") == 1:
                response.update(ok=False, error={"code": "no_valid_audio_target"})
            elif operation == "play_song":
                deferred_play_result = dict(
                    response, ok=True, result={"state": "audio_preparing"}
                )
                return
            elif operation == "acknowledge_audio_preparation_failure":
                assert request["payload"] == {"preparation_id": "sample-preparation"}
                response.update(ok=True, result={"state": "round_complete"})
            elif operation in {"set_audio_preference", "set_audio_capability"}:
                if operation == "set_audio_preference":
                    audio_enabled = request["payload"]["audio_enabled"]
                else:
                    audio_usable = request["payload"]["browser_audio_usable"]
                project("state_update")
                response.update(ok=True, result={})
            elif operation == "buzz":
                assert request["version"] == 1
                assert set(request) == {"version", "type", "request_id", "payload"}
                assert request["payload"] == {"round_id": "actual-round"}
                deferred_buzz_result = response
                return
            else:
                response.update(ok=True, result={})
            route.send(json.dumps(response))

        route.on_message(on_command)
        route.send(
            json.dumps(
                {
                    "version": 1,
                    "type": "transport_connected",
                    "result": {"connection_id": "connection"},
                }
            )
        )

    page.route_web_socket("**/ws", on_socket)
    page.add_init_script("""
        localStorage.setItem("wst.browserToken.v1", "token");
        localStorage.setItem("wst.gameSessionId.v1", "game");
    """)
    page.goto(f"{origin}/static/index.html")
    status = page.locator("header [role=status]")
    expect(status).to_have_text("Not connected")
    page.get_by_role("button", name="Connect to Game").click()
    expect(status).to_have_text("Connected")
    expect(status).to_have_css("color", "rgb(34, 197, 94)")
    panel = page.locator(".scoreboard")
    roster = panel.locator(".participant-list > li")
    connected_count = panel.locator("#participant-count")

    def check_roster(title: str) -> str:
        expect(panel).to_have_count(1)
        expect(panel.get_by_role("heading")).to_have_text(title)
        expect(panel.locator(".participant-list")).to_have_count(1)
        expect(connected_count).to_have_text("2 of 3 here")
        expect(roster).to_have_count(3)
        expect(roster.locator(".participant-name > span:first-child")).to_have_text(
            [long_name, "hOST", "tHIRD"]
        )
        expect(roster.locator(".participant-score")).to_have_text(
            ["12 pts", "0 pts", "0 pts"]
        )
        expect(roster.locator(".participant-role")).to_have_text(
            ["Contestant", "Songmaster", "Contestant"]
        )
        expect(roster.locator(".connection-state")).to_have_text(
            ["Disconnected", "Connected", "Connected"]
        )
        expect(roster.locator(".you-tag")).to_have_count(1)
        expect(roster.nth(1).get_by_text("YOU", exact=True)).to_be_visible()
        expect(roster.locator(".music-output-indicator")).to_have_count(0)
        expect(panel).to_have_css("border-left-width", "1px")
        expect(roster.first).to_have_css("border-top-width", "0px")
        expect(roster.nth(1)).to_have_css("border-top-width", "1px")
        for row in roster.all():
            expect(row).to_have_css("border-left-width", "0px")
            expect(row.locator(".connection-state")).to_be_visible()
            expect(row.locator(".participant-score")).to_have_css("text-align", "right")
        right_edges = roster.locator(".participant-score").evaluate_all(
            "scores => scores.map(score => score.getBoundingClientRect().right)"
        )
        assert max(right_edges) - min(right_edges) < 0.5, right_edges
        assert page.evaluate("document.documentElement.scrollWidth") == width
        return panel.locator(".participant-list").inner_html()

    lobby_rows = check_roster("Players")
    solo = True
    project("state_update")
    expect(roster).to_have_count(1)
    expect(connected_count).to_have_text("1 of 1 here")
    solo = False
    project("state_update")
    expect(roster).to_have_count(3)

    controls = page.get_by_role("button", name="Controls", exact=True)
    controls.focus()
    page.keyboard.press("Enter")
    back = page.locator("#back-to-game")
    expect(back).to_have_text("Back to Lobby")
    expect(back).to_be_focused()
    player_heading = page.get_by_role("heading", name="Player Controls")
    admin_heading = page.get_by_role("heading", name="Songmaster Controls")
    expect(player_heading).to_be_visible()
    expect(admin_heading).to_be_visible()
    assert page.evaluate("document.documentElement.scrollWidth") == width
    expect(page.get_by_role("button", name="Change Player")).to_be_disabled()
    expect(page.get_by_role("checkbox", name="Play Music on This Device")).not_to_be_checked()
    expect(page.get_by_role("checkbox", name="Interface Sounds")).to_be_checked()
    disconnect = page.get_by_role("button", name="Disconnect…")
    disconnect_dialog = page.get_by_role("dialog", name="Disconnect from Game?")
    disconnect.click()
    expect(disconnect_dialog.get_by_text("The game may assign another", exact=False)).to_be_visible()
    expect(disconnect_dialog.get_by_role("button", name="Cancel")).to_be_focused()
    page.keyboard.press("Escape")
    expect(disconnect_dialog).to_be_hidden()
    expect(disconnect).to_be_focused()
    expect(status).to_have_text("Connected")
    back.click()
    expect(controls).to_be_focused()
    start = page.get_by_role("button", name="Start Game")
    expect(start).to_be_enabled()
    expect(page.locator("#readiness-text")).to_have_text("Ready to start.")
    start.click()
    expect(page.get_by_role("alert")).to_have_text("Start rejected.")
    expect(page.get_by_role("heading", name="Game Lobby")).to_be_visible()
    start.click()
    expect(page.locator("#notice")).to_have_text("Game started.")
    expect(page.get_by_role("heading", name="Game Lobby")).to_be_visible()

    phase = "round_complete"
    project("state_update")
    ready = page.get_by_role("heading", name="Ready for First Song")
    expect(ready).to_be_visible()
    expect(page.locator("#displayed-song")).to_be_hidden()
    expect(page.locator("#game-setup")).to_be_hidden()
    expect(controls).to_be_visible()
    play_song = page.get_by_role("button", name="Play Song")
    expect(play_song).to_be_visible()
    page.mouse.move(0, 0)
    expect(play_song).to_have_css("background-color", "rgb(255, 209, 102)")
    buzzer = page.get_by_role("button", name="Buzz In!")
    expect(buzzer).to_be_visible()
    expect(buzzer).to_be_disabled()
    page.evaluate("document.querySelector('.buzz-button').click()")
    assert check_roster("Players and Scores") == lobby_rows
    expect(buzzer).to_have_css("min-height", "80px")
    assert buzzer.evaluate("""button => {
      const panel = button.parentElement;
      const style = getComputedStyle(panel);
      const contentWidth = panel.clientWidth
        - parseFloat(style.paddingLeft) - parseFloat(style.paddingRight);
      return Math.abs(button.offsetWidth - contentWidth) <= 1;
    }""")
    expect(page.locator("#music-toggle")).to_be_hidden()
    expect(page.locator("#disconnect")).to_be_hidden()
    panel_top = buzzer.evaluate("button => button.offsetTop")

    controls.click()
    expect(back).to_have_text("Back to Game")
    expect(page.get_by_role("button", name="Test Speaker")).to_be_disabled()
    for active_phase in ["audio_preparing", "playing", "awaiting_reveal", "scoring"]:
        phase = active_phase
        project("state_update")
        expect(back).to_be_hidden()
        expect(controls).to_be_hidden()
        expect(page.locator("#invite-players")).to_be_hidden()
        expect(page.locator("#lobby-title")).to_be_focused()
        expect(buzzer).to_be_disabled()
        active_top = buzzer.evaluate("button => button.offsetTop")
        assert abs(active_top - panel_top) <= 1, (active_phase, active_top, panel_top)
        phase = "round_complete"
        project("state_update")
        controls.click()
    back.click()

    play_song.click()
    no_target = page.get_by_role("dialog", name="No Music Output Ready")
    expect(no_target).to_contain_text("Enable and confirm music output")
    no_target.get_by_role("button", name="Understood").click()
    expect(play_song).to_be_focused()
    expect(ready).to_be_visible()
    contestant_audio_ready = True
    project("state_update")
    diamond = roster.nth(2).locator(".music-output-indicator")
    expect(diamond).to_be_visible()
    expect(diamond).to_have_css("color", "rgb(34, 197, 94)")
    expect(roster.locator(".music-output-indicator")).to_have_count(1)
    expect(play_song).to_be_enabled()
    play_song.click()
    expect(play_song).to_be_disabled()
    page.evaluate("document.querySelector('#play-song').click()")
    expect(ready).to_be_visible()
    assert deferred_play_result is not None
    socket.send(json.dumps(deferred_play_result))

    displayed_song = {
        "deck_position": 1,
        "artist": "Previous Artist",
        "title": "Previous Title",
    }
    phase = "audio_preparing"
    project("state_update")
    expect(page.get_by_role("heading", name="Preparing Audio")).to_be_visible()
    expect(page.locator("#song-answer")).to_have_text(
        "Previous Artist — Previous Title"
    )
    expect(play_song).to_be_hidden()
    skip = page.get_by_role("button", name="Skip This Song")
    expect(skip).to_be_hidden()
    preparation_failed = True
    project("state_update")
    expect(page.get_by_role("heading", name="Audio Prep Failed")).to_be_visible()
    expect(skip).to_be_visible()
    expect(page.locator("#song-answer")).to_have_text(
        "Previous Artist — Previous Title"
    )
    skip.click()
    expect(page.get_by_role("heading", name="Audio Prep Failed")).to_be_visible()
    preparation_failed = False
    phase = "round_complete"
    project("state_update")
    expect(play_song).to_be_visible()
    expect(page.locator("#song-answer")).to_have_text(
        "Previous Artist — Previous Title"
    )

    phase = "playing"
    project("state_update")
    expect(page.get_by_role("heading", name="Song Playing")).to_be_visible()
    expect(page.locator("#song-answer")).to_have_text("")
    expect(buzzer).to_be_disabled()
    expect(page.locator("#round-detail")).to_have_text(
        "You’re ineligible to buzz this round."
    )
    solo = width == 360
    eligible_to_buzz = True
    project("state_update")
    expect(buzzer).to_be_enabled()
    expect(buzzer).to_have_css("background-color", "rgb(255, 209, 102)")
    before_buzz = buzzer.bounding_box()
    if solo:
        buzzer.tap()
    else:
        buzzer.press("Space")
    expect(buzzer).to_be_disabled()
    expect(page.locator("#round-detail")).to_have_text("Sending buzz…")
    page.evaluate("document.querySelector('#buzz').click()")
    expect(page.locator("#buzz-winner")).to_have_text("")
    assert commands.count("buzz") == 1
    assert deferred_buzz_result is not None
    deferred_buzz_result.update(
        ok=True, result={"accepted": True, "state": "awaiting_reveal"}
    )
    socket.send(json.dumps(deferred_buzz_result))
    expect(buzzer).to_be_disabled()
    expect(page.locator("#buzz-winner")).to_have_text("")
    phase = "awaiting_reveal"
    termination_reason = "buzz"
    project("state_update")
    expect(page.locator("#buzz-winner")).to_have_text("hOST buzzed first!")
    expect(page.locator("#round-detail")).to_have_text("Buzz time: 4.27 seconds")
    expect(buzzer).to_be_disabled()
    after_buzz = buzzer.bounding_box()
    assert before_buzz is not None and after_buzz is not None
    for dimension in ["width", "height", "y"]:
        assert abs(before_buzz[dimension] - after_buzz[dimension]) <= 1
    expect(roster).to_have_count(1 if solo else 3)

    termination_reason = "playback_timeout"
    project("state_update")
    expect(page.get_by_role("heading", name="Waiting for Reveal")).to_be_visible()
    expect(page.locator("#buzz-winner")).to_have_text("")
    expect(page.locator("#round-detail")).to_have_text("The playback interval expired.")
    expect(page.locator("#song-answer")).to_have_text("")
    expect(page.get_by_role("button", name="Reveal Answer")).to_have_count(0)
    expect(buzzer).to_be_disabled()
    phase = "finished"
    project("state_update")
    expect(page.get_by_role("heading", name="Final Standings")).to_be_visible()
    expect(buzzer).to_be_hidden()
    expect(play_song).to_be_hidden()
    expect(page.locator("#lobby-toolbar")).to_be_hidden()
    displayed_song = None
    phase = "round_complete"
    project("state_update")

    solo = True
    project("state_update")
    expect(roster).to_have_count(1)
    expect(roster.first).to_contain_text("hOST")
    expect(connected_count).to_have_text("1 of 1 here")
    expect(buzzer).to_be_disabled()
    solo = False
    project("state_update")
    expect(roster).to_have_count(3)
    expect(connected_count).to_have_text("2 of 3 here")
    assert page.evaluate("document.documentElement.scrollWidth") == width

    is_songmaster = False
    with page.expect_event("load"):
        page.evaluate("location.reload()")
    expect(ready).to_be_visible()
    expect(page.locator("#invite-players")).to_be_hidden()
    expect(play_song).to_be_hidden()
    expect(buzzer).to_be_disabled()
    expect(roster.nth(0)).to_contain_text("12 pts")
    expect(connected_count).to_have_text("3 of 3 here")
    phase = "playing"
    project("state_update")
    expect(buzzer).to_be_enabled()
    buzzer.click()
    expect(buzzer).to_be_disabled()
    expect(page.locator("#round-detail")).to_have_text("Sending buzz…")
    socket.close(code=1012)
    expect(status).to_have_text("Reconnecting…")
    expect(buzzer).to_be_enabled()
    expect(page.get_by_role("alert")).to_be_hidden()
    phase = "round_complete"
    project("state_update")
    expect(ready).to_be_visible()
    assert commands == [
        "establish_identity",
        "reconnect",
        "start_game",
        "start_game",
        "play_song",
        "play_song",
        "acknowledge_audio_preparation_failure",
        "buzz",
        "establish_identity",
        "reconnect",
        "buzz",
        "establish_identity",
        "reconnect",
    ]
    controls.click()
    expect(player_heading).to_be_visible()
    expect(admin_heading).to_have_count(0)
    assert page.evaluate("document.documentElement.scrollWidth") == width
    expect(page.get_by_role("button", name="Change Player")).to_be_enabled()
    page.evaluate("""() => {
      const audio = document.querySelector("#output-check-audio");
      audio.play = () => {
        audio.dataset.gesture = String(navigator.userActivation.isActive);
        return Promise.resolve();
      };
    }""")
    music = page.get_by_role("checkbox", name="Play Music on This Device")
    expect(music).not_to_be_checked()
    music.click()
    heard = page.get_by_role("button", name="I Heard It")
    expect(heard).to_be_disabled()
    expect(page.locator("#output-check-audio")).to_have_attribute(
        "data-gesture", "true"
    )
    page.locator("#output-check-audio").dispatch_event("playing")
    heard.click()
    expect(heard).to_be_hidden()
    assert commands[-2:] == ["set_audio_preference", "set_audio_capability"]

    expect(music).to_be_checked()
    expect(page.locator("#music-status")).to_have_text("Ready")
    speaker = page.get_by_role("button", name="Test Speaker")
    speaker.click()
    expect(heard).to_be_disabled()
    page.get_by_role("dialog", name="Did you hear the chime?").get_by_role("button", name="Cancel").click()
    expect(page.locator("#music-status")).to_have_text("Ready")
    music.click()
    expect(music).not_to_be_checked()
    expect(page.locator("#music-status")).to_have_text("Off")
    assert commands[-2:] == ["set_audio_preference", "set_audio_capability"]

    music.click()
    phase = "audio_preparing"
    project("state_update")
    expect(page.get_by_role("dialog", name="Did you hear the chime?")).to_be_hidden()
    expect(page.locator("#lobby-title")).to_be_focused()
    assert commands[-2:] == ["set_audio_preference", "set_audio_capability"]
    phase = "round_complete"
    project("state_update")
    controls.click()
    toggle = page.get_by_role("checkbox", name="Interface Sounds")
    expect(toggle).to_be_checked()
    toggle.click()
    expect(toggle).not_to_be_checked()
    expect(music).not_to_be_checked()
    disconnect.click()
    expect(disconnect_dialog.get_by_text("any points you've earned", exact=False)).to_be_visible()
    expect(disconnect_dialog.get_by_text("may assign another", exact=False)).to_have_count(0)
    disconnect_dialog.get_by_role("button", name="Cancel").click()
    expect(status).to_have_text("Connected")
    disconnect.click()
    page.locator("#confirm-sheet").click(position={"x": 5, "y": 5})
    expect(disconnect_dialog).to_be_hidden()
    expect(status).to_have_text("Connected")
    disconnect.click()
    disconnect_dialog.get_by_role("button", name="Disconnect", exact=True).click()
    expect(status).to_have_text("Not connected")
    expect(page.get_by_role("button", name="Connect to Game")).to_be_focused()
    expect(back).to_be_hidden()
    page.close()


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
                    check_gameplay(
                        browser, f"http://127.0.0.1:{server.server_port}", width, height
                    )
                    print(f"PASS {width}×{height} Firefox (lobby and gameplay)")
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
