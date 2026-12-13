"""Remove the track enabled flag while retaining catalog and playlist data."""

import sqlalchemy as sa
from alembic import op

revision = "0009_remove_track_enabled"
down_revision = "0008_playlist_inclusions"
branch_labels = None
depends_on = None


def _begin_sqlite_ddl_transaction() -> None:
    # With sqlite3 legacy transaction control, DDL does not start a database
    # transaction. Keep the schema change, value backfill, and Alembic stamp
    # in the same transaction managed by Alembic.
    if not op.get_context().as_sql:
        connection = op.get_bind()
        if not connection.connection.driver_connection.in_transaction:
            connection.exec_driver_sql("BEGIN")


def upgrade() -> None:
    _begin_sqlite_ddl_transaction()
    op.drop_column("tracks", "enabled")


def downgrade() -> None:
    """Restore inspection-derived values. Previous manual vetoes are lost."""
    _begin_sqlite_ddl_transaction()
    op.add_column(
        "tracks",
        sa.Column("enabled", sa.Boolean(), server_default=sa.text("0"), nullable=False),
    )
    op.execute(
        """
        UPDATE tracks
        SET enabled = 1
        WHERE metadata_status = 'complete'
          AND media_status = 'valid'
          AND artist IS NOT NULL
          AND title IS NOT NULL
          AND duration_seconds IS NOT NULL
          AND file_size_bytes IS NOT NULL
        """
    )
