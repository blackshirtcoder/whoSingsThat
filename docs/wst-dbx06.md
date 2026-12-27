# WST-DBX-06 — Recording metadata during Reconcile Catalog

December 26, 2026. Repository implementation and disposable verification only.
Charlie accepted DBX-06. For actual production timing, coverage and recovery
see [DBX-09](wst-dbx09.md).

## Using the existing operation

In this checkout, choose **Administration → Catalog Songs → Reconcile Catalog**
for the initial population and for later updates. [Music synchronization](wxclock-music.md)
remains separate. After a successful catalog commit WST checks every incomplete
recording under the top-level `Rock/` and `Country/` directories, including
unchanged recordings. It uses the stored artist and title and passes the
lowercase collection to [musicMetadata](wst-dbx05.md#musicbrainz-on-wxclock).
Rows missing an artist or title are skipped. Complete rows need no lookup.

The worker loads the trusted `/opt/musicMetadata/lookupSong.py` only when
needed. It opens the adjacent `musicbrainz.sqlite` read-only once per pass,
orders requests by artist and title for cache reuse and disables Wikidata.
There is no provider dependency at startup, during play, during sync or
during Rebuild Catalog. Rebuilding replaces the catalog and drops previous
values. Run Reconcile Catalog afterward to populate the new rows.

| Nullable column on tracks | Provider field | Meaning |
|---|---|---|
| `release_year` INTEGER | `year` | Original release year per provider rules |
| `sung_language` TEXT | `sungLanguage` | ISO 639-3, including comma-separated codes and instrumental `zxx` |
| `artist_country` TEXT | `artistCountry` | ISO 3166-1 alpha-2 |

These columns exist for every recording. Each value fills only a SQL NULL.
Ordinary reconciliation preserves existing values, including on relocation
or a tag edit. A missing field has no effect on Catalog Problems or gameplay
eligibility. Counts measure what the provider returned, without independent
verification of the matches.

The progress dialog shows recordings checked, updates committed and lookup
failures. The results include remaining incomplete recordings. The original
cancellation gate closes at Database Update. The maintenance reservation
continues through the metadata pass, so **allow time before starting a game**.
Closing the progress dialog leaves the worker running. Lookups hold no catalog
write lock. Changes commit in batches of up to 25 recordings. A failed lookup
leaves that row for a later pass and processing continues. If the provider
cannot open or a batch fails, the results warn that processing stopped.
Check the server log and use Reconcile Catalog again. The filesystem
reconciliation and earlier committed batches stand.

## Disposable acceptance

A SQLite online backup from a read-only wxclock connection supplied a private
copy on Steve. WST's `open_database` upgraded the copy from
`0001_wst_production_baseline` to `0002_recording_metadata` and reopened it.
The internal population function ran on the copy using Steve's matching
module and SSD database. Synthetic MP3 tests exercised the complete
reconciliation path. No music scan ran against the operational library.

| Collection | Tracks | Year filled / missing | Language filled / missing | Country filled / missing | All three | None |
|---|---:|---:|---:|---:|---:|---:|
| Rock | 4,078 | 4,048 / 30 | 3,496 / 582 | 4,077 / 1 | 3,496 | 1 |
| Country | 500 | 482 / 18 | 412 / 88 | 479 / 21 | 405 | 10 |
| Total | 4,578 | 4,530 / 48 | 3,908 / 670 | 4,556 / 22 | 3,901 | 11 |

All three fields remained NULL for 999 BigBand & Jazz (mine) and 83 Ragtime
tracks. All 5,660 recordings remained catalog-eligible, with zero Catalog
Problems. Integrity, foreign keys and backup inventory passed. The copy
retained two playlists, 1,455 memberships, four games and 3,844 deck entries.
The live database SHA-256 matched the DBX-05 record after sampling.

| Artist | Recording | Year | Language | Country |
|---|---|---:|---|---|
| Falco | Der Kommissar | 1982 | deu,eng | AT |
| AC-DC | Chase the Ace | 1986 | zxx | AU |
| Alan Jackson | Don't Rock the Jukebox | 1991 | eng | US |
| Flatt & Scruggs | Foggy Mountain Breakdown | 1950 | zxx | US |
| Ambrosia | How Long | — | — | US |

## Storage timing

On Steve the integrated function filled at least one value for 4,567 rows
in **82.26 seconds** (55.7 lookups per second). A second pass checked
only the 677 incomplete rows in **4.56 seconds**, updated zero rows and
left the database byte-for-byte unchanged. Both passes had zero skipped
rows and zero lookup exceptions. Times exclude the filesystem scan.

On wxclock the installed provider ran 40 lookups in **105.803 seconds**
on rotating `/dev/sda2`, with one open connection. The first 20 Rock
lookups took 58.844 seconds and the next 20 Country lookups took 46.959.
Median lookup time was 2.090 seconds, ranging from 0.195 to 13.445.
All 120 field results agreed with the full SSD pass, including NULLs.
The sample used Python's `Random(6).sample` on each collection in track ID
order, Rock first, with no cache flush. It measured provider calls only.
At that sample rate 4,578 lookups would take about 3 hours 22 minutes.
This is a rough extrapolation. The full run groups artists and cache
conditions vary. No full wxclock run was performed.

## Recovery compatibility

The checkout's backup verifier accepts the two exact schema and revision
pairs and preserves the existing manifest format. At DBX-06 the installed verifier
still expected the baseline. For each upgrade, stage a matching
application release, update the backup release pins and verifier, and test
capture and recovery with both database generations. The new Python modules,
migration and browser asset belong in the application package. Deployment
file membership is unchanged. Recover the provider separately per DBX-05.
Roll back using a pre-upgrade database with the matching old application.

## Repository verification

The full Python suite passed (1,415 tests), as did all 147 JavaScript
tests, the Catalog browser regression with Firefox 155.0 and Playwright
1.56.0, Ruff and `git diff --check`. See [development](development.md)
for the commands. Tests cover baseline upgrade, backup revision matching,
retries after partial results, provider absence, exceptions, new admissions,
relocation, eligibility and the existing maintenance dialog. Production
deployment, physical listening and scheduled backup acceptance remain separate.
