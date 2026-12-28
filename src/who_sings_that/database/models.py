"""SQLAlchemy mappings for the persistent music catalog."""

from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    CheckConstraint,
    Float,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base
from .types import CatalogProblemType, UTCDateTimeText


class PlaybackPreferenceRow(Base):
    """An application-wide remembered or factory playback settings set."""

    __tablename__ = "playback_preferences"
    __table_args__ = (
        CheckConstraint("kind IN ('remembered', 'factory')", name="ck_playback_preferences_kind"),
    )

    kind: Mapped[str] = mapped_column(Text, primary_key=True)
    playback_offset_seconds: Mapped[str] = mapped_column(Text)
    playback_duration_seconds: Mapped[str] = mapped_column(Text)
    speed_bonus_plateau_percent: Mapped[str] = mapped_column(Text)
    # Keep the 0006 column in schema metadata without loading it with settings.
    playlist_id: Mapped[str | None] = mapped_column(Text, deferred=True)


class ScoringConfigurationRow(Base):
    """The installation's developer-managed scoring rules."""

    __tablename__ = "scoring_configuration"
    __table_args__ = (
        CheckConstraint("id = 1", name="ck_scoring_configuration_singleton"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    artist_base_score: Mapped[str] = mapped_column(Text)
    title_base_score: Mapped[str] = mapped_column(Text)
    both_base_score: Mapped[str] = mapped_column(Text)
    neither_base_score: Mapped[str] = mapped_column(Text)
    maximum_score_multiplier: Mapped[str] = mapped_column(Text)


class TrackRow(Base):
    """One persistent track and its last imported inspection results."""

    __tablename__ = "tracks"
    __table_args__ = (
        UniqueConstraint("relative_path", name="uq_tracks_relative_path"),
        CheckConstraint(
            "metadata_source IN ('filename', 'id3', 'unavailable')",
            name="ck_tracks_metadata_source",
        ),
        CheckConstraint(
            "metadata_status IN ('complete', 'needs_review')",
            name="ck_tracks_metadata_status",
        ),
        CheckConstraint(
            "media_status IN ('valid', 'invalid', 'unreadable', 'missing')",
            name="ck_tracks_media_status",
        ),
        CheckConstraint(
            "duration_seconds IS NULL OR duration_seconds >= 0",
            name="ck_tracks_duration_nonnegative",
        ),
        CheckConstraint(
            "file_size_bytes IS NULL OR file_size_bytes >= 0",
            name="ck_tracks_file_size_nonnegative",
        ),
        Index("ux_tracks_fingerprint", "fingerprint", unique=True),
        {"sqlite_autoincrement": True},
    )

    track_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTimeText(), nullable=False)
    relative_path: Mapped[str] = mapped_column(Text, nullable=False)
    artist: Mapped[str | None] = mapped_column(Text)
    title: Mapped[str | None] = mapped_column(Text)
    release_year: Mapped[int | None] = mapped_column(Integer)
    sung_language: Mapped[str | None] = mapped_column(Text)
    artist_country: Mapped[str | None] = mapped_column(Text)
    duration_seconds: Mapped[float | None] = mapped_column(Float)
    file_size_bytes: Mapped[int | None] = mapped_column(BigInteger)
    fingerprint: Mapped[str | None] = mapped_column(
        Text,
        CheckConstraint(
            "fingerprint IS NULL OR ("
            "typeof(fingerprint) = 'text' "
            "AND instr(fingerprint, char(0)) = 0 "
            "AND length(fingerprint) = 16 "
            "AND fingerprint NOT GLOB '*[^0-9a-f]*')",
            name="ck_tracks_fingerprint",
        ),
    )
    metadata_source: Mapped[str] = mapped_column(String(32), nullable=False)
    metadata_status: Mapped[str] = mapped_column(String(32), nullable=False)
    media_status: Mapped[str] = mapped_column(String(32), nullable=False)
    problems: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON,
        nullable=False,
        default=list,
        server_default=text("'[]'"),
    )


