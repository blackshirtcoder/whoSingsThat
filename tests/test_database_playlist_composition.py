from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from dataclasses import FrozenInstanceError, replace
from datetime import UTC, datetime
from itertools import pairwise
from pathlib import Path
from sqlite3 import SQLITE_BUSY
from sqlite3 import connect as sqlite_connect
from threading import Event
from uuid import UUID

import pytest
from sqlalchemy import Engine, event, insert
from sqlalchemy.exc import IntegrityError, OperationalError
from test_database_history import history_snapshot
from test_database_playlists import (
    import_three_tracks,
    insert_inclusions,
    track_metadata,
)

from who_sings_that.catalog import MediaStatus
from who_sings_that.database import (
    DuplicatePlaylistNameError,
    InvalidPlaylistNameError,
    PlaylistCycleError,
    PlaylistEditConflictError,
    PlaylistEditState,
    PlaylistGraphIntegrityError,
    PlaylistNotFoundError,
    PlaylistSaveDestinationNotFoundError,
    TrackMembershipProvenance,
    TrackNotFoundError,
    add_tracks_to_playlist,
    create_playlist_with_composition,
    create_sqlite_engine,
    delete_playlist,
    get_completed_game_history,
    get_playlist_children,
    get_playlist_edit_state,
    get_playlist_tracks,
    import_tracks,
    list_playlist_composition_summaries,
    list_playlists,
    list_resolved_playlist_summaries,
    list_tracks,
    resolve_playlist,
    resolve_playlist_draft,
    save_completed_game_history,
    save_playlist_composition,
    update_playlist,
)
from who_sings_that.database.initialize import initialize_database
from who_sings_that.database.models import (
    PlaylistInclusionRow,
    PlaylistRow,
    PlaylistTrackRow,
)


@pytest.fixture
def database(tmp_path: Path) -> Iterator[Engine]:
    path = tmp_path / "composite.sqlite3"
    initialize_database(path)
    engine = create_sqlite_engine(path)
    try:
        yield engine
    finally:
        engine.dispose()


def save(
    engine: Engine,
    state: PlaylistEditState,
    *,
    name: str | None = None,
    description: str | None = None,
    tracks: tuple[int, ...] = (),
    children: tuple[str, ...] = (),
    expected_fingerprint: str | None = None,
) -> PlaylistEditState:
    return save_playlist_composition(
        engine,
        state.playlist.playlist_id,
        expected_fingerprint=(
            state.fingerprint if expected_fingerprint is None else expected_fingerprint
        ),
        name=state.playlist.name if name is None else name,
        description=description,
        track_ids=tracks,
        child_playlist_ids=children,
    )


def test_resolve_flat_and_empty_playlists(database: Engine) -> None:
    first, second, _ = import_three_tracks(database)
    flat = create_playlist_with_composition(database, "Flat", track_ids=(second, first))
    empty = create_playlist_with_composition(database, "Empty")

    resolved = resolve_playlist(database, flat.playlist.playlist_id)
    assert resolved.playlist == flat.playlist
    assert resolved.direct_track_ids == resolved.resolved_track_ids == (first, second)
    assert resolved.direct_track_count == resolved.resolved_track_count == 2
    assert resolved.direct_children == ()
    assert resolved.direct_child_playlist_count == 0
    assert resolved.tracks == get_playlist_tracks(database, flat.playlist.playlist_id)
    assert resolved.provenance == (
        TrackMembershipProvenance(first, True, ()),
        TrackMembershipProvenance(second, True, ()),
    )
    with pytest.raises(FrozenInstanceError):
        resolved.tracks[0].title = "Changed"

    resolved_empty = resolve_playlist(database, empty.playlist.playlist_id)
    assert resolved_empty.playlist == empty.playlist
    assert resolved_empty.direct_track_ids == resolved_empty.resolved_track_ids == ()
    assert resolved_empty.provenance == ()
    assert resolved_empty.resolved_track_count == 0
    with pytest.raises(PlaylistNotFoundError):
        resolve_playlist(database, "unknown")


