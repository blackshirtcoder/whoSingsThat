# WST-DBX-10 — Administration enhancements

December 27, 2026. Charlie formally accepted DBX-10 on Steve, including
bulk metadata editing, revised playlist name validation and the final
Catalog Songs filter layout. [DBX-12](wst-dbx12.md) deployed it to wxclock.

## Accepted review on Steve

Open [Catalog Songs](http://127.0.0.1:8110/admin#catalog-workspace) in a
browser on Steve. The temporary user service `wst-dbx10-review` listens
only on loopback and ends at reboot. Its private directory under
`/tmp/wst10.EpGQmuO2/preview` holds an explicitly initialized scratch
database and generated MP3s. The 5,660 recordings, two playlists and
metadata are synthetic. Preview plays a quiet test tone. Edits are disposable.

Reload an existing Administration tab to pick up the refreshed controls.
The preview retains the edits from the first review. Choose **Rock**,
**Year range…** from **1980** through **1989**, **English** and **United Kingdom**.
The [combined filter example](dbx10/filters.png) showed 58 matches at
verification. Open **Set Metadata…** to see the same count for all matching
recordings. Cancel leaves the recordings untouched.

## Catalog Songs filters

The [desktop layout](dbx10/catalog-layout.png) uses five equal columns.
Artist, Title, Collection, Directory and Status occupy the first row.
Missing metadata, Release year, Sung language and Artist country align
below the first four controls. When Year range is active, From and
Through share the space below Status. Narrower screens wrap to three
or two columns.

Year, language and country share their controls and matching rules with
[Source Songs](wst-dbx08.md). Each field is optional. All active criteria
must match, including artist, title, collection, directory, status and
the existing **Missing metadata** filter.

- **Release year** accepts one catalog year, Missing year or an inclusive
  range. An incomplete or reversed range disables bulk editing until
  corrected. The bounds appear only for Year range.
- **Sung language** matches any listed language. Multilingual includes
  multiple codes or `mul`. Unknown and Instrumental are explicit values.
- **Artist country** matches the selected country of origin.
- To fill country gaps for English recordings from the 1980s, set the
  year range, choose English, and select **Missing country** in
  **Missing metadata**. Leave Artist country unrestricted.

Editing updates the menus, count and selection. If a value loses its
last match, the active filter stays in place with zero results until
changed or cleared. **Clear Filters** resets all nine filters and both
year bounds. It leaves the recordings unchanged.

Earlier review screenshots show [row selection](dbx10/selection.png)
and the [Set Metadata dialog](dbx10/bulk.png) before the extra filters.

## Editing behavior

- Click an artist or title to select one recording. Ctrl-click toggles
  individual rows. Shift-click selects a range in the current sort order.
  Changing filters drops hidden rows from the selection.
- **Selected recordings** is the default when rows are selected.
  **All matching recordings** includes offscreen matches and uses the
  whole catalog when no filters are set. The dialog uses the results
  displayed when opened. Refresh Table first to pick up external changes.
- Choose release year, sung language or artist country. The [inline input
  rules](wst-dbx07.md) also apply here. Enter a four-digit year, names or
  codes. Separate multiple languages with commas. The summary counts
  existing values that will be overwritten, including those already equal
  to the requested value. Filter by a specific missing field to fill gaps only.
- **Clear this field** explicitly stores a missing value (SQL NULL).
  Empty input alone leaves Apply disabled. Reconcile Catalog may later fill
  gaps in Rock and Country. Manual edits work equally in those collections,
  BigBand & Jazz (mine) and Ragtime.
- Artist and title remain file-authoritative. Ordinary metadata cell clicks
  and F2 still open the [individual editor](wst-dbx07.md).

## Playlist names

Creation, rename, Save As and portable import share Unicode NFKC
normalization, whitespace folding and case-insensitive uniqueness.
Names must contain 1–32 characters after normalization. Printable
punctuation such as `Charlie's Picks (Live) [A&B], #1!` is accepted.
Controls, nonprinting characters and the Windows filename characters
`< > : " / \ | ? *` are rejected. Player naming rules are unchanged.

Single-playlist export keeps the normalized name in JSON. The download
prefix `WST-` protects Windows device names such as CON and LPT1, even with
extensions. The filename stem drops trailing spaces and periods and uses
Playlist for dot-only names. For example, `CON.` downloads as
`WST-CON.json` and imports as `CON.`.

## Persistence and future deployment

The browser sends exact recording IDs and the previously displayed
field values to `PATCH /api/admin/catalog/metadata`. The catalog mutation
reservation and a single SQLite transaction cover the entire operation.
A missing recording or changed target value causes a conflict and rolls back
every row. Refresh Table and review the scope again. Only the selected column
is written. Other metadata, eligibility, playlist membership and files
are untouched.

DBX-10 alone needs no migration, provider changes or new deployment files.
A DBX-10-only update would retain schema `0002_recording_metadata`.
For the subsequent scoring migration see [DBX-11](wst-dbx11.md).
[DBX-12](wst-dbx12.md) compared all recordings and metadata against
the stopped wxclock backup. The upgrade preserved Charlie’s corrections
without rebuilding or enriching the catalog. The [backup tool](../tools/wxclock_backup.py)
recognizes both the new bundle and earlier releases.

## Repository verification on Steve

### Filter follow-up

Firefox 155 passed the expanded Catalog Songs regression and the playlist
editor’s Source Songs checks. The catalog fixture verified exact years,
both inclusive endpoints, incomplete and reversed ranges, intersecting
filters, selection narrowing, matching counts and clearing. With one of
two matches selected, All matching changed exactly both endpoint recordings.
The test checked their identities in SQLite, filtered by both newly saved
languages, then cleared those values and verified the active filter stayed
at zero matches. On Steve, Refresh Table preserved the 58 matches and the
bulk dialog count. Layout checks covered widths from 390 to 1280 pixels.
All 60 targeted Python tests, 151 JavaScript tests, Ruff and Git whitespace
checks passed.

### Initial implementation

The full Python run passed 1,435 tests. Two additional tests for a
single edit across all four collections and playlist rename and copy
passed in a 28-test API and web rerun. All 151 JavaScript tests,
Ruff and the Git whitespace check passed.

Firefox 155 with Playwright 1.56 exercised the following on disposable data.

- Catalog Songs selected three exact IDs by click, Shift-click and
  Ctrl-click. After rejecting duplicate languages it saved English and
  German on those three. All matching then filled 4,097 missing languages
  while preserving the first three values and excluding three songs
  outside the collection. Replacing and clearing all 4,100 matching values
  passed SQLite checks. Inline editing, keyboard navigation, filters,
  sorting, preview, details and maintenance checks also passed.
- The portable playlist regression covered browser downloads and imports.
  API round trips additionally checked reserved Windows device names,
  dot-only names, trailing periods, Unicode and punctuation.
- Screenshots came from the separate Steve preview. The dialog fit at
  390, 768, 1024 and 1280 pixels wide.

API checks compared complete recording details, including memberships,
before and after edits and verified rollback on stale and missing targets.

The broader Firefox administration run passed, including Save As with
punctuation, conditional saves, composition, deletion, recovery and audio
preview. Playwright logged one asynchronous `Response.finished` “Target
closed” warning. All assertions completed and the process exited zero.
