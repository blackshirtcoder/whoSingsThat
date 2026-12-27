"""Fixed Neither points in installation settings and game snapshots."""

from alembic import op

revision = "0003_neither_score"
down_revision = "0002_recording_metadata"

ALTERATIONS = (
    "ALTER TABLE scoring_configuration ADD COLUMN neither_base_score TEXT NOT NULL DEFAULT '0'",
    "ALTER TABLE completed_games ADD COLUMN neither_base_score INTEGER",
)


def upgrade() -> None:
    for statement in ALTERATIONS:
        op.execute(statement)
    op.execute(
        "UPDATE completed_games SET neither_base_score = 0 WHERE maximum_score_multiplier IS NOT NULL"
    )


def downgrade() -> None:
    raise RuntimeError("Restore a pre-migration backup to revert Neither scoring.")
