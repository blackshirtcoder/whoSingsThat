import errno
import os
import socket
from collections import Counter
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import FrozenInstanceError, replace
from datetime import UTC, datetime
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace

import pytest
from sqlalchemy import Engine, create_engine, event
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session
from test_catalog_metadata import write_test_mp3

import who_sings_that.catalog.reconciliation_discovery as discovery
from who_sings_that.catalog import CatalogProblem, CatalogProblemCode, MediaStatus
from who_sings_that.catalog.fingerprint import recording_fingerprint
from who_sings_that.catalog.models import MetadataSource, MetadataStatus
from who_sings_that.database import StoredTrack, create_sqlite_engine
from who_sings_that.database.catalog_problems import (
    set_last_successful_reconciliation_at,
)
from who_sings_that.database.initialize import initialize_database
from who_sings_that.database.models import TrackRow


@pytest.fixture
def library(tmp_path: Path) -> Iterator[tuple[Engine, Path]]:
    database = tmp_path / "catalog.sqlite3"
    initialize_database(database)
    engine = create_sqlite_engine(database)
    root = tmp_path / "music"
    root.mkdir()
    yield engine, root
    engine.dispose()


def seed_catalog(engine: Engine, physical_size: int) -> tuple[StoredTrack, ...]:
    timestamp = datetime(2025, 6, 3, 14, 5, 1, 437, UTC)
    problem = CatalogProblem(CatalogProblemCode.FILE_MISSING, "gone from Áudio")
    tracks = (
        StoredTrack(
            2**60 + 1,
            timestamp,
            "A - Album.mp3",
            "A",
            "Album",
            0.52125,
            physical_size,
            MetadataSource.FILENAME,
            MetadataStatus.COMPLETE,
            MediaStatus.VALID,
            (),
            recording_fingerprint("A", "Album", 0.52125, physical_size),
        ),
        StoredTrack(
            2**60 + 23,
            timestamp,
            "B - Álbum.MP3",
            "Stored B",
            "Stored title",
            20.25,
            2291,
            MetadataSource.ID3,
            MetadataStatus.COMPLETE,
            MediaStatus.INVALID,
            (CatalogProblem(CatalogProblemCode.INVALID_MP3, "bad MPEG"),),
            "0123456789abcdef",
        ),
        StoredTrack(
            2**60 + 37,
            timestamp,
            "C - Missing.mp3",
            "C",
            "Missing",
            None,
            None,
            MetadataSource.FILENAME,
            MetadataStatus.COMPLETE,
            MediaStatus.MISSING,
            (problem,),
        ),
        StoredTrack(
            2**60 + 50,
            timestamp,
            "unknown.mp3",
            "Partial",
            None,
            1.25,
            None,
            MetadataSource.ID3,
            MetadataStatus.NEEDS_REVIEW,
            MediaStatus.VALID,
            (CatalogProblem(CatalogProblemCode.METADATA_MISSING, "no title"),),
        ),
    )
    with Session(engine) as session, session.begin():
        for track in tracks:
            session.add(
                TrackRow(
                    track_id=track.track_id,
                    created_at=track.created_at,
                    relative_path=track.relative_path,
                    artist=track.artist,
                    title=track.title,
                    duration_seconds=track.duration_seconds,
                    file_size_bytes=track.file_size_bytes,
                    fingerprint=track.fingerprint,
                    metadata_source=track.metadata_source.value,
                    metadata_status=track.metadata_status.value,
                    media_status=track.media_status.value,
                    problems=[
                        {"code": p.code.value, "message": p.message}
                        for p in track.problems
                    ],
                )
            )
        set_last_successful_reconciliation_at(session, timestamp)
    return tracks


