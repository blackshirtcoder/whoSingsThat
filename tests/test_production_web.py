import re
import sys
import wave
from array import array
from html import unescape
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit
from xml.etree import ElementTree

import pytest
import segno
from fastapi.testclient import TestClient
from starlette.testclient import WebSocketTestSession

from who_sings_that.web import ServerSettings, create_app


@pytest.mark.parametrize(
    "address",
    [
        "steve.local:8000",
        "ftp://steve.local/",
        "http://localhost./",
        "http://127.0.0.99/",
        "http://127.1/",
        "http://0x7f000001/",
        "http://0.0.0.0:8000/",
        "http://[::]/",
        "http://[fd00::1]junk/",
        "http://[::ffff:127.0.0.1]/",
        "http://user@steve.local/",
        "http://steve.local:65536/",
        "http://steve.local/subpath",
        "http://steve.local/?",
        "http://steve.local/#",
        "http://steve.local\\other/",
    ],
)
def test_invalid_advertised_addresses_fail_configuration(address: str) -> None:
    with pytest.raises(ValueError, match="WST_PUBLIC_URL"):
        ServerSettings(public_url=address)


@pytest.mark.parametrize(
    ("configured", "expected"),
    [
        ("http://192.168.1.42:8000", "http://192.168.1.42:8000/"),
        ("https://wst.example.test", "https://wst.example.test/"),
        ("http://[fd00:0::1]:8000", "http://[fd00::1]:8000/"),
    ],
)
def test_advertised_address_normalization(configured: str, expected: str) -> None:
    assert ServerSettings(public_url=configured).public_url == expected


