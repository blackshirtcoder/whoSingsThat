# WST-M05 and M05A — wxclock automated backup and restore acceptance

December 21, 2026. Charlie accepted M04. Its eight reviewed files were
committed separately in `1b18d2785d3952af6f1df33ced3f47d30e733bc2`
after 80 synchronization tests passed. M05 and M05A remain uncommitted.
Steve is still primary. No RC1 application or release artifact was modified.

Use the [recovery runbook](wxclock-recovery.md) for commands, scheduling,
failure handling and restoration. This record describes the
installation and the evidence for acceptance. Enabling production jobs
and replacing production data remain outside M05A.

## M05A decision and archive review

Charlie rejected encryption of WST database backups. He prefers
straightforward restoration independent of key availability. Both backup
classes now publish the local unencrypted .wst package byte for byte.
The first line is a JSON manifest, followed by LF and the raw SQLite
snapshot or deployment tar. Replication checks the remote bytes and
fully verifies the package before and after publication. The installed
utility has no legacy encrypted format support.

Before transition, the original NAS package decrypted to the exact
local M05 package. All 17 deployment members were verified, including
14 files matching the live host, the release revision, inner checksum
list and offline bundle. The environment held only paths, bind settings,
invitation URL and logging level. The other settings included host
addresses, firewall policy, filesystem identifiers and mount paths.
These are operational details already recorded in developer documentation.
A scan of 7,557 regular entries across the package and nested archives,
including 60 ZIP or wheel files and two tar archives, found no live
credentials, private keys or other material requiring separate handling.
Credential-shaped matches were public dependency examples and library
code. Three certificate bundles contained public CA certificates.
The former backup key was outside the archive.

CIFS projects chubbard:root 0755 on directories and files. Anyone with
read access can inspect the backups, including player names and history.
SHA-256 detects corruption. A local receipt also detects a replacement
with a rewritten manifest when the receipt is available. Without a
trusted comparison, an unkeyed digest cannot establish authenticity.
Review future inputs for secrets before capture. No NAS permissions,
mount settings or shared packages changed.

## Installed components

| Source | Installed path or purpose |
|---|---|
| [Backup command](../tools/wxclock_backup.py) | /usr/local/sbin/wst-backup |
| [Capacity and device settings](../deploy/wxclock/backup.json) | /etc/wst/backup.json |
| [Local unit](../deploy/wxclock/wst-backup.service) and [timer](../deploy/wxclock/wst-backup.timer) | Local snapshot at 04:00 Pacific |
| [Replication unit](../deploy/wxclock/wst-replicate.service) and [timer](../deploy/wxclock/wst-replicate.timer) | NAS at 04:15 Pacific, then four-hour retry checks |
| [Recovery instructions](wxclock-recovery.md) | /etc/wst/RECOVERY.md |

All four units live in /etc/systemd/system, root:root 0644. The commands
use system Python 3.14.4 and its standard SQLite interface (SQLite 3.46.1).
Both one-shot units have separate locks and private network namespaces,
strict filesystem protection, restricted capabilities and no service
startup dependencies. The local unit masks /mnt.
The replication unit masks /var/lib/wst and pins the verified CIFS
directory descriptor. Both timers use Persistent=yes. Unit verification
and calendar parsing passed. Installed command, configuration, runbook
and unit hashes matched repository files. The backup command SHA-256 is
`432be8611da631cb9fc316c0af2e73cb29a514828c18a4ba79a113ed470ca90c`.

## Automated tests

The [30 backup cases](../tests/test_wxclock_backup.py) build an isolated
schema from the frozen migration and use synthetic data. The development
environment now runs all cases with no skipped NAS tests. The independent
system Python run also passed all 30. Both synchronization suites passed
all 80 tests.

```bash
.venv/bin/python -m pytest -q tests/test_wxclock_backup.py tests/test_wxclock_startup.py tests/test_sync_music.py
/usr/bin/python3 -m pytest -c /dev/null -q tests/test_wxclock_backup.py
.venv/bin/ruff check tools/wxclock_backup.py tests/test_wxclock_backup.py
.venv/bin/ruff format --check tools/wxclock_backup.py tests/test_wxclock_backup.py
```

Coverage included a WAL commit during online copy, active writer
consistency, integrity and foreign-key failures, revision and schema
mismatch, absent or unsafe sources, deadline, interruption, corruption,
manifest and scope mismatch, pressure limits, concurrent jobs, missing
and wrong mounts, interrupted replication, catch-up, ten-date rotation,
independent restore and two-generation deployment rotation. The
deployment fixture created three distinct generations and suppressed
unchanged attempts. An injected CHECK violation exposed incomplete
verification on read-only SQLite connections. The private verification
copy now uses mode=rw plus query_only, with the original opened mode=ro.

## Installed job exercise

The production database was absent. An explicit snapshot attempt refused
and left it absent. The M05A trial used /run/wst-m05-691c7b1c8d52de36
with 0700 local directories, a disposable source and a separate hidden
subtree under NAS WST. Scope is checked in the manifest. Both permanent
database backup directories remained empty.

