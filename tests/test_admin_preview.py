"""Administrative preview delivers only the selected catalog file."""

from pathlib import Path
from sqlite3 import connect
from unittest.mock import patch

import pytest
from admin_fixture import create_app
from fastapi.testclient import TestClient
from sqlalchemy import event

from who_sings_that.catalog import (
    CatalogProblem,
    CatalogProblemCode,
    MediaStatus,
    MetadataSource,
    MetadataStatus,
    TrackMetadata,
)
from who_sings_that.database import get_track_by_id, import_tracks
from who_sings_that.database.initialize import initialize_database
from who_sings_that.web import ServerSettings
from who_sings_that.web.admin import resolve_readable_music_file

WIDE_ID = 9007199254740993
MEDIA = f"/api/admin/catalog/{WIDE_ID}/media"
BYTES = b"0123456789"


@pytest.fixture
def preview(tmp_path):
    settings = ServerSettings(database_path=tmp_path / "preview.sqlite3", music_root=tmp_path / "music")
    settings.music_root.mkdir()
    initialize_database(settings.database_path)
    with TestClient(create_app(settings)) as client:
        engine = client.app.state.database_engine
        with connect(settings.database_path) as connection:
            connection.execute("INSERT INTO sqlite_sequence (name, seq) VALUES ('tracks', ?)", (WIDE_ID - 2,))
        neighbor, audition = import_tracks(engine, [
            TrackMetadata(
                relative_path=Path(path), artist="Artist", title=path,
                duration_seconds=None, file_size_bytes=None,
                metadata_source=MetadataSource.FILENAME, metadata_status=MetadataStatus.COMPLETE,
                media_status=state, problems=problems,
            )
            for path, state, problems in [
                ("neighbor.mp3", MediaStatus.VALID, ()),
                ("restored.mp3", MediaStatus.MISSING, (
                    CatalogProblem(CatalogProblemCode.FILE_MISSING, "Previously missing"),
                )),
            ]
        ])
        assert (neighbor.track_id, audition.track_id) == (WIDE_ID - 1, WIDE_ID)
        assert audition.media_status is MediaStatus.MISSING and audition.problems
        (settings.music_root / neighbor.relative_path).write_bytes(b"neighbor")
        (settings.music_root / audition.relative_path).write_bytes(BYTES)
        yield client, settings, audition


def test_preview_reads_exact_restored_track_with_stored_problem(preview):
    client, _, stored = preview
    engine = client.app.state.database_engine
    controller = client.app.state.game_controller
    statements = []

    @event.listens_for(engine, "before_cursor_execute")
    def record_sql(_connection, _cursor, statement, _parameters, _context, _many):
        statements.append(statement)

    def resolve_after_checkout(root, relative_path):
        assert engine.pool.checkedout() == 0
        return resolve_readable_music_file(root, relative_path)

    with (
        patch("who_sings_that.web.admin.resolve_readable_music_file", side_effect=resolve_after_checkout),
        patch.object(controller, "submit_request") as submit,
        patch.object(controller, "authorize_media_capability") as authorize,
    ):
        result = client.get(MEDIA)
        submit.assert_not_called()
        authorize.assert_not_called()
    assert result.status_code == 200 and result.content == BYTES
    assert result.headers["content-type"] == "audio/mpeg"
    assert result.headers["cache-control"] == "no-store"
    assert result.headers["x-content-type-options"] == "nosniff"
    assert result.headers["accept-ranges"] == "bytes"
    assert result.headers["content-length"] == str(len(BYTES))
    assert result.headers["etag"] and result.headers["last-modified"]
    assert get_track_by_id(engine, WIDE_ID) == stored
    assert client.get(MEDIA.replace(str(WIDE_ID), str(WIDE_ID - 1))).content == b"neighbor"
    assert statements and all(statement.startswith("SELECT ") for statement in statements)
    assert client.post(MEDIA).status_code == 405


@pytest.mark.parametrize(("requested", "expected", "body"), [
    ("bytes=2-5", "bytes 2-5/10", b"2345"),
    ("bytes=7-", "bytes 7-9/10", b"789"),
    ("bytes=-2", "bytes 8-9/10", b"89"),
])
def test_preview_single_ranges(preview, requested, expected, body):
    client, _, _ = preview
    result = client.get(MEDIA, headers={"Range": requested})
    assert result.status_code == 206 and result.content == body
    assert result.headers["content-range"] == expected
    assert result.headers["content-length"] == str(len(body))
    assert result.headers["content-type"] == "audio/mpeg"


def test_preview_head_and_invalid_ranges(preview):
    client, _, _ = preview
    result = client.head(MEDIA)
    assert result.status_code == 200 and result.content == b""
    assert result.headers["content-length"] == str(len(BYTES))
    result = client.get(MEDIA, headers={"Range": "bytes=100-101"})
    assert result.status_code == 416 and result.headers["content-range"] == "bytes */10"
    for malformed in ("seconds=1-2", "bytes=broken", "bytes=5-1"):
        assert client.get(MEDIA, headers={"Range": malformed}).status_code == 400


@pytest.mark.parametrize("track_id", ["0", "-5", "9223372036854775808", "9.5", "name.mp3"])
def test_preview_rejects_invalid_track_identity(preview, track_id):
    client, _, _ = preview
    result = client.get(f"/api/admin/catalog/{track_id}/media")
    assert result.status_code == 422 and result.json()["detail"]["code"] == "invalid_request"


def test_preview_missing_track_and_missing_file(preview):
    client, settings, stored = preview
    missing = client.get("/api/admin/catalog/42/media")
    assert missing.status_code == 404 and missing.json()["detail"]["code"] == "track_not_found"
    (settings.music_root / stored.relative_path).unlink()
    missing = client.get(MEDIA)
    assert missing.status_code == 404 and missing.json()["detail"]["code"] == "media_unavailable"
    assert client.head(MEDIA).status_code == 404


@pytest.mark.parametrize("relative_path", [
    "../outside.mp3", "..\\outside.mp3", "C:\\outside.mp3", "absolute", "escape.mp3",
    "directory.mp3", "bad\x00name.mp3",
])
def test_preview_rejects_unsafe_or_nonregular_media(preview, relative_path):
    client, settings, _ = preview
    outside = settings.music_root.parent / "outside.mp3"
    outside.write_bytes(b"private")
    (settings.music_root / "escape.mp3").symlink_to(outside)
    (settings.music_root / "directory.mp3").mkdir()
    if relative_path == "absolute":
        relative_path = str(outside)
    with connect(settings.database_path) as connection:
        connection.execute("UPDATE tracks SET relative_path = ? WHERE track_id = ?", (relative_path, WIDE_ID))
    result = client.get(MEDIA)
    assert result.status_code == 404 and result.json()["detail"]["code"] == "media_unavailable"
    assert "outside" not in result.text


def test_preview_rejects_files_that_cannot_be_opened(preview):
    client, _, _ = preview
    with patch.object(Path, "open", side_effect=PermissionError):
        result = client.get(MEDIA)
    assert result.status_code == 404 and result.json()["detail"]["code"] == "media_unavailable"


def test_preview_rejects_non_audio_content_types(preview):
    client, settings, _ = preview
    (settings.music_root / "page.html").write_text("<script>throw 0</script>")
    with connect(settings.database_path) as connection:
        connection.execute("UPDATE tracks SET relative_path = 'page.html' WHERE track_id = ?", (WIDE_ID,))
    result = client.get(MEDIA)
    assert result.status_code == 415 and result.json()["detail"]["code"] == "unsupported_media_type"
