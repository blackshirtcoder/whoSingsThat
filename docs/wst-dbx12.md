# WST-DBX-12 — Integrated production deployment

Wxclock is running `1.0.0rc2+dbx.12` as of December 27, 2026, 11:20 Pacific.
Charlie formally accepted [DBX-10](wst-dbx10.md) and [DBX-11](wst-dbx11.md)
on Steve. Automated deployment checks passed.

## Physical acceptance

On December 27 Charlie formally accepted DBX-12 after playing a two-player
game served by wxclock with Steve and his Pixel. He confirmed audible
playback, individual surrender, immediate playback termination when both
gave up, normal round progression and negative Neither scoring. The
migration default was zero. The subsequent production setting was −30.

## Release and recovery point

The offline build includes the reviewed working tree. The base commit
alone cannot reproduce it. The [backup reader](../tools/wxclock_backup.py)
pins all three release inputs under `/root/wst-dbx12-20261227/release`.

| Item | Identity or SHA-256 |
|---|---|
| Base commit | `504b336cf58416a600ce8a3003f8bd61c40b9416` |
| SOURCE-SHA256SUMS | `226e8ff232b7f939fc67212ea401b04ee7e6dc7b6c791d5d0e2bad7e27bac9f4` |
| Offline tar.gz | `8ad49f3d4b732538c0a83ee6cba9901addccfcfa6e9bf2aedb3bf3ac26851758` |
| Application wheel | `08e9a078f71103913684534a9704c744816d051f57fd9b521727565deaa608da` |
| Stopped SQLite backup | `eb6b87b136ede91ac5270aaaf1d8f3b25b7734f57583cb213530cc91c8dc34eb` |
| Logical digest before migration | `3620fc84599f98bdedff2583ea6ef9caaa6318a06a54f471afd1200959d34ed6` |
| Logical digest after migration | `5d4cd1f53f15a7ef6b4c456fd8a21e825892455524f6818ae36ba65239e45d2a` |