def test_complete_detached_snapshot_from_read_only_catalog(library):
    engine, root = library
    first = root / "A - Album.mp3"
    write_test_mp3(first, artist="A", title="Album")
    expected = seed_catalog(engine, first.stat().st_size)
    write_test_mp3(root / "B - Álbum.MP3")
    write_test_mp3(root / "unknown.mp3")
    write_test_mp3(root / "different filename.mp3", artist="A", title="Album")
    database = Path(engine.url.database)
    original_database = database.read_bytes()
    files = {path: path.read_bytes() for path in root.iterdir()}

    readonly = create_engine(f"sqlite:///file:{database}?mode=ro&uri=true")
    queries = []
    event.listen(
        readonly,
        "before_cursor_execute",
        lambda conn, cursor, statement, *rest: queries.append(statement),
    )

    def check_session_closed(event):
        assert readonly.pool.checkedout() == 0

    try:
        snapshot = discovery.discover_catalog(
            readonly, root, on_progress=check_session_closed
        )
    finally:
        readonly.dispose()

    assert len(queries) == 1
    assert queries[0].lstrip().startswith("SELECT ")
    assert "FROM tracks" in queries[0]
    assert snapshot.existing_tracks == expected
    first, former_invalid, duplicate, no_tags = snapshot.observations
    assert first.healthy and first.metadata_source is MetadataSource.FILENAME
    assert (first.artist, first.title, first.duration_seconds) == (
        "A",
        "Album",
        0.52125,
    )
    assert first.fingerprint == expected[0].fingerprint
    assert former_invalid.healthy and (former_invalid.artist, former_invalid.title) == (
        "B",
        "Álbum",
    )
    assert duplicate.healthy and duplicate.metadata_source is MetadataSource.ID3
    assert duplicate.fingerprint == first.fingerprint
    assert no_tags.artist is None and no_tags.title is None
    assert no_tags.duration_seconds == first.duration_seconds
    assert no_tags.fingerprint is None and not no_tags.healthy

    for instance, field in [
        (snapshot, "existing_tracks"),
        (snapshot.existing_tracks[0], "track_id"),
        (snapshot.existing_tracks[2].problems[0], "message"),
        (no_tags, "relative_path"),
        (no_tags.problems[0], "message"),
    ]:
        with pytest.raises(FrozenInstanceError):
            setattr(instance, field, None)
    assert isinstance(snapshot.existing_tracks[2].problems, tuple)
    assert isinstance(no_tags.problems, tuple)
    assert database.read_bytes() == original_database
    assert {path: path.read_bytes() for path in root.iterdir()} == files


def test_empty_catalog_and_collection(library):
    engine, root = library
    events = []
    snapshot = discovery.discover_catalog(engine, root, on_progress=events.append)
    assert snapshot == discovery.DiscoverySnapshot((), ())
    assert discovery.discover_catalog(engine, root) == snapshot
    assert events == [
        discovery.EnumerationProgress(".", 0),
        discovery.EnumerationProgress(".", 0, complete=True),
    ]
    assert all(event.stage is discovery.DiscoveryStage.ENUMERATION for event in events)
    assert all(event.fraction is None for event in events)


