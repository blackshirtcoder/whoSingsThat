# WST-DBX-11 — Gameplay enhancements

December 27, 2026. Charlie formally accepted DBX-11 on Steve. He confirmed
the scoring layout and Neither help, both roles’ button placement, size and
color, shared counts and disabled state. Two surrenders immediately opened
the normal reveal workflow. The next round restored the controls. A −30
Neither penalty applied correctly and negative cumulative standings displayed
correctly. [DBX-10](wst-dbx10.md)
is accepted, including the final Catalog Songs filters. See [DBX-12](wst-dbx12.md)
for the separate production verification.

## Review on Steve

Open [the game](http://127.0.0.1:8111/) on Steve. Create a game, then
open [a second player](http://localhost:8111/) using the other hostname
or a private browser window. Use distinct names. In **Controls**, select
**DBX-11 Review** and confirm one speaker. Start Game and Play Song.
The 12 tracks are quiet generated tones. A solo surrender goes directly
to Reveal Answer. With two players, the first can inspect the disabled
control and the second can still buzz or give up.

The temporary user service `wst-dbx11-review` listens only on loopback and
ends on reboot. It uses an explicitly initialized database and generated
media under `/tmp/dbx11.URz15xrX/review`. Stop it with
`systemctl --user stop wst-dbx11-review` after review.
No SSD, network library, production database or retired installation is used.

## Firefox captures

The desktop viewport is 1280 × 800 and the phone viewport is 390 × 844.
A third connected contestant keeps playback running for both disabled views.

| View | Playing | After giving up |
| --- | --- | --- |
| Songmaster desktop | [Playing](dbx11/songmaster-desktop-playing.png) | [Surrendered](dbx11/songmaster-desktop-surrendered.png) |
| Songmaster phone | [Playing](dbx11/songmaster-phone-playing.png) | [Surrendered](dbx11/songmaster-phone-surrendered.png) |
| Player desktop | [Playing](dbx11/player-desktop-playing.png) | [Surrendered](dbx11/player-desktop-surrendered.png) |
| Player phone | [Playing](dbx11/player-phone-playing.png) | [Surrendered](dbx11/player-phone-surrendered.png) |

## Rules

In [Administration](http://127.0.0.1:8111/admin), open
[Playback and Scoring](dbx11/scoring.png). **Neither points** defaults
to zero. Enter zero or an integer down to −2,147,483,647 and save before
creating a game. A value of −9 deducts nine points at any buzz time.
Artist, Title and Both retain their speed bonus. The Scoring Guide shows
the game’s snapshot. A later settings edit applies to new games only.

A provisional decision changes the displayed standings. Accept Score
commits the selected value once. Correct Score replaces the prior award
while the correction window remains open. Scores can go below zero.
The existing positive-score rule for the winner celebration remains in
effect. All ranks and signed totals remain visible.

Both roles share the round action area above the live graph. It normally
holds status, Play Song or preparation recovery. During playback its empty
space accommodates **I Give Up!** and the shared count, leaving the graph
between the two touch targets. A single press permanently gives up that
player’s buzz for the song. No points change. Speaker duty and Songmaster
controls continue. A surrendered player sees **You gave up** and the
progress graph until playback stops.

The server counts connected members from the eligibility list frozen at
preparation. A late joiner sees the count and waits until the next song.
Disconnect removes a member from both counts. A reconnect restores their
original eligibility and surrender decision while that round is still live.
Existing playback-client loss and Songmaster recovery rules take precedence.
When the last remaining eligible player gives up or disconnects, playback
expires through transition G. Reveal completes the song with no buzzer and
zero points. History records the normal timeout outcome.

## Storage and verification

See the [migration and rollback notes](wxclock-recovery.md#dbx-12-scoring-migration-and-rollback)
before any future release. The Alembic revision is `0003_neither_score`.
New Neither rounds store the fixed score and a neutral applied factor of 1×.
Previously archived rounds and their recorded multipliers remain unchanged.

The [development instructions](development.md#firefox-regressions) include
the three-browser test and screenshot command. It checks touch separation,
live counts, reconnect, early expiration, reset, a subsequent buzz, signed
provisional and final scores, corrections in both directions and archived
results. Controller tests exercise both FIFO orders
for competing requests, stale IDs, deadline handling and a single audio
stop on disconnect or unanimous surrender. Database tests cover migration,
settings repair, restart, frozen scoring, corrections, archive reads and
backup compatibility. Browser tests cannot verify physical audibility.

### Steve verification, December 27

- The complete Python suite passed 1,454 tests. Node passed 152 cases.
  Ruff and `git diff --check` passed.
- Firefox 155.0 with Playwright 1.56.0 passed gameplay enhancements,
  production UI, live lifecycle, audio lifecycle, Playback and Scoring
  and Game History. The live game confirmed a −9 provisional award,
  correction to Both and back to Neither, final standings of 0, 0 and −9,
  and two archived rounds with awards of 0 and −9.
- A separate disposable database created by DBX-09 source `504b336`
  held two synthetic games, one with a scoring snapshot and one without.
  The backup reader verified revisions 0002 and 0003 on either side of
  startup migration. Both games reloaded identically and both archive
  retries returned without inserting a duplicate.
- Firefox also passed Administration and Catalog Songs, including the
  accepted DBX-10 filters. Administration logged the same asynchronous
  Playwright `Response.finished` warning (`Target closed`) as DBX-10.
  All assertions completed and the runner exited zero.
