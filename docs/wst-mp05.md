# MP-05 — Functional music player

**Formally accepted and closed by the owner and architect December 31, 2026.**
The owner evaluated the functional player and confirmed satisfactory
playback controls, seeking, repeat modes and artist navigation.

The [product specification](music-player.md) governs behavior. The operational
release, schema 0004 and separate experiment on wxclock remain unchanged.
Development still uses [MP-04](wst-mp04.md) schema 0005_player.

## Review on Steve

These Firefox desktop captures use generated audio and synthetic listeners.
The narrow viewport simulates layout only.

[Desktop queue](mp05/desktop.png) · [Playing at 390 × 844](mp05/playing.png) ·
[Search at 390 × 844](mp05/search.png)

From the repository root with the [locked environment](development.md),
FFmpeg with libmp3lame and OpenSSL installed, run the following command.

```bash
.venv/bin/python tests/browser/player_fixture.py
```

Open the printed HTTPS loopback URL in a disposable browser profile.
Accept the temporary self-signed certificate for that URL only. Choose
Alex or Sam. Start at low volume. The recordings are short tones.
The fixture uses its own temporary directory, random loopback port,
database, synthetic identities and certificate. It checks the local host
and write origin, issues real application sessions and blocks Google
flows. There is no authentication switch in the installed application.
Use Ctrl-C to stop and remove the temporary files. Discard the profile.

- Try Road Trip for a nested playlist with overlapping membership. Open
  Artist and cancel while listening. Compare Elan with Élan under E.
- Search for `elan` and compare the two artist results with the title by
  9 North. Search for `cafe` and choose Café Lights. The initial sequential
  pass starts there and ends with Drift. Repeat All returns to Blue Horizon.
- Try Shuffle, pause and reload. Switch accounts from the listener menu
  and return. Compare rating, position and order. Shorts makes repeat
  transitions easy to hear. Unavailable exercises missing media.

## Implementation

