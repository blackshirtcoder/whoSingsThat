"""Synchronous entry point for reconciling the catalog with the music root."""

from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum
from functools import partial
from os import PathLike
from time import monotonic
from typing import ClassVar

from sqlalchemy import Engine

from .reconciliation_analysis import AnalysisCancelled, AnalysisStage, analyze_catalog
from .reconciliation_discovery import (
    DiscoveryCancelled,
    EnumerationProgress,
    InspectionProgress,
    discover_catalog,
)
from .reconciliation_plan import ReconciliationSummary
from .reconciliation_update import apply_rebuild_plan, apply_reconciliation_plan
from .recording_metadata import MetadataStats, populate_metadata


class ReconciliationCancelled(Exception):
    """Cooperative cancellation before Database Update."""


class ReconciliationPhase(Enum):
    DISCOVERY = "discovery"
    ANALYSIS = "analysis"
    DATABASE_UPDATE = "database_update"
    METADATA = "metadata"


@dataclass(frozen=True, slots=True)
class DiscoveryProgress:
    detail: EnumerationProgress | InspectionProgress
    phase: ClassVar[ReconciliationPhase] = ReconciliationPhase.DISCOVERY

    @property
    def fraction(self) -> float | None:
        return self.detail.fraction


@dataclass(frozen=True, slots=True)
class AnalysisProgress:
    stage: AnalysisStage
    phase: ClassVar[ReconciliationPhase] = ReconciliationPhase.ANALYSIS
    fraction: ClassVar[None] = None


@dataclass(frozen=True, slots=True)
class DatabaseUpdateProgress:
    phase: ClassVar[ReconciliationPhase] = ReconciliationPhase.DATABASE_UPDATE
    fraction: ClassVar[None] = None


@dataclass(frozen=True, slots=True)
class MetadataProgress:
    stats: MetadataStats
    phase: ClassVar[ReconciliationPhase] = ReconciliationPhase.METADATA

    @property
    def fraction(self) -> float:
        return self.stats.processed / self.stats.total


type ReconciliationProgress = (
    DiscoveryProgress | AnalysisProgress | DatabaseUpdateProgress | MetadataProgress
)


@dataclass(frozen=True, slots=True)
class ReconciliationResult:
    summary: ReconciliationSummary
    elapsed_seconds: float
    metadata: MetadataStats | None = None


def reconcile_catalog(
    engine: Engine,
    music_root: str | PathLike[str],
    *,
    rebuild_fingerprint: str | None = None,
    on_progress: Callable[[ReconciliationProgress], None] | None = None,
    is_cancelled: Callable[[ReconciliationPhase], bool] | None = None,
    require_music_volume: Callable[[], None] | None = None,
) -> ReconciliationResult:
    """Discover, analyze, and apply a plan, returning only after commit.

    Callbacks run synchronously. Before commit, cancellation raises
    ReconciliationCancelled. The single DATABASE_UPDATE check is the final
    gate before the phase is announced and the transaction is entered.
    A controller can check for a pending request and close cancellation
    atomically in that callback. Cancellation resumes between metadata lookups
    and returns the committed result with partial metadata counts.

    After ordinary reconciliation commits, optional metadata runs separately.
    Filesystem and catalog exceptions propagate with their details, including
    StaleReconciliationPlanError. There is no automatic retry. The result
    carries the committed summary and monotonic elapsed time in seconds.
    """
    started = monotonic()
    if require_music_volume is not None:
        require_music_volume()
    try:
        snapshot = discover_catalog(
            engine,
            music_root,
            include_existing=rebuild_fingerprint is None,
            on_progress=(
                None
                if on_progress is None
                else lambda detail: on_progress(DiscoveryProgress(detail))
            ),
            is_cancelled=(
                None
                if is_cancelled is None
                else partial(is_cancelled, ReconciliationPhase.DISCOVERY)
            ),
        )
        plan = analyze_catalog(
            snapshot,
            on_progress=(
                None
                if on_progress is None
                else lambda stage: on_progress(AnalysisProgress(stage))
            ),
            is_cancelled=(
                None
                if is_cancelled is None
                else partial(is_cancelled, ReconciliationPhase.ANALYSIS)
            ),
        )
    except (DiscoveryCancelled, AnalysisCancelled) as error:
        raise ReconciliationCancelled(str(error)) from error

    # A meaningful inventory requires the same volume throughout Discovery.
    # Database Update can then apply the verified plan without accessing music.
    if require_music_volume is not None:
        require_music_volume()
    if is_cancelled is not None and is_cancelled(ReconciliationPhase.DATABASE_UPDATE):
        raise ReconciliationCancelled(
            "catalog reconciliation was cancelled before Database Update"
        )
    if on_progress is not None:
        on_progress(DatabaseUpdateProgress())
    summary = (
        apply_reconciliation_plan(engine, plan)
        if rebuild_fingerprint is None
        else apply_rebuild_plan(engine, plan, rebuild_fingerprint)
    )
    metadata = None
    if rebuild_fingerprint is None:
        metadata = populate_metadata(
            engine,
            None if on_progress is None else lambda stats: on_progress(MetadataProgress(stats)),
            None if is_cancelled is None else partial(is_cancelled, ReconciliationPhase.METADATA),
        )
    return ReconciliationResult(summary, monotonic() - started, metadata)
