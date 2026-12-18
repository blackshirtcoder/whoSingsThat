# WST v1.0.0-rc.1 release notes

This first v1.0.0 release candidate uses Git tag `v1.0.0-rc.1` and Python
package version `1.0.0rc1`. The candidate is in source review. Artifact
verification, owner LAN acceptance, and production cutover follow in
Assignment H. See the [v0.3.0 release record](release-notes-v0.3.0.md) for
the preceding published release.

## Changes since v0.3.0

- **Presentation and sound.** Natural sorting applies to playlist and
  game presentation tables where defined. Administration uses consistent
  button and confirmation styles and clearer workflow labels. Portable
  playlist review has more room for names and paths. Five production
  notification and speaker-check sounds replace the earlier assets. The
  developer Audio Test page exercises the sound paths independently.
- **Gameplay and recovery.** Audit corrections cover reconnect and
  Songmaster takeover, WebSocket delivery and lifecycle, playback
  authorization, browser audio cancellation, scoring, and archive
  persistence. Catalog corrections improve path handling, persisted problem
  consistency, and maintenance responsiveness. Playlist size limits apply
  consistently across editing and import.
- **Database and installation.** A single production Alembic baseline and
  the standalone `wst-init-db` command establish and verify a new
  database with factory settings. The offline wheel installation and
  systemd deployment support a dedicated service account, internal
  SQLite storage, and guarded read-only service access to the music SSD.
  Repository tools support guarded NAS synchronization and safe SSD
  removal on Steve.
- **Legacy playlist migration.** The repository converter turns an Android
  inventory into portable playlist v1 JSON for review against a populated
  catalog. The production import of **WST Carol and Jamie** was accepted
  with all 961 songs resolved. The converter and the owner's inventory are
  separate from the runtime package.

## Candidate revisions

| Component | Revision |
| --- | --- |
| Python package, FastAPI application and OpenAPI `info.version` | `1.0.0rc1` |
| Administration and standalone preview assets | v49 |
| Production game assets | v33 |
| Audio Test entry point | v6 |
| Notification and speaker-check WAV assets | v2 |
| Alembic schema | `0001_wst_production_baseline` |

## Installation and compatibility

Use Python 3.14 or newer. For a checkout installation, run
`uv sync --locked` and follow the [local setup guide](../README.md#run-locally).
For an offline service installation use the verified Linux x86-64 glibc
bundle and the [maintainer installation procedure](development.md#install-the-runtime-package-and-unit-f2b).
Verify that the installed `whosingsthat` distribution and
`/openapi.json` both report `1.0.0rc1`.

For a fresh installation, run `wst-init-db /absolute/path/to/wst.sqlite3`
once as the account that will own the database. Use a writable parent on
an internal filesystem that supports hard links. The initializer refuses
an existing destination. It needs no music root. Configure
`WST_DATABASE_PATH` and `WST_MUSIC_ROOT` for startup and populate the
catalog using Reconcile Catalog. Import or create playlists afterwards.

The published v0.3.0 release uses the retired developmental chain through
`0012_scoring_snapshots`. The candidate refuses that chain and has no
in-place conversion for its database, including completed-game history.
Keep the old application, database, and backups together. For a fresh RC
installation, initialize at a separate path, reconcile the music library,
and review and import any playlists exported from the old installation.
Retain the old installation for access to its archives.

Steve's installed WST 0.3.0 build is the later post-release G2 build. Its
database already uses `0001_wst_production_baseline` and can be used by the
RC without initialization, schema migration, or catalog rebuild.

## Upgrade and rollback on Steve

Follow the [maintainer update and rollback procedure](development.md#update-or-roll-back-the-application)
after candidate approval. Schedule a graceful stop, verify a backup of
the stopped database, and retain the immediate predecessor environment,
its Python runtime, and the unit and configuration it needs. Keep any
older rollback environment and backups at their existing paths. Install
the verified offline bundle into a fresh environment at
`/opt/wst/venv`. Keep the production database, host configuration, music
files, SSD safeguards, and disabled-at-boot setting in place.

For scored owner acceptance, use a disposable copy of the production
database and verify the effective path before playing. Before production
start, stop the service, remove any temporary database override, and
verify the effective production path. After starting, verify version
reporting, service identity, mount and database settings, journal, LAN
access, graceful restart, and persistence.

To roll back, stop WST, set aside the candidate environment, and move the
immediate predecessor back to `/opt/wst/venv`. Restore any required
predecessor unit or environment files. On Steve the schema is shared, so
package rollback can retain the current database if it is healthy. If
database restoration is needed, preserve the current database and its
SQLite sidecars together, restore the verified pre-upgrade copy with
production ownership and permissions, then verify the restored service.
The backup represents the pre-cutover state and excludes later games.
For rollback from a separate fresh RC installation to the published
v0.3.0, use its retained database with the old application.

## Production readiness and known limitations

Assignments A–G, H1, and H2 are accepted and closed. The accepted H2
baseline is 1,360 Python tests, 145 JavaScript cases across 18 files, and
all 13 Firefox regression suites, with zero outstanding approved
application defects. The earlier physical acceptance covers production
sounds, guarded service and SSD operation, and the production playlist
import. H4 still requires a physical invitation scan and join, a scored
LAN game on the disposable database copy, and an Administration preview.
See [Assignment H](../PROJECT.md#assignment-h--production-acceptance-and-release-candidate).

- Run one server process on a trusted LAN. Administration is
  unauthenticated. Set `WST_PUBLIC_URL` to enable the invitation QR code.
  Steve uses `http://steve.local:8000/`.
- Active games are in memory and end on restart. Completed archives are
  persisted. Standalone preview requires popups and may need a manual
  Play action in Firefox.
- A missing or mismatched guarded SSD blocks service startup. Stalled
  filesystem I/O can delay cancellation and shutdown. Initializer
  recovery was tested for process interruption. Filesystem power-loss
  durability remains unverified.
- The existing 72-file formatting debt is deferred until after v1.0.0.

Successful cutover starts an open-ended owner production evaluation with
no predetermined duration. The feature freeze permits defect and usability
corrections and minor presentation refinements. Further RCs may be issued
as needed. Final v1.0.0 requires explicit acceptance by both the owner
and architect. New functionality is deferred until after v1.0.0.
