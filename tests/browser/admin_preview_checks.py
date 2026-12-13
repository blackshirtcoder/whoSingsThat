"""Firefox preview checks using audio generated inside the live server fixture."""

from collections.abc import Callable
from math import pi, sin
from pathlib import Path
from sqlite3 import connect
from struct import pack
from urllib.parse import urljoin
from wave import open as wave_open

from playwright.sync_api import Browser, Page, expect

from who_sings_that.catalog import (
    CatalogProblem,
    CatalogProblemCode,
    MediaStatus,
    MetadataSource,
    MetadataStatus,
    TrackMetadata,
)
from who_sings_that.database import (
    create_playlist_with_composition,
    create_sqlite_engine,
    import_tracks,
)

_FIRST = "Preview First"
_WIDE = "Preview Restored"
_MISSING = "Preview Missing"
_DAMAGED = "Preview Damaged"
_MAX_SAFE_ID = 2**53 - 1


def _seed(database: Path) -> int:
    music = database.parent / "music"
    samples = pack("<8000h", *(int(2200 * sin(2 * pi * 440 * i / 8000)) for i in range(8000)))
    for title, duration in ((_FIRST, 12), (_WIDE, 10)):
        with wave_open(str(music / f"{title}.wav"), "wb") as audio:
            audio.setparams((1, 2, 8000, 0, "NONE", "not compressed"))
            audio.writeframes(samples * duration)
    (music / f"{_DAMAGED}.wav").write_bytes(b"Invalid audio fixture")
    with connect(database) as connection:
        sequence = connection.execute(
            "UPDATE sqlite_sequence SET seq = max(seq, ?) WHERE name = 'tracks'", (_MAX_SAFE_ID,),
        )
        if not sequence.rowcount:
            connection.execute("INSERT INTO sqlite_sequence (name, seq) VALUES ('tracks', ?)", (_MAX_SAFE_ID,))
    engine = create_sqlite_engine(database)
    try:
        first, wide, *_ = import_tracks(engine, [
            TrackMetadata(
                relative_path=Path(f"{title}.wav"), title=title,
                artist="Preview Artist" * 60 if title == _WIDE else "Preview Artist",
                duration_seconds=500, file_size_bytes=100,
                metadata_source=MetadataSource.FILENAME, metadata_status=MetadataStatus.COMPLETE,
                media_status=(MediaStatus.MISSING if title in (_WIDE, _MISSING) else MediaStatus.VALID),
                problems=((CatalogProblem(CatalogProblemCode.FILE_MISSING, "Previously missing"),)
                          if title == _WIDE else ()),
            )
            for title in (_FIRST, _WIDE, _MISSING, _DAMAGED)
        ])
        assert wide.track_id == first.track_id + 1 and first.track_id > _MAX_SAFE_ID
        assert wide.media_status is MediaStatus.MISSING
        child = create_playlist_with_composition(engine, "Preview Leaf", track_ids=[first.track_id])
        create_playlist_with_composition(
            engine, "Preview Fixture", track_ids=[first.track_id, wide.track_id],
            child_playlist_ids=[child.playlist.playlist_id],
        )
    finally:
        engine.dispose()
    return wide.track_id


def _song(page: Page, container: str, title: str):
    return page.locator(f"#{container} tbody tr").filter(has_text=title)


def _preview(page: Page, panel: str):
    return page.locator(f"#preview-{panel}-song")


def _position(player: Page, seconds: float) -> None:
    player.locator("#preview-seek").evaluate(
        "(slider, value) => { slider.value = value; slider.dispatchEvent(new Event('input')); }", seconds,
    )


def _playing(player: Page) -> None:
    state = player.locator("#preview-status")
    expect(state).to_have_text("Playing")
    player.wait_for_function("""() => {
      const audio = document.querySelector('audio');
      return audio && audio.currentTime > 0 && !audio.paused;
    }""")


def _edit_fixture(page: Page, url: str) -> None:
    page.goto(urljoin(url, "/admin"))
    page.get_by_role("rowheader", name="Preview Fixture", exact=True).click()
    page.locator("#edit-playlist").click()
    expect(page.locator("#editor-workspace")).to_be_visible()


