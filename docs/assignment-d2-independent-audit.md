# Assignment D2 audit report

**Baseline:** `43e9572e3f3af7226cc517da3f93f7069f68bcc9`
**Disposition:** Seven reproduced findings. Five medium severity and two low severity.
**Verification:** 1,237 Python tests and 130 JavaScript tests passed.
**Elapsed:** Approximately 7 minutes 15 seconds.

The most consequential findings affect recovery from interrupted legacy migrations and the ability to restore a large playlist export after Rebuild Catalog. An independent process-interruption test confirmed that Rebuild itself rolls back its destructive writes in both SQLite DELETE and WAL journal modes.

The audit evaluated the implementation and existing tests against the approved rules for track identity, playlist composition, archive persistence, catalog maintenance, and installation settings. It also accounted for the v1.0.0 roadmap and the accepted D1 corrections. [PROJECT.md architecture](/home/chubbard/code/whoSingsThat/PROJECT.md:72) · [v1.0.0 roadmap](/home/chubbard/code/whoSingsThat/PROJECT.md:9119) · [D1 closeout](/home/chubbard/code/whoSingsThat/PROJECT.md:10415)

## Actionable findings

### D2-01 — Interrupted legacy migrations can leave the database unable to upgrade

**Medium.** A failed revision can leave schema debris that blocks subsequent startup even after the original failure is removed. This affects upgrades through the older developmental revisions.

- **Root cause.** The online environment uses SQLite legacy transaction control. Revisions `0004`, `0005`, and `0007` issue their first DDL before a physical SQLite transaction starts. When revision stamping fails, the later transactional work rolls back while the initial table creation survives. [Alembic environment](/home/chubbard/code/whoSingsThat/src/who_sings_that/database/migrations/env.py:49) · [0004](/home/chubbard/code/whoSingsThat/src/who_sings_that/database/migrations/versions/0004_playback_preferences.py:12) · [0005](/home/chubbard/code/whoSingsThat/src/who_sings_that/database/migrations/versions/0005_unstarted_game_history.py:11) · [0007](/home/chubbard/code/whoSingsThat/src/who_sings_that/database/migrations/versions/0007_scoring_configuration.py:12)
- **Reproduction and impact.** Initialize a disposable database to each predecessor revision. Add a `BEFORE UPDATE` trigger on `alembic_version` that aborts the target stamp, run the upgrade, remove the trigger, and retry. The first attempts retained their predecessor stamps but left an empty `playback_preferences` table, `_alembic_tmp_completed_games`, and `scoring_configuration`, respectively. Every retry failed with “table already exists.” The same injection at `0012` preserved the entire dump and allowed a retry.
- **Correction and regression coverage.** Apply the established explicit SQLite transaction pattern before the first DDL in affected legacy revisions still supported for upgrade. Inject a stamp failure at each boundary and verify unchanged schema, data, sequence values and revision, followed by a successful retry. Carry that recovery test into the approved Assignment E initializer work.

### D2-02 — Assisted relocation leaves a fingerprint conflict that still describes a missing owner

**Medium.** A successful assisted operation can leave the Catalog Problems worklist with false current facts and obsolete resolution guidance.

