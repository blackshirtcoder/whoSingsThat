"""Portable playlist documents and transactional SQLite import and export."""

import json
import re
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, datetime
from hashlib import sha256
from hmac import compare_digest, digest
from itertools import batched
from time import monotonic
from unicodedata import category, decimal, normalize
from uuid import uuid4

from sqlalchemy import Engine, delete, insert, select
from sqlalchemy.orm import Session

from who_sings_that.catalog.fingerprint import normalize_recording_text

from .catalog import _stored_track_from_row
from .models import PlaylistInclusionRow, PlaylistRow, PlaylistTrackRow, TrackRow
from .playlist_composition import (
    PlaylistCycleError,
    PlaylistGraphIntegrityError,
    _children_first,
)
from .playlists import normalize_playlist_name, playlist_name_uniqueness_key

FORMAT = "wst-playlists"
MAX_DOCUMENT_BYTES = 32 * 1024 * 1024
_DOCUMENT_LIMIT_LABEL = f"{MAX_DOCUMENT_BYTES // (1024 * 1024)} MiB"
type Song = tuple[str, str]


class PortablePlaylistError(ValueError):
    def __init__(
        self,
        message: str,
        *,
        code: str = "invalid_portable_playlists",
        status: int = 422,
    ):
        super().__init__(message)
        self.code = code
        self.status = status


def _natural(value: str) -> tuple:
    folded = "".join(
        char
        for char in normalize("NFD", value.casefold())
        if not category(char).startswith("M")
    )
    # Compare digit runs by magnitude without converting arbitrary input to integers.
    parts = re.split(r"(\d+)", folded)
    key = []
    for index, part in enumerate(parts):
        if index % 2:
            digits = "".join(str(decimal(char)) for char in part).lstrip("0")
            key.append((len(digits), digits))
        else:
            key.append((part,))
    return tuple(key)


def _name_order(name: str) -> tuple:
    return _natural(name), name


def _song_order(song: Song) -> tuple:
    return _natural(song[0]), _natural(song[1]), song


def _song_key(artist: object, title: object) -> Song | None:
    artist_key = normalize_recording_text(artist)
    title_key = normalize_recording_text(title)
    return (artist_key, title_key) if artist_key and title_key else None


def _song_reference(pair: Song) -> str:
    return json.dumps(pair, ensure_ascii=False, separators=(",", ":"))


def _json_bytes(value: object) -> bytes:
    return json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode()


def _valid_string(value: object) -> bool:
    if not isinstance(value, str):
        return False
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        return False
    return True


def _unique_object(pairs: list[tuple[str, object]]) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise PortablePlaylistError(
                f"JSON object contains a repeated field {key!r}."
            )
        result[key] = value
    return result


def _invalid_constant(value: str) -> None:
    raise PortablePlaylistError(f"{value} is not a valid JSON value.")


def _validate_graph(graph: dict[str, list[str]], names: dict[str, str]) -> None:
    # A synthetic root lets the existing iterative graph traversal validate all
    # components in one pass, including collections deeper than Python's stack.
    try:
        _children_first(
            {**graph, None: list(graph)}, None, proposed=False, report_cycle=True
        )
    except PlaylistCycleError as error:
        path = " → ".join(names[node] for node in error.cycle)
        raise PortablePlaylistError(
            f"Playlist inclusion would create a cycle: {path}. Change the relevant inclusions or conflict choices."
        ) from error
    except PlaylistGraphIntegrityError as error:
        raise PortablePlaylistError(str(error)) from error


@dataclass(frozen=True)
class Definition:
    name: str
    description: str
    includes: tuple[str, ...]
    songs: dict[Song, Song]


