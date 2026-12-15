"""Resolve and atomically edit composite playlist membership in SQLite."""

from collections.abc import Container, Iterable, Iterator
from dataclasses import dataclass
from datetime import UTC, datetime
from hashlib import sha256
from itertools import batched
from json import dumps
from uuid import uuid4

from sqlalchemy import Engine, and_, delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.sql.elements import ColumnElement
from sqlalchemy.sql.selectable import CTE

from .catalog import StoredTrack, _stored_track_from_row
from .models import PlaylistInclusionRow, PlaylistRow, PlaylistTrackRow, TrackRow
from .playlists import (
    DuplicatePlaylistNameError,
    PlaylistNotFoundError,
    StoredPlaylist,
    TrackNotFoundError,
    _is_duplicate_playlist_name,
    _playlist_summary_query,
    _playlist_with_name_key_exists,
    _read_playlists,
    _require_playlist,
    _require_tracks,
    _stored_playlist_from_row,
    _validate_description,
    _validated_track_ids,
    normalize_playlist_name,
    playlist_name_uniqueness_key,
)


@dataclass(frozen=True, slots=True)
class TrackPlaylistMembership:
    playlist_id: str
    name: str
    is_direct: bool
    is_inherited: bool


def read_track_playlist_memberships(
    session: Session, track_id: int
) -> tuple[TrackPlaylistMembership, ...]:
    """Find direct memberships and walk upward through composite playlists."""
    direct = (
        select(PlaylistTrackRow.playlist_id)
        .where(PlaylistTrackRow.track_id == track_id)
        .cte("direct_memberships")
    )
    reachable = select(direct.c.playlist_id).cte("reachable_playlists", recursive=True)
    # UNION deduplicates diamond paths and terminates even with a corrupt cycle.
    reachable = reachable.union(
        select(PlaylistInclusionRow.parent_playlist_id).join(
            reachable, PlaylistInclusionRow.child_playlist_id == reachable.c.playlist_id
        )
    )
    inherited = select(PlaylistInclusionRow.parent_playlist_id).where(
        PlaylistInclusionRow.child_playlist_id.in_(select(reachable.c.playlist_id))
    )
    rows = session.execute(
        select(
            PlaylistRow.playlist_id,
            PlaylistRow.name,
            PlaylistRow.playlist_id.in_(select(direct.c.playlist_id)),
            PlaylistRow.playlist_id.in_(inherited),
        )
        .where(PlaylistRow.playlist_id.in_(select(reachable.c.playlist_id)))
        .order_by(PlaylistRow.name_key, PlaylistRow.playlist_id)
    )
    return tuple(TrackPlaylistMembership(*row) for row in rows)


@dataclass(frozen=True, slots=True)
class PlaylistEditState:
    """Saved metadata and direct composition from one database snapshot."""

    playlist: StoredPlaylist
    direct_track_ids: tuple[int, ...]
    direct_child_playlist_ids: tuple[str, ...]

    @property
    def fingerprint(self) -> str:
        payload = dumps(
            (
                self.playlist.name,
                self.playlist.description,
                sorted(self.direct_track_ids),
                sorted(self.direct_child_playlist_ids),
            ),
            separators=(",", ":"),
        )
        return sha256(payload.encode("ascii")).hexdigest()


class PlaylistEditConflictError(ValueError):
    """The saved composition differs from what the editor authorized replacing."""

    def __init__(self, expected_fingerprint: str, current_state: PlaylistEditState):
        super().__init__(
            f"playlist changed since it was read: {current_state.playlist.playlist_id}"
        )
        self.expected_fingerprint = expected_fingerprint
        self.current_state = current_state


class PlaylistSaveDestinationNotFoundError(PlaylistNotFoundError):
    """The destination of a conditional save no longer exists."""


class PlaylistReferenceNotFoundError(PlaylistNotFoundError):
    """A proposed immediate child playlist does not exist."""