def check_admin_preview(
    browser: Browser, url: str, database: Path, game: Page, editor_state: Callable[[Page], dict],
) -> None:
    wide_id = _seed(database)
    game_requests = []
    game.on("request", lambda request: game_requests.append(request.url) if "/media" in request.url else None)
    with browser.new_context(viewport={"width": 1280, "height": 800}) as context:
        sockets, errors = [], []
        context.on("page", lambda page: page.on("websocket", lambda socket: sockets.append(socket)))
        context.on("weberror", lambda error: errors.append(error))
        page = context.new_page()
        _edit_fixture(page, url)
        page.locator("#source-title").fill("Preview")
        first = _song(page, "source-songs", _FIRST)
        wide = _song(page, "source-songs", _WIDE)
        source = _preview(page, "source")
        expect(source).to_be_disabled()
        first.click()
        expect(source).to_be_enabled()
        assert len(context.pages) == 1
        wide.click(modifiers=["Control"])
        expect(source).to_be_disabled()
        first.click()
        page.locator("#playlist-description").fill("Unsaved preview fixture notes")
        _song(page, "source-songs", _MISSING).dblclick()
        first.click()
        expect(page.locator("#undo-membership")).to_have_text("Undo (1)")
        state = editor_state(page)

        page.evaluate("() => { window.realOpen = window.open; window.open = () => null; }")
        source.click()
        expect(page.locator("#source-preview-notice")).to_contain_text("Allow popups")
        page.evaluate("() => { window.open = window.realOpen; }")
        with page.expect_popup() as popup:
            source.click()
        player = popup.value
        expect(player).to_have_url(urljoin(url, "/admin/preview"))
        expect(player).to_have_title("WST Song Preview")
        expect(player.locator("#preview-title")).to_have_text(_FIRST)
        _playing(player)
        expect(page.locator("#source-preview-notice")).to_be_empty()
        assert editor_state(page) == state
        expect(player.locator("#preview-time")).to_contain_text("/ 0:12")

        play, stop = (player.locator(f"#preview-{control}") for control in ("play", "stop"))
        play.click()
        expect(player.locator("#preview-status")).to_have_text("Paused")
        _position(player, 8)
        expect(player.locator("#preview-time")).to_have_text("0:08 / 0:12")
        _position(player, 2)
        expect(player.locator("#preview-time")).to_have_text("0:02 / 0:12")
        play.click()
        _playing(player)
        stop.click()
        expect(player.locator("#preview-status")).to_have_text("Stopped")
        expect(player.locator("#preview-time")).to_have_text("0:00 / 0:12")

        volume = player.locator("#preview-volume")
        volume.evaluate("(slider) => { slider.value = '37'; slider.dispatchEvent(new Event('input')); }")
        mute = player.locator("#preview-mute")
        mute.click()
        assert player.evaluate("document.querySelector('audio').muted && document.querySelector('audio').volume === 0.37")
        page.evaluate("""() => {
          window.open = () => { throw Error("attempted to reopen live preview"); };
        }""")
        wide.click()
        source.click()
        expect(player.locator("#preview-title")).to_have_text(_WIDE)
        _playing(player)
        expect(player.locator("#preview-time")).to_contain_text("/ 0:10")
        assert player.evaluate(
            "id => document.querySelector('audio').src.endsWith('/' + id + '/media')", str(wide_id),
        )
        assert player.evaluate("document.querySelector('audio').muted && document.querySelector('audio').volume === 0.37")
        mute.click()
        assert player.evaluate("!document.querySelector('audio').muted && document.querySelector('audio').volume === 0.37")
        assert len(context.pages) == 2
        player.set_viewport_size({"width": 440, "height": 220})
        assert player.evaluate("""() => [...document.querySelectorAll("input, button")].every(
          control => control.getBoundingClientRect().bottom <= innerHeight)""")

        player.evaluate("""() => {
          const data = { type: "wst-preview-load", requestId: 1000, trackId: "1",
                         title: "Forged", artist: "" };
          for (const [origin, source, payload] of [
            [location.origin, window, data],
            ["http://wrong.example", opener, data],
            [location.origin, opener, { ...data, trackId: "../invalid" }],
          ]) dispatchEvent(new MessageEvent("message", { origin, source, data: payload }));
        }""")
        expect(player.locator("#preview-title")).to_have_text(_WIDE)

        # Dispatch two requests in one event-loop turn. The older element is
        # retired, and its events cannot affect the newer song.
        player.evaluate("""() => { window.retiredAudio = document.querySelector('audio'); }""")
        page.evaluate("""() => {
          const rows = [...document.querySelectorAll("#source-songs tbody tr")];
          for (const title of ["Preview Missing", "Preview First"]) {
            rows.find(row => row.textContent.includes(title)).click();
            document.querySelector("#preview-source-song").click();
          }
        }""")
        expect(player.locator("#preview-title")).to_have_text(_FIRST)
        _playing(player)
        assert player.evaluate("""() => {
          retiredAudio.dispatchEvent(new Event("error"));
          return retiredAudio.paused && !retiredAudio.hasAttribute("src") && !retiredAudio.isConnected;
        }""")
        expect(player.locator("#preview-error")).to_be_empty()

        # Saved playlist navigation and toggling Source modes preserve playback.
        page.locator("#mode-playlists").click()
        playlist_preview = _preview(page, "source-playlist")
        expect(playlist_preview).to_be_disabled()
        container = "source-playlist-rows"
        listing = _song(page, container, "Preview Fixture")
        listing.click()
        expect(playlist_preview).to_be_disabled()
        listing.dblclick()
        child = _song(page, container, "Preview Leaf")
        wide_in_playlist = _song(page, container, _WIDE)
        child.click()
        expect(playlist_preview).to_be_disabled()
        wide_in_playlist.click(modifiers=["Control"])
        expect(playlist_preview).to_be_disabled()
        wide_in_playlist.click()
        expect(playlist_preview).to_be_enabled()
        playlist_preview.click()
        expect(player.locator("#preview-title")).to_have_text(_WIDE)
        _playing(player)
        page.locator("#source-up").click()
        page.locator("#mode-songs").click()
        _playing(player)

        destination = _preview(page, "destination")
        expect(destination).to_be_disabled()
        _song(page, "direct-songs", _WIDE).click()
        expect(destination).to_be_enabled()
        _song(page, "direct-songs", _FIRST).click(modifiers=["Control"])
        expect(destination).to_be_disabled()
        _song(page, "direct-songs", _FIRST).click()
        destination.click()
        expect(player.locator("#preview-title")).to_have_text(_FIRST)
        _playing(player)
        page.locator("#undo-membership").click()
        page.locator("#redo-membership").click()
        _playing(player)
        expect(page.locator("#undo-membership")).to_have_text("Undo (1)")

        page.locator("#view-draft-resolved").click()
        resolved = _preview(page, "resolved")
        expect(resolved).to_be_disabled()
        _song(page, "resolved-songs", _FIRST).click()
        expect(resolved).to_be_enabled()
        _song(page, "resolved-songs", _WIDE).click(modifiers=["Control"])
        expect(resolved).to_be_disabled()
        _song(page, "resolved-songs", _MISSING).click()
        resolved.click()
        expect(player.locator("#preview-error")).to_contain_text("audio file is unavailable")
        expect(player.locator("#preview-status")).to_have_text("Playback unavailable")
        _song(page, "resolved-songs", _FIRST).click()
        player.evaluate("""() => {
          const play = HTMLMediaElement.prototype.play;
          HTMLMediaElement.prototype.play = function () {
            HTMLMediaElement.prototype.play = play;
            return Promise.reject(new DOMException("Blocked for this test", "NotAllowedError"));
          };
        }""")
        resolved.click()
        expect(player.locator("#preview-error")).to_contain_text("Autoplay was blocked")
        expect(player.locator("#preview-status")).to_have_text("Ready for manual playback")
        play.click()
        _playing(player)
        page.locator("#close-resolved").click()
        _playing(player)
        expect(page.locator("#view-draft-resolved")).to_be_focused()
        page.locator("#cancel-editor").click()
        expect(page.locator("#leave-editor-dialog")).to_be_visible()
        page.locator("#discard-draft").click()
        _playing(player)

        page.locator("#view-saved-resolved").click()
        _song(page, "resolved-songs", _WIDE).click()
        resolved.click()
        expect(player.locator("#preview-title")).to_have_text(_WIDE)
        _playing(player)
        _position(player, 9.7)
        expect(player.locator("#preview-status")).to_have_text("Finished")
        assert player.evaluate("document.querySelector('audio').ended")
        play.click()
        _playing(player)
        assert player.evaluate("document.querySelector('audio').currentTime < 5")
        with player.expect_event("close"):
            player.close()
        page.evaluate("() => { window.open = window.realOpen; }")
        with page.expect_popup() as popup:
            resolved.click()
        player = popup.value
        expect(player.locator("#preview-volume")).to_have_value("37")
        _playing(player)
        page.locator("#close-resolved").click()
        page.get_by_role("rowheader", name="Preview Leaf", exact=True).click()
        page.locator("#edit-playlist").click()
        expect(page.locator("#editor-workspace")).to_be_visible()
        _playing(player)
        page.locator("#playlist-description").fill("Saved while previewing")
        with page.expect_response(
            lambda response: "/api/admin/playlists/" in response.url and response.request.method == "PUT",
            timeout=15000,
        ) as saved:
            page.locator("#save-playlist").click()
        assert saved.value.ok, saved.value.text()
        assert saved.value.json()["playlist"]["description"] == "Saved while previewing"
        expect(page.locator("#playlist-management")).to_be_visible(timeout=15000)
        _playing(player)
        page.locator("#edit-playlist").click()
        expect(page.locator("#editor-workspace")).to_be_visible()
        _song(page, "source-songs", _DAMAGED).click()
        source.click()
        expect(player.locator("#preview-error")).to_contain_text("unsupported or the file is damaged")
        unavailable = "**/api/admin/catalog/*/media"
        player.route(unavailable, lambda route: route.abort())
        first.click()
        source.click()
        expect(player.locator("#preview-error")).to_contain_text("request failed")
        player.unroute(unavailable)
        wide.click()
        source.click()
        _playing(player)
        other_tab = context.new_page()
        _edit_fixture(other_tab, url)
        _song(other_tab, "source-songs", _FIRST).click()
        with other_tab.expect_popup() as popup:
            _preview(other_tab, "source").click()
        other_player = popup.value
        _playing(other_player)
        assert other_player.evaluate("window.name") != player.evaluate("window.name")
        expect(player.locator("#preview-title")).to_have_text(_WIDE)
        with other_player.expect_event("close"):
            other_tab.close()
        _playing(player)
        with player.expect_event("close"):
            page.goto(url)
        expect(game.locator("#lobby-view")).to_be_visible()
        assert not game_requests and not sockets and not errors
    print("PASS Firefox administrative preview, actual media, editor/viewer isolation, controls, reuse and cleanup")
