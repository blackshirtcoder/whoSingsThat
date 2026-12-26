"""Exercise real rsync against disposable trees with synthetic mount identities."""

import fcntl
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from tools import sync_music


@pytest.fixture
def setup(tmp_path, monkeypatch):
    if shutil.which("rsync") is None:
        pytest.skip("rsync is required")
    nas = tmp_path / "NAS"
    ssd = tmp_path / "SSD"
    nas.mkdir()
    ssd.mkdir()
    source = nas / "Musique"
    destination = ssd / "WST Music"
    folders = ["Genre Café/Artist One", "Other"]
    for folder in folders:
        (source / folder).mkdir(parents=True)
    data = {
        "source_mount": str(nas),
        "source_mount_source": "//synology01/syn01",
        "source_root": str(source),
        "destination_mount": str(ssd),
        "destination_uuid": "14FC-C1C5",
        "destination_root": str(destination),
        "folders": folders,
    }
    config_path = tmp_path / "config.json"
    config_path.write_text(json.dumps(data), encoding="utf-8")
    mounts = {
        10: sync_music.Mount("0:12", "/", nas, "cifs", "//synology01/syn01"),
        20: sync_music.Mount("8:2", "/", ssd, "exfat", "/dev/test"),
    }

    def fixture_mount_id(fd):
        path = Path(os.readlink(f"/proc/self/fd/{fd}"))
        if path.is_relative_to(nas):
            return 10
        if path.is_relative_to(ssd):
            return 20
        return 1

    monkeypatch.setattr(sync_music, "mount_id", fixture_mount_id)
    monkeypatch.setattr(sync_music, "mount_table", lambda: mounts)
    monkeypatch.setattr(
        sync_music, "uuid_device", lambda uuid: {"14FC-C1C5": "8:2"}[uuid]
    )
    return data, config_path, source, destination, mounts


def test_preview_apply_repeat_and_changes(setup, capfd):
    data, config_path, source, destination, _ = setup
    folder = data["folders"][0]
    album = source / folder
    target = destination / folder
    track = album / "Chanson été.mp3"
    track.write_text("original")
    os.utime(track, (1700000000, 1700000000))
    (album / "Removed.mp3").write_text("remove")
    (album / "Renamed.mp3").write_text("rename")
    (source / "Other/keep.mp3").write_text("retained")
    os.utime(album, (1700000000, 1700000000))
    unrelated = destination.parent / "family photo.jpg"
    unrelated.write_text("unrelated")

    config = sync_music.load_config(config_path)
    sync_music.run_sync(config, False)
    assert "Chanson été.mp3" in capfd.readouterr().out
    assert not destination.exists()
    sync_music.run_sync(config, True)
    assert (target / track.name).read_text() == "original"
    original = (target / track.name).stat()
    assert original.st_mtime == track.stat().st_mtime
    assert target.stat().st_mtime == album.stat().st_mtime
    capfd.readouterr()
    sync_music.run_sync(config, True)
    assert (
        re.findall(
            r"^Files transferred +([0-9,]+)$", capfd.readouterr().out, re.MULTILINE
        )
        == ["0"] * 3
    )
    assert (target / track.name).stat().st_ino == original.st_ino

    track.write_text("modified recording")
    os.utime(track, (1700000000, 1700000000))
    (album / "New.mp3").write_text("new")
    (album / "Removed.mp3").unlink()
    (album / "Renamed.mp3").rename(album / "New name.mp3")
    (source / "Other/keep.mp3").unlink()
    data["folders"] = [folder]
    config_path.write_text(json.dumps(data), encoding="utf-8")
    config = sync_music.load_config(config_path)
    capfd.readouterr()
    sync_music.run_sync(config, False)
    assert "*deleting" in capfd.readouterr().out
    assert (target / "Removed.mp3").exists()
    assert (target / track.name).read_text() == "original"
    assert not (target / "New.mp3").exists()
    sync_music.run_sync(config, True)
    assert {file.name: file.read_text() for file in target.iterdir()} == {
        track.name: "modified recording",
        "New.mp3": "new",
        "New name.mp3": "rename",
    }
    assert unrelated.read_text() == "unrelated"
    assert (destination / "Other/keep.mp3").read_text() == "retained"


