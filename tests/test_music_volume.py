"""Production volume admission and rollback when removable storage disappears."""

import os
from time import monotonic, sleep

import pytest
from admin_fixture import create_app
from fastapi.testclient import TestClient
from test_catalog_metadata import write_test_mp3
from test_reconciliation_update import dump_database

from who_sings_that.catalog import music_volume, reconciliation
from who_sings_that.catalog.music_volume import guard_music_volume
from who_sings_that.catalog.reconciliation import reconcile_catalog
from who_sings_that.catalog.reconciliation_discovery import DiscoveryError
from who_sings_that.database import list_tracks
from who_sings_that.database.initialize import initialize_database
from who_sings_that.web import ServerSettings

pytestmark = pytest.mark.skipif(
    not os.path.isdir("/proc/self/fdinfo"), reason="requires Linux mount IDs"
)
UUID = "14FC-C1C5"
STATUS = "/api/admin/maintenance"


@pytest.fixture
def library(tmp_path, monkeypatch):
    root = tmp_path / "WST Music"
    root.mkdir()
    device = root.stat().st_dev
    monkeypatch.setattr(music_volume, "_volume_device", lambda uuid: device)
    return root


def absent(uuid):
    raise FileNotFoundError(f"Lost UUID link for {uuid}")


def test_startup_rejects_fallback_directory_before_opening_database(
    library, tmp_path, monkeypatch
):
    database = tmp_path / "disposable.sqlite3"
    initialize_database(database)
    before = database.read_bytes()
    monkeypatch.setattr(music_volume, "_volume_device", lambda uuid: -1)
    app = create_app(ServerSettings(database, library, music_volume_uuid=UUID))
    with pytest.raises(DiscoveryError, match="different device"), TestClient(app):
        pytest.fail("startup accepted a fallback directory")
    assert database.read_bytes() == before
    assert list(tmp_path.glob("disposable.sqlite3*")) == [database]
    assert not hasattr(app.state, "database_engine")


def test_guard_rejects_new_directory_even_on_same_device(library):
    with guard_music_volume(library, UUID) as require_volume:
        library.rename(library.with_name("original"))
        library.mkdir()
        with pytest.raises(DiscoveryError, match="directory or mount changed"):
            require_volume()


def test_guard_rejects_remount_even_with_same_inode(library, monkeypatch):
    with guard_music_volume(library, UUID) as require_volume:
        mount_ids = iter(("original", "replacement"))
        monkeypatch.setattr(music_volume, "_mount_id", lambda fd: next(mount_ids))
        with pytest.raises(DiscoveryError, match="directory or mount changed"):
            require_volume()


def test_guard_rejects_directory_read_failure(library, monkeypatch):
    def unreadable(fd):
        raise OSError("simulated directory I/O failure")

    with guard_music_volume(library, UUID) as require_volume:
        monkeypatch.setattr(os, "scandir", unreadable)
        with pytest.raises(DiscoveryError, match="directory I/O failure"):
            require_volume()


@pytest.mark.parametrize("operation", ["reconcile", "rebuild"])
@pytest.mark.parametrize(
    "when", ["before_discovery", "empty_discovery", "after_analysis"]
)
def test_volume_loss_fails_maintenance_and_preserves_database(
    library, tmp_path, monkeypatch, operation, when
):
    database = tmp_path / "disposable.sqlite3"
    initialize_database(database)
    file = library / "Artist - Song.mp3"
    write_test_mp3(file)
    app = create_app(ServerSettings(database, library, music_volume_uuid=UUID))

    with TestClient(app) as client:
        engine = app.state.database_engine
        reconcile_catalog(engine, library)
        assert len(list_tracks(engine)) == 1
        before = dump_database(engine)
        confirmation = client.get(f"{STATUS}/rebuild-confirmation").json()
        file.unlink()

        # An empty inventory is legitimate only while the startup volume is present.
        def lose_volume():
            monkeypatch.setattr(music_volume, "_volume_device", absent)

        if when == "before_discovery":
            lose_volume()
        elif when == "empty_discovery":
            discover = reconciliation.discover_catalog

            def lose_after_discovery(*args, **kwargs):
                result = discover(*args, **kwargs)
                assert result.observations == ()
                lose_volume()
                return result

            monkeypatch.setattr(
                reconciliation, "discover_catalog", lose_after_discovery
            )
        else:
            analyze = reconciliation.analyze_catalog

            def lose_after_analysis(*args, **kwargs):
                plan = analyze(*args, **kwargs)
                lose_volume()
                return plan

            monkeypatch.setattr(reconciliation, "analyze_catalog", lose_after_analysis)

        response = (
            client.post(f"{STATUS}/reconcile")
            if operation == "reconcile"
            else client.post(
                f"{STATUS}/rebuild",
                json={"confirmed_fingerprint": confirmation["fingerprint"]},
            )
        )
        assert response.status_code == 202, response.text
        deadline = monotonic() + 5
        while True:
            status = client.get(STATUS).json()
            if status["state"] != "running":
                break
            assert monotonic() < deadline, status
            sleep(0.01)
        assert status["state"] == "failed", status
        assert status["result"] is None
        assert dump_database(engine) == before
