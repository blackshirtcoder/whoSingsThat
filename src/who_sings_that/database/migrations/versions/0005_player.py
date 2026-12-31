"""Personal listening. No changes to existing game or catalog tables."""

from alembic import op

revision = "0005_player"
down_revision = "0004_deck_release_year"

ALTERATIONS = (
    """CREATE TABLE listeners (
        id TEXT PRIMARY KEY NOT NULL,
        email TEXT NOT NULL UNIQUE COLLATE NOCASE,
        name TEXT NOT NULL CHECK(length(trim(name)) BETWEEN 1 AND 80),
        enabled INTEGER NOT NULL DEFAULT 1 CHECK(enabled IN (0,1)),
        administrator INTEGER NOT NULL DEFAULT 0 CHECK(administrator IN (0,1)),
        issuer TEXT, subject TEXT,
        ordering TEXT NOT NULL DEFAULT 'sequential' CHECK(ordering IN ('sequential','shuffle','lrh')),
        repeat TEXT NOT NULL DEFAULT 'off' CHECK(repeat IN ('off','one','all')),
        skip_disliked INTEGER NOT NULL DEFAULT 1 CHECK(skip_disliked IN (0,1)),
        CHECK((issuer IS NULL) = (subject IS NULL)), UNIQUE(issuer,subject)
    )""",
    """CREATE TABLE listener_sessions (
        digest TEXT PRIMARY KEY NOT NULL,
        listener TEXT NOT NULL REFERENCES listeners(id),
        created INTEGER NOT NULL, seen INTEGER NOT NULL
    )""",
    """CREATE TABLE personal_tracks (
        listener TEXT NOT NULL REFERENCES listeners(id),
        track_id INTEGER NOT NULL REFERENCES tracks(track_id) ON DELETE CASCADE,
        rating TEXT NOT NULL DEFAULT 'unrated' CHECK(rating IN ('liked','disliked','unrated')),
        play_count INTEGER NOT NULL DEFAULT 0 CHECK(play_count >= 0),
        last_heard_ms INTEGER,
        PRIMARY KEY(listener,track_id)
    )""",
    """CREATE TABLE play_receipts (
        listener TEXT NOT NULL REFERENCES listeners(id),
        occurrence TEXT NOT NULL,
        track_id INTEGER NOT NULL REFERENCES tracks(track_id) ON DELETE CASCADE,
        PRIMARY KEY(listener,occurrence)
    )""",
    "CREATE INDEX receipt_age ON play_receipts(occurrence)",
    """CREATE TABLE player_settings (
        id INTEGER PRIMARY KEY CHECK(id=1),
        threshold_seconds INTEGER NOT NULL CHECK(typeof(threshold_seconds)='integer' AND threshold_seconds>0)
    )""",
)


def upgrade() -> None:
    for statement in ALTERATIONS:
        op.execute(statement)
    op.execute("INSERT INTO player_settings VALUES (1,30)")


def downgrade() -> None:
    raise RuntimeError("Restore a pre-player backup to revert personal data.")
