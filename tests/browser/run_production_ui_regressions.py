"""Run the production UI fixture with native Firefox keyboard and touch input."""

import json
import re
from decimal import Decimal
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from math import inf, nextafter
from pathlib import Path
from threading import Thread

from firefox_runner import launch_firefox
from playwright.sync_api import Browser, Page, WebSocketRoute, expect, sync_playwright

from who_sings_that.domain.scoring import (
    DEFAULT_SCORING_CONFIGURATION,
    ScoringConfiguration,
    scoring_curve,
    scoring_point_drops,
)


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
    trigger = page.get_by_role("button", name="Discard Game…", exact=True)
    dialog = page.get_by_role("dialog", name="Discard This Game?")
    back = dialog.get_by_role("button", name="Cancel")
    discard = dialog.get_by_role("button", name="Discard Game", exact=True)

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


def check_gameplay(
    browser: Browser, origin: str, width: int, height: int, configuration: ScoringConfiguration
) -> None:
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
    provisional_choice = None
    provisional_points = 0
    duration, plateau = 30, 10
    playback_elapsed = 0
    awarded_points = None
    deck_exhausted = False
    long_name = "W" * 23 + "w"
    socket: WebSocketRoute
    revision = 0

    maximum = configuration.maximum_score_multiplier
    bases = [configuration.artist_base_score, configuration.title_base_score, configuration.both_base_score]

    def project(message_type: str) -> None:
        nonlocal revision
        revision += 1
        fraction = Decimal(str(plateau)) / 100
        point_drops = (
            scoring_point_drops(duration, fraction, configuration) if phase == "playing" else None
        )
        socket.send(
            json.dumps(
                {
                    "version": 1,
                    "type": message_type,
                    "request_id": None,
                    "payload": {
                        "active": True,
                        "game_session_id": "game",
                        "previous_game_session_id": None,
                        "revision": revision,
                        "state": phase,
                        "songmaster_public_participant_id": "host",
                        "selected_playlist_ids": ["playlist"],
                        "settings": {
                            "playback_offset_seconds": 0,
                            "playback_duration_seconds": duration,
                            "speed_bonus_plateau_percent": str(plateau),
                        },
                        "scoring": scoring_curve(duration, fraction, configuration),
                        "playback_elapsed_seconds": playback_elapsed,
                        "scoreboard_order": ["host"]
                        if solo
                        else ["host", "guest", "third"]
                        if provisional_points > 12 or (awarded_points or 0) > 12
                        else ["guest", "host", "third"],
                        "participants": [
                            {
                                "public_participant_id": "host",
                                "display_name": "hOST",
                                "committed_score": awarded_points or 0,
                                "provisional_score": provisional_points,
                                "effective_score": (awarded_points or 0) + provisional_points,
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
                        "deck": {"original_size": 3, "exhausted": deck_exhausted},
                        "displayed_song": displayed_song,
                        "current_round": {
                            "has_played_song": displayed_song is not None,
                            "preparation_id": "sample-preparation",
                            "round_id": "actual-round",
                            "point_drops": point_drops,
                            "termination_reason": termination_reason,
                            "buzzer_public_participant_id": "host"
                            if termination_reason == "buzz"
                            else None,
                            "buzz_elapsed_seconds": 4.267
                            if termination_reason == "buzz"
                            else None,
                            "provisional_scoring_choice": provisional_choice,
                            "provisional_points": provisional_points,
                            "completed_result": {
                                "termination_reason": termination_reason,
                                "awarded_points": awarded_points,
                                "buzzer_public_participant_id": "host"
                                if termination_reason == "buzz"
                                else None,
                                "buzz_elapsed_seconds": 4.267
                                if termination_reason == "buzz"
                                else None,
                            }
                            if phase == "round_complete" and awarded_points is not None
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
                                "lobby": ["start_game", "cancel_game"],
                                "round_complete": ["finish_game" if deck_exhausted else "play_song", "cancel_game"],
                                "awaiting_reveal": ["reveal"],
                                "scoring": ["select_score", "accept_score"],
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
                response.update(ok=True, result={"browser_token": "token", "display_name": "Host"})
            elif operation == "resume_player":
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
            elif operation == "cancel_game":
                assert phase == "round_complete" and is_songmaster
                assert request["payload"] == {"game_session_id": "game"}
                response.update(ok=True, result={"accepted": True})
                route.send(json.dumps({
                    "version": 1,
                    "type": "state_update",
                    "request_id": None,
                    "payload": {"active": False, "state": "no_game", "game_session_id": "game", "revision": revision + 1},
                }))
                route.send(json.dumps({
                    "version": 1, "type": "game_discovery", "request_id": None,
                    "payload": {
                        "active_game_exists": False,
                        "state": "no_game",
                        "scoring": scoring_curve(30, Decimal("0.1"), configuration),
                    },
                }))
            elif operation == "reveal":
                assert request["payload"] == {"round_id": "actual-round"}
                response.update(ok=True, result={})
            elif operation in {"select_score", "accept_score"}:
                assert request["payload"]["round_id"] == "actual-round"
                assert request["payload"]["scoring_choice"] in {"artist", "title", "both", "neither"}
                response.update(ok=True, result={})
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
    panel = page.locator("#room-players")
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

    guide_button = page.get_by_role("button", name="Scoring Guide")
    guide = page.get_by_role("dialog", name="Scoring Guide")
    close_guide = guide.get_by_role("button", name="Close")

    def check_durations(plateau_label: str, ramp_label: str) -> None:
        expect(guide.locator("#guide-plateau-duration")).to_have_text(plateau_label)
        expect(guide.locator("#guide-ramp-duration")).to_have_text(ramp_label)

    lobby_rows = check_roster("Players and Scores")
    expect(guide_button).to_be_visible()
    heading = panel.get_by_role("heading")
    expect(guide_button).to_have_css("color", heading.evaluate("h => getComputedStyle(h).color"))
    heading_box = heading.bounding_box()
    guide_button_box = guide_button.bounding_box()
    count_box = connected_count.bounding_box()
    assert guide_button_box["width"] >= 44 and guide_button_box["height"] >= 44
    assert abs(heading_box["x"] + heading_box["width"] - guide_button_box["x"]) < 1
    assert guide_button_box["x"] + guide_button_box["width"] <= count_box["x"]
    before_guide = commands.copy()
    if width == 360:
        guide_button.tap()
    else:
        guide_button.press("Enter")
    expect(guide).to_be_visible()
    expect(close_guide).to_be_focused()
    expect(guide.locator("dt")).to_have_text(["Artist", "Title", "Both", "Neither"])
    expect(guide.locator("dd")).to_have_text([str(base) for base in [*bases, 0]])
    expect(guide.get_by_text("Score = Base × Multiplier", exact=True)).to_be_visible()
    check_durations("3.00s", "27.00s")
    duration = 37
    project("state_update")
    check_durations("3.70s", "33.30s")
    diagram = guide.get_by_role("img", name="Speed multiplier over playback time")
    expect(diagram).to_be_visible()
    assert diagram.bounding_box()["width"] >= 250
    multiplier_labels = diagram.locator(".scoring-multiplier-label")
    expect(multiplier_labels).to_have_text([f"{maximum.normalize()}×", "1×"])
    assert multiplier_labels.first.bounding_box()["height"] >= 16
    time_labels = diagram.locator(".scoring-time-label")
    guide_curve = diagram.locator(".scoring-curve-line")
    expect(time_labels).to_have_text(["0s (0%)", "3.7s (10%)", "37s (100%)"])
    expect(diagram.locator(".scoring-reference")).to_have_count(5)
    coordinates = [float(value) for value in guide_curve.get_attribute("d").split() if value not in {"M", "L"}]
    assert coordinates[:2] == [37, 13] and coordinates[3:] == [13, 286, 74]
    assert abs(coordinates[2] - 61.9) < 0.01
    assert guide.evaluate("dialog => dialog.scrollWidth === dialog.clientWidth")
    assert page.evaluate("document.documentElement.scrollWidth") == width
    plateau = 100
    project("state_update")
    check_durations("37.00s", "0.00s")
    expect(time_labels).to_have_text(["0s (0%)", "37s (100%)"])
    expect(multiplier_labels.first).to_be_visible()
    expect(guide_curve).to_have_attribute("d", "M 37 13 L 286 13 L 286 13")
    plateau = 0
    project("state_update")
    check_durations("0.00s", "37.00s")
    expect(time_labels).to_have_text(["0s (0%)", "37s (100%)"])
    expect(multiplier_labels.last).to_be_visible()
    expect(guide_curve).to_have_attribute("d", "M 37 13 L 37 13 L 286 74")
    plateau = 99.5
    project("state_update")
    expect(time_labels).to_have_text(["0s (0%)", "36.815s (99.5%)", "37s (100%)"])
    near_end, end = [time_labels.nth(index).bounding_box() for index in (1, 2)]
    assert near_end["y"] + near_end["height"] <= end["y"]
    plateau = 10
    project("state_update")
    page.keyboard.press("Tab")
    expect(close_guide).to_be_focused()
    page.keyboard.press("Escape")
    expect(guide).to_be_hidden()
    expect(guide_button).to_be_focused()
    guide_button.click()
    page.mouse.click(2, 2)
    expect(guide).to_be_hidden()
    expect(guide_button).to_be_focused()
    assert commands == before_guide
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
    discard = page.get_by_role("region", name="Game Administration").get_by_role(
        "button", name="Discard Game…", exact=True
    )
    expect(discard).to_be_visible()
    is_songmaster = False
    project("state_update")
    controls.click()
    expect(player_heading).to_be_visible()
    expect(discard).to_have_count(0)
    is_songmaster = True
    project("state_update")
    controls.click()
    expect(discard).to_be_visible()
    assert page.evaluate("document.documentElement.scrollWidth") == width
    expect(page.get_by_role("button", name="Change Player")).to_be_enabled()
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
    expect(discard).to_be_visible()
    expect(page.get_by_role("button", name="Test Speaker")).to_be_disabled()
    for active_phase in ["audio_preparing", "playing", "awaiting_reveal", "scoring"]:
        phase = active_phase
        project("state_update")
        expect(back).to_be_hidden()
        expect(controls).to_be_hidden()
        expect(discard).to_have_count(0)
        expect(page.locator("#invite-players")).to_be_hidden()
        expect(page.locator("#lobby-title")).to_be_focused()
        if active_phase == "scoring":
            expect(page.locator("#buzz")).to_be_hidden()
            expect(page.locator("#buzz")).to_be_disabled()
        else:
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
        "Previous Artist — Previous Title (----)"
    )
    expect(play_song).to_be_hidden()
    skip = page.get_by_role("button", name="Skip This Song")
    expect(skip).to_be_hidden()
    preparation_failed = True
    project("state_update")
    expect(page.get_by_role("heading", name="Audio Prep Failed")).to_be_visible()
    expect(skip).to_be_visible()
    expect(page.locator("#song-answer")).to_have_text(
        "Previous Artist — Previous Title (----)"
    )
    skip.click()
    expect(page.get_by_role("heading", name="Audio Prep Failed")).to_be_visible()
    preparation_failed = False
    phase = "round_complete"
    project("state_update")
    expect(play_song).to_be_visible()
    expect(page.locator("#song-answer")).to_have_text(
        "Previous Artist — Previous Title (----)"
    )

    phase = "playing"
    project("state_update")
    expect(page.get_by_role("heading", name="Song Playing")).to_be_visible()
    expect(page.locator("#song-answer")).to_have_text("")
    expect(buzzer).to_be_disabled()
    live = page.locator("#live-scoring")
    marker = live.locator("circle")
    preview_values = live.locator("dd")

    def check_marker_stopped() -> None:
        assert marker.evaluate("""async marker => {
            let mutated = false;
            const observer = new MutationObserver(() => { mutated = true; });
            observer.observe(marker, { attributes: true });
            for (let frame = 0; frame < 4; frame++) await new Promise(requestAnimationFrame);
            observer.disconnect();
            return !mutated;
        }""")

    expect(live).to_be_hidden()
    expect(page.locator("#round-detail")).to_have_text(
        "You’re ineligible to buzz this round."
    )
    solo = width == 360
    eligible_to_buzz = True
    project("state_update")
    expect(buzzer).to_be_enabled()
    expect(live).to_be_visible()
    expect(preview_values).to_have_text([
        *(str(int(base * maximum)) for base in bases),
        f"{maximum:.2f}×",
        re.compile(r"\d+\.\ds"),
    ])
    expect(marker).to_be_visible()
    assert marker.evaluate("""async marker => {
        const x = Number(marker.getAttribute("cx"));
        for (let frame = 0; frame < 4; frame++) await new Promise(requestAnimationFrame);
        return Number(marker.getAttribute("cx")) > x;
    }""")
    expect(buzzer).to_have_css("background-color", "rgb(255, 209, 102)")
    before_guide = commands.copy()
    guide_button.click()
    expect(close_guide).to_be_visible()
    assert live.locator(".scoring-curve-line").get_attribute("d") == guide_curve.get_attribute("d")
    close_guide.click()
    expect(guide_button).to_be_focused()
    expect(buzzer).to_be_enabled()
    assert commands == before_guide
    page.evaluate("window.scrollTo(0, 0)")
    before_buzz = buzzer.bounding_box()
    assert before_buzz["y"] >= 0 and before_buzz["y"] + before_buzz["height"] <= height
    assert before_buzz["height"] >= 44 and before_buzz["width"] >= 44
    if solo:
        buzzer.tap()
    else:
        buzzer.press("Space")
    expect(buzzer).to_be_disabled()
    expect(live).to_be_hidden()
    check_marker_stopped()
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
    expect(live).to_be_hidden()
    check_marker_stopped()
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

    reveal = page.get_by_role("button", name="Reveal Answer")
    expect(reveal).to_be_enabled()
    expect(page.locator("#song-answer")).to_have_text("")
    if width == 360:
        reveal.tap()
    else:
        reveal.press("Space")
    assert commands[-1] == "reveal"
    phase = "scoring"
    answer = "An Artist With a Long Name — A Song With a Long Title for Small Screens (----)"
    displayed_song = {
        "deck_position": 1,
        "artist": "An Artist With a Long Name",
        "title": "A Song With a Long Title for Small Screens",
    }
    project("state_update")
    expect(reveal).to_be_hidden()
    expect(page.locator("#song-answer")).to_have_text(answer)
    expect(page.locator("#buzz-winner")).to_have_text("hOST buzzed first!")
    expect(page.locator("#round-detail")).to_have_text("Buzz time: 4.27 seconds")
    accept = page.get_by_role("button", name="Accept Score")
    expect(accept).to_be_disabled()
    expect(page.get_by_role("radio")).to_have_count(4)
    provisional = roster.locator(".participant-provisional")
    expect(provisional).to_have_count(0)
    host_row = roster.filter(has=page.get_by_text("hOST", exact=True))
    host_score = host_row.locator(".participant-score")
    for label, choice, points in [
        ("Artist Only", "artist", 53),
        ("Title Only", "title", 53),
        ("Neither", "neither", 0),
        ("Both", "both", 160),
    ]:
        radio = page.get_by_role("radio", name=label, exact=True)
        expect(radio).not_to_be_checked()
        if width == 360:
            page.locator(".scoring-choices label").filter(has=radio).tap()
        else:
            radio.press("Space")
        assert commands[-1] == "select_score"
        expect(accept).to_be_disabled()
        provisional_choice, provisional_points = choice, points
        project("state_update")
        expect(radio).to_be_checked()
        expect(page.locator("#provisional-score")).to_have_text(f"Provisional score: {points} pts")
        expect(accept).to_be_enabled()
        expect(host_score).to_have_text(f"0 pts+{points} provisional")
        expect(provisional).to_have_count(1)
        expect(provisional).to_have_css("color", "rgb(255, 209, 102)")
    assert page.evaluate("document.documentElement.scrollWidth") == width
    for row in page.locator(".scoring-choices label").all():
        assert row.bounding_box()["height"] >= 44
    page.evaluate("window.scrollTo(0, 0)")
    accept_box = accept.bounding_box()
    assert accept_box is not None and accept_box["y"] + accept_box["height"] <= height
    expect(host_score).to_have_text("0 pts+160 provisional")

    is_songmaster = False
    project("state_update")
    expect(accept).to_be_hidden()
    expect(page.locator("#pending-score")).to_have_text("Provisional score: 160 pts")
    expect(page.locator("#song-answer")).to_have_text(answer)
    expect(host_score).to_have_text("0 pts+160 provisional")
    before_guide = commands.copy()
    guide_button.click()
    check_durations("3.70s", "33.30s")
    close_guide.click()
    expect(guide_button).to_be_focused()
    assert commands == before_guide
    with page.expect_event("load"):
        page.evaluate("location.reload()")
    connect = page.get_by_role("button", name="Connect to Game")
    expect(connect).to_be_visible()
    connect.click()
    expect(status).to_have_text("Connected")
    expect(host_score).to_have_text("0 pts+160 provisional")
    expect(accept).to_be_hidden()
    is_songmaster = True
    project("state_update")
    expect(page.get_by_role("radio", name="Both")).to_be_checked()
    expect(host_score).to_have_text("0 pts+160 provisional")
    accept.click()
    assert commands[-1] == "accept_score"
    phase = "round_complete"
    awarded_points, provisional_points, provisional_choice = provisional_points, 0, None
    project("state_update")
    expect(accept).to_be_hidden()
    expect(play_song).to_be_enabled()
    expect(page.locator("#song-answer")).to_have_text(answer)
    expect(page.locator("#round-detail")).to_contain_text("Awarded 160 pts.")
    expect(host_score).to_have_text("160 pts")
    expect(provisional).to_have_count(0)
    controls.click()
    expect(discard).to_be_visible()
    back.click()

    phase = "awaiting_reveal"
    displayed_song = {"deck_position": 2, "artist": None, "title": None}
    awarded_points = None
    termination_reason = "playback_timeout"
    project("state_update")
    expect(page.get_by_role("heading", name="Waiting for Reveal")).to_be_visible()
    expect(page.locator("#buzz-winner")).to_have_text("")
    expect(page.locator("#round-detail")).to_have_text("Nobody buzzed before time expired.")
    expect(page.locator("#song-answer")).to_have_text("")
    expect(reveal).to_be_enabled()
    expect(buzzer).to_be_disabled()
    reveal.click()
    assert commands[-1] == "reveal"
    phase = "round_complete"
    awarded_points = 0
    displayed_song = {"deck_position": 2, "artist": "Timeout Artist", "title": "Timeout Song"}
    project("state_update")
    expect(page.locator("#song-answer")).to_have_text("Timeout Artist — Timeout Song (----)")
    expect(page.locator("#round-detail")).to_contain_text("0 pts awarded.")
    expect(accept).to_be_hidden()
    controls.click()
    expect(discard).to_be_visible()
    back.click()
    deck_exhausted = True
    project("state_update")
    expect(page.get_by_role("button", name="Finish Game", exact=True)).to_be_enabled()
    expect(play_song).to_be_hidden()
    expect(page.locator("#song-position")).to_have_text("Song 2 of 3")
    controls.click()
    expect(discard).to_be_visible()
    discard_dialog = page.get_by_role("dialog", name="Discard This Game?")
    cancel_discard = discard_dialog.get_by_role("button", name="Cancel")
    confirm_discard = discard_dialog.get_by_role("button", name="Discard Game", exact=True)
    before_discard = commands.copy()
    discard.click()
    expect(cancel_discard).to_be_focused()
    page.mouse.move(0, 0)
    expect(cancel_discard).to_have_css("background-color", "rgb(255, 209, 102)")
    expect(confirm_discard).to_have_css("background-color", "rgb(161, 43, 54)")
    expect(confirm_discard).to_have_css("border-top-color", "rgb(229, 122, 132)")
    assert cancel_discard.bounding_box()["x"] < confirm_discard.bounding_box()["x"]
    cancel_discard.click()
    expect(discard_dialog).to_be_hidden()
    expect(discard).to_be_focused()
    assert commands == before_discard
    back.click()
    expect(page.locator("#song-answer")).to_have_text("Timeout Artist — Timeout Song (----)")
    expect(page.get_by_role("button", name="Finish Game", exact=True)).to_be_enabled()
    phase = "finished"
    project("state_update")
    expect(page.get_by_role("heading", name="Final Standings")).to_be_visible()
    expect(buzzer).to_be_hidden()
    expect(play_song).to_be_hidden()
    expect(page.locator("#lobby-toolbar")).to_be_hidden()
    displayed_song = None
    awarded_points = None
    deck_exhausted = False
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
    connect = page.get_by_role("button", name="Connect to Game")
    expect(connect).to_be_visible()
    connect.click()
    expect(ready).to_be_visible()
    expect(page.locator("#invite-players")).to_be_hidden()
    expect(play_song).to_be_hidden()
    expect(buzzer).to_be_disabled()
    expect(roster.nth(0)).to_contain_text("12 pts")
    expect(connected_count).to_have_text("3 of 3 here")
    phase = "playing"
    project("state_update")
    expect(buzzer).to_be_enabled()
    expect(live).to_be_visible()
    buzzer.click()
    expect(buzzer).to_be_disabled()
    expect(page.locator("#round-detail")).to_have_text("Sending buzz…")
    eligible_to_buzz = False
    socket.close(code=1012)
    expect(status).to_have_text("Reconnecting…")
    expect(live).to_be_hidden()
    check_marker_stopped()
    expect(page.get_by_role("heading", name="Song Playing")).to_be_visible()
    expect(buzzer).to_be_disabled()
    expect(live).to_be_hidden()
    eligible_to_buzz = True
    playback_elapsed = duration - 0.4
    project("state_update")
    expect(buzzer).to_be_enabled()
    expect(live).to_be_visible()
    page.emulate_media(reduced_motion="reduce")
    expect(marker).to_be_hidden()
    expect(preview_values).to_have_text(["—", "—", "—", "1.00×", "0.0s"])
    expect(marker).to_have_attribute("cx", "286")
    expect(marker).to_have_attribute("cy", "74")
    check_marker_stopped()
    expect(page.get_by_role("alert")).to_be_hidden()
    phase = "round_complete"
    project("state_update")
    expect(ready).to_be_visible()
    expect(live).to_be_hidden()
    assert commands == [
        "establish_identity",
        "resume_player",
        "start_game",
        "start_game",
        "play_song",
        "play_song",
        "acknowledge_audio_preparation_failure",
        "buzz",
        "reveal",
        "select_score",
        "select_score",
        "select_score",
        "select_score",
        "establish_identity",
        "resume_player",
        "accept_score",
        "reveal",
        "establish_identity",
        "resume_player",
        "buzz",
        "establish_identity",
        "resume_player",
    ]
    controls.click()
    expect(player_heading).to_be_visible()
    expect(admin_heading).to_have_count(0)
    expect(discard).to_have_count(0)
    assert page.evaluate("document.documentElement.scrollWidth") == width
    expect(page.get_by_role("button", name="Change Player")).to_be_enabled()
    page.evaluate("""() => {
      const play = HTMLMediaElement.prototype.play;
      HTMLMediaElement.prototype.play = function () {
        if (this.id !== "output-check-audio") return play.call(this);
        this.dataset.gesture = String(navigator.userActivation.isActive);
        return Promise.resolve();
      };
    }""")
    music = page.get_by_role("checkbox", name="Play Music on This Device")
    expect(music).not_to_be_checked()
    music.click()
    output_check = page.get_by_role("dialog", name="Did you hear the voice?")
    expect(output_check.get_by_text("Confirm only if you heard the entire phrase.")).to_be_visible()
    heard = output_check.get_by_role("button", name="I Heard It")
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
    output_check.get_by_role("button", name="Cancel").click()
    expect(page.locator("#music-status")).to_have_text("Ready")
    music.click()
    expect(music).not_to_be_checked()
    expect(page.locator("#music-status")).to_have_text("Off")
    assert commands[-2:] == ["set_audio_preference", "set_audio_capability"]

    music.click()
    phase = "audio_preparing"
    project("state_update")
    expect(output_check).to_be_hidden()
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

    is_songmaster = True
    deck_exhausted = True
    page.get_by_role("button", name="Connect to Game").click()
    expect(page.get_by_role("button", name="Finish Game", exact=True)).to_be_enabled()
    controls.click()
    before_discard = commands.copy()
    discard.click()
    expect(cancel_discard).to_be_focused()
    assert commands == before_discard
    confirm_discard.click()
    expect(discard_dialog).to_be_hidden()
    expect(page.get_by_role("heading", name="Create a New Game")).to_be_visible()
    expect(back).to_be_hidden()
    assert commands == [*before_discard, "cancel_game"]
    expect(page.locator("#finished-view")).to_be_hidden()
    expect(page.locator(".confetti")).to_have_count(0)
    idle_guide_button = page.get_by_role("button", name="Scoring Guide")
    idle_guide_button.click()
    expect(guide.locator("dd")).to_have_text([str(base) for base in [*bases, 0]])
    expect(multiplier_labels).to_have_text([f"{maximum.normalize()}×", "1×"])
    check_durations("3.00s", "27.00s")
    close_guide.click()
    expect(idle_guide_button).to_be_focused()
    page.close()


def check_final_results(browser: Browser, origin: str, width: int, height: int) -> None:
    cards = [
        ("finish_game", 1, 0, True),
        ("end_game", 2, 0, True),
        ("end_game", 2, 1, True),
        ("end_game", 2, 2, True),
        ("end_game", 3, 0, False),
        ("end_game", 0, 0, True),
    ]
    for operation, winner_count, member_index, sound_enabled in cards:
        check_result_case(
            browser, origin, width, height, operation, winner_count, member_index, sound_enabled
        )


def check_result_case(
    browser: Browser, origin: str, width: int, height: int,
    operation: str, winner_count: int, member_index: int, sound_enabled: bool,
) -> None:
    page = browser.new_page(
        viewport={"width": width, "height": height}, reduced_motion="reduce"
    )
    is_songmaster = member_index == 0
    phase = "round_complete" if operation == "finish_game" else "playing"
    commands: list = []
    names = ["sTEVE", "WWW" * 8, "PiXeL", "DisconnEcted"]
    standings = [
        {
            "public_participant_id": str(index),
            "display_name": name,
            "rank": 1 if winner_count == 0 or index < winner_count else winner_count + 1,
            "score": 60 if index < winner_count else 0,
        }
        for index, name in enumerate(names)
    ]
    connection: WebSocketRoute
    revision = 0

    def send(kind: str, **data) -> None:
        connection.send(json.dumps(dict(version=1, type=kind, request_id=None, **data)))

    def project(kind: str) -> None:
        nonlocal revision
        revision += 1
        operations = []
        if is_songmaster:
            operations = ["close_game"] if phase == "finished" else [operation]
        send(kind, payload={
            "active": phase != "no_game",
            "revision": revision,
            "game_session_id": "game",
            "previous_game_session_id": None,
            "state": phase,
            "deck": {"exhausted": operation == "finish_game"},
            "final_standings": standings if phase == "finished" else [],
            "participants": [
                dict(person, committed_score=person["score"], connected=index < 3,
                     is_songmaster=index == 0)
                for index, person in enumerate(standings)
            ],
            "recipient": {
                "public_participant_id": str(member_index),
                "is_songmaster": is_songmaster,
                "has_authoritative_connection": True,
                "available_songmaster_operations": operations,
            },
        })

    def on_socket(route: WebSocketRoute) -> None:
        nonlocal connection
        connection = route

        def on_command(raw: str | bytes) -> None:
            nonlocal phase
            request = json.loads(raw)
            command = request["type"]
            commands.append(command)
            result = {"accepted": True}
            if command == "establish_identity":
                result["browser_token"] = "token"
                result["display_name"] = "Player"
            if command == "resume_player":
                result["game_session_id"] = "game"
                project("state_snapshot")
            if command in {"finish_game", "end_game", "close_game"}:
                assert request["payload"] == {"game_session_id": "game"}
                if command != "close_game":
                    phase = "finished"
                    project("state_update")
            route.send(json.dumps({
                "version": 1, "type": "result", "request_id": request["request_id"],
                "ok": True, "result": result,
            }))

        route.on_message(on_command)
        send("transport_connected", result={"connection_id": "test"})

    page.route_web_socket("**/ws", on_socket)
    page.add_init_script(f"""
        localStorage.setItem("wst.browserToken.v1", "token");
        localStorage.setItem("wst.gameSessionId.v1", "game");
        localStorage.setItem("wst.uiSoundsEnabled.v1", "{str(sound_enabled).lower()}");
        window.cheers = 0;
        const fetchAsset = window.fetch;
        window.fetch = (...args) => {{
          if (String(args[0]).includes("winner-cheer.wav")) window.cheers++;
          return fetchAsset(...args);
        }};
        window.AudioContext = class {{
          state = "running";
          resume() {{ return Promise.resolve(); }}
          decodeAudioData() {{ return Promise.resolve({{}}); }}
          createBufferSource() {{ return {{ connect() {{}}, start() {{}} }}; }}
        }};
    """)
    page.goto(f"{origin}/static/index.html")
    page.get_by_role("button", name="Connect to Game").click()
    expect(page.locator("#lobby-view")).to_be_visible()
    if is_songmaster and operation == "end_game":
        trigger = page.get_by_role("button", name="End Game…", exact=True)
        expect(page.get_by_role("button", name="Controls", exact=True)).to_be_hidden()
        trigger.click()
        dialog = page.get_by_role("dialog", name="End This Game?")
        cancel = dialog.get_by_role("button", name="Cancel")
        confirm = dialog.get_by_role("button", name="End Game", exact=True)
        expect(cancel).to_be_focused()
        expect(dialog).to_contain_text("final standings will be saved")
        assert cancel.bounding_box()["x"] < confirm.bounding_box()["x"]
        cancel.click()
        expect(dialog).to_be_hidden()
        expect(trigger).to_be_focused()
        assert commands == ["establish_identity", "resume_player"]
        trigger.click()
        confirm.click()
    elif is_songmaster:
        page.get_by_role("button", name="Finish Game", exact=True).click()
    else:
        expect(page.get_by_role("button", name="End Game…", exact=True)).to_be_hidden()
        phase = "finished"
        project("state_update")
    final = page.locator("#finished-view")
    expect(final.get_by_role("heading", name="Game Over")).to_be_focused()
    expect(final.locator("#final-standings .participant-copy")).to_have_text(names)
    expect(final.locator("#final-standings .final-rank")).to_have_text(
        [f'#{standing["rank"]}' for standing in standings]
    )
    expect(final.locator(".trophy")).to_have_count(winner_count)
    expect(final.locator(".winner-panel")).to_have_count(min(winner_count, 2) if winner_count < 3 else 1)
    if winner_count == 2:
        panels = final.locator(".winner-panel")
        assert panels.first.bounding_box()["y"] == panels.last.bounding_box()["y"]
    assert page.evaluate("document.documentElement.scrollWidth") == width

    confetti = page.locator(".confetti")
    expected_cheers = int(member_index < winner_count and sound_enabled)
    if winner_count:
        expect(confetti).to_have_count(1)
        expect(confetti).to_have_css("pointer-events", "none")
        expect(confetti.locator("span")).to_have_count(70)
        assert 3800 <= confetti.evaluate(
            "(node) => Math.max(...node.getAnimations({subtree: true})"
            ".map(animation => animation.effect.getComputedTiming().endTime))"
        ) <= 6000
        project("state_update")
        expect(confetti).to_have_count(1)
        page.wait_for_function("(count) => window.cheers === count", arg=expected_cheers)
        # Check timed removal in one case at each viewport.
        if winner_count == 1:
            page.wait_for_timeout(4200)
            expect(confetti).to_have_count(1)
            expect(confetti).to_have_count(0, timeout=3000)
    else:
        page.evaluate("() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))")
        expect(confetti).to_have_count(0)
        assert page.evaluate("window.cheers") == 0

    if winner_count == 2 and member_index == 1:
        connection.close(code=1012)
        expect(page.locator("#connection-label")).to_have_text("Reconnecting…")
        expect(page.locator("#connection-label")).to_have_text("Connected")
        expect(final).to_be_visible()
        expect(confetti).to_have_count(0)
        assert page.evaluate("window.cheers") == expected_cheers

    with page.expect_event("load"):
        page.evaluate("location.reload()")
    connect = page.get_by_role("button", name="Connect to Game")
    expect(connect).to_be_visible()
    connect.click()
    expect(final).to_be_visible()
    expect(confetti).to_have_count(0)
    assert page.evaluate("window.cheers") == 0
    close_game = final.get_by_role("button", name="Close Game")
    if is_songmaster:
        close_game.click()
        expect(final).to_be_visible()
        assert commands[-1] == "close_game"
        phase = "no_game"
        project("state_update")
        expect(final).to_be_hidden()
        assert page.evaluate('localStorage.getItem("wst.browserToken.v1")') == "token"
    else:
        expect(close_game).to_be_hidden()
    page.close()


def check_exact_scoring_boundary(page: Page, url: str) -> None:
    page.goto(url)
    curve = scoring_point_drops(30, Decimal("0.1"))["both"]
    timestamps = [nextafter(25.5, -inf), 25.5, nextafter(25.5, inf)]
    points = page.evaluate(
        """async ([curve, timestamps]) => {
            const { previewPoints } = await import("/static/scoring-graph.js");
            return timestamps.map((elapsed) => previewPoints(curve, elapsed));
        }""",
        [curve, timestamps],
    )
    assert points == [80, 80, 79], points


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    handler = partial(FixtureHandler, directory=str(root))
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        url = f"http://127.0.0.1:{server.server_port}/tests/browser/production-ui-regressions.html"
        try:
            with sync_playwright() as playwright:
                browser = launch_firefox(playwright.firefox)
                page = browser.new_page()
                check_exact_scoring_boundary(page, url)
                page.close()
                print("PASS Firefox scoring preview at and adjacent to the exact 80-point boundary")
                for width, height in [(1280, 800), (360, 640)]:
                    for configuration in (
                        DEFAULT_SCORING_CONFIGURATION,
                        ScoringConfiguration(11, 17, 43, Decimal("2.25")),
                    ):
                        check_gameplay(
                            browser, f"http://127.0.0.1:{server.server_port}", width, height, configuration
                        )
                        print(
                            f"PASS {width}×{height} Firefox "
                            f"(lobby and gameplay, {configuration.maximum_score_multiplier}×)"
                        )
                    check_final_results(
                        browser, f"http://127.0.0.1:{server.server_port}", width, height
                    )
                    print(f"PASS {width}×{height} Firefox (game completion and celebration)")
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