def test_diamond_resolution_and_immediate_child_provenance(database: Engine) -> None:
    first, second, third = import_three_tracks(database)
    (fourth,) = import_tracks(
        database,
        [
            replace(
                track_metadata("Other/same.mp3", artist="A", title="One"),
                file_size_bytes=1_235,
            )
        ],
    )
    leaf = create_playlist_with_composition(database, "Leaf", track_ids=(first, second))
    leaf_id = leaf.playlist.playlist_id
    empty = create_playlist_with_composition(database, "Empty")
    left = create_playlist_with_composition(
        database, "Left", track_ids=(third,), child_playlist_ids=(leaf_id,)
    )
    right = create_playlist_with_composition(
        database, "Right", child_playlist_ids=(leaf_id,)
    )
    left_id, right_id = left.playlist.playlist_id, right.playlist.playlist_id
    root = create_playlist_with_composition(
        database,
        "Root",
        track_ids=(fourth.track_id, first),
        child_playlist_ids=(right_id, empty.playlist.playlist_id, left_id),
    )
    root_id = root.playlist.playlist_id

    resolved = resolve_playlist(database, root_id)

    assert resolved == resolve_playlist(database, root_id)
    assert resolved.playlist == root.playlist
    assert root.playlist.song_count == resolved.direct_track_count == 2
    assert resolved.direct_children == (empty.playlist, left.playlist, right.playlist)
    assert resolved.direct_children == get_playlist_children(database, root_id)
    assert resolved.direct_child_playlist_count == 3
    assert resolved.resolved_track_ids == (first, second, third, fourth.track_id)
    assert resolved.resolved_track_count == 4
    assert resolved.tracks == list_tracks(database)
    both_children = tuple(sorted((left_id, right_id)))
    assert resolved.provenance == (
        TrackMembershipProvenance(first, True, both_children),
        TrackMembershipProvenance(second, False, both_children),
        TrackMembershipProvenance(third, False, (left_id,)),
        TrackMembershipProvenance(fourth.track_id, True, ()),
    )

    with_leaf = save(
        database, root, tracks=(first,), children=(left_id, right_id, leaf_id)
    )
    assert resolve_playlist(database, with_leaf.playlist.playlist_id).provenance[0] == (
        TrackMembershipProvenance(first, True, tuple(sorted((*both_children, leaf_id))))
    )


def test_resolution_includes_unhealthy_direct_and_inherited_tracks(
    database: Engine,
) -> None:
    invalid, missing = import_tracks(
        database,
        [
            track_metadata("Catalog/Invalid.mp3", media_status=MediaStatus.INVALID),
            track_metadata(
                "Catalog/Missing.mp3", title="Missing", media_status=MediaStatus.MISSING
            ),
        ],
    )
    leaf = create_playlist_with_composition(
        database, "Missing", track_ids=(missing.track_id,)
    )
    root = create_playlist_with_composition(
        database,
        "Root",
        track_ids=(invalid.track_id,),
        child_playlist_ids=(leaf.playlist.playlist_id,),
    )

    resolved = resolve_playlist(database, root.playlist.playlist_id)
    assert resolved.resolved_track_ids == (invalid.track_id, missing.track_id)
    assert all(not track.is_catalog_eligible for track in resolved.tracks)
    assert [track.media_status for track in resolved.tracks] == [
        MediaStatus.INVALID, MediaStatus.MISSING,
    ]


def test_deep_resolution_and_cycle_validation_are_iterative(database: Engine) -> None:
    depth = 1_250
    playlist_ids = [str(UUID(int=index)) for index in range(1, depth + 1)]
    track_id, _, _ = import_three_tracks(database)
    with database.begin() as connection:
        connection.execute(
            insert(PlaylistRow),
            [
                {
                    "playlist_id": playlist_id,
                    "name": f"Level {index}",
                    "name_key": f"level {index}",
                    "created_at": datetime.now(UTC),
                }
                for index, playlist_id in enumerate(playlist_ids)
            ],
        )
        connection.execute(
            insert(PlaylistInclusionRow),
            [
                {"parent_playlist_id": parent, "child_playlist_id": child}
                for parent, child in pairwise(playlist_ids)
            ],
        )
        connection.execute(
            insert(PlaylistTrackRow),
            {
                "playlist_id": playlist_ids[-1],
                "track_id": track_id,
            },
        )
    root = create_playlist_with_composition(
        database, "Root", child_playlist_ids=playlist_ids[:1]
    )
    root_id = root.playlist.playlist_id
    assert resolve_playlist(database, root_id).provenance == (
        TrackMembershipProvenance(track_id, False, (playlist_ids[0],)),
    )

    leaf = get_playlist_edit_state(database, playlist_ids[-1])
    with pytest.raises(PlaylistCycleError) as cycle:
        save(database, leaf, children=(root_id,))
    assert len(cycle.value.cycle) == depth + 2
    assert cycle.value.cycle[0] == cycle.value.cycle[-1] == playlist_ids[-1]


