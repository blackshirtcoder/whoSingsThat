"""Persist the current catalog problem collection and maintenance state."""

import sqlalchemy as sa
from alembic import op

revision = "0011_catalog_problems"
down_revision = "0010_track_fingerprints"
branch_labels = None
depends_on = None


def _begin_sqlite_ddl_transaction() -> None:
    # SQLite's legacy driver does not begin a transaction for DDL. Alembic
    # manages the enclosing per-revision transaction and commits after stamping.
    if not op.get_context().as_sql:
        connection = op.get_bind()
        if not connection.connection.driver_connection.in_transaction:
            connection.exec_driver_sql("BEGIN IMMEDIATE")


def upgrade() -> None:
    _begin_sqlite_ddl_transaction()
    op.create_table(
        "catalog_problems",
        sa.Column("problem_id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("problem_type", sa.Text(), nullable=False),
        sa.Column("diagnostic_message", sa.Text(), nullable=False),
        sa.Column("resolution_data_json", sa.Text(), nullable=True),
        sa.CheckConstraint(
            "problem_type IN ('missing_recording', 'duplicate_recording', "
            "'ambiguous_relocation', 'fingerprint_conflict', 'invalid_media', "
            "'invalid_metadata')",
            name="ck_catalog_problems_problem_type",
        ),
        sa.CheckConstraint(
            "typeof(diagnostic_message) = 'text' AND length(diagnostic_message) > 0 "
            "AND instr(diagnostic_message, char(0)) = 0",
            name="ck_catalog_problems_diagnostic_message",
        ),
        sa.CheckConstraint(
            "CASE WHEN resolution_data_json IS NULL THEN 1 "
            "WHEN typeof(resolution_data_json) = 'text' "
            "AND instr(resolution_data_json, char(0)) = 0 "
            "AND json_valid(resolution_data_json) = 1 "
            "THEN json_type(resolution_data_json) = 'object' ELSE 0 END",
            name="ck_catalog_problems_resolution_data_json",
        ),
        sqlite_autoincrement=True,
    )
    op.create_table(
        "catalog_problem_tracks",
        sa.Column(
            "problem_id",
            sa.Integer(),
            sa.ForeignKey("catalog_problems.problem_id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "track_id",
            sa.Integer(),
            sa.ForeignKey("tracks.track_id", ondelete="CASCADE"),
            primary_key=True,
        ),
    )
    op.create_index(
        "ix_catalog_problem_tracks_track_id", "catalog_problem_tracks", ["track_id"]
    )
    op.create_table(
        "catalog_problem_paths",
        sa.Column(
            "problem_id",
            sa.Integer(),
            sa.ForeignKey("catalog_problems.problem_id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("relative_path", sa.Text(), primary_key=True),
        sa.CheckConstraint(
            "typeof(relative_path) = 'text' AND length(relative_path) > 0 "
            "AND instr(relative_path, char(0)) = 0",
            name="ck_catalog_problem_paths_relative_path",
        ),
    )
    op.create_index(
        "ix_catalog_problem_paths_relative_path",
        "catalog_problem_paths",
        ["relative_path"],
    )
    op.create_table(
        "catalog_maintenance_state",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("last_successful_reconciliation_at", sa.Text(), nullable=True),
        sa.CheckConstraint("id = 1", name="ck_catalog_maintenance_state_singleton"),
    )
    op.execute(
        "INSERT INTO catalog_maintenance_state (id, last_successful_reconciliation_at) "
        "VALUES (1, NULL)"
    )


def downgrade() -> None:
    _begin_sqlite_ddl_transaction()
    op.drop_table("catalog_maintenance_state")
    op.drop_table("catalog_problem_paths")
    op.drop_table("catalog_problem_tracks")
    op.drop_table("catalog_problems")
