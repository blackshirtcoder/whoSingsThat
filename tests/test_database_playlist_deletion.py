from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from dataclasses import replace
from datetime import UTC, datetime
from itertools import pairwise
from pathlib import Path
from sqlite3 import SQLITE_BUSY, connect
from threading import Event
from uuid import UUID

import pytest
from sqlalchemy import Engine, event, insert
from sqlalchemy.exc import OperationalError
from test_database_history import history_snapshot
from test_database_playlists import (
    import_three_tracks,
    insert_inclusions,
    track_metadata,
)

from who_sings_that.catalog import MediaStatus
from who_sings_that.database import (
    AffectedPlaylist,
    PlaylistDeletionConflictError,
    PlaylistGraphIntegrityError,
    PlaylistNotFoundError,
    add_tracks_to_playlist,
    create_playlist_with_composition,
    create_sqlite_engine,
    delete_playlist,
    delete_playlist_if_confirmed,
    get_completed_game_history,
    get_playlist_by_id,
    import_tracks,
    list_tracks,
    preview_playlist_deletion,
    resolve_playlist,
    save_completed_game_history,
    update_playlist,
    upgrade_database,
)
from who_sings_that.database.models import PlaylistRow
from who_sings_that.domain import SelectedPlaylistSnapshot


@pytest.fixture
def database(tmp_path: Path) -> Iterator[Engine]:
    path = tmp_path / "deletion.sqlite3"
    upgrade_database(path)
    engine = create_sqlite_engine(path)
    try:
        yield engine
    finally:
        engine.dispose()


@pytest.fixture
def other_connection(database: Engine) -> Iterator[Engine]:
    engine = create_sqlite_engine(database.url.database)
    try:
        yield engine
    finally:
        engine.dispose()


def playlist(
    database: Engine,
    name: str,
    *,
    tracks: tuple[int, ...] = (),
    children: tuple[str, ...] = (),
) -> str:
    return create_playlist_with_composition(
        database, name, track_ids=tracks, child_playlist_ids=children
    ).playlist.playlist_id


def composition_rows(database: Engine) -> dict[str, list]:
    with database.connect() as connection:
        return {
            table: connection.exec_driver_sql(
                f"SELECT * FROM {table} ORDER BY rowid"
            ).all()
            for table in ("playlists", "playlist_tracks", "playlist_inclusions")
        }


def test_preview_empty_unreferenced_and_flat_unreferenced(
    database: Engine, other_connection: Engine
) -> None:
    first, second, _ = import_three_tracks(database)
    empty = playlist(database, "Empty")
    flat = playlist(database, "Flat", tracks=(second, first))
    saved = composition_rows(database)
    with other_connection.begin() as writer:
        # Preview requires no writer intent, even with another writer reserved.
        writer.exec_driver_sql("BEGIN IMMEDIATE")
        for target, name, count in [(empty, "Empty", 0), (flat, "Flat", 2)]:
            impact = preview_playlist_deletion(database, target)
            assert (impact.playlist_id, impact.name, impact.resolved_track_count) == (
                target,
                name,
                count,
            )
            assert impact.affected_playlists == ()
            assert impact == preview_playlist_deletion(database, target)
    assert composition_rows(database) == saved
    with pytest.raises(PlaylistNotFoundError):
        preview_playlist_deletion(database, "unknown")


