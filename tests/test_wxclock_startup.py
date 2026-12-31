"""Exercise the wxclock base unit and application without M04 files."""

import shutil
import subprocess
from pathlib import Path

from fastapi.testclient import TestClient

from who_sings_that.database.initialize import initialize_database
from who_sings_that.web import ServerSettings, create_app


def test_base_units_without_publication_drop_in(tmp_path):
    record = Path("docs/wxclock-m03.md").read_text()
    for name, executable in (
        ("wst.service", "/opt/wst/venv/bin/python"),
        ("wst-input.service", "/usr/sbin/nft"),
    ):
        unit = (
            record.split(f"### /etc/systemd/system/{name}\n")[1]
            .split("```ini\n")[1]
            .split("```")[0]
        )
        assert executable in unit
        if name == "wst.service":
            assert "Requires=wst-input.service" in unit
            assert "ReadOnlyPaths=/srv/wst/music" in unit
            assert "ReadWritePaths=/var/lib/wst" in unit
            assert "User=wst" in unit
            assert "InaccessiblePaths=-/mnt" in unit
            assert "ExecCondition" not in unit and "music-" not in unit
        # Offline unit verification only. Host executables need not be installed.
        (tmp_path / name).write_text(unit.replace(executable, "/bin/true"))
    player = Path("deploy/wxclock/player")
    (tmp_path / "wst.service.d").mkdir()
    shutil.copy(player / "50-player.conf", tmp_path / "wst.service.d")
    shutil.copy(player / "wst-private.socket", tmp_path)
    if shutil.which("systemd-analyze"):
        subprocess.run(
            [
                "systemd-analyze",
                "verify",
                "--man=no",
                tmp_path / "wst.service",
                tmp_path / "wst-private.socket",
                tmp_path / "wst-input.service",
            ],
            check=True,
        )


def test_startup_without_nas_or_manifest(tmp_path):
    music = tmp_path / "music"
    (music / "Rock").mkdir(parents=True)
    database = tmp_path / "disposable.sqlite3"
    initialize_database(database)
    with TestClient(create_app(ServerSettings(database, music))) as client:
        assert client.get("/api/admin/catalog").status_code == 404
