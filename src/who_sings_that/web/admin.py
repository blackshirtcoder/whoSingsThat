"""Administrative HTTP routes. Persistence work runs in FastAPI's worker pool."""

import logging
from collections.abc import Awaitable, Callable
from functools import partial
from mimetypes import guess_file_type
from secrets import token_bytes
from typing import Annotated, Literal
from urllib.parse import quote
from uuid import UUID

from anyio import to_thread
from fastapi import APIRouter, Body, Path, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.routing import APIRoute
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from starlette.datastructures import UploadFile
from starlette.exceptions import HTTPException
from starlette.formparsers import MultiPartException, MultiPartParser

from who_sings_that.application.catalog_mutations import (
    MutationError,
    MutationResult,
    execute_mutation,
    prepare_mutation,
)
from who_sings_that.application.maintenance import (
    MaintenanceOperationController,
    MaintenanceRejection,
    MaintenanceRequestError,
)
from who_sings_that.catalog.fingerprint import format_recording_fingerprint
from who_sings_that.catalog.media_paths import resolve_readable_music_file
from who_sings_that.catalog.problem_resolution import preview_paths
from who_sings_that.catalog.rebuild_state import (
    RebuildConfirmation,
    read_rebuild_confirmation,
)
from who_sings_that.database import (
    DuplicatePlaylistNameError,
    InvalidPlaylistNameError,
    PlaylistCycleError,
    PlaylistDeletionConflictError,
    PlaylistEditConflictError,
    PlaylistGraphIntegrityError,
    PlaylistNotFoundError,
    PlaylistReferenceNotFoundError,
    PlaylistSaveDestinationNotFoundError,
    TrackNotFoundError,
    create_playlist_with_composition,
    delete_playlist_if_confirmed,
    get_playlist_edit_state,
    get_track_by_id,
    list_playlist_composition_summaries,
    preview_playlist_deletion,
    resolve_playlist,
    resolve_playlist_draft,
    save_playlist_composition,
)
from who_sings_that.database.catalog import read_stored_track, read_stored_tracks
from who_sings_that.database.catalog_problems import (
    find_problems_by_track,
    get_maintenance_state,
    get_problem,
    list_problems,
)
from who_sings_that.database.history_administration import (
    ArchivedGameDetails,
    ArchivedGameSummary,
    ArchivedRound,
    list_archived_game_summaries,
    list_archived_rounds,
    read_archived_game_details,
)
from who_sings_that.database.models import PlaylistTrackRow
from who_sings_that.database.playback_scoring import (
    PlaybackScoringConflictError,
    PlaybackScoringState,
    read_playback_scoring,
    save_playback_scoring,
)
from who_sings_that.database.playlist_composition import read_track_playlist_memberships
from who_sings_that.database.portable_playlists import (
    MAX_DOCUMENT_BYTES,
    ConflictChoice,
    PortablePlaylistError,
    analyze_import,
    execute_import,
    export_playlists,
    parse_document,
)

from .admin_catalog_problems import (
    CatalogProblemDetails,
    CatalogProblemsResponse,
    problem_details,
    problem_summary,
)
from .admin_metadata import (
    BulkMetadataEdit,
    MetadataEdit,
    MetadataTarget,
    metadata_codes,
    save_metadata,
)
from .admin_models import (
    CatalogResponse,
    CatalogTrackResponse,
    ConfirmDeletionRequest,
    CreatePlaylistRequest,
    DeletionImpactResponse,
    DeletionResponse,
    EditStateResponse,
    ErrorDetail,
    ErrorResponse,
    MaintenanceAcceptedResponse,
    MaintenanceStatusResponse,
    PlaylistId,
    PlaylistListingEntry,
    PlaylistListingResponse,
    PlaylistMetadata,
    RequestIssue,
    ResolutionResponse,
    ResolveDraftRequest,
    SavePlaylistRequest,
    SongDetailsResponse,
    TrackPlaylistMembershipResponse,
)
from .admin_mutations import ExecuteMutation, MutationConfirmation, Selection

LOGGER = logging.getLogger(__name__)
_NO_STORE = {"Cache-Control": "no-store"}


def _error_response(status: int, detail: ErrorDetail) -> JSONResponse:
    payload = ErrorResponse(detail=detail).model_dump(mode="json", exclude_unset=True)
    return JSONResponse(payload, status_code=status, headers=_NO_STORE)