def test_diamond_overlap_and_atomic_deletion_preserve_stored_data(
    database: Engine,
) -> None:
    shared, ordinary, survivor = import_three_tracks(database)
    disabled, ineligible = (
        track.track_id
        for track in import_tracks(
            database,
            [
                track_metadata("Disabled.mp3"),
                track_metadata("Missing.mp3", media_status=MediaStatus.MISSING),
            ],
        )
    )
    with database.begin() as connection:
        connection.exec_driver_sql(
            "UPDATE tracks SET enabled = 0 WHERE track_id = ?", (disabled,)
        )
    catalog = list_tracks(database)
    assert any(track.track_id == disabled and not track.enabled for track in catalog)
    assert any(
        track.track_id == ineligible and not track.is_catalog_eligible
        for track in catalog
    )
    leaf = playlist(database, "Leaf", tracks=(shared, disabled))
    target = playlist(
        database, "Target", tracks=(ordinary, ineligible), children=(leaf,)
    )
    alternate = playlist(database, "Alternate", tracks=(survivor,), children=(leaf,))
    partial = playlist(
        database, "Partial", tracks=(shared,), children=(target, alternate)
    )
    complete = playlist(database, "Complete", children=(target,))
    zero = playlist(
        database,
        "Zero",
        tracks=(ordinary, ineligible),
        children=(partial, complete, target),
    )
    top = playlist(database, "Top", children=(partial, complete))
    target_row = get_playlist_by_id(database, target)
    assert target_row is not None
    history = replace(
        history_snapshot(),
        selected_playlists=(
            SelectedPlaylistSnapshot(target, "Target", target_row.created_at, 4),
        ),
    )
    save_completed_game_history(database, history)

    saved = composition_rows(database)
    impact = preview_playlist_deletion(database, target)
    assert impact.resolved_track_count == 4
    expected = [
        AffectedPlaylist(partial, "Partial", True, 5, 3, (ordinary, ineligible)),
        AffectedPlaylist(
            complete,
            "Complete",
            True,
            4,
            0,
            tuple(sorted((shared, ordinary, disabled, ineligible))),
        ),
        AffectedPlaylist(zero, "Zero", True, 5, 5, ()),
        AffectedPlaylist(top, "Top", False, 5, 3, (ordinary, ineligible)),
    ]
    assert impact.affected_playlists == tuple(
        sorted(expected, key=lambda item: item.playlist_id)
    )
    assert {item.name: item.lost_track_count for item in impact.affected_playlists} == {
        "Partial": 2,
        "Complete": 4,
        "Zero": 0,
        "Top": 2,
    }
    assert composition_rows(database) == saved

    delete_playlist_if_confirmed(
        database, target, confirmed_fingerprint=impact.fingerprint
    )
    assert composition_rows(database) == {
        "playlists": [row for row in saved["playlists"] if row[0] != target],
        "playlist_tracks": [
            row for row in saved["playlist_tracks"] if row[0] != target
        ],
        "playlist_inclusions": [
            row for row in saved["playlist_inclusions"] if target not in row
        ],
    }
    assert list_tracks(database) == catalog
    assert get_completed_game_history(database, history.game_session_id) == history
    for root, expected_ids in [
        (leaf, {shared, disabled}),
        (alternate, {survivor, shared, disabled}),
        (partial, {survivor, shared, disabled}),
        (complete, set()),
        (zero, {ordinary, ineligible, survivor, shared, disabled}),
        (top, {survivor, shared, disabled}),
    ]:
        assert set(resolve_playlist(database, root).resolved_track_ids) == expected_ids


def test_deep_ancestor_chain_resolves_without_python_recursion(
    database: Engine,
) -> None:
    first, _, _ = import_three_tracks(database)
    ids = [str(UUID(int=index)) for index in range(1, 1_251)]
    with database.begin() as connection:
        connection.execute(
            insert(PlaylistRow),
            [
                {
                    "playlist_id": playlist_id,
                    "name": f"Playlist {index}",
                    "name_key": f"playlist {index}",
                    "created_at": datetime.now(UTC),
                }
                for index, playlist_id in enumerate(ids)
            ],
        )
    insert_inclusions(database, *pairwise(ids))
    add_tracks_to_playlist(database, ids[-1], [first])

    impact = preview_playlist_deletion(database, ids[-1])
    assert impact.resolved_track_count == 1
    assert [item.playlist_id for item in impact.affected_playlists] == ids[:-1]
    assert (
        sum(item.directly_references_target for item in impact.affected_playlists) == 1
    )
    assert impact.affected_playlists[-1].directly_references_target
    assert {
        (item.before_track_count, item.after_track_count, item.lost_track_ids)
        for item in impact.affected_playlists
    } == {(1, 0, (first,))}
    delete_playlist_if_confirmed(
        database, ids[-1], confirmed_fingerprint=impact.fingerprint
    )
    assert resolve_playlist(database, ids[0]).resolved_track_ids == ()