def test_regular_entries_only_with_selected_root_symlink(library, monkeypatch):
    engine, root = library
    original = root / "Röck" / "Live" / "Á - T.Mp3"
    write_test_mp3(original)
    os.link(original, root / "Á - T.MP3")
    (root / "file-link.mp3").symlink_to(original)
    (root / "directory-link").symlink_to(original.parent, target_is_directory=True)
    (root / "broken.mp3").symlink_to(root / "missing")
    (original.parent / "ignore.mp3.wav").write_bytes(b"")
    os.mkfifo(root / "fifo.mp3")
    selected_root = root.with_name("selected")
    selected_root.symlink_to(root, target_is_directory=True)

    visited = []
    scanned = os.scandir
    inspect = discovery._inspect_track_metadata

    def scandir(directory):
        visited.append(directory.relative_to(root).as_posix())
        return scanned(directory)

    inspections = []

    def track_inspection(source, path, size):
        assert Counter(visited) == {".": 1, "Röck": 1, "Röck/Live": 1}
        inspections.append(path.as_posix())
        return inspect(source, path, size)

    monkeypatch.setattr(discovery.os, "scandir", scandir)
    monkeypatch.setattr(discovery, "_inspect_track_metadata", track_inspection)
    unix_socket = socket.socket(socket.AF_UNIX)
    try:
        unix_socket.bind(str(root / "socket.mp3"))
    except PermissionError:
        # Managed sandboxes can prohibit bind even for local Unix sockets.
        pass
    try:
        snapshot = discovery.discover_catalog(engine, selected_root)
    finally:
        unix_socket.close()
    assert (
        [item.relative_path for item in snapshot.observations]
        == inspections
        == [
            "Á - T.MP3",
            "Röck/Live/Á - T.Mp3",
        ]
    )
    assert snapshot.observations[0].fingerprint == snapshot.observations[1].fingerprint


@pytest.mark.parametrize("root_kind", ["missing", "file", "inaccessible"])
def test_failed_root(library, monkeypatch, root_kind):
    engine, root = library
    if root_kind == "missing":
        root.rmdir()
    elif root_kind == "file":
        root.rmdir()
        root.touch()
    else:

        def deny(directory):
            assert directory == root
            raise PermissionError("injected root access failure")

        monkeypatch.setattr(discovery.os, "scandir", deny)
    with pytest.raises(discovery.DiscoveryError, match=str(root)):
        discovery.discover_catalog(engine, root)


@pytest.mark.parametrize("failure", ["denied", "vanished", "unexpected"])
def test_failed_traversal_after_partial_inventory(library, monkeypatch, failure):
    engine, root = library
    seed_catalog(engine, 8360)
    database = Path(engine.url.database)
    original_database = database.read_bytes()
    bad = root / "bad"
    bad.mkdir()
    write_test_mp3(root / "A - Song.mp3")
    scanned = os.scandir

    def scandir(directory):
        if directory == bad:
            if failure == "denied":
                raise PermissionError("injected directory access failure")
            raise OSError(errno.EIO, "injected traversal failure")
        return scanned(directory)

    events = []

    def progress(update):
        events.append(update)
        if failure == "vanished" and update.relative_directory == "bad":
            bad.rmdir()

    monkeypatch.setattr(discovery.os, "scandir", scandir)
    with pytest.raises(discovery.DiscoveryError, match=str(bad)) as raised:
        discovery.discover_catalog(engine, root, on_progress=progress)
    assert isinstance(raised.value.__cause__, OSError)
    assert events[-1] == discovery.EnumerationProgress("bad", 1)
    assert database.read_bytes() == original_database


def test_directory_disappearing_while_iterator_open_is_fatal(library, monkeypatch):
    engine, root = library
    directory = root / "vanishing"
    directory.mkdir()
    scanned = os.scandir

    @contextmanager
    def scandir(path):
        with scanned(path) as entries:
            if path == directory:
                directory.rmdir()
            yield entries

    monkeypatch.setattr(discovery.os, "scandir", scandir)
    with pytest.raises(discovery.DiscoveryError, match=str(directory)):
        discovery.discover_catalog(engine, root)


def test_directory_replaced_before_visiting_is_fatal(library):
    engine, root = library
    directory = root / "replacement"
    write_test_mp3(directory / "A - Song.mp3")

    def replace_directory(update):
        if update.relative_directory == directory.name:
            directory.rename(root.with_name("moved"))
            directory.mkdir()

    with pytest.raises(discovery.DiscoveryError, match="replaced before"):
        discovery.discover_catalog(engine, root, on_progress=replace_directory)