class PlaylistCycleError(ValueError):
    """The proposed composition would create a cycle through the edited root."""

    def __init__(self, cycle: tuple[str, ...]):
        super().__init__(
            f"playlist inclusion would create a cycle: {' -> '.join(cycle)}"
        )
        self.cycle = cycle


class PlaylistGraphIntegrityError(RuntimeError):
    """The root depends on a corrupt stored inclusion or membership."""

    def __init__(self, playlist_id: str | None, detail: str):
        root = playlist_id if playlist_id is not None else "unsaved playlist"
        super().__init__(f"cannot resolve {root}: {detail}")
        self.playlist_id = playlist_id


@dataclass(frozen=True, slots=True)
class TrackMembershipProvenance:
    """Independent direct membership and all contributing immediate children."""

    track_id: int
    is_direct: bool
    inherited_from_child_ids: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ResolvedPlaylist:
    """Detached composition ordered by stable IDs, with children in summary order."""

    playlist: StoredPlaylist | None
    direct_track_ids: tuple[int, ...]
    direct_children: tuple[StoredPlaylist, ...]
    tracks: tuple[StoredTrack, ...]
    provenance: tuple[TrackMembershipProvenance, ...]

    @property
    def direct_track_count(self) -> int:
        return len(self.direct_track_ids)

    @property
    def direct_child_playlist_count(self) -> int:
        return len(self.direct_children)

    @property
    def resolved_track_ids(self) -> tuple[int, ...]:
        return tuple(track.track_id for track in self.tracks)

    @property
    def resolved_track_count(self) -> int:
        return len(self.tracks)


@dataclass(frozen=True, slots=True)
class ResolvedPlaylistSummary:
    """Discovery metadata with no count when stored membership is corrupt."""

    playlist_id: str
    name: str
    resolved_track_count: int | None


@dataclass(frozen=True, slots=True)
class PlaylistCompositionSummary:
    """Saved metadata and counts, including direct counts for corrupt roots."""

    playlist: StoredPlaylist
    direct_child_playlist_count: int
    resolved_track_count: int | None


def list_resolved_playlist_summaries(engine: Engine) -> tuple[ResolvedPlaylistSummary, ...]:
    """Count unique stored tracks for every root in one SQLite read snapshot."""

    with Session(engine) as session, session.begin():
        session.connection().exec_driver_sql("BEGIN")
        playlists = tuple(session.scalars(
            select(PlaylistRow).order_by(PlaylistRow.name_key, PlaylistRow.playlist_id)
        ))
        counts = _read_composition_counts(session, (row.playlist_id for row in playlists))
        return tuple(
            ResolvedPlaylistSummary(row.playlist_id, row.name, counts[row.playlist_id][1])
            for row in playlists
        )


def list_playlist_composition_summaries(engine: Engine) -> tuple[PlaylistCompositionSummary, ...]:
    """Read ordered playlist metadata and direct and resolved counts in one snapshot."""

    with Session(engine) as session, session.begin():
        session.connection().exec_driver_sql("BEGIN")
        playlists = _read_playlists(session, _playlist_summary_query())
        counts = _read_composition_counts(session, (playlist.playlist_id for playlist in playlists))
        return tuple(
            PlaylistCompositionSummary(playlist, *counts[playlist.playlist_id])
            for playlist in playlists
        )


def _read_composition_counts(
    session: Session, playlist_ids: Iterable[str]
) -> dict[str, tuple[int, int | None]]:
    """Read child and resolved track counts within the caller's snapshot."""

    graph: dict[str | None, list[str]] = {playlist_id: [] for playlist_id in playlist_ids}
    for parent, child in session.execute(
        select(PlaylistInclusionRow.parent_playlist_id, PlaylistInclusionRow.child_playlist_id)
    ):
        if parent in graph:
            graph[parent].append(child)

    direct = _read_direct_memberships(session, graph)
    # Reuse completed subgraphs across roots. None propagates corruption
    # to ancestors without inventing a count.
    resolved: dict[str | None, set[int] | None] = {}
    counts: dict[str, tuple[int, int | None]] = {}
    for root_id, children in graph.items():
        assert root_id is not None
        try:
            membership = _resolve_stored_membership(graph, direct, resolved, root_id)
        except PlaylistGraphIntegrityError:
            resolved[root_id] = None
            membership = None
        counts[root_id] = (len(children), len(membership) if membership is not None else None)
    return counts


