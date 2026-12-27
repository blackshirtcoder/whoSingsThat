# WST-DBX-08 — Playlist editor metadata filters

December 26, 2026. Charlie formally accepted [DBX-07](wst-dbx07.md),
including the catalog layout, editing, keyboard navigation and sorting.
Charlie formally accepted the functionality and revised layout, including
the always-visible filter row. See [DBX-09](wst-dbx09.md) for deployment.

## Try the filters

Open [Administration on wxclock](http://wxclock.local:8000/admin). Choose **New Playlist** or edit an existing playlist. Under
**Source → Songs**, the [three metadata filters](dbx08/source.png) are
always visible below Directory and Membership.

- **Release year** offers individual catalog years, Missing year and Year
  range. Enter both four-digit endpoints. The range includes both years.
  Incomplete or reversed bounds disable adding matches until corrected.
- **Sung language** matches any listed language on the recording. For
  example, Falco's *Der Kommissar* matches both English and German.
  **Multilingual** finds all recordings with several codes or the general
  `mul` code.
  **Instrumental** means `zxx`. **Unknown** means an explicit `und`.
- **Artist country** uses the artist's country of origin. The menu shows
  names such as United Kingdom and Austria.
- The individual years, languages and countries come from the catalog
  loaded when the editor opened. A missing field matches its **Missing**
  choice and the unrestricted choice. It cannot match a specific value.

All active criteria must match, including artist and title expressions,
the directory and its subfolders, and membership in the current draft.
**Clear Filters** resets all seven Source filters, clears both year bounds
and hides the range inputs. They appear only when Year range is selected.

Filtering changes which candidates and selections are visible. It leaves
Destination, saved playlists and undo history alone. **Add Selected** and
**Add All Matching** still make explicit draft changes. Saving stores
playlist membership. The search criteria are temporary.

## Visual review on the disposable Steve preview

1. Select Rock, Year range 1980 through 1989, English and United Kingdom.
   The [year range example](dbx08/range.png) shows 538 matches.
2. Enter `love` in Title and try **Add All Matching**. The [draft](dbx08/draft.png)
   contains 53 songs. **Clear Filters** restores all 5,660 Source songs
   and leaves the 53 draft songs in place. Try Undo and Redo.
3. Clear all filters and choose Multilingual.
   [Multilingual results](dbx08/multilingual.png) show six recordings.

The temporary user service `wst-dbx08-preview` serves a private SQLite
backup of the populated DBX-07 review database. It is loopback-only and
does not survive reboot. Edits here are disposable. The music root is
empty, so audio preview is unavailable and reconciliation would mark
recordings missing. The DBX-07 database and production data remain separate.

## Verification

For the 5,660-track review snapshot, the exact sets of track IDs in
Firefox agreed with independent SQLite queries.

| Source criteria | Matches |
|---|---:|
| Rock, 1980–1989, English, United Kingdom | 538 |
| Same criteria with `love` in Title | 53 |
| 1985, all collections | 219 |
| Multilingual | 6 |
| Instrumental | 30 |
| German, including multilingual recordings | 166 |
| Missing year | 1,127 |
| Missing language | 1,742 |
| Missing language and missing country | 1,097 |
| All filters cleared | 5,660 |

In the populated preview, adding all 53 matches, clearing all filters,
undoing, redoing and undoing again left the original playlists intact.
A separate temporary copy tested saving all 30 instrumental recordings,
reopening the playlist, adding one multilingual song through the Not
included filter and reopening again. All 31 track IDs matched, and the
1,455 original memberships were unchanged.

The synthetic Firefox fixtures also exercise explicit Unknown, matching
the second language, invalid ranges, inherited membership, the three-column
layout, unchanged saved state and clearing filters. The editor layout
was checked at widths from 600 to 1,440 pixels on the populated copy.

The implementation uses existing catalog data and the DBX-07 offline
names. No schema, backup membership or deployment changes were needed.
See [development](development.md) for the JavaScript tests and the
`run_admin_regressions` browser runner.

All 151 JavaScript tests and 119 targeted Python tests passed, along with
Ruff and the Git diff check. The first Firefox run was interrupted. The
complete Firefox 155 rerun passed all administration checks, including
4,100-song edits, saved compositions and media preview on disposable media.
Playwright logged a background `Target closed` exception when the viewer
closed. The remaining editor and audio checks completed successfully.


After the layout refinement, all 151 JavaScript tests, the admin asset
test and the targeted Firefox listing, editor layout, Source Songs and
Destination checks passed. The populated preview reproduced the exact
track sets above. Clear Filters reset the fields and both range inputs
without changing the draft.
