# WST-DBX-07 — Editing recording metadata

December 26, 2026. Development implementation only. Charlie formally accepted the catalog
layout, editing workflow, keyboard navigation and sorting. See [DBX-09](wst-dbx09.md) for the subsequent production checks.

## Review on Steve

Open [Catalog Songs on Steve](http://127.0.0.1:8077/admin#catalog-workspace)
in a browser on Steve. The temporary user service `wst-dbx07-preview` uses a
private, populated copy under `/tmp`. The instance is loopback-only and
will not survive a reboot. Changes here are disposable. Its music directory
is empty to isolate the real files. Preview audio is unavailable, and
reconciling this instance would mark recordings missing.

1. Select **Country** and **Any missing field** to see 95 recordings.
   Switch to **Rock** and **Missing language** for 582 recordings.
   Collection uses the first directory in the path. Directory can further
   narrow it to a subfolder. Artist, title and status filters still combine.
2. Click a year, language or country. Alternatively, select a row and press
   **F2** to start at its first gap, or the year on a complete row. Artist
   and title stay read-only. Correct them in the canonical music files.
3. Enter a name or code. **Enter** saves and moves down the same column.
   **Tab** saves and advances across the row. Hold **Shift** for the reverse
   direction. Moving focus away also saves valid input. **Esc** cancels the
   current cell. A row leaves the results when it stops matching.
4. Try `English, German`, reload and inspect **Song Details**. The table
   shows the names and the stored language is `eng,deu`. Clear the field
   by deleting its contents and pressing Enter. **Clear Filters** resets
   the search without changing recordings.
5. Try an invalid year, an unknown country code or a repeated language.
   The inline error explains what to correct. A conflicting edit from a
   second window is rejected. Use **Refresh Table** to see the latest value.

| Field | Accepted input | Stored value |
|---|---|---|
| Year | Four digits from 1000 through the current year | Integer |
| Language | English names or ISO 639-3 codes, comma-separated | Lowercase codes in entered order |
| Country | English name or ISO 3166-1 alpha-2 code | Uppercase code |
| Any of the three | Blank | SQL NULL |

**Instrumental** (`zxx`) and **Unknown** (`und`) each stand alone.
Use **Multiple languages** (`mul`) when the individual languages are
unspecified. Unknown is an explicit value. Blank counts as missing and
[Reconcile Catalog](wst-dbx06.md) may fill it again for Rock or Country.
Neither choice affects availability, gameplay eligibility or Catalog Problems.

**File columns** restores file size, relative path and date added with
sorting. **Metadata columns** returns to editing. Song Details retains
the path, fingerprint, diagnostics and playlist memberships.

## Screenshots

[Catalog listing](dbx07/catalog.png) · [Filtered Country editing](dbx07/missing.png) ·
[Year validation](dbx07/validation.png) · [Song Details](dbx07/details.png)

## Verification

A read-only SQLite snapshot from wxclock was migrated and populated on
Steve with the DBX-06 lookup function and the SSD reference. The preview
uses a separate copy of that result. The Firefox checks observed these
counts across the 5,660-track catalog.

| Collection | Total | Missing year | Missing language | Missing country | Any gap |
|---|---:|---:|---:|---:|---:|
| Rock | 4,078 | 30 | 582 | 1 | 582 |
| Country | 500 | 18 | 88 | 21 | 95 |

Entering `eng,deu` for 38 Special's *Deja Voodoo* reduced the filtered
Rock results to 581. Focus advanced to *Teacher Teacher*. Reloading showed
English and German. Clearing the test value restored the original recording
and left it Available. All track rows matched the populated source again.

The Firefox catalog regression also exercises the keyboard workflow,
validation, sorting, details, filters, selection and maintenance on disposable
fixtures. API tests cover stale edits and validation, including rejected
artist and title writes. See [development](development.md) for commands.

The browser and API share offline code lists from the locked `pycountry`
dependency. The existing catalog mutation reservation excludes conflicting
operations. Each PATCH updates one column only if its previous value still
matches. No additional database migration is needed beyond DBX-06. The
new admin module, static assets and locked dependency belong in any future
application bundle. Backup file membership is unchanged.

The final full Python run passed 1,415 of 1,416 tests. The stalled notification
queue timing assertion failed and then passed in a 56-test rerun with the
admin and catalog tests. All 149 JavaScript tests passed. The Firefox 155
catalog regression, Ruff, lockfile, dependency and diff checks passed.
