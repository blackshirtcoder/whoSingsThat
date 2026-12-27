# DBX-03 Steve trial · December 25, 2026

**DBX-03 complete.** Charlie accepted the automated catalog and playlist
checks and confirmed that [every listening check](#physical-listening-acceptance-on-steve)
passed. The [approved cleanup](#catalog-cleanup) preserved all game history.
Steve returned to travel mode at this checkpoint. [DBX-05](wst-dbx05.md) later retired it.
Wxclock was untouched.

| Final acceptance check | Verified result |
|---|---|
| Catalog | 5,660 healthy records with distinct, reproducible fingerprints |
| Catalog Problems | 0 |
| WST Carol and Jamie | 955 direct and resolved members, all eligible, zero exclusions |
| Completed game | Original 961-entry deck, 79 completed rounds and scores preserved |
| SQLite | Integrity check passed, zero foreign-key violations |

## Recovery point and baseline

The stopped Steve database and the SQLite backup at
`/var/backups/wst/pre-dbx03.QZqKT8EP/wst.sqlite3` passed integrity and
foreign-key checks. Their logical hashes including the schema matched.
Backup SHA-256 is `397081bdb730b785ca8d7e4abf52b15dffb77ac5c900a74d0e8d7acddf49d311`.
The owner-only directory `~/WST-DBX-03-20261225/` holds a byte-verified
copy, `before.sqlite3`, and the installed RC2 portable playlist export,
`before-playlists.json`. WST parsed all 961 selections with no omissions
or collapsed references. Use the SQLite copy for exact identity recovery.
The export carries artist and title references. Database recovery alone
does not restore renamed or removed audio.

All 5,183 catalog rows had valid media status, complete metadata and
distinct reproducible fingerprints. No catalog problems were recorded.
WST Carol and Jamie had 961 direct members, no children and 961 eligible
by stored status. One completed game had 961 deck entries, one participant,
one playlist reference and four songmaster events. The logical digest across
all five completed-game tables was
`73f75e62b4e3a61430914d9741f56ec954188ad274b04546596a6e216a555265`.

Four stored paths already differed from the SSD before sync. Both Cory
Hart entries had become Corey Hart and two Sonudgarden entries had become
Soundgarden. All four retained exact file size, duration and title. Three
were playlist members. Stored eligibility alone therefore overstated
pre-trial file availability.

## Filesystem evidence

The [shared utility](wxclock-music.md) previewed the exact four-folder
configuration now installed as `~/music-sync.json`. The original JSON,
inventory, preview log, per-file checksum comparisons, audio comparisons
and verification sums are private on Steve in `~/WST-DBX-03-20261225/`.
The original preview evidence is covered by `preview.sha256`.

| Collection | Steve MP3s | NAS MP3s | Proposed file transfers |
|---|---:|---:|---:|
| BigBand & Jazz (mine) | 999 | 999 | 0 |
| Ragtime | 83 | 83 | 0 |
| Rock | 4,101 | 4,078 | 68 |
| Country | 0 | 500 | 500 |
| Total | 5,183 | 5,660 | 568 |

The December 25 preview exited successfully in 1,667.634 seconds. The
5,662 source files include two non-MP3 files. Predicted transfer size
was 1,918,263,493 bytes. All 554 added paths and 77 removed files matched
the independently enumerated differences. The 78th deletion is the
directory `Rock/V/Vangelis~/`.

- All 54 new Rock paths matched 54 disappearing paths one to one by
  SHA-256 of the encoded audio stream using FFmpeg stream copy. Only one
  pair matched as whole files. This leaves the 23 approved unmatched
  removals. Audio equality alone does not predict WST track IDs.
- The remaining 14 transfers are same-path edits to Mötley Crüe's
  “Dr. Feelgood” and 13 Trammps files. Every pair had equal size and
  whole-second modification time, but different SHA-256 values. One
  pair also matched at nanosecond precision. Rsync flagged all 14 with
  `>fc........`. After apply, all 14 files matched the saved source
  hashes and a fresh source read.

Apply finished in 1,709.012 seconds. All 568 transfers, 78 deletions
and 1,918,263,493 transferred bytes matched the preview. Independent
enumeration confirmed all 5,662 selected files matched the NAS by path,
size and whole-second timestamp, including 5,660 MP3 files.

A final checksum preview completed in 1,683.365 seconds with zero
creations, deletions, transfers or transferred bytes across all four
collections. The trial used full checksums for preview, apply and
convergence. Each pass took about 28 minutes on Steve.

## Why the 14 edits escaped ordinary comparison

Charlie reproduced the cause using **MP3/Tag Studio v3.01**. On the
**General Tagging and Renaming** tab, **Preserve file date on tagged and
renamed files** was enabled. An ID3 edit could therefore change file
contents while retaining both the original length and the modification
time seen by rsync. Charlie disabled that option. Controlled tests then
confirmed that subsequent same-size ID3 edits advanced the modification
timestamp. Keep the option disabled. The change affects future edits.
The checksum trial already repaired the 14 historical differences.

## Required comparison behavior for the finished sync tool

- Normal preview and apply must use rsync's ordinary size and modification
  time comparison. Neither may silently checksum the full collection,
  including during preflight or post-run verification.
- Full-content comparison must require explicit opt-in for the invocation.
  Keep it available for exceptional filesystem reconciliation and integrity
  audits, including suspected timestamp preservation. A checksum preview
  must remain read-only. Writing still requires an explicit apply.
- Verify both modes with a disposable same-size edit. An advanced mtime
  should trigger ordinary transfer. With the original comparison timestamp
  restored, only the explicit checksum comparison should find the edit.

The original DBX-02 trial forced checksums. The [updated utility](wxclock-music.md#comparison-policy)
now implements this policy with an explicit `--checksum` flag independent
of `--apply`. All 45 sync tests passed. Real rsync fixtures detected an
advanced mtime normally. With equal size and mtime, the default preview
and apply skipped the edit, checksum preview identified it without writing,
and checksum apply transferred it. Tracing the wrapper and rsync children
showed zero read opens on unchanged fixture audio in either default mode.
Both checksum modes opened source and destination audio. Steve's normal
preview completed in 2.621 seconds with no changes. Only disposable
fixtures exercised apply under the new policy. WST fingerprints and
Reconcile Catalog remain independent of filesystem comparison.

## Steve-specific prediction

The original 77 disappearing Rock paths plus four older spelling changes
predict 81 missing records. Similarly the 54 new Rock paths plus those
four corrections and 500 Country recordings predict 558 admissions.
A read-only WST inspection of the synchronized tree against the recovery
copy matched these predictions. The catalog fingerprint includes artist
and title, so identical encoded audio can receive a new catalog identity
when a filename correction changes the parsed metadata.

## Initial reconciliation, before any playlist edits

The installed RC2 service opened `/var/lib/wst/wst.sqlite3` with the
expected SSD and volume guard. WST's Reconcile Catalog operation
`86bf3335-3996-4971-92a0-16e95080d36f` succeeded in 556.382 seconds.
The complete terminal response is `initial-result.json` in the private
trial directory. The initial catalog, problems, resolved playlist, export
and verified SQLite snapshot were saved before any replacements.

| Measure | Steve prediction | Actual |
|---|---:|---:|
| Recordings examined and healthy | 5,660 | 5,660 |
| Unchanged catalog rows | 5,102 | 5,102 |
| Updated to missing | 81 | 81 |
| Relocated | 0 | 0 |
| New Country / Rock | 500 / 58 | 500 / 58 |
| Catalog rows after reconciliation | 5,741 | 5,741 |
| Missing playlist members | 17 | 17 |
| Eligible playlist members | 944 | 944 |

All 5,183 existing IDs, paths, creation dates and fingerprints survived.
All 5,741 fingerprints were distinct and reproduced from stored facts.
Only missing recordings were reported. Duplicate recordings, ambiguous
relocations, fingerprint conflicts, invalid media and invalid metadata
each numbered zero. No rebuild or record deletion occurred. The 14
same-path edits needed file transfers but left catalog facts unchanged.
The four older spelling discrepancies add four missing rows and four
admissions to the filesystem-only prediction, including three extra
affected memberships. Do not assume Steve's baseline or IDs on wxclock.

## Replace in Playlists

Each row used WST's confirmation and apply workflow with
`delete_original=false`. The replacement was healthy and absent from the
playlist. The other 950 memberships were checked by ID. Seven pairs had
identical encoded audio. The three spelling corrections matched by title,
exact duration, size and unambiguous path correction. The Mellencamp pair
matched across the recording by sampled waveform comparison (median
absolute correlation 0.972), independently of its similar title.

| Old ID | New ID | Corrected recording | Evidence |
|---:|---:|---|---|
| 1576 | 5687 | Ambrosia — How Long | Identical audio |
| 2029 | 5692 | Billy Squier — Fast Times (The Best Years of Our Lives) | Identical audio |
| 2220 | 5696 | The Cars — Candy-O | Identical audio |
| 2376 | 5700 | Corey Hart — Never Surrender | Spelling |
| 2377 | 5701 | Corey Hart — Sunglasses at Night | Spelling |
| 2501 | 5702 | Don Henley — The Heart of the Matter | Identical audio |
| 2752 | 5704 | A Flock of Seagulls — The More You Live, the More You Love | Identical audio |
| 3152 | 5706 | The Human League — (Keep Feeling) Fascination | Identical audio |
| 3376 | 5710 | John Mellencamp — Key West Intermezzo (I Saw You First) | Waveform |
| 4453 | 5723 | Soundgarden — Spoonman | Spelling |
| 4661 | 5729 | Taylor Dayne — Tell It to My Heart | Identical audio |

## Approved consolidations

The six retained recordings were **already direct members**. Matching
audio passages at multiple offsets support each identification despite
encoding and timing variations. Charlie approved all six pairs.

| Missing entry | Existing healthy member |
|---|---|
| 1897 Bee Gees — Saturday Night Fever | 1893 Bee Gees — Night Fever |
| 2620 Erasure — Only You | 5099 Yaz — Only You |
| 3948 Phil Collins — Land of Confusion | 2861 Genesis — Land of Confusion |
| 3993 The Pretenders — I'm Special | 3991 The Pretenders — Brass in Pocket |
| 4103 Ramones — What I Like About You | 4264 The Romantics — What I Like About You |
| 4191 Rick Springfield — Think I'm in Love | 2564 Eddie Money — Think I'm in Love |

Steve's installed Replace in Playlists workflow confirmed both IDs in
each pair before applying the change. Each operation removed exactly one
missing membership, retained the healthy member and deleted zero catalog
records. The 11 previous corrections remained intact.

## Playlist verification before catalog cleanup

| Stage | Direct and resolved | Eligible | Excluded by stored status |
|---|---:|---:|---:|
| Initial reconciliation | 961 | 944 | 17 |
| After 11 one-for-one corrections | 961 | 955 | 6 |
| After six approved consolidations | 955 | 955 | 0 |

- WST's gameplay playlist resolver returned exactly the expected 955
  unique IDs. Every song qualified for both the remembered 45-second
  duration and the factory 30-second duration. The portable export parsed
  with 955 entries, no omissions and no collapsed references.
- Compared with the pre-consolidation snapshot, only the six approved
  playlist memberships changed. This left 5,741 catalog rows and 81 missing
  recording problems at that checkpoint. No playlist member had a catalog
  problem. All five completed-game tables matched the original baseline.
- The installed service returned HTTP 206 with the correct first 4,096
  bytes for all 955 playlist members and 18 additional tracks. FFmpeg
  decoded five non-silent seconds starting at 30 seconds for each of the
  15 listening samples below. Charlie subsequently verified playback by ear.
- The protected backup directory contains `initial.sqlite3` before
  corrections, `final.sqlite3` after the first 11 changes and
  **`consolidated.sqlite3`** after all 17. The private evidence directory
  holds corresponding reports, API results, exports and checksums.
  The pre-cleanup export is `consolidated-export.json`. The consolidated
  snapshot passed SQLite integrity and foreign-key checks and matched the
  stopped live database by logical hash including schema. Snapshot SHA-256
  is `507b40d009655db46a5ffaa7044eb23556277619eccbad498138a886328a00dd`.
  The service stopped successfully with MainPID 0 and startup disabled.

## Catalog cleanup

Steve's live report matched the verified consolidated snapshot. All 81
problems were missing Rock paths outside the current playlist.
The pre-cleanup report `~/WST-DBX-03-20261225/remaining-catalog-problems.csv`
lists each problem and track ID, old path, verified or approved counterpart
where known, archived deck outcome and recommendation.

| Cause | Records | In archived deck |
|---|---:|---:|
| Renames with identical encoded audio | 54 | 7 |
| Intentional source removals | 23 | 7 |
| Earlier Corey Hart and Soundgarden spelling corrections | 4 | 3 |
| Total | 81 | 17 |

After listening acceptance, Charlie authorized removal of all 81 obsolete
catalog records subject to a history preservation test. A fresh SQLite
backup, `pre-cleanup.sqlite3`, matched `consolidated.sqlite3` byte for
byte. The 81 missing IDs and paths matched the saved CSV. All 81 files
were absent and all 5,660 retained paths existed on the SSD.

### Disposable rehearsal and live operation

The rehearsal ran the installed RC2 application's **Delete Songs**
confirmation and execution endpoints on a disposable database copy.
The confirmation covered exactly the 81 missing IDs and no playlist.
Seventeen IDs appeared in the archived game deck. Fourteen were unplayed.
The three completed rounds concerned Billy Squier, The Pretenders and
Soundgarden. The archive retained its own song metadata, so removing
those catalog records required no changes to history.

After the rehearsal passed, the live confirmation matched the rehearsal
exactly. WST applied the same selection in one operation on Steve.
Both executions reported 81 deleted records, zero removed memberships
and zero affected playlists. No music files were deleted or catalog
rebuild performed.

### Preservation and shutdown evidence

- The game listing, details, standings and all 79 rounds returned by
  the history API matched before and after both operations. The installed
  history reader reconstructed the same game and reproduced its stored
  hash `4f5ab4d5394a9e6576ff6df1a3f916ee1abacc02ac1ca10e083ce5ebba3f00db`.
  All five completed-game tables also matched the pre-sync baseline,
  including all 961 original deck positions and four songmaster events.
- Every retained track row matched its pre-cleanup values. All three
  problem tables were empty. The playlist export and resolved membership
  were unchanged. The gameplay resolver excluded no tracks and all 955
  qualified at both 30 and 45 seconds. SQLite integrity and foreign-key
  checks passed on the rehearsal, protected snapshots and stopped database.
- The protected recovery directory `/var/backups/wst/pre-dbx03.QZqKT8EP/`
  holds both cleanup snapshots. The final `post-cleanup.sqlite3` SHA-256
  is `f8fce7bc846da5ddd5f057a2e85d8d632955d6e66a703c8d7c8d18f900c21092`.
  The owner's private trial directory contains the matching copies,
  `post-cleanup-playlists.json`, verification reports and the rehearsal
  and live API evidence. The CSV records the previous state.
- WST stopped gracefully. Steve reported `inactive`, `disabled`, MainPID 0
  and result `success`. The stopped database matched the final snapshot by
  logical hash including schema.

## Hold on wxclock

This hold applied at the end of DBX-03. See [DBX-04](wxclock-dbx04.md)
for the separately authorized production transition.

Steve acceptance is complete. Any wxclock transition requires separate
authorization. Preserve outstanding production backup and notification
acceptance work. Before any future transition take a fresh wxclock backup,
history baseline and playlist export. Follow the [startup transition](wxclock-music.md#transition-wxclock),
verify convergence and independently predict admissions and membership
impact. Never copy Steve's database or replay its numeric IDs. Capture
the initial result before any authorized corrections.

## Physical listening acceptance on Steve

Charlie confirmed every checklist item passed on December 25, 2026.
The playlist showed 955 songs. Each retained recording appeared once.
Charlie verified the intended recordings, audible playback, seeking,
switching between previews and the absence of unexpected interruptions
or playback errors. The listening check covered these 15 recordings.

| Check | Recordings |
|---|---|
| Six consolidations | Bee Gees — Night Fever · Yaz — Only You · Genesis — Land of Confusion · The Pretenders — Brass in Pocket · The Romantics — What I Like About You · Eddie Money — Think I'm in Love |
| Four corrected entries | The Cars — Candy-O · Corey Hart — Sunglasses at Night · Soundgarden — Spoonman · John Mellencamp — Key West Intermezzo (I Saw You First) |
| Collection samples | Johnny Cash — Ring of Fire · Abe Lyman — Farewell Blues · Charles L. Johnson — Crazy Bone Rag · Mötley Crüe — Dr. Feelgood · The Trammps — Disco Inferno |

For any future authorized repeat, use **Playlists → View Resolved Songs**
and **Catalog Songs → Available** in Steve Administration, then **Preview
Song**. Steve's service is normally stopped between travel sessions.