def _domain_error(error: Exception) -> tuple[int, ErrorDetail] | None:
    match error:
        case PlaybackScoringConflictError():
            return 409, ErrorDetail(code="playback_scoring_conflict", message=str(error))
        case PortablePlaylistError():
            return error.status, ErrorDetail(code=error.code, message=str(error))
        case MutationError():
            return 409, ErrorDetail(code=error.code, message=str(error))
        case MaintenanceRequestError():
            status = {
                MaintenanceRejection.ACTIVE: 409,
                MaintenanceRejection.STALE_REBUILD: 409,
                MaintenanceRejection.PLAYLIST_WRITE_ACTIVE: 409,
                MaintenanceRejection.MUTATION_ACTIVE: 409,
                MaintenanceRejection.PLAYLIST_IMPORT_ACTIVE: 409,
                MaintenanceRejection.GAME_EXISTS: 409,
                MaintenanceRejection.SHUTTING_DOWN: 503,
                MaintenanceRejection.START_FAILED: 503,
                MaintenanceRejection.NOT_FOUND: 404,
                MaintenanceRejection.NOT_CANCELABLE: 409,
            }[error.code]
            return status, ErrorDetail(code=error.code, message=str(error))
        case InvalidPlaylistNameError():
            return 422, ErrorDetail(code="invalid_playlist_name", message=str(error))
        case DuplicatePlaylistNameError():
            return 409, ErrorDetail(code="duplicate_playlist_name", message=str(error))
        case TrackNotFoundError():
            return 422, ErrorDetail(
                code="track_not_found", message=str(error), track_ids=error.track_ids,
            )
        case PlaylistReferenceNotFoundError():
            return 422, ErrorDetail(
                code="playlist_reference_not_found",
                message="An included playlist does not exist.",
                playlist_id=error.playlist_id,
            )
        case PlaylistSaveDestinationNotFoundError():
            return 404, ErrorDetail(
                code="playlist_save_destination_not_found",
                message="The playlist being edited no longer exists. The draft can be saved as a new playlist.",
                playlist_id=error.playlist_id,
            )
        case PlaylistNotFoundError():
            return 404, ErrorDetail(
                code="playlist_not_found",
                message="The requested playlist does not exist.",
                playlist_id=error.playlist_id,
            )
        case PlaylistCycleError():
            return 422, ErrorDetail(
                code="playlist_cycle",
                message="The proposed composition would create a playlist inclusion cycle.",
                cycle=error.cycle,
            )
        case PlaylistGraphIntegrityError():
            return 409, ErrorDetail(
                code="playlist_integrity_error",
                message="Stored playlist membership has an integrity problem.",
                playlist_id=error.playlist_id,
            )
        case PlaylistEditConflictError():
            return 409, ErrorDetail(
                code="playlist_edit_conflict",
                message="The saved playlist changed. Review the current state before overwriting it.",
                current_edit_state=EditStateResponse.from_state(error.current_state),
            )
        case PlaylistDeletionConflictError():
            return 409, ErrorDetail(
                code="playlist_deletion_conflict",
                message="The deletion impact changed. Review and confirm the current impact.",
                current_impact=DeletionImpactResponse.model_validate(error.current_impact),
            )
    return None


class AdminRoute(APIRoute):
    def get_route_handler(self) -> Callable[[Request], Awaitable[Response]]:
        handler = super().get_route_handler()

        async def handle(request: Request) -> Response:
            try:
                response = await handler(request)
            except RequestValidationError as error:
                return _error_response(422, ErrorDetail(
                    code="invalid_request",
                    message="The request contains missing or invalid fields.",
                    issues=tuple(
                        RequestIssue(location=issue["loc"], type=issue["type"])
                        for issue in error.errors()
                    ),
                ))
            except HTTPException as error:
                if error.status_code == 400:
                    return _error_response(400, ErrorDetail(
                        code="invalid_request", message="The request body could not be decoded.",
                    ))
                raise
            except Exception as error:
                if (problem := _domain_error(error)) is not None:
                    return _error_response(*problem)
                LOGGER.exception("Unexpected error in administrative route %s", self.name)
                return _error_response(500, ErrorDetail(
                    code="internal_error", message="The administrative operation failed.",
                ))
            response.headers.update(_NO_STORE)
            return response

        return handle