@pytest.mark.parametrize(
    "change",
    [
        "target name",
        "ancestor name",
        "ancestor added",
        "ancestor removed",
        "path only",
        "outgoing path only",
        "lost IDs",
        "ancestor counts",
    ],
)
def test_rejects_changed_impact_without_writes(database: Engine, change: str) -> None:
    first, second, third = import_three_tracks(database)
    leaf = playlist(database, "Leaf")
    target = playlist(database, "Target", tracks=(first, second), children=(leaf,))
    parent = playlist(database, "Parent", tracks=(first,), children=(target,))
    ancestor = playlist(database, "Ancestor", children=(parent,))
    original = preview_playlist_deletion(database, target)
    if change == "target name":
        update_playlist(database, target, name="Renamed Target")
    elif change == "ancestor name":
        update_playlist(database, ancestor, name="Renamed Ancestor")
    elif change == "ancestor added":
        playlist(database, "New Ancestor", children=(ancestor,))
    elif change == "ancestor removed":
        with database.begin() as connection:
            connection.exec_driver_sql(
                "DELETE FROM playlist_inclusions WHERE parent_playlist_id = ?",
                (ancestor,),
            )
    elif change == "path only":
        insert_inclusions(database, (parent, leaf))
    elif change == "outgoing path only":
        insert_inclusions(database, (target, playlist(database, "Extra Leaf")))
    elif change == "lost IDs":
        with database.begin() as connection:
            connection.exec_driver_sql(
                "UPDATE playlist_tracks SET track_id = ? WHERE playlist_id = ?",
                (second, parent),
            )
    else:
        add_tracks_to_playlist(database, parent, [third])

    saved = composition_rows(database)
    with pytest.raises(PlaylistDeletionConflictError) as conflict:
        delete_playlist_if_confirmed(
            database, target, confirmed_fingerprint=original.fingerprint
        )
    assert composition_rows(database) == saved
    assert conflict.value.confirmed_fingerprint == original.fingerprint
    current = conflict.value.current_impact
    assert current == preview_playlist_deletion(database, target)
    assert current.fingerprint != original.fingerprint
    if change in {"path only", "outgoing path only"}:
        assert replace(current, fingerprint=original.fingerprint) == original
    if change == "lost IDs":
        assert current.resolved_track_count == original.resolved_track_count
        for old, new in zip(
            original.affected_playlists, current.affected_playlists, strict=True
        ):
            assert old.lost_track_ids == (second,) and new.lost_track_ids == (first,)
            assert replace(new, lost_track_ids=old.lost_track_ids) == old

    delete_playlist_if_confirmed(
        database, target, confirmed_fingerprint=current.fingerprint
    )
    assert get_playlist_by_id(database, target) is None


def test_repeated_conflicts_and_target_membership_changes(database: Engine) -> None:
    first, second, third = import_three_tracks(database)
    target = playlist(database, "Target", tracks=(first,))
    current = preview_playlist_deletion(database, target)
    for new_ids in [(second,), (second, third)]:
        with database.begin() as connection:
            connection.exec_driver_sql(
                "DELETE FROM playlist_tracks WHERE playlist_id = ?", (target,)
            )
        add_tracks_to_playlist(database, target, new_ids)
        with pytest.raises(PlaylistDeletionConflictError) as conflict:
            delete_playlist_if_confirmed(
                database, target, confirmed_fingerprint=current.fingerprint
            )
        latest = conflict.value.current_impact
        assert latest.fingerprint != current.fingerprint
        assert latest.affected_playlists == ()
        assert latest.resolved_track_count == len(new_ids)
        current = latest
    delete_playlist_if_confirmed(
        database, target, confirmed_fingerprint=current.fingerprint
    )


def test_order_and_unrelated_edits_leave_confirmation_current(database: Engine) -> None:
    first, second, third = import_three_tracks(database)
    leaf_a = playlist(database, "Leaf A")
    leaf_b = playlist(database, "Leaf B")
    target = playlist(
        database, "Target", tracks=(first, second), children=(leaf_a, leaf_b)
    )
    parent = playlist(database, "Parent", children=(target,))
    unrelated = playlist(database, "Unrelated")
    original = preview_playlist_deletion(database, target)
    with database.begin() as connection:
        connection.exec_driver_sql("DELETE FROM playlist_inclusions")
        connection.exec_driver_sql("DELETE FROM playlist_tracks")
        connection.exec_driver_sql("UPDATE tracks SET title = 'Metadata edit'")
    insert_inclusions(database, (parent, target), (target, leaf_b), (target, leaf_a))
    add_tracks_to_playlist(database, target, (second, first))
    add_tracks_to_playlist(database, unrelated, (third,))
    update_playlist(database, unrelated, name="Unrelated Updated")
    update_playlist(database, target, description="New description")
    update_playlist(database, leaf_a, name="Renamed Leaf")
    playlist(database, "Another Unrelated Playlist", children=(leaf_b,))

    assert preview_playlist_deletion(database, target) == original
    delete_playlist_if_confirmed(
        database, target, confirmed_fingerprint=original.fingerprint
    )
    assert resolve_playlist(database, unrelated).resolved_track_ids == (third,)


