"""Create and seed application-wide playback preferences."""

import sqlalchemy as sa
from alembic import op

revision = "0004_playback_preferences"
down_revision = "0003_create_completed_game_history"
branch_labels = None
depends_on = None


def upgrade() -> None:
    preferences = op.create_table(
        "playback_preferences",
        sa.Column("kind", sa.Text(), primary_key=True),
        sa.Column("playback_offset_seconds", sa.Text(), nullable=False),
        sa.Column("playback_duration_seconds", sa.Text(), nullable=False),
        sa.Column("speed_bonus_plateau_percent", sa.Text(), nullable=False),
        sa.CheckConstraint(
            "kind IN ('remembered', 'factory')", name="ck_playback_preferences_kind"
        ),
    )
    op.bulk_insert(
        preferences,
        [
            {
                "kind": kind,
                "playback_offset_seconds": "30",
                "playback_duration_seconds": "30",
                "speed_bonus_plateau_percent": "10",
            }
            for kind in ("remembered", "factory")
        ],
    )


def downgrade() -> None:
    op.drop_table("playback_preferences")