- **Root cause.** Analysis deliberately allows an ambiguous relocation and a fingerprint conflict to coexist. The relocation writer deletes the relocation problem and inserts a duplicate problem. It leaves the associated conflict’s stored path, health, and assistance facts unchanged. [Reconciliation analysis](/home/chubbard/code/whoSingsThat/src/who_sings_that/catalog/reconciliation_analysis.py:407) · [Conflict facts](/home/chubbard/code/whoSingsThat/src/who_sings_that/catalog/reconciliation_analysis.py:753) · [Assisted writer](/home/chubbard/code/whoSingsThat/src/who_sings_that/application/catalog_mutations.py:428)
- **Reproduction and impact.** Catalog two ID3-tagged synthetic files at `owner.mp3` and `other.mp3` with different artist tags. Remove the owner, put copies of its original bytes at `copy1.mp3` and `copy2.mp3`, and overwrite `other.mp3` with those same bytes. Reconcile, then resolve the ambiguous relocation to `copy1.mp3`. The owner’s track ID moved to `copy1.mp3` and became valid. The new duplicate problem was present, but the fingerprint conflict still said “A retained fingerprint owner is missing” and retained its pre-relocation facts. The fingerprint claim still warrants a conflict. Its persisted explanation no longer describes the catalog.
- **Correction and regression coverage.** Include overlapping conflicts in the relocation precondition and refresh their affected facts and eligibility in the same transaction. Keep unresolved claims and unrelated problem identities. Cover the combined case, a stale confirmation, and rollback after the track update. Verify preservation of the owner’s ID, Date Added, memberships, and last comprehensive maintenance timestamp.

### D2-03 — Export All can produce a playlist file WST refuses to import

**Medium.** An operator can receive a successful download, rely on it before a destructive rebuild, and discover during recovery that WST rejects the file.

- **Root cause.** Export serializes the entire selected dependency closure without checking the finished byte count. Import enforces the approved 32 MiB limit on playlist JSON. Rebuild offers the same Export All as a preservation option. [Export serialization](/home/chubbard/code/whoSingsThat/src/who_sings_that/database/portable_playlists.py:255) · [Import limit](/home/chubbard/code/whoSingsThat/src/who_sings_that/database/portable_playlists.py:139) · [Export endpoint](/home/chubbard/code/whoSingsThat/src/who_sings_that/web/admin.py:573) · [Rebuild confirmation contract](/home/chubbard/code/whoSingsThat/PROJECT.md:6934)
- **Reproduction and impact.** Save 33 playlists with valid 1 MiB descriptions. `GET /api/admin/playlists/export-all` returned HTTP 200 with **34,606,664 bytes**. Uploading that exact file to `POST /api/admin/playlists/import-review` returned HTTP 413. Exporting one selected playlist remained importable.
- **Correction and regression coverage.** Check the serialized UTF-8 size before reporting export success. Explain when smaller selections can fit and account for their child dependencies. Preserve the approved import limit. Cover the byte boundary, including multibyte text, both export endpoints, and the failure feedback from Rebuild’s export action.

### D2-04 — Discovery catalogs valid Linux filenames that preview rejects

**Medium.** The catalog can advertise a healthy song whose existing file WST cannot serve. The mismatch also affects workflows that use the same path resolver.

- **Root cause.** Discovery and database update accept native POSIX relative paths. Media resolution additionally rejects strings that `PureWindowsPath` interprets as having a drive, even on Linux. [Discovery](/home/chubbard/code/whoSingsThat/src/who_sings_that/catalog/reconciliation_discovery.py:196) · [Catalog path persistence](/home/chubbard/code/whoSingsThat/src/who_sings_that/catalog/reconciliation_update.py:166) · [Media path resolver](/home/chubbard/code/whoSingsThat/src/who_sings_that/catalog/media_paths.py:8)
- **Reproduction and impact.** Put a readable synthetic MP3 named `C:Artist - Song.mp3` in a Linux music root and reconcile. The catalog API returned `media_status: "valid"` with the exact relative path. The same track’s `/api/admin/catalog/{track_id}/media` endpoint returned HTTP 404 with `media_unavailable`.
- **Correction and regression coverage.** Apply a consistent platform-aware path contract from Discovery through media delivery. Preserve valid POSIX filename spelling and existing root containment and traversal checks. Reconcile and preview the example, verify its identity on a second reconciliation, and retain rejection tests for paths outside the configured root.

### D2-05 — A single non-UTF-8 filename aborts catalog maintenance at the write boundary

**Medium.** An ordinary file copied from a byte-oriented filesystem can block maintenance for the whole collection. The existing transaction protects stored data, but the operator gets a late failure with little guidance.

