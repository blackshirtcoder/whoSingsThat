# WST-DBX-09 — Integrated verification and wxclock deployment

Charlie formally accepted DBX-05 through DBX-09 on December 26, 2026,
including the revised playlist editor layout and physical checks. Use [Administration](http://wxclock.local:8000/admin) for
[Reconcile Catalog](wst-dbx06.md), [Catalog Songs](wst-dbx07.md) and
[playlist filters](wst-dbx08.md). Refresh an administration tab opened
before deployment. Steve’s preview instances are disposable.

## Release and cutover

On December 26, 2026 Pacific, wxclock moved from `1.0.0rc2+notify.1`
to `1.0.0rc2+dbx.9`. Like the notification build, this is an offline
working-tree build. The base commit alone cannot reproduce it. Verify
the build input manifest in the bundle and the [release pins](../tools/wxclock_backup.py).

| Item | Identity or SHA-256 |
|---|---|
| Base | `42a9b26616cbcd5b666edaa9899e01025613a1a2` |
| SOURCE-SHA256SUMS | `5c1d99a860568fb450d589bac54818ad275dd6346a742f538df76b312b6d6366` |
| Offline tar.gz | `a6b10f1bf50c6abda6c51f9126246ba3c1616d4ed0134ebdf0cf20ec9eb42291` |
| Application wheel | `cf7b536137fbc01f7e981816598251b2c166bdabcf69fa79b1d45efaac12279b` |
| Stopped SQLite backup | `ab9c55c739ee7021a42b40fdee3c54dd1f23de1d697f2fbaaa04f9c91f22fb2e` |
| Migrated logical digest before reconciliation | `7deb8620e8de51977ad4e1721839633b9f3b9ccf472ae0b1fe00ead0b7cc98c9` |

The verified previous runtime and wheelhouse plus locked pycountry
26.2.16 supplied 59 dependency wheels. Steve’s fresh offline install
initialized a new disposable database, started and restarted. Wxclock
verified both manifests and the complete bundle, rehearsed the migration
on a private online copy and round-tripped both schemas through the new
backup utility. The prior local deployment `20261226T045617490398Z`
and daily database `2026-12-26` restored into separate private paths.
Host files matched the accepted deployment. Pre-change capture reported
unchanged. Discovery and maintenance were idle before shutdown.

WST stopped cleanly. The verified snapshot is
`/var/backups/wst/pre-dbx09-20261226/wst.sqlite3`. Retain it together
with `/opt/wst/venv.pre-dbx09` for [rollback](wxclock-recovery.md#dbx-09-metadata-upgrade-and-rollback).
The protected release inputs are in `/root/wst-dbx09-20261226/release`.
The fresh venv at the final path passed pip check as wst. All 3,600 checked
wheel payload files matched. Service startup migrated the existing database
from `0001_wst_production_baseline` to `0002_recording_metadata` and
the live logical digest matched rehearsal. No rebuild, sync or music edits
were performed. Units, timers, firewall configuration, notify integration
and the [separate read-only provider](wst-dbx05.md#musicbrainz-on-wxclock)
were retained.

## Production reconciliation

Operation `e7d9fd77-4a5a-4556-9ccc-7929fb56210a` used the Administration
Reconcile Catalog endpoint once. A transient observer on wxclock recorded
UTC times and monotonic elapsed seconds in
`/root/wst-dbx09-20261226/reconcile.jsonl`. The operation began at
01:07:26.969 UTC on December 27. All 5,660 inspected files were healthy.
The first metadata observation at 01:10:35.406 UTC showed zero processed.
The running WST process held a read-only descriptor to
`/opt/musicMetadata/musicbrainz.sqlite`. The observer sampled once per
second around the transitions and every ten seconds during the bulk pass.

The final result reported **3,209.712 seconds (53 min 29.7 s)** including
discovery, inspection and commit. The observed metadata interval was
**about 50 min 22 s**, ending by 02:00:57.113 UTC. Use the terminal
`result.metadata` for totals. The last progress event preceded the final
lookup and batch commit. All 5,660 existing rows were unchanged by the
filesystem pass, with no additions, moves or outstanding problems.
All 4,578 lookups completed without skips, errors or interruption.

| Collection | Tracks | Year present / missing | Language present / missing | Country present / missing | Complete | Partial | None |
|---|---:|---:|---:|---:|---:|---:|---:|
| Rock | 4,078 | 4,048 / 30 | 3,496 / 582 | 4,077 / 1 | 3,496 | 581 | 1 |
| Country | 500 | 482 / 18 | 412 / 88 | 479 / 21 | 405 | 85 | 10 |
| Combined | 4,578 | 4,530 / 48 | 3,908 / 670 | 4,556 / 22 | 3,901 | 666 | 11 |

SQLite confirmed 4,567 rows gained data (99.8%) and 3,901 were complete
(85.2%). The 677 incomplete rows are eligible for retry. All three fields
remain empty for 999 BigBand & Jazz (mine) and 83 Ragtime tracks. These
counts measure coverage. They do not establish the accuracy of every match.

## Operational acceptance

- SQLite integrity returned `ok`, foreign keys were clean and the exact
  schema/revision pair passed. Every pre-existing track column matched
  the stopped backup. All fingerprints recomputed correctly. All three
  problem tables were empty. The installed resolver and HTTP endpoints
  agreed with stored membership for both playlists. All 5,660 recordings
  were catalog-eligible and long enough for 30 seconds. Only Die Prinzen’s
  *Anrufbeantworter-Song* (40.659 s) fell below the remembered 45 seconds.
  Both playlists qualified in full at either duration (955 and 500).
- All five games, 3,844 deck entries (106 completed, one voided, 3,737
  unplayed), history hashes, memberships, playback and scoring settings
  matched the stopped backup. History, portable export and defaults loaded.
- In Firefox on production, Country with any gap yielded 95 and Rock
  missing language yielded 582. The catalog rejected an invalid year.
  On ABC’s *I'm in Love with You* (1219), clearing and restoring each field
  persisted through the details API. Stale writes returned 409. After an
  automation timeout entering the country editor, the retry waited for
  keyboard navigation before leaving the cell. All original values matched.
- Production Source Songs IDs matched independent predicates over the
  catalog. Results included 1985 (219), missing language (1,752), missing
  artist country (1,104), German (163), multilingual (6) and instrumental
  (29). These are the production counts. The earlier DBX-08 preview used a
  separate snapshot. Rock, 1980–1989 inclusive, English and United Kingdom yielded
  538. Title containing `love` reduced that to 53, also confirmed by SQL.
  Add All Matching, Clear Filters, Undo and Redo preserved the expected
  draft sets. No live test playlist was saved.
- A temporary loopback service on wxclock ran the installed wheel with
  a private copy of the populated snapshot and 53 disposable MP3 copies.
  Production storage and notify were masked. Firefox saved and read back
  the exact 53 direct and resolved members. Two clients created and joined
  a game, prepared the deck, played, buzzed, revealed, scored and closed.
  The first harness checked an Audio Test selector after closure. The
  rerun confirmed Create Game was enabled. Both rounds appeared only in
  the test database. The temporary service stopped and its music copies
  were removed.
- Muted Firefox preview played, switched and sought past 30 seconds in
  all four collections on production. From Steve, wxclock.local, the
  LAN IP and Tailscale IP served the game, Administration, correct OpenAPI
  version, idle maintenance, both playlists, five games, 4,096-byte HTTP 206
  reads and WebSocket discovery with no active game. WST was active and
  enabled, PID 1065138 with zero automatic restarts. The journal showed
  no errors, warnings or HTTP 5xx responses during the checks. The input
  oneshot succeeded, live nft rules matched, the music mount was read-only
  and the process retained notify-publish membership. No reboot or external
  notification test was performed.

## Backup status

The private populated and final online snapshots under
`/root/wst-dbx09-20261226` passed package verification and shared logical
digest `6378c847d80eb9ab2ddc83f611eff3cd69366fa87303d4e5b5273abb746fe406`.
The final copy is `final.sqlite3`. Both retained deployment generations
and six daily dates remained in rotation with empty queues. The December
26 daily and latest accepted deployment restored from the NAS with the
same payload hashes as local restores. Both timers remained active and
enabled. The next natural daily backup is separate from this verification.

## Accepted deployment backup

After physical acceptance, the installed inputs matched the private
rehearsal. Capture at 02:13:50 UTC on December 27 (December 26 Pacific)
produced a 16-member, 70,912,000-byte payload matching the rehearsal
SHA-256 `42a31828d147f6964aea5cbd0fc5cabc1f1a71f82a33a51f924ccb31c10a1c44`.
Only the deployment class was replicated manually.

| UTC generation | Release | Whole package SHA-256 |
|---|---|---|
| `20261227T021350907208Z` | DBX-09 | `415478f8db45fecf55682675c7d07f78cd2ba1c43bdcd1a89b3c19890ebaafcd` |
| `20261226T045617490398Z` | DBX-04 | `f7154d411446cb46b214ef20df6de57414ec40ec3e578642d0ac53c148f74145` |

Normal retention rotated `20261224T173531082865Z` off both tiers.
The installed reader verified both deployments and all six daily
packages against their manifests, local receipts and byte-identical NAS
copies. Both queues were empty. WST retained PID 1065138 with zero
restarts. The [December 26 scheduled cycle](wxclock-dbx04.md#scheduled-backup-acceptance)
closed the schedule check. Deployment backups exclude the live database.

## Repository verification on Steve

Locked environment and dependency checks, 1,416 Python tests, 151 Node
cases, all 13 [Firefox runners](development.md#firefox-regressions),
Ruff and `git diff --check` passed. Firefox 155.0 with Playwright 1.56.0
logged the earlier background `Target closed` exception during viewer
teardown. The runner completed all assertions and exited successfully.

## Physical acceptance

Charlie confirmed all DBX-09 physical checks passed on wxclock, including
audible playback of 38 Special’s *Against the Night*, switching to
Al Dexter’s *Pistol Packin' Mama* and playback after seeking.