@pytest.mark.parametrize("checksum", [False, True], ids=["default", "checksum"])
@pytest.mark.parametrize(
    ("updated_content", "updated_mtime"),
    [
        ("longer replacement", 1700000001),
        ("modified", 1700000003),
        ("modified", 1700000001),
    ],
    ids=["size-changed", "mtime-changed", "size-and-mtime-match"],
)
def test_rsync_comparison(setup, capfd, checksum, updated_content, updated_mtime):
    _, config_path, source, destination, _ = setup
    config = sync_music.load_config(config_path)
    track = source / "Other/Track.mp3"
    copied = destination / "Other/Track.mp3"
    track.write_text("original")
    os.utime(track, (1700000001, 1700000001))
    sync_music.run_sync(config, True)

    track.write_text(updated_content)
    os.utime(track, (updated_mtime, updated_mtime))
    detected = (
        checksum
        or len(updated_content) != len("original")
        or updated_mtime != 1700000001
    )
    capfd.readouterr()
    sync_music.run_sync(config, False, checksum=checksum)
    assert (track.name in capfd.readouterr().out) == detected
    assert copied.read_text() == "original"
    sync_music.run_sync(config, True, checksum=checksum)
    assert copied.read_text() == (updated_content if detected else "original")
    assert copied.stat().st_mtime == track.stat().st_mtime

    capfd.readouterr()
    sync_music.run_sync(config, False, checksum=checksum)
    preview = capfd.readouterr().out
    for label in ("Created", "Deleted", "Files transferred"):
        assert re.findall(rf"^{label} +([0-9,]+)$", preview, re.MULTILINE) == ["0"] * 3
    assert track.name not in preview


def test_cli_checksum_is_explicit_per_run(setup, monkeypatch, capfd):
    data, path, source, destination, _ = setup
    track = source / "Other/Track.mp3"
    copied = destination / "Other/Track.mp3"
    copied.parent.mkdir(parents=True)
    for file, content in ((track, "modified"), (copied, "original")):
        file.write_text(content)
        os.utime(file, (1700000001, 1700000001))

    commands = []
    popen = subprocess.Popen

    def record(command, **kwargs):
        commands.append(command)
        return popen(command, **kwargs)

    monkeypatch.setattr(subprocess, "Popen", record)
    for flags, expected in (
        ([], "original"),
        (["--apply"], "original"),
        (["--checksum"], "original"),
        (["--checksum", "--apply"], "modified"),
        ([], "modified"),
    ):
        commands.clear()
        monkeypatch.setattr("sys.argv", ["sync-music", str(path), *flags])
        assert sync_music.main() == 0
        output = capfd.readouterr().out
        checksum = "--checksum" in flags
        assert len(commands) == len(data["folders"])
        for command in commands:
            assert ("--checksum" in command) == checksum
            assert ("--dry-run" in command) == ("--apply" not in flags)
        assert (track.name in output) == checksum
        assert copied.read_text() == expected


@pytest.mark.parametrize(
    "failure", ["nas missing", "nas wrong", "ssd missing", "ssd wrong", "uuid missing"]
)
def test_mount_failure(setup, monkeypatch, failure):
    _, config_path, _, destination, mounts = setup
    if failure == "nas missing":
        del mounts[10]
    elif failure == "nas wrong":
        monkeypatch.setitem(
            mounts,
            10,
            sync_music.Mount(
                "0:12",
                "/",
                mounts[10].point,
                "cifs",
                "//unexpected/share",
            ),
        )
    elif failure == "ssd missing":
        del mounts[20]
    elif failure == "ssd wrong":
        monkeypatch.setattr(sync_music, "uuid_device", lambda uuid: "8:3")
    else:

        def missing_uuid(uuid):
            raise FileNotFoundError(uuid)

        monkeypatch.setattr(sync_music, "uuid_device", missing_uuid)
    with pytest.raises((OSError, sync_music.SyncError)):
        sync_music.run_sync(sync_music.load_config(config_path), True)
    assert not destination.exists()


@pytest.mark.parametrize(
    "failure", ["missing", "source link", "destination link", "nested mount"]
)
def test_all_mappings_validated_before_write(setup, tmp_path, failure):
    _, config_path, source, destination, mounts = setup
    outside = tmp_path / "outside"
    outside.mkdir()
    if failure in ("missing", "source link"):
        (source / "Other").rmdir()
        if failure == "source link":
            (source / "Other").symlink_to(outside)
    elif failure == "destination link":
        destination.mkdir()
        (destination / "Other").symlink_to(outside)
    else:
        mounts[30] = sync_music.Mount("8:4", "/", source / "Other", "ext4", "/dev/test")
    with pytest.raises((OSError, sync_music.SyncError)):
        sync_music.run_sync(sync_music.load_config(config_path), True)
    assert not (destination / "Genre Café").exists()
    assert not list(outside.iterdir())


