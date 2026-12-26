# WST-M06 — Database migration rehearsal

Charlie accepted M05 and M05A. Their implementation, tests, units and
documentation are checkpointed at `c405374573cf797149f764a3ea5edf71398b70e1`.
Steve remains primary. M07 and M08 need separate authorization.

## Verification results — December 21, 2026

**Passed.** Steve remained primary and running during the online copy.
The privileged session confirmed PID 8517's effective database path and
open descriptor at `/var/lib/wst/wst.sqlite3`, wst:wst 0600, 2,007,040
bytes. No SQLite sidecars were present. RC1 used CPython 3.14.10 and
SQLite 3.53.1. Both hosts passed the RC1 baseline schema checks with
the sole Alembic head `0001_wst_production_baseline` and DELETE mode.
Integrity returned only `ok`. Foreign-key checks returned zero rows.

At 11:54:07 PST the source audit and SQLite online backup shared a
single explicit read transaction opened as wst with mode=ro and
query_only. The backup API took about 26 ms. A separate connection
verified the closed output and fresh reads verified the source again
immediately after backup and after the wxclock exercise. No persistent
changes since M02 were found. A verified 0600 temporary snapshot
traveled through host-key-checked administrative SSH into root-only
staging on wxclock. The checksum passed before publication as the
pristine snapshot. The working database is a separate inode. Temporary
source-side files were removed after verification.

| Evidence | SHA-256 |
|---|---|
| Closed snapshot, pristine and working file, before and after RC1 | `a2277e5f0ef3eeb3df613577ef6ebba3f88f77981602352b1eb077628ff792cf` |
| All 17 tables using M02 encoding | `9d860b19a1e5c111a23bdee242af4f7762712014f3544e9ac34807d52c23dfb3` |
| Ordered sqlite_schema definitions | `12bccf8170f8c573400218490d8a446e51875544f1d5b87969bcc46d888c76e2` |
| Settings | `3f3467141dfd3a02e8607fec3df30052b4d397088fc2b432f412c202327a2159` |
| All completed game tables | `42ae89702aba65c1d15a8e02d7ea9a962b17819e446798126eb715c1c2d497a2` |
| All catalog maintenance and problem tables | `fea9d316d5a7949a032ff29433cd2d30466806090ddf4b19ad61eb6fa144209f` |
| Track IDs, paths and recording fingerprints | `b5badcec9f6cad00aa744f268e100f5c087a543b5d829bfafcb38f9de6a999b6` |
| Track IDs, paths and creation times | `55bdc704abbcfe5e4ff62409091eaa29362c311a861a3ae9b441f5350faf96dd` |
| Relative paths and sizes | `72283f52087a058ff6f26e3b3e6a141ebd16f576588b1b97c1aae1cff3622348` |
| Paths, artists, titles, durations, sizes and fingerprints from M04 | `6eecd0c01f10a90bc95e6e5c04e3d0f91a1a40bfa1b8db3e4e69e6494798527c` |
| All track IDs | `b13f4017bec010872640a1a0d32bca1e3cdb45c2c705edadc81e4c79e4493b4a` |
| Direct and resolved member track IDs | `b4e30dfd7da1b50493a12f230a24c94fd39f2313552e44227133a39d85acb27a` |

### Table comparison