def parse_document(raw: bytes) -> dict[str, Definition]:
    if len(raw) > MAX_DOCUMENT_BYTES:
        raise PortablePlaylistError(
            f"The portable playlist file exceeds {_DOCUMENT_LIMIT_LABEL}.", status=413
        )
    try:
        data = json.loads(
            raw.decode("utf-8-sig"),
            object_pairs_hook=_unique_object,
            parse_constant=_invalid_constant,
        )
    except PortablePlaylistError:
        raise
    except (ValueError, RecursionError) as error:
        raise PortablePlaylistError(f"Invalid UTF-8 JSON. {error}") from error
    if not isinstance(data, dict) or data.get("format") != FORMAT:
        raise PortablePlaylistError(f"The format must be {FORMAT!r}.")
    if type(data.get("version")) is not int or data["version"] != 1:
        raise PortablePlaylistError(
            "The portable playlist format requires integer version 1."
        )
    if not isinstance(data.get("playlists"), list):
        raise PortablePlaylistError("The playlists field must be an array.")

    definitions = {}
    for index, item in enumerate(data["playlists"], 1):
        if not isinstance(item, dict):
            raise PortablePlaylistError(f"Playlist entry {index} must be an object.")
        try:
            name = normalize_playlist_name(item.get("name"))
            key = playlist_name_uniqueness_key(name)
        except (TypeError, ValueError) as error:
            raise PortablePlaylistError(
                f"Invalid name in playlist entry {index}. {error}"
            ) from error
        if key in definitions:
            raise PortablePlaylistError(f"Duplicate playlist definition for {name!r}.")
        if not _valid_string(item.get("description")):
            raise PortablePlaylistError(
                f"{name!r} requires a UTF-8 description string."
            )
        if not isinstance(item.get("includes"), list) or not isinstance(
            item.get("songs"), list
        ):
            raise PortablePlaylistError(f"{name!r} requires includes and songs arrays.")
        try:
            includes = tuple(
                dict.fromkeys(map(playlist_name_uniqueness_key, item["includes"]))
            )
        except (TypeError, ValueError) as error:
            raise PortablePlaylistError(
                f"Invalid included playlist in {name!r}. {error}"
            ) from error
        songs = {}
        for position, song in enumerate(item["songs"], 1):
            if not isinstance(song, dict) or not (
                pair := _song_key(song.get("artist"), song.get("title"))
            ):
                raise PortablePlaylistError(
                    f"Song entry {position} in {name!r} requires a valid artist and title."
                )
            songs.setdefault(pair, (song["artist"], song["title"]))
        definitions[key] = Definition(name, item["description"], includes, songs)

    names = {key: item.name for key, item in definitions.items()}
    for item in definitions.values():
        for child in item.includes:
            if child not in definitions:
                raise PortablePlaylistError(
                    f"{item.name!r} includes undefined playlist {child!r}."
                )
    _validate_graph(
        {key: list(item.includes) for key, item in definitions.items()}, names
    )
    return dict(
        sorted(definitions.items(), key=lambda entry: _name_order(entry[1].name))
    )


def _saved_playlists(
    session: Session,
) -> tuple[dict[str, PlaylistRow], dict[str, list[str]]]:
    rows = {
        row.playlist_id: row
        for row in session.scalars(
            select(PlaylistRow).order_by(PlaylistRow.playlist_id)
        )
    }
    graph = {identity: [] for identity in rows}
    edges = select(
        PlaylistInclusionRow.parent_playlist_id, PlaylistInclusionRow.child_playlist_id
    ).order_by(PlaylistInclusionRow.child_playlist_id)
    for parent, child in session.execute(edges):
        graph[parent].append(child)
    return rows, graph


def _reachable(graph: dict[str, list[str]], roots: Iterable[str]) -> set[str]:
    visited = set()
    pending = list(roots)
    while pending:
        identity = pending.pop()
        if identity not in visited:
            visited.add(identity)
            pending.extend(graph.get(identity, ()))
    return visited


@dataclass(frozen=True)
class PlaylistExport:
    content: bytes
    filename: str
    collapsed: int
    unidentifiable: int


