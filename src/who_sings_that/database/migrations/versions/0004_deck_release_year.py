"""Retain the release year known at deck preparation, unknown for older games."""

from alembic import op

revision = "0004_deck_release_year"
down_revision = "0003_neither_score"

ALTERATIONS = (
    "ALTER TABLE completed_game_deck_entries ADD COLUMN release_year INTEGER",
)


def upgrade() -> None:
    for statement in ALTERATIONS:
        op.execute(statement)


def downgrade() -> None:
    raise RuntimeError("Restore a pre-migration backup to revert deck release years.")