[The page and modules](../src/who_sings_that/web/static/player.html)
load only through authenticated private ingress. Caddy and the application
allow the four player modules and stylesheet explicitly. The game listener
excludes them. The player uses [MP-04 JSON and media routes](wst-mp04.md#mp-05-api-contract).
The account menu links administrators to the existing administration page.

- `player-browser.js` owns selection dialogs, debounces search by 250 ms
  and discards stale responses. The last choice confirms a source. The
  current song continues until a usable replacement is ready.
- `player-queue.js` retains the API's natural-order rank for every entry.
  Shuffle uses Fisher–Yates. LRH stably sorts a shuffled copy by last-heard
  time with never-heard first. Reordering replaces only the suffix after
  the current entry. A Search starting song is a first-pass input only.
- `player.js` coordinates the page, account, preferences, ratings and play
  submissions. PATCH updates just the changed preference. After identifying
  the listener it sends an expected listener UUID with JSON requests. A
  mismatch with the authenticated cookie returns 401. Session loss stops
  playback and offers sign-in. Rating writes target the original recording
  and invalidate outstanding detail reads. Failures leave feedback.
- `player-audio.js` owns one audio element and registers supported Media
  Session actions, metadata and position. Only a normal ended event advances
  automatically. Previous restarts above three seconds, otherwise it goes
  back when possible. Next at the end is disabled except for Repeat All.
  Repeat One restarts with a fresh occurrence. An empty new pass stops.

### Local state and playback evidence

The listener's preferred order in SQLite applies to newly selected sources.
The active order belongs to this browser's queue, including its Repeat All
passes. Repeat All resolves membership and ratings again, reads current
preferences and rebuilds in that active order. Changing order here also
updates the server preference. A remote preference change cannot reorder a
saved queue. Repeat and Skip disliked are listener preferences. Changes to
Skip disliked affect future construction only.

Local storage keys start with `wst.player.v1.` and the permanent listener
UUID. The `.queue` record holds source, actual ordered membership, display
metadata and mode. A matching version links the smaller cursor with the
current index and ID, position, completion flag, occurrence and pending
submissions. Progress checkpoints occur about every three seconds during
playback and at transitions, seek, pause and page hiding. Restore loads the
exact list paused and refreshes current recording details. A missing item
keeps its place. Retry, navigate or select another source. Damaged state
prompts a fresh selection. A write failure warns and attempts to clear the
stale cursor. Another tab writing the same cursor suspends this copy.

This is origin-local browser storage. Clearing it loses resume data and
unsent plays. The UI partitions listeners, but a person with browser profile
or developer-tool access can inspect local files. Use separate profiles
where that matters. No audio, cookie or Google credential is stored here.

The meter sums forward media-time deltas between playing events and
interruptions. It stops on pause, seeking, buffering or failure and excludes
seek jumps. The client reads the threshold from `me` (30 seconds in normal
use, three in this fixture). Short songs need natural completion and 90%
accumulated playback. Each occurrence gets a random UUID. Pause, seek,
Previous restarting this song, recovery and restoration retain it. Returning
via navigation or starting a new pass creates a new one.

Qualification checkpoints a terminal marker and the exact timestamped
request **before** sending. The marker stays with the occurrence even
after acknowledgement, expiry or a failed retry. Up to 32 pending requests
survive navigation. Each permits four total attempts, with 2, 5 and 10
second retry delays and an opportunity on reconnect or reopen. A terminal
rejection or expiry ends retries. After 30 days an unacknowledged play may
be lost. Neither a new timestamp nor another credit is generated for that
occurrence. MP-04 handles duplicate and delayed submissions atomically.

The [MP-03 recovery approach](wst-mp03.md#design) uses a 15-second
no-progress check and up to three reloads at 2, 5 and 10 seconds. A HEAD
probe distinguishes a missing recording or lost session from a possible
outage. Reconnection can expedite a retry. Deliberate Pause cancels it.
Exhaustion leaves manual retry on the same recording. Browser suspension
can defer timers and checkpoints.

## Verification on Steve

Use the [browser setup](development.md#firefox-regressions) with
`WST_TEST_FIREFOX` set, the matching Playwright Chromium installed and the
fixture prerequisites above. From the checkout run the following in Bash.

```bash
.venv/bin/python -m pytest -q
.venv/bin/ruff check .
node --test --experimental-test-isolation=none tests/js/*.test.mjs
PYTHONPATH="$PWD" uv run --locked --with playwright==1.56.0 python \
    tests/browser/run_player_regressions.py --screenshots "$(mktemp -d)"
```

- 1,486 Python tests passed with Ruff clean. These include stale account
  rejection, private assets, partial preferences, authentication, range
  delivery during gameplay, catalog deletion, migrations and backup recovery.
- 162 JavaScript tests passed. Deterministic cases cover order, LRH ties,
  Search exceptions, accumulation, short songs, queue corruption, storage
  failures and expired confirmed and unacknowledged credits.
- Desktop Firefox 155.0 and Chromium 141.0.7390.37 with Playwright 1.56.0
  exercised real generated MP3s. Checks include all four sources, composite
  membership, cancellation, paused replacement, dislike filtering, ratings
  and failure feedback, exact resume after remote order change, transport,
  supported Media Session callbacks, repeats and empty replacement, seeking,
  automatic advancement and play counts. The runner loses one successful
  response, verifies identical retry with a single credit, injects a media
  error during playback and checks position and occurrence on a simulated reconnect.
  It also tests missing media, session loss by clearing cookies,
  account and profile isolation, stale tabs and corrupt state.
- All 14 existing Firefox runners passed. Administration emitted the known
  Playwright `Target closed` teardown warning. No gameplay, scoring,
  administration or catalog workflow changes.
- Rebuilt and installed the wheel offline in a fresh Python 3.14.10
  environment with pinned dependencies. Checked startup, restart, private
  assets, route exclusions and session revocation via disposable TLS,
  loopback Caddy and a Unix socket. The test fixture stays outside the
  wheel. No new dependencies, schema, backup membership or release version.

## Owner feedback for MP-06

The owner requested the following presentation changes for MP-06.
The [screenshots](#review-on-steve) show the accepted MP-05 interface.

- Give each source selection card an icon and a label.
- Group the playback ordering controls in a card.
- Move **Skip disliked songs** to the main screen.
- Use conventional icons for playback controls.
- Make the rating icons larger and show them as standalone controls.
- Pair the repeat icon with a label showing the current mode.
- Use a conventional account icon and simplify the menu.
- Remove the dedicated **Switch account** control. Keep account selection
  available when signing in after signing out.
- Keep **Administration** visible and accessible only to administrators.
- Preserve the existing artist index behavior, including the **#** and
  **A–Z** categories and the artist list for each initial.

## Remaining integration checks

Desktop automation does not verify physical Android behavior. Repeat the
Firefox background, lock-screen, Bluetooth, notification and network
handoff checks on devices, including installed launch, Google return and
local resume. Retain the [MP-03 Chrome limitation](wst-mp03.md) and all
[MP-04 integration checks](wst-mp04.md#integration-still-required), including
live authentication, production ingress, owner recovery, migration,
restore and rollback rehearsal. No production changes or release actions
were performed.
