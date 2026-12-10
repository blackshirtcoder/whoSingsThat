"""Preview stored playlist deletion impact and require current confirmation."""

from dataclasses import astuple, dataclass
from hashlib import sha256
from json import dumps

from sqlalchemy import Engine, select
from sqlalchemy.orm import Session

from .models import PlaylistInclusionRow, PlaylistRow
from .playlist_composition import (
    PlaylistGraphIntegrityError,
    _descendant_ids,
    _read_direct_memberships,
    _resolve_stored_membership,
)
from .playlists import _delete_playlist_row, _require_playlist


@dataclass(frozen=True, slots=True)
class AffectedPlaylist:
    """Stored membership consequences for one ancestor of the target."""

    playlist_id: str
    name: str
    directly_references_target: bool
    before_track_count: int
    after_track_count: int
    lost_track_ids: tuple[int, ...]

    @property
    def lost_track_count(self) -> int:
        return len(self.lost_track_ids)


@dataclass(frozen=True, slots=True)
class PlaylistDeletionImpact:
    """Detached target and ancestor impact, with ancestors ordered by playlist ID."""

    playlist_id: str
    name: str
    resolved_track_count: int
    affected_playlists: tuple[AffectedPlaylist, ...]
    fingerprint: str


class PlaylistDeletionConflictError(ValueError):
    """The current deletion impact differs from the operator-confirmed impact."""

    def __init__(
        self, confirmed_fingerprint: str, current_impact: PlaylistDeletionImpact
    ):
        super().__init__(
            f"playlist deletion impact changed: {current_impact.playlist_id}"
        )
        self.confirmed_fingerprint = confirmed_fingerprint
        self.current_impact = current_impact


def preview_playlist_deletion(
    engine: Engine, playlist_id: str
) -> PlaylistDeletionImpact:
    """Preview deletion from one read snapshot, raising on missing ID or corrupt graph."""

    with Session(engine) as session, session.begin():
        session.connection().exec_driver_sql("BEGIN")
        return _read_deletion_impact(session, _require_playlist(session, playlist_id))


def delete_playlist_if_confirmed(
    engine: Engine, playlist_id: str, *, confirmed_fingerprint: str
) -> None:
    """Delete only on a current fingerprint, or raise with the latest impact.

    A missing target raises PlaylistNotFoundError. Corrupt relevant membership
    raises PlaylistGraphIntegrityError. A mismatch raises PlaylistDeletionConflictError.
    """

    if not isinstance(confirmed_fingerprint, str):
        raise TypeError("confirmed fingerprint must be a string")
    with Session(engine) as session, session.begin():
        session.connection().exec_driver_sql("BEGIN IMMEDIATE")
        target = _require_playlist(session, playlist_id)
        impact = _read_deletion_impact(session, target)
        if confirmed_fingerprint != impact.fingerprint:
            raise PlaylistDeletionConflictError(confirmed_fingerprint, impact)
        _delete_playlist_row(session, target)


def _read_deletion_impact(
    session: Session, target: PlaylistRow
) -> PlaylistDeletionImpact:
    target_id = target.playlist_id
    inclusion = PlaylistInclusionRow
    ancestors = (
        select(PlaylistRow.playlist_id)
        .where(PlaylistRow.playlist_id == target_id)
        .cte("deletion_ancestors", recursive=True)
    )
    # UNION deduplicates identities and terminates even with a stored cycle.
    ancestors = ancestors.union(
        select(inclusion.parent_playlist_id).join(
            ancestors, ancestors.c.playlist_id == inclusion.child_playlist_id
        )
    )
    affected_names: dict[str, str] = {}
    for ancestor_id, name in session.execute(
        select(ancestors.c.playlist_id, PlaylistRow.name)
        .outerjoin(PlaylistRow, PlaylistRow.playlist_id == ancestors.c.playlist_id)
        .where(ancestors.c.playlist_id != target_id)
        .order_by(ancestors.c.playlist_id)
    ):
        if name is None:
            raise PlaylistGraphIntegrityError(
                target_id, f"missing parent playlist {ancestor_id}"
            )
        affected_names[ancestor_id] = name

    # Resolve the target, ancestors and their surviving alternative paths.
    reachable = _descendant_ids(
        select(ancestors.c.playlist_id).cte("deletion_membership", recursive=True)
    )
    graph: dict[str | None, list[str]] = {}
    for parent_id, child_id in session.execute(
        select(PlaylistRow.playlist_id, inclusion.child_playlist_id)
        .join(reachable, reachable.c.playlist_id == PlaylistRow.playlist_id)
        .outerjoin(inclusion, inclusion.parent_playlist_id == PlaylistRow.playlist_id)
    ):
        children = graph.setdefault(parent_id, [])
        if child_id is not None:
            children.append(child_id)
    direct = _read_direct_memberships(session, graph, reachable)

    before: dict[str | None, set[int] | None] = {}
    target_tracks = _resolve_stored_membership(graph, direct, before, target_id)
    affected_tracks = {
        ancestor_id: _resolve_stored_membership(graph, direct, before, ancestor_id)
        for ancestor_id in affected_names
    }
    directly_referencing = {node for node in affected_names if target_id in graph[node]}
    after_graph = {
        node: [child for child in children if child != target_id]
        for node, children in graph.items()
        if node != target_id
    }
    # The reverse traversal already identified every node whose membership can change.
    after = {
        node: tracks
        for node, tracks in before.items()
        if node != target_id and node not in affected_names
    }
    affected = []
    for ancestor_id, name in affected_names.items():
        old_tracks = affected_tracks[ancestor_id]
        new_tracks = _resolve_stored_membership(after_graph, direct, after, ancestor_id)
        affected.append(
            AffectedPlaylist(
                ancestor_id,
                name,
                ancestor_id in directly_referencing,
                len(old_tracks),
                len(new_tracks),
                tuple(sorted(old_tracks - new_tracks)),
            )
        )

    edges = sorted(
        (parent, child) for parent, children in graph.items() for child in children
    )
    payload = dumps(
        (
            target_id,
            target.name,
            sorted(target_tracks),
            [astuple(ancestor) for ancestor in affected],
            edges,
        ),
        separators=(",", ":"),
    )
    fingerprint = sha256(payload.encode("ascii")).hexdigest()
    return PlaylistDeletionImpact(
        target_id, target.name, len(target_tracks), tuple(affected), fingerprint
    )
