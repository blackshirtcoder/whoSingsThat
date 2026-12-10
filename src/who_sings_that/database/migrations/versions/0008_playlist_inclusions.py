"""Create unordered playlist inclusion associations.

Revision ID: 0008_playlist_inclusions
Revises: 0007_scoring_configuration
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0008_playlist_inclusions"
down_revision: str | None = "0007_scoring_configuration"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "playlist_inclusions",
        sa.Column("parent_playlist_id", sa.String(length=36), nullable=False),
        sa.Column("child_playlist_id", sa.String(length=36), nullable=False),
        sa.ForeignKeyConstraint(
            ["parent_playlist_id"],
            ["playlists.playlist_id"],
            name="fk_playlist_inclusions_parent_playlist_id_playlists",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["child_playlist_id"],
            ["playlists.playlist_id"],
            name="fk_playlist_inclusions_child_playlist_id_playlists",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("parent_playlist_id", "child_playlist_id"),
        sa.CheckConstraint(
            "parent_playlist_id <> child_playlist_id",
            name="ck_playlist_inclusions_no_self_reference",
        ),
    )
    op.create_index(
        "ix_playlist_inclusions_child_playlist_id",
        "playlist_inclusions",
        ["child_playlist_id"],
        unique=False,
    )


def downgrade() -> None:
    """Remove all playlist inclusion relationships."""

    op.drop_index("ix_playlist_inclusions_child_playlist_id", table_name="playlist_inclusions")
    op.drop_table("playlist_inclusions")
