# WST-MAINT-02 — Playlist collection filters

**Accepted by Charlie and the architect and closed January 1, 2027.**
[WST-MAINT-01](wst-maint01.md) documents the production memberships
that prompted this investigation and their removal during catalog maintenance.

Local investigation of checkout `eff7487` on January 1, 2027. No defect
reproduced. The tests show how a mixed direct playlist can result from
the existing controls. They cannot identify which actions produced the
318 historical memberships. No production access, deployment, application
change, version change or release tag was involved.

## Reproduction

Follow the [Firefox setup](development.md#firefox-regressions), then run
`wst_browser run_playlist_collection_regressions` from the repository root.
The [runner](../tests/browser/run_playlist_collection_regressions.py)
initializes a temporary SQLite database and empty music root, serves the
administration interface on loopback and uses real HTTP requests.
It checks the source row IDs, selected IDs and counts, draft totals,
Save payload, playlist and resolved API readbacks, and SQLite direct IDs.

The 104 synthetic recordings include 40 Rock, 60 Country and one
Rockabilly recording dated 1960–1969, plus Rock recordings dated 1959,
1970 and unknown. Matching artist, title, year, language and artist country
values recur across directories. Rock includes Rock/Archive and excludes
Rockabilly. The year bounds are inclusive.

| Workflow | Observed result |
| --- | --- |
| Catalog Songs → Collection → Rock, then 1960–1969 | 43 Rock, then 40. New Playlist opened with all 104 and no selection. |
| Set only the decade in Source, Rock in Destination, select one Rock song, Add All Matching | Saved 101 direct songs, including 60 Country. Setting Source to Rock after adding left all 101 intact. Destination showed 101 direct, 40 matching. |
| Select all 40 Rock decade rows, return to All directories | 101 matching, 40 selected. Add Selected added 40 Rock. Add All Matching then added the other 61 and skipped the 40 duplicates. |
| Rock, 1960, artist, language, artist country and title | Four year matches narrowed to two and then one. Add Selected and a subsequent double-click after clearing Title saved exactly the two intended Rock IDs. |
| Ctrl+A on the decade, narrow to Rock, then Rock/Archive, widen to Rock and sort | Selection fell from 101 to 40 to 20 and stayed at 20. Add Selected saved those 20. |
| Rock and decade, Ctrl+A in the grid and Add Selected | All 40 saved, including offscreen rows. |
| Rock and decade, select one and use Add All Matching | All 40 saved. Repeating added zero. Membership → Not included returned zero and disabled both actions. Clear Filters restored 104 matches without changing the draft. |
| Switch from Rock and decade to Source → Playlists | Add Selected on a mixed playlist created one live reference, zero direct and three resolved. Selecting its two direct song rows instead saved one Rock and one Country directly. Add All Resolved Songs copied all three directly, including inherited Country, even with only one song highlighted. |

## Interpretation and operator check

The catalog's **Collection** control does not initialize the playlist
editor. In **Source → Songs**, use **Directory** for each new playlist.
**Destination → Directory** filters the view of existing direct members.
Neither control removes previous additions. The editor filters the complete
catalog locally, with no page boundary. The API saves explicit track and
child playlist IDs. A playlist name or a subsequent filter change imposes
no collection restriction.

**Add Selected** and **Add All Matching** sit side by side above the
Source filters. The matching and selected counts are below the filters.
The latter button's tooltip explains offscreen scope. The song grid shows
artist, title and length. Hover over the title to check its path. Similar
recordings can look identical. The Playlists mode has its own Add Selected
and explains live references and copying below the buttons.

For a Rock decade, set Source Directory to Rock and check the year
bounds and matching count before adding. Use Add Selected for a subset.
For a new direct-only playlist, clear Destination filters and compare
the direct total with the matching total after choosing Rock in Destination.
They should agree. Check Country for zero matches. For a composite, also
inspect the resolved songs. A live reference alone cannot explain direct
Country memberships.

## Repository verification

Firefox 155.0 with Playwright 1.56.0 passed all nine new save workflows
and the existing administration runner, including the 4,100-song bulk
checks. The existing runner printed an asynchronous Playwright
`Target closed` warning and completed with exit code 0. The focused
runner had no such warning. All 115 tests in `test_admin_api.py`,
`test_admin_web.py`, `test_database_playlist_composition.py` and
`test_database_playlists.py` passed, as did all 162 JavaScript tests
and Ruff. This is local verification only.