def get_playlist_edit_state(engine: Engine, playlist_id: str) -> PlaylistEditState:
    """Read saved metadata, direct membership and its fingerprint, even for a cyclic graph."""

    with Session(engine) as session, session.begin():
        # sqlite3 legacy transaction control does not begin on SELECT.
        session.connection().exec_driver_sql("BEGIN")
        return _read_edit_state(session, _require_playlist(session, playlist_id))


def resolve_playlist(engine: Engine, playlist_id: str) -> ResolvedPlaylist:
    """Resolve saved membership from one explicit SQLite read snapshot."""

    with Session(engine) as session, session.begin():
        session.connection().exec_driver_sql("BEGIN")
        return _resolve(session, _require_playlist(session, playlist_id))


def resolve_playlist_draft(
    engine: Engine,
    *,
    playlist_id: str | None = None,
    track_ids: Iterable[int] = (),
    child_playlist_ids: Iterable[str] = (),
) -> ResolvedPlaylist:
    """Overlay complete proposed membership; None identifies a new, unsaved root."""

    if playlist_id is not None and not isinstance(playlist_id, str):
        raise TypeError("playlist ID must be a string or None")
    direct_tracks = tuple(sorted(_validated_track_ids(track_ids)))
    children = _validated_child_ids(child_playlist_ids)
    with Session(engine) as session, session.begin():
        session.connection().exec_driver_sql("BEGIN")
        root = (
            _require_playlist(session, playlist_id) if playlist_id is not None else None
        )
        return _resolve(session, root, direct_tracks, children)


def create_playlist_with_composition(
    engine: Engine,
    name: str,
    description: str | None = None,
    *,
    track_ids: Iterable[int] = (),
    child_playlist_ids: Iterable[str] = (),
) -> PlaylistEditState:
    """Create a playlist with complete composition, including for Save As."""

    return _write_composition(
        engine, None, None, name, description, track_ids, child_playlist_ids
    )


def save_playlist_composition(
    engine: Engine,
    playlist_id: str,
    *,
    expected_fingerprint: str,
    name: str,
    description: str | None,
    track_ids: Iterable[int],
    child_playlist_ids: Iterable[str],
) -> PlaylistEditState:
    """Replace the complete composition if the expected saved state still matches.

    A confirmed overwrite uses the fingerprint of the state shown in the conflict.
    """

    if not isinstance(playlist_id, str):
        raise TypeError("playlist ID must be a string")
    if not isinstance(expected_fingerprint, str):
        raise TypeError("expected fingerprint must be a string")
    return _write_composition(
        engine,
        playlist_id,
        expected_fingerprint,
        name,
        description,
        track_ids,
        child_playlist_ids,
    )


def _read_edit_state(session: Session, row: PlaylistRow) -> PlaylistEditState:
    tracks = tuple(
        session.scalars(
            select(PlaylistTrackRow.track_id)
            .where(PlaylistTrackRow.playlist_id == row.playlist_id)
            .order_by(PlaylistTrackRow.track_id)
        )
    )
    children = tuple(
        session.scalars(
            select(PlaylistInclusionRow.child_playlist_id)
            .where(PlaylistInclusionRow.parent_playlist_id == row.playlist_id)
            .order_by(PlaylistInclusionRow.child_playlist_id)
        )
    )
    return PlaylistEditState(
        _stored_playlist_from_row(row, len(tracks)), tracks, children
    )


