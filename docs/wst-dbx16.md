# WST-DBX-16 — Expanded recording metadata

Charlie formally accepted DBX-16 after production catalog maintenance.
See [field acceptance](#field-acceptance) for the corrected catalog and backup evidence.

## Reconcile Catalog

Use **Administration → Catalog Songs → Reconcile Catalog** after music
changes or to retry gaps. This operation reserves maintenance through
enrichment. Closing the dialog leaves the worker running. Music sync
is separate. Rebuild replaces catalog rows and discards corrections.

| Top-level directory | Provider collection |
|---|---|
| Rock | rock |
| Country | country |
| BigBand & Jazz (mine) | bigBand |
| Ragtime | ragtime |

After the catalog commits, WST checks incomplete rows including unchanged
recordings. It passes stored artist and title sequentially through one
read-only connection, skipping blank inputs. It fills only SQL NULL
release_year, sung_language and artist_country from year, sungLanguage and
artistCountry. Complete rows bypass the provider. No genre or schema change.

The provider tries MusicBrainz first. Missing years can trigger online
searches using artist and title or work identifiers. Big Band dates after
1950 may trigger an earlier pressing search. Performance dates can precede
reissues. Ragtime years can reflect composition or publication. A missing
language or country alone does not trigger online research if the provider
already found a suitable year. A result can still lack any or all fields.
Review historical matches before relying on them.

Cancel before Database Update to leave the catalog unchanged. Cancellation
pauses during the transaction and becomes available again during enrichment.
The active lookup finishes and WST saves the partial batch. A successful
catalog result can therefore show canceled enrichment. Checked counts
include skipped and failed attempts. Remaining gaps include unprocessed
rows. Updates commit every 25 candidates and at the end. Run Reconcile
Catalog again to retry incomplete rows. There is no overall deadline.
The provider defaults to a 30-second online budget per recording with
bounded retries. Total lookup time also includes local disk reads.

## Matched provider installation

Use the [rollback and recovery procedure](wxclock-recovery.md#dbx-16-provider-and-rollback).
The provider repository is git@github.com:blackshirtcoder/musicMetadata.git
at f4b51ebfd7ccef74290eec7e0ba3bbe465b8876a. Export the three files together
with git archive. No extra dependencies are required. Use a new private
staging directory on the same filesystem as /opt/musicMetadata.

| File | SHA-256 |
|---|---|
| lookupSong.py | b05272fd8901c2833f599944844d0441fcf10589cfe7b292c9c3ac3b04cc1589 |
| onlineCache.py | 8d95ff510356cc5d79c0ed6c46881e113d12fa56b40ba8b179bde3f4f2e95a1e |
| onlineSources.py | 044a403c8c1c943ef5abebc1a8de3c21e3fc869bbabf2051bebc8d1f769aa3d9 |
| musicbrainz.sqlite | 0b1283117b807ca70f7f218c5de2bc539675404b70f08f93bd1930d149187bbe |

Steve's /mnt/extreme-ssd/music-metadata/db/musicbrainz.sqlite and
~/NAS/Other/MusicBrainzData/musicbrainz.sqlite both match at 15,582,461,952
bytes. The adjacent NAS musicbrainz.sqlite.20261223.bak matches the
[DBX-05 digest](wst-dbx05.md#musicbrainz-on-wxclock). The NAS README
still describes that older build. Keep both generations separate.

Add these settings under [Service] in the wxclock base unit, preserving
the existing restrictions.

```ini
CacheDirectory=musicMetadata
CacheDirectoryMode=0700
```

Add these paths to /etc/wst/wst.conf.

```ini
MUSIC_METADATA_CACHE_PATH=/var/cache/musicMetadata/onlineLookupCache.json
MUSIC_METADATA_DISCOGS_TOKEN_FILE=/etc/musicMetadata/discogs-token
```

Use the WST interpreter with -I -B -u and the service account. Run
lookupSong.py --db /opt/musicMetadata/musicbrainz.sqlite --offline --selfTest
for isolated offline verification. Expect Rock years 1981, 1981, 1980,
1964, 1994, 2006, 1968, 1975, 1971, Big Band 1939, 1941, **1937**,
Ragtime 1902, 1899, 1901 and Country 1955, 1973. The suite also checks
transient failures, cache safety and the online budget. For a network
check, use the service sandbox, verify a successful authenticated search,
then repeat from another process with network access blocked. Never print
the credential, request headers or full environment.

## Repository verification

Steve passed 1,457 Python tests, 152 JavaScript cases, the Firefox 155
Catalog Songs runner, Ruff and diff checks. The HTTP cancellation test
pauses the first lookup, cancels via the API, checks the committed result
and resumes with only the remaining recording.

## Deployment artifacts

The private build uses base 13df2047207967e18c5cec12604d8d3eda573570
plus reviewed changes, with version 1.0.0rc3+dbx.16 only in staging.
The existing locked dependency set and CPython 3.14.10 are unchanged.

| Item | SHA-256 |
|---|---|
| SOURCE-SHA256SUMS | 4a5e02c7b518c196b3801174b6ca1e95f913c329d1bc6d8b691a6bb5ad7c9094 |
| Release tar.gz | 9ff955d25443e72ba1497bf197d760d95fcb8c9835dbb03a45126e8aded538f6 |
| BUNDLE-SHA256SUMS | ca74f7728327db9372e71193cb2dc6ad9e92f9ca4d5dfecbf68109cfa09f9945 |
| Application wheel | a9fa4fd5009e277d926906c6714504cad8fdfb88eda5375a340ef203297603a0 |

## Production verification on December 28, 2026

The pre-change capture reported unchanged. A cold WebSocket check timed out
during concurrent hashing. After the reads completed, gameplay and maintenance
were idle. The live baseline included a tenth game since DBX-15, so the
audit compared the current deck entries including their recorded years.
Rehearsal, stopped copy and restarted service agreed on logical digest
bd1caf34ed3cbcc771c8b9312f7b16d3eb190ad76c025044664475f39a7fae04.
The stopped recovery file under /var/backups/wst/pre-dbx16-20261228 has
SHA-256 317859662799068dce6e11dab93f243b51d9496d388c611cd9f462326fc89027.
Both provider generations matched their respective NAS databases. WST
retained its database inode. The fresh venv passed dependency checks and
3,602 installed file checks. HTTP was ready at 19:15:56 Pacific.

- With service restrictions and isolated Python, Gloria returned 1981,
  Jolene 1973, Sing, Sing, Sing 1937 from a performance date and Maple
  Leaf Rag 1899 from composition. Joseph Lamb's American Beauty Rag missed
  offline and returned 1913 through IMSLP. An authenticated Discogs search
  succeeded. A fresh process as wst in the running unit's mount namespace
  and environment read the credential, imported the provider and replayed
  the cached Discogs result with socket connections blocked.
- Hostname, LAN and Tailscale checks passed HTTP, idle WebSocket discovery,
  playback settings, playlist and game counts and a 4,096-byte audio range.
- All eight December 21–28 daily packages and both retained deployments
  passed local package and receipt checks. The 16-member candidate
  deployment payload matched the private rehearsal at 70,922,240 bytes,
  SHA-256 42c7f46c6da9d49c3d02136eb490543efc5b10ae7fd8ba251f611b367f921dc4.
  The private release directory on wxclock is
  /root/wst-dbx16-20261228/release.

## Initial production reconciliation

The Administration operation started at 19:16:29 Pacific and took
**27 min 42.6 s**. Discovery and analysis took about 4 min 57 s.
All 5,660 files were unchanged and eligible, with zero catalog problems.
All 1,107 incomplete recordings were processed sequentially. No lookup
exceptions, skips, interruptions or cancellations occurred. No full lookup
took 30 seconds or more. The provider handles network errors internally
and does not expose per-request retries or timeouts to WST.

Each pair shows before → after. Complete means all three fields, partial
means one or two, and unresolved means all three missing.

| Collection | Tracks | Year | Language | Country | Complete | Partial | Unresolved |
|---|---:|---:|---:|---:|---:|---:|---:|
| Rock | 4,078 | 4,076 → 4,076 | 4,078 → 4,078 | 4,078 → 4,078 | 4,076 → 4,076 | 2 → 2 | 0 → 0 |
| Country | 500 | 482 → 497 | 500 → 500 | 490 → 490 | 477 → 487 | 23 → 13 | 0 → 0 |
| BigBand & Jazz (mine) | 999 | 0 → 878 | 0 → 373 | 0 → 975 | 0 → 372 | 0 → 622 | 999 → 5 |
| Ragtime | 83 | 0 → 71 | 0 → 19 | 0 → 83 | 0 → 17 | 0 → 66 | 83 → 0 |
| Total | 5,660 | 4,558 → 5,522 | 4,578 → 4,970 | 4,568 → 5,626 | 4,553 → 4,952 | 25 → 703 | 1,082 → 5 |

A track-ID comparison verified all 13,704 previously populated values,
including corrections. WST added 2,414 values to 1,092 rows. All other
track fields matched. The maintenance timestamp advanced. Database
integrity and foreign keys passed. Fingerprints, playlist resolution
and history hashes passed. All 13 playlists, 6,817 memberships, six
inclusions, ten games, 8,553 historical deck entries, playback preferences
and scoring matched. All three access routes passed again. WST was active
and enabled with zero automatic restarts. The service journal check found
no warnings, errors, tracebacks or HTTP 5xx responses. Both queues were
empty and timers active. The [December 29 natural backup](wst-dbx15.md#scheduled-follow-up)
passed during closeout on December 29.

### Research notes

Of 878 Big Band years, 586 were through 1950, 292 were later and 159
were after 1965. The earliest results include work dates for King Cotton
(1895), O Sole Mio (1898) and Turkey in the Straw (1900). The latest
include MusicBrainz compilation dates for Bob Crosby's Shortnin' Bread
(2025, collection covering 1936–42) and Sam Donahue's I've Found a New
Baby (2026). The provider retained these when earlier pressing searches
did not resolve them. These are review candidates. No speculative changes
were applied. The five fully unresolved tracks are Ina Ray Hutton's Blues
in the Grove, Devil's Kitchen and Paramount on Parade and Ralph Flanagan's
Dress Blues and Stop, Look & Listen. Missing languages were left blank.

The persistent JSON cache grew from 4 to 1,269 entries (952 successful,
317 definitive misses), 812,036 bytes at 0600 in the 0700 directory.
A fresh, network-blocked process replayed all 1,107 original candidates
using read-only snapshots, the installed provider and the persistent
cache. All previously missing fields reproduced the saved results,
including remaining NULLs. Of those recordings, 678 consulted the cache.
All 1,839 cache reads were satisfied across 1,268 distinct keys (1,522
positive reads and 317 cached misses). No HTTP call was needed. This
measures warm reuse. The initial pass did not expose a cache hit rate.

The replay attributed 215 Big Band years to MusicBrainz performance dates,
201 to Discogs and 51 to Internet Archive 78s. Discogs also supplied the
15 Country additions. Ragtime had 21 MusicBrainz composition years and
50 online years. Source attribution is diagnostic only and can change
as shared cache entries accumulate. WST stores just the three fields.

## Field acceptance

Charlie formally accepted DBX-16 after manual and bulk metadata corrections,
canonical NAS filename and artist attribution changes, music synchronization,
reconciliation with enrichment, playlist membership replacement and obsolete
catalog cleanup. The two Fred Astaire versions of *Puttin' on the Ritz*
validated the [canonical correction workflow](wxclock-music.md#correct-a-canonical-recording-and-preserve-playlist-membership).
Both the 1930 and 1946 recordings have the corresponding year, eng, US
and one direct playlist membership each. Both MP3s matched their NAS
originals byte for byte. The Taco recording remains separate.

Closeout used a read-only source and a private SQLite snapshot. No repeat
enrichment, sync or catalog edits were performed. After Charlie's changes,
5,439 of 5,660 tracks had all three values. Year, language and country
were present on 5,522, 5,596 and 5,626 tracks. All recordings were eligible
and no catalog problems remained. Integrity, foreign keys, fingerprints,
all ten archived game hashes and all 13 resolved playlists passed. There
were 6,817 direct memberships, six inclusions and 8,553 deck entries.

## Accepted deployment backup

The installed reader reproduced the rehearsed payload from the live files
and private release directory. The repeat capture reported unchanged.
Deployment-only replication verified both retained generations. Normal
two-generation retention rotated DBX-12 off both tiers.

| Generation on wxclock and NAS | Release | Whole package SHA-256 |
|---|---|---|
| `20261229T074247818408Z` | DBX-16 | `42ba395b221fcac67fe4582a3e6530105ab8108287a042928189e098048bd4f5` |
| `20261228T163038374329Z` | DBX-15 | `a7ac22a271d5aee3aedfce38c9b598f8eb2f73aa75e3622f95efca06a617ed35` |

DBX-16 occupied 70,924,130 bytes including its manifest. The reviewed
16-member payload includes configuration paths only for Discogs and the
cache. The credential and cache remain outside the deployment and daily
database packages. Neither repository tracks those files. Recovery requires
separate credential provisioning and the [matched provider](#matched-provider-installation).

At closeout the provider GitHub master matched the approved revision and
all three installed modules matched the exported files. The installed,
SSD and NAS database hashes agreed. The credential remained wst:wst 0600
and the cache directory wst:wst 0700.

The [December 29 scheduled cycle](wst-dbx15.md#scheduled-follow-up) closed
the schema 0004 requirement. Both restores matched the corrected catalog.
Wxclock remained active with zero restarts. Both queues were empty and
the schedules were unchanged. The 41 focused metadata and backup tests,
Ruff and diff checks passed again on Steve.
