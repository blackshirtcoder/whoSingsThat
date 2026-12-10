"""Resolve persistent playlists and orchestrate authoritative Start Game."""

import os
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from math import isfinite
from numbers import Real
from os import PathLike
from pathlib import Path
from stat import S_ISDIR

from sqlalchemy import Engine

from who_sings_that.catalog import MediaStatus, TrackMetadata, extract_track_metadata
from who_sings_that.catalog.media_paths import (
    resolve_music_path,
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

MediaInspector = Callable[[str | PathLike[str], str | PathLike[str]], TrackMetadata]


class InvalidMusicRootError(RuntimeError):
    """Raised when the configured music root cannot be used for resolution."""

    def __init__(self, music_root: Path, reason: str):
        super().__init__(f"configured music root is invalid: {music_root} ({reason})")
        self.music_root = music_root
        self.reason = reason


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
    """Why one persistent member was excluded from the structural deck."""

    CATALOG_DISABLED = "catalog_disabled"
    CATALOG_INELIGIBLE = "catalog_ineligible"
    INVALID_RELATIVE_PATH = "invalid_relative_path"
    FILE_MISSING = "file_missing"
    FILE_UNREADABLE = "file_unreadable"
    INVALID_MEDIA = "invalid_media"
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
    """Resolved domain inputs plus non-playable member diagnostics."""

    resolved_playlists: tuple[ResolvedPlaylist, ...]
    exclusions: tuple[TrackExclusion, ...]


class NoStructurallyEligibleTracksError(EmptyDeckError):
    """Raised when selection resolution cannot prepare a structural deck."""

    def __init__(self, resolution: PlaylistResolution):
        super().__init__("selected playlist contains no structurally eligible tracks")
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


@dataclass(frozen=True, slots=True)
class _PersistentPlaylist:
    playlist_id: str
    name: str
    created_at: datetime
    song_count: int
    tracks: tuple[StoredTrack, ...]


@dataclass(frozen=True, slots=True)
class _CandidateResult:
    track: TrackReference | None
    reason: TrackExclusionReason | None = None
    detail: str = ""


def resolve_selected_playlists(
    database_engine: Engine,
    music_root: str | PathLike[str],
    selected_playlist_ids: Iterable[str],
    *,
    inspect_media: MediaInspector = extract_track_metadata,
) -> PlaylistResolution:
    """Resolve exact persistent selections into structurally valid domain inputs.

    Playlists are returned by playlist ID for deterministic behavior. Each
    unique catalog track is structurally inspected at most once, then the same
    resolution result is reused for every selected playlist membership.
    """

    playlist_ids = _validated_playlist_ids(selected_playlist_ids)
    persistent_playlists = _load_playlists(database_engine, playlist_ids)
    root = _validated_music_root(music_root)

    candidate_tracks: dict[int, StoredTrack] = {}
    membership_ids: dict[int, list[str]] = {}
    for playlist in persistent_playlists:
        for track in playlist.tracks:
            candidate_tracks.setdefault(track.track_id, track)
            membership_ids.setdefault(track.track_id, []).append(playlist.playlist_id)

    candidate_results = {
        track_id: _resolve_candidate(root, track, inspect_media)
        for track_id, track in candidate_tracks.items()
    }

    resolved_playlists = tuple(
        ResolvedPlaylist(
            snapshot=SelectedPlaylistSnapshot(
                playlist_id=playlist.playlist_id,
                playlist_name=playlist.name,
                playlist_created_at=playlist.created_at,
                playlist_song_count=playlist.song_count,
            ),
            tracks=tuple(
                result.track
                for track in playlist.tracks
                if (result := candidate_results[track.track_id]).track is not None
            ),
        )
        for playlist in persistent_playlists
    )
    exclusions = tuple(
        TrackExclusion(
            track_id=track_id,
            playlist_ids=tuple(membership_ids[track_id]),
            reason=result.reason,
            detail=result.detail,
        )
        for track_id, result in candidate_results.items()
        if result.track is None and result.reason is not None
    )
    return PlaylistResolution(resolved_playlists, exclusions)


def select_persistent_playlist(
    game_engine: GameEngine,
    database_engine: Engine,
    music_root: str | PathLike[str],
    requesting_browser_token: str,
    playlist_id: str,
    *,
    inspect_media: MediaInspector = extract_track_metadata,
) -> PlaylistSelectionResult:
    """Resolve, prepare, and atomically replace the authoritative selection."""

    validated_playlist_id = game_engine.validate_playlist_selection_request(
        requesting_browser_token,
        playlist_id,
    )
    resolution = resolve_selected_playlists(
        database_engine,
        music_root,
        (validated_playlist_id,),
        inspect_media=inspect_media,
    )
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

    track = get_track_by_id(database_engine, track_id)
    if track is None:
        return False
    try:
        resolve_readable_music_file(music_root, track.relative_path)
    except (OSError, ValueError):
        return False
    return True


def _validated_music_root(music_root: str | PathLike[str]) -> Path:
    root = Path(music_root)
    if not root.is_absolute():
        raise InvalidMusicRootError(root, "path must be absolute")
    try:
        root_status = root.stat()
        if not S_ISDIR(root_status.st_mode):
            raise InvalidMusicRootError(root, "path is not a directory")
        if not os.access(root, os.R_OK | os.X_OK):
            raise InvalidMusicRootError(root, "directory cannot be accessed")
    except InvalidMusicRootError:
        raise
    except FileNotFoundError as error:
        raise InvalidMusicRootError(root, "path does not exist") from error
    except OSError as error:
        raise InvalidMusicRootError(
            root,
            f"directory cannot be accessed ({type(error).__name__})",
        ) from error
    return root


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
    return tuple(sorted(playlist_ids))


def _load_playlists(
    database_engine: Engine,
    playlist_ids: tuple[str, ...],
) -> tuple[_PersistentPlaylist, ...]:
    playlists: list[_PersistentPlaylist] = []
    for playlist_id in playlist_ids:
        try:
            resolved = resolve_playlist(database_engine, playlist_id)
        except PlaylistNotFoundError as error:
            raise SelectedPlaylistNotFoundError(playlist_id) from error
        except PlaylistGraphIntegrityError as error:
            raise SelectedPlaylistIntegrityError(playlist_id) from error
        playlist = resolved.playlist
        assert playlist is not None
        playlists.append(
            _PersistentPlaylist(
                playlist_id=playlist.playlist_id,
                name=playlist.name,
                created_at=playlist.created_at,
                song_count=resolved.resolved_track_count,
                tracks=resolved.tracks,
            )
        )
    return tuple(playlists)


def _resolve_candidate(
    music_root: Path,
    track: StoredTrack,
    inspect_media: MediaInspector,
) -> _CandidateResult:
    if not track.enabled:
        return _CandidateResult(
            track=None,
            reason=TrackExclusionReason.CATALOG_DISABLED,
            detail="the catalog track is disabled",
        )
    if not track.is_catalog_eligible:
        return _CandidateResult(
            track=None,
            reason=TrackExclusionReason.CATALOG_INELIGIBLE,
            detail=(
                f"enabled={track.enabled}, "
                f"metadata_status={track.metadata_status.value}, "
                f"media_status={track.media_status.value}"
            ),
        )

    try:
        # The MP3 inspector reports missing files and other media diagnostics.
        resolve_music_path(music_root, track.relative_path, strict=False)
        inspected = inspect_media(music_root, track.relative_path)
    except ValueError as error:
        return _CandidateResult(
            track=None,
            reason=TrackExclusionReason.INVALID_RELATIVE_PATH,
            detail=str(error),
        )
    except FileNotFoundError as error:
        return _CandidateResult(
            track=None,
            reason=TrackExclusionReason.FILE_MISSING,
            detail=str(error) or "file was not found",
        )
    except OSError as error:
        return _CandidateResult(
            track=None,
            reason=TrackExclusionReason.FILE_UNREADABLE,
            detail=f"media could not be inspected ({type(error).__name__})",
        )

    if inspected.media_status is MediaStatus.MISSING:
        reason = TrackExclusionReason.FILE_MISSING
    elif inspected.media_status is MediaStatus.UNREADABLE:
        reason = TrackExclusionReason.FILE_UNREADABLE
    elif inspected.media_status is MediaStatus.INVALID:
        reason = TrackExclusionReason.INVALID_MEDIA
    else:
        reason = None

    if reason is not None:
        return _CandidateResult(
            track=None,
            reason=reason,
            detail=_inspection_detail(inspected),
        )

    duration = inspected.duration_seconds
    if (
        isinstance(duration, bool)
        or not isinstance(duration, Real)
        or not isfinite(duration)
        or duration <= 0
    ):
        return _CandidateResult(
            track=None,
            reason=TrackExclusionReason.UNUSABLE_DURATION,
            detail="structural inspection did not provide a positive finite duration",
        )
    if not isinstance(track.artist, str) or not isinstance(track.title, str):
        raise TypeError("catalog-eligible tracks must have artist and title")
    return _CandidateResult(
        TrackReference(
            track.track_id,
            duration,
            artist=track.artist,
            title=track.title,
        )
    )


def _inspection_detail(inspected: TrackMetadata) -> str:
    if inspected.problems:
        return "; ".join(problem.message for problem in inspected.problems)
    return f"current media status is {inspected.media_status.value}"
