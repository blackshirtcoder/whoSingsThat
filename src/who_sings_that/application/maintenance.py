"""Process-local admission for catalog maintenance and mutations."""

import asyncio
import logging
from collections.abc import Callable
from dataclasses import dataclass, replace
from enum import StrEnum
from os import PathLike
from threading import Lock, Thread
from typing import Literal
from uuid import UUID, uuid4

from anyio import to_thread
from sqlalchemy import Engine
from sqlalchemy.exc import DBAPIError, SQLAlchemyError

from who_sings_that.catalog.rebuild_state import read_rebuild_confirmation
from who_sings_that.catalog.reconciliation import (
    AnalysisProgress,
    DiscoveryProgress,
    MetadataProgress,
    ReconciliationCancelled,
    ReconciliationPhase,
    ReconciliationProgress,
    ReconciliationResult,
    reconcile_catalog,
)
from who_sings_that.catalog.reconciliation_analysis import AnalysisStage
from who_sings_that.catalog.reconciliation_discovery import (
    DiscoveryError,
    DiscoveryStage,
    EnumerationProgress,
    RecordingPathError,
)
from who_sings_that.catalog.reconciliation_update import StaleReconciliationPlanError
from who_sings_that.catalog.recording_metadata import MetadataStats
from who_sings_that.domain import GameState

type MaintenanceType = Literal["reconcile", "rebuild"]

LOGGER = logging.getLogger(__name__)


def _log_detached_mutation_failure(task: asyncio.Task) -> None:
    if not task.cancelled() and (error := task.exception()) is not None:
        LOGGER.error(
            "Administrative mutation failed after the request was canceled",
            exc_info=error,
        )


class MaintenanceState(StrEnum):
    IDLE = "idle"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    CANCELED = "canceled"
    FAILED = "failed"


class MaintenanceRejection(StrEnum):
    ACTIVE = "maintenance_active"
    STALE_REBUILD = "stale_rebuild_confirmation"
    PLAYLIST_WRITE_ACTIVE = "playlist_write_active"
    MUTATION_ACTIVE = "catalog_mutation_active"
    PLAYLIST_IMPORT_ACTIVE = "playlist_import_active"
    GAME_EXISTS = "game_exists"
    SHUTTING_DOWN = "server_shutting_down"
    START_FAILED = "maintenance_start_failed"
    NOT_FOUND = "maintenance_operation_not_found"
    NOT_CANCELABLE = "maintenance_not_cancelable"


class MaintenanceRequestError(RuntimeError):
    def __init__(self, code: MaintenanceRejection, message: str) -> None:
        super().__init__(message)
        self.code = code


class CatalogMaintenanceActiveError(RuntimeError):
    """Game creation was rejected while maintenance held its reservation."""


@dataclass(frozen=True, slots=True)
class MaintenanceProgress:
    phase: ReconciliationPhase = ReconciliationPhase.DISCOVERY
    discovery_stage: DiscoveryStage | None = DiscoveryStage.ENUMERATION
    analysis_stage: AnalysisStage | None = None
    relative_directory: str | None = None
    discovered: int = 0
    inspection_total: int | None = None
    examined: int = 0
    healthy: int = 0
    unhealthy: int = 0
    fraction: float | None = None
    metadata: MetadataStats | None = None


@dataclass(frozen=True, slots=True)
class MaintenanceSnapshot:
    state: MaintenanceState = MaintenanceState.IDLE
    operation_id: UUID | None = None
    operation_type: MaintenanceType | None = None
    last_successful_rebuild_id: UUID | None = None
    progress: MaintenanceProgress | None = None
    cancellation_available: bool = False
    cancellation_pending: bool = False
    result: ReconciliationResult | None = None
    failure: str | None = None

    @property
    def active(self) -> bool:
        return self.state is MaintenanceState.RUNNING


