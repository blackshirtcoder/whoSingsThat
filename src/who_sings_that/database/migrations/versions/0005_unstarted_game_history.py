"""Allow completed history for games ended before Start Game."""

from alembic import op

revision = "0005_unstarted_game_history"
down_revision = "0004_playback_preferences"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("completed_games") as batch:
        batch.alter_column("started_at", nullable=True)


def downgrade() -> None:
    with op.batch_alter_table("completed_games") as batch:
        batch.alter_column("started_at", nullable=False)