def test_iteration_error_after_first_entry_is_fatal(library, monkeypatch):
    engine, root = library
    write_test_mp3(root / "A - Song.mp3")
    scanned = os.scandir

    def broken_iterator(entries):
        yield next(entries)
        raise OSError(errno.EIO, "injected iteration failure")

    @contextmanager
    def scandir(path):
        with scanned(path) as entries:
            yield broken_iterator(entries)

    monkeypatch.setattr(discovery.os, "scandir", scandir)
    events = []
    with pytest.raises(discovery.DiscoveryError, match="injected iteration failure"):
        discovery.discover_catalog(engine, root, on_progress=events.append)
    assert events[-1] == discovery.EnumerationProgress(".", 1)


def test_order_is_component_based_and_independent_of_scandir_order(
    library, monkeypatch
):
    engine, root = library
    ordered = [
        "A/e\u0301 - name.mp3",
        "A/É - Name.mp3",
        "A/é - name.mp3",
        "A-/A - Name.mp3",
        "beta/z - Name.mp3",
        "Z - Name.mp3",
    ]
    assert sorted(set(ordered), key=discovery.reconciliation_path_sort_key) == ordered
    for path in ordered:
        write_test_mp3(root / path)
    scanned = os.scandir

    @contextmanager
    def ordered_scandir(path):
        with scanned(path) as entries:
            yield iter(sorted(entries, key=lambda entry: entry.name, reverse=reverse))

    monkeypatch.setattr(discovery.os, "scandir", ordered_scandir)
    inspect = discovery._inspect_track_metadata
    inspection_order = []

    def track_inspection(source, path, size):
        inspection_order.append(path.as_posix())
        return inspect(source, path, size)

    monkeypatch.setattr(discovery, "_inspect_track_metadata", track_inspection)
    for reverse in (False, True):
        snapshot = discovery.discover_catalog(engine, root)
        assert [item.relative_path for item in snapshot.observations] == ordered
    assert inspection_order == ordered * 2


def test_contains_corrupt_read_denied_and_partial_id3_observations(
    library, monkeypatch
):
    engine, root = library
    (root / "A - Corrupt.mp3").write_bytes(b"corrupt")
    denied = root / "B - Denied.mp3"
    write_test_mp3(denied)
    write_test_mp3(root / "C unparsed.mp3", artist="Only Artist")
    write_test_mp3(root / "D - Valid.mp3")
    real_open = Path.open

    def open_path(path, *args, **kwargs):
        if path == denied:
            raise PermissionError("injected media access failure")
        return real_open(path, *args, **kwargs)

    monkeypatch.setattr(Path, "open", open_path)
    corrupt, unreadable, partial, valid = discovery.discover_catalog(
        engine, root
    ).observations
    assert corrupt.artist == "A" and corrupt.title == "Corrupt"
    assert corrupt.media_status is MediaStatus.INVALID and corrupt.file_size_bytes == 7
    assert corrupt.duration_seconds is None and corrupt.fingerprint is None
    assert corrupt.problems[0].code is CatalogProblemCode.INVALID_MP3
    assert unreadable.artist == "B" and unreadable.title == "Denied"
    assert unreadable.media_status is MediaStatus.UNREADABLE
    assert unreadable.file_size_bytes == denied.stat().st_size
    assert unreadable.problems[0].code is CatalogProblemCode.FILE_UNREADABLE
    assert partial.artist == "Only Artist" and partial.title is None
    assert partial.metadata_source is MetadataSource.ID3
    assert partial.metadata_status is MetadataStatus.NEEDS_REVIEW
    assert partial.media_status is MediaStatus.VALID and partial.duration_seconds > 0
    assert not any(item.healthy for item in (corrupt, unreadable, partial))
    assert valid.healthy