class CatalogProblemRow(Base):
    """A reported catalog problem with an identity independent of tracks."""

    __tablename__ = "catalog_problems"
    __table_args__ = (
        CheckConstraint(
            "problem_type IN ("
            + ", ".join(repr(kind.value) for kind in CatalogProblemType)
            + ")",
            name="ck_catalog_problems_problem_type",
        ),
        CheckConstraint(
            "typeof(diagnostic_message) = 'text' AND length(diagnostic_message) > 0 "
            "AND instr(diagnostic_message, char(0)) = 0",
            name="ck_catalog_problems_diagnostic_message",
        ),
        CheckConstraint(
            "CASE WHEN resolution_data_json IS NULL THEN 1 "
            "WHEN typeof(resolution_data_json) = 'text' "
            "AND instr(resolution_data_json, char(0)) = 0 "
            "AND json_valid(resolution_data_json) = 1 "
            "THEN json_type(resolution_data_json) = 'object' ELSE 0 END",
            name="ck_catalog_problems_resolution_data_json",
        ),
        {"sqlite_autoincrement": True},
    )

    problem_id: Mapped[int] = mapped_column(
        Integer, primary_key=True, autoincrement=True
    )
    problem_type: Mapped[str] = mapped_column(Text, nullable=False)
    diagnostic_message: Mapped[str] = mapped_column(Text, nullable=False)
    resolution_data_json: Mapped[str | None] = mapped_column(Text)


class CatalogProblemTrackRow(Base):
    """An unordered association from a problem to an existing catalog track."""

    __tablename__ = "catalog_problem_tracks"
    __table_args__ = (Index("ix_catalog_problem_tracks_track_id", "track_id"),)

    problem_id: Mapped[int] = mapped_column(
        ForeignKey("catalog_problems.problem_id", ondelete="CASCADE"), primary_key=True
    )
    track_id: Mapped[int] = mapped_column(
        ForeignKey("tracks.track_id", ondelete="CASCADE"), primary_key=True
    )


class CatalogProblemPathRow(Base):
    """An unordered association from a problem to a physical relative path."""

    __tablename__ = "catalog_problem_paths"
    __table_args__ = (
        Index("ix_catalog_problem_paths_relative_path", "relative_path"),
        CheckConstraint(
            "typeof(relative_path) = 'text' AND length(relative_path) > 0 "
            "AND instr(relative_path, char(0)) = 0",
            name="ck_catalog_problem_paths_relative_path",
        ),
    )

    problem_id: Mapped[int] = mapped_column(
        ForeignKey("catalog_problems.problem_id", ondelete="CASCADE"), primary_key=True
    )
    relative_path: Mapped[str] = mapped_column(Text, primary_key=True)


class CatalogMaintenanceStateRow(Base):
    """The singleton recording the last successful comprehensive maintenance."""

    __tablename__ = "catalog_maintenance_state"
    __table_args__ = (
        CheckConstraint("id = 1", name="ck_catalog_maintenance_state_singleton"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    last_successful_reconciliation_at: Mapped[datetime | None] = mapped_column(
        UTCDateTimeText()
    )


class PlaylistRow(Base):
    """One persistent named playlist."""

    __tablename__ = "playlists"
    __table_args__ = (
        UniqueConstraint("name_key", name="uq_playlists_name_key"),
        CheckConstraint(
            "length(playlist_id) = 36",
            name="ck_playlists_id_uuid_length",
        ),
        CheckConstraint(
            "length(name) BETWEEN 1 AND 32",
            name="ck_playlists_name_length",
        ),
    )

    playlist_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    name: Mapped[str] = mapped_column(String(32), nullable=False)
    name_key: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(UTCDateTimeText(), nullable=False)


class PlaylistTrackRow(Base):
    """An unordered, unique association between one playlist and one track."""

    __tablename__ = "playlist_tracks"
    __table_args__ = (Index("ix_playlist_tracks_track_id", "track_id"),)

    playlist_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey(
            "playlists.playlist_id",
            name="fk_playlist_tracks_playlist_id_playlists",
            ondelete="CASCADE",
        ),
        primary_key=True,
    )
    track_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey(
            "tracks.track_id",
            name="fk_playlist_tracks_track_id_tracks",
            ondelete="RESTRICT",
        ),
        primary_key=True,
    )


