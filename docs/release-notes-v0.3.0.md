# WST v0.3.0 release notes

This release completes the administrative workflows planned after v0.2.0.

## Catalog and playlists

- **Server-managed catalog maintenance.** Reconcile and Rebuild run on the
  server with shared admission, progress, and cooperative cancellation
  before the database update. An accepted operation continues if the
  browser closes. Maintenance requires no active game and reserves game
  creation until it finishes.
- **Catalog Songs** provides a searchable and sortable catalog, song
  details, independent audio preview, and maintenance controls. Gameplay
  eligibility is derived from stored health and live checks. The manual
  track enable/disable flag has been removed.
- **Reconcile Catalog** scans the configured music root, admits healthy new
  songs, updates catalog facts, and preserves identities and playlist
  membership for confidently matched relocations. It records unresolved
  observations as catalog problems.
- **Catalog Problems** provides a persisted, searchable listing and details
  for missing files, duplicate songs, ambiguous relocations, fingerprint
  conflicts, invalid media, and invalid metadata. Refresh reads persisted
  results. Reconciliation inspects the filesystem.
- **Catalog mutations and assisted resolution** support deleting catalog
  records, replacing playlist memberships with another catalog song, and
  resolving eligible relocation and fingerprint conflicts. Confirmation
  shows the affected data. Changes to the catalog and playlist memberships
  commit together where applicable. These actions operate on database records.
- **Portable playlists** export and import version 1 JSON. Exports include
  direct song references by artist and title and child dependencies by name.
  Import reviews missing or ambiguous matches and playlist name conflicts
  before applying changes. The file contains playlist definitions and
  requires access to a matching catalog for song resolution. Export reports
  references it cannot represent distinctly or at all.
- **Rebuild Catalog** replaces catalog records and problems and deletes
  saved playlists after explicit confirmation. Export All Playlists is
  available from the confirmation dialog. Rebuild assigns new catalog IDs
  and preserves physical music files, completed-game history, and
  installation settings.

## Playback, scoring, and history

- **Playback and Scoring** combines installation Playback Defaults and
  Scoring in one administrative dialog. Configure Artist, Title, and Both
  point awards and the maximum score multiplier.
- **Immutable scoring snapshots** capture the scoring configuration when a
  game is created and retain it in the completed archive. Later settings
  changes apply to new games. Existing scores and historical archives keep
  their recorded results.
- **Read-only Game History** lets administrators browse completed and
  unstarted games, archived standings and scoring configuration, and
  encountered rounds with playback, buzz, outcome, and points details.
  History remains available during games and catalog maintenance.

## Upgrading from v0.2.0

Stop the server and back up the SQLite database before the first v0.3.0
start. Startup upgrades the database selected by `WST_DATABASE_PATH` from
`0008_playlist_inclusions` through these revisions.

| Revision | Change |
| --- | --- |
| `0009_remove_track_enabled` | Removes the manual enabled flag. Healthy songs previously disabled by hand can become eligible after live validation. |
| `0010_track_fingerprints` | Backfills fingerprints from stored catalog facts and enforces uniqueness for non-null fingerprints. |
| `0011_catalog_problems` | Adds persisted catalog problems. |
| `0012_scoring_snapshots` | Adds nullable scoring snapshot fields to completed-game archives. Older archives display an unavailable snapshot and preserve their recorded scores. |

The fingerprint backfill requires a live SQLite connection. Duplicate
computed fingerprints cause that revision to roll back and report the
conflicting track IDs and paths. Review those conflicts on a copy before
retrying an upgrade. The repository's read-only diagnostic is
`uv run --locked python -m tools.audit_catalog_fingerprints DATABASE_PATH`.
For exact rollback to v0.2.0, restore the pre-upgrade backup with the old
application. Downgrade cannot recover manually set enabled values.

Existing playlists and history survive a successful schema upgrade.
Reconciliation can then bring the catalog in sync with the configured music
root. Rebuild is a separate destructive administrative operation. The
release retains the single-process, trusted-LAN deployment model and the
existing behavior of losing active games on restart. Standalone preview
requires popups, and Firefox can require a manual Play action in a new
preview window. A stalled music filesystem can delay cooperative maintenance
cancellation and shutdown. Production database initialization and one-time
Android playlist conversion are proposed v1.0.0 work.

Administrative assets are **v41**. The Alembic head is
**`0012_scoring_snapshots`**.