def test_corrupt_cycle_affects_only_roots_that_reach_it(database: Engine) -> None:
    first, second, _ = import_three_tracks(database)
    a, b, ancestor, healthy = [
        create_playlist_with_composition(database, name, track_ids=(first, second))
        for name in ("A", "B", "Ancestor", "Healthy")
    ]
    a_id, b_id, ancestor_id, healthy_id = (
        state.playlist.playlist_id for state in (a, b, ancestor, healthy)
    )
    insert_inclusions(database, (a_id, b_id), (b_id, a_id), (ancestor_id, a_id))

    for root_id in (a_id, b_id, ancestor_id):
        with pytest.raises(
            PlaylistGraphIntegrityError, match="stored inclusion cycle"
        ) as error:
            resolve_playlist(database, root_id)
        assert error.value.playlist_id == root_id
    with pytest.raises(PlaylistGraphIntegrityError, match="stored inclusion cycle"):
        resolve_playlist_draft(database, child_playlist_ids=(a_id,))
    with pytest.raises(PlaylistGraphIntegrityError, match="stored inclusion cycle"):
        save(database, healthy, children=(a_id,))
    assert resolve_playlist(database, healthy_id).resolved_track_ids == (first, second)
    assert get_playlist_edit_state(database, a_id).direct_child_playlist_ids == (b_id,)

    # A replacement can remove the corrupt outgoing edge while adding a healthy one.
    recovered = get_playlist_edit_state(database, a_id)
    draft = resolve_playlist_draft(
        database, playlist_id=a_id, child_playlist_ids=(healthy_id,)
    )
    assert draft.resolved_track_ids == (first, second)
    save(database, recovered, children=(healthy_id,))
    assert resolve_playlist(database, ancestor_id).resolved_track_ids == (first, second)


def test_dangling_membership_is_reported_as_corrupt_stored_data(
    database: Engine,
) -> None:
    first, _, _ = import_three_tracks(database)
    bad_child, bad_track, healthy = (
        create_playlist_with_composition(database, name)
        for name in ("Bad Child", "Bad Track", "Healthy")
    )
    missing_child = str(UUID(int=1))
    with database.connect() as connection:
        connection.exec_driver_sql("PRAGMA foreign_keys = OFF")
        try:
            connection.execute(
                insert(PlaylistInclusionRow),
                {
                    "parent_playlist_id": bad_child.playlist.playlist_id,
                    "child_playlist_id": missing_child,
                },
            )
            connection.execute(
                insert(PlaylistTrackRow),
                {
                    "playlist_id": bad_track.playlist.playlist_id,
                    "track_id": first + 1000,
                },
            )
            connection.commit()
        finally:
            connection.rollback()
            connection.exec_driver_sql("PRAGMA foreign_keys = ON")

    with pytest.raises(
        PlaylistGraphIntegrityError, match=f"missing included playlist {missing_child}"
    ):
        resolve_playlist(database, bad_child.playlist.playlist_id)
    with pytest.raises(PlaylistGraphIntegrityError, match="missing catalog tracks"):
        resolve_playlist(database, bad_track.playlist.playlist_id)
    assert (
        resolve_playlist(database, healthy.playlist.playlist_id).resolved_track_count
        == 0
    )