- **Root cause.** On Linux, enumeration can return surrogate-escaped names for filenames containing undecodable bytes. Discovery carries the name through as an ordinary recording observation. The catalog writer checks path shape and NUL, then passes the string to SQLite text binding without validating UTF-8 encodability. [Enumeration and observation](/home/chubbard/code/whoSingsThat/src/who_sings_that/catalog/reconciliation_discovery.py:236) · [Catalog writer](/home/chubbard/code/whoSingsThat/src/who_sings_that/catalog/reconciliation_update.py:142) · [Reconciliation failure status](/home/chubbard/code/whoSingsThat/src/who_sings_that/application/maintenance.py:425)
- **Reproduction and impact.** Add a readable synthetic MP3 with the raw filename `b"Artist - bad\xff.mp3"` to a Linux root with an existing catalog. Reconcile. SQLite binding raised `UnicodeEncodeError` for `\udcff`, and the previous catalog remained intact. The observed failure was whole-operation rollback, with unrelated maintenance blocked until the filename is addressed.
- **Correction and regression coverage.** Detect an unrepresentable filename during Discovery and report its escaped relative path with a rename diagnostic before Database Update. Preserve prior catalog state when the complete inventory cannot be represented. Cover a mixed library with one such filename, no persistent changes on failure, and successful retry after renaming it.

### D2-06 — Legacy direct playlist helpers have inconsistent concurrent behavior

**Low.** The affected entry points are Python helpers. Administrative composition edits already use explicit read snapshots and conditional writes with writer intent. Uniqueness and foreign-key enforcement protected the stored data in both probes.

- **Root cause.** `add_tracks_to_playlist()` reads existing memberships before taking writer intent. `get_playlist_tracks()` checks playlist existence separately from reading tracks, with no physical SQLite read transaction spanning both statements. [Direct write](/home/chubbard/code/whoSingsThat/src/who_sings_that/database/playlists.py:270) · [Direct read](/home/chubbard/code/whoSingsThat/src/who_sings_that/database/playlists.py:325) · [Administrative composition writer](/home/chubbard/code/whoSingsThat/src/who_sings_that/database/playlist_composition.py:590)
- **Reproduction and impact.** Synchronize two helper calls after their membership preflight and have both add the same existing track. One succeeded, and the other raised a raw uniqueness `IntegrityError` despite the helper’s idempotent-add contract. SQLite retained one membership. In a separate probe, commit deletion of a nonempty playlist between the getter’s existence check and track query. It returned `()`. An uninterrupted read before deletion returned the track, and a subsequent read raised `PlaylistNotFoundError`.
- **Correction and regression coverage.** Reserve writer intent before the add preflight and read playlist existence and membership in one SQLite snapshot. Cover two simultaneous adds and a deletion between the getter’s reads. Require the documented result in each case.

### D2-07 — Completed-game commit markers accumulate after Close Game

**Low.** The retained object per game is small, but memory grows for the life of the server with no further use for closed-game markers.

- **Root cause.** Successful archival adds the UUID to a controller-wide set. Close Game uses the set to guard teardown, then leaves the UUID in it after closing the game. [Controller state](/home/chubbard/code/whoSingsThat/src/who_sings_that/application/controller.py:343) · [Close Game](/home/chubbard/code/whoSingsThat/src/who_sings_that/application/controller.py:960) · [Archive success](/home/chubbard/code/whoSingsThat/src/who_sings_that/application/controller.py:1515)
- **Reproduction and impact.** Complete and close five games through the controller FIFO. After each close the retained set size was `1, 2, 3, 4, 5`. The controller was in `NO_GAME` after the final close and all five durable archives remained readable.
- **Correction and regression coverage.** Discard the marker after successful close or scope it to the retained game. Exercise repeated completion and closure, refused close, archive failure and retry, and successful close without a redundant archive write.

## Coverage and verification

