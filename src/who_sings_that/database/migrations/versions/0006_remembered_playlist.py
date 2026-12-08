"""Store the installation's last selected playlist."""

import sqlalchemy as sa
from alembic import op

revision = "0006_remembered_playlist"
down_revision = "0005_unstarted_game_history"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("playback_preferences", sa.Column("playlist_id", sa.Text(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("playback_preferences") as batch:
        batch.drop_column("playlist_id")
