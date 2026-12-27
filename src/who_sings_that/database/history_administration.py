"""Read-only projections of completed games, independent of the live catalog."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import Engine, func, select
from sqlalchemy.orm import Session

from who_sings_that.domain import (
    DeckSkipReason,
    GameEndReason,
    HistoricalDeckOutcome,
    HistoricalParticipant,
    RoundTerminationReason,
    RoundVoidReason,
    ScoringChoice,
)

from .models import (
    CompletedGameDeckEntryRow as Deck,
)
from .models import (
    CompletedGameParticipantRow as Participant,
)
from .models import (
    CompletedGamePlaylistRow as Playlist,
)
from .models import (
    CompletedGameRow as Game,
)


@dataclass(frozen=True, slots=True)
class ArchivedGameSummary:
    game_id: UUID
    started_at: datetime | None
    playlist_names: tuple[str, ...]
    player_names: tuple[str, ...]
    rounds_played: int
    winner_names: tuple[str, ...]
    winning_score: int | None


@dataclass(frozen=True, slots=True)
class ArchivedGameDetails:
    started_at: datetime | None
    ended_at: datetime
    end_reason: GameEndReason
    playlist_names: tuple[str, ...]
    original_deck_size: int
    rounds_played: int
    songs_skipped: int
    rounds_voided: int
    standings: tuple[HistoricalParticipant, ...]
    artist_base_score: int | None
    title_base_score: int | None
    both_base_score: int | None
    neither_base_score: int | None
    maximum_score_multiplier: Decimal | None


@dataclass(frozen=True, slots=True)
class ArchivedRound:
    original_position: int
    artist: str | None
    title: str | None
    track_duration_seconds: Decimal
    outcome: HistoricalDeckOutcome
    skip_reason: DeckSkipReason | None
    void_reason: RoundVoidReason | None
    configured_playback_offset_seconds: int | None
    effective_playback_offset_seconds: Decimal | None
    playback_duration_seconds: int | None
    speed_bonus_plateau_percent: Decimal | None
    accepted_player: str | None
    round_termination_reason: RoundTerminationReason | None
    buzz_elapsed_seconds: Decimal | None
    scoring_choice: ScoringChoice | None
    scoring_multiplier: Decimal | None
    awarded_points: int | None


def list_archived_game_summaries(engine: Engine) -> tuple[ArchivedGameSummary, ...]:
    """Read summaries in a fixed number of queries, aggregating rounds in SQLite."""
    with Session(engine) as session:
        # sqlite3 legacy transaction mode does not begin a snapshot on SELECT.
        session.connection().exec_driver_sql("BEGIN")
        roots = session.execute(
            select(Game.game_id, Game.started_at, func.count(Deck.original_position))
            .outerjoin(
                Deck,
                (Deck.game_id == Game.game_id)
                & (Deck.outcome == HistoricalDeckOutcome.COMPLETED.value),
            )
            .group_by(Game.game_id, Game.started_at)
            .order_by(Game.started_at.desc(), Game.game_id)
        ).all()
        playlists: dict[str, list[str]] = defaultdict(list)
        for game_id, name in session.execute(
            select(Playlist.game_id, Playlist.playlist_name)
            .order_by(Playlist.game_id, Playlist.selection_order)
        ):
            playlists[game_id].append(name)
        players: dict[str, list[tuple[str, int]]] = defaultdict(list)
        for game_id, name, score in session.execute(
            select(Participant.game_id, Participant.display_name, Participant.final_score)
            .order_by(Participant.game_id, Participant.join_order)
        ):
            players[game_id].append((name, score))

    summaries = []
    for game_id, started_at, rounds_played in roots:
        participants = players[game_id]
        winning_score = None
        if started_at is not None:
            winning_score = max((score for _, score in participants), default=None)
        summaries.append(ArchivedGameSummary(
            game_id=UUID(game_id),
            started_at=started_at,
            playlist_names=tuple(playlists[game_id]),
            player_names=tuple(name for name, _ in participants),
            rounds_played=rounds_played,
            winner_names=tuple(name for name, score in participants if score == winning_score),
            winning_score=winning_score,
        ))
    return tuple(summaries)


def read_archived_game_details(engine: Engine, game_id: UUID) -> ArchivedGameDetails | None:
    """Load game metadata, outcome counts, and standings without round payloads."""
    key = str(game_id)
    with Session(engine) as session:
        game = session.get(Game, key)
        if game is None:
            return None
        # Once a root is visible, its child rows are already committed and immutable.
        playlists = session.scalars(
            select(Playlist.playlist_name).where(Playlist.game_id == key)
            .order_by(Playlist.selection_order)
        )
        counts = dict(session.execute(
            select(Deck.outcome, func.count())
            .where(Deck.game_id == key)
            .group_by(Deck.outcome)
        ).all())
        standings = session.scalars(
            select(Participant).where(Participant.game_id == key)
            .order_by(Participant.final_score.desc(), Participant.join_order)
        )
        return ArchivedGameDetails(
            started_at=game.started_at,
            ended_at=game.ended_at,
            end_reason=GameEndReason(game.end_reason),
            playlist_names=tuple(playlists),
            original_deck_size=sum(counts.values()),
            rounds_played=counts.get(HistoricalDeckOutcome.COMPLETED.value, 0),
            songs_skipped=counts.get(HistoricalDeckOutcome.SKIPPED.value, 0),
            rounds_voided=counts.get(HistoricalDeckOutcome.VOIDED.value, 0),
            standings=tuple(HistoricalParticipant(
                participant_id=player.participant_id,
                join_order=player.join_order,
                display_name=player.display_name,
                final_rank=player.final_rank,
                final_score=player.final_score,
            ) for player in standings),
            artist_base_score=game.artist_base_score,
            title_base_score=game.title_base_score,
            both_base_score=game.both_base_score,
            neither_base_score=game.neither_base_score,
            maximum_score_multiplier=_decimal(game.maximum_score_multiplier),
        )


def list_archived_rounds(engine: Engine, game_id: UUID) -> tuple[ArchivedRound, ...] | None:
    """Read encountered positions for one archive with game-local player names."""
    key = str(game_id)
    with Session(engine) as session:
        if session.scalar(select(Game.game_id).where(Game.game_id == key)) is None:
            return None
        rows = session.execute(
            select(Deck, Participant.display_name)
            .outerjoin(
                Participant,
                (Participant.game_id == Deck.game_id)
                & (Participant.participant_id == Deck.buzzing_participant_id),
            )
            .where(Deck.game_id == key, Deck.outcome != HistoricalDeckOutcome.UNPLAYED.value)
            .order_by(Deck.original_position)
        )
        return tuple(ArchivedRound(
            original_position=row.original_position,
            artist=row.artist,
            title=row.title,
            track_duration_seconds=Decimal(row.track_duration_seconds),
            outcome=HistoricalDeckOutcome(row.outcome),
            skip_reason=None if row.skip_reason is None else DeckSkipReason(row.skip_reason),
            void_reason=None if row.void_reason is None else RoundVoidReason(row.void_reason),
            configured_playback_offset_seconds=row.configured_playback_offset_seconds,
            effective_playback_offset_seconds=_decimal(row.effective_playback_offset_seconds),
            playback_duration_seconds=row.playback_duration_seconds,
            speed_bonus_plateau_percent=_decimal(row.speed_bonus_plateau_percent),
            accepted_player=player,
            round_termination_reason=(
                None if row.round_termination_reason is None
                else RoundTerminationReason(row.round_termination_reason)
            ),
            buzz_elapsed_seconds=_decimal(row.buzz_elapsed_seconds),
            scoring_choice=None if row.scoring_choice is None else ScoringChoice(row.scoring_choice),
            scoring_multiplier=_decimal(row.scoring_multiplier),
            awarded_points=row.awarded_points,
        ) for row, player in rows)


def _decimal(value: str | None) -> Decimal | None:
    return None if value is None else Decimal(value)