def test_composition_writes_require_resolvable_inherited_tracks(database: Engine) -> None:
    first, second, _ = import_three_tracks(database)
    leaf = create_playlist_with_composition(database, "Leaf", track_ids=(first,))
    leaf_id = leaf.playlist.playlist_id
    branch = create_playlist_with_composition(database, "Branch", child_playlist_ids=(leaf_id,))
    children = (branch.playlist.playlist_id,)
    root = create_playlist_with_composition(
        database, "Root", "Saved", track_ids=(first,), child_playlist_ids=children,
    )
    root_id = root.playlist.playlist_id
    assert resolve_playlist_draft(
        database, playlist_id=root_id, track_ids=(second,), child_playlist_ids=children,
    ).resolved_track_ids == (first, second)

    # A prior successful draft resolution says nothing about a later write.
    missing = 1000
    with sqlite_connect(database.url.database) as connection:
        connection.execute("INSERT INTO playlist_tracks VALUES (?, ?)", (leaf_id, missing))

    before = list_playlists(database)
    with pytest.raises(PlaylistGraphIntegrityError, match=f"missing catalog tracks \\[{missing}\\]") as creation:
        create_playlist_with_composition(
            database, "Uncommitted", "Draft", track_ids=(second,), child_playlist_ids=children,
        )
    assert creation.value.playlist_id is None

    with pytest.raises(PlaylistGraphIntegrityError, match="missing catalog tracks") as edit:
        save(database, root, name="Changed", description="Draft", tracks=(second,), children=children)
    assert edit.value.playlist_id == root_id
    # An explicitly proposed missing track still has the direct-reference error.
    with pytest.raises(TrackNotFoundError) as direct:
        save(database, root, tracks=(missing,), children=children)
    assert direct.value.track_ids == (missing,)
    assert list_playlists(database) == before
    assert get_playlist_edit_state(database, root_id) == root

    repaired = save(database, root, description="Corrected", tracks=(second,))
    assert repaired.direct_child_playlist_ids == ()
    assert resolve_playlist(database, root_id).resolved_track_ids == (second,)
    # The offending member remains corrupt, but unrelated healthy writes succeed.
    healthy = create_playlist_with_composition(
        database, "Healthy", child_playlist_ids=(root_id,),
    )
    healthy = save(database, healthy, tracks=(first,), children=(root_id,))
    assert resolve_playlist(database, healthy.playlist.playlist_id).resolved_track_ids == (first, second)
    with pytest.raises(PlaylistGraphIntegrityError, match="missing catalog tracks"):
        resolve_playlist(database, children[0])


def test_drafts_overlay_saved_composition_without_writing(database: Engine) -> None:
    first, second, third = import_three_tracks(database)
    old_child = create_playlist_with_composition(
        database, "Old Child", track_ids=(first,)
    )
    new_child = create_playlist_with_composition(
        database, "New Child", track_ids=(second,)
    )
    new_id = new_child.playlist.playlist_id
    root = create_playlist_with_composition(
        database,
        "Saved",
        "Metadata",
        track_ids=(first, third),
        child_playlist_ids=(old_child.playlist.playlist_id,),
    )
    root_id = root.playlist.playlist_id
    playlists_before = list_playlists(database)

    existing = resolve_playlist_draft(
        database,
        playlist_id=root_id,
        track_ids=(second, third, second),
        child_playlist_ids=(new_id, new_id),
    )
    new = resolve_playlist_draft(
        database, track_ids=(second, third), child_playlist_ids=(new_id,)
    )

    assert existing.playlist == root.playlist
    assert new.playlist is None
    assert replace(existing, playlist=None) == new
    assert existing.direct_track_ids == (second, third)
    assert existing.direct_children == (new_child.playlist,)
    assert existing.resolved_track_ids == (second, third)
    assert existing.provenance == (
        TrackMembershipProvenance(second, True, (new_id,)),
        TrackMembershipProvenance(third, True, ()),
    )
    empty = resolve_playlist_draft(database, playlist_id=root_id)
    assert empty.playlist == replace(root.playlist, song_count=0)
    assert empty.direct_track_ids == empty.direct_children == empty.tracks == ()
    assert list_playlists(database) == playlists_before
    assert get_playlist_edit_state(database, root_id) == root


@pytest.mark.parametrize("existing", [False, True])
def test_draft_reference_validation(database: Engine, existing: bool) -> None:
    root = create_playlist_with_composition(database, "Root")
    root_id = root.playlist.playlist_id if existing else None
    with pytest.raises(TrackNotFoundError) as missing_track:
        resolve_playlist_draft(database, playlist_id=root_id, track_ids=(1000,))
    assert missing_track.value.track_ids == (1000,)
    with pytest.raises(PlaylistNotFoundError) as missing_child:
        resolve_playlist_draft(
            database, playlist_id=root_id, child_playlist_ids=("missing",)
        )
    assert missing_child.value.playlist_id == "missing"
    with pytest.raises(TypeError, match="track IDs"):
        resolve_playlist_draft(database, playlist_id=root_id, track_ids=(True,))
    with pytest.raises(ValueError, match="must fit"):
        resolve_playlist_draft(database, playlist_id=root_id, track_ids=(2**63,))
    with pytest.raises(TypeError, match="child playlist IDs"):
        resolve_playlist_draft(database, playlist_id=root_id, child_playlist_ids=(123,))
    with pytest.raises(ValueError, match="must not be empty"):
        resolve_playlist_draft(database, playlist_id=root_id, child_playlist_ids=("",))
    with pytest.raises(PlaylistNotFoundError):
        resolve_playlist_draft(database, playlist_id="missing root")
    with pytest.raises(TypeError, match="playlist ID"):
        resolve_playlist_draft(database, playlist_id=123)
    assert list_playlists(database) == (root.playlist,)