def test_target_deleted_before_confirmation_has_no_same_name_fallback(
    database: Engine,
) -> None:
    target = playlist(database, "Target")
    impact = preview_playlist_deletion(database, target)
    delete_playlist(database, target)
    replacement = playlist(database, "Target")
    assert replacement != target
    with pytest.raises(PlaylistNotFoundError) as missing:
        delete_playlist_if_confirmed(
            database, target, confirmed_fingerprint=impact.fingerprint
        )
    assert missing.value.playlist_id == target
    assert get_playlist_by_id(database, replacement) is not None


def test_failure_after_cascades_rolls_back_every_removal(database: Engine) -> None:
    first, _, _ = import_three_tracks(database)
    child = playlist(database, "Child")
    target = playlist(database, "Target", tracks=(first,), children=(child,))
    playlist(database, "Parent", children=(target,))
    impact = preview_playlist_deletion(database, target)
    saved = composition_rows(database)

    @event.listens_for(database, "after_cursor_execute")
    def fail_after_cascade(connection, cursor, statement, parameters, context, many):
        if statement.startswith("DELETE FROM playlists"):
            raw = connection.connection.driver_connection
            assert raw.execute("SELECT count(*) FROM playlist_tracks").fetchone() == (
                0,
            )
            assert raw.execute(
                "SELECT count(*) FROM playlist_inclusions"
            ).fetchone() == (0,)
            raise RuntimeError("failure after cascades")

    with pytest.raises(RuntimeError, match="failure after cascades"):
        delete_playlist_if_confirmed(
            database, target, confirmed_fingerprint=impact.fingerprint
        )
    assert composition_rows(database) == saved


@pytest.mark.parametrize(
    "corruption",
    [
        "target cycle",
        "ancestor cycle",
        "dangling child",
        "dangling track",
        "dangling parent",
    ],
)
def test_corruption_rejects_impact_locally_without_partial_deletion(
    database: Engine, corruption: str
) -> None:
    child = playlist(database, "Child")
    target = playlist(database, "Target", children=(child,))
    parent = playlist(database, "Parent", children=(target,))
    impact = preview_playlist_deletion(database, target)
    if corruption == "target cycle":
        insert_inclusions(database, (child, target))
    elif corruption == "ancestor cycle":
        side_leaf = playlist(database, "Side Leaf")
        side_branch = playlist(database, "Side Branch", children=(side_leaf,))
        insert_inclusions(database, (parent, side_branch), (side_leaf, side_branch))
    else:
        missing = str(UUID(int=0))
        with closing(connect(database.url.database)) as raw, raw:
            if corruption == "dangling track":
                raw.execute("INSERT INTO playlist_tracks VALUES (?, ?)", (parent, 999))
            else:
                edge = (
                    (target, missing)
                    if corruption == "dangling child"
                    else (missing, target)
                )
                raw.execute("INSERT INTO playlist_inclusions VALUES (?, ?)", edge)
    saved = composition_rows(database)
    expected_root = (
        parent if corruption in {"ancestor cycle", "dangling track"} else target
    )
    with pytest.raises(PlaylistGraphIntegrityError) as preview_error:
        preview_playlist_deletion(database, target)
    assert preview_error.value.playlist_id == expected_root
    with pytest.raises(PlaylistGraphIntegrityError) as delete_error:
        delete_playlist_if_confirmed(
            database, target, confirmed_fingerprint=impact.fingerprint
        )
    assert delete_error.value.playlist_id == expected_root
    assert composition_rows(database) == saved

    healthy = playlist(database, "Healthy")
    healthy_impact = preview_playlist_deletion(database, healthy)
    delete_playlist_if_confirmed(
        database, healthy, confirmed_fingerprint=healthy_impact.fingerprint
    )
    assert composition_rows(database) == saved


