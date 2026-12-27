"""Optional provider metadata for all catalog recordings."""

from alembic import op

revision = "0002_recording_metadata"
down_revision = "0001_wst_production_baseline"

ALTERATIONS = (
    "ALTER TABLE tracks ADD COLUMN release_year INTEGER",
    "ALTER TABLE tracks ADD COLUMN sung_language TEXT",
    "ALTER TABLE tracks ADD COLUMN artist_country TEXT",
)


def upgrade() -> None:
    for statement in ALTERATIONS:
        op.execute(statement)


def downgrade() -> None:
    raise RuntimeError("Restore a pre-migration backup to revert recording metadata.")
