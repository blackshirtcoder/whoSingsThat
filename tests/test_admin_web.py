"""Static entrypoint and session-independent administrative access."""

import re
from pathlib import Path
from urllib.parse import urljoin, urlsplit

from fastapi.testclient import TestClient

from who_sings_that.web import ServerSettings, create_app


def test_admin_page_and_assets_work_without_game_membership(tmp_path: Path) -> None:
    app = create_app(ServerSettings(
        database_path=tmp_path / "admin.sqlite3",
        music_root=tmp_path / "music",
    ))
    with TestClient(app) as client:
        page = client.get("/admin")
        assert page.status_code == 200
        assert page.headers["content-type"].startswith("text/html")
        assert page.headers["cache-control"] == "no-store"
        assert "<h1>Who Sings That? Administration</h1>" in page.text
        assert 'aria-current="page">Playlists</a>' in page.text
        assert not client.cookies

        style = re.search(r'<link rel="stylesheet" href="([^"]+)"', page.text)
        script = re.search(r'<script type="module" src="([^"]+)"', page.text)
        assert style and script
        stylesheet, entrypoint = style[1], script[1]
        version = urlsplit(stylesheet).query
        assert version.startswith("v=") and urlsplit(entrypoint).query == version
        css = client.get(stylesheet)
        assert css.status_code == 200 and css.headers["content-type"].startswith("text/css")
        module = client.get(entrypoint)
        assert module.status_code == 200 and "javascript" in module.headers["content-type"]
        for name in ("admin-api", "admin-messages"):
            dependency = re.search(rf'from "(\./{name}\.js[^"]+)"', module.text)
            assert dependency and urlsplit(dependency[1]).query == version
            asset = client.get(urljoin(entrypoint, dependency[1]))
            assert asset.status_code == 200 and "javascript" in asset.headers["content-type"]

        assert client.get("/api/admin/playlists").json() == {"playlists": []}
        for path in ("/", "/audio-test"):
            response = client.get(path)
            assert response.status_code == 200
            assert "/static/admin" not in response.text
            assert 'href="/admin"' not in response.text
