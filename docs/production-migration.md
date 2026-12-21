# WST production migration from Steve to wxclock

**Complete December 21, 2026.** Charlie accepted production on wxclock.
Steve is stopped with automatic startup disabled and remains available
for [manual travel use](development.md#operate-the-service). The two
databases are independent. Do not synchronize or merge them.

Charlie accepted M01 and M02 on December 21, 2026. M02 documents the
approved architecture and implementation sequence. The [M03 record](wxclock-m03.md)
documents the prepared host and disposable acceptance. Charlie accepted
M03 and [M04 local music publication](wxclock-music.md). The
[M05A acceptance record](wxclock-m05.md) and
[recovery runbook](wxclock-recovery.md) cover the installed backup jobs.
Charlie accepted M05 and M05A. See the [M06 rehearsal record](wxclock-m06.md)
for the verified online snapshot, complete identity comparison and M07
activation procedure. RC1 opened the isolated working copy at the existing
Alembic head. All M02 groups and both post-shutdown file hashes matched.
M08 used a fresh production snapshot. Neither rehearsal copy was used.
Charlie accepted M06 and [M07 integrated acceptance](wxclock-m07.md).
The M07 record distinguishes rehearsal boot from permanent startup and
Steve's Tailscale route from an external shared account.
See the [M08 production record](wxclock-m08.md) for current access,
database and recovery evidence. The earlier assignments below document
the deployment decisions and acceptance gates. RC1 remains under
evaluation. Refer any necessary application change to Charlie before coding.

## Accepted release and host layout

Keep annotated tag `v1.0.0-rc.1`, Python package `1.0.0rc1`, source
`ba05022cddff4719cc2ddf14e0c375561a886f5c`. The H closeout commit
`b9724b4d9b8c6a74af3414a8ca29e1816ab66c61` changes only PROJECT.md.
The accepted artifacts on Steve are in the ignored, local directory
`build/v1.0.0-rc.1-ba05022.jilc4d/`. A checkout alone cannot recover them.

| Artifact | SHA-256 |
|---|---|
| whosingsthat-1.0.0rc1-linux-x86_64-offline.tar.gz | `5704c27eba89e163b608836397a46fb860338d7d661ff89c7daca682f3af95f9` |
| whosingsthat-1.0.0rc1-py3-none-any.whl | `dde8415ae113f323d794862e9d0f0ccfa098b6ca1d7ef7573e0b00da698613db` |
| whosingsthat-1.0.0rc1.tar.gz | `d4aa940a68d03770c6224769cb74113c64d8f12147cb2058e1dd5b1319248321` |
| Bundled runtime-requirements.txt | `7ab3269e33e3305db0185473f5424f5c4577164c75ebd0283433e82ed31a6c46` |

M02 checked the outer manifest and all 3,854 inner manifest entries in
memory. All 112 wheel resources matched installed and checkout files.
All 58 Linux wheels matched the locked hashes, export and installed versions.
Two other export pins apply only to Windows and Emscripten. Steve's private
CPython 3.14.10 executable matches the bundle. Runtime differences were
264 absent or different bytecode caches and one sysconfig file differing
only by its build prefix. Use the verified archive for the target.

wxclock has Ubuntu 26.04.1 x86-64, glibc 2.43, the x86-64 loader,
system Python 3.14.4, rsync 3.5.2 and about 598 GiB free on internal
ext4. These checks support the Linux glibc 2.35 build. Verify the actual
offline installation, dependencies and startup in M03.

| Target | Required arrangement |
|---|---|
| `/opt/wst/python`, `/opt/wst/venv` | Root-managed private runtime and locked environment, no service writes |
| `/etc/wst/wst.conf` | Root-only configuration, mode 0600 |
| `/etc/systemd/system/wst.service` | Dedicated non-login wst:wst, one worker, journald, restrictive Steve hardening and umask 0077 |
| `/var/lib/wst/wst.sqlite3` | Local wst:wst database 0600 in directory 0700, writable for SQLite sidecars |
| `/srv/wst/music` | Administrator-published local directories, service read and traverse only, additionally read-only in the unit |
| `/var/backups/wst` | Private backup storage outside application write access |

Replace Steve's SSD device dependencies, assertions and UUID setting in the
target configuration only. Keep the separate operator workflow on Steve.
No NAS mount dependency belongs in WST startup or local database backup.
Use TCP 8000 on the LAN and for authorized Tailscale clients. Validate a
WST-only allowlist for local, trusted LAN and approved tailnet sources before
opening the listener. Deny other paths including unintended IPv6 exposure.
Administration has no login. Test both allowed and denied access. Verify
the actual wired interface and address at deployment. Use
`http://wxclock.local:8000/` for LAN invitations after phone testing and
verify a separate reachable tailnet address. Do not assume mDNS crosses networks.

## Manual music publication

Synology remains authoritative. Use the existing CIFS share
`//synology01/syn01` at `/mnt/synology01` and source
`/mnt/synology01/audio/Music`. Keep these exact subtrees under the local
root, including spelling, spaces, case and relative structure.

| Selection | M01 MP3s |
|---|---:|
| BigBand & Jazz (mine) | 999 |
| Ragtime | 83 |
| Rock | 4,101 |

The selected MP3s total 45,974,022,371 bytes. The wider source contains
7,422 additional MP3 paths, including 825 with an existing WST fingerprint.
Never expose the whole NAS tree to automatic discovery. WST uses relative
paths and stable integer IDs. No path edits are required.

Steve's `~/sync-music ~/music-sync.json` previews changes. Adding
`--apply` updates `/mnt/extreme-ssd/WST Music` on exFAT UUID `14FC-C1C5`.
Leave the link, configuration, script and SSD unchanged. The
[Steve guide](development.md#synchronize-production-music-from-the-nas)
describes the existing invocation. The script validates all selections,
pins directory descriptors, checks CIFS source and destination identity,
rejects symlink components and nested mounts, locks the destination mount,
and checks mount identities around each rsync call. It uses size and
whole-second mtime comparisons, recursion, preserved times, filesystem
boundaries and per-folder delete-after. An empty but accessible directory
can pass validation. A late failure can leave earlier folders changed.
Same-size, same-time replacements can escape detection.

### wxclock adaptation for M04

See the [M04 operational procedure](wxclock-music.md) for the implemented
workflow, startup gate and recovery. The design requirements follow.

Use an administrator-only, unscheduled command. Reuse the validation,
descriptor handling, reporting and rsync logic in a separately reviewed
target tool. Replace exFAT and SSD checks with a pinned, dedicated local
parent on the expected internal filesystem. Reject symlinks, nested mounts,
overlapping roots, unexpected destinations and concurrent publishers.
Do not lock the entire root filesystem. Never synchronize into the active tree.

1. Preview all three selections. Require the expected CIFS source, mount
   identity and root, readable nonempty selections and complete traversal.
   Compare a sorted inventory with the last accepted manifest. For initial
   publication require exact catalog paths, sizes and recording fingerprints.
   Fail on missing, unreadable or unexpected music during migration.
2. For later refreshes, require explicit review of additions, removals,
   renames and replacements against the accepted inventory. Refuse unapproved
   differences even if counts match. Bind approval to the precise preview.
   Require a stable source during the run. Never infer intentional deletion
   from a smaller source. Use content checksums to catch same-size edits.
3. Check free space for the active, staged and retained copies plus database
   and backup headroom. Build a fresh, isolated sibling on the same filesystem.
   No live deletion pass is needed. Abort on errors, source changes, mount
   changes or interruption. Compare complete before/after source manifests
   and staged content, including paths, sizes and file checksums. Check
   service readability and absence of write access. Store the accepted
   manifest outside the service's writable area.
4. Stage while the old tree remains usable. For publication arrange an
   idle maintenance window with no game or catalog operation. Gracefully
   stop only wxclock WST. Interlock startup with publication, including
   reboot after interruption. Exchange the verified sibling and active
   directory atomically on the same filesystem where supported. Retain
   the prior generation for rollback. Validate the new tree before starting
   WST. On failure restore the known-good tree and matching manifest.
   Rehearse interruption at each boundary using disposable trees.
5. Require a service startup check for an approved complete local tree,
   correct filesystem, three selections, paths, sizes and permissions.
   Reject missing, empty, partial or unapproved generations. Keep staging
   and prior copies outside the scan root. Exclude other writers while
   WST runs. Publication must never invoke catalog maintenance.

RC1 accepts an accessible empty directory as a valid discovery result.
The existing volume guard requires an exFAT block device. A protected,
stable local tree, startup validation and controlled offline publication
avoid a new application dependency on the NAS. Test those controls before
considering application changes. If an uncontrolled partial tree can reach
maintenance, block acceptance and obtain approval for additional protection.

## Database preservation

Use the SQLite online backup API with a read-only source and a new private
local destination. Bound retries and check completion. Close and independently
verify the snapshot, revision, integrity, foreign keys, counts and identity
digests before publishing it. Hash the closed snapshot and verify the hash
after transfer. Never copy a live SQLite file as an ordinary file. Never
initialize, rebuild, persist reconciliation, remap, merge or import into
the migration database. Preserve settings, history, sequences and all
relationships. A game in memory cannot be migrated.

Record a fresh baseline at cutover after pausing new games, administrative
changes and other writers. Compare the snapshot and target against that
baseline. Investigate every difference. Preserve later legitimate activity.
After cutover Steve and wxclock have independent databases with no
synchronization in either direction.

### M02 source baseline, December 21, 2026

Privileged inspection on Steve confirmed that the running process held
`/var/lib/wst/wst.sqlite3` open. All seven effective WST settings and
the root-owned 0600 environment file matched `deploy/wst.conf`. The service
sees the SSD read-only. SQLite 3.53.1 opened the database as wst using
`mode=ro`, query-only access, memory temporary storage and an explicit
read transaction. Two independent reads agreed. The file was 2,007,040
bytes, wst:wst 0600 in a 0700 directory, without journal, WAL or SHM
sidecars at inspection. Journal mode was DELETE. The only Alembic revision
was `0001_wst_production_baseline`. Integrity returned only `ok` and
foreign-key checking returned zero rows.

| Table | Rows |
|---|---:|
| alembic_version | 1 |
| catalog_maintenance_state | 1 |
| catalog_problem_paths | 0 |
| catalog_problem_tracks | 0 |
| catalog_problems | 0 |
| completed_game_deck_entries | 961 |
| completed_game_participants | 1 |
| completed_game_playlists | 1 |
| completed_game_songmaster_events | 4 |
| completed_games | 1 |
| playback_preferences | 2 |
| playlist_inclusions | 0 |
| playlist_tracks | 961 |
| playlists | 1 |
| scoring_configuration | 1 |
| sqlite_sequence | 1 |
| tracks | 5,183 |

The only sequence was `tracks = 5183`. There was no sequence entry for
`catalog_problems`. The archived deck contained 79 completed and 882
unplayed entries. The four Songmaster event rows were previously uncounted.
M01's counts, song IDs, direct membership IDs, paths, sizes and creation
times agree. No discrepancy was identified. The later archive relative to
the Assignment G record was already present in M01.

All 5,183 persisted fingerprints were present, distinct and reproducible
with RC1's `recording_fingerprint`. Fresh selected NAS path and size checks,
filename metadata and Mutagen MPEG duration reads agreed with all catalog
components. The track ID, path and fingerprint digest was identical for
the database and the independently observed NAS metadata. This does not
establish byte equality of audio files.

### Repeatable logical comparison

Use the same CPython 3.14.10 SQLite value types without ORM conversions.
Define J as Python `json.dumps(value, ensure_ascii=False, separators=(",", ":"), sort_keys=True, allow_nan=False)`.
Hash J encoded as UTF-8 with SHA-256, without a newline. In a single
read transaction, for each table read all columns in `SELECT *` order.
Sort rows lexicographically by J(row), retaining duplicates. For a group
hash the object mapping each exact table name to the two-element array
`[column_names_in_order, sorted_rows]`. Keep JSON-valued SQL text as text.
Include table names even for empty tables. The full group covers every
table from `sqlite_schema` with type `table`, including `sqlite_sequence`.
The final three comparisons below hash arrays of rows directly, without
the table wrapper. Order by numeric track ID for the first two arrays
and by exact relative path for the third.

| Input | M02 SHA-256 |
|---|---|
| All tables | `9d860b19a1e5c111a23bdee242af4f7762712014f3544e9ac34807d52c23dfb3` |
| tracks | `55c923356a6aa552670d15b991ff1e87164cbe45979653dd82c3010b13352fdf` |
| playlists | `4803262c700ae5e38235f69175b90ba6fc3cc4531c9c0e084f2dc0f5b019eaa5` |
| playlist_tracks | `5c537d324b7feb80bc9cb5680be9968f2f5328033590386b1083ab88228aa0ad` |
| playlist_inclusions | `c72dbff2476ad246b57578e24258a72b10e7743c6473d00f6b854282c4ac25bd` |
| playback_preferences and scoring_configuration | `3f3467141dfd3a02e8607fec3df30052b4d397088fc2b432f412c202327a2159` |
| All tables beginning with `completed_` | `42ae89702aba65c1d15a8e02d7ea9a962b17819e446798126eb715c1c2d497a2` |
| All tables beginning with `catalog_` | `fea9d316d5a7949a032ff29433cd2d30466806090ddf4b19ad61eb6fa144209f` |
| [track_id, relative_path, fingerprint] | `b5badcec9f6cad00aa744f268e100f5c087a543b5d829bfafcb38f9de6a999b6` |
| [track_id, relative_path, created_at] | `55bdc704abbcfe5e4ff62409091eaa29362c311a861a3ae9b441f5350faf96dd` |
| [relative_path, file_size_bytes] | `72283f52087a058ff6f26e3b3e6a141ebd16f576588b1b97c1aae1cff3622348` |

Recheck both direct and resolved IDs for WST Carol and Jamie. M01 and M02
agree on the 961 direct IDs. SHA-256 of ascending decimal IDs joined by
commas without spaces or a final newline is
`b4e30dfd7da1b50493a12f230a24c94fd39f2313552e44227133a39d85acb27a`.
For all track IDs the same method gives
`b13f4017bec010872640a1a0d32bca1e3cdb45c2c705edadc81e4c79e4493b4a`.
These logical comparisons complement the file checksum of a closed
snapshot and independent schema and integrity checks.

## Approved backup policy for M05 and M05A

| Operation | Pacific time | Retention |
|---|---|---|
| Verified local online database snapshot | Daily 04:00 | Ten successful daily snapshots |
| Replicate verified snapshots to `/mnt/synology01/Other/backups/WST` | Daily 04:15, retry unsuccessful replication about every four hours | Ten successful daily snapshots |
| Separate deployment and configuration archive | Before changes and at acceptance | Current accepted release and immediate predecessor |

Use persistent systemd timers with `America/Los_Angeles`, independent
WST jobs, locks and journals. Reuse the operational pattern of verified
staging, manifests and publication. Do not depend on another application's
scripts, jobs, locks or retention. M05 created the WST-specific directories.
In M05A Charlie rejected backup encryption for the database to keep
recovery straightforward and independent of keys. Deployment inspection
found no operational secrets. Both tiers now store identical plaintext
packages for both classes. CIFS projects readable modes. Readers can see
backup contents. Verify packages against independent trusted checksums
and review all deployment inputs before capture. Exclude secrets and
consult Charlie if sensitive material is required. No key is needed.
M08 enabled both persistent timers after verifying the production
database, replication and independent restores. Keep them enabled.

Keep database and deployment archives separately protected locally and on
the NAS. Include the runtime, offline bundle, hashes, configuration, units,
access policy, music selection and publication configuration, backup jobs
and restoration instructions. Retain predecessor recovery material even
when the previous release used another host. Verify compatibility before
any downgrade. Keep secrets out of manifests and logs and restrict archive
access. Use a separate replication identity or confined process. WST
requires no NAS write permission.

Local backup must proceed with the NAS absent or replication stalled.
Publish only fully verified snapshots. Pin pending snapshots outside
ordinary rotation until a verified remote copy exists. Validate the
expected CIFS mount and destination before writing, then stage, reread,
check hashes and publish on the NAS. Catch up oldest pending dates first,
handle duplicate attempts safely, and verify the latest required day.
Never write into a local mount placeholder. Rotate each tier only after
successful verification, retaining ten distinct successful dates there.
Pending local dates may temporarily exceed ten. Reserve disk headroom
for SQLite, monitor pending bytes, oldest pending date and free space,
and alert before exhaustion. Escalate to the operator if capacity becomes
unsafe. Never silently prune pending or last-known-good recovery data.
Log dates, counts, results, checksums and failures. Report missed runs,
verification failures, replication lag and capacity alarms to Charlie.

### Restore acceptance

Independently restore one local and one NAS snapshot into isolated local
directories. Verify manifests and checksums, revision, integrity, foreign
keys, identity digests, sequences and history. Recover the matching release
and configuration with isolated database and network settings. Confirm the
effective path before startup. Exercise playlist resolution, preview,
history and a disposable game. Record both results. A production restore
requires Charlie's approval, a graceful WST stop, preservation of the
displaced database with sidecars, correct permissions, no stale sidecars
at the restore path, and post-start verification before reopening access.

## Implementation assignments and acceptance gates

Each phase requires separate implementation authorization. Record evidence
and resolve failures before advancing. Never interrupt the shared NAS mount.

| Phase | Work and exit criteria |
|---|---|
| M03 — Prepare wxclock | Verify release hashes again, install the private runtime and locked bundle, check dependencies, system service confinement, protected directories, TCP 8000 rules and one-worker startup with disposable data. Confirm existing services remain available. Keep production access closed until ready. |
| M04 — Publish local music | Review the separate manual tool and startup checks. Test fault cases on fixtures before the first approved transfer. Validate the three selections against the source database. Test service reads and denied writes, interrupted staging, rollback, restart and the 961-song selection latency. No catalog changes. |
| M05 — Backups and restoration | Implement the approved policy on isolated data first. Demonstrate ten-date retention at both tiers, pending protection, independent local backups, failed replication, automatic catch-up, capacity alerts, corrupt backup rejection and both restore paths. |
| M05A — Key-independent recovery | Inspect deployment contents, verify unencrypted replacements and restore both classes before retiring the previous mechanism. Recheck retention, outage retry and identity preservation. |
| M06 — Migration rehearsal | Take an authorized online snapshot, transfer securely and verify a disposable local copy. Compare every table, sequence, fingerprint and direct and resolved membership set. Confirm RC1 opens without migration. Keep the rehearsal separate from production. |
| M07 — Integrated acceptance | Use a disposable copy for scored play. Test LAN QR join, authorized Tailscale and denied access, desktop and phone browsers, WebSockets, audio, buzz, reveal, scoring, reconnect, history and administration preview. Test normal reboot in an approved host window, local-only operation and recovery drills. Verify OTT, piClock, health tracker and SFTP before and after. |
| M08 — Production cutover | Obtain approval and a quiet window. Take and verify a fresh snapshot, compare source and destination, remove rehearsal overrides, confirm permanent paths, start wxclock and validate network, playback, history, backup and boot behavior. Obtain final acceptance before disabling automatic WST startup on Steve. Preserve manual travel operation and verify it without enabling startup. |

Simulate NAS unavailability only within disposable WST fixtures or isolated
WST process views. Demonstrate a cold start and a complete scored game
using local music while the NAS is hidden. Repeat loss during gameplay.
Check that missing or wrong mounts, incomplete or changing sources, failed
rsync, disk exhaustion and concurrent attempts never alter the published
mirror. Confirm the local snapshot succeeds, replication queues and retries,
and catch-up verifies copies after access returns. No test may unmount the
shared share, change another service or manipulate host-wide connectivity.

Before cutover, a failed gate leaves Steve primary. During cutover, close
wxclock access and preserve its evidence if validation fails. Return users
to Steve's retained installation. After new writes on wxclock, preserve
both databases and obtain Charlie's decision on the recovery point before
any replacement. Never merge or automatically copy changes back. Keep
Steve's original unit, runtime, SSD protections, sync configuration and
manual `sudo systemctl start wst.service` workflow.

## Deferred operations after WST migration

Charlie deferred these three OTT tasks until WST migration is complete.
Do not change OTT during M02–M08.

- Correct the stale firewall interface and LAN address for the wired host.
- Reduce local and NAS database retention to ten daily snapshots each.
- Explicitly verify that both tiers of OTT backups are unencrypted.