@pytest.mark.parametrize(
    "folders",
    [
        [],
        ["../escape"],
        ["/absolute"],
        ["a//b"],
        ["a", "a/b"],
        ["Á", "á"],
        ["A/b", "a/c"],
        [7],
        ["a", "a"],
    ],
)
def test_invalid_selections(setup, folders):
    data, config_path, _, _, _ = setup
    data["folders"] = folders
    config_path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(sync_music.SyncError):
        sync_music.load_config(config_path)


@pytest.mark.parametrize(
    "failure", ["duplicate key", "mount overlap", "whole SSD", "invalid JSON"]
)
def test_invalid_configuration(setup, failure):
    data, config_path, _, _, _ = setup
    if failure == "mount overlap":
        data["destination_mount"] = str(Path(data["source_mount"]) / "ssd")
        data["destination_root"] = str(Path(data["destination_mount"]) / "WST Music")
    if failure == "whole SSD":
        data["destination_root"] = data["destination_mount"]
    content = json.dumps(data)
    if failure == "duplicate key":
        content = '{"folders": [],' + content[1:]
    if failure == "invalid JSON":
        content = "{"
    config_path.write_text(content, encoding="utf-8")
    with pytest.raises((ValueError, sync_music.SyncError)):
        sync_music.load_config(config_path)


def test_failed_rsync_and_retry(setup, monkeypatch, capfd):
    _, config_path, source, destination, _ = setup
    config = sync_music.load_config(config_path)
    (source / "Other/new.mp3").write_text("new")
    (destination / "Other").mkdir(parents=True)
    stale = destination / "Other/stale.mp3"
    stale.write_text("stale")
    real_run = sync_music.run_rsync

    def fail_first_transfer(rsync, source_fd, destination_fd, apply, gid, checksum):
        if Path(os.readlink(f"/proc/self/fd/{source_fd}")).name == "Other":
            raise subprocess.CalledProcessError(23, rsync)
        return real_run(rsync, source_fd, destination_fd, apply, gid, checksum)

    monkeypatch.setattr(sync_music, "run_rsync", fail_first_transfer)
    monkeypatch.setattr("sys.argv", ["sync-music", str(config_path), "--apply"])
    assert sync_music.main() == 23
    output = capfd.readouterr()
    assert "rsync failed with status 23" in output.err
    assert "APPLY complete" not in output.out
    assert "APPLY totals" not in output.out
    assert stale.read_text() == "stale"
    monkeypatch.setattr(sync_music, "run_rsync", real_run)
    sync_music.run_sync(config, True)
    assert not stale.exists()
    assert (destination / "Other/new.mp3").read_text() == "new"


def test_mount_changed_between_transfers(setup, monkeypatch):
    _, config_path, source, destination, mounts = setup
    (source / "Other/new.mp3").write_text("new")
    real_run = sync_music.run_rsync

    def change_mount(*args):
        real_run(*args)
        del mounts[20]

    monkeypatch.setattr(sync_music, "run_rsync", change_mount)
    with pytest.raises(sync_music.SyncError, match="mounted destination"):
        sync_music.run_sync(sync_music.load_config(config_path), True)
    assert not (destination / "Other").exists()


def test_source_read_error_prevents_deletion(setup, capfd):
    if os.geteuid() == 0:
        pytest.skip("unreadable directory fixture requires an unprivileged user")
    _, config_path, source, destination, _ = setup
    config = sync_music.load_config(config_path)
    blocked = source / "Other/blocked"
    blocked.mkdir()
    (blocked / "song.mp3").write_text("source")
    (destination / "Other").mkdir(parents=True)
    stale = destination / "Other/stale.mp3"
    stale.write_text("stale")
    blocked.chmod(0)
    try:
        with pytest.raises(subprocess.CalledProcessError) as error:
            sync_music.run_sync(config, True)
        assert error.value.returncode == 23
        output = capfd.readouterr()
        assert "Permission denied" in output.err
        assert "skipping file deletion" in output.out
        assert "APPLY complete" not in output.out
        assert stale.read_text() == "stale"
    finally:
        blocked.chmod(0o700)
    sync_music.run_sync(config, True)
    assert not stale.exists()
    assert (destination / "Other/blocked/song.mp3").read_text() == "source"