@pytest.mark.parametrize("duration", [None, float("inf"), 0.0, -1.0, 0.0001])
def test_duration_health_and_fingerprint_are_independent(
    library, monkeypatch, duration
):
    engine, root = library
    write_test_mp3(root / "A - Song.mp3")
    inspect = discovery._inspect_track_metadata

    def with_duration(source, path, size):
        return replace(inspect(source, path, size), duration_seconds=duration)

    monkeypatch.setattr(discovery, "_inspect_track_metadata", with_duration)
    (observation,) = discovery.discover_catalog(engine, root).observations
    assert observation.duration_seconds == duration
    assert observation.healthy is (duration == 0.0001)
    assert observation.fingerprint is None


@pytest.mark.parametrize(
    "replacement", ["missing", "symlink", "directory", "ancestor_link", "stat_denied"]
)
def test_unavailable_file_before_inspection(library, monkeypatch, replacement):
    engine, root = library
    track = root / "sub" / "A - Song.mp3"
    outside = root.with_name("outside")
    write_test_mp3(track)
    write_test_mp3(outside / track.name)

    def progress(update):
        if not isinstance(update, discovery.InspectionProgress):
            return
        if update.examined != 0:
            return
        if replacement != "stat_denied":
            track.unlink()
        if replacement == "symlink":
            track.symlink_to(outside / track.name)
        elif replacement == "directory":
            track.mkdir()
        elif replacement == "ancestor_link":
            track.parent.rmdir()
            track.parent.symlink_to(outside, target_is_directory=True)

    def fail_inspection(*args):
        pytest.fail("Unavailable paths must not be opened for inspection")

    if replacement == "stat_denied":
        lstat = Path.lstat

        def denied_lstat(path):
            if path == track:
                raise PermissionError("injected attribute access failure")
            return lstat(path)

        monkeypatch.setattr(Path, "lstat", denied_lstat)

    monkeypatch.setattr(discovery, "_inspect_track_metadata", fail_inspection)
    (observation,) = discovery.discover_catalog(
        engine, root, on_progress=progress
    ).observations
    assert (observation.artist, observation.title) == ("A", "Song")
    assert observation.file_size_bytes is None and observation.duration_seconds is None
    assert observation.fingerprint is None and not observation.healthy
    expected = (
        MediaStatus.MISSING if replacement == "missing" else MediaStatus.UNREADABLE
    )
    assert observation.media_status is expected


def test_disappearing_during_inspection_preserves_observed_facts(library, monkeypatch):
    engine, root = library
    track = root / "A - Song.mp3"
    write_test_mp3(track)
    size = track.stat().st_size
    inspect = discovery._inspect_track_metadata

    def unlink_during_inspection(source, path, size):
        track.unlink()
        return inspect(source, path, size)

    monkeypatch.setattr(discovery, "_inspect_track_metadata", unlink_during_inspection)
    (observation,) = discovery.discover_catalog(engine, root).observations
    assert observation.media_status is MediaStatus.MISSING
    assert observation.duration_seconds == pytest.approx(0.52125)
    assert observation.file_size_bytes == size
    assert observation.fingerprint == recording_fingerprint("A", "Song", 0.52125, size)
    assert not observation.healthy
    assert observation.problems[-1].code is CatalogProblemCode.FILE_MISSING