@pytest.mark.parametrize("draft", [False, True])
def test_self_reference_and_indirect_cycles_are_rejected(
    database: Engine, draft: bool
) -> None:
    root = create_playlist_with_composition(database, "Root")
    root_id = root.playlist.playlist_id
    child = create_playlist_with_composition(
        database, "Child", child_playlist_ids=(root_id,)
    )
    child_id = child.playlist.playlist_id
    grandchild = create_playlist_with_composition(
        database, "Grandchild", child_playlist_ids=(child_id,)
    )
    grandchild_id = grandchild.playlist.playlist_id
    for cycle in (
        (root_id, root_id),
        (root_id, child_id, root_id),
        (root_id, grandchild_id, child_id, root_id),
    ):
        with pytest.raises(PlaylistCycleError) as error:
            if draft:
                resolve_playlist_draft(
                    database, playlist_id=root_id, child_playlist_ids=(cycle[1],)
                )
            else:
                save(database, root, name="Uncommitted", children=(cycle[1],))
        assert error.value.cycle == cycle
        assert get_playlist_edit_state(database, root_id) == root


def test_create_save_and_save_as_preserve_expected_identity_and_live_edges(
    database: Engine,
) -> None:
    first, second, third = import_three_tracks(database)
    old = create_playlist_with_composition(
        database, "Old Constituent", track_ids=(second,)
    )
    child = create_playlist_with_composition(
        database, "Constituent", track_ids=(third,)
    )
    old_id, child_id = old.playlist.playlist_id, child.playlist.playlist_id
    before = datetime.now(UTC)
    created = create_playlist_with_composition(
        database,
        "  Ｒｏｏｔ   List  ",
        "Original",
        track_ids=(first, first),
        child_playlist_ids=(old_id, old_id),
    )
    root_id = created.playlist.playlist_id
    assert UUID(root_id).version == 4
    assert before <= created.playlist.created_at <= datetime.now(UTC)
    assert created.playlist.name == "Root List"
    assert created.playlist.description == "Original"
    assert created.direct_track_ids == (first,)
    assert created.direct_child_playlist_ids == (old_id,)
    assert resolve_playlist(database, root_id).resolved_track_ids == (first, second)

    history = history_snapshot()
    save_completed_game_history(database, history)
    tracks_before = list_tracks(database)
    edited = save(
        database,
        created,
        name=" ROOT list ",
        description="Edited",
        tracks=(third, third),
        children=(child_id, child_id),
    )
    assert edited.playlist == replace(
        created.playlist, name="ROOT list", description="Edited"
    )
    assert edited.direct_track_ids == (third,)
    assert edited.direct_child_playlist_ids == (child_id,)
    assert get_playlist_edit_state(database, root_id) == edited
    assert resolve_playlist(database, root_id).provenance == (
        TrackMembershipProvenance(third, True, (child_id,)),
    )

    # Save As uses the working composition, which can differ from the saved one.
    copy = create_playlist_with_composition(
        database,
        "New Copy",
        "Working description",
        track_ids=(first,),
        child_playlist_ids=(child_id,),
    )
    copy_id = copy.playlist.playlist_id
    assert UUID(copy_id).version == 4
    assert copy_id != root_id
    assert copy.playlist.created_at >= created.playlist.created_at
    assert copy.playlist.description == "Working description"
    assert resolve_playlist(database, copy_id).resolved_track_ids == (first, third)
    save(database, child, tracks=(second,))
    assert resolve_playlist(database, copy_id).resolved_track_ids == (first, second)
    assert resolve_playlist(database, root_id).resolved_track_ids == (second, third)

    cleared = save(database, edited)
    assert cleared.direct_track_ids == cleared.direct_child_playlist_ids == ()
    assert resolve_playlist(database, root_id).resolved_track_count == 0
    assert list_tracks(database) == tracks_before
    assert get_completed_game_history(database, history.game_session_id) == history
    assert get_playlist_edit_state(database, old_id) == old


