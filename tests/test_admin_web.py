"""Static entrypoint and session-independent administrative access."""

import re
from pathlib import Path
from urllib.parse import urljoin, urlsplit

from admin_fixture import create_app
from fastapi.testclient import TestClient

from who_sings_that.database.initialize import initialize_database
from who_sings_that.web import ServerSettings


def test_admin_page_and_assets_work_without_game_membership(tmp_path: Path) -> None:
    initialize_database(tmp_path / "admin.sqlite3")
    app = create_app(ServerSettings(
        database_path=tmp_path / "admin.sqlite3",
        music_root=tmp_path / "music",
    ))
    with TestClient(app) as client:
        page = client.get("/admin")
        assert page.status_code == 200
        assert page.headers["content-type"].startswith("text/html")
        assert page.headers["cache-control"] == "no-store"
        assert page.text.count('id="open-listeners"') == 1
        assert "<h1>Who Sings That? Administration</h1>" in page.text
        assert 'aria-current="page">Playlists</a>' in page.text
        confirmation = page.text.split('<dialog id="rebuild-confirmation-dialog"', 1)[1].split("</dialog>", 1)[0]
        assert '<strong>WARNING:</strong> Rebuilding permanently removes' in confirmation
        assert not client.cookies

        style = re.search(r'<link rel="stylesheet" href="([^"]+)"', page.text)
        script = re.search(r'<script type="module" src="([^"]+)"', page.text)
        assert style and script
        stylesheet, entrypoint = style[1], script[1]
        version = urlsplit(stylesheet).query
        assert version == "v=57" and urlsplit(entrypoint).query == version
        css = client.get(stylesheet)
        assert css.status_code == 200 and css.headers["content-type"].startswith("text/css")
        module = client.get(entrypoint)
        assert module.status_code == 200 and "javascript" in module.headers["content-type"]
        pending = [(entrypoint, module.text)]
        dependencies = set()
        while pending:
            parent_url, source = pending.pop()
            for dependency in re.findall(r'from "(\./(?:admin-[^"]+|presentation-order)\.js[^"]+)"', source):
                assert urlsplit(dependency).query == version
                url = urljoin(parent_url, dependency)
                if url in dependencies:
                    continue
                asset = client.get(url)
                assert asset.status_code == 200 and "javascript" in asset.headers["content-type"]
                dependencies.add(url)
                pending.append((url, asset.text))
        assert {urlsplit(url).path for url in dependencies} == {
            "/static/presentation-order.js",
            *(
                f"/static/admin-{name}.js"
                for name in (
                    "api", "messages", "editor", "draft", "ui", "song-query", "song-table", "source-playlists",
                    "resolved", "preview", "catalog", "metadata", "maintenance", "catalog-problems", "problem-details", "mutations", "portable-playlists", "playback-scoring", "history", "playlist-order",
                )
            ),
        }

        player = client.get("/admin/preview")
        assert player.status_code == 200 and player.headers["cache-control"] == "no-store"
        assert "<title>WST Song Preview</title>" in player.text
        assets = re.findall(r'(?:src|href)="(/static/admin[^"]+)"', player.text)
        assert len(assets) == 3
        for asset in assets:
            assert urlsplit(asset).query == version and client.get(asset).status_code == 200
        assert client.get("/api/admin/playlists").json() == {"playlists": []}
        for path in ("/", "/audio-test"):
            response = client.get(path)
            assert response.status_code == 200
            assert "/static/admin" not in response.text
            assert 'href="/admin"' not in response.text