class PlaylistInclusionRow(Base):
    """An unordered association from a parent playlist to a child playlist."""

    __tablename__ = "playlist_inclusions"
    __table_args__ = (
        Index("ix_playlist_inclusions_child_playlist_id", "child_playlist_id"),
        CheckConstraint(
            "parent_playlist_id <> child_playlist_id",
            name="ck_playlist_inclusions_no_self_reference",
        ),
    )

    parent_playlist_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey(
            "playlists.playlist_id",
            name="fk_playlist_inclusions_parent_playlist_id_playlists",
            ondelete="CASCADE",
        ),
        primary_key=True,
    )
    child_playlist_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey(
            "playlists.playlist_id",
            name="fk_playlist_inclusions_child_playlist_id_playlists",
            ondelete="CASCADE",
        ),
        primary_key=True,
    )


class CompletedGameRow(Base):
    """One immutable, atomically committed completed-game archive root."""

    __tablename__ = "completed_games"
    __table_args__ = (
        CheckConstraint("length(game_id) = 36", name="ck_completed_games_id_length"),
        CheckConstraint(
            "end_reason IN ('deck_exhausted', 'songmaster_ended_game')",
            name="ck_completed_games_end_reason",
        ),
    )

    game_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTimeText(), nullable=False)
    started_at: Mapped[datetime | None] = mapped_column(UTCDateTimeText())
    ended_at: Mapped[datetime] = mapped_column(UTCDateTimeText(), nullable=False)
    end_reason: Mapped[str] = mapped_column(String(32), nullable=False)
    playback_offset_seconds: Mapped[int] = mapped_column(Integer, nullable=False)
    playback_duration_seconds: Mapped[int] = mapped_column(Integer, nullable=False)
    speed_bonus_plateau_percent: Mapped[str] = mapped_column(Text, nullable=False)
    artist_base_score: Mapped[int | None] = mapped_column(Integer)
    title_base_score: Mapped[int | None] = mapped_column(Integer)
    both_base_score: Mapped[int | None] = mapped_column(Integer)
    neither_base_score: Mapped[int | None] = mapped_column(Integer)
    maximum_score_multiplier: Mapped[str | None] = mapped_column(Text)
    history_hash: Mapped[str] = mapped_column(String(64), nullable=False)


class CompletedGameParticipantRow(Base):
    """One game-local participant and frozen final standing."""

    __tablename__ = "completed_game_participants"
    __table_args__ = (
        ForeignKeyConstraint(
            ["game_id"],
            ["completed_games.game_id"],
            name="fk_history_participants_game",
            ondelete="CASCADE",
        ),
        UniqueConstraint(
            "game_id",
            "join_order",
            name="uq_history_participants_join_order",
        ),
    )

    game_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    participant_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    join_order: Mapped[int] = mapped_column(Integer, nullable=False)
    display_name: Mapped[str] = mapped_column(String(24), nullable=False)
    final_rank: Mapped[int] = mapped_column(Integer, nullable=False)
    final_score: Mapped[int] = mapped_column(Integer, nullable=False)


class CompletedGamePlaylistRow(Base):
    """Selected-playlist metadata frozen at Start Game."""

    __tablename__ = "completed_game_playlists"
    __table_args__ = (
        ForeignKeyConstraint(
            ["game_id"],
            ["completed_games.game_id"],
            name="fk_history_playlists_game",
            ondelete="CASCADE",
        ),
    )

    game_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    selection_order: Mapped[int] = mapped_column(Integer, primary_key=True)
    playlist_id: Mapped[str] = mapped_column(String(36), nullable=False)
    playlist_name: Mapped[str] = mapped_column(String(32), nullable=False)
    playlist_created_at: Mapped[datetime] = mapped_column(
        UTCDateTimeText(),
        nullable=False,
    )
    playlist_song_count: Mapped[int] = mapped_column(Integer, nullable=False)