@pytest.mark.parametrize("creating", [False, True])
def test_atomic_validation_failure_preserves_all_saved_composition(
    database: Engine,
    creating: bool,
) -> None:
    first, second, _ = import_three_tracks(database)
    other = create_playlist_with_composition(database, "Straße", track_ids=(second,))
    other_id = other.playlist.playlist_id
    root = create_playlist_with_composition(
        database, "Root", "Original", track_ids=(first,), child_playlist_ids=(other_id,)
    )
    playlists_before = list_playlists(database)

    for name, tracks, children, error in (
        ("  STRASSE  ", (second,), (), DuplicatePlaylistNameError),
        ("x" * 33, (second,), (), InvalidPlaylistNameError),
        ("Invalid/name", (second,), (), InvalidPlaylistNameError),
        ("Valid name", (second, 1000), (), TrackNotFoundError),
        ("Valid name", (second,), (other_id, "unknown"), PlaylistNotFoundError),
        ("Valid name", (second,), other_id, TypeError),
    ):
        with pytest.raises(error):
            if creating:
                create_playlist_with_composition(
                    database,
                    name,
                    "Proposed",
                    track_ids=tracks,
                    child_playlist_ids=children,
                )
            else:
                save(
                    database,
                    root,
                    name=name,
                    description="Proposed",
                    tracks=tracks,
                    children=children,
                )
        assert list_playlists(database) == playlists_before
        assert get_playlist_edit_state(database, root.playlist.playlist_id) == root
        assert get_playlist_edit_state(database, other_id) == other


@pytest.mark.parametrize("creating", [False, True])
def test_late_integrity_failure_rolls_back_metadata_and_membership(
    database: Engine,
    creating: bool,
) -> None:
    first, second, _ = import_three_tracks(database)
    old = create_playlist_with_composition(database, "Old")
    child = create_playlist_with_composition(database, "Child")
    root = create_playlist_with_composition(
        database,
        "Root",
        "Before",
        track_ids=(first,),
        child_playlist_ids=(old.playlist.playlist_id,),
    )
    history = history_snapshot()
    save_completed_game_history(database, history)
    playlists_before = list_playlists(database)
    tracks_before = list_tracks(database)

    @event.listens_for(database, "after_cursor_execute")
    def duplicate_new_association(
        connection, cursor, statement, parameters, context, executemany
    ):
        if statement.startswith("INSERT INTO playlist_inclusions"):
            # Execute a real constraint violation after metadata and an edge were written.
            connection.exec_driver_sql(
                "INSERT /* test fault */ INTO playlist_inclusions "
                "(parent_playlist_id, child_playlist_id) VALUES (?, ?)",
                parameters,
            )

    with pytest.raises(
        IntegrityError, match="UNIQUE constraint failed: playlist_inclusions"
    ):
        children = (child.playlist.playlist_id,)
        if creating:
            create_playlist_with_composition(
                database, "After", track_ids=(second,), child_playlist_ids=children
            )
        else:
            save(
                database,
                root,
                name="After",
                description="Changed",
                tracks=(second,),
                children=children,
            )

    assert list_playlists(database) == playlists_before
    assert get_playlist_edit_state(database, root.playlist.playlist_id) == root
    assert get_playlist_edit_state(database, child.playlist.playlist_id) == child
    assert list_tracks(database) == tracks_before
    assert get_completed_game_history(database, history.game_session_id) == history


def test_fingerprint_covers_only_saved_metadata_and_direct_membership(
    database: Engine,
) -> None:
    first, second, third = import_three_tracks(database)
    a = create_playlist_with_composition(database, "A", track_ids=(third,))
    b = create_playlist_with_composition(database, "B")
    a_id, b_id = a.playlist.playlist_id, b.playlist.playlist_id
    root = create_playlist_with_composition(
        database,
        "Root",
        "Description",
        track_ids=(second, first),
        child_playlist_ids=(b_id, a_id),
    )
    root_id = root.playlist.playlist_id
    reordered = save(
        database,
        root,
        description="Description",
        tracks=(first, second, first),
        children=(a_id, b_id, a_id),
    )
    assert reordered.fingerprint == root.fingerprint
    assert (
        replace(
            root,
            direct_track_ids=root.direct_track_ids[::-1],
            direct_child_playlist_ids=root.direct_child_playlist_ids[::-1],
        ).fingerprint
        == root.fingerprint
    )
    assert get_playlist_edit_state(database, root_id).fingerprint == root.fingerprint

    save(database, a, name="Renamed Child")
    assert get_playlist_edit_state(database, root_id).fingerprint == root.fingerprint
    assert resolve_playlist(database, root_id).resolved_track_ids == (first, second)

    update_playlist(database, root_id, name="ROOT")
    renamed = get_playlist_edit_state(database, root_id)
    assert renamed.fingerprint != root.fingerprint
    update_playlist(database, root_id, description=None)
    described = get_playlist_edit_state(database, root_id)
    assert described.fingerprint != renamed.fingerprint
    add_tracks_to_playlist(database, root_id, (third,))
    new_tracks = get_playlist_edit_state(database, root_id)
    assert new_tracks.fingerprint != described.fingerprint
    new_children = save(
        database, new_tracks, tracks=(first, second, third), children=(b_id,)
    )
    assert new_children.fingerprint != new_tracks.fingerprint


