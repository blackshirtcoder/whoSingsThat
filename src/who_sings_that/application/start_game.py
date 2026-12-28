"""Resolve persistent playlists and orchestrate authoritative Start Game."""

from collections.abc import Iterable
from dataclasses import dataclass
from enum import Enum
from math import isfinite
from numbers import Real
from os import PathLike

from sqlalchemy import Engine
from sqlalchemy.exc import SQLAlchemyError

from who_sings_that.catalog.media_paths import (
    catalog_relative_path,
    resolve_readable_music_file,
)
from who_sings_that.database import (
    PlaylistGraphIntegrityError,
    PlaylistNotFoundError,
    StoredTrack,
    get_track_by_id,
    resolve_playlist,
)
from who_sings_that.domain import (
    EligibilityWarning,
    EmptyDeckError,
    GameEngine,
    GameSession,
    ResolvedPlaylist,
    SelectedPlaylistSnapshot,
    TrackReference,
)
from who_sings_that.domain.engine import TrackAvailabilityError


class InvalidSelectedPlaylistIdsError(ValueError):
    """Raised when selection does not identify exactly one playlist."""


class SelectedPlaylistNotFoundError(LookupError):
    """Raised when an exact selected persistent playlist no longer exists."""

    def __init__(self, playlist_id: str):
        super().__init__(f"selected playlist does not exist: {playlist_id}")
        self.playlist_id = playlist_id


class SelectedPlaylistIntegrityError(RuntimeError):
    """Raised when a selected root depends on corrupt stored membership."""

    def __init__(self, playlist_id: str):
        super().__init__("The selected playlist is unavailable because of a playlist integrity problem.")
        self.playlist_id = playlist_id


class TrackExclusionReason(Enum):
    """Why stored catalog facts excluded one playlist member."""

    CATALOG_INELIGIBLE = "catalog_ineligible"
    INVALID_RELATIVE_PATH = "invalid_relative_path"
    UNUSABLE_DURATION = "unusable_duration"


@dataclass(frozen=True, slots=True)
class TrackExclusion:
    """Internal diagnostic for one unique candidate excluded at resolution."""

    track_id: int
    playlist_ids: tuple[str, ...]
    reason: TrackExclusionReason
    detail: str


@dataclass(frozen=True, slots=True)
class PlaylistResolution:
    """Resolved domain inputs and diagnostics for excluded catalog records."""

    resolved_playlists: tuple[ResolvedPlaylist, ...]
    exclusions: tuple[TrackExclusion, ...]


class NoStructurallyEligibleTracksError(EmptyDeckError):
    """Raised when no stored member qualifies for the deck."""

    def __init__(self, resolution: PlaylistResolution):
        super().__init__("selected playlist contains no eligible catalog tracks")
        self.resolution = resolution


@dataclass(frozen=True, slots=True)
class StartGameResult:
    """The authoritative game after locking its prepared deck."""

    game: GameSession


@dataclass(frozen=True, slots=True)
class PlaylistSelectionResult:
    """An applied persistent selection plus safe eligibility information."""

    game: GameSession
    resolution: PlaylistResolution
    warning: EligibilityWarning | None


def resolve_selected_playlists(
    database_engine: Engine,
    selected_playlist_ids: Iterable[str],
) -> PlaylistResolution:
    """Build the lobby snapshot from one root's unique stored membership."""
    (playlist_id,) = _validated_playlist_ids(selected_playlist_ids)
    try:
        resolved = resolve_playlist(database_engine, playlist_id)
    except PlaylistNotFoundError as error:
        raise SelectedPlaylistNotFoundError(playlist_id) from error
    except PlaylistGraphIntegrityError as error:
        raise SelectedPlaylistIntegrityError(playlist_id) from error

    playlist = resolved.playlist
    assert playlist is not None
    snapshot = SelectedPlaylistSnapshot(
        playlist_id=playlist.playlist_id,
        playlist_name=playlist.name,
        playlist_created_at=playlist.created_at,
        playlist_song_count=resolved.resolved_track_count,
    )
    tracks = []
    exclusions = []
    for track in resolved.tracks:
        candidate = _resolve_candidate(playlist_id, track)
        if isinstance(candidate, TrackExclusion):
            exclusions.append(candidate)
        else:
            tracks.append(candidate)
    return PlaylistResolution((ResolvedPlaylist(snapshot, tuple(tracks)),), tuple(exclusions))