router = APIRouter(
    prefix="/api/admin",
    tags=["Administration"],
    route_class=AdminRoute,
    responses={
        400: {"model": ErrorResponse, "description": "Request body could not be decoded"},
        422: {"model": ErrorResponse, "description": "Invalid request or proposed composition"},
        500: {"model": ErrorResponse, "description": "Unexpected administrative failure"},
    },
)
_NOT_FOUND = {404: {"model": ErrorResponse, "description": "Playlist does not exist"}}
_CONFLICT = {409: {"model": ErrorResponse, "description": "State, name, or integrity conflict"}}
_GAME_NOT_FOUND = {404: {"model": ErrorResponse, "description": "Archived game does not exist"}}


class ArchivedGameListing(BaseModel):
    games: tuple[ArchivedGameSummary, ...]


class ArchivedRoundListing(BaseModel):
    rounds: tuple[ArchivedRound, ...]


@router.get("/game-history")
def archived_games(request: Request) -> ArchivedGameListing:
    return ArchivedGameListing(games=list_archived_game_summaries(request.app.state.database_engine))


@router.get("/game-history/{game_id}", response_model=ArchivedGameDetails, responses=_GAME_NOT_FOUND)
def archived_game(request: Request, game_id: UUID) -> ArchivedGameDetails | Response:
    result = read_archived_game_details(request.app.state.database_engine, game_id)
    if result is None:
        return _archived_game_not_found()
    return result


@router.get(
    "/game-history/{game_id}/rounds", response_model=ArchivedRoundListing, responses=_GAME_NOT_FOUND,
)
def archived_rounds(request: Request, game_id: UUID) -> ArchivedRoundListing | Response:
    result = list_archived_rounds(request.app.state.database_engine, game_id)
    if result is None:
        return _archived_game_not_found()
    return ArchivedRoundListing(rounds=result)


def _archived_game_not_found() -> Response:
    return _error_response(404, ErrorDetail(
        code="archived_game_not_found", message="The archived game does not exist.",
    ))


