# WST-DBX-15 — DBX-14 production deployment

December 28, 2026. Charlie formally accepted [DBX-14](wst-dbx14.md) on
Steve and his Pixel. DBX-15 deployed `1.0.0rc3+dbx.15` with schema
`0004_deck_release_year`. Automated deployment checks passed. Charlie formally accepted DBX-15
after successful production gameplay and visual evaluation on Steve and
the Pixel, including large decks and the final Resolved Songs dialog.

## Production acceptance procedure

1. Reload [wxclock](http://wxclock.local:8000/) on Steve and open
   [the LAN URL](http://192.168.1.49:8000/) on the Pixel. For remote
   access use [Tailscale](http://100.126.165.88:8000/).
2. Create and join a game with distinct names. Select a composite
   playlist, confirm a speaker and play a song. Check audio, the gold
   counter and the white parent name on both devices. Buzz or both give
   up. Reveal the answer and confirm the year or `(----)`. Advance a
   round and check the previous answer disappears. Finish and close.
3. In [Administration](http://wxclock.local:8000/admin), check the same
   playlist in View Resolved Songs. Sort Year, Language and Country,
   inspect the membership dots and preview one song. Confirm the prior
   games are still listed in Game History.

## Cutover and recovery

The private offline build used the accepted working tree at base
`76eafab163f501c15622e11fe4a64a331fa5bcfa`. Only the staged package and
lockfile received the local deployment version. The transfer contains
the reviewed source manifest, CPython 3.14.10, the same 59 locked
dependency wheels and the application. RC3 and its tag are unchanged.

| Item | SHA-256 |
|---|---|
| SOURCE-SHA256SUMS | `051bdef2c9ac263aba2f326497056bfbd2ec0a6fceac513bbc16cdb251784d8c` |
| Release tar.gz | `6368f3430ca89b56c5c6c868d760156ab02d5d809cbbd6442f0c0e4ddae52f6b` |
| BUNDLE-SHA256SUMS | `8bf885b681abf8c9c8e9eb10002dd49e6423ba3e4ae52b1b8d82ac4ef97422f0` |
| Application wheel | `547856bb388c12a97dbc972304fbcce52b31004151e0f0e4f60ec8df2eff3a50` |
| Stopped SQLite backup | `f667662fb4965f54aa29252aca364efd58fe82d98a96b089938eb2040f9e2a6d` |
| Pre-upgrade logical digest | `a302529cb2ff70c818275b615ad592cbf570fb1f0b42a81051c62ed17bad87f3` |
| Post-upgrade logical digest | `f290e1c7392f9e307633e03e9d5d80cc9d470554a32d567f4807ac2e371734b9` |

All host files matched the accepted DBX-12 deployment. The pre-change
capture reported unchanged. A private online copy rehearsed migration.
With no game or maintenance active, WST stopped at 16:07:12 UTC. No
open database handles remained. The verified stopped recovery point
matched the rehearsal source. Keep
`/var/backups/wst/pre-dbx15-20261228/wst.sqlite3` and
`/opt/wst/venv.pre-dbx15` together for [rollback](wxclock-recovery.md#dbx-15-deck-year-migration-and-rollback).

The fresh venv passed pip check as wst and 3,602 installed wheel file
checks. Startup upgraded the existing `/var/lib/wst/wst.sqlite3` in
place, retaining its inode. HTTP was ready by 16:07:36 UTC. No catalog
scan, metadata lookup, music changes, timer changes or unrelated service
changes were performed. Steve’s temporary LAN listener was stopped.

## Verification

- The rehearsal, migrated database and post-browser snapshot agreed.
  SQLite integrity, foreign keys and all table counts passed. Unchanged
  tables matched by logical digest. Every prior deck column matched.
  All 5,626 historical entries retained unknown years, including 217
  completed, one skipped, three voided and 5,405 unplayed. All nine
  games reloaded with their original hashes.
- Every track row, including manual corrections, matched. All 5,660
  recordings were eligible and fingerprints recomputed correctly.
  There were zero catalog problems. Year, language and country were
  present on 4,558, 4,578 and 4,568 recordings respectively.
- All 13 playlists, 6,817 direct memberships and six inclusions matched.
  Recursive SQL, deck resolution and API membership agreed on every
  playlist with zero exclusions. Resolved metadata matched the catalog.
  Artist, Title, Both, Neither and maximum multiplier remained 20, 20,
  60, −30 and 3. Both playback preference rows matched.
- Steve reached the hostname, LAN and Tailscale routes. Each returned
  the new version, game, administration, playlist and history counts,
  settings, idle maintenance, WebSocket discovery and 4,096 bytes of
  actual audio via HTTP 206. WST was enabled and active with zero
  automatic restarts. The input oneshot succeeded, the service saw
  read-only music and the journal check found no warnings, errors,
  tracebacks or HTTP 5xx responses.
- Firefox on Steve used GET and HEAD only against live administration.
  A 1,130-song composite passed both directions of all three metadata
  sorts, read-only cells, Year alignment, single-line United Kingdom,
  Available label, membership indicators and preview selection.
- A separate loopback service ran the installed wheel as wst on wxclock
  with a disposable initialized database and two generated tones.
  Production data, music and backups were masked. Three Firefox contexts
  exercised pre-reveal privacy, reconnection, surrender, buzz, scoring,
  parent name, both year formats and completion. The scratch archive
  contained 1989 and NULL. The service, temporary data and tunnel were
  removed. No trial games or fixture data entered production.

## Backups and closeout

The updated reader round-tripped private database packages for revisions
0003 and 0004. Eight retained daily packages (December 21–28) and two
deployments passed manifest and receipt checks and matched the NAS byte
for byte. Both queues were empty and both timers remained active and
enabled. The final private deployment check verified 16 members,
70,922,240 bytes and payload SHA-256
`c7e71bad444d6438f7490307016565ff0a321ae872c77190cc470c776a11ea55`.
The installed backup reader and recovery guide match the repository.

## Accepted deployment backup

On December 28 at 16:30:38 UTC, the installed reader captured the
[accepted deployment](wxclock-recovery.md#deployment-acceptance) from
`/root/wst-dbx15-20261228/release`. All 16 reviewed inputs reproduced the
private payload above before capture. The repeat capture reported unchanged.
Only the deployment class was replicated manually. The new package was
70,924,130 bytes including its manifest.

| Generation on both tiers | Release | Whole package SHA-256 |
|---|---|---|
| `20261228T163038374329Z` | DBX-15 | `a7ac22a271d5aee3aedfce38c9b598f8eb2f73aa75e3622f95efca06a617ed35` |
| `20261227T210748599165Z` | DBX-12 | `54a91899f613b0f466fa671ef8bcf741ffe48485848f004cca344470f6fa0e8f` |

Normal two-generation retention rotated DBX-09 off both tiers. The reader
verified manifests, release pins, receipts and byte-for-byte NAS equality
for both deployments and all eight December 21–28 daily packages. Both
queues were empty. WST stayed active with PID 1623061 and zero automatic
restarts. Backup and replication timers were unchanged. Keep the stopped
pre-upgrade database and previous environment for rollback. No release
tag was created.

### Scheduled follow-up

**Closed December 29, 2026 during DBX-16 acceptance.** Both timers fired
naturally on wxclock. The 01:45 Pacific capture finished at 01:45:02 and
01:50 replication finished at 01:50:13. Both exited successfully. The
first daily at `0004_deck_release_year` carries release `1.0.0rc3+dbx.16`.
Independent local and NAS restores produced byte-identical snapshots.
Both passed SQLite integrity, foreign keys and package reconstruction.
Their logical digest matched the corrected production database before
and after the cycle, including all catalog and playlist changes.

| December 29 evidence | SHA-256 |
|---|---|
| Whole package, 4,782,388 bytes | `1256f4d638718878edceec5fa2c8aa5e4ff65dc6bb3e9875d5f9f14ffae36229` |
| SQLite snapshot, 4,780,032 bytes | `07f777cf3799c246441d3e0f55b0286b4957b45d072ca1be7d504fef7cb1b423` |
| Logical inventory | `cc1364174adc98f9103d9a49fb0a39546eeca1ec6276b272ef94af08041fe124` |

All nine daily packages (December 21–29) and both retained deployments
passed manifest and receipt checks and matched the NAS byte for byte.
Both queues were empty. See [DBX-16 field acceptance](wst-dbx16.md#field-acceptance).