def _validated_child_ids(playlist_ids: Iterable[str]) -> tuple[str, ...]:
    if isinstance(playlist_ids, str):
        raise TypeError("child playlist IDs must be an iterable of strings")
    unique_ids: set[str] = set()
    for playlist_id in playlist_ids:
        if not isinstance(playlist_id, str):
            raise TypeError("child playlist IDs must be strings")
        if not playlist_id:
            raise ValueError("child playlist IDs must not be empty")
        unique_ids.add(playlist_id)
    return tuple(sorted(unique_ids))


def _reachable_graph(
    session: Session, root_id: str | None, proposed_children: tuple[str, ...] | None
) -> tuple[CTE, dict[str | None, list[str]]]:
    seed = select(PlaylistRow.playlist_id)
    if proposed_children is None:
        seed = seed.where(PlaylistRow.playlist_id == root_id)
    else:
        # Bind the proposed set as a single parameter, even for large playlists.
        proposed_ids = func.json_each(dumps(proposed_children)).table_valued("value")
        seed = seed.where(PlaylistRow.playlist_id.in_(select(proposed_ids.c.value)))

    excluded_parent = root_id if proposed_children is not None else None
    reachable = _descendant_ids(seed.cte("reachable_playlists", recursive=True), excluded_parent)
    edge = _descendant_edge(reachable, excluded_parent)

    query = (
        select(
            reachable.c.playlist_id,
            PlaylistRow.playlist_id,
            PlaylistInclusionRow.child_playlist_id,
        )
        .select_from(reachable)
        .outerjoin(PlaylistRow, PlaylistRow.playlist_id == reachable.c.playlist_id)
        .outerjoin(PlaylistInclusionRow, edge)
        .order_by(reachable.c.playlist_id, PlaylistInclusionRow.child_playlist_id)
    )
    graph: dict[str | None, list[str]] = {}
    for playlist_id, stored_id, child_id in session.execute(query):
        if stored_id is None:
            raise PlaylistGraphIntegrityError(
                root_id, f"missing included playlist {playlist_id}"
            )
        children = graph.setdefault(playlist_id, [])
        if child_id is not None:
            children.append(child_id)
    if proposed_children is not None:
        for child in proposed_children:
            if child not in graph:
                raise PlaylistReferenceNotFoundError(child)
        graph[root_id] = list(proposed_children)
    return reachable, graph


def _descendant_ids(seed: CTE, excluded_parent: str | None = None) -> CTE:
    # UNION visits each identity once and terminates even with a corrupt cycle.
    return seed.union(
        select(PlaylistInclusionRow.child_playlist_id).join(
            seed, _descendant_edge(seed, excluded_parent)
        )
    )


def _descendant_edge(reachable: CTE, excluded_parent: str | None) -> ColumnElement[bool]:
    edge = reachable.c.playlist_id == PlaylistInclusionRow.parent_playlist_id
    if excluded_parent is not None:
        return and_(edge, PlaylistInclusionRow.parent_playlist_id != excluded_parent)
    return edge


def _children_first(
    graph: dict[str | None, list[str]],
    root_id: str | None,
    *,
    proposed: bool,
    completed: Container[str | None] = (),
    report_cycle: bool = False,
) -> list[str | None]:
    if root_id in completed:
        return []
    visited: set[str | None] = set()
    order: list[str | None] = []
    active = {root_id}
    stack: list[tuple[str | None, Iterator[str]]] = [(root_id, iter(graph[root_id]))]
    while stack:
        node, children = stack[-1]
        child = next(children, None)
        if child is None:
            stack.pop()
            active.remove(node)
            visited.add(node)
            order.append(node)
        elif child in active:
            path = [playlist_id for playlist_id, _ in stack]
            cycle = tuple(
                playlist_id
                for playlist_id in path[path.index(child) :]
                if playlist_id is not None
            ) + (child,)
            if report_cycle or (proposed and child == root_id):
                raise PlaylistCycleError(cycle)
            raise PlaylistGraphIntegrityError(
                root_id, f"stored inclusion cycle: {' -> '.join(cycle)}"
            )
        elif child not in completed and child not in visited:
            if child not in graph:
                raise PlaylistGraphIntegrityError(root_id, f"missing included playlist {child}")
            active.add(child)
            stack.append((child, iter(graph[child])))
    return order