@pytest.mark.parametrize("change_twice", [False, True])
def test_retry_uses_only_final_attempt_and_counts_once(
    library, monkeypatch, change_twice
):
    engine, root = library
    track = root / "sub" / "A - Song.mp3"
    write_test_mp3(track)
    write_test_mp3(root / "sub" / "B - Good.mp3")
    (root / "sub" / "C - Bad.mp3").write_bytes(b"corrupt")
    attempts = []
    inspect = discovery._inspect_track_metadata

    def change_after_inspection(source, path, size):
        result = inspect(source, path, size)
        if path.name != track.name:
            return result
        attempts.append(size)
        if len(attempts) == 1:
            with track.open("ab") as output:
                output.write(b"\0" * 417)
        elif change_twice:
            before = track.stat()
            os.utime(track, ns=(before.st_atime_ns, before.st_mtime_ns + 17))
        return replace(result, title=f"Attempt {len(attempts)}")

    monkeypatch.setattr(discovery, "_inspect_track_metadata", change_after_inspection)
    events = []
    retry, good, bad = discovery.discover_catalog(
        engine, root, on_progress=events.append
    ).observations
    assert len(attempts) == 2 and attempts[1] == attempts[0] + 417
    assert retry.title == "Attempt 2" and retry.file_size_bytes == attempts[1]
    assert retry.healthy is not change_twice
    assert retry.fingerprint == recording_fingerprint(
        "A", retry.title, retry.duration_seconds, attempts[1]
    )
    if change_twice:
        assert retry.problems[-1].code is CatalogProblemCode.FILE_UNREADABLE
        assert "changed again" in retry.problems[-1].message
    assert good.healthy and not bad.healthy

    assert events[:6] == [
        discovery.EnumerationProgress(".", 0),
        discovery.EnumerationProgress("sub", 0),
        discovery.EnumerationProgress("sub", 1),
        discovery.EnumerationProgress("sub", 2),
        discovery.EnumerationProgress("sub", 3),
        discovery.EnumerationProgress(".", 3, complete=True),
    ]
    inspection = events[6:]
    assert all(
        event.stage is discovery.DiscoveryStage.INSPECTION for event in inspection
    )
    assert [event.relative_directory for event in inspection] == [
        ".",
        "sub",
        "sub",
        "sub",
    ]
    assert [event.examined for event in inspection] == [0, 1, 2, 3]
    assert [event.fraction for event in inspection] == [0, 1 / 3, 2 / 3, 1]
    assert [event.healthy for event in inspection] == (
        [0, 0, 1, 1] if change_twice else [0, 1, 2, 2]
    )
    assert all(event.enumerated == 3 for event in inspection)
    assert all(
        event.healthy + event.unhealthy == event.examined for event in inspection
    )


@pytest.mark.parametrize(
    "stop_at",
    ["before_catalog", "enumeration", "inspection_entry", "between", "return"],
)
def test_cancel_at_boundaries(library, stop_at):
    engine, root = library
    seed_catalog(engine, 8360)
    database = Path(engine.url.database)
    original_database = database.read_bytes()
    for title in ("First", "Second"):
        write_test_mp3(root / f"A - {title}.mp3")
    events = []
    queries = []
    event.listen(engine, "before_cursor_execute", lambda *args: queries.append(args[2]))

    def cancelled():
        if stop_at == "before_catalog":
            return True
        if not events:
            return False
        update = events[-1]
        if stop_at == "enumeration":
            return (
                isinstance(update, discovery.EnumerationProgress)
                and update.discovered == 1
            )
        examined = {"inspection_entry": 0, "between": 1, "return": 2}[stop_at]
        return (
            isinstance(update, discovery.InspectionProgress)
            and update.examined == examined
        )

    with pytest.raises(discovery.DiscoveryCancelled):
        discovery.discover_catalog(
            engine, root, on_progress=events.append, is_cancelled=cancelled
        )
    if stop_at == "before_catalog":
        assert not queries and not events
    elif stop_at == "enumeration":
        assert events[-1] == discovery.EnumerationProgress(".", 1)
    else:
        assert (
            events[-1].examined
            == {"inspection_entry": 0, "between": 1, "return": 2}[stop_at]
        )
    assert database.read_bytes() == original_database


def test_cancellation_before_retry(library, monkeypatch):
    engine, root = library
    track = root / "A - Song.mp3"
    write_test_mp3(track)
    inspect = discovery._inspect_track_metadata
    attempted = False
    events = []

    def change_after_inspection(source, path, size):
        nonlocal attempted
        assert not attempted
        attempted = True
        result = inspect(source, path, size)
        with track.open("ab") as output:
            output.write(b"x")
        return result

    monkeypatch.setattr(discovery, "_inspect_track_metadata", change_after_inspection)
    with pytest.raises(discovery.DiscoveryCancelled):
        discovery.discover_catalog(
            engine, root, on_progress=events.append, is_cancelled=lambda: attempted
        )
    assert events[-1] == discovery.InspectionProgress(".", 1, 0, 0, 0)