The DBX-09 pre-change deployment capture reported unchanged. A private
online copy rehearsed the migration. With gameplay and maintenance idle,
WST stopped at 19:20:04 UTC. There were no open database handles. The
verified stopped backup at `/var/backups/wst/pre-dbx12-20261227/wst.sqlite3`
matched the rehearsal source. Preserve it with `/opt/wst/venv.pre-dbx12`
for [rollback](wxclock-recovery.md#dbx-12-scoring-migration-and-rollback).

The fresh venv retained CPython 3.14.10 and the 59 locked dependency wheels.
Bundle verification, pip check as wst and 3,601 installed wheel file checks
passed. Startup migrated **the existing /var/lib/wst/wst.sqlite3** from
`0002_recording_metadata` to `0003_neither_score`. HTTP was ready by
19:20:27 UTC. No database replacement, reconciliation, enrichment, music
sync, schedule change or unrelated service change was needed.

## Production verification

The migrated copy matched the rehearsal and a fresh online copy after
browser checks. SQLite integrity, foreign keys and all table counts passed.
All unchanged tables matched by logical digest. All prior columns matched
in scoring configuration and completed games. Only the revision and new
Neither fields changed.

- All 5,660 recordings remained eligible with zero catalog problems.
  Every fingerprint recomputed correctly. All manual edits were preserved.
  Year, language and country were populated on 4,558, 4,578 and 4,568
  recordings respectively.
- All 13 playlists, 6,817 direct memberships and six inclusions matched.
  Recursive SQL, game resolution and the live API agreed on every member
  of every playlist with zero exclusions. Export All returned 13 playlists.
- All seven games reloaded with matching history hashes. The 4,557 deck
  entries include 165 completed, one skipped, two voided and 4,389 unplayed.
  Existing snapshots gained zero for Neither. Missing snapshots stayed
  unavailable. Artist, Title and Both remained 20, 20 and 60 with maximum
  multiplier 3. Administration and game discovery both reported Neither 0.
- Firefox on Steve allowed only GET and HEAD requests during the live
  Administration check. Each filter returned the exact recording IDs
  independently selected from the catalog response. The bulk dialog
  matched the 17 artist results. No changes were submitted.

| Filter | Selection | Recordings |
|---|---|---:|
| Collection | Rock | 4,078 |
| Directory | Country | 500 |
| Status | Media problems | 0 |
| Missing metadata | Any missing field | 1,107 |
| Release year | 1980–1989 | 2,039 |
| Sung language | English | 4,304 |
| Artist country | United Kingdom | 1,033 |
| Title | love | 288 |
| Artist | beatles | 17 |

Steve reached [wxclock.local](http://wxclock.local:8000/), the
[LAN address](http://192.168.1.49:8000/) and
[Tailscale address](http://100.126.165.88:8000/). Each served the game,
Administration, correct version, settings, playlists, game history, idle
maintenance, WebSocket discovery and 4,096 bytes of actual audio via HTTP
206. WST was enabled and active with zero automatic restarts, the input
unit succeeded and music was read-only in the service namespace. The
journal check found no warnings, errors, tracebacks or HTTP 5xx responses.

## Isolated writes and multiplayer on wxclock

A temporary loopback service ran the release wheel as wst on a private
copy with two copied recordings. Production storage, backups, provider
and notification access were masked. The service stopped and its temporary
media was removed. No test playlists, recordings or games entered production.

- Bulk edits changed year, language and country on two recordings.
  Full details matched the expected changes. Stale retries returned 409.
- Names retained punctuation and trimmed surrounding whitespace. A slash
  returned 422. Export used the safe WST prefix. Review, rename on conflict
  and import preserved both members.
- A positive Neither value returned 422. The private copy saved −30.
  Two muted Firefox clients played a song. The first surrender disabled
  the button and updated the shared count. The last made Reveal Answer
  available in 80 ms on this run. The next round reset both buzzers and
  counts. A buzz and Neither produced −30 provisional, standings of 0 and
  −30, and archived awards of 0 and −30. The game closed normally.

The accepted DBX-10 and DBX-11 suites cover the wider UI, migration,
undo, race and reconnection cases. DBX-12 added an offline startup and
restart on Steve, 38 targeted backup and revision tests, Ruff, Git
whitespace checks and verification of the working tree against the
build manifest.

## Pre-acceptance backup verification

The installed reader round-tripped private copies of both revisions.
All seven retained daily packages (December 21–27) and both deployment
packages passed manifest and receipt checks and matched the NAS byte for
byte. Both queues were empty. Both timers stayed enabled and active.

The standalone [recovery instructions](wxclock-recovery.md#independent-restoration)
now recognize DBX-12. Their offline rebuild passed on Steve. The installed
reader uses the documented root mode 0750, previously 0755. The installed
guide uses 0600. After updating the guide, the private deployment check
verified 16 members, 70,922,240 payload bytes and payload SHA-256
`131124acd2276fb960738f147e3a3b671be5dafd9969aff9ce47fbdf499f9b82`.
Format 1 and deployment membership are unchanged.

## Accepted deployment backup

DBX-13 closeout on December 27 followed the [deployment procedure](wxclock-recovery.md#deployment-acceptance).
The installed host files and pinned release inputs reproduced the private
payload above. Capture at 21:07:48 UTC produced the same digest. A repeat
capture reported unchanged. Only the deployment class was replicated manually.

| Retained generation | Release | Whole package SHA-256 |
|---|---|---|
| `20261227T210748599165Z` | DBX-12 | `54a91899f613b0f466fa671ef8bcf741ffe48485848f004cca344470f6fa0e8f` |
| `20261227T021350907208Z` | DBX-09 | `415478f8db45fecf55682675c7d07f78cd2ba1c43bdcd1a89b3c19890ebaafcd` |

Normal retention rotated DBX-04 off both tiers. The installed reader verified
both deployment manifests and release pins, seven daily packages, local
receipts and byte-identical NAS copies. SQLite integrity, foreign keys,
schemas and logical digests passed. Both queues were empty. WST retained
PID 1327280 with zero automatic restarts. Both timers stayed active and
enabled. Keep the stopped pre-migration recovery point for rollback.

## Scheduled backup evidence

[Schedule acceptance](wxclock-dbx04.md#scheduled-backup-acceptance) closed
December 26. The next natural capture ran December 27 from 09:45:00 to
09:45:02 UTC. Replication began at 09:50:00, published the database at
09:50:03 and verified the DBX-09 deployment at 09:50:11. The 13:50 and
17:50 retries succeeded.

The first metadata daily snapshot used `0002_recording_metadata`. It had
5,660 tracks, zero catalog problems, 13 playlists, 6,816 direct memberships
and six games. This preceded further play, catalog work and DBX-12.

- Whole package SHA-256 `da4ecf3f90c99b7984d085f86c99b349d1b0c2c99c12b4ae3dac2fbf07005dac`
- SQLite payload SHA-256 `b004a8351a0c85c30349b92f55063a4fb24afa68f5c3817c020ca4a89cfbe8f1` (3,780,608 bytes)

A temporary online copy after physical acceptance passed a private
package round trip at `0003_neither_score`. Its logical digest was
`e0fb0d50ff9731a2bb37b3a159ae267f95dccc21aef65f769db711f23b81da0b`.
Counts matched cutover and Neither was −30. No daily package was created
manually. The deployment package excludes the database and music.

## December 28 follow-up

After the natural 09:45 UTC capture and 09:50 UTC replication finish
(about 01:55 Pacific on December 28), run on wxclock without starting jobs.

```bash
sudo journalctl --utc -u wst-backup -u wst-replicate --since '2026-12-28 09:44 UTC' --until '2026-12-28 10:00 UTC'
sudo /usr/local/sbin/wst-backup status
sudo /usr/local/sbin/wst-backup restore database 2026-12-28
sudo /usr/local/sbin/wst-backup restore database 2026-12-28 --nas
```

Confirm successful timer runs, publication of the December 28 daily,
verification of the DBX-12 deployment and zero pending in both queues.
Compare the two private restore manifests and payloads. Expect identical
hashes, revision 0003, passing integrity and foreign keys, and the counts
above allowing for subsequent use. Check the scoring setting and history
on a restore copy. Record the hashes and results, then remove only the
two exact temporary restore directories per the [runbook](wxclock-recovery.md#independent-restoration).
Leave production in place. If replication is delayed, inspect the journal
and let the scheduled retry run.

### DBX-13 closed on December 28, 2026

The first scheduled daily at `0003_neither_score` passed. The wxclock
journal showed capture from 09:45:00 to 09:45:02 UTC. Replication started
at 09:50:00, verified NAS publication at 09:50:04 and verified deployment
`20261227T210748599165Z` at 09:50:12. Both services finished successfully.

| December 28 evidence | SHA-256 |
|---|---|
| Published package | `f47695a90ed7ce728b9ef3ea889f2b93482dd53e3127a1769a87021c8281bb5c` |
| Restored manifest | `4d969456260ab4feb027274635dbe08e283d87d6e43d54b748e1009594d2fb24` |
| SQLite payload (4,067,328 bytes) | `f667662fb4965f54aa29252aca364efd58fe82d98a96b089938eb2040f9e2a6d` |
| Logical digest | `a302529cb2ff70c818275b615ad592cbf570fb1f0b42a81051c62ed17bad87f3` |

Independent local and NAS restores produced byte-identical manifests
and databases. The installed reader verified the DBX-12 schema fingerprint,
revision, integrity and foreign keys. Comparison against the checksum-verified
stopped database found all 5,660 tracks including edits, 13 playlists, 6,817
direct memberships and six inclusions unchanged. Catalog problems remained zero.

All seven original games matched on every prior column including history
hashes. All related history rows survived, including 4,557 deck entries.
Those games retained Neither zero. Two subsequent games recorded −30,
bringing totals to nine games and 5,626 deck entries. Current Artist,
Title, Both and Neither were 20, 20, 60 and −30 with maximum multiplier 3.
Remembered playback duration changed from 45 to 30 seconds.

Only the two private restore directories were removed. Both queues still
reported zero pending packages and bytes. No jobs were triggered and no
production settings changed. This closes the last acceptance requirement
for [RC3](release-notes-v1.0.0-rc.3.md).