def export_playlists(engine: Engine, requested: list[str] | None) -> PlaylistExport:
    with Session(engine, expire_on_commit=False) as session, session.begin():
        session.connection().exec_driver_sql("BEGIN")
        rows, graph = _saved_playlists(session)
        roots = set(rows) if requested is None else set(requested)
        if not roots or roots - rows.keys():
            raise PortablePlaylistError(
                "The requested playlists are unavailable. Refresh the playlist listing.",
                status=409,
            )
        included = _reachable(graph, roots)
        songs = defaultdict(list)
        query = select(
            PlaylistTrackRow.playlist_id, TrackRow.artist, TrackRow.title
        ).join(TrackRow, TrackRow.track_id == PlaylistTrackRow.track_id)
        for identity, artist, title in session.execute(query):
            if identity in included:
                songs[identity].append((artist, title))

    _validate_graph(
        {identity: graph[identity] for identity in sorted(included)},
        {identity: rows[identity].name for identity in included},
    )
    collapsed = unidentifiable = 0
    definitions = []
    for identity in sorted(included, key=lambda key: _name_order(rows[key].name)):
        saved = rows[identity]
        unique = {}
        valid_songs = []
        for artist, title in songs[identity]:
            if pair := _song_key(artist, title):
                valid_songs.append(((artist, title), pair))
            else:
                unidentifiable += 1
        for (artist, title), pair in sorted(
            valid_songs, key=lambda entry: _song_order(entry[0])
        ):
            if pair in unique:
                collapsed += 1
            else:
                unique[pair] = {"artist": artist, "title": title}
        definitions.append(
            {
                "name": saved.name,
                "description": saved.description or "",
                "includes": sorted(
                    (rows[child].name for child in graph[identity]), key=_name_order
                ),
                "songs": list(unique.values()),
            }
        )
    if requested is None:
        filename = "WST-All-Playlists.json"
    elif len(roots) == 1:
        # WST- protects Windows device names (including CON.txt and LPT1).
        # Keep the exact display name in the document, even for dot-only names.
        stem = rows[next(iter(roots))].name.rstrip(" .") or "Playlist"
        filename = f"WST-{stem}.json"
    else:
        filename = "WST-Selected-Playlists.json"
    content = json.dumps(
        {"format": FORMAT, "version": 1, "playlists": definitions},
        ensure_ascii=False,
        indent=2,
    )
    encoded = (content + "\n").encode("utf-8")
    if len(encoded) > MAX_DOCUMENT_BYTES:
        raise PortablePlaylistError(
            f"The playlist export exceeds the {_DOCUMENT_LIMIT_LABEL} limit. "
            "Smaller selections may fit, depending on the size of their included child playlists.",
            code="playlist_export_too_large",
            status=413,
        )
    return PlaylistExport(encoded, filename, collapsed, unidentifiable)


@dataclass(frozen=True)
class ConflictChoice:
    action: str
    name: str
    existing_id: str


@dataclass(frozen=True)
class Review:
    details: dict
    destinations: dict[str, str]
    tracks: dict[str, set[int]]
    edges: dict[str, list[str]]
    token: str


