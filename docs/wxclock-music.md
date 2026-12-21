# wxclock music mirror and manual publication

This is the [wxclock production](wxclock-m08.md) music procedure.
Synology remains the source of
truth. Only the wxclock administrator publishes music. This job has no
timer, does not open SQLite and never requests catalog maintenance. Leave
[Steve's SSD workflow](development.md#synchronize-production-music-from-the-nas)
and the independent databases alone. RC1 sees only the local publication.

## Paths and access

| Location on wxclock | Purpose |
|---|---|
| `/usr/local/sbin/wst-music` | [Administrative command](../tools/wxclock_music.py), root:root 0750, private WST CPython 3.14 |
| `/etc/wst/wxclock-music.json` | [Host configuration](../tools/wxclock-music.json), root:root 0600 |
| `/srv/wst/music` | Published root. Directories root:wst 0750, MP3s root:wst 0640 |
| `/srv/wst/music/.wst-inventory.json` | Matching root-only 0600 manifest, travels with the music during exchange |
| `/srv/wst/music-staging/music` | Candidate under a root:root 0700 parent |
| `/srv/wst/music-previous/music` | Immediate predecessor under a root:root 0700 parent, available after the second publication |
| `/etc/systemd/system/wst.service.d/40-local-music.conf` | Local startup validation and additional filesystem isolation |

The configuration pins the internal ext4 device UUID and the original
catalog digests. The expected CIFS source is `//synology01/syn01` at
`/mnt/synology01`. The command selects only `BigBand & Jazz (mine)`,
`Ragtime` and `Rock` below `audio/Music`. It preserves subdirectories,
including empty descendants, and copies only regular MP3 files by exact
relative name, including case. Missing or entirely empty selections are
errors. Review a device replacement before updating the configured UUID.

## Operator workflow

Log in to wxclock as the administrator. Keep the source stable for the
entire operation. Do not run other publication or service management
commands concurrently. The default is a read-only preview.

```bash
hostname
systemctl show wst.service -p ActiveState -p UnitFileState
df -h /srv/wst
sudo /usr/local/sbin/wst-music
```

Review every ADD, REPLACE, REMOVE and directory change. Replacements
include same-size edits with preserved mtimes. A rename appears as a
removal and an addition. Confirm changes against the administrator's
intended NAS edits. If any subtree appears incomplete or unfamiliar,
stop, investigate the source and preview again. Never automate approval
by piping the preview into apply.

Copy the complete two-part approval value from the reviewed preview.
Replace the placeholders in **one** applicable command below. A removal
also requires the exact list digest printed by that preview.

```bash
# When WST is stopped
sudo /usr/local/sbin/wst-music --apply APPROVAL
# When WST is running and an idle maintenance window is arranged
sudo /usr/local/sbin/wst-music --apply APPROVAL --maintenance-window
# Only for confirmed intentional removals, here with WST running
sudo /usr/local/sbin/wst-music --apply APPROVAL --remove REMOVAL_DIGEST --maintenance-window
```

The approval binds the configuration, old recording inventory, NAS mount
and directory identities, file attributes and complete content hashes.
Any stale approval or unexpected result requires a new preview. The
first publication additionally requires the M02 path and byte-size
digest and the refreshed digest of paths, artists, titles, durations,
sizes and RC1 recording fingerprints. Later music changes are independent
of database maintenance. A removed song may remain referenced by the
catalog. Handle any later catalog work under separate authorization.

Allow room for a fresh copy in addition to the published and previous
trees. The initial selection is about 42.8 GiB. Three such generations
need about 128.5 GiB before filesystem overhead. The preflight reserves
another 20 GiB and checks free inodes. A retired older copy or failed
candidate can remain under staging until the next applicable run. The
preflight conservatively checks space before recycling that tree.

### What the tool verifies

- A nonblocking exclusive lock on the local WST parent excludes other
  sync, full verification, rollback and recovery jobs. Startup may check
  the existing publication during staging.
- Descriptor-based traversal rejects symlinks, special files, wrong
  mount identities and unexpected nested trees. Source and destination
  must be distinct. A missing share cannot become a local fallback.
- Each changed publication uses a fresh staging tree. Rsync receives a
  NUL-delimited explicit list and pinned source and destination descriptors.
  Nonzero exit or interruption aborts staging. No rsync writes target
  the published collection. No quick-check reuse or live deletion is used.
- The candidate's per-file SHA-256 inventory must match the approval and
  an independent fresh source read. Repeated inventory comparisons detect
  changes during verification. The administrator must prevent edits during
  the operation because CIFS enumeration is not a transactional snapshot.
- The current publication stays live during staging. For a running WST,
  reserve the final cutover for a quiet window. Ask players and other
  administrators to stay out until completion. RC1's maintenance endpoint
  must report inactive and allow catalog mutations. The latter requires
  NO_GAME and no concurrent catalog mutation, import or rebuild admission.
  This read-only check observes current activity. It cannot block new clients.
  If busy, the command refuses the stop. Do not force a stop.
- The tool stops only wxclock WST if needed, checks for graceful shutdown,
  exchanges directories using Linux renameat2 with RENAME_EXCHANGE on the
  same filesystem, rotates the former publication into previous storage
  and validates the new live inventory. It restores the original running
  state and checks HTTP readiness. A stopped service stays stopped. Boot
  enablement is never changed.

## Startup and diagnostics

The permanent systemd drop-in contains these settings.

```ini
[Service]
ExecCondition=+/usr/local/sbin/wst-music --check
InaccessiblePaths=/srv/wst/music-staging /srv/wst/music-previous
```

Only the condition runs privileged, so it can validate the protected
manifest and local device. RC1 still runs as wst with the M03 restrictions.
Startup checks the local device, transaction state, directory layout,
manifest integrity, file identities, sizes, nanosecond modification and
change times, ownership, permissions and link counts. It opens each
recording without reading the audio payload. It contacts no NAS and
performs no full audio hashing. A missing, corrupt or incomplete
publication prevents application startup. Check systemd state and the
journal since a skipped condition can return success from systemctl.
The verified music satisfies this condition. For a production update
arrange a quiet maintenance window and use the running-service form
of the apply command. Verify the worker is ready again and automatic
startup remains enabled. For an authorized disposable test, mask
production database storage and redirect the database before starting RC1.

```bash
sudo /usr/local/sbin/wst-music --check
sudo /usr/local/sbin/wst-music --verify
systemctl show wst.service -p ActiveState -p Result -p MainPID -p UnitFileState
sudo journalctl -u wst.service -b -n 30 --no-pager
```

Use `--verify` for full local checksum verification. Do not edit published
files or manually regenerate their manifest. A file-level restore to new
inodes requires a separately reviewed recovery or republication. Startup
metadata checks cannot detect silent disk corruption that leaves all
attributes unchanged.

## Failed publication, recovery and rollback

1. On an rsync, capacity or checksum failure, leave the existing collection
   alone. Fix the source or space issue, review a fresh preview and reapply.
   Staging is expendable only outside an outstanding publication transaction.
2. A durable `.publishing` record under `/srv/wst` blocks new starts while
   names are changing. After the new live tree passes validation the
   record becomes `.published` so a requested restart can use that verified
   tree. A remaining record blocks new publication work. Neither record
   should be manually removed.
3. Ordinary publication failures attempt automatic rollback. After an
   interruption, reserve a quiet maintenance window. Run
   `sudo /usr/local/sbin/wst-music --recover` if a record remains. Recovery
   identifies the original directory inodes, reverses completed exchanges
   as necessary, checks the restored tree and restores service state.
   Inspect any refusal before proceeding. Never manufacture missing trees.
4. To reverse a completed update with a verified predecessor, use
   `sudo /usr/local/sbin/wst-music --rollback`, adding
   `--maintenance-window` for running WST. This locally verifies and
   swaps the two complete generations. It needs no NAS. An initial
   publication has no earlier generation. A corrupt publication or
   predecessor requires investigation before further action.
5. Repeat the local checks above. Verify the intended service state and
   inspect representative playback before admitting clients. Rollback
   affects music only and does not rewind a database.

## M04 acceptance evidence

December 21, 2026. The M03 documentation-only checkpoint was
`c08548275aaffea2d951cc1d262a5d89209ab95c`. The following checks cover
the M04 working tree and installed files on wxclock.

### Tests and failure handling

Run these checks from the repository root with the Python 3.14
development environment and Linux rsync available.

```bash
.venv/bin/python -m pytest -q tests/test_wxclock_music.py tests/test_sync_music.py
.venv/bin/ruff check tools/wxclock_music.py tests/test_wxclock_music.py
.venv/bin/ruff format --check tools/wxclock_music.py tests/test_wxclock_music.py
```

The 44 [wxclock cases](../tests/test_wxclock_music.py) and 36 existing
Steve cases passed. New tests use disposable trees, real rsync and
directory exchanges, synthetic mount identities and injected faults.
They cover first and subsequent publication, no change, exact removal
approval, empty descendants, same-size edits, unavailable and wrong
mounts, inaccessible and incomplete sources, symlinks, nested mounts,
stale approval, source changes, insufficient space, locking, interruption,
failed transfer, corrupt staging, failed restart, interrupted rotation,
recovery, rollback and invalid startup. The failed-update cases compare
the published file contents and manifest with their starting values.

A separate disposable wxclock fixture exercised the installed host's
rsync and ext4 exchanges, successful update and rollback. The real
systemd condition skipped startup on the empty mirror before any
production database was opened. A second sync operation was refused
while initial staging held the lock. The published manifest later passed
the ordinary local check in 0.921 seconds wall time. This is a measured
run with existing filesystem caches. The [M08 production boot](wxclock-m08.md#permanent-startup-acceptance)
subsequently verified the same inventory in 19.0 seconds.

### Initial publication

M02 path, size and track-ID/fingerprint digests matched a fresh read-only
Steve catalog query. The initial read-only preview used the inventory
and approval functions on wxclock before installing the command. The
administrator-authorized apply used the resulting two-part approval for
5,183 additions, zero replacements and zero removals. A transient
`wst-m04-initial` unit ran the installed command once. No timer was added.
The private tree preserved 596 directories including an empty descendant.
One text file and one batch file in the source were outside the MP3 scope.

| Measurement | Actual result |
|---|---:|
| BigBand & Jazz (mine) | 999 MP3s |
| Ragtime | 83 MP3s |
| Rock | 4,101 MP3s |
| Transferred audio | 45,974,022,371 bytes |
| Allocated space including directories and manifest | 45,988,425,728 bytes (42.83 GiB) |
| Manifest size | 1,380,516 bytes |
| Available internal space after publication | 554 GiB |
| Read-only source preview | 529.5 s |
| Rsync | 461.34 s |
| Post-transfer verification including source reread | 1,288.56 s |
| Complete apply including verification | 1,757.944 s |
| Local RC1 metadata portion of verification | Approximately 151 s |

All local MP3s matched the per-path source sizes and SHA-256 checksums
from preview and the fresh post-transfer source scan. The following
SHA-256 values use UTF-8 compact JSON with unescaped Unicode, sorted
object keys, no final newline and case-sensitive path order for arrays.

| Input | SHA-256 |
|---|---|
| Sorted rows of relative path and size | `72283f52087a058ff6f26e3b3e6a141ebd16f576588b1b97c1aae1cff3622348` |
| Sorted rows of path, artist, title, duration in seconds, size and RC1 fingerprint | `6eecd0c01f10a90bc95e6e5c04e3d0f91a1a40bfa1b8db3e4e69e6494798527c` |
| Object mapping relative path to [size, file SHA-256] | `ba0b6a0f37c759282d80316af736f050d5c119237f64880d06e404a9085dd3d8` |

### Isolated playback and service tests

The wst account read eight bytes from each of the 5,183 files, traversed
every published directory and lacked write access throughout the tree.
Staging and previous were inaccessible. The benchmark used a private
network namespace with the NAS, SFTP, production database and unpublished
trees masked. Only SHA-256 hashes of the 961 resolved paths were supplied
from Steve's read-only playlist API after checking the M02 membership
digest. RC1 inspected local files and created independent disposable
tracks and a playlist for those 961 Rock paths, plus one preview track
from each remaining selection. No SQLite production data was copied.

| Operation | Result |
|---|---|
| Inspect 963 local MP3s | 25.728 s |
| Three RC1 playlist resolutions including media inspection | 6.506 s, 0.502 s, 0.508 s, each with 961 tracks and zero exclusions |
| Live loopback WebSocket select_playlist | 0.535 s after earlier inspections |
| Real game-state interlock | Refused in the disposable lobby, passed after cancellation |
| Idle service coordination | Graceful stop, successful restart and readiness, graceful final stop |

The live test used the published music and a temporary runtime override
pointing to `/run/wst-m04.3A5wWRvi/data/disposable.sqlite3`. Namespace
checks confirmed that the service could not access NAS music or
production database storage. Firefox 155.0 on Steve used the actual
Administration preview player against wxclock. Each selection produced
HTTP 206 and a decoded, playing audio element advancing beyond two
seconds with readyState 4. Output was muted. Charlie still needs to hear
playback on physical devices, evaluate first-selection responsiveness
and complete the later gameplay, network and reboot acceptance.

### Handoff

The disposable database passed integrity and foreign-key checks with
963 tracks, 961 memberships and no archived games. The temporary
database, test configuration, runtime override and empty staging
placeholder were removed. Only the permanent music condition drop-in
remains. WST was inactive, disabled, MainPID 0, result success, TCP
8000 closed and `/var/lib/wst` empty. Both private generation containers
were empty. The original M03 service, environment and firewall files
retained their hashes. The installed files had the following SHA-256 values.

| File | SHA-256 |
|---|---|
| /usr/local/sbin/wst-music | `777f2add6d1f5348dc23a140d21a1495b1c96b5250ee754814306025eb516024` |
| /etc/wst/wxclock-music.json | `6dc3b7d54f22bdc695a74a62448e575eac21111cf44e1cc9aeb1f85dcff874ba` |
| /etc/systemd/system/wst.service.d/40-local-music.conf | `5f52b5ed4bf6b314682957b0972797655ed3d3c81d41c438c577dbff9259afcf` |

Before and after, OTT, piClock and Health Daybook returned HTTP 200
with PIDs 1807, 1799 and 1806 and zero restarts. SSH retained PID 1504.
SFTP service and timer activation times were unchanged and its sync job
reported success. The shared mount stayed up. Steve WST remained active
and enabled at PID 8517 with its original SSD and synchronization link.
No M05 backup work was performed.