def test_invitation_qr_matches_displayed_root_url(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("WST_PUBLIC_URL", "  HTTP://Steve.Local:8000  ")
    page = TestClient(create_app()).get("/", headers={"Host": "localhost"})
    address = re.search(r'<p id="invite-address">([^<]+)</p>', page.text)
    image = re.search(r'<img id="invite-qr" data-src="([^"]+)"', page.text)
    assert address and image
    assert address[1] == "http://steve.local:8000/"
    uri = unescape(image[1])
    expected = segno.make_qr(address[1], error="m")
    assert uri == expected.svg_data_uri(
        border=4, dark="#000", light="#fff", omit_charset=True, omitsize=True
    )
    svg = ElementTree.fromstring(unquote(uri.split(",", 1)[1]))
    width, height = expected.symbol_size(border=4)
    assert svg.attrib["viewBox"] == f"0 0 {width} {height}"
    assert 'id="connect"' in page.text
    assert 'id="display-name"' in page.text


@pytest.mark.parametrize("address", [None, " "])
def test_unconfigured_invitation_has_no_address_or_qr(address: str | None) -> None:
    page = TestClient(create_app(ServerSettings(public_url=address))).get(
        "/", headers={"Host": "steve.local:8000"}
    )
    assert '<p id="invite-address"></p>' in page.text
    assert '<img id="invite-qr" data-src=""' in page.text


def test_advertised_root_uses_existing_join_workflow(tmp_path: Path) -> None:
    url = "http://steve.local:8000/"
    settings = ServerSettings(public_url=url, database_path=tmp_path / "invite.sqlite3")

    def command(socket: WebSocketTestSession, operation: str, **payload: str) -> dict:
        socket.send_json(
            {"version": 1, "request_id": operation, "type": operation, "payload": payload}
        )
        for _ in range(10):
            message = socket.receive_json()
            if message.get("request_id") == operation:
                assert message["ok"], message
                return message["result"]
        raise AssertionError(f"No result for {operation}")

    with (
        TestClient(create_app(settings), base_url=url) as client,
        client.websocket_connect("/ws") as host,
    ):
        command(host, "establish_identity")
        command(host, "create_game", display_name="Host")
        page = client.get(url)
        assert page.status_code == 200
        assert f'<p id="invite-address">{url}</p>' in page.text
        with client.websocket_connect("/ws") as guest:
            command(guest, "establish_identity")
            evaluation = command(guest, "evaluate_player_name", display_name="Guest")
            assert evaluation["availability"] == "new"
            command(guest, "join_game", display_name="Guest")


def test_production_and_diagnostic_routes_are_registered(tmp_path: Path) -> None:
    music_root = tmp_path / "music"
    music_root.mkdir()
    app = create_app(
        ServerSettings(
            database_path=tmp_path / "production-route.sqlite3",
            music_root=music_root,
        )
    )

    route_paths = {getattr(route, "path", None) for route in app.routes}
    assert "/" in route_paths
    assert "/audio-test" in route_paths

    static = Path("src/who_sings_that/web/static")
    production = (static / "index.html").read_text(encoding="utf-8")
    stylesheet = (static / "production.css").read_text(encoding="utf-8")
    production_javascript = (static / "production-ui.js").read_text(encoding="utf-8")
    music_output = (static / "music-output.js").read_text(encoding="utf-8")
    sound_manager = (static / "notification-sounds.js").read_text(encoding="utf-8")
    sound_assets = (static / "sound-assets.js").read_text(encoding="utf-8")
    assert "Connect to Game" in production
    assert "Connect to the Game Server" in production
    assert "Create a game or join the Songmaster when a game is active." in production
    assert "Ready when you are" not in production
    assert "Turn the room into a game" not in production
    assert "browser identity stays private" not in production
    assert "Who Sings That?" in production
    assert "uuid" not in production.lower()
    for control in (
        "Play Music",
        "Playlist",
        "Game Setup",
        "Start Game",
        "Player Controls",
        "Songmaster Controls",
        "Back to Lobby",
        "Game Administration",
        "Discard Game",
        "Transfer Songmaster",
        "I Heard It",
        "Play Again",
    ):
        assert control in production
    assert "Discard Game" in (static / "audio-test.html").read_text(encoding="utf-8")
    assert production.count("<audio") == 2
    assert 'id="mystery-audio"' in production
    assert 'id="output-check-audio"' in production
    assert 'src="/static/sounds/audio-ready.wav"' not in production
    assert "/media/" not in production
    for token, color in {
        "background": "#142b59",
        "surface": "#1d3971",
        "accent": "#ffd166",
        "text": "#f5f5fa",
        "status-ok": "#22c55e",
        "status-warning": "#facc15",
        "status-error": "#ef4444",
    }.items():
        assert f"--{token}: {color};" in stylesheet.lower()
    assert "class ProductionApp" in production_javascript
    assert "duration_warning_confirmation_token" not in production_javascript
    assert "Understood" in production
    room, controls = production.split('<section id="controls-view"', 1)
    assert room.count('id="open-controls"') == 1
    assert controls.count('id="back-to-game"') == 1
    assert controls.index('id="player-controls-title"') < controls.index('id="songmaster-controls"')
    assert 'id="selected-playlist"' in room
    assert '<dt>Playlist</dt>' in room
    assert 'id="role-badge"' not in room
    assert room.index('id="setting-plateau"') < room.index('id="selected-playlist"')
    for control in ("playlist-options", "playlist-search", "settings-form", "transfer-songmaster", "discard-game"):
        assert f'id="{control}"' not in room
        assert f'id="{control}"' in controls
    assert ".app-shell.has-bottom-message" in stylesheet
    assert ".participant-state .participant-role.songmaster" in stylesheet
    assert ".participant-state .connection-state.online" in stylesheet
    assert ".music-output-indicator" in stylesheet
    assert "confirmOutputFromDedicatedCheck" in music_output
    assert "set_audio_capability" in music_output
    assert "AUDIO_READY_SOUND_URL" in music_output
    assert "browser_token" not in production_javascript
    assert "relative_path" not in production_javascript
    assert "NOTIFICATION_SOUND_FILES" in sound_manager
    assert "audioReady" in sound_assets
    assert 'SOUND_ASSET_VERSION = "1"' in sound_assets
    for name in (
        "connected.wav",
        "game-created.wav",
        "welcome.wav",
        "audio-ready.wav",
        "winner-cheer.wav",
    ):
        assert name in sound_assets
        assert (static / "sounds" / name).read_bytes().startswith(b"RIFF")


def test_production_favicon_is_linked_and_served() -> None:
    client = TestClient(create_app())
    page = client.get("/")
    assert '<link rel="icon" href="/favicon.ico" type="image/vnd.microsoft.icon">' in page.text

    icon = client.get("/favicon.ico")
    assert icon.status_code == 200
    assert icon.headers["content-type"] == "image/vnd.microsoft.icon"
    assert icon.content[:6] == b"\x00\x00\x01\x00\x02\x00"
    assert icon.content[6:8] == bytes((16, 16))
    assert icon.content[22:24] == bytes((32, 32))
    assert icon.content == client.get("/static/favicon.ico").content


def test_production_assets_share_a_version_throughout_the_module_graph(
    tmp_path: Path,
) -> None:
    app = create_app(ServerSettings(database_path=tmp_path / "unused.sqlite3"))
    client = TestClient(app)
    page = client.get("/")
    assert page.headers["cache-control"] == "no-store"
    stylesheet = re.search(r'<link rel="stylesheet" href="([^"]+)"', page.text)
    entrypoint = re.search(r'<script type="module" src="([^"]+)"', page.text)
    assert stylesheet and entrypoint
    version = urlsplit(stylesheet[1]).query
    assert version == "v=26"
    assert client.get(stylesheet[1]).status_code == 200

    modules = [entrypoint[1]]
    visited = set()
    while modules:
        url = modules.pop()
        if url in visited:
            continue
        visited.add(url)
        # urljoin resolves relative imports without propagating the parent's query.
        assert urlsplit(url).query == version, url
        response = client.get(url)
        assert response.status_code == 200, url
        imports = re.findall(r'\bfrom\s+["\'](\./[^"\']+)["\']', response.text)
        modules.extend(urljoin(url, dependency) for dependency in imports)

    assert f"/static/socket-client.js?{version}" in visited
    assert f"/static/sound-assets.js?{version}" in visited
    assert f"/static/scoring-graph.js?{version}" in visited


def test_nested_sound_assets_are_declared_as_package_data() -> None:
    pyproject = Path("pyproject.toml").read_text(encoding="utf-8")
    assert '"who_sings_that.web" = ["static/*", "static/sounds/*"]' in pyproject


def test_temporary_diagnostic_wavs_have_distinct_beep_counts() -> None:
    sound_directory = Path("src/who_sings_that/web/static/sounds")
    expected = {
        "connected.wav": (1, 0.28),
        "game-created.wav": (2, 0.63),
        "welcome.wav": (3, 0.98),
        "audio-ready.wav": (4, 1.33),
    }

    for filename, (beep_count, expected_duration) in expected.items():
        with wave.open(str(sound_directory / filename), "rb") as wav:
            assert wav.getnchannels() == 1
            assert wav.getsampwidth() == 2
            assert wav.getframerate() == 48_000
            assert wav.getcomptype() == "NONE"
            frames = array("h", wav.readframes(wav.getnframes()))
            if sys.byteorder != "little":
                frames.byteswap()
            duration = wav.getnframes() / wav.getframerate()

        assert duration == pytest.approx(expected_duration, abs=0.01)
        # SoX may dither digital silence by one least-significant bit.
        assert max(abs(sample) for sample in frames[:1_440]) <= 1
        assert max(abs(sample) for sample in frames[-1_440:]) <= 1
        assert max(abs(sample) for sample in frames) / 32_768 == pytest.approx(
            0.55,
            abs=0.01,
        )
        assert _count_audible_regions(frames, 48_000) == beep_count


def _count_audible_regions(samples: array, sample_rate: int) -> int:
    window_size = sample_rate // 100  # 10 ms envelope windows
    audible_windows = []
    for start in range(0, len(samples), window_size):
        window = samples[start : start + window_size]
        mean_square = sum(sample * sample for sample in window) / max(1, len(window))
        audible_windows.append(mean_square**0.5 > 1_000)
    return sum(
        audible and (index == 0 or not audible_windows[index - 1])
        for index, audible in enumerate(audible_windows)
    )


def test_fresh_lifespan_rejects_old_browser_identity_and_resets_audio(tmp_path: Path) -> None:
    settings = ServerSettings(database_path=tmp_path / "restart.sqlite3")

    def command(socket: WebSocketTestSession, operation: str, **payload: object) -> dict:
        socket.send_json({
            "version": 1,
            "request_id": operation,
            "type": operation,
            "payload": payload,
        })
        for _ in range(10):
            message = socket.receive_json()
            if message.get("request_id") == operation:
                return message
        raise AssertionError(f"No result for {operation}")

    first = create_app(settings)
    with TestClient(first) as client, client.websocket_connect("/ws") as host:
        identity = command(host, "establish_identity")["result"]
        assert identity["display_name"] is None
        token = identity["browser_token"]
        assert command(host, "resume_player")["error"]["code"] == "identity_required"
        assert command(host, "identify_player", display_name="Charlie")["ok"]
        assert command(host, "resume_player")["result"] == {"display_name": "Charlie"}
        old_game = command(host, "create_game")["result"]["game_session_id"]
        assert command(host, "set_audio_preference", audio_enabled=True)["ok"]
        assert first.state.game_controller.game_engine.active_game.songmaster.audio_enabled

    second = create_app(settings)
    with TestClient(second) as client, client.websocket_connect("/ws") as host:
        controller = second.state.game_controller
        assert controller.game_engine.active_game is None
        assert controller.browser_player_name(token) is None
        incoming = command(host, "establish_identity", browser_token=token)["result"]
        assert incoming["browser_token"] != token
        assert incoming["display_name"] is None
        assert command(host, "establish_identity", browser_token=token)["result"] == incoming
        assert command(host, "resume_player")["error"]["code"] == "identity_required"
        assert command(host, "create_game")["error"]["code"] == "invalid_command"
        assert command(host, "identify_player", display_name="Charlie")["ok"]
        game_id = command(host, "create_game")["result"]["game_session_id"]
        game = controller.game_engine.active_game
        assert game_id != old_game
        assert game.songmaster.audio_enabled is False
        assert game.songmaster.browser_audio_usable is False
        assert game.deck is None
        with client.websocket_connect("/ws") as obsolete:
            assert command(obsolete, "establish_identity", browser_token=token)["result"]["display_name"] is None
            assert command(obsolete, "reconnect", game_session_id=game_id)["error"]["code"] == "invalid_membership"
            assert command(obsolete, "start_game")["error"]["code"] == "membership_required"