def select_persistent_playlist(
    game_engine: GameEngine,
    database_engine: Engine,
    requesting_browser_token: str,
    playlist_id: str,
) -> PlaylistSelectionResult:
    """Resolve, prepare, and atomically replace the authoritative selection."""

    validated_playlist_id = game_engine.validate_playlist_selection_request(
        requesting_browser_token,
        playlist_id,
    )
    resolution = resolve_selected_playlists(database_engine, (validated_playlist_id,))
    try:
        mutation = game_engine.select_playlist(
            requesting_browser_token,
            resolution.resolved_playlists[0],
        )
    except EmptyDeckError as error:
        raise NoStructurallyEligibleTracksError(resolution) from error
    return PlaylistSelectionResult(mutation.game, resolution, mutation.warning)


def start_prepared_game(
    game_engine: GameEngine,
    requesting_browser_token: str,
) -> StartGameResult:
    """Start the game with the exact deck prepared during playlist selection."""

    return StartGameResult(game_engine.start_game(requesting_browser_token))


def is_track_available(
    database_engine: Engine,
    music_root: str | PathLike[str],
    track_id: int,
) -> bool:
    """Check current filesystem availability of a track in the locked deck."""

    try:
        track = get_track_by_id(database_engine, track_id)
    except SQLAlchemyError as error:
        raise TrackAvailabilityError("Could not read song availability.") from error
    if track is None:
        return False
    try:
        resolve_readable_music_file(music_root, track.relative_path)
    except (OSError, ValueError):
        return False
    return True


def _validated_playlist_ids(selected_playlist_ids: Iterable[str]) -> tuple[str, ...]:
    try:
        playlist_ids = tuple(selected_playlist_ids)
    except TypeError as error:
        raise InvalidSelectedPlaylistIdsError(
            "selected_playlist_ids must be iterable"
        ) from error

    for playlist_id in playlist_ids:
        if not isinstance(playlist_id, str) or not playlist_id.strip():
            raise InvalidSelectedPlaylistIdsError(
                "selected playlist IDs must be non-empty strings"
            )
    if len(playlist_ids) != len(set(playlist_ids)):
        raise InvalidSelectedPlaylistIdsError(
            "selected playlist IDs must not contain duplicates"
        )
    if len(playlist_ids) != 1:
        raise InvalidSelectedPlaylistIdsError(
            "exactly one playlist ID is required"
        )
    return playlist_ids


def _resolve_candidate(playlist_id: str, track: StoredTrack) -> TrackReference | TrackExclusion:
    if not track.is_catalog_eligible:
        return TrackExclusion(
            track.track_id, (playlist_id,), TrackExclusionReason.CATALOG_INELIGIBLE,
            f"metadata_status={track.metadata_status.value}, media_status={track.media_status.value}",
        )

    try:
        catalog_relative_path(track.relative_path)
    except ValueError as error:
        return TrackExclusion(
            track.track_id, (playlist_id,), TrackExclusionReason.INVALID_RELATIVE_PATH, str(error),
        )

    duration = track.duration_seconds
    if (
        isinstance(duration, bool)
        or not isinstance(duration, Real)
        or not isfinite(duration)
        or duration <= 0
    ):
        return TrackExclusion(
            track.track_id, (playlist_id,), TrackExclusionReason.UNUSABLE_DURATION,
            "stored duration must be positive and finite",
        )
    return TrackReference(
        track.track_id, duration, artist=track.artist, title=track.title,
        release_year=track.release_year,
    )