| Area | Evidence |
|---|---|
| Database integrity and lifecycle | Fresh migration reached `0012_scoring_snapshots`, with 15 application tables plus `alembic_version`. Alembic metadata comparison reported no differences with server-default comparison enabled. All 19 named checks matched the model inventory. Two simultaneous application connections reported `foreign_keys=1`. `foreign_key_check` was empty and `integrity_check` returned `ok`. Verified the remembered and factory playback seeds, scoring singleton, and initial maintenance row. Existing upgrade tests exercised retained catalog, playlist, settings, history, and sequence data. |
| Catalog and resource management | Reviewed discovery and metadata fallback, path-first matching, fingerprint ownership, Catalog Problems, destructive confirmation, the cancellation gate, worker reservation and shutdown, and transaction cleanup. Existing tests cover lock contention, reader isolation, stale preconditions, cancellation, rollback and cleanup failure. Independently terminated a rebuild process immediately after `DELETE FROM tracks` and before commit, once in DELETE and once in WAL mode. Reopening recovered an identical dump including sequence values. Retry allocated a fresh track ID and preserved the archive. |
| Playlists | Reviewed direct and inherited membership, iterative resolution, cycle checks under writer intent, conditional Save and Delete, export dependency closure, import name conflicts, and missing or ambiguous match handling. Existing tests cover reciprocal or stale edits, snapshot isolation, and rollback during replacement import. Independently exercised the legacy concurrency and export failures above. |
| History and settings | Reviewed atomic archive insertion, canonical-hash retry, immutable scoring and playback snapshots, historical independence, and failed-write guards through Close Game. Independently persisted a late joiner, a departed scorer, and the replacement on the scorer’s browser. The archived award and buzzer reference remained attached to the departed participant. The full suite passed the D1 playback bounds, recoverable history binding failure, database availability failure, and exact scoring regressions. |

**Verification environment.** Python 3.14.10 with SQLite 3.53.1 passed **1,237 tests in 221.85 seconds**. Node.js 22.23.3 passed **130 tests across 18 files**. The initial sandboxed Python run stalled because the sandbox denied the Unix socket wake-up used by the test client. The completed run used isolated paths with that restriction lifted. The checkout declares v0.3.0, while its existing editable environment still carries v0.2.0 package metadata. A wheel built from a temporary copy of the audited commit reported **v0.3.0** for both package and FastAPI application metadata. Source asset checks matched Administration **v46**, Production **v31**, Audio Test **v3**, and sound **v2**.

## Non-actionable observations and limits

- **Assignment E.** Consolidation and the standalone initializer remain approved roadmap work. Use the verified developmental-head schema and seeds as comparison inputs. Include the existing native DDL and data-dependent migration behavior when planning the cutover. The audit finding concerns interrupted legacy upgrades supported today.
- **Approved boundaries.** A readable empty root is valid for a confirmed rebuild. Fingerprints are recording-equivalence heuristics. Filesystem checks are best effort, with a stable collection expected during maintenance. Cooperative cancellation waits for blocked filesystem calls to return, and the supported deployment uses one server process. Direct SQL can create indirect playlist cycles outside the validated composition writers.
- **Retention and maintainability.** Completed history has intentional indefinite retention. The older Python `list_completed_games()` uses a per-game participant query, while the administration listing uses set-based reads. No representative history-volume performance regression was demonstrated.
- **Checks that cleared.** Tested database filenames containing spaces, `%`, `?`, and `#` initialized at the requested location. Neither the process-interruption probes nor the normal archive retry tests reproduced partial committed state. Every actionable finding above was reproduced. Browser visual acceptance, real NAS behavior, filesystem power-loss guarantees, and production-scale capacity were outside this audit’s verification.

**Final Git and data status.** `master` and the local `origin/master` ref matched at `43e9572`, with zero commits ahead or behind. The working tree and index were clean. The development database and both retained backups matched their starting SHA-256 hashes. Existing music collections were outside the fixtures. All probes and build outputs stayed under `/tmp`.