def test_system_cli_through_home_style_symlink_rejects_ordinary_directories(
    setup, tmp_path
):
    _, config_path, _, destination, _ = setup
    link = tmp_path / "sync-music"
    link.symlink_to(Path(sync_music.__file__).resolve())
    result = subprocess.run(
        [link, config_path, "--apply"], check=False, capture_output=True, text=True
    )
    assert result.returncode == 1
    assert "Expected CIFS share" in result.stderr
    assert not destination.exists()


@pytest.mark.parametrize(
    "filename,root",
    [
        ("music-sync.example.json", "/mnt/extreme-ssd/WST Music"),
        ("wxclock-music.json", "/srv/wst/music"),
    ],
)
def test_host_configs(filename, root):
    config = sync_music.load_config(Path("tools") / filename)
    assert config.source_root == Path("/mnt/synology01/audio/Music")
    assert config.destination_root == Path(root)
    assert config.folders == (
        ("BigBand & Jazz (mine)",),
        ("Ragtime",),
        ("Rock",),
        ("Country",),
    )


def test_local_music_expansion(setup, monkeypatch, capfd):
    data, path, source, destination, mounts = setup
    uuid = json.loads(Path("tools/wxclock-music.json").read_text())["destination_uuid"]
    data.update(destination_mount="/", destination_uuid=uuid, folders=["Other"])
    path.write_text(json.dumps(data))
    mounts[1] = sync_music.Mount("8:2", "/", Path("/"), "ext4", "/dev/test")
    del mounts[20]
    monkeypatch.setattr(sync_music, "uuid_device", lambda key: {uuid: "8:2"}[key])
    monkeypatch.setattr(
        sync_music,
        "mount_id",
        lambda fd: (
            10
            if Path(os.readlink(f"/proc/self/fd/{fd}")).is_relative_to(source.parent)
            else 1
        ),
    )
    destination.mkdir()
    with pytest.raises(sync_music.SyncError):
        sync_music.run_sync(sync_music.load_config(path), True)
    # The overflow group in a user namespace may have no writable mapping.
    gid = next(
        (g for g in os.getgroups() if g not in (os.getgid(), 65534)), os.getgid()
    )
    monkeypatch.setattr(sync_music, "local_group", lambda fd: gid)
    (source / "Country/Album").mkdir(parents=True)
    (source / "Country/Album/song.mp3").write_text("new")
    monkeypatch.setattr("sys.argv", ["sync-music", str(path)])
    assert sync_music.main() == 0
    assert not list(destination.iterdir())
    sync_music.run_sync(sync_music.load_config(path), True)
    assert not (destination / "Country").exists()
    data["folders"].append("Country")
    path.write_text(json.dumps(data))
    assert sync_music.main() == 0
    assert not (destination / "Country").exists()
    assert "song.mp3" in capfd.readouterr().out
    sync_music.run_sync(sync_music.load_config(path), True)
    song = destination / "Country/Album/song.mp3"
    assert song.read_text() == "new"
    for item in (song, song.parent, song.parent.parent):
        assert item.stat().st_gid == gid
        assert item.stat().st_mode & 0o7777 == (0o640 if item == song else 0o750)


