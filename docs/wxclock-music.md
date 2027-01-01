# Manual music synchronization on wxclock

[DBX-05](wst-dbx05.md) retired Steve’s installation and sync shortcuts.
Leave its SSD collection in place. [DBX-04](wxclock-dbx04.md) installed
the shared tool on wxclock and retired the M04 publisher, condition and
inventory. If recovering an old deployment, **never
apply direct sync while the M04 startup condition is installed.**
The historical M04 procedure is available at commit `1b18d278`.

## Comparison policy

By default both preview and apply use rsync's ordinary size and modification
time comparison. They skip reading unchanged files for content comparison.
Rsync still verifies transferred data. The wrapper performs no separate
content scan. A same-size edit with a preserved comparison timestamp can
escape the default check. Keep **Preserve file date on tagged and renamed
files** disabled in MP3/Tag Studio v3.01. See [Charlie’s controlled test](steve-dbx03.md#why-the-14-edits-escaped-ordinary-comparison).

Use `--checksum` for an exceptional integrity audit or suspected timestamp
preservation. This reads equal-size files on both sides. It applies only
to the current invocation. Review the comparison mode printed at startup.
Choose the same comparison mode for preview, apply and the follow-up check.

An audit requires no apply. If correcting a same-size, same-time edit,
repeat `--checksum` on the approved apply. A normal apply will skip that edit.

## Operator workflow

Use Linux system Python 3.10+ and rsync on PATH. Wxclock reads
`//synology01/syn01` mounted at `/mnt/synology01`. The source is
`/mnt/synology01/audio/Music`.

| Host | Configuration in this repository | Destination | Run as |
|---|---|---|---|
| wxclock | [wxclock-music.json](../tools/wxclock-music.json) | `/srv/wst/music`, ext4 on `/` | root |

Keep the source stable. Confirm the actual mounts, device UUIDs, available
space (including database and backup headroom on wxclock) and contents of
each source selection. Use the commands below only after installation.

| Host | Preview |
|---|---|
| wxclock | `sudo /usr/local/sbin/sync-music /etc/wst/wxclock-music.json` |

1. Review each folder's itemized changes and rsync statistics. Expect
   BigBand & Jazz (mine), Ragtime, Rock and Country. Charlie confirmed the
   23 unmatched Rock removals in DBX-01. Investigate unexpected deletions
   and missing or unusually small collections. An accessible empty source
   can delete everything in its selected destination.
2. Append **`--apply`** to the preview command to write. Each run
   evaluates the current source. Check exit status zero and `APPLY complete`.
3. Repeat the preview. Expect no outstanding transfers or deletions. Check
   representative recordings, including Country, for readability by WST
   and denied writes. Verify existing playback and playlist/history
   visibility without editing them. Catalog changes are a separate manual
   WST Administration operation. A copied track need not appear in WST yet.

Sign in to [Administration](https://wxclock-ts.tail0ef8e2.ts.net/admin) as an administrator.
Back up before removing tracks or rebuilding. Associated ratings and listening
statistics can be lost. After a successful sync, use **Administration → Catalog Songs → Reconcile Catalog**
to refresh the catalog and fill missing metadata in all four collections. This
[second phase](wst-dbx16.md) retries gaps even on unchanged recordings.
Allow a maintenance window before playing. Cancel during enrichment to stop
after the active lookup and keep completed work.
See [DBX-09](wst-dbx09.md) for observed HDD timing. Rebuild discards
existing edits and does not run the lookup phase.

[The utility](../tools/sync_music.py) uses rsync once per selected directory.
It preserves modification times and mirrors
regular files (including sidecars) and directories. It skips source symlinks
and special files. M04 selected only MP3s. Renames appear as additions and
deletions. `--delete-after` affects the selected tree only. Keep unrelated
files outside it. To expand, add a relative path to `folders` in the installed configuration.
Removing an entry leaves the local copy unmanaged unless another selection
covers it. Use portable, nonoverlapping names with distinct case-insensitive
spellings. Check case-only renames carefully on exFAT.

Use absolute, normalized paths. The configuration pairs an exact CIFS
mount and share with the source root. For the destination, a mount of
`/` selects wxclock's internal ext4 volume and requires an existing
root:wst 0750 music root. The legacy exFAT mode remains available for tests. Both modes check the UUID.
Missing selections, symlink path components, wrong mounts, unexpected
nested mounts and concurrent writers fail validation. The tool performs no
scheduling, service control, database work or catalog discovery. A failure
or interruption can leave a partial update visible to WST. Correct the
source, space, mount or access problem, preview again and complete the apply.
Avoid catalog maintenance on a partial collection. There is no automatic
undo or retained generation. Restore accidentally lost source files on the
NAS before retrying.

## Correct a canonical recording and preserve playlist membership

Charlie validated this workflow during [DBX-16](wst-dbx16.md#field-acceptance).
Fred Astaire's *Puttin' on the Ritz (1930)* and *Puttin' on the Ritz (1946)*
are distinct recordings. Each should remain playable with its own year and
playlist membership. The same title by Taco belongs to a separate Rock entry.

1. In Catalog Songs, note each affected path, recording details, corrections
   and playlist memberships. Preview the audio when versions could be confused.
2. Correct the authoritative NAS files under `audio/Music`. Check the artist
   attribution, filename and embedded tags together. Distinguish versions
   in the title. Direct edits to the wxclock mirror can disappear on sync.
3. Follow the [operator workflow](#operator-workflow) above. Review both sides
   of a rename in the preview. Apply the sync and confirm a clean second preview.
4. Run **Reconcile Catalog** once. Check the results and Catalog Problems.
   If the recording retained its identity, verify its memberships and corrections.
   A changed attribution can instead leave a new song and an obsolete record.
5. For separate records, verify the new song by path and preview. Check its
   metadata against the original. Restore any needed corrections manually.
   On the obsolete row choose **Replace in Playlists…**. Select the matching
   version and review all affected playlists before confirming. If a playlist
   already contains the replacement, only the obsolete membership is removed.
6. Delete only confirmed obsolete records, either during replacement or later
   with **Delete Songs…** after checking memberships. Deleting a catalog row
   leaves the MP3 on disk, so a file still present can return on reconciliation.
   Check the resolved playlists, remaining catalog problems and playback.
   Use **Set Metadata…** only for values shared by the entire selection.

## Transition wxclock

This one-time procedure was completed in DBX-04. Use it only for an
intact legacy installation. For routine updates use the
[operator workflow](#operator-workflow). The 14 legacy edits were
corrected and verified on both hosts. No recurring exception is needed.

1. Arrange Charlie's approval after accounting for pending backup cycle
   and notification acceptance. Check hostname, `systemctl cat wst.service`,
   enabled/active state, PID, journal, HTTP readiness, database path and
   existing playlist and history observations. Confirm current verified
   database backups and take a [pre-change deployment capture](wxclock-recovery.md#deployment-acceptance)
   with the installed helper. Keep protected copies of files being replaced.
   Leave timers, notification access, firewall, environment and app untouched.
2. Ensure no publisher is running, neither `/srv/wst/.publishing` nor
   `/srv/wst/.published` exists, and the old
   `sudo /usr/local/sbin/wst-music --check` succeeds. Resolve any incomplete
   M04 work with the installed version before proceeding. Inspect
   `findmnt -T /srv/wst/music -o TARGET,FSTYPE,UUID` against the JSON.
   Confirm `/srv/wst` and its existing `music` directory are root:wst 0750.
   Preserve the live directory in place throughout.
3. Inspect `/etc/systemd/system/wst.service.d/40-local-music.conf`.
   Expect only `ExecCondition=+/usr/local/sbin/wst-music --check` and
   `InaccessiblePaths=/srv/wst/music-staging /srv/wst/music-previous`
   under Service. Both must go before retiring their targets. Stop for
   review on drift. Move only this file outside systemd's search path
   to protected storage. Keep the [wxclock base units](wxclock-m03.md#permanent-files-on-wxclock)
   and unrelated overrides. Never substitute Steve's `deploy/wst.service`.

   ```bash
   sudo systemctl daemon-reload
   sudo systemd-analyze verify wst.service wst-input.service
   systemctl cat wst.service
   systemctl show wst.service -p DropInPaths -p ExecCondition -p InaccessiblePaths -p ReadOnlyPaths -p ReadWritePaths -p Requires -p After -p MainPID -p ActiveState -p UnitFileState
   ```

   Confirm no publisher or private tree references, unchanged running PID
   and enablement, wst-input ordering, wst identity, masked /mnt, read-only
   /srv/wst/music and writable /var/lib/wst. Reloading leaves the running
   worker alone. Before any music writes, verify normal startup at an
   authorized manual restart or next planned boot. Check active state,
   journal, HTTP 200 from `http://127.0.0.1:8000/api/admin/catalog`,
   existing playlists, history and playback. Startup now uses local music
   without inventory validation or NAS access. If verification fails before
   music changes, restore the saved matching configuration and drop-in,
   reload and diagnose. A stale condition can block startup after an apply.
4. From reviewed files on wxclock, install the shared command, replace
   the incompatible M04 JSON and update deployment capture and recovery
   together. Avoid a running backup job. Use the existing service paths.

   ```bash
   sudo install -o root -g root -m 0750 tools/sync_music.py /usr/local/sbin/sync-music
   sudo install -o root -g root -m 0600 tools/wxclock-music.json /etc/wst/wxclock-music.json
   sudo install -o root -g root -m 0750 tools/wxclock_backup.py /usr/local/sbin/wst-backup
   sudo install -o root -g root -m 0600 docs/wxclock-recovery.md /etc/wst/RECOVERY.md
   ```

5. Retire the old executable from /usr/local/sbin. Follow the operator
   workflow. New files should be root:wst 0640 and directories root:wst
   0750. Check with `stat`, `sudo -u wst test -r "$sample"` and
   `sudo -u wst test ! -w "$sample"` for a known recording in each tree.
   After acceptance capture and verify the new deployment and replication
   per the recovery runbook. Confirm old deployments remain readable.
6. The root-only `/srv/wst/music/.wst-inventory.json` is now inert.
   Archive it outside the music root. Inspect the staging and previous
   parents named above, retaining root-only access until disposal.
   Remove only verified empty containers with `rmdir`. Preserve unexpected
   data for Charlie's review. Never recursively clean the live tree.

## Repository checks

Run `.venv/bin/python -m pytest -q tests/test_sync_music.py tests/test_wxclock_startup.py tests/test_wxclock_backup.py`.
Fixtures use real local rsync with simulated devices, offline base unit
verification with substitute executable paths and disposable application
startup. Host UUIDs, service access and actual boot remain field checks.

## M04 acceptance evidence

December 21, 2026. The M03 documentation-only checkpoint was
`c08548275aaffea2d951cc1d262a5d89209ab95c`. The following checks cover
the M04 working tree and installed files on wxclock.

### Tests and failure handling

At the M04 checkpoint, the 44 wxclock cases and 36 existing
Steve cases passed. Those tests used disposable trees, real rsync and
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