def test_failed_database_read_prevents_enumeration(tmp_path):
    path = tmp_path / "unmigrated.sqlite3"
    path.touch()
    engine = create_sqlite_engine(path)
    try:
        events = []
        with pytest.raises(
            discovery.DiscoveryError, match="could not read the existing catalog"
        ) as raised:
            discovery.discover_catalog(engine, tmp_path, on_progress=events.append)
        assert isinstance(raised.value.__cause__, OperationalError)
        assert events == [] and path.read_bytes() == b""
    finally:
        engine.dispose()


def test_unexpected_inspection_exception_propagates(library, monkeypatch):
    engine, root = library
    write_test_mp3(root / "A - Song.mp3")

    def fail_inspection(*args):
        raise RuntimeError("inspector bug")

    monkeypatch.setattr(discovery, "_inspect_track_metadata", fail_inspection)
    with pytest.raises(RuntimeError, match="inspector bug") as raised:
        discovery.discover_catalog(engine, root)
    assert type(raised.value) is RuntimeError


def test_progress_callback_error_propagates(library):
    engine, root = library
    write_test_mp3(root / "A - Song.mp3")

    def fail_callback(update):
        if update.discovered:
            raise OSError("callback bug")

    with pytest.raises(OSError, match="callback bug"):
        discovery.discover_catalog(engine, root, on_progress=fail_callback)


@pytest.mark.parametrize(
    ("name", "inspection", "media", "metadata", "unexamined"),
    [
        (
            "No delimiter.mp3",
            "readable",
            MediaStatus.VALID,
            MetadataStatus.NEEDS_REVIEW,
            False,
        ),
        (
            "No delimiter.mp3",
            "no access",
            MediaStatus.UNREADABLE,
            MetadataStatus.NEEDS_REVIEW,
            True,
        ),
        (
            "A - Title.mp3",
            "no access",
            MediaStatus.UNREADABLE,
            MetadataStatus.COMPLETE,
            False,
        ),
        (
            "No delimiter.mp3",
            "stream error",
            MediaStatus.INVALID,
            MetadataStatus.NEEDS_REVIEW,
            True,
        ),
        (
            "No delimiter.mp3",
            "corrupt",
            MediaStatus.INVALID,
            MetadataStatus.NEEDS_REVIEW,
            False,
        ),
    ],
)
def test_observation_separates_unexamined_tags_from_confirmed_missing_metadata(
    monkeypatch, name, inspection, media, metadata, unexamined
):
    header = bytes.fromhex("fffb9064")
    data = (header + bytes(417 - len(header))) * 20
    if inspection == "corrupt":
        data = b"not an MPEG or an ID3 tag"

    class UnreadableStream(BytesIO):
        def read(self, size=-1):
            if size == 0:
                return b""
            raise OSError("read failed after opening")

    def open_recording(path, mode):
        if inspection == "no access":
            raise PermissionError("open denied")
        if inspection == "stream error":
            return UnreadableStream(data)
        return BytesIO(data)

    monkeypatch.setattr(Path, "open", open_recording)
    monkeypatch.setattr(
        discovery,
        "_recording_stat",
        lambda *args: SimpleNamespace(st_size=len(data), st_mtime_ns=0),
    )
    observation = discovery._observe_recording(Path("synthetic"), Path(name), None)
    assert observation.media_status is media
    assert observation.metadata_status is metadata
    assert observation.metadata_unexamined is unexamined
    assert (
        CatalogProblemCode.METADATA_MISSING
        in {item.code for item in observation.problems}
    ) == (metadata is MetadataStatus.NEEDS_REVIEW)