Runtime overrides masked the production paths and old key, selected the
trial, limited replication to database fixtures, shortened the intervals
and suppressed persistent test stamps. Twelve synthetic dates ran through
the installed capture method with the day substituted in memory. At
11:23:23 PST the timer produced the thirteenth snapshot during an open
uncommitted change. Restoration confirmed the committed settings.

At 11:23:28 replication failed with /mnt masked inside its namespace.
All thirteen copies remained pending. After removing the mount mask and
reloading systemd the timer retried automatically at 11:23:36. Verification
and rotation retained December 12–21 on both tiers with zero pending.
Every NAS package matched the corresponding local package byte for byte,
including the manifest and SQLite header. The shared mount stayed active.
The persistent Pacific schedules were verified by inspection. There was
no reboot or four-hour wait.

The isolated tmpfs reserve was 1 GiB. After key retirement an additional
restore attempt correctly refused insufficient free space while the
temporary offline reconstruction still occupied tmpfs. Removing that
completed reconstruction allowed both repeated restores to pass without
lowering any threshold. The permanent reserve remains 20 GiB.

## Restore evidence

The independent local and NAS restores each produced a 176,128-byte
snapshot. Their physical and logical hashes matched each other. The
logical identity also matched a direct inventory of the disposable
source. Every table, sequence, foreign key and integrity check passed.
The first NAS restore ran with all local database packages and receipts
withheld. Both restores were repeated after removing the old key.

| Check | SHA-256 |
|---|---|
| Closed SQLite file | `fb197a7cc3ef4d4e409bb9bbe07a849964eba4648e9974d9abe9592699bd51e2` |
| All 17 tables using M02 encoding | `f607f64c78a9f68ec03aae916f0b00c1684214a848d68773adf01c4c169d25f8` |

The fixture contained three actual wxclock MP3 references, two playlists,
three direct memberships, one child inclusion, remembered playback offset
12 with the selected playlist, factory and scoring settings, one completed
game, five participants, ten deck entries, an archived playlist and a
Songmaster event. The restored games ran independently in fresh private
network namespaces with loopback only, read-only local music and the
permanent runtime, database, backup and NAS paths masked.

Both recovered servers opened the disposable copies, returned the
catalog, settings and history, resolved three tracks from the composite,
and served 1,024-byte HTTP 206 ranges for all three selections. Each
WebSocket exercise established identity, created a game, selected the
playlist, enabled audio, started play, fetched authorized game media,
acknowledged preparation and ended the game. Both exercise copies then
had two archives, integrity ok and zero foreign-key violations.

## Deployment recovery

Both generations remain once per tier. Each package is 61,360,083 bytes
and each tar is 61,358,080 bytes. A second identical capture created no
duplicate. The M05A generation differs only in the backup utility, its
two services and RECOVERY.md. The historical predecessor preserves the
original files for reference. Use the current runbook and M05A backup
components for recovery of either generation.

| Generation | SHA-256 of entire .wst package | SHA-256 of restored tar |
|---|---|---|
| M05A `20261221T192242597010Z` | `cef5f54307dc2e5a4620eb2ad1362160967c16d00ff31ee233e4fd0d51ea23ff` | `ca55f5e9bfa06f05649179966089aa63a410f74a1a809a4bea104bb05f38b423` |
| M05 `20261221T190332774561Z` | `0adca653ad780742b7f5374ce6d859228c15cecaa29ee07e40ea881a9737b087` | `eede8cce39f401363565664e2a8eb383627312b8132929549cb8dd09d2e3fee8` |

The original encrypted NAS file remained in place while a verified
plaintext equivalent was staged. Both NAS generations were copied back
and independently restored using the runbook bootstrap with no local
backups, /etc/wst, permanent runtime, site packages or NAS access.
The M05A archive rebuilt the application for both database drills.
The offline bundle passed the outer digest, revision and 3,854 inner
checks. A fresh private CPython 3.14.10 environment installed all 58
applicable wheels and WST 1.0.0rc1 offline. Version and pip checks passed.

After successful restoration the staged predecessor atomically replaced
the encrypted object. Both local and both final NAS deployment restores
matched their respective independent extracts. Only then was the WST
key removed. Replication verified both generations again afterward.
No encrypted WST objects remain in the managed directories.

## Handoff

The trial, extracted copies, temporary runtime, overrides and
NAS fixtures were removed. The backup and replication services are static,
inactive and successful. Both timers are disabled and inactive. Status
reports two verified deployments, no pending uploads and the expected
absent database warnings. /var/lib/wst and both database tiers are empty.
Wxclock WST is disabled and inactive, MainPID 0, result success, port
8000 closed. Only the M04 music condition remains on the WST service.
The music check confirmed 5,183 recordings. The inventory manifest,
music utility and WST firewall configuration retained their hashes.

OTT, piClock and Health Daybook returned HTTP 200 before and after,
retaining PIDs 1807, 1799 and 1806 with zero restarts. SSH retained PID
1504. SFTP local service and timer activation times were unchanged and
the last sync exited successfully. Steve WST stayed active and enabled
at PID 8517. No production database was transferred. No M06 work began.
