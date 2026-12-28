# WST-DBX-14 — Gameplay and playlist visibility

December 28, 2026. Charlie formally accepted all three enhancements on Steve and his Pixel, including the final alignment, colors, wrapping and existing padding. See [DBX-15](wst-dbx15.md) for production verification. RC3 remains unchanged.

## Review on Steve

1. Open [the game](http://127.0.0.1:8114/) and create a game. Join with another name in a private window or at [localhost](http://localhost:8114/).
2. In **Controls**, select **Year and Unknown** to see both sample answers in two rounds. Confirm one speaker and start the game. The audio is quiet generated tones. Buzz or have everyone give up, then choose **Reveal Answer**. Reconnect a player to check that the same answer returns.
3. For the longest supported name, select **Saturday Night Favorites Vol. 14** in a new game. The 32-character parent name appears before the first song and beside the counter thereafter, including for inherited songs.
4. In [Administration](http://127.0.0.1:8114/admin), select that parent and choose **View Resolved Songs**. Sort by Year, Language and Country. Select a row and try Preview Song. To check a correction, close the game, edit a recording in Catalog Songs and reopen the viewer. Completed games retain their original answers.

The temporary user service `wst-dbx14-review` listens only on Steve’s loopback interface. It uses eight generated MP3s and a fresh initialized database under `/tmp/dbx14.Qa2wk5Ov/review`. It ends at reboot or with `systemctl --user stop wst-dbx14-review`. No SSD or operational data is required.

The temporary Pixel LAN listener was stopped on December 28 after acceptance. The isolated game remained on loopback.

## Playlist name review

The counter stays gold on the left. The right-aligned name uses the Players and Scores white with the original font size and weight. Firefox checks cover both roles at 1280, 412, 390 and 320 pixels, including a 32-character playlist and an unbroken 32-character name. See the simulated 412-pixel views for [Songmaster](dbx14/songmaster-pixel-complete.png) and [player](dbx14/player-pixel-complete.png).

The 412-pixel portrait evaluation used simulated Song 127 of 438 and Song 1234 of 4078 counters. Both roles kept the counter on one line and wrapped the maximum-length name on two lines without clipping. Charlie accepted the existing padding. The [portrait captures](../artifacts/dbx14-pixel-counters/)
include both roles and counter sizes in Chromium and Firefox.

## Resolved Songs review

Charlie verified the three new columns and their sorting. The revised dialog uses Catalog Songs’ right-aligned Year heading, values and dash, and its short Available label. Firefox kept United Kingdom on one line with Year sorted both ways. At 1024, 1280, 1440 and 1920 pixels the full table fit. At 390 and 640 pixels horizontal scrolling stayed inside the table. Charlie accepted this layout.

## Firefox captures

[Resolved Songs sorted by year](dbx14/resolved.png) shows direct and inherited membership. [Player during playback](dbx14/player-phone-playing.png) shows the counter before reveal. Desktop captures are 1280 × 800 and phone captures are 390 × 844.

| View | Missing year after reconnect | Known year during scoring |
| --- | --- | --- |
| Songmaster desktop | [Missing](dbx14/songmaster-desktop-complete.png) | [1989](dbx14/songmaster-desktop-scoring.png) |
| Songmaster phone | [Missing](dbx14/songmaster-phone-complete.png) | [1989](dbx14/songmaster-phone-scoring.png) |
| Player desktop | [Missing](dbx14/player-desktop-complete.png) | [1989](dbx14/player-desktop-scoring.png) |
| Player phone | [Missing](dbx14/player-phone-complete.png) | [1989](dbx14/player-phone-scoring.png) |

## Snapshot and recovery

Playlist selection captures the parent name and each recording’s year with its artist and title. The gameplay projection adds the year only to an already revealed song. During preparation it can still refer to the previous answer. The viewer reads current resolved records and uses Catalog Songs names, em dashes for missing values and missing-last sorting in both directions.

Startup upgrades supported databases to `0004_deck_release_year`. The sole new column is nullable `completed_game_deck_entries.release_year`. Old rows stay null without catalog backfill. An unknown year is omitted from the history hash to preserve identical retries. Known years participate in conflict detection.

The repository backup reader recognizes all four exact schema and revision pairs. Deployment membership and archive format are unchanged. Before any future deployment, retain a verified pre-upgrade backup and use a reader that recognizes 0004. The previous DBX-12 reader only supports up through 0003. To roll back, pair the prior application with its pre-upgrade database as described in the [recovery guide](wxclock-recovery.md). No deployment or new release artifact is part of this review.

## Repository verification on Steve

The full Python run passed 1,455 tests. All 27 administration API tests passed again after adding explicit checks for corrected metadata on direct and inherited members. The JavaScript suite passed 152 cases. Ruff and `git diff --check` passed.

The [development runners](development.md#firefox-regressions) use Playwright 1.56.0 with Firefox 155. Gameplay Enhancements inspects WebSocket messages before reveal and reconnects a player before and after reveal. It changes the scratch catalog and parent name directly after selection to test the snapshot boundary. Normal administration blocks catalog edits while a game exists. The test checks both sample answers and the archived years after the game finishes.

Administration checks both sort directions, missing values last, selection, provenance, preview and 4,100-song layouts. Catalog Songs, Playlist Sort, Production UI and Live Lifecycle cover related workflows. Browser captures use simulated viewport sizes. Charlie separately confirmed the layout on his Pixel.

All six Firefox runners passed. Administration emitted the same Playwright
`Target closed` warning seen in the DBX-11 run when a page closed. The
remaining checks, including preview and cleanup, passed and the runner
exited with status zero.