def test_preview_is_consistent_across_interleaved_commit(
    database: Engine, other_connection: Engine
) -> None:
    first, second, _ = import_three_tracks(database)
    target = playlist(database, "Target", tracks=(first,))
    parent = playlist(database, "Parent", children=(target,))
    new_parent = playlist(database, "New Parent")
    with database.connect() as connection:
        assert (
            connection.exec_driver_sql("PRAGMA journal_mode = WAL").scalar_one()
            == "wal"
        )
    original = preview_playlist_deletion(database, target)
    read_target = Event()
    writer_committed = Event()
    checked_in = []

    @event.listens_for(database, "after_cursor_execute")
    def pause_after_target_read(
        connection, cursor, statement, parameters, context, many
    ):
        if (
            "FROM playlists" in statement
            and parameters == (target,)
            and not read_target.is_set()
        ):
            assert connection.connection.driver_connection.in_transaction
            read_target.set()
            assert writer_committed.wait(10)

    @event.listens_for(database, "checkin")
    def check_transaction_closed(connection, record):
        checked_in.append(connection.in_transaction)

    with ThreadPoolExecutor(max_workers=1) as executor:
        pending = executor.submit(preview_playlist_deletion, database, target)
        try:
            assert read_target.wait(10)
            with other_connection.begin() as writer:
                writer.exec_driver_sql(
                    "UPDATE playlists SET name = name || ' Updated' WHERE playlist_id IN (?, ?)",
                    (target, parent),
                )
                writer.exec_driver_sql(
                    "UPDATE playlist_tracks SET track_id = ? WHERE playlist_id = ?",
                    (second, target),
                )
                writer.exec_driver_sql(
                    "INSERT INTO playlist_inclusions VALUES (?, ?)",
                    (new_parent, target),
                )
        finally:
            writer_committed.set()
        assert pending.result(timeout=10) == original

    assert checked_in == [False]
    current = preview_playlist_deletion(other_connection, target)
    assert current.name == "Target Updated"
    assert {
        (item.name, item.lost_track_ids) for item in current.affected_playlists
    } == {("Parent Updated", (second,)), ("New Parent", (second,))}


@pytest.mark.parametrize("phase", ["recomputation", "after validation"])
def test_writer_intent_prevents_concurrent_inclusion_change(
    database: Engine, other_connection: Engine, phase: str
) -> None:
    target = playlist(database, "Target")
    parent = playlist(database, "Parent")
    impact = preview_playlist_deletion(database, target)
    holding_writer_intent = Event()
    release = Event()

    @event.listens_for(database, "before_cursor_execute")
    def pause_deletion(connection, cursor, statement, parameters, context, many):
        if (
            phase == "recomputation"
            and "FROM playlists" in statement
            and parameters == (target,)
            or phase == "after validation"
            and statement.startswith("DELETE FROM playlists")
        ):
            assert connection.connection.driver_connection.in_transaction
            holding_writer_intent.set()
            assert release.wait(10)

    @event.listens_for(other_connection, "connect")
    def fail_fast_on_writer_contention(connection, record):
        connection.execute("PRAGMA busy_timeout = 0").close()

    with ThreadPoolExecutor(max_workers=1) as executor:
        pending = executor.submit(
            delete_playlist_if_confirmed,
            database,
            target,
            confirmed_fingerprint=impact.fingerprint,
        )
        try:
            assert holding_writer_intent.wait(10)
            assert preview_playlist_deletion(other_connection, target) == impact
            with pytest.raises(OperationalError) as busy:
                insert_inclusions(other_connection, (parent, target))
            assert busy.value.orig.sqlite_errorcode == SQLITE_BUSY
        finally:
            release.set()
        pending.result(timeout=10)
    assert get_playlist_by_id(other_connection, target) is None
    assert get_playlist_by_id(other_connection, parent) is not None
    assert composition_rows(other_connection)["playlist_inclusions"] == []


def test_confirmation_checks_write_committed_before_writer_intent(
    database: Engine, other_connection: Engine
) -> None:
    target = playlist(database, "Target")
    parent = playlist(database, "Parent")
    impact = preview_playlist_deletion(database, target)
    about_to_reserve = Event()
    writer_committed = Event()

    @event.listens_for(database, "before_cursor_execute")
    def pause_before_reservation(
        connection, cursor, statement, parameters, context, many
    ):
        if statement == "BEGIN IMMEDIATE":
            about_to_reserve.set()
            assert writer_committed.wait(10)

    with ThreadPoolExecutor(max_workers=1) as executor:
        try:
            with other_connection.begin() as writer:
                writer.exec_driver_sql(
                    "INSERT INTO playlist_inclusions VALUES (?, ?)", (parent, target)
                )
                pending = executor.submit(
                    delete_playlist_if_confirmed,
                    database,
                    target,
                    confirmed_fingerprint=impact.fingerprint,
                )
                assert about_to_reserve.wait(10)
        finally:
            writer_committed.set()
        with pytest.raises(PlaylistDeletionConflictError) as conflict:
            pending.result(timeout=10)
    assert conflict.value.current_impact.affected_playlists == (
        AffectedPlaylist(parent, "Parent", True, 0, 0, ()),
    )
    assert composition_rows(other_connection)["playlist_inclusions"] == [
        (parent, target)
    ]