def _read_direct_memberships(
    session: Session, playlist_ids: Iterable[str | None], reachable: CTE | None = None
) -> dict[str, set[int] | None]:
    """Read direct track IDs, marking playlists with dangling catalog references."""

    query = select(
        PlaylistTrackRow.playlist_id, PlaylistTrackRow.track_id, TrackRow.track_id
    ).outerjoin(TrackRow, TrackRow.track_id == PlaylistTrackRow.track_id)
    if reachable is not None:
        query = query.join(reachable, reachable.c.playlist_id == PlaylistTrackRow.playlist_id)
    direct: dict[str, set[int] | None] = {
        playlist_id: set() for playlist_id in playlist_ids if playlist_id is not None
    }
    for playlist_id, track_id, stored_id in session.execute(query):
        if (tracks := direct.get(playlist_id)) is not None:
            if stored_id is None:
                direct[playlist_id] = None
            else:
                tracks.add(track_id)
    return direct


def _resolve_stored_membership(
    graph: dict[str | None, list[str]],
    direct: dict[str, set[int] | None],
    resolved: dict[str | None, set[int] | None],
    root_id: str,
) -> set[int]:
    """Resolve stored track IDs with request-local memoization shared across roots."""

    for node in _children_first(graph, root_id, proposed=False, completed=resolved):
        assert node is not None
        tracks = direct[node]
        if tracks is not None:
            tracks = tracks.copy()
            for child in graph[node]:
                inherited = resolved[child]
                if inherited is None:
                    tracks = None
                    break
                tracks.update(inherited)
        resolved[node] = tracks
    membership = resolved[root_id]
    if membership is None:
        raise PlaylistGraphIntegrityError(root_id, "unresolvable stored track membership")
    return membership


def _resolve(
    session: Session,
    root: PlaylistRow | None,
    proposed_tracks: tuple[int, ...] | None = None,
    proposed_children: tuple[str, ...] | None = None,
) -> ResolvedPlaylist:
    root_id = root.playlist_id if root is not None else None
    reachable, graph = _reachable_graph(session, root_id, proposed_children)
    order = _children_first(graph, root_id, proposed=proposed_children is not None)
    child_ids = graph[root_id]

    # Propagate immediate-child sources in topological order. This avoids
    # materializing a full resolved track set at every node in a deep chain.
    playlist_sources: dict[str, set[str]] = {child: {child} for child in child_ids}
    for playlist_id in reversed(order):
        if playlist_id == root_id:
            continue
        for child in graph[playlist_id]:
            playlist_sources.setdefault(child, set()).update(
                playlist_sources[playlist_id]
            )

    direct_tracks = set(proposed_tracks or ())
    track_sources: dict[int, set[str]] = {track_id: set() for track_id in direct_tracks}
    membership = select(PlaylistTrackRow.playlist_id, PlaylistTrackRow.track_id).join(
        reachable, reachable.c.playlist_id == PlaylistTrackRow.playlist_id
    )
    for playlist_id, track_id in session.execute(membership):
        if playlist_id != root_id:
            track_sources.setdefault(track_id, set()).update(
                playlist_sources[playlist_id]
            )
        elif proposed_tracks is None:
            direct_tracks.add(track_id)
            track_sources.setdefault(track_id, set())

    tracks = tuple(
        _stored_track_from_row(row)
        for batch in batched(sorted(track_sources), 500)
        for row in session.scalars(
            select(TrackRow)
            .where(TrackRow.track_id.in_(batch))
            .order_by(TrackRow.track_id)
        )
    )
    missing = track_sources.keys() - {track.track_id for track in tracks}
    if proposed_tracks is not None and (missing_proposed := missing & direct_tracks):
        raise TrackNotFoundError(sorted(missing_proposed))
    if missing:
        raise PlaylistGraphIntegrityError(
            root_id, f"missing catalog tracks {sorted(missing)}"
        )

    child_summaries = _read_playlists(
        session,
        _playlist_summary_query().where(
            PlaylistRow.playlist_id.in_(
                select(func.json_each(dumps(child_ids)).table_valued("value").c.value)
            )
        ),
    )
    return ResolvedPlaylist(
        _stored_playlist_from_row(root, len(direct_tracks))
        if root is not None
        else None,
        tuple(sorted(direct_tracks)),
        child_summaries,
        tracks,
        tuple(
            TrackMembershipProvenance(
                track_id, track_id in direct_tracks, tuple(sorted(sources))
            )
            for track_id, sources in sorted(track_sources.items())
        ),
    )


