"""Initial production schema, equivalent to the accepted developmental head.

This revision freezes the SQLite DDL and installation defaults independently
of the evolving ORM and domain settings.
"""

from alembic import op

revision = "0001_wst_production_baseline"
down_revision = None
branch_labels = None
depends_on = None

SCHEMA = (
    """
    CREATE TABLE tracks (
        track_id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
        created_at TEXT NOT NULL,
        relative_path TEXT NOT NULL,
        artist TEXT,
        title TEXT,
        duration_seconds FLOAT,
        file_size_bytes BIGINT,
        metadata_source VARCHAR(32) NOT NULL,
        metadata_status VARCHAR(32) NOT NULL,
        media_status VARCHAR(32) NOT NULL,
        problems JSON DEFAULT '[]' NOT NULL,
        fingerprint TEXT
            CONSTRAINT ck_tracks_fingerprint CHECK (
                fingerprint IS NULL OR (
                    typeof(fingerprint) = 'text'
                    AND instr(fingerprint, char(0)) = 0
                    AND length(fingerprint) = 16
                    AND fingerprint NOT GLOB '*[^0-9a-f]*'
                )
            ),
        CONSTRAINT ck_tracks_duration_nonnegative CHECK (duration_seconds IS NULL OR duration_seconds >= 0),
        CONSTRAINT ck_tracks_file_size_nonnegative CHECK (file_size_bytes IS NULL OR file_size_bytes >= 0),
        CONSTRAINT ck_tracks_media_status CHECK (media_status IN ('valid', 'invalid', 'unreadable', 'missing')),
        CONSTRAINT ck_tracks_metadata_source CHECK (metadata_source IN ('filename', 'id3', 'unavailable')),
        CONSTRAINT ck_tracks_metadata_status CHECK (metadata_status IN ('complete', 'needs_review')),
        CONSTRAINT uq_tracks_relative_path UNIQUE (relative_path)
    )
    """,
    """
    CREATE TABLE playlists (
        playlist_id VARCHAR(36) NOT NULL,
        name VARCHAR(32) NOT NULL,
        name_key TEXT NOT NULL,
        description TEXT,
        created_at TEXT NOT NULL,
        PRIMARY KEY (playlist_id),
        CONSTRAINT ck_playlists_id_uuid_length CHECK (length(playlist_id) = 36),
        CONSTRAINT ck_playlists_name_length CHECK (length(name) BETWEEN 1 AND 32),
        CONSTRAINT uq_playlists_name_key UNIQUE (name_key)
    )
    """,
    """
    CREATE TABLE playlist_tracks (
        playlist_id VARCHAR(36) NOT NULL,
        track_id INTEGER NOT NULL,
        PRIMARY KEY (playlist_id, track_id),
        CONSTRAINT fk_playlist_tracks_playlist_id_playlists FOREIGN KEY(playlist_id) REFERENCES playlists (playlist_id) ON DELETE CASCADE,
        CONSTRAINT fk_playlist_tracks_track_id_tracks FOREIGN KEY(track_id) REFERENCES tracks (track_id) ON DELETE RESTRICT
    )
    """,
    """
    CREATE TABLE completed_game_participants (
        game_id VARCHAR(36) NOT NULL,
        participant_id INTEGER NOT NULL,
        join_order INTEGER NOT NULL,
        display_name VARCHAR(24) NOT NULL,
        final_rank INTEGER NOT NULL,
        final_score INTEGER NOT NULL,
        PRIMARY KEY (game_id, participant_id),
        CONSTRAINT fk_history_participants_game FOREIGN KEY(game_id) REFERENCES completed_games (game_id) ON DELETE CASCADE,
        CONSTRAINT uq_history_participants_join_order UNIQUE (game_id, join_order)
    )
    """,
    """
    CREATE TABLE completed_game_playlists (
        game_id VARCHAR(36) NOT NULL,
        selection_order INTEGER NOT NULL,
        playlist_id VARCHAR(36) NOT NULL,
        playlist_name VARCHAR(32) NOT NULL,
        playlist_created_at TEXT NOT NULL,
        playlist_song_count INTEGER NOT NULL,
        PRIMARY KEY (game_id, selection_order),
        CONSTRAINT fk_history_playlists_game FOREIGN KEY(game_id) REFERENCES completed_games (game_id) ON DELETE CASCADE
    )
    """,
    """
    CREATE TABLE completed_game_songmaster_events (
        game_id VARCHAR(36) NOT NULL,
        sequence INTEGER NOT NULL,
        occurred_at TEXT NOT NULL,
        reason VARCHAR(64) NOT NULL,
        previous_participant_id INTEGER,
        resulting_participant_id INTEGER NOT NULL,
        PRIMARY KEY (game_id, sequence),
        CONSTRAINT fk_history_songmaster_events_game FOREIGN KEY(game_id) REFERENCES completed_games (game_id) ON DELETE CASCADE,
        CONSTRAINT fk_history_songmaster_events_previous_participant FOREIGN KEY(game_id, previous_participant_id) REFERENCES completed_game_participants (game_id, participant_id),
        CONSTRAINT fk_history_songmaster_events_resulting_participant FOREIGN KEY(game_id, resulting_participant_id) REFERENCES completed_game_participants (game_id, participant_id)
    )
    """,
    """
    CREATE TABLE completed_game_deck_entries (
        game_id VARCHAR(36) NOT NULL,
        original_position INTEGER NOT NULL,
        track_id INTEGER NOT NULL,
        artist TEXT,
        title TEXT,
        track_duration_seconds TEXT NOT NULL,
        outcome VARCHAR(16) NOT NULL,
        skip_reason VARCHAR(32),
        round_id VARCHAR(36),
        configured_playback_offset_seconds INTEGER,
        effective_playback_offset_seconds TEXT,
        playback_duration_seconds INTEGER,
        speed_bonus_plateau_percent TEXT,
        playback_started_at TEXT,
        round_termination_reason VARCHAR(32),
        buzzing_participant_id INTEGER,
        buzz_elapsed_seconds TEXT,
        scoring_multiplier TEXT,
        scoring_choice VARCHAR(16),
        base_score INTEGER,
        awarded_points INTEGER,
        void_reason VARCHAR(32),
        lost_playback_client_participant_id INTEGER,
        answer_revealed BOOLEAN,
        PRIMARY KEY (game_id, original_position),
        CONSTRAINT ck_history_deck_entry_outcome CHECK (outcome IN ('completed', 'voided', 'skipped', 'unplayed')),
        CONSTRAINT fk_history_deck_entries_game FOREIGN KEY(game_id) REFERENCES completed_games (game_id) ON DELETE CASCADE,
        CONSTRAINT fk_history_deck_entries_buzzer FOREIGN KEY(game_id, buzzing_participant_id) REFERENCES completed_game_participants (game_id, participant_id),
        CONSTRAINT fk_history_deck_entries_lost_client FOREIGN KEY(game_id, lost_playback_client_participant_id) REFERENCES completed_game_participants (game_id, participant_id),
        CONSTRAINT uq_history_round_id UNIQUE (game_id, round_id)
    )
    """,
    """
    CREATE TABLE playback_preferences (
        kind TEXT NOT NULL,
        playback_offset_seconds TEXT NOT NULL,
        playback_duration_seconds TEXT NOT NULL,
        speed_bonus_plateau_percent TEXT NOT NULL, playlist_id TEXT,
        PRIMARY KEY (kind),
        CONSTRAINT ck_playback_preferences_kind CHECK (kind IN ('remembered', 'factory'))
    )
    """,
    """
    CREATE TABLE completed_games (
        game_id VARCHAR(36) NOT NULL,
        created_at TEXT NOT NULL,
        started_at TEXT,
        ended_at TEXT NOT NULL,
        end_reason VARCHAR(32) NOT NULL,
        playback_offset_seconds INTEGER NOT NULL,
        playback_duration_seconds INTEGER NOT NULL,
        speed_bonus_plateau_percent TEXT NOT NULL,
        history_hash VARCHAR(64) NOT NULL,
        artist_base_score INTEGER,
        title_base_score INTEGER,
        both_base_score INTEGER,
        maximum_score_multiplier TEXT,
        PRIMARY KEY (game_id),
        CONSTRAINT ck_completed_games_end_reason CHECK (end_reason IN ('deck_exhausted', 'songmaster_ended_game')),
        CONSTRAINT ck_completed_games_id_length CHECK (length(game_id) = 36)
    )
    """,
    """
    CREATE TABLE scoring_configuration (
        id INTEGER NOT NULL,
        artist_base_score TEXT NOT NULL,
        title_base_score TEXT NOT NULL,
        both_base_score TEXT NOT NULL,
        maximum_score_multiplier TEXT NOT NULL,
        PRIMARY KEY (id),
        CONSTRAINT ck_scoring_configuration_singleton CHECK (id = 1)
    )
    """,
    """
    CREATE TABLE playlist_inclusions (
        parent_playlist_id VARCHAR(36) NOT NULL,
        child_playlist_id VARCHAR(36) NOT NULL,
        PRIMARY KEY (parent_playlist_id, child_playlist_id),
        CONSTRAINT fk_playlist_inclusions_parent_playlist_id_playlists FOREIGN KEY(parent_playlist_id) REFERENCES playlists (playlist_id) ON DELETE CASCADE,
        CONSTRAINT fk_playlist_inclusions_child_playlist_id_playlists FOREIGN KEY(child_playlist_id) REFERENCES playlists (playlist_id) ON DELETE CASCADE,
        CONSTRAINT ck_playlist_inclusions_no_self_reference CHECK (parent_playlist_id <> child_playlist_id)
    )
    """,
    """
    CREATE TABLE catalog_problems (
        problem_id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
        problem_type TEXT NOT NULL,
        diagnostic_message TEXT NOT NULL,
        resolution_data_json TEXT,
        CONSTRAINT ck_catalog_problems_problem_type CHECK (problem_type IN ('missing_recording', 'duplicate_recording', 'ambiguous_relocation', 'fingerprint_conflict', 'invalid_media', 'invalid_metadata')),
        CONSTRAINT ck_catalog_problems_diagnostic_message CHECK (typeof(diagnostic_message) = 'text' AND length(diagnostic_message) > 0 AND instr(diagnostic_message, char(0)) = 0),
        CONSTRAINT ck_catalog_problems_resolution_data_json CHECK (CASE WHEN resolution_data_json IS NULL THEN 1 WHEN typeof(resolution_data_json) = 'text' AND instr(resolution_data_json, char(0)) = 0 AND json_valid(resolution_data_json) = 1 THEN json_type(resolution_data_json) = 'object' ELSE 0 END)
    )
    """,
    """
    CREATE TABLE catalog_problem_tracks (
        problem_id INTEGER NOT NULL,
        track_id INTEGER NOT NULL,
        PRIMARY KEY (problem_id, track_id),
        FOREIGN KEY(problem_id) REFERENCES catalog_problems (problem_id) ON DELETE CASCADE,
        FOREIGN KEY(track_id) REFERENCES tracks (track_id) ON DELETE CASCADE
    )
    """,
    """
    CREATE TABLE catalog_problem_paths (
        problem_id INTEGER NOT NULL,
        relative_path TEXT NOT NULL,
        PRIMARY KEY (problem_id, relative_path),
        CONSTRAINT ck_catalog_problem_paths_relative_path CHECK (typeof(relative_path) = 'text' AND length(relative_path) > 0 AND instr(relative_path, char(0)) = 0),
        FOREIGN KEY(problem_id) REFERENCES catalog_problems (problem_id) ON DELETE CASCADE
    )
    """,
    """
    CREATE TABLE catalog_maintenance_state (
        id INTEGER NOT NULL,
        last_successful_reconciliation_at TEXT,
        PRIMARY KEY (id),
        CONSTRAINT ck_catalog_maintenance_state_singleton CHECK (id = 1)
    )
    """,
    "CREATE INDEX ix_playlist_tracks_track_id ON playlist_tracks (track_id)",
    "CREATE INDEX ix_playlist_inclusions_child_playlist_id ON playlist_inclusions (child_playlist_id)",
    "CREATE UNIQUE INDEX ux_tracks_fingerprint ON tracks (fingerprint)",
    "CREATE INDEX ix_catalog_problem_tracks_track_id ON catalog_problem_tracks (track_id)",
    "CREATE INDEX ix_catalog_problem_paths_relative_path ON catalog_problem_paths (relative_path)",
)


def upgrade() -> None:
    for statement in SCHEMA:
        op.execute(statement.strip())

    op.execute("INSERT INTO catalog_maintenance_state VALUES (1,NULL)")
    op.execute("INSERT INTO playback_preferences VALUES ('remembered','30','30','10',NULL)")
    op.execute("INSERT INTO playback_preferences VALUES ('factory','30','30','10',NULL)")
    op.execute("INSERT INTO scoring_configuration VALUES (1,'20','20','60','3')")


def downgrade() -> None:
    raise RuntimeError("The WST production baseline cannot be downgraded.")
