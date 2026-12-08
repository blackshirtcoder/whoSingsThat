"""Create and seed the installation's scoring configuration."""

import sqlalchemy as sa
from alembic import op

revision = "0007_scoring_configuration"
down_revision = "0006_remembered_playlist"
branch_labels = None
depends_on = None


def upgrade() -> None:
    configuration = op.create_table(
        "scoring_configuration",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("artist_base_score", sa.Text(), nullable=False),
        sa.Column("title_base_score", sa.Text(), nullable=False),
        sa.Column("both_base_score", sa.Text(), nullable=False),
        sa.Column("maximum_score_multiplier", sa.Text(), nullable=False),
        sa.CheckConstraint("id = 1", name="ck_scoring_configuration_singleton"),
    )
    op.bulk_insert(configuration, [{
        "id": 1,
        "artist_base_score": "20",
        "title_base_score": "20",
        "both_base_score": "60",
        "maximum_score_multiplier": "3",
    }])


def downgrade() -> None:
    op.drop_table("scoring_configuration")