def _write_composition(
    engine: Engine,
    playlist_id: str | None,
    expected_fingerprint: str | None,
    name: str,
    description: str | None,
    track_ids: Iterable[int],
    child_playlist_ids: Iterable[str],
) -> PlaylistEditState:
    # Consume caller iterables before acquiring the SQLite writer reservation.
    track_ids = tuple(track_ids)
    if not isinstance(child_playlist_ids, str):
        child_playlist_ids = tuple(child_playlist_ids)
    normalized_name = None
    try:
        with Session(engine) as session, session.begin():
            # Serialize validation with other writers before observing any saved state.
            session.connection().exec_driver_sql("BEGIN IMMEDIATE")
            row = None
            if playlist_id is not None:
                assert expected_fingerprint is not None
                row = session.get(PlaylistRow, playlist_id)
                if row is None:
                    raise PlaylistSaveDestinationNotFoundError(playlist_id)
                current_state = _read_edit_state(session, row)
                if expected_fingerprint != current_state.fingerprint:
                    raise PlaylistEditConflictError(expected_fingerprint, current_state)

            normalized_name = normalize_playlist_name(name)
            name_key = playlist_name_uniqueness_key(normalized_name)
            _validate_description(description)
            if _playlist_with_name_key_exists(session, name_key, excluding=playlist_id):
                raise DuplicatePlaylistNameError(normalized_name)
            tracks = tuple(sorted(_validated_track_ids(track_ids)))
            children = _validated_child_ids(child_playlist_ids)
            # Keep the direct-track check first, then resolve the proposed
            # overlay in this write transaction, including inherited tracks.
            _require_tracks(session, tracks)
            _resolve(session, row, tracks, children)

            if row is None:
                row = PlaylistRow(
                    playlist_id=str(uuid4()), created_at=datetime.now(UTC)
                )
                session.add(row)
            else:
                session.execute(
                    delete(PlaylistTrackRow).where(
                        PlaylistTrackRow.playlist_id == playlist_id
                    )
                )
                session.execute(
                    delete(PlaylistInclusionRow).where(
                        PlaylistInclusionRow.parent_playlist_id == playlist_id
                    )
                )
            row.name = normalized_name
            row.name_key = name_key
            row.description = description
            session.flush()
            session.add_all(
                PlaylistTrackRow(playlist_id=row.playlist_id, track_id=track_id)
                for track_id in tracks
            )
            session.add_all(
                PlaylistInclusionRow(
                    parent_playlist_id=row.playlist_id, child_playlist_id=child
                )
                for child in children
            )
            session.flush()
            return PlaylistEditState(
                _stored_playlist_from_row(row, len(tracks)), tracks, children
            )
    except IntegrityError as error:
        if normalized_name is not None and _is_duplicate_playlist_name(error):
            raise DuplicatePlaylistNameError(normalized_name) from error
        raise
