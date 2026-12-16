"""Store the scoring configuration of newly completed games."""

import sqlalchemy as sa
from alembic import op

revision = "0012_scoring_snapshots"
down_revision = "0011_catalog_problems"
branch_labels = None
depends_on = None

_BASE_FIELDS = ("artist_base_score", "title_base_score", "both_base_score")


def _begin_sqlite_ddl_transaction() -> None:
    if not op.get_context().as_sql:
        connection = op.get_bind()
        if not connection.connection.driver_connection.in_transaction:
            connection.exec_driver_sql("BEGIN IMMEDIATE")


def upgrade() -> None:
    _begin_sqlite_ddl_transaction()
    for field in _BASE_FIELDS:
        op.add_column("completed_games", sa.Column(field, sa.Integer(), nullable=True))
    op.add_column("completed_games", sa.Column("maximum_score_multiplier", sa.Text(), nullable=True))


def downgrade() -> None:
    _begin_sqlite_ddl_transaction()
    op.drop_column("completed_games", "maximum_score_multiplier")
    for field in reversed(_BASE_FIELDS):
        op.drop_column("completed_games", field)
