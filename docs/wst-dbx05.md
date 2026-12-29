# WST-DBX-05 — One operational host and local metadata lookups

December 26, 2026. Use [wxclock on the LAN](http://wxclock.local:8000/)
or [wxclock over Tailscale](http://100.126.165.88:8000/) for travel.
Both routes use the same game, playlists and history. The invitation QR
still targets the LAN. See [access details](wxclock-m08.md#production-access).

| Resource | Current role |
|---|---|
| wxclock | Sole WST service, `/var/lib/wst/wst.sqlite3` and `/srv/wst/music` |
| wxclock `/opt/musicMetadata` | Standalone local lookup module and read-only reference data |
| Steve | Development checkouts in `~/code/whoSingsThat` and `~/code/musicMetadata` |
| Steve’s Extreme SSD | Retained satellite and metadata development files. No routine WST sync |
| NAS | Canonical music, existing MusicBrainz dumps and database backup, existing WST backup tier |

Use [isolated development](development.md#database-initialization) on Steve.
Clear inherited WST overrides, use loopback and point each run at a freshly
initialized scratch database and disposable media. Use the [music procedure](wxclock-music.md)
for wxclock. File synchronization and catalog maintenance remain separate.

## Steve retirement and recovery

With WST inactive and disabled and no live database companions, the final
archive was created under `/var/backups/wst/final-dbx05-20261226` on Steve
(root only, 0700, plaintext). Keep this separate from [wxclock recovery](wxclock-recovery.md).
No scheduled job copies it.

- `installation.tar` holds the entire data directory including the earlier
  retired database, environment, system unit, installed Python and venvs,
  original SSD helper and desktop entry, sync link and private selection file.
  Media is external. `identity` records account and group details and
  `ssd.fstab` records the mount line.
- SHA-256 of `installation.tar` is
  `861c6c950664adc0cca841294baf566bf43658055ac0cd77483f2088f1acdba3`.
  SHA-256 of the final `var/lib/wst/wst.sqlite3` is
  `07e8a356bec57f50dd4758947e9fae91f70cd09df2ce6479f136b09511846ed4`.
- The archive matched the original tree before retirement. A private
  extraction reproduced the database byte for byte. SQLite integrity was
  `ok`, foreign keys were clean and the logical SHA3 including schema
  matched DBX-03’s post-cleanup snapshot. It contains 5,660 tracks, 955
  playlist memberships, one game and 961 deck entries at
  `0001_wst_production_baseline`.
- The original service files and database moved under `retired/`. The
  test extraction is under `restore/`. Older backups remain in
  place. The dedicated user and group were removed. Systemd reported
  `not-found` and inactive, with no port 8000 listener. The shared exFAT
  mount still uses GID 998 (`wst-music`). Its automount and permissions
  remain intact. The installed safe-removal launcher now works independently
  of WST. The desktop entry and executable paths stayed the same.

To inspect a recovery, run as root on Steve. Compare the two digests with
the values above. Use a fresh, private directory and never extract over a
live installation.

```bash
cd /var/backups/wst/final-dbx05-20261226
sha256sum -c SHA256SUMS
sha256sum installation.tar
restore=$(mktemp -d /var/backups/wst/inspect.XXXXXXXX)
tar --no-same-owner -xf installation.tar -C "$restore"
db="$restore/var/lib/wst/wst.sqlite3"
sha256sum "$db"
sqlite3 -readonly "$db" 'PRAGMA integrity_check; PRAGMA foreign_key_check; SELECT * FROM alembic_version;'
```

For reconstruction use an isolated compatible Linux host. Review `identity`
for the original locked, no-login service identity and group mappings.
Recreate them before restoring ownership. Restore the runtime at its
original absolute path under `/opt/wst`, the private configuration under
`/etc/wst`, and a working copy of the data under `/var/lib/wst` (wst:wst,
0700 directory, 0600 database). Verify the external music UUID and paths
against the archived unit and mount line. Review the bind address before
any startup. The archived unit and repository templates target Steve only.
Keep this archive off wxclock. Do not merge the databases or overwrite
shared SSD settings and tools during recovery.

## MusicBrainz on wxclock

This is the original offline installation. For current deployment, online
fallback and recovery use [DBX-16](wst-dbx16.md).

The installed module is an unchanged copy of `lookupSong.py` at
`7a023c154f56cc15fb1af0a636a1da53990e71ac` in Steve’s musicMetadata
checkout. Use that project's PROJECT.md and README.md for matching rules
and interface details. The existing NAS backup at
`/mnt/synology01/Other/MusicBrainzData/musicbrainz.sqlite` supplied the
local database. Only those two files are needed. There is no daemon,
builder, JSON dump, Wikidata request or WST startup dependency.

The directory is root:wst 0750 and both files are root:wst 0440. Use
system Python (3.14.4 during verification) as the reader. Always supply
the database path because the upstream default points to Steve’s SSD.

```bash
provider=/opt/musicMetadata
sudo -u wst python3 -B "$provider/lookupSong.py" --db "$provider/musicbrainz.sqlite" \
    --artist U2 --title Gloria --collection rock --json
sudo -u wst python3 -B "$provider/lookupSong.py" --db "$provider/musicbrainz.sqlite" --selfTest
```

For a replacement, stage a new file separately, check the source digest,
build metadata and SQLite structure, then compare lookup results before
switching files with no outstanding readers. Keep the provider outside
`/opt/wst`, the catalog, and WST backup membership. Re-create it separately
from the pinned module and NAS database after a host loss. The existing
backup utility’s explicit file list and compatibility rules remain unchanged.

| File | SHA-256 |
|---|---|
| lookupSong.py | `831ee87c99b91855d103281828aa8224dcd875499a846f4990e5334c56e59155` |
| musicbrainz.sqlite | `7b6ba6ae5158faf690069af06a327ae550ca1f2c45c4cb83054141d885bbd883` |

The 15,540,740,096-byte copy matched Steve’s SSD reference by SHA-256.
SQLite `quick_check` returned `ok` on that identical SSD file. The scan
on wxclock was stopped to limit random reads. On wxclock the build metadata
reported December 19 dumps, a December 23 build, zero parse errors,
3,074,727 artists, 2,941,045 works, 41,354,088 recordings and 6,030,001 releases.

## Verification results

All 17 rows of `--selfTest` on the staged copy matched Steve’s output
apart from timings. Compare the years in order, since batch exit status
alone does not verify matches.

| Collection | Expected and observed years |
|---|---|
| Rock | 1981, 1981, 1980, 1964, 1994, 2006, 1968, 1975, 1971 |
| Big Band | 1939, 1941, 1938 |
| Ragtime | 1902, 1899, 1901 |
| Country | 1955, 1973 |

After the rename the CLI returned U2’s *Gloria* (1981, *October*, English,
Ireland). Python import with `openDb` and `lookupSong` returned 1899 from
the composer year for Scott Joplin’s *Maple Leaf Rag*. The initial *Gloria*
lookup took 46.2 seconds on rotating storage during concurrent verification.
A repeat took 272 ms. Measure throughput before planning catalog processing.
No WST metadata integration or population was performed.

Wxclock stayed active and enabled on `1.0.0rc2+notify.1`, PID 771527,
zero restarts. Steve reached the Tailscale URL with HTTP 200. The production
database SHA-256 before and after was
`cea49a26c5337f157616fba35987838795c42538a05652faf49b8d76b9d4a89b`.
Read-only checks found 5,660 tracks, zero catalog problems, two playlists
with 955 and 500 memberships, four games, 3,844 deck entries and 107 rounds.
Both backup timers stayed active. No backup, notification or physical
playback acceptance was performed as part of this change.

Steve’s isolated loopback launch served OpenAPI and shut down cleanly.
The installed SSD helper reported active automount and exFAT. Removal was
simulated only. The following repository checks passed (134 tests).

```bash
.venv/bin/python -m pytest -q tests/test_remove_extreme_ssd.py tests/test_database_initialization.py \
    tests/test_sync_music.py tests/test_wxclock_startup.py tests/test_wxclock_backup.py
.venv/bin/ruff check
git diff --check
```