def test_stale_save_and_repeated_conditional_overwrite(database: Engine) -> None:
    first, second, _ = import_three_tracks(database)
    opened = create_playlist_with_composition(database, "Original", track_ids=(first,))
    root_id = opened.playlist.playlist_id
    other = create_playlist_with_composition(
        database, "Reserved", child_playlist_ids=(root_id,)
    )
    newer = save(database, opened, name="First Writer", tracks=(second,))

    with pytest.raises(PlaylistEditConflictError) as conflict:
        save(
            database, opened, name="Working Draft", description="Draft", tracks=(first,)
        )
    assert conflict.value.expected_fingerprint == opened.fingerprint
    assert conflict.value.current_state == newer
    assert get_playlist_edit_state(database, root_id) == newer

    latest = save(database, newer, name="Changed Again")
    with pytest.raises(PlaylistEditConflictError) as repeated:
        save(
            database,
            opened,
            expected_fingerprint=conflict.value.current_state.fingerprint,
        )
    assert repeated.value.current_state == latest
    assert get_playlist_edit_state(database, root_id) == latest

    authorized = repeated.value.current_state.fingerprint
    with pytest.raises(DuplicatePlaylistNameError):
        save(database, opened, expected_fingerprint=authorized, name="RESERVED")
    with pytest.raises(PlaylistCycleError):
        save(
            database,
            opened,
            expected_fingerprint=authorized,
            children=(other.playlist.playlist_id,),
        )
    with pytest.raises(TrackNotFoundError):
        save(database, opened, expected_fingerprint=authorized, tracks=(1000,))
    with pytest.raises(PlaylistNotFoundError):
        save(database, opened, expected_fingerprint=authorized, children=("missing",))
    assert get_playlist_edit_state(database, root_id) == latest
    overwritten = save(
        database,
        opened,
        expected_fingerprint=authorized,
        name="Working Draft",
        description="Draft",
        tracks=(first,),
    )
    assert overwritten.playlist == replace(
        opened.playlist, name="Working Draft", description="Draft"
    )
    assert overwritten.direct_track_ids == (first,)
    assert get_playlist_edit_state(database, root_id) == overwritten


def test_deleted_destination_can_only_be_recovered_as_new_playlist(
    database: Engine,
) -> None:
    first, _, _ = import_three_tracks(database)
    child = create_playlist_with_composition(database, "Child")
    opened = create_playlist_with_composition(database, "Original")
    root_id = opened.playlist.playlist_id
    delete_playlist(database, root_id)

    with pytest.raises(PlaylistSaveDestinationNotFoundError) as deleted:
        save(database, opened, tracks=(first,), children=(child.playlist.playlist_id,))
    assert deleted.value.playlist_id == root_id
    assert list_playlists(database) == (child.playlist,)
    copy = create_playlist_with_composition(
        database,
        "Original",
        track_ids=(first,),
        child_playlist_ids=(child.playlist.playlist_id,),
    )
    assert copy.playlist.playlist_id != root_id
    assert copy.direct_track_ids == (first,)
    assert copy.direct_child_playlist_ids == (child.playlist.playlist_id,)