class MaintenanceOperationController:
    """Admit operations on the same event loop as synchronous game creation.

    Admission reserves the operation before yielding. Rebuild holds its
    reservation while checking the confirmation in a worker thread. The game
    controller checks and establishes a game in the same event-loop turn.
    A separate lock protects snapshots and the cancellation gate shared with
    the worker. The worker never reads or changes game state.
    """

    def __init__(
        self,
        engine: Engine,
        music_root: str | PathLike[str],
        game_state: Callable[[], GameState],
        *,
        require_music_volume: Callable[[], None] | None = None,
    ) -> None:
        self._loop = asyncio.get_running_loop()
        self._engine = engine
        self._music_root = music_root
        self._require_music_volume = require_music_volume
        self._game_state = game_state
        self._lock = Lock()
        self._snapshot = MaintenanceSnapshot()
        self._shutting_down = False
        self._mutation: asyncio.Task | None = None
        self._playlist_import: asyncio.Task | None = None
        self._rebuild_admission = False
        self._playlist_writes: set[asyncio.Task] = set()
        self._workers: set[Thread] = set()

    def _require_owner_loop(self) -> None:
        if asyncio.get_running_loop() is not self._loop:
            raise RuntimeError(
                "maintenance admission requires the application event loop"
            )

    def status(self) -> MaintenanceSnapshot:
        with self._lock:
            return self._snapshot

    def require_game_creation_available(self) -> None:
        self._require_owner_loop()
        if self._mutation is not None:
            raise CatalogMaintenanceActiveError(
                "A catalog mutation is in progress. Please try creating a game again shortly."
            )
        if self._rebuild_admission or self.status().active:
            raise CatalogMaintenanceActiveError(
                "Catalog maintenance is in progress. Please try creating a game again shortly."
            )

    @property
    def catalog_mutations_allowed(self) -> bool:
        self._require_owner_loop()
        return (
            not self._shutting_down
            and self._mutation is None
            and self._playlist_import is None
            and not self._rebuild_admission
            and not self.status().active
            and self._game_state() is GameState.NO_GAME
        )

    def require_playlist_import_available(self) -> None:
        self._require_owner_loop()
        if self._shutting_down:
            raise MaintenanceRequestError(
                MaintenanceRejection.SHUTTING_DOWN, "The server is shutting down."
            )
        if self._mutation is not None:
            raise MaintenanceRequestError(
                MaintenanceRejection.MUTATION_ACTIVE,
                "A catalog mutation is in progress. Please try again shortly.",
            )
        if self._rebuild_admission or self.status().active:
            raise MaintenanceRequestError(
                MaintenanceRejection.ACTIVE,
                "Catalog maintenance is already in progress.",
            )
        if self._playlist_import is not None:
            raise MaintenanceRequestError(
                MaintenanceRejection.PLAYLIST_IMPORT_ACTIVE,
                "A playlist import is in progress. Please try again shortly.",
            )

    def _require_catalog_operation_available(self, action: str) -> None:
        self.require_playlist_import_available()
        if self._game_state() is not GameState.NO_GAME:
            raise MaintenanceRequestError(
                MaintenanceRejection.GAME_EXISTS,
                f"{action} cannot be performed while a game exists. Please close the game first.",
            )

    async def run_catalog_mutation[T](self, execute: Callable[[], T]) -> T:
        self._require_owner_loop()
        self._require_catalog_operation_available("Catalog mutations")

        return await self._run_reserved(execute, "_mutation")

    async def run_playlist_import[T](self, execute: Callable[[], T]) -> T:
        self.require_playlist_import_available()
        return await self._run_reserved(execute, "_playlist_import")

    async def _run_reserved[T](self, execute: Callable[[], T], reservation: str) -> T:
        async def run() -> T:
            try:
                return await to_thread.run_sync(execute)
            finally:
                setattr(self, reservation, None)

        # The request can go away while the worker still owns admission.
        task = asyncio.create_task(run())
        setattr(self, reservation, task)
        try:
            return await asyncio.shield(task)
        except asyncio.CancelledError:
            # Observe the result if the HTTP request is no longer waiting for it.
            task.add_done_callback(_log_detached_mutation_failure)
            raise

    async def run_playlist_write[T](self, execute: Callable[[], T]) -> T:
        self._require_owner_loop()
        current = self.status()
        if self._rebuild_admission or (
            current.active and current.operation_type == "rebuild"
        ):
            raise MaintenanceRequestError(
                MaintenanceRejection.ACTIVE, "Rebuild Catalog is in progress."
            )
        if self._shutting_down:
            raise MaintenanceRequestError(
                MaintenanceRejection.SHUTTING_DOWN, "The server is shutting down."
            )

        async def run() -> T:
            try:
                return await to_thread.run_sync(execute)
            finally:
                self._playlist_writes.discard(asyncio.current_task())

        task = asyncio.create_task(run())
        self._playlist_writes.add(task)
        try:
            return await asyncio.shield(task)
        except asyncio.CancelledError:
            task.add_done_callback(_log_detached_mutation_failure)
            raise

    def start_reconciliation(self) -> UUID:
        self._require_owner_loop()
        self._require_catalog_operation_available("Catalog maintenance")
        return self._start("reconcile")

    async def start_rebuild(self, fingerprint: str) -> UUID:
        self._require_owner_loop()
        self._require_catalog_operation_available("Rebuild Catalog")
        if self._playlist_writes:
            raise MaintenanceRequestError(
                MaintenanceRejection.PLAYLIST_WRITE_ACTIVE,
                "A playlist change is in progress. Please try again shortly.",
            )
        self._rebuild_admission = True
        try:
            current = await to_thread.run_sync(read_rebuild_confirmation, self._engine)
            if current.fingerprint != fingerprint:
                raise MaintenanceRequestError(
                    MaintenanceRejection.STALE_REBUILD,
                    "The catalog, playlists, or Catalog Problems changed. Review a fresh confirmation.",
                )
        finally:
            self._rebuild_admission = False
        self._require_catalog_operation_available("Rebuild Catalog")
        return self._start("rebuild", fingerprint)

    def _start(
        self, operation_type: MaintenanceType, fingerprint: str | None = None
    ) -> UUID:
        operation_id = uuid4()
        with self._lock:
            self._snapshot = MaintenanceSnapshot(
                state=MaintenanceState.RUNNING,
                operation_id=operation_id,
                operation_type=operation_type,
                last_successful_rebuild_id=self._snapshot.last_successful_rebuild_id,
                progress=MaintenanceProgress(),
                cancellation_available=True,
            )
        self._workers = {worker for worker in self._workers if worker.is_alive()}
        try:
            worker = Thread(
                target=self._run_operation,
                args=(operation_id, operation_type, fingerprint),
                name=f"wst-{operation_type}-{operation_id}",
                daemon=False,
            )
            worker.start()
        except Exception as error:
            message = (
                "Rebuild Catalog"
                if operation_type == "rebuild"
                else "Catalog reconciliation"
            ) + " could not start."
            self._finish(MaintenanceState.FAILED, failure=message)
            LOGGER.exception("Could not start catalog maintenance %s", operation_id)
            raise MaintenanceRequestError(
                MaintenanceRejection.START_FAILED, message
            ) from error
        self._workers.add(worker)
        return operation_id

    def cancel(self, operation_id: UUID) -> MaintenanceSnapshot:
        with self._lock:
            current = self._snapshot
            if operation_id != current.operation_id:
                raise MaintenanceRequestError(
                    MaintenanceRejection.NOT_FOUND,
                    "This maintenance operation is no longer current.",
                )
            if (
                current.cancellation_pending
                or current.state is MaintenanceState.CANCELED
            ):
                return current
            if not current.cancellation_available:
                raise MaintenanceRequestError(
                    MaintenanceRejection.NOT_CANCELABLE,
                    "This maintenance operation can no longer be canceled.",
                )
            return self._request_cancellation()

    def _request_cancellation(self) -> MaintenanceSnapshot:
        """Record a request with the lock held and cancellation available."""
        self._snapshot = replace(
            self._snapshot, cancellation_available=False, cancellation_pending=True
        )
        return self._snapshot

    def _is_cancelled(self, phase: ReconciliationPhase) -> bool:
        with self._lock:
            if self._snapshot.cancellation_pending:
                return True
            if phase is ReconciliationPhase.DATABASE_UPDATE:
                self._snapshot = replace(self._snapshot, cancellation_available=False)
            return False

    def _publish_progress(self, update: ReconciliationProgress) -> None:
        with self._lock:
            current = self._snapshot
            progress = current.progress
            assert progress is not None
            if isinstance(update, DiscoveryProgress):
                detail = update.detail
                if isinstance(detail, EnumerationProgress):
                    progress = replace(
                        progress,
                        relative_directory=detail.relative_directory,
                        discovered=detail.discovered,
                        inspection_total=detail.discovered if detail.complete else None,
                    )
                else:
                    progress = MaintenanceProgress(
                        discovery_stage=detail.stage,
                        relative_directory=detail.relative_directory,
                        discovered=detail.enumerated,
                        inspection_total=detail.enumerated,
                        examined=detail.examined,
                        healthy=detail.healthy,
                        unhealthy=detail.unhealthy,
                        fraction=detail.fraction,
                    )
            else:
                progress = replace(
                    progress,
                    phase=update.phase,
                    discovery_stage=None,
                    analysis_stage=update.stage
                    if isinstance(update, AnalysisProgress)
                    else None,
                    relative_directory=None,
                    fraction=update.fraction,
                    metadata=update.stats if isinstance(update, MetadataProgress) else None,
                )
            if isinstance(update, MetadataProgress):
                current = replace(current, cancellation_available=not current.cancellation_pending)
            self._snapshot = replace(current, progress=progress)

    def _run_operation(
        self,
        operation_id: UUID,
        operation_type: MaintenanceType,
        fingerprint: str | None,
    ) -> None:
        try:
            result = reconcile_catalog(
                self._engine,
                self._music_root,
                on_progress=self._publish_progress,
                is_cancelled=self._is_cancelled,
                require_music_volume=self._require_music_volume,
                **(
                    {"rebuild_fingerprint": fingerprint}
                    if fingerprint is not None
                    else {}
                ),
            )
        except ReconciliationCancelled:
            self._finish(MaintenanceState.CANCELED)
        except BaseException as error:
            # This is the worker's terminal boundary. Even an unexpected thread
            # exit must release the reservation and leave a usable status.
            LOGGER.exception("Catalog maintenance %s failed", operation_id)
            if operation_type == "rebuild":
                # SQL errors can contain entire statement parameters. Keep those in the log.
                if isinstance(error, DBAPIError):
                    failure = f"Database update error: {error.orig}"
                elif isinstance(error, SQLAlchemyError):
                    failure = f"Database update error ({type(error).__name__}). See the server log for details."
                else:
                    failure = str(error) or type(error).__name__
            elif isinstance(error, StaleReconciliationPlanError):
                failure = "The catalog changed during reconciliation. Start reconciliation again."
            elif isinstance(error, RecordingPathError):
                failure = str(error)
            elif isinstance(error, DiscoveryError):
                failure = "Catalog discovery failed. Check catalog and music library availability."
            else:
                failure = (
                    "Catalog reconciliation failed. See the server log for details."
                )
            self._finish(MaintenanceState.FAILED, failure=failure)
        else:
            self._finish(MaintenanceState.SUCCEEDED, result=result)

    def _finish(
        self,
        state: MaintenanceState,
        *,
        result: ReconciliationResult | None = None,
        failure: str | None = None,
    ) -> None:
        with self._lock:
            self._snapshot = replace(
                self._snapshot,
                state=state,
                cancellation_available=False,
                cancellation_pending=False,
                result=result,
                last_successful_rebuild_id=(
                    self._snapshot.operation_id
                    if state is MaintenanceState.SUCCEEDED
                    and self._snapshot.operation_type == "rebuild"
                    else self._snapshot.last_successful_rebuild_id
                ),
                failure=failure,
            )

    async def shutdown(self) -> None:
        self._require_owner_loop()
        self._shutting_down = True
        with self._lock:
            if self._snapshot.cancellation_available:
                self._request_cancellation()

        for task in (self._mutation, self._playlist_import, *self._playlist_writes):
            if task is not None:
                await asyncio.gather(asyncio.shield(task), return_exceptions=True)

        workers = tuple(self._workers)
        if not workers:
            return

        def join_workers() -> None:
            for worker in workers:
                worker.join()

        join = asyncio.create_task(asyncio.to_thread(join_workers))
        try:
            await asyncio.shield(join)
        except asyncio.CancelledError:
            await join
            raise
