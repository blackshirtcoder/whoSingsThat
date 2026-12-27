# WST-DBX-04 · wxclock production music expansion

December 25, 2026, Pacific time. **Charlie formally accepted DBX-04**
after automated production verification and all four physical listening
checks passed. Deployment capture and replication are complete. Use
[wxclock Administration](http://wxclock.local:8000/admin) and the
[shared sync workflow](wxclock-music.md#operator-workflow) for future updates.
Steve's travel installation and database were left alone.

## Production results

| Check | Before | After |
|---|---:|---:|
| BigBand & Jazz (mine) MP3s | 999 | 999 |
| Ragtime MP3s | 83 | 83 |
| Rock MP3s | 4,101 | 4,078 |
| Country MP3s | 0 | 500 |
| Healthy catalog records | 5,183 | 5,660 |
| Catalog Problems | 0 | 0 |
| WST Carol and Jamie direct members | 961 | 955 |
| Eligible members | 961 | 955 |
| Completed games / deck entries / completed rounds | 4 / 3,844 / 107 | 4 / 3,844 / 107 |
| WST service | Active, enabled | Active, enabled |

## Recovery points

The root-only wxclock directory `/var/backups/wst/pre-dbx04.ZooU1cZx/`
contains online SQLite snapshots, portable exports, API responses, history,
sync logs, checksums, the original M04 files and inventory, and 95 verified
originals under `media/`. The SQLite snapshots passed integrity and
foreign-key checks and matched the live logical dumps at capture.
The owner's private `~/WST-DBX-04-20261225/` on Steve contains verification
logs, checksums and portable exports. Keep the databases on their own hosts.

| wxclock snapshot | SHA-256 |
|---|---|
| before.sqlite3 | `8d64d3c893940c57d9b6d4f32eadf3a73b59a76a6a9228d06edaa2c66c4745d1` |
| initial.sqlite3 after reconciliation | `778337b133c7cad7bf2ba4b147fe42b8d900c48517449726ca59b3a1408370b7` |
| consolidated.sqlite3 before deletion | `4299271a6bcaba2ecf93bf453dfc7d3394ce311434b0554d1b877ee7e9732ae9` |
| final.sqlite3 | `ca2c7ad623cc5754a9ad45e217a39c379c7728c1124e7f9cd0fa025bcbd812f4` |

Use the [recovery procedure](wxclock-recovery.md) for any authorized
restoration. Restoring a database alone cannot undo file changes. For an
exact pre-change reconstruction, use the verified old inventory and
originals with the unchanged paths in isolated storage. Never restore
the M04 condition over the expanded mirror.

## Startup and sync

The installed M04 check passed with 5,183 files. All catalog paths and
sizes matched local files. The publisher was idle, markers absent, service
idle and HTTP available. The ext4 UUID, NAS mount and share matched the
configuration. Free space was 551 GiB. The pre-change deployment capture
reported unchanged. The December 25 database backup matched the baseline.

Removed only the reviewed M04 drop-in. Reload and unit verification
preserved PID 2023, the wst identity, wst-input ordering, masked /mnt,
read-only music and writable database directory. A manual restart before
music writes passed catalog, media, playlist and history checks with a
byte-identical snapshot. Installed the [four reviewed files](wxclock-music.md#transition-wxclock),
archived the old executable and inventory, and retired both empty private
directories. The live music root stayed in place.

- The NAS matched the DBX-03 inventory by path, size and whole-second
  mtime. Ordinary preview and apply agreed on 560 transfers totaling
  1,826,290,548 bytes. These included 500 Country tracks, 58 Rock tracks
  and two BigBand sidecars. The 83 deletions comprised 81 Rock files
  and the empty Cory Hart and Vangelis~ directories. Wxclock still had the
  four older spellings already corrected on Steve's SSD.
- All 14 [legacy edits](steve-dbx03.md#why-the-14-edits-escaped-ordinary-comparison)
  still matched size and timestamp. The originals and NAS matched their
  respective saved SHA-256 values. A NUL-delimited rsync file list and
  `--ignore-times` restricted forced transfers to Dr. Feelgood and the
  13 Trammps files (137,863,815 bytes). Fresh reads of both ends matched
  all 14 expected source hashes. The protected `corrected.json` lists them.
  No collection-wide checksum pass ran.
- Independent enumeration matched all 5,662 files. Ownership and modes
  were root:wst 0750 for directories and 0640 for files. The service
  account could read all 5,660 MP3s and write none. The final normal
  preview took 3.293 seconds with zero creations, deletions or transfers.

## Catalog and history

A read-only prediction used the wxclock baseline, observed added and
corrected files, and stored facts for unchanged paths. Installed Reconcile
Catalog operation `0fe5e903-a893-4e39-a74f-9a1a2eb22e96` inspected all
5,660 tracks in 190.399 seconds. The result matched the prediction.
5,102 rows were unchanged, 558 were admitted and 81 were marked missing.
There were no relocations or other problem types. All existing identities
were preserved. The initial report and export preceded all mutations.

The 81 missing paths matched the approved list exactly, covering 54
renames, four spelling corrections and 23 intentional removals. The 77
previously compared old files and 54 new Rock paths matched the saved
DBX-03 file hashes. The 17 affected pairs were resolved by path against
wxclock's own IDs. Direct FFmpeg stream hashes matched for ten pairs,
including the three playlist spelling corrections. Multiple aligned
waveform samples matched for Mellencamp and the six
[approved consolidations](steve-dbx03.md#approved-consolidations).
See `pairs.json`, `audio-results.json` and `live.log` for mapping and evidence.

The installed application rehearsed the entire sequence on a disposable
copy of the initial snapshot. Live confirmations matched rehearsal.
Replace in Playlists retained the originals for separate cleanup.
Eleven replacements raised eligibility from 944 to 955. Six consolidations
retained existing healthy members, reducing direct membership from 961
to 955. Delete Songs then removed exactly 81 missing rows, zero memberships
and zero playlists. No rebuild or manual SQL mutations were used.

All retained rows matched the initial post-reconciliation values.
Fingerprints were distinct and reproduced from stored facts. All three
problem tables were empty. Direct, resolved and gameplay membership matched
the expected set. All 955 qualified at 30 and 45 seconds with no exclusions.
WST parsed the initial and final portable exports with 961 and 955 songs.

The obsolete IDs appeared in 68 archived positions, four completed and
64 unplayed. All five history tables matched the baseline row for row,
including five participant rows, four playlist references and seven
songmaster events. The installed history reader reproduced all four stored
hashes. History API listings, details, standings and rounds matched.

## Operational and repository verification

A second manual restart with the old files absent returned HTTP 200 and
a byte-identical final snapshot. PID 771527 was active with zero automatic
restarts. WST and wst-input were enabled. The input oneshot succeeded
and the live nftables rules matched. No host reboot was performed.
All 974 range requests returned HTTP 206 and the correct first 4,096 bytes,
including every playlist member and every targeted edit. FFmpeg decoded
five non-silent seconds from 30 seconds into 24 samples. Muted Firefox
loaded 5,660 rows over the LAN and played, switched and sought through
all 24 using the Administration preview window.

The repository suite passed 1,413 Python and 146 JavaScript tests.
Ruff and whitespace checks passed. These tests are separate from the
production checks and physical listening.

### Pre-acceptance backup verification

The installed helper verified five daily packages and both retained
legacy deployments against their receipts and identical NAS copies.
The new 16-member layout round-tripped privately with payload SHA-256
`379a3f635ed4c31530f94f94f29dc8f36725db9167115e5c0409adc2c114471f`.
The final database passed a private package and verification round trip.
Both queues were empty. Timer files, enablement, backup configuration,
application, firewall configuration and notification settings were unchanged.
Natural-cycle and notification acceptance remain separate.

## Physical listening

Charlie confirmed audible playback, seeking and switching recordings
on wxclock for all four checks on December 25. The selections were
Johnny Cash — Ring of Fire, Abe Lyman — Farewell Blues, Charles L.
Johnson — Crazy Bone Rag and The Trammps — Disco Inferno. This completes
physical acceptance independently of the muted Firefox checks.

## Accepted deployment backup

After Charlie's formal acceptance, the [recovery procedure](wxclock-recovery.md#deployment-acceptance)
captured the deployment and replicated only that class. Capture ran at
20:56 Pacific on December 25 (December 26 UTC). The 61,153,280-byte
payload matched the private rehearsal digest above. All installed
deployment inputs matched the reviewed files. Both generations below
were read back byte for byte from the NAS, compared with local receipts
and verified with the installed helper.

| UTC generation | Layout | Whole package SHA-256 |
|---|---|---|
| `20261226T045617490398Z` | Accepted shared sync, 16 members | `f7154d411446cb46b214ef20df6de57414ec40ec3e578642d0ac53c148f74145` |
| `20261224T173531082865Z` | Previous M04 layout, 17 members | `368e33ba646dce6f1253d8c783850380e53bf00c45c6182d95b56e564e8d88dc` |

Normal two-generation retention rotated `20261222T161611995133Z` off both
tiers. Five daily database packages remained through December 25. Both
queues were empty. See `accepted-*.log` and `accepted-*.txt` in the
protected directory above. Wxclock retained PID 771527, active and enabled.
Steve remained inactive and disabled. Neither host required a restart
during closeout.

The deployment archive excludes music and the live database. The December
25 scheduled database copy predates expansion. Retain `final.sqlite3` and
see the first expanded daily snapshot verification below.
The December 25 UTC capture and replication passed at 09:45 and 09:50.
Notify v1.1.0 acceptance remains independent.
When comparing against December 24 commissioning hashes, account for
the accepted DBX-04 helper, recovery guide and music layout changes.
Backup timer files and the application runtime were unchanged at DBX-04.

## Scheduled backup acceptance

Closed December 26, 2026. The second natural cycle passed independently
of manual replication. In the wxclock systemd journal (UTC), capture
started at 09:45:00 and finished at 09:45:01. Replication started at
09:50:00, published the daily package at 09:50:03, verified deployment
`20261226T045617490398Z` at 09:50:10 and finished at 09:50:11.
Both queues were empty. The four subsequent four-hour retries succeeded.

The December 26 package SHA-256 was
`51334c37690a7a182730f6a32fcb9775d3724bdfb144473d24ff93a20a521b94`.
Local and NAS restores verified the same 3,125,248-byte payload with
SHA-256 `c6614ea193f0a564b2ce4158bb790a81d76313ef77cb891e1d1f35b8634f990d`.
Inventory confirmed 5,660 tracks, zero problems and the production
baseline. This snapshot preceded the [DBX-09 migration](wst-dbx09.md).
The [first metadata snapshot](wst-dbx12.md#scheduled-backup-evidence) passed on December 27.