def test_concurrent_apply_refused(setup):
    _, path, _, destination, _ = setup
    fd = os.open(destination.parent, os.O_RDONLY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        with pytest.raises(sync_music.SyncError, match="running"):
            sync_music.run_sync(sync_music.load_config(path), True)
    finally:
        os.close(fd)
    assert not destination.exists()


def test_interruption_then_retry(setup, monkeypatch, capfd):
    data, path, source, destination, _ = setup
    for folder in data["folders"]:
        (source / folder / "track").write_text(folder)
    real = sync_music.run_rsync

    def interrupt(*args):
        real(*args)
        raise KeyboardInterrupt

    monkeypatch.setattr("sys.argv", ["sync-music", str(path), "--apply"])
    with monkeypatch.context() as patch:
        patch.setattr(sync_music, "run_rsync", interrupt)
        assert sync_music.main() == 130
    assert "interrupted" in capfd.readouterr().err
    assert (destination / data["folders"][0] / "track").exists()
    assert not (destination / "Other").exists()
    assert sync_music.main() == 0
    for folder in data["folders"]:
        assert (destination / folder / "track").read_text() == folder


def test_summary_alignment_and_units(capsys):
    sync_music.print_stats(
        {
            "Number of created files": 12,
            "Total transferred file size": 12345,
        }
    )
    assert capsys.readouterr().out.splitlines() == [
        "Created               12",
        "Transferred size  12,345 bytes",
    ]


@pytest.mark.parametrize(
    ("tty", "no_color", "expect_color"),
    [(True, False, True), (False, False, False), (True, True, False)],
    ids=["terminal", "redirected", "no-color"],
)
def test_presentation_colors(setup, monkeypatch, capsys, tty, no_color, expect_color):
    _, config_path, source, destination, _ = setup
    (source / "Other/New.mp3").write_bytes(b"x" * 1234)
    (destination / "Other").mkdir(parents=True)
    (destination / "Other/Stale.mp3").touch()
    monkeypatch.setattr(sync_music.sys.stdout, "isatty", lambda: tty)
    monkeypatch.setattr(sync_music.sys.stderr, "isatty", lambda: tty)
    monkeypatch.delenv("NO_COLOR", raising=False)
    if no_color:
        monkeypatch.setenv("NO_COLOR", "")
    sync_music.run_sync(sync_music.load_config(config_path), False)
    sync_music.message("Example error", 91, sync_music.sys.stderr)
    output = capsys.readouterr()
    if expect_color:
        assert "\x1b[96m\nPREVIEW 'Other'\x1b[0m" in output.out
        assert "\x1b[91m*deleting" in output.out
        assert "\x1b[92mCreated" in output.out
        assert "\x1b[93m1,234\x1b[0m bytes" in output.out
        assert "\x1b[92mPREVIEW complete\x1b[0m" in output.out
        assert output.err == "\x1b[91mExample error\x1b[0m\n"
    else:
        assert "\x1b" not in output.out + output.err


def test_preview_aggregates_real_rsync_stats(setup, capsys):
    data, config_path, source, destination, _ = setup
    for folder, size in zip(data["folders"], (1234, 5678), strict=True):
        (source / folder / "New.mp3").write_bytes(b"x" * size)
        (destination / folder).mkdir(parents=True)
    (destination / "Other/Stale.mp3").touch()
    sync_music.run_sync(sync_music.load_config(config_path), False)
    output = capsys.readouterr().out
    assert "\r" in output and "(xfr#" in output
    assert output.count(">f+++++++++ New.mp3") == 2
    assert "*deleting   Stale.mp3" in output
    _, totals = output.split("PREVIEW totals (2 selected directories)\n")
    assert re.search(r"^Created +2$", totals, re.MULTILINE)
    assert re.search(r"^Deleted +1$", totals, re.MULTILINE)
    assert re.search(r"^Files transferred +2$", totals, re.MULTILINE)
    assert re.search(r"^Transferred size +6,912 bytes$", totals, re.MULTILINE)
    assert re.search(r"^Elapsed +[\d,]+\.\d{3} s$", totals, re.MULTILINE)
    assert totals.endswith("PREVIEW complete\n")


def test_progress_is_forwarded_before_producer_finishes(monkeypatch, capsys):
    # The producer waits for proof that its progress reached stdout without a newline.
    producer = """
import os
import select
os.write(1, b"\\r50% (xfr#1)")
if not select.select([0], [], [], 3)[0] or os.read(0, 1) != b"y":
    raise SystemExit(42)
os.write(1, b"\\n>f+++++++++ Track.mp3\\nNumber of created files: 1\\n")
"""
    with subprocess.Popen(
        [sync_music.sys.executable, "-c", producer],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    ) as process:
        stdout = sync_music.sys.stdout
        original_write = stdout.write

        def release_on_progress(fragment):
            if "50% (xfr#1)" in fragment:
                process.stdin.write(b"y")
                process.stdin.flush()
            return original_write(fragment)

        monkeypatch.setattr(stdout, "write", release_on_progress)
        assert sync_music.stream_rsync(process) == {"Number of created files": 1}
        assert process.wait() == 0
    assert capsys.readouterr().out == "\r50% (xfr#1)\n>f+++++++++ Track.mp3\n"