class PlaybackScoringValues(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")

    playback_offset_seconds: str
    playback_duration_seconds: str
    speed_bonus_plateau_percent: str
    artist_base_score: str
    title_base_score: str
    both_base_score: str
    neither_base_score: str
    maximum_score_multiplier: str


class PlaybackScoringSave(BaseModel):
    fingerprint: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    values: PlaybackScoringValues


@router.get("/playback-scoring")
def playback_scoring(request: Request) -> PlaybackScoringState:
    return read_playback_scoring(request.app.state.database_engine)


@router.put("/playback-scoring", responses=_CONFLICT)
def update_playback_scoring(request: Request, body: PlaybackScoringSave) -> Response:
    errors = save_playback_scoring(
        request.app.state.database_engine, body.fingerprint, body.values.model_dump()
    )
    if errors:
        return _error_response(422, ErrorDetail(
            code="invalid_playback_scoring",
            message="Correct the highlighted settings and try again.",
            field_errors=errors,
        ))
    return JSONResponse({"saved": True})


@router.post(
    "/maintenance/reconcile",
    status_code=202,
    responses={
        **_CONFLICT,
        503: {"model": ErrorResponse, "description": "Maintenance is unavailable"},
    },
)
async def start_reconciliation(request: Request) -> MaintenanceAcceptedResponse:
    """Reserve maintenance on the application's gameplay event loop."""
    controller: MaintenanceOperationController = (
        request.app.state.maintenance_controller
    )
    return MaintenanceAcceptedResponse(operation_id=controller.start_reconciliation())


@router.get("/maintenance/rebuild-confirmation")
def rebuild_confirmation(request: Request) -> RebuildConfirmation:
    return read_rebuild_confirmation(request.app.state.database_engine)


@router.post("/maintenance/rebuild", status_code=202, responses=_CONFLICT)
async def start_rebuild(
    request: Request, body: ConfirmDeletionRequest
) -> MaintenanceAcceptedResponse:
    controller = request.app.state.maintenance_controller
    operation_id = await controller.start_rebuild(body.confirmed_fingerprint)
    return MaintenanceAcceptedResponse(operation_id=operation_id)


@router.get("/maintenance")
async def maintenance_status(request: Request) -> MaintenanceStatusResponse:
    """Read the current or most recently completed operation."""
    controller: MaintenanceOperationController = (
        request.app.state.maintenance_controller
    )
    return _maintenance_status(controller, controller.status())


@router.post(
    "/maintenance/{operation_id}/cancel",
    responses={
        **_CONFLICT,
        404: {"model": ErrorResponse, "description": "Operation is no longer current"},
    },
)
async def cancel_maintenance(
    request: Request, operation_id: UUID
) -> MaintenanceStatusResponse:
    """Request cooperative cancellation for the specified operation."""
    controller: MaintenanceOperationController = (
        request.app.state.maintenance_controller
    )
    return _maintenance_status(controller, controller.cancel(operation_id))


def _maintenance_status(controller, snapshot) -> MaintenanceStatusResponse:
    response = MaintenanceStatusResponse.model_validate(snapshot)
    response.catalog_mutations_allowed = controller.catalog_mutations_allowed
    return response


@router.get("/catalog-problems")
def catalog_problems(request: Request) -> CatalogProblemsResponse:
    """Read the current problems and completion timestamp from one snapshot."""
    with Session(request.app.state.database_engine) as session, session.begin():
        session.connection().exec_driver_sql("BEGIN")
        problems = list_problems(session)
        timestamp = get_maintenance_state(session).last_successful_reconciliation_at
    return CatalogProblemsResponse(
        last_successful_reconciliation_at=timestamp,
        total=len(problems),
        problems=tuple(map(problem_summary, problems)),
    )


@router.get(
    "/catalog-problems/{problem_id}",
    response_model=CatalogProblemDetails,
    responses={
        404: {"model": ErrorResponse, "description": "Problem no longer exists"}
    },
)
def catalog_problem(
    request: Request, problem_id: Annotated[int, Path(gt=0, le=2**63 - 1)]
) -> CatalogProblemDetails | JSONResponse:
    """Read the last committed facts for one problem identity."""
    with Session(request.app.state.database_engine) as session:
        problem = get_problem(session, problem_id)
    if problem is None:
        return _error_response(
            404,
            ErrorDetail(
                code="catalog_problem_not_found",
                message="This catalog problem is no longer in the current results.",
            ),
        )
    return problem_details(problem)


@router.post("/catalog-mutations/confirmation", responses=_CONFLICT)
def catalog_mutation_confirmation(
    request: Request, selection: Annotated[Selection, Body()],
) -> MutationConfirmation:
    confirmation = prepare_mutation(request.app.state.database_engine, selection.mutation())
    return MutationConfirmation.from_confirmation(confirmation)


@router.post("/catalog-mutations", responses=_CONFLICT)
async def catalog_mutation(request: Request, body: ExecuteMutation) -> MutationResult:
    controller = request.app.state.maintenance_controller
    return await controller.run_catalog_mutation(partial(
        execute_mutation,
        request.app.state.database_engine,
        request.app.state.settings.music_root,
        body.selection.mutation(),
        body.token,
        delete_original=body.delete_original,
        candidate_path=body.candidate_path,
        retained_id=body.retained_id,
    ))


@router.get("/catalog/metadata-options")
def catalog_metadata_options() -> dict[str, dict[str, str]]:
    return metadata_codes()


@router.patch("/catalog/{track_id}/metadata", response_model=MetadataEdit, responses=_CONFLICT)
async def edit_metadata(
    request: Request, track_id: Annotated[int, Path(gt=0, le=2**63 - 1)], body: MetadataEdit
) -> MetadataEdit | JSONResponse:
    target = MetadataTarget(track_id=track_id, previous=body.previous)
    return await _save_metadata(request, body, [target])


@router.patch("/catalog/metadata", response_model=dict[str, int], responses=_CONFLICT)
async def edit_bulk_metadata(request: Request, body: BulkMetadataEdit) -> dict[str, int] | JSONResponse:
    return await _save_metadata(request, body, body.targets)


async def _save_metadata(request: Request, body: MetadataEdit | BulkMetadataEdit,
                         targets: list[MetadataTarget]):
    saved = await request.app.state.maintenance_controller.run_catalog_mutation(
        partial(save_metadata, request.app.state.database_engine, body, targets)
    )
    if not saved:
        return _error_response(409, ErrorDetail(
            code="stale_metadata", message="A recording changed. No edits saved. Refresh the table before editing."
        ))
    return {"count": len(targets)} if isinstance(body, BulkMetadataEdit) else body


@router.get("/catalog")
def catalog(request: Request) -> CatalogResponse:
    """Read stored catalog facts and direct membership counts in one snapshot."""
    with Session(request.app.state.database_engine) as session, session.begin():
        session.connection().exec_driver_sql("BEGIN")
        tracks = read_stored_tracks(session)
        counts = session.execute(
            select(PlaylistTrackRow.track_id, func.count()).group_by(PlaylistTrackRow.track_id)
        )
        return CatalogResponse(
            tracks=tuple(CatalogTrackResponse.model_validate(track) for track in tracks),
            direct_playlist_counts={str(track_id): count for track_id, count in counts},
        )


@router.get(
    "/catalog/{track_id}/details",
    response_model=SongDetailsResponse,
    responses={404: {"model": ErrorResponse, "description": "Track does not exist"}},
)
def song_details(
    request: Request, track_id: Annotated[int, Path(gt=0, le=2**63 - 1)]
) -> SongDetailsResponse | JSONResponse:
    """Read stored recording facts, diagnostics, and playlist membership together."""
    with Session(request.app.state.database_engine) as session, session.begin():
        session.connection().exec_driver_sql("BEGIN")
        track = read_stored_track(session, track_id)
        if track is None:
            return _track_not_found()
        diagnostics = dict.fromkeys(
            [
                *(problem.message for problem in track.problems),
                *(
                    problem.diagnostic_message
                    for problem in find_problems_by_track(session, track_id)
                ),
            ]
        )
        return SongDetailsResponse(
            track=CatalogTrackResponse.model_validate(track),
            fingerprint=format_recording_fingerprint(track.fingerprint)
            if track.fingerprint
            else None,
            diagnostics=tuple(diagnostics),
            playlists=tuple(
                TrackPlaylistMembershipResponse.model_validate(membership)
                for membership in read_track_playlist_memberships(session, track_id)
            ),
        )


def _track_not_found() -> JSONResponse:
    return _error_response(
        404,
        ErrorDetail(
            code="track_not_found",
            message="The requested catalog record no longer exists.",
        ),
    )


@router.api_route("/catalog/{track_id}/media", methods=["GET", "HEAD"], include_in_schema=False)
def catalog_media(request: Request, track_id: Annotated[int, Path(gt=0, le=2**63 - 1)]) -> Response:
    """Deliver preview media using current file availability and the catalog identity."""
    track = get_track_by_id(request.app.state.database_engine, track_id)
    if track is None:
        return _track_not_found()
    return _preview_media(request, track.relative_path)


@router.api_route("/catalog-problems/{problem_id}/media", methods=["GET", "HEAD"], include_in_schema=False)
def problem_media(
    request: Request,
    problem_id: Annotated[int, Path(gt=0, le=2**63 - 1)],
    path: Annotated[str, Query(min_length=1)],
) -> Response:
    with Session(request.app.state.database_engine) as session:
        problem = get_problem(session, problem_id)
    if problem is None or path not in preview_paths(problem):
        return _error_response(404, ErrorDetail(
            code="media_unavailable", message="The requested audio file is unavailable.",
        ))
    return _preview_media(request, path)


def _preview_media(request: Request, relative_path: str) -> Response:
    try:
        path, stat_result = resolve_readable_music_file(
            request.app.state.settings.music_root, relative_path,
        )
    except (OSError, ValueError):
        return _error_response(404, ErrorDetail(
            code="media_unavailable", message="The audio file is missing or inaccessible.",
        ))
    media_type, _ = guess_file_type(relative_path)
    if not media_type or not media_type.startswith("audio/"):
        return _error_response(415, ErrorDetail(
            code="unsupported_media_type", message="The file has an unsupported audio type.",
        ))
    return FileResponse(
        path, media_type=media_type, stat_result=stat_result,
        headers={"X-Content-Type-Options": "nosniff"},
    )


_PLAYLIST_IMPORT_SECRET = token_bytes(32)
_MAX_IMPORT_OPTIONS = 8 * 1024 * 1024
_UNSAVED_PLAYLIST_MESSAGE = (
    "You have unsaved playlist changes. Please save or discard those changes before performing this operation."
)


class PlaylistExportSelection(BaseModel):
    playlist_ids: Annotated[list[PlaylistId], Field(min_length=1)]


def _playlist_export_response(request: Request, ids: list[str] | None) -> Response:
    result = export_playlists(request.app.state.database_engine, ids)
    fallback = result.filename.encode("ascii", errors="replace").decode().replace("?", "_")
    return Response(result.content, media_type="application/json; charset=utf-8", headers={
        "Content-Disposition": f"attachment; filename=\"{fallback}\"; filename*=UTF-8''{quote(result.filename)}",
        "X-WST-Collapsed-Memberships": str(result.collapsed),
        "X-WST-Unidentifiable-Memberships": str(result.unidentifiable),
    })


@router.get("/playlists/export-all")
def export_all_playlists(request: Request) -> Response:
    return _playlist_export_response(request, None)


@router.post("/playlists/export-selected")
def export_selected_playlists(request: Request, body: PlaylistExportSelection) -> Response:
    return _playlist_export_response(request, body.playlist_ids)


class ImportConflictOption(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    action: Literal["keep", "replace", "rename"]
    name: str = ""
    existing_id: PlaylistId


class PlaylistImportOptions(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    conflicts: dict[str, ImportConflictOption] = Field(default_factory=dict)
    matches: dict[str, Annotated[int, Field(gt=0, le=2**63 - 1)]] = Field(default_factory=dict)
    token: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")] | None = None
    unsaved_changes: bool


async def _read_import_upload(request: Request) -> tuple[bytes, PlaylistImportOptions]:
    content_type = request.headers.get("Content-Type", "").partition(";")[0].strip().lower()
    if content_type != "multipart/form-data":
        raise PortablePlaylistError("Supply the portable playlist file in a multipart upload.")

    async def limited_stream():
        size = 0
        async for chunk in request.stream():
            size += len(chunk)
            if size > MAX_DOCUMENT_BYTES + _MAX_IMPORT_OPTIONS + 64 * 1024:
                raise MultiPartException("The playlist import upload exceeds the request size limit.")
            yield chunk

    try:
        form = await MultiPartParser(
            request.headers, limited_stream(), max_files=1, max_fields=1,
            max_part_size=_MAX_IMPORT_OPTIONS,
        ).parse()
    except MultiPartException as error:
        raise PortablePlaylistError(error.message) from error
    try:
        upload, raw_options = form.get("file"), form.get("options")
        if not isinstance(upload, UploadFile) or not isinstance(raw_options, str):
            raise PortablePlaylistError("Supply a portable playlist file and import options.")
        try:
            options = PlaylistImportOptions.model_validate_json(raw_options)
        except ValidationError as error:
            raise PortablePlaylistError("The playlist import options are invalid.") from error
        # Drafts live in the browser; the initiating session reports its current state.
        if options.unsaved_changes:
            raise PortablePlaylistError(_UNSAVED_PLAYLIST_MESSAGE, code="unsaved_playlist_changes", status=409)
        return await upload.read(MAX_DOCUMENT_BYTES + 1), options
    finally:
        await form.close()


def _prepare_playlist_import(raw, options):
    return (
        parse_document(raw),
        {key: ConflictChoice(**value.model_dump()) for key, value in options.conflicts.items()},
        options.matches,
        _PLAYLIST_IMPORT_SECRET,
    )


@router.post("/playlists/import-review")
async def review_playlist_import(request: Request) -> dict:
    raw, options = await _read_import_upload(request)
    request.app.state.maintenance_controller.require_playlist_import_available()
    return await to_thread.run_sync(lambda: analyze_import(
        request.app.state.database_engine, *_prepare_playlist_import(raw, options)
    ))


@router.post("/playlists/import")
async def import_playlists(request: Request) -> dict:
    raw, options = await _read_import_upload(request)
    if options.token is None:
        raise PortablePlaylistError("Review the proposed import before confirming it.")
    prepared = await to_thread.run_sync(_prepare_playlist_import, raw, options)
    controller = request.app.state.maintenance_controller
    return await controller.run_playlist_import(partial(
        execute_import, request.app.state.database_engine, *prepared, options.token,
    ))


@router.get("/playlists")
def playlists(request: Request) -> PlaylistListingResponse:
    """List all saved playlists with direct and unique resolved counts."""
    return PlaylistListingResponse(playlists=tuple(
        PlaylistListingEntry(
            playlist=PlaylistMetadata.model_validate(summary.playlist),
            direct_track_count=summary.playlist.song_count,
            direct_child_playlist_count=summary.direct_child_playlist_count,
            resolved_track_count=summary.resolved_track_count,
            integrity_status=(
                "ok" if summary.resolved_track_count is not None else "playlist_integrity_error"
            ),
        )
        for summary in list_playlist_composition_summaries(request.app.state.database_engine)
    ))


@router.post("/playlists", status_code=201, responses=_CONFLICT)
async def create_playlist(request: Request, body: CreatePlaylistRequest) -> EditStateResponse:
    """Create a playlist with its complete composition, including for Save As."""
    state = await request.app.state.maintenance_controller.run_playlist_write(partial(
        create_playlist_with_composition,
        request.app.state.database_engine, body.name, body.description,
        track_ids=body.direct_track_ids, child_playlist_ids=body.direct_child_playlist_ids,
    ))
    return EditStateResponse.from_state(state)


@router.post("/playlists/resolve-draft", responses={**_NOT_FOUND, **_CONFLICT})
def resolve_draft(request: Request, body: ResolveDraftRequest) -> ResolutionResponse:
    """Inspect proposed membership without writing it."""
    resolved = resolve_playlist_draft(
        request.app.state.database_engine, playlist_id=body.playlist_id,
        track_ids=body.direct_track_ids, child_playlist_ids=body.direct_child_playlist_ids,
    )
    return ResolutionResponse.from_resolution(resolved)


@router.get("/playlists/{playlist_id}", responses=_NOT_FOUND)
def edit_state(request: Request, playlist_id: PlaylistId) -> EditStateResponse:
    """Read the saved metadata, direct member IDs, and conditional Save fingerprint."""
    return EditStateResponse.from_state(
        get_playlist_edit_state(request.app.state.database_engine, playlist_id)
    )


@router.put("/playlists/{playlist_id}", responses={**_NOT_FOUND, **_CONFLICT})
async def save_playlist(
    request: Request, playlist_id: PlaylistId, body: SavePlaylistRequest,
) -> EditStateResponse:
    """Replace the full composition when the supplied saved-state fingerprint matches."""
    state = await request.app.state.maintenance_controller.run_playlist_write(partial(
        save_playlist_composition,
        request.app.state.database_engine, playlist_id,
        expected_fingerprint=body.expected_fingerprint, name=body.name,
        description=body.description, track_ids=body.direct_track_ids,
        child_playlist_ids=body.direct_child_playlist_ids,
    ))
    return EditStateResponse.from_state(state)


@router.get("/playlists/{playlist_id}/resolved", responses={**_NOT_FOUND, **_CONFLICT})
def resolved_playlist(request: Request, playlist_id: PlaylistId) -> ResolutionResponse:
    """Read unique stored tracks and their immediate-child provenance."""
    return ResolutionResponse.from_resolution(
        resolve_playlist(request.app.state.database_engine, playlist_id)
    )


def _missing_deletion_destination(error: PlaylistNotFoundError) -> HTTPException:
    detail = ErrorDetail(
        code="playlist_deletion_destination_not_found",
        message="The playlist to delete no longer exists.",
        playlist_id=error.playlist_id,
    )
    return HTTPException(
        status_code=404, detail=detail.model_dump(mode="json", exclude_unset=True), headers=_NO_STORE,
    )


@router.get("/playlists/{playlist_id}/deletion-impact", responses={**_NOT_FOUND, **_CONFLICT})
def deletion_impact(request: Request, playlist_id: PlaylistId) -> DeletionImpactResponse:
    """Preview the stored membership effects of deletion and obtain a confirmation fingerprint."""
    try:
        impact = preview_playlist_deletion(request.app.state.database_engine, playlist_id)
    except PlaylistNotFoundError as error:
        raise _missing_deletion_destination(error) from error
    return DeletionImpactResponse.model_validate(impact)


@router.post("/playlists/{playlist_id}/delete", responses={**_NOT_FOUND, **_CONFLICT})
async def confirm_deletion(
    request: Request, playlist_id: PlaylistId, body: ConfirmDeletionRequest,
) -> DeletionResponse:
    """Delete a playlist only when the operator-confirmed impact still matches."""
    try:
        await request.app.state.maintenance_controller.run_playlist_write(partial(
            delete_playlist_if_confirmed,
            request.app.state.database_engine, playlist_id,
            confirmed_fingerprint=body.confirmed_fingerprint,
        ))
    except PlaylistNotFoundError as error:
        raise _missing_deletion_destination(error) from error
    return DeletionResponse(playlist_id=playlist_id)
