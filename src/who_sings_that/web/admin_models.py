"""Request and response contracts for the trusted-LAN administrative API."""

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import AfterValidator, BaseModel, ConfigDict, Field

from who_sings_that.application.maintenance import (
    MaintenanceProgress,
    MaintenanceRejection,
    MaintenanceState,
    MaintenanceType,
)
from who_sings_that.catalog import (
    CatalogProblemCode,
    MediaStatus,
    MetadataSource,
    MetadataStatus,
)
from who_sings_that.catalog.reconciliation import ReconciliationResult
from who_sings_that.database import PlaylistEditState, ResolvedPlaylist


def _validate_utf8(value: str) -> str:
    # A JSON escape can decode to an unpaired surrogate that SQLite cannot store.
    value.encode("utf-8")
    return value


RequestText = Annotated[str, Field(strict=True), AfterValidator(_validate_utf8)]
PlaylistId = Annotated[RequestText, Field(min_length=1)]
TrackId = Annotated[int, Field(strict=True, gt=0, le=2**63 - 1)]
Fingerprint = Annotated[RequestText, Field(min_length=1)]


class MaintenanceAcceptedResponse(BaseModel):
    operation_id: UUID


class MaintenanceStatusResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    state: MaintenanceState
    active: bool
    catalog_mutations_allowed: bool = False
    operation_id: UUID | None
    operation_type: MaintenanceType | None
    last_successful_rebuild_id: UUID | None
    progress: MaintenanceProgress | None
    cancellation_available: bool
    cancellation_pending: bool
    result: ReconciliationResult | None
    failure: str | None


class CompositionRequest(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")

    direct_track_ids: list[TrackId]
    direct_child_playlist_ids: list[PlaylistId]


class CreatePlaylistRequest(CompositionRequest):
    name: RequestText
    description: RequestText | None = None


class SavePlaylistRequest(CompositionRequest):
    name: RequestText
    description: RequestText | None
    expected_fingerprint: Fingerprint


class ResolveDraftRequest(CompositionRequest):
    playlist_id: PlaylistId | None = None


class ConfirmDeletionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    confirmed_fingerprint: Fingerprint


class CatalogProblemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    code: CatalogProblemCode
    message: str


class TrackResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    track_id: int
    created_at: datetime
    artist: str | None
    title: str | None
    duration_seconds: float | None
    relative_path: str
    file_size_bytes: int | None
    metadata_source: MetadataSource
    metadata_status: MetadataStatus
    media_status: MediaStatus
    problems: tuple[CatalogProblemResponse, ...]


class CatalogTrackResponse(TrackResponse):
    release_year: int | None
    sung_language: str | None
    artist_country: str | None


class CatalogResponse(BaseModel):
    tracks: tuple[CatalogTrackResponse, ...]
    direct_playlist_counts: dict[str, int]


class TrackPlaylistMembershipResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    playlist_id: str
    name: str
    is_direct: bool
    is_inherited: bool


class SongDetailsResponse(BaseModel):
    track: CatalogTrackResponse
    fingerprint: str | None
    diagnostics: tuple[str, ...]
    playlists: tuple[TrackPlaylistMembershipResponse, ...]


class PlaylistMetadata(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    playlist_id: str
    name: str
    description: str | None
    created_at: datetime


class PlaylistListingEntry(BaseModel):
    playlist: PlaylistMetadata
    direct_track_count: int
    direct_child_playlist_count: int
    resolved_track_count: int | None
    integrity_status: Literal["ok", "playlist_integrity_error"]


class PlaylistListingResponse(BaseModel):
    playlists: tuple[PlaylistListingEntry, ...]


class EditStateResponse(BaseModel):
    playlist: PlaylistMetadata
    direct_track_ids: tuple[int, ...]
    direct_child_playlist_ids: tuple[str, ...]
    fingerprint: str

    @classmethod
    def from_state(cls, state: PlaylistEditState) -> EditStateResponse:
        return cls(
            playlist=PlaylistMetadata.model_validate(state.playlist),
            direct_track_ids=state.direct_track_ids,
            direct_child_playlist_ids=state.direct_child_playlist_ids,
            fingerprint=state.fingerprint,
        )


class ChildPlaylistResponse(BaseModel):
    playlist: PlaylistMetadata
    direct_track_count: int


class ResolvedTrackResponse(BaseModel):
    track: CatalogTrackResponse
    is_direct: bool
    inherited_from_child_ids: tuple[str, ...]


class ResolutionResponse(BaseModel):
    playlist: PlaylistMetadata | None
    direct_track_count: int
    direct_child_playlist_count: int
    resolved_track_count: int
    direct_children: tuple[ChildPlaylistResponse, ...]
    tracks: tuple[ResolvedTrackResponse, ...]

    @classmethod
    def from_resolution(cls, resolved: ResolvedPlaylist) -> ResolutionResponse:
        return cls(
            playlist=(
                PlaylistMetadata.model_validate(resolved.playlist)
                if resolved.playlist is not None else None
            ),
            direct_track_count=resolved.direct_track_count,
            direct_child_playlist_count=resolved.direct_child_playlist_count,
            resolved_track_count=resolved.resolved_track_count,
            direct_children=tuple(
                ChildPlaylistResponse(
                    playlist=PlaylistMetadata.model_validate(child),
                    direct_track_count=child.song_count,
                )
                for child in resolved.direct_children
            ),
            tracks=tuple(
                ResolvedTrackResponse(
                    track=CatalogTrackResponse.model_validate(track),
                    is_direct=provenance.is_direct,
                    inherited_from_child_ids=provenance.inherited_from_child_ids,
                )
                for track, provenance in zip(resolved.tracks, resolved.provenance, strict=True)
            ),
        )


class AffectedPlaylistResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    playlist_id: str
    name: str
    directly_references_target: bool
    before_track_count: int
    after_track_count: int
    lost_track_count: int


class DeletionImpactResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    playlist_id: str
    name: str
    resolved_track_count: int
    affected_playlists: tuple[AffectedPlaylistResponse, ...]
    fingerprint: str


class DeletionResponse(BaseModel):
    playlist_id: str
    deleted: Literal[True] = True


class RequestIssue(BaseModel):
    location: tuple[str | int, ...]
    type: str


class ErrorDetail(BaseModel):
    code: (
        Literal[
            "invalid_request",
            "invalid_playlist_name",
            "duplicate_playlist_name",
            "track_not_found",
            "catalog_problem_not_found",
            "catalog_mutation_ineligible",
            "catalog_confirmation_stale",
            "stale_metadata",
            "catalog_resolution_stale",
            "media_unavailable",
            "unsupported_media_type",
            "playlist_reference_not_found",
            "playlist_not_found",
            "playlist_cycle",
            "playlist_integrity_error",
            "playlist_edit_conflict",
            "playlist_save_destination_not_found",
            "playlist_deletion_conflict",
            "playlist_deletion_destination_not_found",
            "invalid_portable_playlists",
            "playlist_export_too_large",
            "playlist_import_stale",
            "unsaved_playlist_changes",
            "playback_scoring_conflict",
            "invalid_playback_scoring",
            "archived_game_not_found",
            "internal_error",
        ]
        | MaintenanceRejection
    )
    message: str
    issues: tuple[RequestIssue, ...] | None = None
    field_errors: dict[str, str] | None = None
    playlist_id: str | None = None
    track_ids: tuple[int, ...] | None = None
    cycle: tuple[str, ...] | None = None
    current_edit_state: EditStateResponse | None = None
    current_impact: DeletionImpactResponse | None = None


class ErrorResponse(BaseModel):
    detail: ErrorDetail