def test_simultaneous_reciprocal_edits_cannot_both_commit(database: Engine) -> None:
    a = create_playlist_with_composition(database, "A")
    b = create_playlist_with_composition(database, "B")
    a_id, b_id = a.playlist.playlist_id, b.playlist.playlist_id
    contender = create_sqlite_engine(database.url.database)
    first_has_writer_intent = Event()
    release_first = Event()

    @event.listens_for(database, "after_cursor_execute")
    def pause_after_writer_reservation(
        connection, cursor, statement, parameters, context, many
    ):
        if statement == "BEGIN IMMEDIATE":
            assert connection.connection.driver_connection.in_transaction
            first_has_writer_intent.set()
            assert release_first.wait(10)

    @event.listens_for(contender, "connect")
    def fail_fast_on_writer_contention(connection, record):
        connection.execute("PRAGMA busy_timeout = 0").close()

    try:
        with ThreadPoolExecutor(max_workers=1) as executor:
            first = executor.submit(save, database, a, children=(b_id,))
            try:
                assert first_has_writer_intent.wait(10)
                with pytest.raises(OperationalError) as busy:
                    save(contender, b, children=(a_id,))
                assert busy.value.orig.sqlite_errorcode == SQLITE_BUSY
                assert not first.done()
            finally:
                release_first.set()
            assert first.result(timeout=10).direct_child_playlist_ids == (b_id,)

        # The same opening fingerprint is valid: an incoming edge did not edit B.
        # Once the writer slot is available, graph validation sees A's committed edge.
        with pytest.raises(PlaylistCycleError) as cycle:
            save(contender, b, children=(a_id,))
        assert cycle.value.cycle == (b_id, a_id, b_id)
        assert get_playlist_edit_state(contender, a_id).direct_child_playlist_ids == (
            b_id,
        )
        assert get_playlist_edit_state(contender, b_id) == b
    finally:
        contender.dispose()


@pytest.mark.parametrize(
    "operation", ["saved resolution", "draft", "edit state", "discovery", "admin listing"],
)
def test_explicit_read_snapshots_survive_interleaved_commit(
    database: Engine, operation: str
) -> None:
    first, second, third = import_three_tracks(database)
    child = create_playlist_with_composition(database, "Child", track_ids=(second,))
    child_id = child.playlist.playlist_id
    root = create_playlist_with_composition(
        database, "Root", "Before", track_ids=(first,), child_playlist_ids=(child_id,)
    )
    root_id = root.playlist.playlist_id

    def read_snapshot():
        if operation == "draft":
            return resolve_playlist_draft(
                database,
                playlist_id=root_id,
                track_ids=(third,),
                child_playlist_ids=(child_id,),
            )
        if operation == "edit state":
            return get_playlist_edit_state(database, root_id)
        if operation == "discovery":
            return list_resolved_playlist_summaries(database)
        if operation == "admin listing":
            return list_playlist_composition_summaries(database)
        return resolve_playlist(database, root_id)

    with database.connect() as connection:
        assert (
            connection.exec_driver_sql("PRAGMA journal_mode = WAL").scalar_one()
            == "wal"
        )
        connection.exec_driver_sql("SELECT name FROM playlists").all()
        # SQLAlchemy considers this a transaction, while sqlite3 legacy mode
        # leaves the native connection outside a multi-statement snapshot.
        assert connection.in_transaction()
        assert not connection.connection.driver_connection.in_transaction
    original = read_snapshot()
    writer = create_sqlite_engine(database.url.database)
    root_metadata_read = Event()
    writer_committed = Event()
    checkins = []

    @event.listens_for(database, "after_cursor_execute")
    def pause_after_reading_root(
        connection, cursor, statement, parameters, context, many
    ):
        expected_parameters = () if operation in {"discovery", "admin listing"} else (root_id,)
        if "FROM playlists" in statement and parameters == expected_parameters:
            assert connection.connection.driver_connection.in_transaction
            root_metadata_read.set()
            assert writer_committed.wait(10)

    @event.listens_for(database, "checkin")
    def check_transaction_closed(connection, record):
        checkins.append(connection.in_transaction)

    try:
        with ThreadPoolExecutor(max_workers=1) as executor:
            reading = executor.submit(read_snapshot)
            try:
                assert root_metadata_read.wait(10)
                changed_root = save(writer, root, name="Renamed Root", tracks=(third,))
                save(writer, child, name="Renamed Child", tracks=(first,))
                with writer.begin() as connection:
                    connection.exec_driver_sql("UPDATE tracks SET title = 'Changed'")
            finally:
                writer_committed.set()
            assert reading.result(timeout=10) == original

        assert checkins == [False]
        assert get_playlist_edit_state(writer, root_id) == changed_root
        resolved_after = resolve_playlist(writer, root_id)
        assert resolved_after.resolved_track_ids == (third,)
        assert resolved_after.tracks[0].title == "Changed"
        if operation == "discovery":
            assert [(item.name, item.resolved_track_count) for item in read_snapshot()] == [
                ("Renamed Child", 1), ("Renamed Root", 1),
            ]
        if operation == "admin listing":
            assert [
                (item.playlist.name, item.playlist.song_count,
                 item.direct_child_playlist_count, item.resolved_track_count)
                for item in read_snapshot()
            ] == [("Renamed Child", 1, 0, 1), ("Renamed Root", 1, 0, 1)]
    finally:
        writer.dispose()
