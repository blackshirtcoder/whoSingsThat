"""Store and enforce version 1 recording fingerprints."""

from collections import defaultdict

from alembic import op

from who_sings_that.catalog.fingerprint_v1 import (
    canonical_recording_bytes,
    format_recording_fingerprint,
    recording_fingerprint,
)

revision = "0010_track_fingerprints"
down_revision = "0009_remove_track_enabled"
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
    if op.get_context().as_sql:
        raise RuntimeError("Track fingerprint backfill requires an online migration")
    _begin_sqlite_ddl_transaction()
    connection = op.get_bind()

    # A column-level check lets SQLite drop the column and check together.
    op.execute(
        """
        ALTER TABLE tracks ADD COLUMN fingerprint TEXT
        CONSTRAINT ck_tracks_fingerprint CHECK (
            fingerprint IS NULL OR (
                typeof(fingerprint) = 'text'
                AND instr(fingerprint, char(0)) = 0
                AND length(fingerprint) = 16
                AND fingerprint NOT GLOB '*[^0-9a-f]*'
            )
        )
        """
    )
    groups = defaultdict(list)
    for track_id, path, *components in connection.exec_driver_sql(
        """
        SELECT track_id, relative_path, artist, title, duration_seconds, file_size_bytes
        FROM tracks
        ORDER BY track_id
        """
    ):
        fingerprint = recording_fingerprint(*components)
        if fingerprint is not None:
            groups[fingerprint].append((track_id, path, components))

    conflicts = []
    for fingerprint, tracks in sorted(groups.items()):
        if len(tracks) < 2:
            continue
        inputs = {canonical_recording_bytes(*components) for _, _, components in tracks}
        reason = (
            "identical canonical inputs"
            if len(inputs) == 1
            else "truncated hash collision (distinct canonical inputs)"
        )
        conflicts.append(f"{format_recording_fingerprint(fingerprint)} — {reason}")
        for track_id, path, (artist, title, duration, size) in tracks:
            conflicts.append(
                f"  track_id={track_id}, relative_path={path!r}, artist={artist!r}, "
                f"title={title!r}, duration_seconds={duration!r}, file_size_bytes={size!r}"
            )
    if conflicts:
        raise RuntimeError(
            "Duplicate catalog recording fingerprints:\n" + "\n".join(conflicts)
        )

    if groups:
        connection.exec_driver_sql(
            "UPDATE tracks SET fingerprint = ? WHERE track_id = ?",
            [(fingerprint, tracks[0][0]) for fingerprint, tracks in groups.items()],
        )
    op.create_index("ux_tracks_fingerprint", "tracks", ["fingerprint"], unique=True)


def downgrade() -> None:
    _begin_sqlite_ddl_transaction()
    op.drop_index("ux_tracks_fingerprint", table_name="tracks")
    op.drop_column("tracks", "fingerprint")