class CompletedGameSongmasterEventRow(Base):
    """One ordered Songmaster assignment, transfer, or recovery fact."""

    __tablename__ = "completed_game_songmaster_events"
    __table_args__ = (
        ForeignKeyConstraint(
            ["game_id"],
            ["completed_games.game_id"],
            name="fk_history_songmaster_events_game",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["game_id", "previous_participant_id"],
            [
                "completed_game_participants.game_id",
                "completed_game_participants.participant_id",
            ],
            name="fk_history_songmaster_events_previous_participant",
        ),
        ForeignKeyConstraint(
            ["game_id", "resulting_participant_id"],
            [
                "completed_game_participants.game_id",
                "completed_game_participants.participant_id",
            ],
            name="fk_history_songmaster_events_resulting_participant",
        ),
    )

    game_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    sequence: Mapped[int] = mapped_column(Integer, primary_key=True)
    occurred_at: Mapped[datetime] = mapped_column(UTCDateTimeText(), nullable=False)
    reason: Mapped[str] = mapped_column(String(64), nullable=False)
    previous_participant_id: Mapped[int | None] = mapped_column(Integer)
    resulting_participant_id: Mapped[int] = mapped_column(Integer, nullable=False)


class CompletedGameDeckEntryRow(Base):
    """One original deck entry and its final outcome/round facts."""

    __tablename__ = "completed_game_deck_entries"
    __table_args__ = (
        ForeignKeyConstraint(
            ["game_id"],
            ["completed_games.game_id"],
            name="fk_history_deck_entries_game",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["game_id", "buzzing_participant_id"],
            [
                "completed_game_participants.game_id",
                "completed_game_participants.participant_id",
            ],
            name="fk_history_deck_entries_buzzer",
        ),
        ForeignKeyConstraint(
            ["game_id", "lost_playback_client_participant_id"],
            [
                "completed_game_participants.game_id",
                "completed_game_participants.participant_id",
            ],
            name="fk_history_deck_entries_lost_client",
        ),
        UniqueConstraint("game_id", "round_id", name="uq_history_round_id"),
        CheckConstraint(
            "outcome IN ('completed', 'voided', 'skipped', 'unplayed')",
            name="ck_history_deck_entry_outcome",
        ),
    )

    game_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    original_position: Mapped[int] = mapped_column(Integer, primary_key=True)
    track_id: Mapped[int] = mapped_column(Integer, nullable=False)
    artist: Mapped[str | None] = mapped_column(Text)
    title: Mapped[str | None] = mapped_column(Text)
    release_year: Mapped[int | None] = mapped_column(Integer)
    track_duration_seconds: Mapped[str] = mapped_column(Text, nullable=False)
    outcome: Mapped[str] = mapped_column(String(16), nullable=False)
    skip_reason: Mapped[str | None] = mapped_column(String(32))
    round_id: Mapped[str | None] = mapped_column(String(36))
    configured_playback_offset_seconds: Mapped[int | None] = mapped_column(Integer)
    effective_playback_offset_seconds: Mapped[str | None] = mapped_column(Text)
    playback_duration_seconds: Mapped[int | None] = mapped_column(Integer)
    speed_bonus_plateau_percent: Mapped[str | None] = mapped_column(Text)
    playback_started_at: Mapped[datetime | None] = mapped_column(UTCDateTimeText())
    round_termination_reason: Mapped[str | None] = mapped_column(String(32))
    buzzing_participant_id: Mapped[int | None] = mapped_column(Integer)
    buzz_elapsed_seconds: Mapped[str | None] = mapped_column(Text)
    scoring_multiplier: Mapped[str | None] = mapped_column(Text)
    scoring_choice: Mapped[str | None] = mapped_column(String(16))
    base_score: Mapped[int | None] = mapped_column(Integer)
    awarded_points: Mapped[int | None] = mapped_column(Integer)
    void_reason: Mapped[str | None] = mapped_column(String(32))
    lost_playback_client_participant_id: Mapped[int | None] = mapped_column(Integer)
    answer_revealed: Mapped[bool | None] = mapped_column(Boolean)
