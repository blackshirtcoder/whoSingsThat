"""Administrative HTTP routes. Persistence work runs in FastAPI's worker pool."""

import logging
from collections.abc import Awaitable, Callable
from mimetypes import guess_file_type
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Path, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.routing import APIRoute
from sqlalchemy.orm import Session
from starlette.exceptions import HTTPException

from who_sings_that.application.maintenance import (
    MaintenanceOperationController,
    MaintenanceRejection,
    MaintenanceRequestError,
)
from who_sings_that.catalog.fingerprint import format_recording_fingerprint
from who_sings_that.catalog.media_paths import resolve_readable_music_file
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
    list_tracks,
    preview_playlist_deletion,
    resolve_playlist,
    resolve_playlist_draft,
    save_playlist_composition,
)
from who_sings_that.database.catalog import read_stored_track
from who_sings_that.database.catalog_problems import (
    find_problems_by_track,
    get_maintenance_state,
    get_problem,
    list_problems,
)
from who_sings_that.database.playlist_composition import read_track_playlist_memberships

from .admin_catalog_problems import (
    CatalogProblemDetails,
    CatalogProblemsResponse,
    problem_details,
    problem_summary,
)
from .admin_models import (
    CatalogResponse,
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
    TrackResponse,
)

LOGGER = logging.getLogger(__name__)
_NO_STORE = {"Cache-Control": "no-store"}


def _error_response(status: int, detail: ErrorDetail) -> JSONResponse:
    payload = ErrorResponse(detail=detail).model_dump(mode="json", exclude_unset=True)
    return JSONResponse(payload, status_code=status, headers=_NO_STORE)


def _domain_error(error: Exception) -> tuple[int, ErrorDetail] | None:
    match error:
        case MaintenanceRequestError():
            status = {
                MaintenanceRejection.ACTIVE: 409,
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


@router.get("/maintenance")
async def maintenance_status(request: Request) -> MaintenanceStatusResponse:
    """Read the current or most recently completed operation."""
    controller: MaintenanceOperationController = (
        request.app.state.maintenance_controller
    )
    return MaintenanceStatusResponse.model_validate(controller.status())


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
    return MaintenanceStatusResponse.model_validate(controller.cancel(operation_id))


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


@router.get("/catalog")
def catalog(request: Request) -> CatalogResponse:
    """Read the complete stored catalog, including tracks with recorded problems."""
    return CatalogResponse(tracks=tuple(
        TrackResponse.model_validate(track)
        for track in list_tracks(request.app.state.database_engine)
    ))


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
            track=TrackResponse.model_validate(track),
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
            message="The requested catalog track no longer exists.",
        ),
    )


@router.api_route("/catalog/{track_id}/media", methods=["GET", "HEAD"], include_in_schema=False)
def catalog_media(request: Request, track_id: Annotated[int, Path(gt=0, le=2**63 - 1)]) -> Response:
    """Deliver preview media using current file availability and the catalog identity."""
    track = get_track_by_id(request.app.state.database_engine, track_id)
    if track is None:
        return _track_not_found()
    try:
        path, stat_result = resolve_readable_music_file(
            request.app.state.settings.music_root, track.relative_path,
        )
    except (OSError, ValueError):
        return _error_response(404, ErrorDetail(
            code="media_unavailable", message="The catalog media file is missing or inaccessible.",
        ))
    media_type, _ = guess_file_type(track.relative_path)
    if not media_type or not media_type.startswith("audio/"):
        return _error_response(415, ErrorDetail(
            code="unsupported_media_type", message="The catalog file has an unsupported audio type.",
        ))
    return FileResponse(
        path, media_type=media_type, stat_result=stat_result,
        headers={"X-Content-Type-Options": "nosniff"},
    )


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
def create_playlist(request: Request, body: CreatePlaylistRequest) -> EditStateResponse:
    """Create a playlist with its complete composition, including for Save As."""
    state = create_playlist_with_composition(
        request.app.state.database_engine, body.name, body.description,
        track_ids=body.direct_track_ids, child_playlist_ids=body.direct_child_playlist_ids,
    )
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
def save_playlist(
    request: Request, playlist_id: PlaylistId, body: SavePlaylistRequest,
) -> EditStateResponse:
    """Replace the full composition when the supplied saved-state fingerprint matches."""
    state = save_playlist_composition(
        request.app.state.database_engine, playlist_id,
        expected_fingerprint=body.expected_fingerprint, name=body.name,
        description=body.description, track_ids=body.direct_track_ids,
        child_playlist_ids=body.direct_child_playlist_ids,
    )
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
def confirm_deletion(
    request: Request, playlist_id: PlaylistId, body: ConfirmDeletionRequest,
) -> DeletionResponse:
    """Delete a playlist only when the operator-confirmed impact still matches."""
    try:
        delete_playlist_if_confirmed(
            request.app.state.database_engine, playlist_id,
            confirmed_fingerprint=body.confirmed_fingerprint,
        )
    except PlaylistNotFoundError as error:
        raise _missing_deletion_destination(error) from error
    return DeletionResponse(playlist_id=playlist_id)