def _review(session, definitions, conflicts, matches, secret) -> Review:
    rows, saved_graph = _saved_playlists(session)
    by_name = {row.name_key: row for row in rows.values()}
    memberships = defaultdict(list)
    for identity, track_id in session.execute(
        select(PlaylistTrackRow.playlist_id, PlaylistTrackRow.track_id).order_by(
            PlaylistTrackRow.track_id
        )
    ):
        memberships[identity].append(track_id)
    errors = []
    stale_choices = False
    for key in conflicts.keys() - definitions.keys():
        errors.append(
            f"No imported playlist definition matches conflict choice {key!r}."
        )
    if matches:
        references = {
            _song_reference(pair)
            for definition in definitions.values()
            for pair in definition.songs
        }
        if matches.keys() - references:
            errors.append(
                "A song selection does not match a song reference in this file."
            )
    destinations, destination_names, plans, names, facts = {}, {}, {}, {}, {}
    playlist_counts = dict.fromkeys(("new", "kept", "replaced", "renamed"), 0)
    proposed_names = set(by_name)
    for key, item in definitions.items():
        existing = by_name.get(key)
        choice = conflicts.get(key)
        if choice and (existing is None or choice.existing_id != existing.playlist_id):
            errors.append(
                f"The name conflict for {item.name!r} has changed. Review its current disposition."
            )
            choice = None
            stale_choices = True
        action = choice.action if choice else ("keep" if existing else "new")
        name = existing.name if action in {"keep", "replace"} else item.name
        identity = (
            existing.playlist_id if action in {"keep", "replace"} else f"new:{key}"
        )
        if action == "rename":
            try:
                name = normalize_playlist_name(choice.name)
                name_key = playlist_name_uniqueness_key(name)
                if name_key in proposed_names or name_key in definitions:
                    raise ValueError(
                        f"The destination name {name!r} is already reserved."
                    )
                proposed_names.add(name_key)
            except ValueError as error:
                errors.append(f"New name for {item.name!r}. {error}")
        category = {
            "new": "new",
            "keep": "kept",
            "replace": "replaced",
            "rename": "renamed",
        }[action]
        playlist_counts[category] += 1
        destinations[key] = identity
        destination_names[key] = name
        names[identity] = name
        plans[key] = {
            "key": key,
            "name": item.name,
            "destination": name,
            "action": action,
            "songs": len(item.songs),
            "children": len(item.includes),
            "description": item.description,
            "existing": None,
        }
        if existing:
            existing_facts = (
                existing.playlist_id,
                existing.name,
                existing.description,
                existing.created_at.isoformat(),
                memberships[existing.playlist_id],
                saved_graph[existing.playlist_id],
            )
            revision = sha256(_json_bytes(existing_facts)).hexdigest()
            plans[key]["existing"] = {
                "id": existing.playlist_id,
                "name": existing.name,
                "revision": revision,
                "songs": len(memberships[existing.playlist_id]),
                "children": len(saved_graph[existing.playlist_id]),
            }
            if action == "replace":
                facts[key] = existing_facts

    active = {
        key: item for key, item in definitions.items() if plans[key]["action"] != "keep"
    }
    # Scan stored text once. Load the candidate detail rows only for ambiguous pairs.
    requested = defaultdict(list)
    for key, item in active.items():
        for pair in item.songs:
            requested[pair].append(key)
    candidates = defaultdict(list)
    if requested:
        for track_id, artist, title in session.execute(
            select(TrackRow.track_id, TrackRow.artist, TrackRow.title).order_by(
                TrackRow.track_id
            )
        ):
            pair = _song_key(artist, title)
            if pair in requested:
                candidates[pair].append(track_id)

    candidate_rows = {
        row.track_id: _stored_track_from_row(row)
        for batch in batched(
            (
                track_id
                for ids in candidates.values()
                if len(ids) > 1
                for track_id in ids
            ),
            500,
        )
        for row in session.scalars(select(TrackRow).where(TrackRow.track_id.in_(batch)))
    }
    missing, ambiguous, match_facts = [], [], []
    song_counts = dict.fromkeys(("automatic", "manual", "missing", "unresolved"), 0)
    tracks = {key: set() for key in active}
    display = {
        pair: definitions[keys[0]].songs[pair] for pair, keys in requested.items()
    }
    for pair in sorted(requested, key=lambda pair: _song_order(display[pair])):
        keys = requested[pair]
        ids = candidates[pair]
        requested_id = _song_reference(pair)
        selection = matches.get(requested_id)
        chosen = None
        issue = {
            "key": requested_id,
            "artist": display[pair][0],
            "title": display[pair][1],
            "playlists": sorted(
                (destination_names[key] for key in keys), key=_name_order
            ),
        }
        candidate_details = []
        if not ids:
            category = "missing"
            missing.append(issue)
        elif len(ids) == 1:
            category, chosen = "automatic", ids[0]
        else:
            if selection in ids:
                chosen = selection
            category = "unresolved" if chosen is None else "manual"
            candidate_details = [
                {
                    "track_id": track.track_id,
                    "artist": track.artist,
                    "title": track.title,
                    "relative_path": track.relative_path,
                    "duration_seconds": track.duration_seconds,
                    "file_size_bytes": track.file_size_bytes,
                    "media_status": track.media_status.value,
                    "metadata_status": track.metadata_status.value,
                    "problems": [
                        {"code": problem.code.value, "message": problem.message}
                        for problem in track.problems
                    ],
                }
                for identity in ids
                for track in (candidate_rows[identity],)
            ]
            candidate_details.sort(
                key=lambda entry: (
                    _song_order((entry["artist"], entry["title"])),
                    _name_order(entry["relative_path"]),
                    entry["track_id"],
                )
            )
            ambiguous.append(
                {
                    **issue,
                    "candidates": candidate_details,
                    "selected": str(chosen) if chosen else None,
                }
            )
        if selection is not None and (len(ids) < 2 or selection != chosen):
            errors.append(
                f"The selected match for {display[pair][0]} — {display[pair][1]} is no longer eligible."
            )
            stale_choices = True
        if chosen is not None:
            for key in keys:
                tracks[key].add(chosen)
        song_counts[category] += len(keys)
        match_facts.append((pair, ids, chosen, candidate_details))

    for key, plan in plans.items():
        plan["final_songs"] = (
            plan["existing"]["songs"] if plan["action"] == "keep" else len(tracks[key])
        )
        plan["final_children"] = (
            plan["existing"]["children"]
            if plan["action"] == "keep"
            else plan["children"]
        )
    edges = {
        key: [destinations[child] for child in item.includes]
        for key, item in active.items()
    }
    graph = {
        **saved_graph,
        **{destinations[key]: children for key, children in edges.items()},
    }
    try:
        _validate_graph(
            graph, {**{key: row.name for key, row in rows.items()}, **names}
        )
    except PortablePlaylistError as error:
        errors.append(str(error))

    # Bind the retained branches the import depends on and every existing path
    # to a replacement. Unrelated components do not invalidate a review.
    affected = _reachable(graph, (destinations[key] for key in active))
    parents = defaultdict(list)
    for parent, children in saved_graph.items():
        for child in children:
            parents[child].append(parent)
    replacements = [
        destinations[key] for key in active if plans[key]["action"] == "replace"
    ]
    ancestors = _reachable(parents, replacements)
    graph_facts = [
        (
            key,
            rows[key].name,
            graph[key] if key in affected else sorted(set(graph[key]) & ancestors),
        )
        for key in sorted((affected | ancestors) & rows.keys())
    ]
    details = {
        "playlists": list(plans.values()),
        "playlist_counts": playlist_counts,
        "song_counts": song_counts,
        "missing": missing,
        "ambiguous": ambiguous,
        "errors": errors,
        "can_import": bool(active) and not errors,
        "stale_choices": stale_choices,
    }
    document = [
        (key, item.name, item.description, item.includes, list(item.songs.items()))
        for key, item in definitions.items()
    ]
    conflict_facts = [
        (
            key,
            plan["action"],
            plan["destination"],
            plan["existing"]["id"],
            plan["existing"]["name"],
            plan["existing"]["songs"],
            plan["existing"]["children"],
        )
        for key, plan in plans.items()
        if plan["existing"] is not None
    ]
    # Bind all destination names, including new definitions. A conflict's
    # revision covers full saved contents only when those contents are replaced.
    final_names = [
        (key, plan["action"], plan["destination"]) for key, plan in plans.items()
    ]
    payload = (document, final_names, conflict_facts, facts, match_facts, graph_facts)
    token = digest(secret, _json_bytes(payload), "sha256").hex()
    return Review(details, destinations, tracks, edges, token)