The [M02 method](production-migration.md#repeatable-logical-comparison)
includes every stored column and duplicate row. Each row below gives
the single-table group hash shared by the refreshed source, closed
snapshot and both wxclock databases before startup and after shutdown.
All M02 comparison groups and both ordered ID checks matched. The sole
sequence was `tracks = 5183`. No catalog problem sequence existed.

| Table | Count | SHA-256 |
|---|---:|---|
| `alembic_version` | 1 | `f5e9e26529c9ad9224e9bd22972d1525e233a79d65407834b9478d4b9641795f` |
| `catalog_maintenance_state` | 1 | `8df625f31b74f8c8def91716091b8b2796aee968f91bb0ac27c2041a1bf615b1` |
| `catalog_problem_paths` | 0 | `4699bbcf478244598e5d7932d25589bac165f50eb6f9169a6030fd73703360ff` |
| `catalog_problem_tracks` | 0 | `373f30c0e34bb172bcfe8cddc7a184c96b1669101f76e9313f116d88381f4cef` |
| `catalog_problems` | 0 | `248c536520b6e651841f7535151542757bbc54b73ea2f69c0a8e2e418d9c1c7e` |
| `completed_game_deck_entries` | 961 | `dc4dd266fa5d2f16fa46c307b4205f0fd2c9d74fce800a6a21470653c257149d` |
| `completed_game_participants` | 1 | `5195086f998683abc0e3aa476493e61e1224b858bc4bd6dbdb5ded8e799c6525` |
| `completed_game_playlists` | 1 | `3c1e3769f9f3b65623fa880cbb078e78fb99148157aa344201fa13b0a72754db` |
| `completed_game_songmaster_events` | 4 | `f70924031052a91d5dacfcd2896175d140b3dd01e0a8347d06cbfe65d0553acc` |
| `completed_games` | 1 | `b1ca7108096159a2dadfeda68bd136cdfed50adcb69a31beac3ddb872d9cead8` |
| `playback_preferences` | 2 | `fac71fc307cf7518d8c7a4099772dcbae38c5c7e1643dc9996bd1e350633eb96` |
| `playlist_inclusions` | 0 | `c72dbff2476ad246b57578e24258a72b10e7743c6473d00f6b854282c4ac25bd` |
| `playlist_tracks` | 961 | `5c537d324b7feb80bc9cb5680be9968f2f5328033590386b1083ab88228aa0ad` |
| `playlists` | 1 | `4803262c700ae5e38235f69175b90ba6fc3cc4531c9c0e084f2dc0f5b019eaa5` |
| `scoring_configuration` | 1 | `7580fa0d2f16604cd9f653982e57995c7c18e33521a38eccede9eae539ed03cf` |
| `sqlite_sequence` | 1 | `caebf78fdbca774606980aa89ea198b4cc87582c73e026245be394b27797a6d8` |
| `tracks` | 5,183 | `55c923356a6aa552670d15b991ff1e87164cbe45979653dd82c3010b13352fdf` |

All 5,183 tracks had complete metadata and valid media status. Every
stored fingerprint was distinct and reproduced from the stored artist,
title, duration and size. The path and metadata digest matched M04.
No catalog changes or new imports were performed. Playlist IDs, names,
descriptions and creation times are included in the playlists hash.
Recursive resolution and the RC1 resolver agreed on 961 tracks, all
direct. There were no composite inclusions. The archive held 961 deck
entries, 79 played rounds, one participant and four Songmaster events.

### Read-only RC1 acceptance

A temporary systemd override used the rehearsal environment, cleared
the permanent writable path and made the working directory read-only
for M06. It masked the production database and pristine snapshot as
well as the existing service restrictions on backup, unpublished music
and NAS paths. Runtime access was restricted to loopback and Steve's
two source addresses. The service had a 15-minute limit and restart
disabled. The running namespace and open descriptor confirmed that the
worker used only the rehearsal working database. The installed package
and both OpenAPI responses reported `1.0.0rc1`. The schema was already
at head. No migration, initialization or persistent reconciliation ran.

From Steve, both the wired LAN and Tailscale IPv4 routes served the game
and Administration pages, catalog, playlist list, direct composition,
resolution, playback and scoring, public defaults, archived game list,
details and rounds. All three selections returned 4,096-byte HTTP 206
audio ranges on each route. Both WebSockets completed anonymous discovery.
The only difference among the ten compared JSON responses was
`catalog_mutations_allowed`. Steve had a live game at `round_complete`.
Wxclock reported `no_game`. RC1's admission check depends on live game
state. Both reported inactive maintenance. Active games are in memory
and do not travel with SQLite. Use a quiet window for the final copy.
No game was created or joined during M06.

As wst, the installed RC1 `resolve_selected_playlists` function prepared
the actual 961-song playlist three times using a read-only connection
and the local mirror. Media inspection took place on each run. Times
were 0.7223, 0.5083 and 0.5058 seconds (median 0.5083). Every run returned
961 eligible tracks with the expected ID digest and zero exclusions.
These are server-side measurements with existing caches. No forced
cold-cache or browser click timing was performed.

The single worker (PID 62851) ran from 11:55:15 to 11:56:32 PST. SIGTERM
completed application shutdown with systemd result success and zero
restarts. After removing the override, only the permanent music condition
remained. The environment, service definition, firewall file and music
manifest retained their original hashes. Both databases were still
2,007,040 bytes, byte-identical and free of sidecars. All verification
checks were repeated. The permanent database directory and local database
backup rotation were empty. The two deployment generations were untouched.

### Handoff

WST and both production backup timers were inactive and disabled on
wxclock. TCP 8000 was closed. The local music check confirmed 5,183
files. OTT, piClock and Health Daybook returned HTTP 200 with original
PIDs 1807, 1799 and 1806 and zero restarts. SSH retained PID 1504.
SFTP's service and timer remained active and its sync job succeeded.
The NAS mount remained active. Steve remained enabled with PID 8517.
Shared-user policy, physical devices, browser gameplay and reboot
acceptance remain for separately authorized M07 testing.

## Rehearsal storage on wxclock

| Path | Owner and mode | Purpose |
|---|---|---|
| `/var/lib/wst-rehearsal` | root:wst 0750 | Separate local storage outside backup inputs |
| `pristine/` | root:root 0700 | Protected source snapshot location |
| `pristine/m06.sqlite3` | root:root 0400 | Immutable by procedure, never open in WST |
| `working/` | wst:wst 0700 | Only rehearsal application storage |
| `working/m07.sqlite3` | wst:wst 0600 | Independent exercise copy |
| `rehearsal.conf` | root:root 0600 | Inactive environment with working database path |

Paths after the first row are relative to the rehearsal root. Production
uses `/var/lib/wst/wst.sqlite3`. Keep it absent until cutover. The backup
job has a fixed production input and no discovery of rehearsal copies.
Leave both persistent timers disabled. Never initialize, migrate,
rebuild, import or reconcile either rehearsal file. Use a fresh online
snapshot for M08. Never promote scored exercise data.

## Rehearsal controls for an authorized M07 session

Historical pre-cutover procedure only. Do not run on production. The
[DBX-02 procedure](wxclock-music.md) supersedes the M04 condition.

Run only after the M06 snapshot and working copy have been verified and
Charlie has authorized M07. These commands assume a root Bash shell on
wxclock. Use the normal administrative SSH connection. Do not edit
`/etc/wst/wst.conf`, the permanent unit or the music condition. Check
the M03 access boundary before inviting users. Anyone admitted to TCP
8000 can reach unauthenticated Administration.

For the first M07 session compare the two files byte for byte and verify
the pristine digest against the M06 evidence. A later session may have
authorized exercise data in the working file. Investigate unexpected
differences. The cmp check is for the first session. For a subsequent
session verify the working file against the previous session's handoff
before resuming. Do not overwrite an existing working file or its sidecars.

```bash
set -euo pipefail
umask 077
test "$(hostname)" = wxclock
R=/var/lib/wst-rehearsal
P=$R/pristine/m06.sqlite3
W=$R/working/m07.sqlite3
D=/run/systemd/system/wst.service.d
test -f "$P"
test ! -L "$P"
test -f "$W"
test ! -L "$W"
echo "a2277e5f0ef3eeb3df613577ef6ebba3f88f77981602352b1eb077628ff792cf  $P" | sha256sum -c -
test ! "$P" -ef "$W"
cmp "$P" "$W"
test -z "$(ls -A /var/lib/wst)"
for unit in wst.service wst-backup.timer wst-replicate.timer; do
    test "$(systemctl show "$unit" -p UnitFileState --value)" = disabled
    test "$(systemctl show "$unit" -p ActiveState --value)" = inactive
done
test -z "$(ss -H -ltn 'sport = :8000')"
test "$(grep -c '^WST_DATABASE_PATH=' "$R/rehearsal.conf")" = 1
grep -Fxq "WST_DATABASE_PATH=$W" "$R/rehearsal.conf"
grep -Fxq 'WST_MUSIC_ROOT=/srv/wst/music' "$R/rehearsal.conf"
sudo -u wst test -r /srv/wst/music
mkdir "$D"
cat > "$D/90-rehearsal.conf" <<EOF
[Service]
EnvironmentFile=
EnvironmentFile=$R/rehearsal.conf
ReadWritePaths=
ReadWritePaths=$R/working
InaccessiblePaths=/var/lib/wst $R/pristine
Restart=no
EOF
systemctl daemon-reload
systemd-analyze verify wst.service
test "$(systemctl show wst.service -p EnvironmentFiles --value)" = "$R/rehearsal.conf (ignore_errors=no)"
test "$(systemctl show wst.service -p ReadWritePaths --value)" = "$R/working"
systemctl show wst.service -p InaccessiblePaths -p ReadOnlyPaths -p DropInPaths
systemctl start wst.service
systemctl is-active wst.service
pid=$(systemctl show wst.service -p MainPID --value)
tr '\0' '\n' < "/proc/$pid/environ" | grep -Fx "WST_DATABASE_PATH=$W"
curl -fsS --retry 8 --retry-connrefused --retry-delay 1 -o /dev/null http://127.0.0.1:8000/api/admin/catalog
test -n "$(find "/proc/$pid/fd" -lname "$W" -print -quit)"
```

Confirm the working file is open before any game. M07 may write only
the exercise copy. A skipped music condition or mismatched path requires
stopping and investigating. On any failed start, clean up the runtime
override before leaving the host. At session end, finish the test game,
confirm no catalog operation is active and stop gracefully.

```bash
set -euo pipefail
test "$(hostname)" = wxclock
D=/run/systemd/system/wst.service.d
systemctl stop wst.service
systemctl show wst.service -p Result -p ActiveState -p MainPID
test "$(systemctl show wst.service -p ActiveState --value)" = inactive
rm -- "$D/90-rehearsal.conf"
rmdir "$D"
systemctl daemon-reload
systemctl show wst.service -p EnvironmentFiles -p ReadWritePaths -p DropInPaths
systemctl show wst.service wst-backup.timer wst-replicate.timer -p Id -p ActiveState -p UnitFileState
test -z "$(ls -A /var/lib/wst)"
test -z "$(ss -H -ltn 'sport = :8000')"
sha256sum /var/lib/wst-rehearsal/pristine/m06.sqlite3
```

Expect only the permanent music drop-in, the production environment
file, inactive disabled service and timers, no listener and the original
pristine digest. A reboot discards the runtime drop-in. Never start the
permanent service directly to resume rehearsal. After a scored session
preserve or discard the exercise copy under the authorized M07 plan.

## Standalone backup recovery check

The [recovery runbook](wxclock-recovery.md#independent-restoration)
now includes a standard Python extraction procedure for either .wst
package type. It passed a byte comparison for a disposable RC1 database
and rejected a truncated package. On wxclock a copy of the M05A NAS
deployment package yielded the expected 17-member tar with SHA-256
`ca55f5e9bfa06f05649179966089aa63a410f74a1a809a4bea104bb05f38b423`.
The test masked WST, /mnt, production and backup directories, disabled
network access and used Python without site packages. The installed
/etc/wst/RECOVERY.md matches the revised runbook. Existing recovery
generations are historical copies and were left intact.