def analyze_import(engine, definitions, conflicts, matches, secret) -> dict:
    with Session(engine) as session, session.begin():
        session.connection().exec_driver_sql("BEGIN")
        review = _review(session, definitions, conflicts, matches, secret)
    return {**review.details, "token": review.token}


def execute_import(
    engine, definitions, conflicts, matches, secret, confirmed_token
) -> dict:
    started = monotonic()
    with Session(engine) as session, session.begin():
        session.connection().exec_driver_sql("BEGIN IMMEDIATE")
        review = _review(session, definitions, conflicts, matches, secret)
        if not compare_digest(confirmed_token, review.token):
            raise PortablePlaylistError(
                "The catalog or playlists relevant to this import changed. Reanalyze the file and confirm again.",
                code="playlist_import_stale",
                status=409,
            )
        if not review.details["can_import"]:
            diagnostic = (
                " ".join(review.details["errors"])
                or "There are no playlist changes to import."
            )
            raise PortablePlaylistError(diagnostic)

        identities = review.destinations.copy()
        replacements = []
        for plan in review.details["playlists"]:
            key, action = plan["key"], plan["action"]
            if action == "keep":
                continue
            if action == "replace":
                identity = identities[key]
                session.get(PlaylistRow, identity).description = definitions[
                    key
                ].description
                replacements.append(identity)
            else:
                name = plan["destination"]
                identities[key] = str(uuid4())
                session.add(
                    PlaylistRow(
                        playlist_id=identities[key],
                        name=name,
                        name_key=playlist_name_uniqueness_key(name),
                        description=definitions[key].description,
                        created_at=datetime.now(UTC),
                    )
                )
        session.flush()
        for identity in replacements:
            session.execute(
                delete(PlaylistTrackRow).where(PlaylistTrackRow.playlist_id == identity)
            )
            session.execute(
                delete(PlaylistInclusionRow).where(
                    PlaylistInclusionRow.parent_playlist_id == identity
                )
            )
        new_destinations = {
            review.destinations[key]: identity for key, identity in identities.items()
        }
        tracks = [
            {"playlist_id": identities[key], "track_id": track_id}
            for key, ids in review.tracks.items()
            for track_id in sorted(ids)
        ]
        edges = [
            {
                "parent_playlist_id": identities[key],
                "child_playlist_id": new_destinations[child],
            }
            for key, children in review.edges.items()
            for child in children
        ]
        if tracks:
            session.execute(insert(PlaylistTrackRow), tracks)
        if edges:
            session.execute(insert(PlaylistInclusionRow), edges)

    return {
        "playlist_counts": review.details["playlist_counts"],
        "song_counts": review.details["song_counts"],
        "missing": review.details["missing"],
        "ambiguous": [
            {key: issue[key] for key in ("artist", "title", "playlists")}
            for issue in review.details["ambiguous"]
            if issue["selected"] is None
        ],
        "elapsed_seconds": monotonic() - started,
    }
