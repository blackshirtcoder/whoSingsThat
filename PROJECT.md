# Who Sings That? — PROJECT.md

**WST-111-01 · Planned for v1.1.1.** The [player specification](docs/music-player.md)
and player controls now call the ordering mode Least Recently Played (LRP).
Existing listener preferences and saved queues retain `lrh`. Ordering and
playback qualification are unchanged. Wxclock remains on v1.1.0.

**Deferred battery investigation.** Charlie noticed possible increased
battery use and phone warmth during extended screen-on playback. Whether
the app causes abnormal battery use is unknown. Charlie will observe
screen-off playback during normal use before deciding whether to investigate.
No instrumentation, optimization or playback lifecycle changes are authorized.

**WST v1.1.0 complete · January 1, 2027.** Charlie and the architect
formally accepted and closed [MP-08](docs/wst-mp08.md) and
[WST-MAINT-01](docs/wst-maint01.md). Wxclock alone runs
[v1.1.0](docs/release-notes-v1.1.0.md) on `0005_player`. The permanent
[player](https://wxclock-ts.tail0ef8e2.ts.net/) and
[administration](https://wxclock-ts.tail0ef8e2.ts.net/admin) use private
Google sign-in. Charlie is the administrator and Val has listening access
only. Game participants still join without Google. The prototype is retired.

Charlie confirmed operation on his Pixel and audible playback of Alan Jackson
and George Strait from the home-screen PWA on Val’s Pixel 11. The replacement
Country collection accounts for 4,484 of 9,644 recordings. There are no
catalog problems. [Recovery materials](docs/wst-maint01.md#retained-recovery-materials)
remain in place. [Wxclock LocalSearch maintenance](docs/wxclock-maint01.md)
is a separate accepted host change. Earlier counts and evaluations below
describe their own checkpoints.

**[WST-MAINT-02 playlist collection filter investigation](docs/wst-maint02.md)
accepted by Charlie and the architect and closed January 1, 2027.**
Local Firefox and API checks found no defect. Source → Songs → Directory
controls playlist additions independently of Catalog Songs and Destination
filters. The historical cause remains unknown. The [Firefox regression
suite](docs/development.md#firefox-regressions) now covers nine collection
workflows. No application change or deployment was required.

**WST-REL-01 closed December 31, 2026 — [v1.0.0 released](docs/release-notes-v1.0.0.md).**
Charlie and the architect concluded candidate evaluation after DBX-16.
At REL-01 close wxclock alone ran `1.0.0` on schema 0004. Steve is for development only.
The [release and deployment record](docs/wst-rel01.md) covers the tagged
source, automated acceptance, live data preservation and verified restores
of both retained deployments from wxclock and the NAS.

## Personal music player

**[WST-MP-07 integrated review](docs/wst-mp07.md) formally accepted
without reservation by Charlie and the architect and closed January 1, 2027.**
Verified application checkpoint `c41f8e7` corrects
conflicting play credits and stale pass refreshes. Repository checks,
installed-wheel verification and protected migration and recovery passed.
Charlie confirmed continuous locked playback through 15 recordings and
14 automatic transitions on his Pixel 6 Pro with Firefox 162. Each song
counted once. The live administrator check and scoped cleanup passed.
MP-03 is restored on private HTTPS. The temporary evaluator is gone.
The [engineering record](docs/wst-mp07.md#verification-identity) retains
the accepted automated and physical evidence for MP-08.
Production at MP-07 close was 1.0.0 on schema 0004.

**[WST-MP-06 presentation and PWA installation](docs/wst-mp06.md)
formally accepted and closed by the owner and architect January 1, 2027.**
The December 31 presentation approval covered all screenshots and icon
variants. Final acceptance includes installation, Google authentication,
physical playback, listener isolation, queue restoration, listening
statistics and [evaluation cleanup](docs/wst-mp06.md#evaluation-closeout).

Checkpoints `8e32770` (player, icons and manifest), `75d4a7b` (browser
and installation checks) and `332476f` (review gallery and engineering
record). The owner and architect approved the stale play-credit warning
correction in `5a2ad66` and Media Session transition fix in `b294a29`.
Both Pixels sustained locked playback across track changes on the
revised build and restored independent paused queues without duplicate
credit. MP-06 restored the original MP-03 prototype on private HTTPS. Production
WST stayed on v1.0.0 and schema 0004.

[Carry the accepted phone evidence forward](docs/wst-mp06.md#evidence-for-mp-07).
Include a sustained locked-screen listening session on the final integrated
build without repeating the full physical test matrix.

**[WST-MP-05 functional player](docs/wst-mp05.md) formally accepted and
closed by the owner and architect December 31, 2026.** The owner confirmed
satisfactory playback controls, seeking, repeat modes and artist navigation.
The [presentation feedback for MP-06](docs/wst-mp05.md#owner-feedback-for-mp-06)
guided the MP-06 review build.

Checkpoints `40352f1` (player), `7437e1e` (disposable evaluation server and
browser tests) and `1818ecf` ([engineering record and screenshots](docs/wst-mp05.md#review-on-steve)).
Steve passed 1,486 Python tests, 162 JavaScript tests, all 14 existing
Firefox runners, player checks in desktop Firefox and Chromium, and an
offline wheel check with private loopback HTTPS.

**[WST-MP-04 foundation](docs/wst-mp04.md) formally accepted and closed
by the owner and architect December 31, 2026.** The development build uses
schema 0005. WST now
shares its controller and database with a private Unix-socket HTTPS backend
for authenticated administration, listener management and personal player
APIs. The TCP game listener redirects the old admin bookmark. No release,
deployment or live identity changes.

Checkpoints `5b3f1da` (migration and snapshots), `61c45c9` (application,
private ingress and deployment compatibility), and `3b50589` (engineering
record). Steve passed 1,485 Python
tests, 152 JavaScript tests, all 14 Firefox runners after fixes and offline
installation with disposable TLS. See the [verification record](docs/wst-mp04.md#development-evidence-on-steve)
for test boundaries, the known Playwright teardown warning and remaining
field checks.

MP-05 remembers which plays have already received credit on restore
even after the [30-day retry window](docs/music-player.md#listening-statistics)
expires. MP-06 verified Google sign-in and physical playback in isolation.
[Production integration and recovery rehearsals](docs/wst-mp04.md#integration-still-required)
were pending at that checkpoint.

**WST-MP-DESIGN accepted and closed December 31, 2026.** The owner and
architect resolved all four questions in the [v1.1.0 product specification](docs/music-player.md).
The isolated experimental player remained on wxclock until the authorized
production transition. No prototype data migrated. At design approval
administration used the v1.0.0 access model.

[MP-01 architecture](docs/wst-mp01.md), [MP-02A private HTTPS](docs/wst-mp02a.md),
[MP-02B Google OIDC](docs/wst-mp02b.md) and [MP-03 mobile playback](docs/wst-mp03.md)
are accepted and closed. MP-02A passed all five physical checks. MP-02A,
MP-02B and MP-03 closed December 31, 2026. Firefox is the supported Android
reference browser. Native Android development is no longer planned.

The specification replaces the proposed All Music and directory sources
with Collection, Playlist, Artist and Search. It adds authenticated
administration, settles the dislike and play-count defaults and moves
personal metadata-driven curation to v1.2.0. The fixed queue and separate
store belong to the prototype.

**[Completed implementation roadmap](docs/music-player.md#implementation-roadmap).**
MP-04 production foundation and authenticated administration, MP-05 player
functionality, MP-06 presentation and standalone PWA, MP-07 integrated
acceptance, MP-08 release. MP-04 replaces the withdrawn preservation study.

## Acceptance history through DBX-16

**WST-DBX-16 accepted and closed — [Expanded metadata](docs/wst-dbx16.md),
December 29, 2026.** Wxclock runs `1.0.0rc3+dbx.16` on schema 0004.
Charlie formally accepted the four-collection integration after production
corrections, music sync, reconciliation and playlist cleanup. See the
[Fred Astaire workflow](docs/wxclock-music.md#correct-a-canonical-recording-and-preserve-playlist-membership).
The [initial pass](docs/wst-dbx16.md#initial-production-reconciliation)
added 2,414 values in 27 min 42.6 s and preserved 13,704 existing values.
After Charlie’s edits, 5,439 of 5,660 eligible recordings had all three
values. All 13 playlists and ten archived games verified. Zero catalog problems.
The [accepted deployment](docs/wst-dbx16.md#accepted-deployment-backup)
and [first scheduled 0004 database backup](docs/wst-dbx15.md#scheduled-follow-up)
verified locally and on the NAS. Both queues were empty. RC3 remains unchanged.

**WST-DBX-15 accepted and closed — [Production verification](docs/wst-dbx15.md), December 28, 2026.**
DBX-15 deployed `1.0.0rc3+dbx.15`. The existing database migrated in place to
`0004_deck_release_year`. All 5,660 recordings, manual corrections, 13 playlists,
scoring settings and nine archived games matched the stopped recovery point.
Charlie accepted production gameplay and visual checks on Steve and the Pixel,
including large decks and Resolved Songs. The [accepted deployment backup](docs/wst-dbx15.md#accepted-deployment-backup)
matched the rehearsed payload. Both retained deployments and eight daily
packages matched the NAS. Both queues were empty. The first scheduled
0004 daily passed during DBX-16 closeout. RC3 is unchanged.

**WST-DBX-14 accepted — [Gameplay and playlist visibility](docs/wst-dbx14.md), December 28, 2026.**
Charlie formally accepted release years on both gameplay interfaces, current
playlist visibility including the final Pixel layout and padding, and the
refined read-only metadata columns in Resolved Songs. On Steve, 1,455 Python
tests, 152 JavaScript cases and six Firefox runners passed. The temporary
development LAN listener has been stopped.

**WST-DBX-13 closed — [RC3](docs/release-notes-v1.0.0-rc.3.md), December 28, 2026.**
The [first scheduled schema 0003 backup](docs/wst-dbx12.md#dbx-13-closed-on-december-28-2026)
passed on wxclock. Local and NAS restores matched byte for byte. All seven
prior games survived and two later games recorded Neither −30. Both queues
were empty. The [accepted deployment](docs/wst-dbx12.md#accepted-deployment-backup)
remains in place. Tag `v1.0.0-rc.3` identifies package `1.0.0rc3`.
The [release strategy](#agreed-v100-release-strategy) requires explicit
owner and architect approval for final v1.0.0.

**WST-DBX-12 accepted — [Integrated deployment](docs/wst-dbx12.md), December 27, 2026.**
Wxclock runs `1.0.0rc2+dbx.12`. Startup migrated the live database in place
to `0003_neither_score`. All 5,660 recordings, manual edits, 13 playlists
and seven games matched the stopped recovery point. Neither migrated at
zero and is now −30. Charlie confirmed audible two-player play on Steve
and his Pixel, unanimous surrender, normal progression and negative scoring.

**WST-DBX-11 accepted — [Gameplay enhancements](docs/wst-dbx11.md), December 27, 2026.**
Charlie formally accepted the Playback and Scoring layout and Neither help,
both roles’ surrender controls, shared counts, immediate reveal after both
gave up, next-round reset and a −30 penalty with negative standings.
On Steve, 1,454 Python tests, 152 JavaScript cases and eight Firefox
runners passed.

**WST-DBX-10 accepted — [Administration enhancements](docs/wst-dbx10.md), December 27, 2026.**
Charlie formally accepted revised playlist naming, bulk metadata editing
across all four collections and the final Catalog Songs filter layout.
DBX-10 required no schema change. DBX-12 deployed it with DBX-11.

**WST-DBX-09 accepted — [Integrated acceptance on wxclock](docs/wst-dbx09.md), December 26, 2026.**
Wxclock was active and enabled on `1.0.0rc2+dbx.9`, schema
`0002_recording_metadata`. Reconcile Catalog took 53 min 29.7 s,
including about 50 min 22 s for the installed provider. Of 4,578 Rock
and Country recordings, 3,901 received all three values, 666 received
some and 11 received none. No lookup errors or skips. All 5,660 tracks
remain catalog-eligible with zero problems. Both playlists, five games
and history were preserved. Automated production and isolated gameplay
checks passed. Charlie confirmed all physical checks and formally accepted
DBX-05 through DBX-09. [Deployment `20261227T021350907208Z`](docs/wst-dbx09.md#accepted-deployment-backup)
verified locally and on the NAS. The [scheduled backup check](docs/wxclock-dbx04.md#scheduled-backup-acceptance)
also passed. Backup schedules are unchanged.

**WST-DBX-08 accepted — [Playlist editor metadata filters](docs/wst-dbx08.md), December 26, 2026.**
Charlie approved the functionality, readability and overall appearance.
Release year, Sung language and Artist country are now always visible in
Source Songs. Clear Filters resets all seven filters. Charlie formally accepted
the revised layout. DBX-09 deployed it to wxclock.

**WST-DBX-07 accepted — [Catalog metadata administration](docs/wst-dbx07.md), December 26, 2026.**
Catalog Songs now supports inline and keyboard editing, collection and
missing-field filters, and human-readable language and country names.
Charlie formally accepted the catalog layout, editing workflow, keyboard
navigation and sorting. No production changes.

**WST-DBX-06 accepted — [Recording metadata in Reconcile Catalog](docs/wst-dbx06.md), December 26, 2026.**
Repository and disposable verification only. The new Alembic head adds
nullable release year, sung language and artist country. After the catalog
commit, Reconcile Catalog fills Rock and Country gaps. On a current copy,
3,901 of 4,578 recordings received all three values and 677 remain
incomplete. All 5,660 tracks remained eligible. Wxclock's 40-song rotating
disk sample took 105.8 seconds. See DBX-09 above for the full run.

**WST-DBX-05 accepted — [Installation consolidation and metadata provider](docs/wst-dbx05.md), December 26, 2026.**
Wxclock is the only operational WST host, including travel via Tailscale.
Steve retains both development checkouts, the archived installation and SSD media.
The local MusicBrainz provider is separate from the game and its backups.
No catalog integration or schema change was made. Earlier host roles below
are historical. Notification acceptance remains separate.

**WST-DBX-04 accepted — [wxclock production expansion](docs/wxclock-dbx04.md), December 25, 2026.**
Wxclock is active and enabled on the shared four-collection sync layout.
Automated production checks passed with 5,660 healthy tracks, zero Catalog
Problems and 955 eligible WST Carol and Jamie memberships. All four games,
3,844 deck entries and 107 completed rounds were preserved.
Charlie confirmed all four listening checks, seeking and switching, and
formally accepted DBX-04. Deployment `20261226T045617490398Z` was verified
on wxclock and the NAS. [Closeout evidence](docs/wxclock-dbx04.md#accepted-deployment-backup)
includes both generations retained at that time.

**WST-DBX-03 — [Steve trial complete](docs/steve-dbx03.md), December 25, 2026.**
Charlie accepted the automated checks and confirmed every
[physical listening check](docs/steve-dbx03.md#physical-listening-acceptance-on-steve)
passed. After a successful disposable rehearsal, Steve's installed WST
[removed 81 obsolete records](docs/steve-dbx03.md#catalog-cleanup).
The final catalog has 5,660 healthy tracks and zero problems. All 955
WST Carol and Jamie members are eligible. The original game, 961-entry
deck and 79 rounds are unchanged. SQLite integrity and foreign-key checks
passed. At DBX-03 closeout Steve was stopped with automatic startup disabled. DBX-03 left
wxclock unchanged.

**Music sync comparison.** Normal preview and apply use rsync size and
mtime checks. Neither checksums the collection. Add `--checksum` explicitly
to each invocation for exceptional reconciliation and integrity audits.
Charlie disabled MP3/Tag Studio
v3.01's date preservation setting and verified that same-size ID3 edits
now advance mtime. See the [experiment and requirements](docs/steve-dbx03.md#why-the-14-edits-escaped-ordinary-comparison).

**WST-DBX-02 — shared synchronization.** Follow the
[shared music procedure](docs/wxclock-music.md) for installation and
verification. It supersedes the M04 publication instructions below.
DBX-03 exercised the original checksum-only version on Steve.

The target selections are BigBand & Jazz (mine), Ragtime, Rock and Country from
`/mnt/synology01/audio/Music` on both Steve (`/mnt/extreme-ssd/WST Music`)
and wxclock (`/srv/wst/music`). The shared `tools/sync_music.py` previews
by default and applies direct, per-selection rsync updates and
deletions only with `--apply`. Edit the JSON selections to expand. All 23
unmatched DBX-01 Rock removals were intentional. Correct failures and
rerun to completion. Temporary inconsistency is accepted. Catalog work
stays in WST Administration and each host retains its own database.
DBX-04 retired the wxclock M04 systemd drop-in before direct updates.
The backup reader accepts complete old and new deployment layouts.
Backup schedules and pending acceptance work were unchanged at that checkpoint.

On December 24 the wxclock backup helper and timers from e33a4d8 were
installed after 1,445 tests passed. Capture at 09:45 UTC and replicate at
09:50 UTC with four-hour retries. Pre-change deployment was unchanged.
The new deployment replicated, leaving two verified deployments and four
database days per tier with zero pending. The December 25 natural 09:45/09:50 UTC
cycle passed. The December 26 scheduled cycle captured the expanded
database and verified the then-current deployment. Both natural cycles
passed independently of manual replication. Schedule acceptance is closed. Earlier schedules describe previous
installations.

**December 22, 2026 — [WST notifications deployed on wxclock](docs/notify-acceptance.md).**
At notification deployment Steve still supported manual travel use. See the [P03 release record](docs/wst-p03.md), [RC2 release notes](docs/release-notes-v1.0.0-rc.2.md),
[M08 access record](docs/wxclock-m08.md#production-access), [music runbook](docs/wxclock-music.md)
and [recovery runbook](docs/wxclock-recovery.md). The feature freeze continues.

## Status

v1.0.0 completes the game and administration work, including expanded
catalog metadata. The [music player specification](docs/music-player.md)
was fulfilled with the accepted v1.1.0 release. Personal ratings and listening
history for catalog and playlist curation remain planned for v1.2.0.
Development has not started. Cross-device listening-session resumption and
genre classification remain future enhancements subject to approval.
The current database initialization policy is in roadmap Assignment E.

This document describes the current web game and its architectural invariants.
Sections labeled by implementation phase describe facilities that now work
together. The older Android application is a conceptual predecessor.

Core gameplay and playlist administration are implemented and physically
accepted. Section 60 documents composite playlist persistence, gameplay
integration, administrative HTTP APIs, the playlist management and editing
interface, resolved-song inspection, membership provenance, and independent
administrative song preview.

### Release milestones

| Version | Milestone | Status |
|---|---|---|
| v0.1.0 | Feature-complete core gameplay | Released 2026-12-08 |
| v0.2.0 | Complete playlist administration | Released and accepted 2026-12-11 |
| v0.3.0 | Complete remaining administrative functionality | Released and physically accepted 2026-12-16. See Section 67. |
| v1.0.0-rc.1 | First production candidate | Released 2026-12-17 |
| v1.0.0-rc.2 | Playlist preparation fix | Released 2026-12-21 |
| v1.0.0-rc.3 | Administration and gameplay enhancements | Published December 28, 2026. See [RC3](docs/release-notes-v1.0.0-rc.3.md). |
| v1.0.0 | Game, administration and expanded metadata | Released and deployed December 30, 2026 Pacific. See [REL-01](docs/wst-rel01.md). |
| v1.1.0 | Personal player, Google OIDC, listener management, authenticated WST administration, standalone PWA, ratings and listening statistics | Deployed, accepted and closed January 1, 2027. See [MP-08](docs/wst-mp08.md) and [MAINT-01](docs/wst-maint01.md). |
| v1.2.0 | Personal ratings and listening statistics in catalog and playlist curation | Planned |

The annotated `v0.2.0` tag points to release commit
`af0856824689d86878bcdc5836221d742dc5d769`. The release completes playlist
administration through Increment 9 with administrative assets v22, Alembic
head `0008_playlist_inclusions`,
763 passing Python tests, 114 passing JavaScript cases across 15 files,
and all three Firefox regression suites passing.

All playlist administration increments have completed physical acceptance.
No outstanding defects were identified.

Sections 61–66 record the delivered catalog, playlist portability, playback
and scoring, and Game History workflows and their acceptance. The
[v0.3.0 release notes](docs/release-notes-v0.3.0.md) describe the changes and
upgrade requirements. Section 68 records the approved v1.0.0 roadmap.

## 1. Product Summary

Who Sings That? is a social music-identification game.

A central server manages the music catalog, playlists, one active game session, the shuffled game deck, authoritative game state, buzz ordering, scoring, audio preparation/playback coordination, and completed-game history.

Players use ordinary web browsers, primarily on phones.

One player is the **Songmaster**. The Songmaster is also a normal contestant: the Songmaster can buzz, score points, and appear in the standings, but additionally controls game progression, reveal, adjudication, game settings, and Songmaster transfer.

The Songmaster must never receive advance knowledge of the artist or title.

V1 is primarily designed for a group of people sitting together on the same LAN, although the architecture should avoid decisions that would make future remote play unnecessarily difficult.

Solo play is a first-class use case.

## 2. Technology

WST uses Python 3.14, FastAPI and Uvicorn, WebSockets, SQLite with SQLAlchemy
and Alembic, and static HTML/CSS with vanilla JavaScript ES modules.

Linux is the primary server platform. Avoid unnecessary Linux-only assumptions so Windows support can be added later.

## 3. V1 Scope

V1 supports one active game per server, local-network browser clients, one or more players including solo play, one Songmaster, persistent catalog/playlists/completed-game history, browser-token reconnection during a running server process, and audio playback from one or more user-selected audio-enabled clients.

V1 does **not** require internet play, user accounts/passwords, built-in voice/video chat, automatic answer recognition, multiple concurrent games, recovery of an active game after server restart/crash, a Windows installer, or sophisticated authentication.

The data model should nevertheless scope game data by `game_session_id` so concurrent games can be added later without redesigning the game engine.

## 4. Core Architectural Rules

### 4.1 Server authority

The server is authoritative for current state, legal transitions, deck position, buzz ordering, current Songmaster, buzz eligibility, round timing, scoring, reveal status, and game completion.

Clients display server state and send requests. A client must never independently decide that a transition occurred.

The server must reject illegal or stale commands even when the UI should normally hide or disable them.

### 4.2 Serialized game events

Authoritative game events must be processed serially/atomically from the game engine's perspective.

This is especially important for simultaneous buzzes, buzz-vs-timeout races, scoring changes, Songmaster commands, disconnect/reconnect events, and state changes.

Once a transition begins, later events that are no longer legal in the destination state must be rejected.

### 4.3 State-machine implementation discipline

The game engine should follow these rules consistently:

- State entry actions execute every time the state is entered, regardless of which transition led there.
- Internal actions occur while remaining in the current state and must not be modeled as artificial self-transitions merely to perform work.
- Outgoing transition conditions from a state should be mutually exclusive for a given authoritative event.
- Transition conditions should inspect facts already established by entry/internal work rather than performing hidden work in order to decide which transition is legal.
- Transition actions should contain only work specific to that transition. Work that must always be true whenever the target state is entered belongs in the target state's entry actions.
- Do not duplicate target-state entry behavior in incoming transitions as defensive cleanup; doing so can mask state-machine errors.
- A transition is complete only after its transition-specific actions and the target state's entry actions have established the target-state invariants.

### 4.4 Authoritative event execution

An application-level `GameController` owns the one authoritative `GameEngine`,
one global FIFO message queue, the single queue consumer, message dispatch, and
application dependencies such as persistent-playlist resolution. The consumer
handles each authoritative message synchronously and completely before it takes
the next message. The dispatcher only routes work; the game engine remains the
owner of state-machine legality and is independently testable without asyncio or
transport infrastructure.

Client requests have a completion response carrying either their result or an
expected operational rejection. Unsolicited system events represent independent
facts and do not have response futures. Either category may eventually cause
outbound notifications, but notifications are separate from request responses.

An internal component may post a future unsolicited event to the tail of the
same queue while the current message is being handled, but it must not wait for
that event to be processed. The queue consumer must never submit a client request
to its own queue and await the response. Circular synchronous dependencies among
queued messages are prohibited.

Immediate deterministic state-machine work, including transition K when an
authorized Finish Game request finds the already-established exhausted-deck
condition, completes within the current message. Merely entering
`ROUND_COMPLETE` with an exhausted deck does not take K. A future independent
occurrence, such as a timer expiry or browser response, enters the global FIFO
queue as a new message.

Gameplay playlist selection resolves catalog data and builds the deck
synchronously inside its serialized handler. This preserves message atomicity.
No music-library access occurs while preparing a playlist (Section 60.3).
Administrative playlist operations run in FastAPI worker threads outside the
controller and its FIFO (Section 60.9).

Buzz timing uses a trusted server-side receipt timestamp captured at the
authoritative application ingress boundary before the request waits in the
global queue. The public client request contains no timestamp, elapsed time,
playback position, or speed claim. The current ingress boundary is
`GameController.submit_request`; the Phase A WebSocket adapter calls this
boundary promptly after validation and never accepts client timing claims.

Playback start, playback deadline, buzz receipt, elapsed buzz time, and timer
scheduling use one monotonic clock domain. The UTC playback-start timestamp is
retained for diagnostics/history only. For monotonic start `S` and snapshotted
duration `D`, the deadline is `S + D`, and a buzz is time-eligible exactly when
`S <= receipt < S + D`. A buzz at the deadline is late. Eligibility never
depends on whether the timer task happened to run or on when the queue consumer
eventually processes the request.

Buzz requests and playback-timeout events retain ordinary FIFO ordering in the
one global queue. A pre-deadline buzz queued before the timeout can therefore
win even if processed after the deadline; its trusted receipt timestamp is used
for elapsed time. A post-deadline buzz is rejected even if queued before the
timeout event. Once either transition F or G completes, the later queued event
is stale and harmless. Messages are not reordered by timestamp or priority.

Discard Game, Finish Game, End Game, and Close Game are typed client requests on this same
queue. An accepted End Game retires any preparation/playback timer owned by the
controller, and Close Game retires any remaining owned timer before a new game
can use the controller. Cancellation is only an efficiency mechanism: queued
events retain the former game/round/preparation identities and are rejected by
ordinary identity/state validation if processed after finalization or closure.

The application controller also owns a deliberately small authoritative
connection registry. It maps each `(game_session_id, member_token)` membership
to one current opaque connection ID and connected/disconnected status; it does
not duplicate member names, roles, scores, or game state. Connection
establishment, replacement, and loss are messages on the same FIFO queue as
gameplay, so registry and domain membership changes cannot race. Registering the
same live connection is idempotent. Registering a different connection replaces
the predecessor, and a delayed event from the predecessor is then stale.

Connection-establishment records and connection-loss/capability/preparation
events are trusted transport-facing inputs. The Phase A WebSocket transport
generates and authenticates connection IDs and translates observed transport
occurrences into these messages; a browser cannot assert an arbitrary
connection ID. Registration alone never creates membership. Create Game or Join
Game remains responsible for validated membership creation, while an existing
member's trusted registration may resume that member's current connection.

## 5. Music Storage

### 5.1 Configured music root

The installation configuration supplies an absolute music root, for example:

```text
/mnt/nas/audio
/mnt/thumbdrive/music
/srv/example/music
D:\Music
```

Track rows store only paths **relative** to that root.

Example:

```text
music_root:
/mnt/nas/audio

track.relative_path:
Rock/AC-DC - Beating Around the Bush.mp3
```

Machine-specific absolute paths must not be stored per track.

The maintainer manages the physical music collection externally. The music
root may be mounted read-only. Section 61.2 defines the catalog maintenance
boundary.

## 6. Track Metadata

Preferred filename format:

```text
Artist - Title.mp3
```

The delimiter is exactly space-hyphen-space. Split on the **first** occurrence of `" - "`.

Example:

```text
AC-DC - Beating Around the Bush.mp3
```

becomes:

```text
artist = AC-DC
title  = Beating Around the Bush
```

Metadata resolution order:

1. Try strict filename parsing.
2. If filename parsing does not produce both artist and title, try embedded metadata such as ID3 tags.
3. If neither source produces usable artist and title, report a metadata problem.

Selected v0.2.0 track fields:

```text
track_id
created_at
relative_path
artist
title
duration_seconds
file_size_bytes
metadata_source
metadata_status
media_status
problems
enabled
```

Parsed metadata is stored in SQLite and is not re-parsed during every game.
The offline import can store rows with inspection problems.
Reconciliation reports rejected new files in Catalog Problems and retains
existing records that become unhealthy (Sections 61.5 and 61.6). The
`enabled` field in the v0.2.0 schema was removed in Increment 1B
(Section 61.3).

`created_at` records when the track was first inserted into the catalog. It is
stored in UTC, is not a filesystem or release timestamp, and is shared by all
new tracks inserted by the same import operation.

## 7. Stable Track Identity and Reconciliation

New catalog records receive database-generated integer `track_id` values. The
SQLite implementation uses non-reusing autoincrement semantics: an ID belonging
to a previously committed record is not assigned to a later record after the
original is deleted. Track identity is independent of relative paths, metadata,
and the recording fingerprint specified in Section 61.4. The schema
enforces unique relative paths, and Increment 2A enforces uniqueness of
non-NULL fingerprints. Section 61.5 defines planned path-first reconciliation
and preservation of track IDs, original UTC insertion timestamps, and
playlist memberships.

## 8. `/admin`

The operator configures the music root at launch. The administrative
HTTP API lists the stored catalog and supports playlist maintenance
(Section 60.9). Python APIs also support catalog import and history inspection.

The standalone `/admin` interface is for the game maintainer and is separate
from the Songmaster's gameplay controls. It is desktop-oriented and runs
without authentication on the trusted LAN. Playlist management is available
without creating or joining a game. See Section 60.10 for the page architecture
and workflows.

Playlist composition and administrative preview are implemented in v0.2.0.
Catalog Songs and Catalog Problems have dedicated workspaces (Sections 61.10
and 61.12).
The Playback and Scoring modal edits installation settings over the current
workspace (Section 65). Game History provides read-only access to archived
games, scoring configuration, and round details (Section 66).

A future `/statistics` endpoint may provide charts and long-term analytics.

## 9. Catalog Import and Maintenance

The Python `scan_music_library()` function discovers MP3s and returns metadata
and validation results. `import_tracks()` inserts new catalog rows. Both
remain available as offline operator helpers. Startup opens an initialized WST
database and applies recognized production upgrades. Playlist selection uses
stored catalog facts. Catalog maintenance establishes duration and media health.

**Reconcile Catalog** discovers new music as part of maintaining an
existing catalog and preserves playlist composition. Section 61.9 describes
the server-managed operation and administrative API. Catalog Songs provides
browser controls for both operations. **Rebuild Catalog** replaces the catalog
and deletes existing playlists after explicit confirmation. Portable playlist
export and import provide independent preservation for rebuild. The
administrative design has no separate **Scan for New Songs** operation.

## 10. Playlists

A playlist is a named persistent composition of direct catalog track references
and live child playlist references. A track or child playlist may belong to any
number of playlists. Playlist membership does not copy music files. Section 60
describes composite resolution and editing in the Python database API, their
use in gameplay, and the administrative HTTP contracts.

SQLite tables:

```text
tracks
playlists
playlist_tracks
playlist_inclusions
```

The Python database API creates, edits, and deletes playlists and manages their
track membership. The game UI selects an existing playlist. The
`GET /api/playlists` discovery endpoint reports the number of unique stored
tracks reachable from each root playlist as `song_count`.

Playlist names use Unicode NFKC normalization and whitespace collapsing,
preserve display capitalization, and are unique under a Unicode-normalized,
case-folded key. The existing character validation and 32-character limit
apply to the normalized name. A playlist may carry a free-text description.
On selection in the lobby, WST snapshots:

```text
playlist_id
playlist_name
playlist_created_at
playlist_song_count
```

Thus a later playlist with the same name remains historically distinguishable.

## 11. Player Browser Identity

V1 has no accounts or passwords. Three lifetimes govern identity and state.

- **Browser-local.** The browser remembers the last-used display name and the
  Interface Sounds setting across reloads, browser restarts, and server
  restarts. A remembered name only prefills editable name entry.
- **Server run.** The server issues an opaque browser identity token and
  associates it with one current player name and Song Audio target preference.
  The server recognizes only tokens in its current in-memory registry. A new
  process starts with an empty registry, no active game, no Song Audio targets,
  and no last selected playlist. The browser may still have an old token and a
  remembered name, but must confirm a name to establish a new identity.
- **Game.** Each game has its own ID, memberships, scores, Songmaster, playlist
  snapshot, deck order and cursor, rounds, and scoring state. Reconnecting to
  the same game resumes the current membership and committed score even after
  a long absence. Entering a later game creates a fresh zero-score membership.
  Completed-game history is durable in SQLite. Unfinished games are lost on
  server restart.

The private game membership token routes authoritative gameplay and the
physical connection ID identifies which socket can act for that membership.
The public participant UUID is stable for one membership across reconnect and
Songmaster changes. It is a display and routing handle with no credential
authority. A later game issues a different public participant UUID. Typing an
existing name from a different browser cannot recover that membership.

## 12. Player Names

Once a player joins a game, that display name is immutable for that membership.
Selecting another name never renames or reuses the selected membership.

Normalize for uniqueness by trimming leading/trailing whitespace, collapsing adjacent whitespace, Unicode normalization, and Unicode-aware case folding.

Preserve the user's entered capitalization for display.

Disconnected players continue to reserve their names.

Allowed characters:

- Unicode letters;
- Unicode numbers;
- spaces;
- hyphen `-`;
- underscore `_`;
- apostrophe `'`;
- period `.`.

Maximum after normalization:

```text
24 characters
```

## 13. Joining, Disconnecting, and Round Eligibility

New players may join in `LOBBY` and in every started gameplay state through
`SCORING`, including `ROUND_COMPLETE`. New membership is not accepted in
`FINISHED`; that retained state displays the participants' completed results.
New members begin with zero committed points and no usable browser-audio
capability. A recognized browser carries its current player's Song Audio
choice into a later game. New identities and replacement players begin with
Song Audio disabled. Joining does not confer Songmaster authority except
under the existing recovery rules.

A player joining during an active round immediately sees synchronized game state
and standings but may not buzz in that already-active round.

The buzz-eligible player set is snapshotted on transition C, `ROUND_COMPLETE →
AUDIO_PREPARING`, before audio preparation begins. A genuinely new member who
joins after that snapshot may observe the pending/current round but may not buzz
in it. An existing member who was included in the snapshot remains eligible by
browser token: disconnect prevents that member from buzzing only while
disconnected, and the member may buzz again after successfully reconnecting
through the current authoritative connection while the round remains open,
unless that member already gave up. An
existing member who was not connected at transition C is absent from the
snapshot and cannot gain eligibility by reconnecting later in the song.

Automatic reconnect uses the recognized browser's current player. A same-game
reconnect preserves the membership, name, score, and any still-assigned role.
A new connection must establish its own audio capability and does not change
a preparation-target or playback-client snapshot.

If the remembered name is reserved in a later game, the browser returns to
ordinary name entry with that name prefilled. A browser without a current
membership can confirm an available name and then join with a fresh,
zero-score membership. The browser remembers the confirmed name for future
connections. The reservation and score of the existing member stay intact.

**Change Player** explicitly retires the current membership during the lobby or
between songs. The outgoing player stays on the scoreboard, disconnected,
with their committed score and their name reserved. The new player receives
a distinct zero-score membership with Song Audio disabled. The browser can
only resume its new member. Entering a retired name cannot reclaim the old
score. If the outgoing player is Songmaster, the normal departure and recovery
path applies. The retired membership cannot reclaim the role, and its
replacement on the same browser is excluded from that recovery election. If
no other participant is available, the game waits for an eligible connection.
Simply handing the device to someone else leaves the current member, score,
and authority in place.

During `PLAYING`, replacing the current authoritative connection of a
contestant in the transition-E `playback_clients` snapshot is itself an
irreversible playback-path interruption. The replacement becomes authoritative,
but the interrupted round is voided and consumed atomically; reconnection cannot
resume it. A same-live-connection registration is idempotent. A delayed loss or
capability event from the superseded connection is stale and cannot void the
same or a later round.

A duplicate registration of the exact same live connection changes no domain
fact and does not change buzz eligibility. A legitimate replacement or
reconnection changes the authoritative connection but does not change the
frozen token-based eligibility snapshot. Buzz requests are accepted only from
the member's current authoritative connection; a merely snapshotted or
disconnected token is insufficient, and a stale predecessor connection is
rejected. Connection identity establishes whether a request is currently
authoritative, not whether the member was present when the song began.

Disconnecting does not remove a player from the game. Scores and game membership
persist while the game exists. At most one membership associated with a browser
identity may be connected at once.

Connection-bound events validate the current game, existing membership, and
current connection before applying their ordinary state/preparation/round
checks. Thus an old connection cannot disconnect its replacement, change its
audio capability, report READY/FAILED for it, or buzz through it. Stale events
are expected operational rejections and do not stop the queue consumer.

There is no explicit V1 Leave Game feature.

## 14. Songmaster

Exactly one game member is Songmaster.

The Songmaster is an ordinary player plus control privileges.

The initial Songmaster is the player who creates the game.

Songmaster-only controls must be hidden from ordinary players, not merely disabled.

The Songmaster must never be sent pre-reveal artist/title metadata.

## 15. Voluntary Songmaster Transfer

Manual Songmaster transfer is legal only when no round is active:

- `LOBBY`
- `ROUND_COMPLETE`

The current Songmaster selects another **connected** player and confirms the transfer.
Decision 116 governs the voluntary recipient list order and selection retention.

The recipient need not accept.

Scores, deck, and player identity are unaffected.

## 16. Game Creation and Start

### 16.1 Create Game

Creating a game creates a game session, adds the creator as a game member, makes
that player Songmaster, copies remembered playback preferences into game
settings, validates and snapshots the persisted scoring configuration, and
initializes scores. Missing or invalid scoring settings reject Create Game
with a repair diagnostic. If
the last playlist from this server run
is usable, the lobby starts with that playlist selected and a prepared deck.
Otherwise the selection is empty. The game enters `LOBBY` and waits for an
explicit Start Game to lock the selection.

### 16.2 Discard Game

The current connected Songmaster may discard a game in `LOBBY` or
`ROUND_COMPLETE`, including when the deck is exhausted, using `cancel_game`.
This discards the live `GameSession` and all game-local memberships, roles, names,
scores, and playlist selections, then returns directly to `NO_GAME`. It does not
enter `FINISHED`, freeze standings, or create completed history. Persistent
catalog and playlist data are unaffected.

The browser token mechanism is independent of game membership. A token from a
discarded game may immediately create a new game with its recognized current
player name and a fresh membership, role, and score.

### 16.3 Start Game

Starting a game is separate from creating it.

Only the current connected Songmaster may start the game in `LOBBY`. Start Game
is independent of every player's audio preference, connection capability, and
output confirmation.

Playlist requirements:

- exactly one playlist selected and already prepared;
- the prepared deck contains at least one available entry eligible for the
  current playback duration.

`Start Game`:

1. uses the exact deck already prepared by playlist selection;
2. does not resolve, rebuild, deduplicate, or reshuffle it;
3. locks the selected playlist permanently for this game;
4. records `started_at`;
5. enters `ROUND_COMPLETE`, whose ordinary entry scan may consume leading
   duration-ineligible or unavailable entries.

If every prepared entry is duration-ineligible or unavailable, Start Game is
rejected and the game remains in `LOBBY` with its playlist and pointer-zero
deck intact.

## 17. Deck Semantics

The deck is immutable from successful playlist selection onward. An explicit
selection in `LOBBY` atomically replaces it with a newly shuffled pointer-zero
deck, including when the Songmaster selects the same root again. Start Game
locks the existing selection and deck.

The original deck position is permanent.

If entries are skipped later, positions are not renumbered.

Example: if entries 18 and 19 are skipped after playing `17 of 123`, and 20 is the next played song, the next round displays `20 of 123`.

The deck pointer means:

> the next deck entry not yet consumed.

During `AUDIO_PREPARING` and `PLAYING`, it still points at the current selected/playing entry.

It advances exactly when that entry becomes consumed.

Skipped entries are consumed permanently and do not return even if settings later change.

Deck exhaustion and game finalization are separate authoritative facts. The
server establishes exhaustion during `ROUND_COMPLETE` entry scanning, may wait
there while final-round score correction remains available, and finalizes only
when the connected Songmaster subsequently requests **Finish Game**.
Saving a longer duration can also mark the remaining deck exhausted without
consuming entries. Finish Game records those remaining duration skips before
freezing the game. Shortening the duration before finishing can make an
unconsumed entry playable again.

## 18. Game Settings

Per-game Songmaster settings:

- playback offset;
- playback duration;
- speed-bonus plateau percentage.

The SQLite `playback_preferences` table stores two independent rows keyed by
`kind`: `remembered` and `factory`. Migration `0004_playback_preferences` seeds
both rows with a 30-second offset, a 30-second duration, and a 10% plateau.
Every new game reads the remembered row. An accepted Save updates the current
game and commits the same three values to the remembered row before publishing
the authoritative state. If the SQLite write fails, the live settings and deck
availability are rolled back. Remembered values survive Discard Game, creating
subsequent games, and restarting WST.

The database stores the three numeric values as text to preserve whole seconds
and decimal percentages. In DB Browser for SQLite, use **Browse Data** on
`playback_preferences`, edit the row marked `factory`, then use **Write
Changes**. Startup leaves these values in place. Restore reads the validated
factory values afresh. Missing or invalid factory data produces an error.
Missing or invalid remembered data uses the initial 30/30/10 values for new
games until a successful Save repairs the remembered row.

Settings may be changed in:

- `LOBBY`
- `ROUND_COMPLETE`

They may not change during preparation, playback, reveal, or scoring.

Each round snapshots the effective settings used for that round.

**Restore Factory Defaults** reads only the factory playback row. Saving
the restored values updates only the game's playback settings and the
remembered playback row. Scoring configuration is stored separately
and is excluded from both operations.

## 19. Remaining-Deck Eligibility Information

For playlist selection or a settings proposal, assess exactly
`deck[deck_pointer:]` using the proposed duration. The shared assessment
reports total remaining, duration-ineligible, and eligible counts. Eligibility
depends only on whether track duration is at least playback duration; configured
offset and speed plateau do not change it.

The assessment is read-only: it does not advance the pointer, record skips, or
remove entries. If one or more entries are ineligible, the requesting
Songmaster receives an informational warning with an **Understood** dismissal.
When a duration change would make more than half the remaining songs
ineligible, Save requires confirmation before applying either the new game
settings or the remembered preferences. An offset over 120 seconds also
requires confirmation, including when there is no prepared deck. See
Section 56 for the request contract.

## 20. Effective Playback Offset

Let:

```text
configured offset = O
configured duration = D
track duration = L
```

If `L >= D`:

```text
effective_offset = min(O, L - D)
```

If `L < D`, the track is too short under the current settings and is skipped by `ROUND_COMPLETE`.

Store both configured and effective offset in history.

## 21. Audio Preference

Audio output is a per-client preference.

**Play Music on This Device** starts off for a new or replacement player.
The server retains the current player's choice across games, reconnects, and
Songmaster changes within the same run. Browser capability is reconfirmed when
needed. **Test Speaker** can also retest an already-ready device. Unchecking
the preference disables playback eligibility. Server restart clears Song
Audio, while the independent Interface Sounds setting stays browser-local.

Audio preference may change only in `LOBBY` or `ROUND_COMPLETE`.

## 22. Valid Audio Target

A valid audio target is a connected client with music output enabled and usable
browser-audio capability on its current authoritative connection. In production,
this capability requires confirmation of audible output. Transition C may use
the Songmaster's device, other players' devices, or any combination of them.

Browser-audio capability is connection-specific. It is reset to false whenever
the authoritative connection changes, while the member's audio-enabled
preference survives. A later capability event is accepted only from the current
connection. Frozen preparation targets remain historical facts if a target
disconnects; the next transition C derives new targets from current membership,
connection, preference, and capability facts.

If an eligible candidate exists and the Songmaster presses Play Song in
`ROUND_COMPLETE` while no valid audio target exists:

- reject the request and show a Songmaster-only error dialog directing them to
  enable and confirm music output on at least one connected device;
- stay in `ROUND_COMPLETE` without beginning preparation;
- leave the deck pointer, consumed entries, and skip records unchanged, even
  if a settings change prompted a candidate rescan.

If the deck is exhausted, the separate authorized Finish Game operation takes
transition K without requiring or inspecting an audio target.

## 23. Pre-Reveal Metadata Secrecy

Artist/title and revealing path information must not be sent to any client before reveal, including the Songmaster.

Because filenames themselves contain artist/title, audio delivery must not expose a pre-reveal URL or payload containing the real filename/relative path.

Use an opaque audio/preparation identifier or equivalent mechanism.

Start Game retains artist/title internally in each immutable game-deck track
snapshot so Reveal remains a synchronous domain operation and later catalog
changes cannot rewrite the answer for the active game. These internal deck,
preparation, and actual-round objects are not player-facing response payloads
and must not be serialized by the transport before Reveal.

## 24. Player-Facing Song Display vs Deck Pointer

The deck pointer and the currently displayed round are distinct concepts.

The player-facing display should preserve the most recently played/revealed song independently of internal deck traversal.

Example after song 17 has been revealed:

```text
displayed deck position = 17 of 123
displayed artist        = The Police
displayed title         = Every Breath You Take
```

Internally, `ROUND_COMPLETE` may already have advanced the deck pointer to 20 after skipping entries 18 and 19.

The UI must still show song 17 until the next round actually begins.

On the first entry into `ROUND_COMPLETE` from `LOBBY`, there is no previous played song, so displayed deck position, artist, and title are blank.

During `AUDIO_PREPARING`, continue showing the old revealed song.

Only on transition into `PLAYING`:

- update displayed deck position to the new song;
- blank artist;
- blank title.

## 25. Authoritative Normal-Flow State Machine

```mermaid
stateDiagram-v2
    [*] --> NO_GAME

    NO_GAME --> LOBBY: A Create Game
    LOBBY --> NO_GAME: Discard Game
    ROUND_COMPLETE --> NO_GAME: Discard Game
    LOBBY --> ROUND_COMPLETE: B Start Game

    ROUND_COMPLETE --> AUDIO_PREPARING: C Play Song / candidate available
    AUDIO_PREPARING --> ROUND_COMPLETE: D Prepare Failed
    AUDIO_PREPARING --> PLAYING: E Prepare Ready

    PLAYING --> AWAITING_REVEAL: F Buzz
    PLAYING --> AWAITING_REVEAL: G Timeout or unanimous surrender

    AWAITING_REVEAL --> SCORING: H Reveal after Buzz
    AWAITING_REVEAL --> ROUND_COMPLETE: I Reveal after Timeout

    SCORING --> ROUND_COMPLETE: J Accept Score

    ROUND_COMPLETE --> FINISHED: K Finish Game / deck exhausted
    FINISHED --> NO_GAME: L Close / Reset
```

End Game and Songmaster disconnect/failover are global overlays described
below. Contestant playback-client loss can also return `PLAYING` to
`ROUND_COMPLETE` outside this normal flow. The Mermaid diagram is the current
reference. `docs/statemachine.svg` is the earlier A–L design sketch.

## 26. Transition Table A–L

| ID | From | To | Trigger/condition |
|---|---|---|---|
| A | `NO_GAME` | `LOBBY` | Valid player requests Create Game |
| B | `LOBBY` | `ROUND_COMPLETE` | Current connected Songmaster requests Start Game with a selected playlist and a prepared deck containing an eligible entry. Audio output is optional. |
| C | `ROUND_COMPLETE` | `AUDIO_PREPARING` | Current connected Songmaster requests Play Song, an eligible candidate exists, and at least one valid audio target exists |
| D | `AUDIO_PREPARING` | `ROUND_COMPLETE` | No audio target can prepare selected song; SM acknowledges failure |
| E | `AUDIO_PREPARING` | `PLAYING` | Preparation evaluation finds at least one READY target |
| F | `PLAYING` | `AWAITING_REVEAL` | First valid buzz wins before timeout |
| G | `PLAYING` | `AWAITING_REVEAL` | Playback expires or every connected eligible player gives up before a valid buzz |
| H | `AWAITING_REVEAL` | `SCORING` | Reveal requested and round ended by buzz |
| I | `AWAITING_REVEAL` | `ROUND_COMPLETE` | Reveal requested and round ended by timeout |
| J | `SCORING` | `ROUND_COMPLETE` | Accept Score requested and provisional scoring choice exists |
| K | `ROUND_COMPLETE` | `FINISHED` | Songmaster requests Finish Game and deck is exhausted |
| L | `FINISHED` | `NO_GAME` | Songmaster closes/resets finished session |

Discard Game is an unlettered lifecycle operation from `LOBBY` or
`ROUND_COMPLETE` directly to `NO_GAME`.

## 27. State: `NO_GAME`

Entry invariants:

- no active game;
- no Songmaster;
- no deck;
- no current round.

Internal work:

- establish/change local display identity;
- restore browser token;
- present Create Game and the Scoring Guide to the connected player.

Transition A actions:

- create game session;
- create creator membership;
- assign Songmaster;
- copy remembered playback preferences;
- initialize scores;
- resolve the last selected playlist from this server run and prepare its lobby
  deck if it is still usable, or leave the selection empty;
- record `created_at`;
- broadcast new game.

Target: `LOBBY`.

## 28. State: `LOBBY`

Entry invariants:

- active game exists;
- exactly one Songmaster;
- either no playlist and no deck, or exactly one selected playlist with a
  non-empty immutable pointer-zero prepared deck;
- no active round;
- playlist selection editable.

Internal work:

- players join/disconnect/reconnect;
- Songmaster selects, replaces, or clears the one playlist;
- Songmaster changes game settings;
- players change audio preference;
- voluntary Songmaster transfer allowed.
- connected Songmaster may discard the unstarted lobby directly to `NO_GAME`.

Discard Game removes the session without final standings
or a retained results state.

Playlist-selection internal action:

- resolve exactly one persistent playlist and validate stored catalog facts;
- deduplicate stable track identities within that playlist;
- snapshot its name, creation time, and song count;
- build and shuffle a complete immutable deck;
- initialize the pointer at zero and atomically replace any prior selection.

Transition B only locks that prepared playlist/deck and records game start.

Target: `ROUND_COMPLETE`.

## 29. State: `ROUND_COMPLETE`

Meaning:

> There is no active round. Previous awards are committed, and the latest
> accepted buzz award can still be corrected while its window is open.
> State entry finds the next playable entry or establishes exhaustion. Later
> settings changes reassess eligibility without consuming entries.

### Entry actions

On every entry:

1. Leave the player-facing previous-song display unchanged.
2. Examine the deck entry under the current deck pointer.
3. If pointer is past the deck end, set `deck_exhausted = true` and stop.
4. If the current candidate is too short for the playback duration or its
   media is unavailable:
   - record it as skipped with reason;
   - increment deck pointer;
   - repeat.
5. When a playable candidate is found:
   - leave pointer on that candidate;
   - set `deck_exhausted = false`;
   - stop.

After entry completes, either the deck is exhausted or the pointer identifies
the next duration-eligible candidate that passed the availability scan. A settings or filesystem change may
invalidate that fact without consuming anything. Eligible decks project Play Song and
exhausted decks project Finish Game. The authorized request reruns the scan
before committing any new skips.
An exhausted result remains in `ROUND_COMPLETE`; state entry never finalizes the
game merely because the scan reached the deck end.

### Internal work

- change game settings;
- perform the read-only remaining-deck eligibility assessment;
- change player audio preference;
- voluntary Songmaster transfer;
- join/disconnect/reconnect;
- view standings.

If the authorized Play Song request finds an eligible candidate but no valid
audio target, reject it as specified in Section 22. Candidate scan changes
are committed only when C or K proceeds. Play Song is rejected on an exhausted
deck. Finish Game takes K without any audio checks.

The most recently completed buzz round may be score-corrected as an internal
`ROUND_COMPLETE` action while its explicit round-scoped correction window is
open. A correction replaces its prior adjudication and award; the engine applies
only the net point difference and does not re-enter the state, rescan the deck,
or consume another entry. Timeout-completed rounds are not correctable.

### Transition C — begin audio preparation

Condition:

```text
deck_exhausted == false
AND Play Song requested by the current connected Songmaster
AND valid audio target exists
```

Actions:

- bind track under pointer as prospective next track;
- snapshot round settings;
- calculate effective offset;
- snapshot the buzz-eligible player set and valid audio targets for the
  prospective round;
- create pending audio-preparation context;
- close any previous round's score-correction window only when these transition
  actions successfully commit;
- do not change old-song display.

Target: `AUDIO_PREPARING`.

### Transition K — explicit finalization of an exhausted deck

Condition:

```text
deck_exhausted == true
AND Finish Game requested
AND requester is the current connected Songmaster
```

Actions:

- apply remaining duration skips if exhaustion was established by settings
  assessment;
- close any remaining score-correction window;
- set `end_reason = deck_exhausted`;
- do not validate audio targets or create audio preparation work.

Invalid, stale, unauthorized, or disconnected requests do not take K and do not
close the score-correction window.

Play Song returns the immutable pending preparation when it finds a playable
candidate. If the scan exhausts the deck, the game stays in `ROUND_COMPLETE`
with Finish Game available and any score-correction window still open. Finish
Game returns finalization facts after the synchronous archive write.

The availability read runs before the corresponding transition commits.
A catalog read failure leaves a requested Start, Play Song, timeout Reveal,
Accept Score, or preparation failure acknowledgement available for retry.
Disconnect and connection replacement still normalize the game in the same
event during a catalog read failure. Their normalization applies only a duration scan in that
case. The next authorized Play Song rescans media before binding a preparation.
Exhaustion and transition K create no preparation UUID or timer.

Target: `FINISHED`.

## 30. State: `AUDIO_PREPARING`

Meaning:

> A specific next song has been selected and the targets snapshotted at
> transition C are attempting to prepare it without playing it.

Entry actions:

- send opaque preparation/playback information to the snapshotted targets;
- ask clients to preload/prepare without starting playback;
- begin collecting readiness/failure responses.

Internal work:

- collect READY/FAILED responses;
- maintain preparation timeout as needed;
- keep artist/title secret;
- keep old song display visible;
- keep buzzing disabled.

A pending preparation context is allowed, but this is not yet a played round.
The prospective round's buzz-eligible player set is already frozen from
transition C. New members joining during preparation are observers for this
round. Reconnecting neither adds a missing token nor removes a token already in
that snapshot.

Every targeted client begins with status `PENDING`. A target's first accepted
`READY` or `FAILED` response is terminal and cannot be replaced. Evaluate the
preparation when every target has reached a terminal status or when the
application-owned preparation timeout expires. The initial timeout is five
seconds.

At evaluation, take transition E if at least one READY target is still on its
original preparation connection. Only those targets become `playback_clients`.
With no such target, remain in `AUDIO_PREPARING` with failure acknowledgement
pending. Late responses cannot change the finalized outcome.

If a contestant connection is lost during preparation, its target remains
pending unless a valid terminal response was already recorded. No response is
fabricated. The existing preparation timeout therefore remains the mechanism
that can finish collection without hanging, and any READY/FAILED event from the
lost or replaced connection is rejected.

### Transition D — preparation failure

Condition:

- no audio target can prepare selected song, or readiness timeout ends with zero ready targets;
- Songmaster acknowledges failure dialog.

Actions:

- record current deck entry as skipped with reason `audio_preparation_failed`;
- increment deck pointer;
- discard pending preparation context;
- leave previous-song display unchanged.

Target: `ROUND_COMPLETE`.

If entry scanning finds no later eligible candidate, remain in exhausted
`ROUND_COMPLETE` until a later authorized Finish Game request takes K. Transition
D does not reopen a correction window that successful transition C already
closed.

### Transition E — preparation ready

Condition:

- response evaluation occurs after every target responds or timeout expires;
- at least one target is READY at that evaluation.

Actions:

1. create/commit actual round record;
2. associate it with current deck entry;
3. record the set of READY clients commanded to play as this round's `playback_clients`;
4. update displayed deck position to this track's original position;
5. blank displayed artist/title;
6. command `playback_clients` to start;
7. record authoritative playback start time;
8. start authoritative round timer;
9. enable buzzing for the player set snapshotted on transition C.

Target: `PLAYING`.

The authoritative transition and round/timing facts are implemented before
browser playback delivery. The application controller now schedules the
playback-duration timer from the authoritative monotonic deadline. The timer
only posts a typed `PlaybackTimeoutEvent` to the global FIFO queue; it never
invokes the domain engine directly. Actual preload and playback-start commands
remain transport work. Internal deck entries, track IDs, paths, and answer
metadata must not be serialized into pre-reveal client notifications.

## 31. State: `PLAYING`

Meaning:

> The song is actively playing, the round clock is running, and eligible players may buzz.

Entry invariants include a non-empty `playback_clients` set established by transition E and the already-frozen buzz-eligible player set established by transition C.

Internal work:

- maintain authoritative elapsed time;
- update optional progress display;
- accept a valid buzz or an irreversible surrender from an eligible member;
- reject ineligible/stale/duplicate buzzes;
- keep artist/title hidden.

### Transition F — buzz

Condition:

- the game and actual-round identities match;
- state is `PLAYING` and buzzing is enabled;
- the requesting member is currently connected and belongs to the frozen
  transition-C buzz-eligible set and has not surrendered;
- the trusted server receipt timestamp is within the strict monotonic playback
  interval; and
- no earlier terminating event has completed.

Actions:

- set `round_end_reason = BUZZ`;
- record buzzer;
- record authoritative buzz elapsed time;
- disable buzzing while preserving the bound entry, settings, scores, and deck
  pointer.

The Songmaster is eligible on the same basis as every other eligible player. A
player does not need to be a `playback_client` to buzz. Speed multiplier and
points remain later scoring work; the stored winner and trusted elapsed time are
sufficient inputs without reconstructing timing from wall-clock timestamps.

Target: `AWAITING_REVEAL`.

### Transition G — playback expiration

Condition:

- the event identifies the current game and actual round;
- state remains `PLAYING`; and
- the deadline is reached without a valid buzz, or every connected member
  of the transition-C eligibility snapshot has surrendered. Recheck after
  a contestant disconnect if playback continues. Playback-client loss and
  Songmaster recovery retain their normal precedence.

Actions:

- set `round_end_reason = TIMEOUT`;
- record that there is no winner or buzz elapsed time;
- disable buzzing while preserving the bound entry, settings, scores, and deck
  pointer.

Target: `AWAITING_REVEAL`.

The queue establishes processing order, while the trusted receipt timestamp
establishes buzz deadline eligibility. A canceled timer is only an efficiency;
game/round/state checks make an already queued timeout harmless.

### Playback-client loss during `PLAYING`

If **any** contestant in the current round's `playback_clients` set disconnects
or has their current authoritative connection replaced during `PLAYING`:

- stop/cancel the authoritative round timer;
- disable buzzing;
- stop remaining playback clients as appropriate;
- mark the round void;
- set `void_reason = playback_client_lost` and retain the lost member identity;
- award zero points;
- consume the current song by advancing the deck pointer exactly once;
- preserve the voided round in history;
- enter `ROUND_COMPLETE`.

Do not wait for an audio reconnect grace period and do not replay the song. Some participants may already have heard part of it.

For this increment, the implemented loss triggers are disconnect or replacement
of the current authoritative browser connection. A browser-audio capability
update alone is not treated as connection loss. Membership in the immutable
transition-E `playback_clients` snapshot is authoritative; current audio
preference/capability is not. A buzz-eligible contestant absent from that
snapshot may disconnect without voiding or consuming the round and may regain
their original transition-C buzz eligibility after reconnecting while the same
round remains `PLAYING`.

The accepted contestant loss, membership update, void record, single deck
advance, live-round cleanup, and `ROUND_COMPLETE` entry scan occur in the same
global FIFO event. The application then retires its playback timer. The most
recent completed song display and all committed scores remain unchanged; the
voided answer is not revealed. If the scan exhausts the deck, the game waits in
exhausted `ROUND_COMPLETE` for an explicit Songmaster transition K request.

If the lost playback client is also the Songmaster, process the Songmaster-disconnect overlay as the controlling failure path and do not independently consume/void the round a second time.

Songmaster playback-client loss is handled by the reconnect-grace overlay. Its
normalization owns the one void, one deck advance, playback-timer retirement,
and recovery process; the ordinary contestant playback-loss path does not run
in parallel. Recovery projections carry the interruption and round-voided facts
for the production room to display.

Connection loss outside `PLAYING` does not retroactively void a round:
`AUDIO_PREPARING` still resolves through preparation responses/timeout,
`AWAITING_REVEAL` and `SCORING` preserve their established termination outcome,
and `ROUND_COMPLETE`/`FINISHED` consume nothing.

## 32. State: `AWAITING_REVEAL`

Meaning:

> Playback has ended, but the answer remains hidden while players may discuss it.

The played entry remains current and unconsumed throughout this state. Reveal
then selects one of two implemented paths: H keeps the buzzed entry current
through `SCORING` for later transition J, while I completes and consumes a
timeout entry before entering `ROUND_COMPLETE`.

### Entry actions

1. stop audio;
2. disable buzzing;
3. cancel/clear playback timer;
4. preserve the deck pointer on the bound current entry;
5. preserve immutable round-start facts and the authoritative termination
   outcome;
6. keep artist/title hidden and retain enough outcome data for the UI to
   show the buzzer/time or playback expiry.

The domain entry behavior performs the authoritative state and buzz-disable
work. The application controller retires its playback timer, and Phase C1 sends
the ordered physical audio-stop command. Actual browser playback is Phase C2.

The termination outcome invariants are:

- buzz termination has one eligible winning member and a trusted elapsed time
  within the strict playback interval;
- timeout termination has neither a winner nor buzz elapsed time;
- no pending audio preparation exists;
- the bound entry remains under the unconsumed deck pointer;
- scores and playback-setting snapshots remain unchanged; and
- artist/title remain hidden.

Post-play display behavior while awaiting Reveal is:

- buzz case: show buzzer and buzz time;
- timeout case: indicate play interval expired;
- artist/title remain hidden.

Internal work:

- players discuss verbally;
- Songmaster has Reveal Answer;
- no scoring controls yet.

### Transition H — reveal after buzz

Condition:

```text
Reveal requested
AND round_end_reason == BUZZ
```

The request must identify the current game and actual round and must come from
the current connected Songmaster. Reveal is never automatic.

Actions:

- reveal authoritative artist/title;
- update player-facing round snapshot;
- preserve the actual-round identity, settings snapshot, buzzer, and trusted
  buzz elapsed time;
- preserve the deck pointer on the current unconsumed entry;
- preserve all committed scores.

Target: `SCORING`.

### Transition I — reveal after timeout

Condition:

```text
Reveal requested
AND round_end_reason == TIMEOUT
```

The same current-game, current-round, and connected-Songmaster authorization
requirements apply.

Actions:

- reveal artist/title;
- update player-facing snapshot;
- record the round completed with no buzzer and zero points in the live
  most-recent-completed-round snapshot;
- consume the bound played entry exactly once by incrementing the zero-based
  deck pointer;
- clear the active-round and live termination fields;
- enter normal `ROUND_COMPLETE` candidate scanning and remain there when the
  deck is exhausted.

Target: `ROUND_COMPLETE`.

## 33. State: `SCORING`

Meaning:

> The answer is visible after a buzz and the Songmaster is adjudicating the round. Any displayed scoring choice remains provisional until explicitly accepted.

Entry invariants require the still-current actual round, a valid BUZZ
termination with eligible winner and trusted elapsed time, the revealed answer,
disabled buzzing, no pending preparation, unchanged committed scores, and no
completed snapshot for this current round. The entry does not consume the deck
entry or assign points.

Internal work:

Songmaster may repeatedly choose:

```text
Artist
Title
Both
Neither
```

Each selection replaces the prior provisional choice, recalculates provisional points, updates the displayed provisional scoreboard, and remains changeable.

`Accept Score` is visible immediately but disabled until the first scoring option is selected.

The production browser offers **Artist Only**, **Title Only**, **Both**, and
**Neither** as a radio group with no initial selection. It sends each choice
through `select_score` and waits for the authoritative projection before
enabling **Accept Score**. **Neither** applies the game’s fixed value.
Contestants see the revealed answer, winner, buzz time, and provisional
award in a read-only view. Acceptance sends the projected choice together
with the round UUID through the existing `accept_score` command.

### Transition J — accept score

Condition:

```text
Accept Score requested
AND provisional scoring choice exists
```

Actions:

- identify the winner from the immutable BUZZ termination;
- calculate points with the existing pure scoring arithmetic using the actual
  round's frozen duration and plateau plus its trusted buzz elapsed time;
- add that award to the winner's committed cumulative score;
- record an immutable completed-round snapshot containing the original round,
  termination, adjudication, and award;
- consume the played deck entry exactly once and clear live round/termination
  fields;
- open correction eligibility for this completed buzz round.

The revealed artist/title/deck-position display remains unchanged.

Transition J is implemented synchronously through the global controller queue.
Normal `ROUND_COMPLETE` duration scanning finishes before the scoring request
returns. If that scan exhausts the deck, the game remains in `ROUND_COMPLETE`
with this completed buzz round's correction window open.

### Score correction after transition J

While still in `ROUND_COMPLETE`, the connected current Songmaster may replace
the most recent completed buzz round's Artist/Title/Both/Neither decision. The
award is always recalculated from that completed round's original settings and
trusted elapsed time. The winner's cumulative score changes by:

```text
new award - previous award
```

Repeated identical correction is idempotent, and `Neither` is a valid fixed-value
replacement. Correction does not change the round identity, winner, answer,
timing/settings snapshot, deck pointer, display, or state.

The correction window closes at the exact successful advance boundary: a
rejected Play Song request leaves it open; successful C closes it when a new
song is bound for preparation, and successful K closes it when the exhausted
game is finalized. A later preparation failure and return to `ROUND_COMPLETE`
does not reopen it. Only a later transition J may establish a new window for
its own completed buzz round.

Production exposes **Correct Score** in the completed song panel while the
authoritative correction window is open. The Songmaster selects a replacement
adjudication and submits it with **Save Correction**.

Target: `ROUND_COMPLETE`.

## 34. Scoring Rules

Neither awards its configured integer once, with no speed adjustment.
The default is zero. Negative awards, provisional totals, committed totals
and final scores are allowed. Surrender and timeout never apply Neither.

Artist, Title and Both have independent base scores. For duration `D`, plateau fraction `P`, trusted
buzz elapsed time `t`, and the game's configured maximum multiplier `M`:

```text
plateau_end = P * D
```

If `t <= plateau_end`:

```text
multiplier = M
```

Otherwise:

```text
multiplier = M - (M - 1) * (t - plateau_end) / (D - plateau_end)
```

Clamp to `[1, M]`.

If plateau is 100%, the multiplier remains `M` for the entire interval.

Final points:

```text
points = truncate(base_score * multiplier)
```

The software does not judge fuzzy correctness; the Songmaster/humans do.

### 34.1 Installation scoring configuration

The production baseline seeds the singleton SQLite `scoring_configuration`
row with `id = 1`. Revision `0003_neither_score` adds the fixed Neither value.

| Column | Initial value |
| --- | --- |
| `artist_base_score` | 20 |
| `title_base_score` | 20 |
| `both_base_score` | 60 |
| `neither_base_score` | 0 |
| `maximum_score_multiplier` | 3.0 |

The maintainer edits the values using **Playback and Scoring** in
Administration (Section 65). **Create Game** loads all five values in a
single database read. The validated, immutable snapshot applies beginning in
the lobby and throughout the game, including preview, provisional awards,
score acceptance, correction, and later rounds. The completed archive stores
this snapshot alongside the applied multiplier, base score, and points for
each adjudicated round. Scoring remains read-only to the Songmaster.

## 35. State: `FINISHED`

Meaning:

> The game is over. No gameplay or scoring changes remain possible. Final results remain visible until the finished session is closed/reset.

Explicit K closes any still-open correction window. Scoring the final available
entry therefore leaves its correction window open while the exhausted game
waits in `ROUND_COMPLETE`; the Songmaster may replace that award repeatedly.
The latest committed award is included in frozen final standings when the
Songmaster then requests Finish Game. Correction is unavailable in `FINISHED`.

Voluntary End Game also enters `FINISHED`, with
`end_reason = songmaster_ended_game`. Unlike natural transition K, voluntary
finalization may retain an unexhausted deck or a pointer on an unfinished actual
round. Final standings always contain committed scores only. An unfinished
actual round is retained as a void and contributes no award.

### Entry actions

1. record game end timestamp;
2. calculate/freeze final standings;
3. retain final metadata in the live session;
4. freeze an immutable, persistence-ready completed-game history snapshot;
5. clear transient playback/preparation/timer state;
6. broadcast final game state;
7. replace gameplay controls with final-results UI.

### Transition L — close/reset

Condition:

- the current connected Songmaster requests Close Game for the retained
  finished session.

Only the Songmaster may take transition L. The Songmaster remains in charge through the end of `FINISHED`; if the Songmaster disconnects, normal reconnect-grace/failover rules apply.

Actions:

- tear down the live game session;
- clear game-local transient state and memberships;
- clear Songmaster assignment;
- clear deck/current-round/display state;
- preserve recognized browser players, their Song Audio choices, and the last
  selected playlist in the running server;
- leave future client notification to the transport layer.

Target: `NO_GAME`.

The application controller atomically archives the frozen history on entry to
`FINISHED`, before reporting successful finalization. Transition L requires the
controller to have observed a successful archive commit and retries an unknown
or failed commit before teardown, so a write failure cannot silently discard
the only authoritative snapshot. Successful teardown releases the controller's
commit marker. A recognized browser can create or enter the
next game with its current display name and a fresh zero-score membership.
Roles are assigned by the new game's creation and recovery rules.

## 36. Global Overlay: End Game

The current connected Songmaster can use End Game in the lobby or any started
gameplay state before `FINISHED`. The production room exposes the action even
when Controls is unavailable. The browser requires explicit confirmation with
Cancel on the left and End Game on the right. The dialog explains that final
standings will be saved and an unresolved round awards no points. Cancel,
Escape, or tapping outside the dialog leaves state untouched.

General rule:

> Preserve everything already final; void anything still unresolved; then enter `FINISHED`.

Discard Game takes the game directly from `LOBBY` or `ROUND_COMPLETE` to
`NO_GAME` without final standings or history.

From `LOBBY`:

- finish with current participants, settings and any selected playlist;
- archive the prepared deck as unplayed if one exists;
- retain a null `started_at` because Start Game did not occur;
- set `end_reason = songmaster_ended_game` and enter `FINISHED`.

From `ROUND_COMPLETE`:

- nothing to void;
- preserve the previous-song display, deck pointer, skip facts, completed
  rounds, and committed scores;
- close any open correction window;
- set `end_reason = songmaster_ended_game`;
- enter `FINISHED`.

From `AUDIO_PREPARING`:

- cancel preparation;
- discard pending prospective-round context;
- do not create a played round;
- do not consume the unplayed candidate or fabricate a void;
- preserve the previous-song display and committed scores;
- set end reason;
- enter `FINISHED`.

From `PLAYING`:

- stop the authoritative interval and disable buzzing;
- retain the immutable actual-round facts in a void record;
- retain no termination facts because F/G did not occur;
- keep the current answer hidden and award no points;
- set end reason and enter `FINISHED`.

From `AWAITING_REVEAL`:

- retain the actual round and existing buzz-or-timeout termination in a void
  record;
- keep the answer hidden and award no points;
- set end reason and enter `FINISHED`.

From `SCORING`:

- retain the actual round, buzz termination, and already-revealed answer in a
  void record;
- preserve the revealed display but do not invent an accepted adjudication;
- award no points, set end reason, and enter `FINISHED`.

A provisional score in `SCORING` does not count unless Accept Score has already taken transition J.

The live `last_voided_round` snapshot is immutable and retains the actual round,
the `game_ended` reason, optional F/G termination facts, and whether Reveal had
already occurred. A void is not a zero-point completed round: ordinary timeout
transition I creates a completed zero-point round, while voluntary termination
of an unresolved played round creates a void with no scoring decision or award.

## 37. Global Overlay: Songmaster Disconnect / Failover

Unexpected Songmaster disconnect is represented without adding a ninth normal
state. `GameSession.songmaster_recovery` is either absent or contains an
immutable recovery generation with status:

```text
SM_RECONNECT_GRACE
SM_INDEFINITE_SUSPENSION
```

The snapshot retains the recovery UUID, disconnected incumbent token,
interrupted and normalized normal states, monotonic start/deadline,
preparation-discarded flag, and voided-round identity when applicable. The
normal `GameState` remains the normalized stable state. A completed recovery is
retained separately as `last_songmaster_recovery_outcome`, including whether the
incumbent returned, automatic failover occurred, or an indefinite suspension
was resumed and which member became Songmaster. Public projections expose safe
recovery facts and public participant IDs. Private membership tokens stay on the
server.

The application-owned grace period is:

```text
10 seconds
```

The `GameController` captures a trusted monotonic start, computes the deadline,
and owns one timer. The timer only posts a generation- and game-scoped
`SongmasterReconnectGraceExpiredEvent` to the global FIFO queue. It never
mutates the engine. Reconnect/registration ingress also captures trusted
monotonic receipt time before queue waiting. A reconnect is timely exactly when
`receipt < deadline`; receipt at the deadline is late. FIFO order remains
authoritative, while this strict timestamp rule prevents queue delay from
changing whether the incumbent met grace.

While either recovery status is active, normal gameplay, setting, lifecycle,
scoring, and final-close commands are rejected rather than queued for later.
Join/reconnect, current-connection replacement, contestant disconnect, and
connection capability operations remain available. No preparation or playback
context, buzzing, or normal gameplay timer may remain active. The disconnected
incumbent remains the one assigned Songmaster during grace and indefinite
suspension until recovery formally resolves.

Source-specific normalization:

- From `LOBBY`: nothing to void; resume `LOBBY`.
- From `ROUND_COMPLETE`: preserve scores, completed display, correction facts,
  skips, and pointer; resume `ROUND_COMPLETE`.
- From `AUDIO_PREPARING`: retire preparation timing and discard prospective
  context without creating a round or consuming the candidate, then enter
  `ROUND_COMPLETE` through its ordinary candidate scan.
- From `PLAYING`: disable buzzing, retire playback timing, retain one
  `VoidedRound` with `songmaster_disconnected`, consume the current entry once,
  restore the last completed-song display (or blank), and enter
  `ROUND_COMPLETE`. This is the same controlling path whether or not the
  Songmaster belongs to `playback_clients`.
- From `AWAITING_REVEAL`: retain the already-established buzz/timeout termination
  in a `songmaster_disconnected` void, resolve the entry exactly once under the
  current unconsumed-pointer implementation, restore the prior completed-song
  display, and enter `ROUND_COMPLETE` without points.
- From `SCORING`: retain the buzz termination and already-revealed answer in the
  void, discard unaccepted/provisional scoring, resolve the entry exactly once,
  preserve committed scores, and enter `ROUND_COMPLETE`.
- From `FINISHED`: preserve frozen standings, end facts, and history and remain
  in `FINISHED`; recovery restores only authority to Close Game.

Normalizing a played unresolved entry always creates a `VoidedRound`, never a
zero-point `CompletedRound`. Deck advancement is based on the established
unconsumed pointer and occurs once. Old preparation READY/FAILED/timeout,
playback timeout, and buzz events retain their original preparation/round IDs
and are stale after normalization. Exhaustion discovered on
`ROUND_COMPLETE` entry still waits for an authorized later transition K.

If the original Songmaster's membership is still current and reconnects within
grace, the new connection becomes authoritative, connection-specific browser-audio capability resets to false,
the role and all membership/score/preference facts remain, the timer is retired,
and the overlay clears. Normalization is not undone: voided audio is not replayed
and discarded scoring is not restored. A queued old expiry is rejected by game
and recovery UUID validation.

Replacing a still-live authoritative Songmaster connection is treated as an
instantaneous interruption and verified reconnect: source-state normalization
runs once, the replacement connection becomes authoritative, browser-audio
capability resets, and the same Songmaster resumes immediately without a grace
timer. Re-registering the unchanged live connection is idempotent. A delayed
loss or capability event from the superseded connection is stale. In
particular, a replacement during `PLAYING` cannot create both a playback-client
void and a Songmaster-loss void, and a replacement after `PLAYING` uses only the
applicable unresolved-state normalization above.

If grace expires and eligible connected contestants exist, the replacement is
the longest-continuously-connected eligible contestant. The registry assigns a
monotonic server connection-establishment sequence to every establish,
reconnect, or replacement; unchanged registration retains its sequence. The
lowest current sequence wins, with immutable original game join order as the
final deterministic tie-breaker. The disconnected incumbent and any successor
from the same browser's Change Player action are excluded from this election.
Failover changes the one Songmaster token atomically, preserves both members'
names, preferences, scores, and identities, retires grace, clears the overlay,
and resumes the normalized state.

If the old Songmaster later reconnects after failover, they return as an
ordinary player with reset connection-specific browser-audio capability. They
have no automatic role-reclamation privilege; ordinary voluntary transfer rules
remain limited to `LOBBY` and `ROUND_COMPLETE`.

If grace expires with no eligible connected member, the game stays open. Change
the recovery snapshot to `SM_INDEFINITE_SUSPENSION`, remove its deadline, retire
the one grace timer, and retain the normalized game, deck, scores, membership,
and live history in memory. There is no polling or repeated expiry timer.

When the first eligible connection is subsequently established—an existing
member reconnecting or a permitted brand-new member joining—that same FIFO
operation promotes the member, clears suspension, and resumes the normalized
state. An original Songmaster who did not use Change Player participates on
equal terms and may regain the role by being that first successful connection. A late connection cannot
reverse a failover or expiry event already processed ahead of it.

This allows a solo player to leave a running game at `ROUND_COMPLETE` and later
continue from the same deck position during the same server run.

Recovery invariants require a stable normalized normal state, exactly one role
assignment, a disconnected incumbent while the overlay is active, no active
round/preparation/buzzing, valid generation/deadline facts, and zero eligible
connected members during indefinite suspension. Controller timer cancellation is an
efficiency only: game ID, recovery UUID, state, connection ID, preparation ID,
and round ID checks make duplicate, superseded, cross-game, and late queued
events harmless expected rejections.

Phase B projections notify clients when grace starts, a round is voided, the
incumbent returns, authority transfers, indefinite suspension begins, and a
later connection resumes the game without exposing pre-reveal track metadata.
Phase C1 additionally stops/cancels affected audio activity.

V1 does not persist active-game state across server restart/crash.

## 38. Buzz Mechanics and Surrender

During `PLAYING`, eligible players including the Songmaster see **I Give Up!**
above the live scoring graph and **Buzz In!** below it. Surrender is immediate,
irreversible and scoreless. It disables both actions for that player, keeps
the progress display and audio active, and leaves Songmaster duties intact.
The shared count includes connected members of the frozen set only. A new
joiner sees the count but cannot act. Reconnection restores a surrender by
membership token. Transition E clears surrenders for the next actual round.
A single eligible player can end playback alone through G. Reveal and
progression follow I as for natural expiration.

On press, the client immediately disables its own buzz control and sends a buzz request.

The first valid server-accepted buzz wins. Later buzzes are rejected.

No rebound guessing exists.

A player may buzz knowing only artist or title.

If the player later has no answer, Songmaster may adjudicate `Neither`.

## 39. Timeout / Discussion / Reveal

If nobody buzzes by timeout:

- playback ends;
- no score is awarded;
- answer remains hidden;
- players may discuss indefinitely;
- Songmaster manually presses Reveal.

No automatic reveal and no automatic next round.

There is no pre-song countdown/metronome state or delay in V1. Successful audio preparation transitions directly into `PLAYING`; normal human pacing is provided by the Songmaster before pressing Play Song.

If a buzz occurred, players may discuss the verbal answer in `AWAITING_REVEAL`; Songmaster manually reveals; system enters `SCORING`.

## 40. Scoreboard

Sort descending by score.

Ties remain ties; no V1 tiebreaker.

Disconnected players remain in standings.

Connection state should be visually distinguishable.

During `SCORING`, the displayed scoreboard **must** update immediately for all players to reflect the current provisional adjudication.

Implementation must distinguish the committed score total from the current round's provisional contribution. Changing Artist/Title/Both/Neither replaces only that provisional contribution; it must never accumulate multiple provisional choices. `Accept Score` commits the currently displayed provisional contribution.

## 41. Solo Play

Minimum player count is one.

In solo play the sole player is also Songmaster.

The player still presses Play Song, listens, buzzes, reveals, adjudicates, and accepts score.

No special solo state machine exists.

## 42. Game History

Completed game history is retained indefinitely in the same SQLite database as
the catalog and playlists. Migration `0003_create_completed_game_history`
adds five normalized tables:

```text
completed_games
completed_game_participants
completed_game_playlists
completed_game_songmaster_events
completed_game_deck_entries
```

`completed_games.game_id` is the immutable game UUID and archive root. The root
stores lifecycle times, end reason, the final game settings, and a canonical
content hash. Migration `0005_unstarted_game_history` makes `started_at`
nullable for games ended in the lobby and preserves existing history. Child rows use real foreign keys to the archive root. References
to buzzers, lost playback clients, and Songmaster predecessors/successors use
game-local participant IDs. Historical playlist IDs and stable track IDs are
retained as descriptive references, not foreign keys to mutable catalog rows.
Artist, title, playlist name, playlist creation time, playlist song count,
participant name, final rank, and final score are copied into the archive.
For a composite selection, the archived playlist fields identify the selected
root and its unique resolved stored track count at selection. The archive
retains the original deck entries and needs no inclusion graph.

Every original deck position has exactly one historical row with outcome:

- `completed`: an actual round finalized by timeout or accepted scoring;
- `voided`: an actual played round discarded by End Game, Songmaster loss, or
  playback-client loss;
- `skipped`: a prospective entry consumed without becoming an actual round,
  with `duration_ineligible` or `audio_preparation_failed` as its reason;
- `unplayed`: an immutable deck entry never reached before voluntary game end.

Only played outcomes have a round UUID and playback-start facts. A completed
timeout has a termination reason and an explicit zero award but no buzzer or
adjudication. A void has no accepted adjudication or award, even if a buzz or
timeout had already terminated playback. A duration-ineligible skip has no
effective offset because no legal playback interval existed. Unknown artist or
title values from lower-level synthetic domain inputs remain null rather than
being fabricated; normal persistent-playlist resolution supplies both.

The live aggregate retains immutable tuples of every completed round and void,
all skip records with their skip-time settings, and ordered Songmaster events.
`last_completed_round` and `last_voided_round` remain bounded normal-gameplay
views. Score correction replaces the matching item in the completed-round
tuple and applies only its existing scoreboard delta, so the archive contains
one round with the authoritative final adjudication and award. Playlist
selection copies catalog artist, title and duration into each immutable
`TrackReference` and selected-playlist metadata into
`SelectedPlaylistSnapshot`. Start Game checks candidate accessibility using
the current catalog path without changing those snapshots. Finalization uses
the game-local facts.

Initial assignment, manual transfer, automatic failover, timely incumbent
reconnect, and resumption from indefinite suspension are ordered game-local
Songmaster events. A reconnect event whose predecessor and result are the same
participant is distinguishable from actual succession. Recovery generations
and ordinary stale-event validation prevent duplicate events.

The Songmaster event boundary is `ended_at`. Recovery while the retained game
is already in `FINISHED` remains a live authority mechanism for Close Game and
is visible through the existing recovery outcome, but it is not a retroactive
change to the immutable completed-game archive.

On every supported transition into `FINISHED`, the domain freezes one
`CompletedGameHistory`. In the same serialized FIFO handler, the controller
writes the root and every child row in one SQLAlchemy transaction. An identical
retry for the same UUID is harmless because its canonical hash matches. A UUID
with different content raises a conflict and is never overwritten. Database
failure is returned as an explicit operational error while the live game stays
in `FINISHED`; `RetryCompletedGamePersistenceRequest` retries the retained
snapshot through the WebSocket API. The production UI retries through Close
Game, which uses the controller's known-success guard and retries the
idempotent save before transition L whenever no successful commit was observed,
so failed history cannot be silently lost.

The persistence read interface is `list_completed_games()` for stable
newest-first summaries and `get_completed_game_history()` for one detached,
read-only structured snapshot. Returned values are ordinary frozen domain data,
not live SQLAlchemy objects. Close Game, later game creation, catalog edits, and
catalog/playlist deletion do not mutate these snapshots. There is no automatic
retention or deletion.

Exact Decimal inputs—track duration snapshots, effective offsets, plateau,
buzz time, and scoring multiplier—are stored as decimal text; awarded points
remain authoritative integers. The historical developmental revision
`0007_scoring_configuration` added and seeded the scoring singleton while
preserving existing catalog, playlist and completed history rows. Roadmap
Assignment E defines the current database initialization and startup policy.
See Section 57 for the retained legacy playlist column.

V1 still does not checkpoint an active game. A process failure before the
atomic FINISHED transaction commits loses that active/in-process game; a
successfully committed completed game survives restart.

## 43. Historical Player Identity

V1 does not attempt to identify the same human across separate games. Each
archive assigns small participant IDs from immutable join order and stores the
game-local display name, final rank, and final score. Browser tokens and
connection IDs are not persisted in completed history and have no meaning to
historical reads.

A future profile/account system may link game-local historical participant
records later, but the current schema neither creates nor implies such a link.

## 44. Audio Readiness Notes

V1 readiness rule:

> At least one snapshotted target must be READY at evaluation before the game
> can enter `PLAYING`. Any eligible player can provide that target.

This rule applies to Play Song and preparation. Players can start the game
with music output disabled everywhere.

Preparation collection waits until every targeted client reports READY/FAILED or
the five-second preparation timeout expires. The first READY response does not
start playback while another target remains pending. If several clients are
enabled and evaluation finds at least one READY target, that is sufficient to
begin a V1 round. Only READY targets still on their original preparation
connection at evaluation belong to that round's `playback_clients`.

With zero READY targets, the outcome becomes final but remains in
`AUDIO_PREPARING` until the connected Songmaster acknowledges the failure. The
selected entry is not consumed before acknowledgement.

Once `PLAYING` begins, loss of **any** member of `playback_clients` voids and consumes the round as specified in the `PLAYING` state. V1 does not attempt to continue with a reduced playback-client set.

Future remote multi-location play may require one designated playback client per physical location, per-location readiness, and synchronized future-start timestamps.

The preparation timeout is application-level configuration, initially five
seconds, rather than a player-facing game setting. Its timer may only post a
typed timeout event to the global authoritative queue; it must not invoke the
game engine directly.

READY/FAILED events identify the reporting member and source connection. The
controller validates that source against its current-connection registry before
domain preparation applicability checks. The same validation applies to
connection loss, capability updates, and buzz ingress. The transport creates
authenticated connection IDs and submits these events with the trusted
physical-connection identity. Phase B implements state projection, and Phase C1
implements server-side audio command delivery; browser execution is Phase C2.

Active-state new membership, contestant disconnect, same-token reconnect,
contestant playback-client connection-loss voiding, and Songmaster
disconnect/reconnect/failover are implemented. All connection lifecycle changes
and recovery timer events use the same serialized controller queue as gameplay.

## 45. Browser Autoplay

Browsers may restrict programmatic audio until the user interacts with the page.

Turning on Play audio on this device should initialize/unlock browser audio where possible.

A client should not claim READY unless it has a usable audio path and has prepared the selected audio sufficiently for immediate playback.

## 46. UI Philosophy

Phone-first game UI should be state-dependent.

Do not show every possible control disabled at all times.

Exception: in `SCORING`, `Accept Score` is visible immediately but disabled until a provisional scoring choice exists, avoiding layout shift.

In `LOBBY` and `ROUND_COMPLETE`, the toolbar shows one **Controls** button
for every player. The QR invite remains a separate Songmaster-only action.
The **Player Controls** panel contains the music checkbox and speaker test
with **Off**, **Check Needed**, or **Ready** status, followed by the independent
**Interface Sounds** checkbox (enabled by default). **Change Player** and
**Disconnect…** share the last row. A matching **Songmaster Controls** panel
follows only for the current Songmaster.
Playlist selection, playback settings, role transfer, and confirmed Discard
Game follow the recipient's authoritative permissions. Change Player follows
the existing departure and recovery rules when the outgoing player is Songmaster.

The return button reads **Back to Lobby** or **Back to Game** for the
respective state and restores focus to the toolbar button. Controls closes
on loss of membership, a change of player identity, or departure from the
configuration states. An authoritative role transfer updates the Songmaster
panel immediately while the Player Controls remain available. The screen may
scroll vertically and must fit a 360×640 viewport without horizontal overflow.

### No-round controls

The browser presents controls from authoritative `ROUND_COMPLETE` deck
availability. The displayed song position may be behind the internal pointer.

In `LOBBY` and `ROUND_COMPLETE`, the connected Songmaster sees **Discard Game**
in **Game Administration** under **Songmaster Controls**, even when the deck
is exhausted. Confirming it invokes `cancel_game` and returns to
`NO_GAME` without results.

When another eligible song exists, the Songmaster sees **Play Song**, which
invokes the authoritative Play Song operation. Transition C requires a valid
audio target. On rejection for lack of a target, the Songmaster sees the
Section 22 error and can retry after any connected player confirms output in
**Controls**.

When the deck is exhausted, **Finish Game** replaces **Play Song** and sends
`finish_game` to take transition K. Everyone sees the exhausted deck status
while the last revealed song and result remain visible. The Songmaster can
still correct the last accepted buzz score before finishing.

**End Game** is available in the Songmaster's room in every unfinished phase.
**Close Game** is available to the authorized Songmaster on the **Game Over**
screen and invokes transition L. Finish Game, End Game, and Close Game include
the game session ID and require the current authoritative connection.

Displayed position is not an exhaustion signal. For example, the last played
song may retain original position 64 of 67 while positions 65–67 were consumed
as duration-ineligible skips; authoritative deck availability is exhausted even
though the displayed position is 64.

## 47. Configuration Hierarchy

```text
SQLite remembered playback preferences
        ↓ new game
per-game settings
        ↓ round preparation
per-round effective values
```

The independent SQLite factory row supplies editor values only when the
Songmaster selects **Restore Factory Defaults**. Both rows initially use
30 seconds, 30 seconds, and 10%. Songmaster reconnect grace defaults to 10
seconds and the application-level audio preparation timeout to 5 seconds.

Scoring follows a separate lifetime (see Section 34.1).

```text
SQLite scoring configuration
        ↓ Create Game
immutable game scoring snapshot
        ↓ completed-game archival
historical scoring snapshot
```

## 48. Important V1 Invariants

1. Server owns authoritative game state.
2. Songmaster is also a contestant.
3. Songmaster receives no pre-reveal answer information.
4. Exactly one Songmaster exists while a game is active.
5. V1 supports one active game per server.
6. Exactly one playlist may be selected; it is replaceable only in `LOBBY` and
   locks at Start Game.
7. Selection immediately creates a pointer-zero deck; it is shuffled once and
   remains immutable through Start Game and all rounds.
8. Duplicate stable track identities within the selected playlist appear once.
9. Deck positions never renumber.
10. Deck pointer identifies the next unconsumed/current selected entry.
11. Normal `ROUND_COMPLETE` entry identifies the next duration-eligible
    candidate or exhaustion. A settings change may make the current pointer
    ineligible without consuming it; Play Song then performs the candidate scan
    before transition C. Finish Game takes transition K separately and records
    remaining skips if exhaustion came from settings assessment.
12. Transition B is independent of audio preferences and availability.
    Transition C requires at least one valid audio target. Transition K does
    not require an audio target.
13. No round becomes real until audio preparation succeeds.
14. Audio preparation failure consumes/skips that candidate only after SM acknowledges failure.
15. Old revealed-song display remains visible through `ROUND_COMPLETE` and `AUDIO_PREPARING`.
16. Artist/title are blanked only when the next round begins.
17. Round buzz eligibility is snapshotted by browser token on transition C
    before `AUDIO_PREPARING`; later joins do not enter that snapshot, while a
    reconnect neither adds nor removes existing snapshot membership.
18. First valid buzz wins.
19. Buzz and timeout are mutually exclusive terminating events.
20. `AWAITING_REVEAL` disables buzzing and preserves the played entry under the
    current unconsumed deck pointer until the Songmaster explicitly reveals.
21. Reveal is always manual.
22. Timeout rounds go from reveal directly to `ROUND_COMPLETE`.
23. Buzz rounds go from reveal to `SCORING`.
24. Scoring remains provisional until Accept Score.
25. Accept Score is disabled until a provisional choice exists.
26. `ROUND_COMPLETE` contains only finalized previous-round scores.
27. No pause state exists.
28. No pre-song countdown/metronome state exists.
29. No rebound guessing exists.
30. No automatic answer recognition exists.
31. Game settings/audio preference may change only while no round is active.
32. Player names do not change after joining.
33. Disconnected players retain identity and score.
34. A new mid-round member cannot buzz; a snapshotted member may resume buzzing
    after reconnecting through the current authoritative connection, while a
    member absent from the snapshot cannot gain eligibility by reconnecting.
35. Songmaster transfer is manual only in `LOBBY` or `ROUND_COMPLETE`.
36. Unexpected Songmaster loss may invoke automatic failover.
37. Unresolved rounds are voided on Songmaster loss.
38. Provisional scoring is discarded on Songmaster loss.
39. If Songmaster grace expires with no eligible connected players, the game
    stays suspended in memory. The first eligible connection resumes the game
    and takes the Songmaster role.
40. The Songmaster remains authoritative through `FINISHED`; only the connected
    Songmaster may close/reset the finished session through transition L.
41. Discard Game is legal in `LOBBY` and `ROUND_COMPLETE`, returns directly to
    `NO_GAME`, and creates neither standings nor completed history.
42. End Game is legal in the lobby and all started gameplay states before
    `FINISHED`. The production UI requires confirmation without adding a state.
43. End Game from an actual-round state retains that round as a zero-award void;
    End Game from `AUDIO_PREPARING` fabricates neither a round nor a void.
44. Loss of any current-round `playback_client` during `PLAYING` voids and consumes that round and returns to `ROUND_COMPLETE`.
45. Active games need not survive server restart in V1.
46. Completed game history persists indefinitely after one atomic FINISHED
    archive transaction; Close Game never deletes it.
47. Transition L clears the live session and game-local memberships while
    browser identities remain recognized for fresh membership within this run.
48. Preparation waits for all targets or timeout before evaluating READY targets.
49. A target's first accepted READY/FAILED result is terminal for that preparation.
50. Preparation failure does not consume the selected entry until Songmaster acknowledgement.
51. Transition E creates the actual round and includes only READY targets as playback clients.
52. Playback start, deadline, buzz receipt, elapsed time, and timeout scheduling
    use one authoritative monotonic clock domain; UTC is diagnostic only.
53. A buzz is deadline-eligible only at or after monotonic playback start and
    strictly before the deadline.
54. Client requests cannot supply authoritative buzz timing metadata.
55. Buzz and timeout races retain global FIFO processing order; timers only
    enqueue system events.
56. F/G preserve the winner/elapsed-or-timeout outcome without assigning points,
    revealing answer metadata, or consuming the played entry.
57. Reveal is accepted only from the current connected Songmaster for the
    current game and actual round in `AWAITING_REVEAL`.
58. H reveals a buzz round and enters `SCORING` without consuming its entry or
    changing committed scores.
59. I reveals a timeout round, records zero awarded points, consumes its entry
    exactly once, and enters normal `ROUND_COMPLETE` scanning.
60. Revealed previous-song display survives `ROUND_COMPLETE`, preparation, and
    deck exhaustion; transition E alone replaces its position and hides the
    answer for the next actual round.
61. Player-facing DTOs project state-appropriate data from the controller.
62. J uses the recorded BUZZ winner, trusted elapsed time, and frozen round
    settings to award points, consumes the played entry once, and enters normal
    `ROUND_COMPLETE` scanning within the same request.
63. A completed buzz round retains one current adjudication and award; correction
    replaces that award by net delta and never accumulates multiple awards.
64. Score correction is round-scoped and legal only in `ROUND_COMPLETE` before
    the next successful C or K; a rejected Play Song leaves it open, while a
    later preparation failure cannot reopen it.
65. Timeout-completed rounds and `FINISHED` games are not score-correctable.
    Exhaustion alone does not close final-round correction eligibility;
    explicit K closes it and freezes standings with the latest committed award.
66. Exhausted `ROUND_COMPLETE` has no playable candidate, active round,
    preparation, or frozen standings and may retain score correction. The
    pointer is at deck end after entry scanning. If read-only settings
    assessment established exhaustion, Finish Game commits the remaining skips.
67. Deck exhaustion and game finalization are distinct facts; only an
    authorized Finish Game request takes K after exhaustion is established.
68. `FINISHED` supports either natural deck exhaustion or voluntary early
    termination; only natural K requires an exhausted deck.
69. A voided round is distinct from a completed timeout round and retains no
    accepted scoring choice or point award.
70. Game ID, browser token, and connection ID are separate identities; every
    connection-bound event must match all applicable scopes.
71. Connection registration/replacement and domain connection changes are
    serialized through the one global FIFO consumer.
72. A stale connection cannot disconnect or mutate the current connection's
    capability/preparation/buzz facts.
73. A connection replacement resets browser-audio capability but preserves the
    member's game-local identity, score, role, and audio preference.
74. Joining after transition C cannot add eligibility for that song. An
    originally snapshotted member may buzz after reconnecting if currently
    connected through the authoritative connection; reconnecting does not
    restore local audio playback.
75. Discard Game and transition L clear the former game's connection registry
    associations; FINISHED retains them until Close Game.
76. Songmaster recovery is an explicit overlay on `LOBBY`, `ROUND_COMPLETE`, or
    `FINISHED`, not a ninth normal-flow state.
77. Reconnect grace retains the disconnected incumbent as the one assigned
    Songmaster until timely recovery or formal replacement.
78. A Songmaster-loss normalization retires preparation/playback timing and
    leaves no unresolved active round, pending preparation, or enabled buzzing.
79. A played unresolved round interrupted by Songmaster loss creates one
    `songmaster_disconnected` void and consumes its entry exactly once.
80. Grace reconnect is timely only for trusted monotonic receipt strictly before
    the deadline; game/recovery generation identity makes stale expiry harmless.
81. Automatic failover chooses the lowest current continuous-connection
    sequence, with original join order as the final deterministic tie-breaker.
82. Indefinite suspension has no deadline, timer, or eligible connected member.
    The first later eligible connection is promoted in its serialized
    lifecycle operation.
83. Once failover completes, a previous Songmaster with a current membership
    can reconnect as an ordinary contestant. A retired member stays disconnected.

## 49. Future Directions

Possible later additions:

- remote internet play;
- HTTPS and secure joining;
- multiple concurrent games;
- per-location synchronized audio;
- integrated WebRTC voice;
- persistent player profiles;
- active-game crash/restart recovery;
- long-term statistics and charts;
- game names/titles;
- Windows packaging.

These are not V1 requirements.

## 50. Design Philosophy

Who Sings That? is primarily a social game.

The software should strictly enforce the things computers are good at:

- timing;
- state;
- buzz ordering;
- scoring arithmetic;
- deck management;
- persistence.

It should leave human judgment and conversation to the players:

- no automatic answer recognition;
- no forced discussion timer;
- no automatic reveal;
- no automatic next round;
- no attempt to decide whether a fuzzy answer is close enough.

The Songmaster controls pacing.

Timers govern guessing, not conversation.

## 51. Phase A FastAPI and WebSocket Transport

### 51.1 Application entrypoint and lifecycle

The importable FastAPI application is `who_sings_that.web:app`. Tests and other
embedders may call `who_sings_that.web.create_app(ServerSettings(...))` to inject
a temporary SQLite path, music root, or controller factory without module-import
startup work.

FastAPI's lifespan performs the process lifecycle in this order:

1. verify that the configured SQLite database is initialized and supported;
2. apply recognized production upgrades if needed and open one runtime SQLAlchemy engine;
3. create exactly one authoritative `GameController` and its transport map;
4. start the controller's existing global FIFO consumer;
5. accept WebSocket work;
6. on shutdown, stop transport acceptance and close live sockets;
7. drain/stop the controller and retire its owned timers; and
8. dispose the database engine.

No database migration, controller, timer, background task, or listening socket
starts merely by importing the module. V1 requires exactly one Uvicorn worker;
multiple workers would create multiple incompatible authoritative controllers.

Environment settings are:

```text
WST_DATABASE_PATH                  default: wst.sqlite3
WST_MUSIC_ROOT                     default: .
WST_HOST                           default: 127.0.0.1
WST_PORT                           default: 8000
WST_PUBLIC_URL                     default: unset (QR invitations disabled)
WST_LOG_LEVEL                      default: info
WST_MAX_WEBSOCKET_MESSAGE_BYTES    default: 65536
WST_MEDIA_CAPABILITY_LIFETIME_SECONDS default: 120
```

The [current local setup](README.md#run-locally) uses the application module
runner. The basic launch command is:

```bash
WST_DATABASE_PATH=/path/to/wst.sqlite3 \
WST_MUSIC_ROOT=/path/to/music \
uv run --locked python -m who_sings_that.web
```

The direct Uvicorn form supplies its listener and logging options as CLI
flags. Set `--host`, `--port`, `--log-level`, and `--ws-max-size` to match
`WST_HOST`, `WST_PORT`, `WST_LOG_LEVEL`, and
`WST_MAX_WEBSOCKET_MESSAGE_BYTES` when overriding the defaults. Keep the
application environment settings and use one worker. With default listener
and logging settings:

```bash
WST_DATABASE_PATH=/path/to/wst.sqlite3 \
WST_MUSIC_ROOT=/path/to/music \
uv run --locked uvicorn who_sings_that.web:app \
  --host 127.0.0.1 --port 8000 --workers 1 --log-level info --ws-max-size 65536
```

Use `--host 0.0.0.0` (or `WST_HOST=0.0.0.0` with the module runner) for LAN
access. This is an unauthenticated bearer-token game service designed for a
trusted LAN. Do not expose it directly to the public internet; Phase A does not
provision TLS, accounts, OAuth, or an internet-security boundary.

### QR invitations on the LAN

The server uses Segno to render an SVG QR code locally with medium error correction
and a four-module quiet zone. The QR and the displayed joining address use
the same normalized `WST_PUBLIC_URL`.

Launch with explicit database and music paths and a joining address for
your own LAN. For example:

```bash
WST_DATABASE_PATH=/path/to/wst.sqlite3 \
WST_MUSIC_ROOT=/path/to/music \
WST_HOST=0.0.0.0 WST_PORT=8000 WST_PUBLIC_URL=http://192.168.1.20:8000/ \
uv run --locked python -m who_sings_that.web
```

Use an address reachable by the player devices. The setting accepts an
absolute HTTP(S) URL for the root page and normalizes it to a trailing slash. Invalid values,
including loopback and wildcard hosts, credentials, paths, queries, and
fragments, cause a configuration error. If unset or blank, the Songmaster's
Invite Players button is disabled. WST uses the configured address directly.
The operator supplies a host and port reachable by the other devices.

The connected Songmaster can open invitations in the lobby or between
rounds. The QR opens the normal WST entry page, where a contestant connects
and enters their player name. The address is public installation information
and contains no player credential.

### Development and verification

Use the [development and verification guide](docs/development.md) for the
current toolchain, isolated fixture setup, and complete verification commands.

#### Pre-v0.2.0 WebSocket fixture investigation

Two full Python runs reported setup errors against different WebSocket tests.
The retained temporary databases reached Alembic head. In both errors, the
last database write was more than two seconds after fixture setup created the
temporary music directory. The failed solo playback run had no seeded
playlist or synthetic media, which its test body creates before playback.
Older full-run tracebacks identify the same two-second readiness poll in the
shared fixture.

The old poll counted synchronous SQLite migration time against the readiness
deadline. After a long startup delay, the poll could resume and fail while
the controller and Uvicorn still had startup work queued on the same event
loop. Advancing the event-loop clock just after migration reproduced the
setup error for both reported cases on the baseline fixture. In both
reproductions, Uvicorn reached readiness while the failed fixture was
shutting it down. The instrumented baseline full run passed with startup
below 0.44 seconds across all 50 WebSocket cases. The process held 12 to 13
file descriptors after each case.
The module-level unsolicited-message buffer retained entries from closed
clients. Each new client resets its entry, and the fixture error occurred
before any client used the buffer. The original source of the extra startup
latency remains unknown.

The fixture now waits for Uvicorn to finish lifespan startup and register the
listener. Server task completion also wakes setup so an early exit reports
the startup failure. The fixture uses ephemeral loopback ports, per-test
SQLite databases, and bounded graceful shutdown. Two regressions
cover successful WebSocket connection after simulated startup delay and
failure reporting when application startup raises. The change is confined to
the test fixture and its coverage. A server task that hangs during startup
can hold setup open because the fixture waits for readiness or task exit.

The baseline passed 10 ordinary runs of each affected test and one complete
761-test Python run. With the fixture change, both affected tests passed the
controlled startup-delay reproduction. All four targeted cases passed in 15
consecutive runs, and the complete WebSocket module passed 52 tests.
Two consecutive full Python runs passed 763 tests each (111.08 and 109.79
seconds).
JavaScript passed 114 cases across 15 files. Ruff, the Git whitespace check,
and the offline lockfile and installed-environment consistency checks passed.

### 51.2 Endpoint, identity, and membership

The primary endpoint is `/ws`. On acceptance the server sends an unsolicited
`transport_connected` record containing a new opaque process-local
`connection_id` and the configured application message-size limit. A client
cannot choose or override that ID.

Before membership operations, the client sends `establish_identity`. The
server checks the claimed token against its in-memory browser player registry.
A recognized token returns its current display name. An absent or unknown
token receives a new server-issued token without an associated name.
`identify_player` validates and associates a name without joining any game.
Production sends `resume_player` only for a recognized identity. The controller
serializes that request with game changes and resolves the current game,
resuming the same member or joining a fresh one through the ordinary join
rules. A duplicate name on resume or join sends the browser back to
`identify_player` and explicit Join Game. Identification can associate a new
name only for a browser with no current membership. With no active game,
resume leaves the player at Create Game.

`create_game` and explicit `join_game` use the confirmed name. The diagnostic
page can still provide the initial name in those commands. Its game-ID-scoped
`reconnect` resolves the current member only and rejects unknown tokens or
stale game IDs. `evaluate_player_name` checks a proposed change against the
current game's reserved names. `change_player` validates the authoritative
source connection, retires the outgoing member, and binds the new membership
in one controller step.

After identity establishment, nonmember sockets receive coalesced
`game_discovery` records derived from authoritative projection revisions. They
contain active/joinable status, lifecycle state, and the Songmaster display
name. With no active game and valid persisted scoring settings, discovery
supplies the current Scoring Guide curve and base awards at example timing.
One shared worker reads the optional settings off the event loop. Only a
result for the current projection can reach sockets still waiting for idle
discovery. A failed read omits the guide. When a game closes, its invalidation
is queued before discovery for the newly unbound sockets. Discovery carries
no game UUID, browser token, playlist, player totals, song, or media
capability data.

After successful create, join, or reconnect, the socket is bound to that one
game-local member token. Controller registration/replacement remains the
authoritative decision. The transport then makes the new physical socket
current for both the selected membership and browser identity, and closes a
replaced predecessor with private close code `4001`.
Every member command that did not historically carry a source connection ID is
wrapped in a `CurrentConnectionRequest`; source validation and existing request
dispatch occur in one controller FIFO item. A command queued after replacement
therefore cannot authenticate as the old socket. Late predecessor cleanup is
also transport-current checked and cannot disconnect the replacement.

Current-socket close posts the existing trusted `MemberDisconnectedEvent`.
If a handler is cancelled while establishing membership, the accepted
operation and its transport binding settle before current-socket cleanup.
Controller/domain code—not the WebSocket handler—owns contestant round voiding,
Songmaster grace, normalization, automatic failover, and stale-event rejection.

### 51.3 Protocol envelopes

Protocol version is `1`. Client commands are JSON text records:

```json
{
  "version": 1,
  "request_id": "client-correlation-id",
  "type": "buzz",
  "payload": {"round_id": "round-uuid"}
}
```

Success uses an explicit bounded result DTO:

```json
{
  "version": 1,
  "request_id": "client-correlation-id",
  "type": "result",
  "ok": true,
  "result": {"accepted": true, "state": "awaiting_reveal"}
}
```

Expected rejection uses a stable code and safe public message:

```json
{
  "version": 1,
  "request_id": "client-correlation-id",
  "type": "result",
  "ok": false,
  "error": {
    "code": "buzz_not_allowed",
    "message": "Buzzing is not allowed for this member or round."
  }
}
```

Envelopes and operation payloads reject undeclared fields. Unknown operation
names are looked up only in an explicit table and cannot dynamically invoke
Python methods or classes. Malformed JSON, invalid UUIDs/payloads, unsupported
versions, and ordinary expected domain failures normally leave the socket
usable. Unexpected failures are logged without browser tokens, return only
`internal_error`, and close the socket when controller continuation is unsafe.

The application rejects JSON text larger than
`WST_MAX_WEBSOCKET_MESSAGE_BYTES`; Uvicorn must use the matching `--ws-max-size`
listener setting. Binary messages are rejected as invalid commands.

### 51.4 Supported operations

The current operation table is:

```text
establish_identity
identify_player
resume_player
change_player
create_game
join_game
evaluate_player_name
reconnect
select_playlist
deselect_playlist
start_game
set_audio_preference
set_game_settings
set_audio_capability
play_song
finish_game
audio_preparation_ready
audio_preparation_failed
acknowledge_audio_preparation_failure
buzz
surrender
reveal
select_score
accept_score
correct_score
end_game
cancel_game
close_game
retry_completed_game_persistence
transfer_songmaster
```

`surrender` takes only `round_id` and shares the authenticated connection,
game binding, server receipt clock and strict playback interval of `buzz`.
The same FIFO serializes both with joins, disconnects and timeout. The first
accepted action removes that member’s opportunity. Duplicates and stale
game, connection or round submissions cannot change later rounds.

The original application API combines scoring selection and score commit, so
`accept_score` continues to carry `scoring_choice` (`artist`, `title`, `both`,
or `neither`) for compatibility. Phase B additionally exposes `select_score`,
which replaces the current projected provisional choice without committing it.
`correct_score` uses the same choice values after transition J.

`finish_game`, `end_game`, `cancel_game`, and `close_game` require the
originating `game_session_id` in their payload.

`transfer_songmaster` carries a public participant UUID. The
controller resolves that UUID inside the active game and delegates to the
existing token-based authorized domain operation; the recipient's browser token
is never exposed and the public UUID provides no membership proof.

Browser capability and READY/FAILED reports retain their established
response-free `SystemEvent` controller semantics. Their WebSocket result means
the trusted event was accepted onto the authoritative FIFO (`queued: true`),
not that a future outbound state projection has confirmed the resulting domain
state. All other listed gameplay requests await their controller result.

Buzz payloads contain only `round_id`; client timestamps, elapsed time,
playback position, and speed claims are not accepted. `GameController` captures
the monotonic timestamp synchronously in `submit_request` before the buzz waits
in the one global FIFO. The WebSocket layer introduces no second command queue.

### 51.5 Command response privacy

Transport responses are hand-built primitive DTOs. They never serialize a
`GameSession`, deck entry, active round, track reference, connection registry,
or SQLAlchemy object. Pre-reveal results contain no artist, title, future deck
contents, local media path, another member's browser token, or internal timing
facts. Reveal returns a bounded acknowledgement. Per-player state projections
deliver the revealed answer.

## 52. Phase B Authoritative State Projection and Notifications

### 52.1 Public participant identity

`GameMember.public_participant_id` is a random UUID issued by the game engine.
The member record maps its private game-local member token and browser
association to the public ID.
The ID is unique within the game, stable across reconnect and role transfer,
independent of connection IDs, and never persisted as a cross-game account.
Issued IDs are not reused by a later live game in the same process.

Public IDs identify participants in projections, standings, buzzer facts,
recovery facts, and `transfer_songmaster`. A recognized browser identity can
resume only its current player. Private member tokens remain the
authority for bound gameplay and controller operations. Connection IDs remain private
transport-routing facts and are not serialized in game state.

### 52.2 Projection capture and revision semantics

After every controller FIFO dispatch, including timer and unsolicited system
events, the controller constructs explicit immutable projection DTOs directly
from the now-stable aggregate boundary. It never serializes `GameSession`,
`ActiveRound`, `Deck`, track references, SQLAlchemy rows, or connection-registry
records. Expected request failure normally creates no update. If a request
reaches a legitimate durable state change before a later persistence error,
the changed state is still captured before the structured error response.

Every current game begins at revision 1. A game-scoped revision advances only
when public or recipient-visible facts change. Idempotent operations and stale
system events do not advance it. All recipients of one capture see the same
revision. Close or Cancel emits one final inactive projection under the former
game UUID and next revision; a later game has a different game UUID and restarts
at revision 1. Clients compare both `game_session_id` and `revision`, never a
browser clock.

Each connected member capture also carries its authoritative connection ID only
as internal routing metadata. The transport delivers it only if that exact
connection is still current. A replacement capture therefore cannot reach the
predecessor socket. This routing metadata never appears in outbound JSON.

### 52.3 State payload

`state_snapshot` and `state_update` have protocol version 1, no request ID, and
a payload with projection schema version 1. The top-level fields are:

```text
schema_version
game_session_id
revision
server_time
active
state
suspended_for_songmaster_recovery
songmaster_public_participant_id
participants
scoreboard_order
deck
started
finished
selected_playlist_ids
selected_playlists
settings
scoring
displayed_song
current_round
playback_elapsed_seconds (PLAYING only)
recovery
last_recovery_outcome
end_reason
final_standings
recipient
```

Participants contain public participant ID, display name, committed score,
current provisional contribution, effective score, connected state,
and Songmaster state. Scoreboard order is the ordered list of public IDs using
effective score during `SCORING` and committed score otherwise. Ties retain
game join order for deterministic display without inventing a competitive
tiebreaker. Final standings retain their authoritative frozen ranks.

The deck projection exposes size, next original position, exhaustion, and
started state, but never deck entries. Playlist snapshots expose playlist
metadata, not track membership. Settings are copied primitive values.

`displayed_song` follows the state-entry display rules: it may contain the
previous revealed answer through `ROUND_COMPLETE` and `AUDIO_PREPARING`; the
new current answer is blank in `PLAYING` and `AWAITING_REVEAL`; Reveal makes it
visible in `SCORING` or the completed-round display. `current_round` contains
only safe status, opaque preparation/active-round/correction-round UUIDs,
public buzzer identity, termination status, preparation counts, and provisional
adjudication facts. During an open `ROUND_COMPLETE` correction window, the
public buzzer identity and `scoring_correction_round_id` refer to that completed
round; both clear at the successful next-song advance boundary.

When the displayed song matches the last completed round, `current_round`
includes a `completed_result` during `ROUND_COMPLETE` and `AUDIO_PREPARING`.
It contains the termination reason, optional public buzzer identity and
trusted elapsed time, and awarded points. It carries no answer metadata.
The award comes from the completed-round record, including any authorized
correction. Timeout completion carries a zero award and no buzzer.

### 52.4 Recipient facts

The `recipient` object contains only the receiving member's public participant
ID and advisory UI facts:

```text
is_songmaster
eligible_to_buzz
surrendered
has_authoritative_connection
has_control_privileges
audio_enabled
browser_audio_usable
can_act
available_songmaster_operations
```

Buzz eligibility combines the transition-C token snapshot, current connection,
current `PLAYING` state, and enabled buzzing. A new mid-round member is false;
an originally snapshotted contestant who reconnects during the still-live
round becomes true again unless they gave up. During playback,
`current_round.surrendered_count` and `current_round.eligible_connected_count`
give all participants the same totals. Only the recipient sees their own
`surrendered` flag. These fields do not replace domain/controller
validation of incoming commands.

### 52.5 Answer-secrecy boundary

Before authorized Reveal, no projection or notification contains the current
artist, title, relative path, filename, track ID, catalog lookup handle, future
deck entry, or unrestricted internal object. This applies equally to the
Songmaster. Opaque round and preparation UUIDs do not resolve media or metadata
through any Phase B endpoint. A voided unrevealed round projects only its reason
and safe participant identity; its answer stays hidden. After Reveal, the
current artist/title may be projected, and an already completed revealed song
may remain in `displayed_song` under the normal state-entry rules.

### 52.6 Initial synchronization and unsolicited messages

Successful Create, Join, or Reconnect first completes membership/connection
registration in the controller. The transport then binds the physical socket
and enqueues the controller's latest already-captured recipient view as
`state_snapshot`. No transport task reads mutable engine state. The bind and
snapshot enqueue are one event-loop critical section, so a later broadcast
cannot be followed by an older initial snapshot. Reconnect in `FINISHED`
receives final standings; reconnect during recovery receives the normalized
state and overlay; indefinite suspended state remains capturable for the first
later connection.

Later observable captures use `state_update`. Command `result` records retain
their request IDs; unsolicited records always have `request_id: null`, so one
socket can distinguish responses from state and events.

Snapshots carry `previous_game_session_id`, the last game closed on this
socket, or null for its first game. The sender delivers each game's
invalidation snapshot before the next game's membership snapshot. A browser
accepts a different game's snapshot only at the start of the connection or
after the current game's invalidation, with the corresponding predecessor.
This preserves stale-game rejection using the latest accepted state.

`game_event` is a transient structured notice containing game UUID, associated
state revision, event category, and a small safe payload. Implemented categories
are:

```text
game_created
player_joined
player_disconnected
player_reconnected
songmaster_reconnect_grace_began
songmaster_recovery_suspended
songmaster_recovered
songmaster_automatically_changed
songmaster_recovery_resumed
round_voided
playback_client_lost
audio_preparation_failed
game_ended
game_closed
```

Notifications are derived from changed authoritative facts, so stale recovery
expiries or repeated idempotent events do not duplicate them. They are never the
source of current truth; a reconnect recovers entirely from `state_snapshot`.

### 52.7 Delivery and backpressure

The FIFO consumer invokes only synchronous enqueue callbacks after building a
projection. It never awaits a WebSocket send. Every socket owns one sender task,
one mandatory not-yet-sent initial snapshot, one replaceable later-state slot,
and a bounded queue of at most 32 transient events. Rapid state revisions
coalesce to the newest pending capture while an initial or already-sending older
revision completes first. When a newer membership snapshot replaces the pending
snapshot, it also supersedes any updates queued behind the earlier snapshot.
An invalidation seals that game's outbound state. Its pending membership
snapshot, if any, and final invalidation are delivered in order before state
for the subsequent game. The mailbox can retire the closed game's revision
as soon as it queues the invalidation. The bounded closure backlog uses the
existing slow-client close code when it cannot retain that boundary.
Command responses share a per-socket send lock but a slow response affects only that
socket's handler, not the controller.

If a socket cannot drain its transient queue, the server closes it with 1013.
An individual socket send also has a five-second deadline; expiry closes that
socket instead of retaining a permanently blocked sender.
Normal current-socket cleanup then posts the existing authoritative disconnect
event, including playback-client voiding or Songmaster recovery as applicable.
Replacement cleanup is stale and cannot disconnect the successor. Shutdown
detaches projection delivery, closes mailboxes and sockets, awaits sender/close
tasks, then lets the existing lifespan retire controller timers and dispose the
database.

### 52.8 Recovery visibility

During reconnect grace, the stable normalized `GameState` remains in `state`
and `suspended_for_songmaster_recovery` is true. `recovery` contains its UUID,
status, original Songmaster public ID, interrupted and normalized states,
preparation-discarded/round-voided facts, and a server-derived UTC grace
deadline. `server_time` lets a browser render an advisory countdown; the server
monotonic deadline remains authoritative. Indefinite suspension has no
deadline. A completed recovery clears the overlay and retains one safe
`last_recovery_outcome` with public participant IDs.

### 52.9 Provisional scoring and transfer commands

`select_score` carries `round_id` and `scoring_choice`. In `SCORING`, the
connected Songmaster may replace the choice repeatedly. Projection arithmetic
shows one provisional contribution on the immutable buzz winner and sorts by
committed plus provisional score; choices never accumulate. `accept_score`
commits its supplied/current choice through the existing transition J and
clears provisional facts. End Game or Songmaster-loss normalization also clears
them. `correct_score` remains the existing `ROUND_COMPLETE` replacement and
produces a new committed-score projection.

`transfer_songmaster` carries only `recipient_public_participant_id`. The
controller resolves it against current membership, then invokes the existing
`transfer_songmaster` domain operation with its private token. Songmaster
authority, target connection, legal state, and recovery suspension checks are
unchanged.

## 53. Phase C1 Authorized HTTP Music and Audio Control

### 53.1 Media capabilities and endpoint

Transition C issues a fresh cryptographically random bearer capability to each
member in the immutable preparation-target snapshot. The in-memory server-side
record binds the opaque value to the game UUID, preparation UUID, stable track
ID, private browser token, and exact authoritative connection ID. It expires
after `WST_MEDIA_CAPABILITY_LIFETIME_SECONDS` (120 seconds by default). The
public participant UUID is never accepted as media authority.

The gameplay browser receives `GET /media/{opaque_capability}`. The URL contains no
track ID, filename, catalog path, artist, or title. Each request checks expiry
and verifies that the bound connection is still current, then resolves the
stored track ID through SQLite. Unknown, expired, revoked, stale-connection, or
missing-catalog capabilities return a generic 404 response.

Capabilities are explicitly invalidated on FAILED, unsuccessful preparation,
preparation cancellation, playback termination, round void, connection loss or
replacement, End/Cancel/Close Game, controller failure, and shutdown. At
transition E, only READY playback clients retain their capabilities; their
records are promoted to the actual round and remain available long enough for
ordinary browser range/preload behavior, subject to the fixed expiry. A later
round always receives independent random capabilities. Cleanup therefore does
not depend on a polling task; expiry is additionally enforced on lookup.

Authorization is fixed when an HTTP request begins. Revocation prevents new
requests, but an already-authorized response whose file transfer is in progress
is allowed to finish. This avoids corrupting a browser preload mid-response and
is not intended as DRM.

### 53.2 Filesystem and HTTP behavior

Media resolution is lazy, so application startup does not require the music
root or any real MP3 to be present. The catalog path must be a nonempty UTF-8
native relative file path and contain no NUL. Native anchors, absolute paths under POSIX or Windows rules,
and `..` components under either set of rules are rejected. A drive-like
prefix in a legitimate Linux filename (such as `C: Song.mp3`) is allowed.
At delivery, the resolved path must remain beneath the configured music root
and identify an existing, readable regular file. Rejections do not expose
filesystem or catalog details in the response.

Playlist preparation checks relative path syntax lexically. The candidate
scan checks physical containment, regular-file status and readability at
Start Game, on subsequent round transitions and again at Play Song. A
readable in-root symlink is allowed. A missing file or an escaping path
is unavailable. Committed skips retain the original position with reason
`media_unavailable`. The HTTP route independently checks the path for
each authorized request.

Successful responses use `audio/mpeg`, `Accept-Ranges: bytes`, exact
`Content-Length`, and standard `Content-Range` behavior. Single and multipart
byte ranges are streamed by Starlette's asynchronous file response rather than
loading the MP3 into memory. Malformed ranges return 400; unsatisfiable ranges
return 416 with `Content-Range: bytes */{size}`. Protected success and error
responses use `Cache-Control: private, no-store, max-age=0`, `Pragma: no-cache`,
and `X-Content-Type-Options: nosniff`. If the catalog lookup fails with a
database operational error after authorization, the route logs the failure
and returns a generic protected 503. There is no generic static music route,
redirect, or identifying content-disposition filename.

### 53.3 WebSocket audio-control contracts

All controls are protocol version 1 unsolicited records with
`request_id: null`. Internal browser tokens and connection IDs are routing facts
and never appear in JSON.

`prepare_audio` is sent once to each transition-C target:

```json
{
  "version": 1,
  "request_id": null,
  "type": "prepare_audio",
  "payload": {
    "game_session_id": "uuid",
    "preparation_id": "uuid",
    "media_url": "/media/opaque-random-value",
    "effective_playback_offset_seconds": "30",
    "playback_duration_seconds": 30,
    "preparation_timeout_seconds": 5.0
  }
}
```

`play_audio` is sent at committed transition E only to READY members in the
immutable `playback_clients` snapshot:

```json
{
  "version": 1,
  "request_id": null,
  "type": "play_audio",
  "payload": {
    "game_session_id": "uuid",
    "preparation_id": "uuid",
    "round_id": "uuid",
    "effective_playback_offset_seconds": "30",
    "playback_duration_seconds": 30,
    "authoritative_playback_started_at": "UTC ISO-8601 timestamp"
  }
}
```

`stop_audio` identifies the preparation and optional actual round and carries
one stable reason: `accepted_buzz`, `playback_timeout`, `round_void`,
`playback_client_loss`, `songmaster_loss`, `preparation_failed`,
`game_termination`, or `connection_replaced`. It contains no answer data.

### 53.4 Ordering, readiness, and timing

Audio controls use a distinct FIFO lane in the existing per-socket sender. The
lane is bounded at 32 pending controls, is never state-coalesced, and is drained
by the same nonblocking sender task and five-second send deadline used by Phase
B. Prepare therefore precedes Play, and a queued Stop cannot be overtaken by an
older Play for the same socket. Overflow or send timeout closes the slow socket;
normal authoritative disconnect processing then applies playback-client voiding
or Songmaster recovery. The GameController still owns the only authoritative
game-event FIFO and never awaits network I/O.

The existing connection-authenticated `audio_preparation_ready` and
`audio_preparation_failed` operations are unchanged. An HTTP 200/206 does not
mark a browser READY; only the browser can report that its complete audio path
is usable for immediate playback. Old preparation UUIDs and stale sockets remain
ordinary authoritative rejections. Zero READY targets follow the existing
failure/acknowledgement path.

Transition E starts the authoritative monotonic interval before Play delivery.
The UTC start in `play_audio` is diagnostic/advisory for the C2 browser. For this
initial LAN contract the browser starts promptly when Play arrives; network and
browser scheduling latency means devices are not guaranteed sample-accurate or
simultaneous. Buzz validity, timeout, and scoring continue to use only trusted
server monotonic timing and never client playback reports.

### 53.5 Secrecy boundary and C2

Prepare, Play, and Stop never serialize artist, title, filename, relative path,
raw track ID, or future deck contents. Opaque authorization prevents catalog
enumeration and stale-round access, but an authorized browser receives the MP3
bytes. It can inspect embedded ID3 metadata or infer the answer from the audio;
opaque URLs do not provide cryptographic secrecy or DRM. Metadata stripping,
transcoding, watermarking, and adversarial redistribution controls remain out
of scope for this trusted-LAN V1.

## 54. Phase C2 Browser Audio and Diagnostic Harness

### 54.1 Browser modules and ownership

Phase C2 adds three small vanilla-JavaScript modules under the FastAPI-served
`/static` path:

- `audio-player.js` owns one reusable `HTMLAudioElement` and its local lifecycle
  (`idle`, `preparing`, `ready`, `playing`, `stopped`, and `failed`);
- `audio-protocol.js` routes unsolicited Prepare/Play/Stop controls and creates
  the existing preparation READY/FAILED commands; and
- `socket-client.js` owns protocol envelopes, request-ID correlation, retained
  browser identity, conservative reconnect, and unsolicited-message routing.

The audio player owns no authoritative game state, scoring, or transition
decision. The socket helper treats server connection IDs as informational and
never creates one. The diagnostic UI in `audio-test.js` only renders projections
and invokes the existing public operations.

### 54.2 Autoplay initialization, preference, capability, and READY

`Enable audio on this device` calls the media initialization method directly
from its click handler. The method plays a brief, low-volume audible confirmation
tone generated in memory. Capability is set locally only after the media element
provides playback evidence; a resolved arbitrary Promise or a silent workaround
is not treated as proof. Failure leaves capability false and shows a local safe
error. The tone is not a game track and does not start a round.

After that output check, the diagnostic sends the existing
`set_audio_preference(true)` and then `set_audio_capability(true)` commands.
These remain different facts:

- preference says that the member wants this device selected as an audio target;
- capability says that this authoritative connection has established a usable
  browser output path; and
- READY says that one particular preparation identity has additionally loaded,
  sought, and become promptly playable.

Capability and local media are reset on every socket loss, explicit disconnect,
connection replacement, or session reset. Reconnect retains the server-side
preference but requires another explicit audio-enable gesture before a later
round. Disabling is exposed only in `LOBBY` and `ROUND_COMPLETE`, where the
existing preference operation is legal.

### 54.3 Prepare, Play, Stop, and cleanup

Prepare validates the game/preparation UUIDs, numeric settings, and the opaque
same-origin `/media/...` URL. It assigns the URL directly to the reusable media
element with `preload=auto`, allowing the browser to use C1 byte ranges without
copying the MP3 into a JavaScript buffer. It waits for metadata, seeks to the
authoritative effective offset, waits for `seeked` when necessary, and requires
`canplay`/future-data evidence. It never calls `play()` during preparation.
Only then does the protocol router send `audio_preparation_ready`; load, seek,
media, or local deadline failure sends `audio_preparation_failed` with only the
preparation UUID.

Every preparation has a generation and exact game/preparation identity. A new
preparation, Stop, disconnect, or reset removes listeners, cancels timers,
halts loading, clears the source, and prevents late events from reporting READY.
The local deadline uses the supplied timeout and cannot extend the server's
authoritative five-second collection deadline; a response that nevertheless
arrives too late remains subject to normal server rejection.

Play is accepted only for the currently READY game/preparation identity. It
reasserts the effective offset, invokes the real media-element `play()` method,
and enters local `playing` only after that Promise succeeds. The supplied UTC
start is advisory and is not used for clock synchronization, future scheduling,
or scoring. The browser starts promptly on receipt; the server monotonic interval
remains authoritative.

Stop checks the game, preparation, and optional round identities. Matching Stop
increments the generation before pausing and releasing the source, so a pending
Play Promise cannot restart output. Duplicate Stop is harmless, while an old
Stop cannot affect a newer preparation/round. Socket loss and page navigation
perform the same immediate local halt. No interrupted round is resumed after
reconnect.

After successful Play, a local failsafe pauses and releases media after the
supplied duration if the authoritative Stop is delayed or lost. Natural media
completion stops locally and is reported as an issue rather than proof that the
whole interval played. A post-READY media error or rejected Play Promise becomes
a local failure. Protocol version 1 has no genuine post-READY playback-failure
operation, so C2 documents and displays that condition instead of misusing
preparation FAILED or inventing a game transition.

### 54.4 WebSocket lifecycle and storage

Production stores a server-issued browser token and a last-used display name
in `localStorage`. After an explicit Connect it waits for
`transport_connected`, submits the token for recognition, and uses
`resume_player` to resolve current membership. Production reconnect does not
depend on a stored game UUID. The diagnostic page may keep a game UUID for its
game-scoped reconnect. Create, Join, and other commands use unique request IDs
and resolve only their matching result. State, events, and audio controls use
separate unsolicited routes.

Unexpected closure immediately resets audio. Automatic reconnect is bounded to
four exponential-backoff attempts (0.5, 1, 2, and 4 seconds) and stops on page
unload, explicit disconnect, or the private connection-replaced close code.
Successful reconnect does not restore old playback or capability.

Diagnostic logging records only operation/message type, safe state/revision,
and public event category. It never prints the browser token, media URL, raw
catalog path, filename, or pre-reveal answer. DOM display uses `textContent` and
the answer is shown only when it is present in an authoritative revealed
projection.

### 54.5 Diagnostic page and playlist discovery

`GET /audio-test` serves the developer harness from the existing FastAPI
process. It provides Connect/Disconnect, identity restore, Create/Join, current
state and Songmaster display, separate preference/capability display, the local
audio lifecycle, playlist selection, Start Game, Play Song, preparation-failure
acknowledgement, Buzz, Reveal, basic score acceptance, End Game, Discard Game,
Close Game, and a bounded safe event log. It is deliberately not the phone game
interface.

`GET /api/playlists` serves safe playlist discovery metadata for both the
diagnostic harness and the production game. It reports the playlist ID,
display name, and unique resolved stored count for healthy roots. The
diagnostic page displays any unavailable playlists separately. The selected
playlist display uses the authoritative game snapshot. Playlist selection uses
`select_playlist`, Start Game locks the prepared deck, and audio arrives
through C1 capabilities.

### 54.6 Manual real-media test

Use a disposable database populated with synthetic MP3s using the
[local setup instructions](README.md#run-locally), or use an isolated copy of
a populated catalog and its matching read-only music root. Start the server
with those explicit paths. Startup requires an initialized, supported database.
Loading the Audio Test page itself does not scan the music root or
write to the database. Gameplay can persist data, including the remembered
playlist on Start Game and history when a game is archived.

```bash
WST_DATABASE_PATH=/absolute/path/to/disposable/wst.sqlite3 \
WST_MUSIC_ROOT=/absolute/path/to/music \
uv run --locked python -m who_sings_that.web
```

Then:

1. Open `http://127.0.0.1:8000/audio-test` in Firefox (or use the configured LAN
   host from the intended playback device).
2. Press **Connect to Game**. The page establishes a new opaque browser
   identity or restores the retained one. The token stays hidden.
3. Enter a display name and press **Create Game**. On another browser, connect,
   enter a display name, and use **Join Game** when discovery reports the active
   game as joinable; no game UUID entry is required.
4. Select one of the names under **Development playlists**. Do not paste or
   hardcode a playlist ID.
5. Press **Start Game**. Music output may still be off on every device.
6. On any connected player device, press **Enable Local Audio** and
   confirm that the tone is audible and both preference and connection
   capability become `true`. As Songmaster, press **Play Song**.
   Observe `preparing` and `ready`; transition E then supplies Play and the
   authorized MP3 should begin at the projected effective offset.
7. Press **Buzz** while eligible to exercise authoritative Stop immediately, or
   let the configured interval expire to observe server Stop/local failsafe.
   Reveal and the basic score buttons can complete the round if desired.

### 54.7 Browser compatibility

The implementation uses ES modules, `HTMLAudioElement`, and ordinary media
events. Readiness and buffering vary by browser and network. LAN playback
has no sample-accurate shared start. The speaker check verifies the current
output path. Every mystery track still has to prepare independently, and
backgrounding a tab or changing the device route can affect playback.

## 55. Phase D2.1 Production Connection UI and Notification Foundation

### 55.1 Production route and visual foundation

`GET /` serves the phone-first production interface with royal-blue surfaces,
bright gold actions, large touch targets, and safe-area padding. The layout
supports a 360×640 viewport. The shared design tokens live in
`production.css`; semantic status colors are green for connected/ready,
yellow for warning, and red for error. `GET /audio-test` serves the developer
harness with the same mystery-song audio protocol.

Production uses projected state to render entry, lobby, gameplay, and final
results. Dynamic participant names and song details are assigned with
`textContent`.

### 55.2 Connection, discovery, and membership

Every newly opened page shows **Connect to the Game Server**, including after
a reload. The player explicitly clicks **Connect to Game**. An unexpected
socket loss after connecting still uses the bounded automatic reconnect path.

A recognized browser goes directly to **Create Game** if there is no active
game, or resumes its current membership if already in the game. A browser
that previously entered a game can automatically join a different active
game as a new contestant if its current name is free. A retained finished
game accepts only its existing members. If the current name is reserved by
someone else in a later game, the ordinary name-entry screen opens with the
remembered name prefilled. After confirming an available name, the player
can use **Join Game**.

An unrecognized browser must confirm its display name. The field is editable
and prefilled with the last-used local name when available. Once confirmed,
the player sees **Create Game** or **Join Game** according to server discovery.
A browser that has only confirmed its name still needs the first **Join Game**
click if its connection drops before joining. Explicit Join opens the current
lobby or round state. Pending actions disable duplicate submissions. Server
rejections remain visible on the entry screen.

The lobby and between-song Controls expose **Change Player**. The new name is
validated against current game reservations. **Cancel — Return to Game** keeps
the current member. Projections remain authoritative for phase, participant
names, scores, and capabilities.

When releasing changes to production JS or CSS, bump the shared UI query
version on the HTML entry points and every JS import and re-export in the
production module graph. Relative imports do not inherit the importing
module's query string. WAV URLs use the separate `SOUND_ASSET_VERSION`.

### 55.3 Interface notification audio

`notification-sounds.js` owns interface notifications independently of
`BrowserAudioPlayer`. It creates a separate `AudioContext`, never receives the
mystery-song `HTMLAudioElement`, and has one centralized logical mapping:

```text
connected   -> /static/sounds/connected.wav
gameCreated -> /static/sounds/game-created.wav
welcome     -> /static/sounds/welcome.wav
audioReady  -> /static/sounds/audio-ready.wav
```

The files are ordinary packaged mono PCM WAV assets. They may be replaced in
place with other WAV recordings, including spoken announcements; distribution
does not rely on symlinks. `sound-assets.js` appends the shared, stable
`SOUND_ASSET_VERSION` query value to every WAV request, including the dedicated
music-output check. Whenever any packaged WAV content is replaced, increment
that version so browsers request the new assets; do not change it between asset
replacements. `audioReady` is packaged but deliberately unused until the
separate D3b music-output enablement workflow.

The production HTML similarly appends a stable UI revision to its stylesheet
and entry-module URLs, and the entry module applies the same revision to the
production UI module. Increment that UI revision whenever those production
assets change so a previously cached stylesheet cannot be paired with newer
roster markup. This UI revision is independent from `SOUND_ASSET_VERSION` and
does not invalidate the four WAV files.

Interface sounds default on and have their own local-storage preference and
checkbox in Player Controls. Every explicit Connect, Create, or Join handler
calls the sound manager's initialization method before starting asynchronous
WebSocket work.
That method creates/resumes its `AudioContext` synchronously in the user-gesture
stack. The corresponding file is decoded and played only after the correlated
authoritative command succeeds. Rejected commands, discovery broadcasts,
player broadcasts, remembered restoration, and routine automatic reconnects do
not play these local-success sounds.

Blocked autoplay, missing files, decode errors, and output failures are caught
inside the notification subsystem and cannot reject or roll back connection or
membership work. The page shows a small **Try sound again** action which resumes
audio in a fresh gesture and retries only the last requested notification.

## 56. Phase D3c Prepared Deck and Eligibility Contract

`set_game_settings` is a current-connection client request on the controller's
existing serialized FIFO. Its payload is:

```json
{
  "playback_offset_seconds": 30,
  "playback_duration_seconds": 30,
  "speed_bonus_plateau_percent": 10
}
```

All three configured values are supplied together. Offset and duration are
strict JSON integers; booleans, strings, fractional values, and undeclared
fields are malformed. Offset must be non-negative, duration must be positive,
and plateau must be a finite JSON number from 0 through 100 inclusive. Whole
seconds must fit in the finite double range used by browser projections and
playback clocks. The production editor also requires integers within
JavaScript's safe integer range. The server validates remembered and factory
playback preferences using the same domain rules. Offset never
determines duration eligibility and transition C retains the adaptive effective
offset calculation.

Only the current connected Songmaster may apply settings, and only in `LOBBY`
or `ROUND_COMPLETE` while Songmaster recovery is not active. The operation is
listed in that recipient's `available_songmaster_operations` only in those
states. A successful mutation broadcasts the normal authoritative projection;
the public `settings` object remains the configured per-game values. A round
that has reached transition C retains its immutable configured/effective
snapshot and cannot be changed. Offset remains configured until transition C,
when the effective value is `min(O, L - D)`, and plateau remains a percentage
whose scoring fraction is obtained by dividing by 100. Deck construction and
ordering are never changed by this operation.

Every settings proposal is assessed against the unconsumed deck. When confirmation
is required, the result has `applied: false` and `confirmations_required` lists
`long_offset`, `majority_ineligible`, or both. Cancel leaves the current values
in place. Explicit confirmation resubmits the same three values and the
acknowledged codes in `confirmed_warnings`. The server revalidates authority,
state, values, and eligibility before committing. An accepted Save returns
`applied: true`. If one or more songs are ineligible, the result also carries
the safe informational warning object:

```json
{
  "code": "duration_ineligible",
  "remaining_song_count": 43,
  "ineligible_song_count": 27,
  "eligible_song_count": 16
}
```

The warning is returned only to the Songmaster who performed the operation and
contains no track IDs, metadata, paths, or ordering. It has no token and creates
no pending server state. Dismissing it performs no command. The assessment is
read-only and does not advance the pointer or add skip records. Previously
consumed or skipped entries are never revived.

Playlist selection follows the same assessment after it atomically prepares a
new deck. Persistent resolution and deduplication, stored catalog validation,
shuffle, and eligibility assessment all finish before the prior selection is
replaced. A construction failure therefore leaves the prior selection and deck
unchanged. Start Game uses this exact deck without rebuilding or shuffling it.
It requires a duration-eligible track whose media is still available.

## 57. Phase D3b Production Lobby and Game Setup

Phase D3b extends `GET /` into the complete production lobby and no-round setup
surface. It remains a phone-first projection client: participant names, roles,
connection states, selected playlists, game settings, recipient audio facts,
and allowed Songmaster operations come from the authoritative projection. The
page does not render browser tokens, connection IDs, the game UUID, protected
media URLs, deck entries, future answers, or unrevealed song metadata.

Controls loads current `GET /api/playlists` metadata whenever the Songmaster
opens it with playlist selection available. The single-selection control shows
current catalog counts and the prepared selection has its own summary.
**Prepare Selected Playlist Again** explicitly replaces the prepared deck from
the same persistent root when it is still available. Projected selection and
`selected_playlists` metadata provide the name and song count to every player
both before and after Start Game. Duplicate local submissions are suppressed,
and command rejections remain visible without optimistic selection mutation.

The controller remembers the last successfully selected playlist for this
server run. A new lobby resolves it with the normal playlist selection and
deck preparation logic and shows it as a real selection if at least one
catalog track meets the configured duration. The playlist snapshot counts
stored membership. The lobby displays the projected count of prepared entries
eligible for the configured duration. Start Game can lock that deck without
reselecting the playlist. A missing playlist or one with no eligible catalog tracks at
the configured duration clears the remembered choice when a new lobby is
created. Songmaster transfers leave the current selection, locked deck, and
cursor unchanged.

SQLite migration `0005_unstarted_game_history` remains in use for completed
games ended before Start Game. Revision `0006_remembered_playlist` remains in
the Alembic chain and its column remains in upgraded databases for compatibility.
The application no longer reads or writes that column. The catalog, playlists,
remembered playback settings, and completed history still persist.

All participants see the current configured playback offset, duration, and
speed-bonus plateau. Only a Songmaster whose projection includes
`set_game_settings` sees the expandable **Playback Settings** editor under
Songmaster Controls. Its three numeric editors fit side by side at phone
width in the order **Offset (s)**, **Duration (s)**, **Plateau (%)**. **Cancel**
sits to the left of **Save Settings**, with a full-width **Restore Factory
Defaults** below. Restore reads the factory values from the server and fills
the editors. Only an accepted Save applies the settings and remembers them
for future games. Cancel collapses the editor and discards drafts, as does
leaving Controls. A post-save eligibility notice reports remaining and
ineligible counts and has one **Understood** dismissal.

**Play Music on This Device** defaults off for a new or replacement player.
The server stores the selection in memory independently of the browser-local
**Interface Sounds** setting (default on). Every new connection begins without
server-side audio capability. Checking
the option or using
**Test Speaker** on an enabled device plays the
packaged, full-length `audio-ready.wav` from a dedicated local media element
that is never used for server-controlled mystery audio. Browser playback
evidence alone does not enable capability. Only **I heard it** marks the local
mystery player capable and sends preference then capability; the check WAV is
allowed to finish. **Play Again**, cancellation, playback failure, and
connection reset remain recoverable. Canceling initial confirmation or
unchecking music clears preference first so the device is ineligible. A retest
on a ready device leaves existing eligibility intact. Interface Sounds uses a
separate checkbox and preference.

Joining or creating a game applies the current player's server-run audio
choice to the new membership. An already confirmed page can reassert its
local capability for a new membership after clearing old round media.
Reload keeps the server-run choice and shows **Check Needed** until the page
confirms output with **Test Speaker**. Browser autoplay rules and per-track
preparation still apply.
Songmaster assignment, manual transfer, and disconnect recovery leave audio
preferences and target selection independent of the role. Target selection
still requires a connected, enabled, capable membership.

The four packaged notification WAV files use countable tones:

```text
connected.wav    1 beep
game-created.wav 2 beeps
welcome.wav      3 beeps
audio-ready.wav  4 beeps
```

Each beep is approximately 200 milliseconds of a comfortable midrange tone,
with gentle attack/release, and adjacent beeps are separated by approximately
150 milliseconds of silence. The files ship with v0.1.0.

Songmaster-only lobby actions include Start Game, confirmed Discard Game, and
confirmed transfer to a connected participant through that participant's
public game-local ID. The setup view uses projected allowed operations and
still relies on server rejection as final authority. Lobby readiness follows
the prepared playlist's eligibility and the authorized Start Game operation.
Audio readiness indicators describe output availability for playback.

Start Game enters `ROUND_COMPLETE` with **Ready for First Song** and the shared
scoreboard. Any connected player can use **Controls** to enable and confirm music output
there. The Songmaster can then use **Play Song** with their own output off.

The **Discard This Game?** confirmation explains that the current game and
its player scores will be discarded and that saved playlists will be kept.
**Cancel** is gold-filled, sits on the left, and receives initial focus.
**Discard Game** sits on the right. Tab and Shift+Tab
cycle through the two actions. Enter and Space activate the focused button.
Escape dismisses the confirmation without sending a command. Dismissing
the sheet returns focus to the Discard Game button when it is available.

**Disconnect…** opens **Disconnect from Game?** for either role. Both versions
explain that the current device will disconnect and the player name and points
are retained. The contestant copy says reconnecting resumes participation.
The Songmaster copy explains that the game may assign another connected player
as Songmaster and that reconnecting may resume as a contestant. The dialog
uses the current authoritative role. **Cancel** (left), Escape, and backdrop
dismissal preserve the connection. **Disconnect** (right) closes the existing
connection once, using the ordinary server-side disconnect and reconnect
lifecycle. A failed close is shown as an error.

Ordinary enabled production actions use gold fill and dark royal-blue text.
Disabled buttons keep their muted styling. The discard confirmation uses a
royal-blue fill with a gold border and lettering for its destructive action.
The passive music-output pill uses a warning triangle for **Check Needed**
and a circle with a check mark for **Ready**.

Informational and successful action notifications remain visible for ten
seconds and then dismiss automatically. Error notifications remain persistent
until the user takes another action. While either kind is visible, the page
retains enough bottom scroll clearance that the fixed notification does not
cover the final content or control.

### 57.1 Start Game and Play Song acceptance

With a valid prepared playlist, an eligible next song, and the Songmaster
issuing each command in its legal state:

| Songmaster output | Contestant output | Start Game | Play Song |
|---|---|---|---|
| Disabled | Disabled | Allowed | Rejected |
| Enabled and confirmed | Disabled | Allowed | Prepares Songmaster output |
| Disabled | Enabled and confirmed | Allowed | Prepares contestant output |
| Enabled and confirmed | Enabled and confirmed | Allowed | Prepares both outputs |

A contestant who disconnects before Play Song is excluded from target selection.
If that contestant was the only target, the request leaves the game in
`ROUND_COMPLETE` with the deck and skip records intact and creates no
preparation. The Songmaster can dismiss the output error and retry after any
connected device confirms output. Only READY targets play when preparation
succeeds.

## 58. Phase D4d Production Reveal and Scoring

In `AWAITING_REVEAL`, every player sees the winner and authoritative buzz time
or a message that nobody buzzed before time expired. The mystery answer
remains concealed and buzzing is disabled. The current connected Songmaster
can press **Reveal Answer**. The controller checks the authenticated current
connection, Songmaster role, game, actual round, and phase.

Reveal after a buzz publishes the artist and title and enters `SCORING`.
The existing engine applies the round's snapshotted duration and plateau to
the server-recorded buzz time. The shared scoreboard shows committed totals in white. After a choice is
selected, the winner's row shows a separate gold provisional award below the
committed total, including `+0 provisional` for a zero-point decision.
Acceptance updates the committed total and clears the annotation. The Songmaster can change the
selection or score their own winning buzz under the same rules as any player.

Accept Score records the award and completes and consumes the buzzed entry
once. Reveal after a timeout completes and consumes the entry directly with
zero points. The room shows the completed song at its original deck position
with its outcome and the committed scoreboard. Candidate scanning follows
normal `ROUND_COMPLETE` entry rules. The next playback or exhausted-deck
finalization requires an explicit Songmaster action. Audio preparation
failures become skips when the Songmaster acknowledges them under transition D.

Snapshots reconstruct the pending or completed display for reconnecting
contestants. Songmaster controls reflect current recipient permissions.
Songmaster interruption during an unresolved round still follows Section 37
and can void that round, including discarding any provisional award.

Every player can open **Scoring Guide** from the information button beside
**Players and Scores**. In the connected room before a game exists, the entry
screen opens the same guide using valid persisted scoring rules and example
playback timing of 30 seconds and a 10% plateau. The read-only dialog lists
the four base awards and graphs the configured multiplier over the projected
timing. At 100% plateau, the multiplier stays at its maximum for the entire
interval. For 37 seconds and a 10% plateau, the guide displays 3.70s of plateau
and 33.30s of ramp. Close, Escape, and tapping outside dismiss the guide and
return focus to its opener while that control is visible.

The live graph accompanies **Buzz In!** for eligible players during
`PLAYING`. It uses the snapshotted round timing and the server's elapsed
sample at WebSocket delivery. The browser advances the marker, multiplier,
and time remaining with its local monotonic clock. The Artist, Title, and Both
point previews use server-derived cutoffs from the authoritative Decimal
calculation. The displayed timing is advisory. The server's buzz receipt
timestamp governs eligibility and the eventual award.

## 59. Phase D4e Game Completion and Final Standings

**Finish Game** completes an exhausted deck with reason `deck_exhausted`.
**End Game** is the confirmed voluntary completion with reason
`songmaster_ended_game`. Both freeze the committed scores and archive the
completed game. **Close Game** returns the connected room to `NO_GAME` after
the archive is durable. The running server retains browser identity
associations, Song Audio choices, and the last selected playlist. Installation
playback settings remain durable. **Discard Game** abandons the game without
completion, history, or celebration.

**Game Over** shows complete standings ordered by committed total, including
disconnected participants. Ties share competition ranks (for example 1, 1, 3).
Positive-score first-place players appear above the standings. A solo winner
has a large gold trophy panel. Two tied winners have adjacent panels. Three
or more share a compact panel with a trophy per name. All-zero results show
standings alone.

On the live authoritative transition to a game with positive-score winners,
connected browsers render the results and display lightweight confetti for
roughly six seconds with 70 particles. The animation is the same with either reduced-motion
setting. Each winning membership's browser independently attempts the cheer
when Interface Sounds is enabled, regardless of music output. Audio playback
failure leaves results and game progression available. Reload, reconnect,
repeated projections, and all-zero finishes do not replay the celebration.

The original `winner-cheer.wav` was a 2.8-second synthetic crowd clip created
for this project from generated noise, layered pitched crowd calls, and
irregular clap transients. No source recordings or samples were used. The
original clip was cleared for redistribution with the application. The owner
replaced it in `c0c7c7a`; see Decision 125 for the current asset. Production HTML uses
`Cache-Control: no-store`. See Section 55.2 for static asset versioning.

## 60. Administrative Playlist Design

This section records the playlist administration design and delivered v0.2.0
behavior, including the `enabled` field, related display and filtering, and
their acceptance history. Section 61 defines the planned removal of manual
track disabling, while retaining the accepted playlist and preview workflows.

The Python database API supports immediate reads, recursive resolution, draft
inspection, and atomic composite editing with cycle prevention and optimistic
concurrency. Gameplay discovery and selection use the shared resolution
machinery. The administrative HTTP API exposes these playlist operations,
deletion-impact preview, conditional deletion, and stored catalog retrieval.
Increment 6A implements the playlist listing, empty-playlist creation, and
deletion confirmation in the administrative browser interface. Increment 6B
implements the composition editor and membership history. Increment 6C adds
Source Songs filtering, selection, sorting, and grouped additions. Increment 6D
adds hierarchical Source Playlists browsing, live playlist inclusion, and
recursive direct-song copying. Increment 6E adds advanced Destination
direct-song controls. Increment 6F verifies integrated editor workflows.
Increment 7 implements the shared resolved-song viewer described in
Section 60.16.
Existing gameplay contracts, including Sections 16–20, 23, 42, and 48,
continue to apply.

### 60.1 Composite membership and persistence

A playlist contains an unordered set of direct catalog track references and
live references to other playlists. Multiple parents may include the same child.
The database editing API enforces acyclic inclusions. Resolved membership is the
union of direct and inherited tracks, deduplicated by stable track ID. A track
may intentionally be both direct and inherited. Constituent edits affect every
containing playlist on subsequent resolution. Inherited-track exclusions are
outside scope.

Empty playlists are valid and cannot supply a playable deck. Preserve
existing name normalization and validation, case-insensitive uniqueness,
display capitalization, the 32-character limit, and optional descriptions.

Revision `0008_playlist_inclusions` adds `playlist_inclusions` with parent and
child playlist UUIDs as a composite primary key, cascading foreign keys to
playlists, an index on the child ID, and a check against self-reference.
Playlist deletion removes incident associations and preserves neighboring
playlists. Upgrade creates an empty inclusion table and preserves the catalog,
playlist identities and metadata, direct memberships, playback preferences,
scoring configuration, and completed history. Downgrading to revision 0007
removes all playlist inclusion relationships.

`get_playlist_tracks()` returns direct tracks by track ID.
`get_playlist_children()` and `get_playlist_parents()` return immediate playlist
summaries ordered by normalized name key and then playlist ID. Their
`song_count` counts direct tracks. All three return detached tuples, return an
empty tuple for an existing playlist with no matches, and raise
`PlaylistNotFoundError` for an unknown ID. Low-level database writes can
still introduce indirect cycles.

### 60.2 Shared resolution and count semantics

`resolve_playlist()` returns a detached `ResolvedPlaylist` containing the
root summary, direct track IDs, immediate child summaries, and unique resolved
catalog tracks and IDs. Track IDs and provenance are ordered by stable track ID.
Child summaries retain normalized-name order with playlist ID as a tiebreaker.
Each `TrackMembershipProvenance` has an independent direct-membership flag and
a tuple of contributing immediate child IDs in ID order. A child contributes
even when the track is also direct or reachable through another child.

`resolve_playlist_draft()` overlays the full proposed direct track and child
sets on the stored graph. An existing draft carries the saved root metadata and
the proposed direct track count. A new draft has no root summary or persistent
identity. Both operations return the same membership and provenance fields.
Drafts validate referenced IDs and raise `PlaylistCycleError` if a proposed
path returns to the edited root. Inspection performs no writes.

Resolution finds the reachable graph and traverses it iteratively without a
nesting-depth cap. Request-local traversal distinguishes shared descendants
from active paths. A stored cycle or dangling membership raises
`PlaylistGraphIntegrityError` for affected roots. Unrelated healthy playlists
remain usable. Membership, counts, and provenance are derived on demand.

Each resolution uses an explicit SQLite `BEGIN` before its first read. The
driver's legacy transaction control does not open a database transaction on
`SELECT` even when SQLAlchemy tracks a logical transaction. The read snapshot
covers root metadata, membership edges, child summaries, and catalog records.
The transaction closes before the caller receives the detached result.

Keep these counts distinct:

| Count | Meaning |
| --- | --- |
| Direct tracks | Catalog tracks explicitly included by the playlist |
| Direct playlists | Immediate child playlist references |
| Unique resolved tracks | Stored catalog membership after recursive union by stable track ID |
| Catalog-eligible deck entries | Unique stored tracks passing health, path syntax and duration validation |
| Duration-eligible deck entries | Prepared entries meeting the configured playback duration |

The composite result exposes `direct_track_count`, `direct_child_playlist_count`,
and `resolved_track_count`. The root and child summaries' existing `song_count`
field continues to count direct tracks.

The discovery API's `song_count` represents the unique resolved stored count.
`list_resolved_playlist_summaries()` traverses shared descendants with
request-local memoization and obtains all summaries in one read snapshot.
The legacy `list_playlists()` summary keeps its direct-track count. Resolved
stored membership includes catalog-ineligible tracks and requires
no filesystem inspection or media validation.

### 60.3 Gameplay integration

The Songmaster selects exactly one root playlist. `resolve_playlist()` reads
the root ID, name, and original creation timestamp with the unique resolved
stored membership in one SQLite read snapshot. The transaction closes before
filtering and shuffling.

**WST-P02 requires zero physical music-library access during playlist
preparation.** This applies to direct and composite selection, replacement,
explicit same-root preparation and remembered selection during Create Game.
No root probes, file opens, path resolution, attribute or permission checks,
symlink inspection, directory enumeration, traversal or media inspection
are permitted. Relative path syntax is checked lexically.

Each unique track must have complete metadata, valid stored media status,
artist, title, file size and a positive finite recording duration. The deck
captures its ID, artist, title and stored duration. A shorter recording
remains in the deck for settings reassessment. The prepared count reflects
catalog and playback-duration eligibility. It makes no promise about current
accessibility. Even an entirely unavailable library can produce a lobby deck.

The common candidate scan checks accessibility for the first and subsequent
songs. If no candidate is available at Start Game, the lobby deck stays
intact. During play, committed skips advance the pointer and exhaustion
still requires explicit completion. Play Song rechecks the candidate before
binding browser preparation in `AUDIO_PREPARING`. A readable corrupt file
can reach browser failure handling. Changed files can leave stale duration
and offset calculations until maintenance updates the catalog and the deck
is prepared again. Neither selection nor the scan remeasures duration.

Successful selection prepares an immutable deck and captures its playlist
snapshot, including the stored membership count at selection. Later edits
or deletions leave both untouched. Start Game locks the exact prepared deck
without rebuilding or reshuffling. Subsequent selections and resolution of
the remembered playlist read current committed membership. Completed-game
history remains independent of mutable playlists. A corrupt selection returns
`playlist_integrity_error`, leaves the authoritative state and prepared deck
intact, and allows the controller to process subsequent commands. An unusable
remembered root, including a corrupt one, clears the remembered choice.

Discovery keeps healthy entries in `playlists`, ordered by normalized name
and then ID, including healthy entries with zero members. If a stored cycle or
dangling reference affects any root, discovery adds `unavailable_playlists`
in the same sort order. Each unavailable entry contains its playlist ID, name,
and the reason code `playlist_integrity_error`. Unavailable entries have no
count. Public discovery and errors expose only playlist-level data. Gameplay
projections retain the existing pre-reveal secrecy rules.

Opening applicable Songmaster Controls fetches fresh discovery data. A response
from an earlier opening or authority context is ignored. On request failure,
Controls shows the error and reopening retries the request. Discovery refresh
leaves the prepared selection and deck intact even if the root was renamed or
deleted. A new deck requires an explicit selection. Discovery uses neither
polling nor administrative push notifications.

### 60.4 Playlist management and editor

Increment 6A established playlist management and conditional deletion.
Increment 6B moved creation into the two-panel editor and added editing and
Save As. Sections 60.11–60.15 document the delivered editor and acceptance.

The desktop editor places Source on the left and Destination on the right.
Each Source mode preserves its browsing position and applicable filters
when switching modes. Playlist operations
change references and metadata only. They never copy or delete physical
music files.

#### Source Songs view

Section 60.12 documents the implemented Source Songs filters, sorting,
selection, and addition controls. Increment 8 scopes colored membership
indicators to the resolved-song viewer (Section 60.17).

#### Source Playlists view

Section 60.13 documents the implemented saved playlist browser, including
mixed selection, live playlist references, and recursive direct-song copying.
Ordinary addition and removal can replace a live reference with its current
songs using separate membership operations.

#### Destination panel and saving

Destination shows directly included playlists and songs in separate areas.
Section 60.14 describes the implemented direct-song filters, sorting,
selection, and removal actions. The composition summary shows direct songs,
included playlists, and unique resolved songs. To change inherited membership,
change the included playlists or their references. An individual inherited
contribution cannot be removed from the Destination song table.

Keep edits in an unsaved working composition with explicit **Save** and
**Cancel**. Save commits name, description, direct tracks, and direct playlist
references atomically. **Save As** copies the working metadata and direct
membership to a new identity after the operator supplies a unique name.
Nested references remain live. Leaving a dirty editor asks for confirmation
before discarding the working composition and its membership history. Save
and Save As remain in the editor toolbar.

### 60.5 Concurrent editing and atomic validation

`get_playlist_edit_state()` reads saved metadata and both direct ID sets
in one explicit SQLite read snapshot. Its `PlaylistEditState.fingerprint`
is an order-independent hash of the saved name, description, direct track IDs,
and direct child IDs. Edits to a constituent playlist's own state do not change
the parent fingerprint.

`create_playlist_with_composition()` creates a UUID and UTC creation timestamp
and writes all metadata and direct membership together. Save As uses this
operation with the supplied working composition and a unique name. Its child
references remain live. `save_playlist_composition()` conditionally replaces
name, description, and both direct ID sets while preserving identity and
creation time. Both operations allow empty sets, deduplicate repeated IDs, and
return the committed direct edit state.

The write transaction starts with SQLite `BEGIN IMMEDIATE`, acquiring writer
intent before comparing fingerprints or validating proposed membership. A
simultaneous reciprocal edit must wait for writer intent or encounter SQLite
contention. After the fingerprint check for an existing playlist, the write
validates the name, description, and proposed direct references and runs the
shared membership resolver against the proposed composition before applying
any mutation. This applies to creation, conditional Save, confirmed overwrite,
and Save As. The resolver checks current committed descendants for cycles and
missing stored references, including dangling inherited tracks. Missing proposed
references, prospective cycles, and inherited stored corruption retain their
distinct domain errors. The resolver visits only the proposed reachable graph,
so unrelated corruption is isolated and a replacement that removes the
offending membership can succeed. Any failure rolls back the operation.
These transactions perform no filesystem or live game work.

A mismatched fingerprint raises `PlaylistEditConflictError` with the current
saved edit state and its fingerprint. The same conditional Save accepts that
fingerprint on a confirmed overwrite. A further saved-state change yields a
fresh conflict. A missing destination raises
`PlaylistSaveDestinationNotFoundError`, leaving Save As available with a new
identity. No transaction spans an editor interaction.

The editor preserves the draft and explains the conflict. **Cancel** dismisses
the dialog and returns to the unchanged draft. **Overwrite Saved Playlist**
authorizes replacing the saved name, description, and direct membership.
That authorization applies to the saved fingerprint shown in the conflict
dialog. Each intervening change brings a new warning and requires another
explicit confirmation.

If the playlist was deleted elsewhere, report the deletion and preserve the
draft for **Save As**. Automatic merging is outside scope.

### 60.6 Playlist deletion

Deleting a playlist removes its row, its direct track memberships, and its
incoming and outgoing playlist inclusions through SQLite foreign-key
cascades enabled by `create_sqlite_engine()`. Other playlists, their remaining
live references and direct memberships, catalog tracks, physical media,
prepared decks, selected-playlist snapshots, and completed history are preserved.

`preview_playlist_deletion(engine, playlist_id)` returns a detached
`PlaylistDeletionImpact` with the target ID, display name, unique resolved
stored track count, affected playlists, and confirmation fingerprint. Each
ancestor appears once in playlist ID order, even if it reaches the target
through multiple paths. An `AffectedPlaylist` records the ancestor ID and
name, whether it directly references the target, its resolved counts before
and after deletion, and its sorted unique lost-track IDs and derived loss
count. Zero-loss ancestors are included because their dependency graph changes.

The preview discovers incoming ancestors and their reachable dependencies in
one explicit SQLite `BEGIN` read snapshot. It uses the shared, iterative
stored-membership resolver and request-local memoization used by discovery.
For each ancestor, the resolver compares membership in the stored graph with
membership in an in-memory graph that omits the target and its incident
inclusions. Lost tracks are the before set minus the after set by stable track
ID, accounting for direct overlaps and surviving alternative paths. Stored
membership includes catalog-ineligible tracks. The preview
performs no writes and closes its transaction before returning.

The fingerprint is SHA-256 over a canonical JSON representation of the target
ID, display name, and sorted resolved track IDs, each affected ancestor's ID,
display name, direct-reference flag, before and after counts, and sorted
lost-track IDs, plus sorted parent/child pairs for every inclusion reachable
from the target or an affected ancestor. Target track IDs bind the displayed
count to the underlying membership. Ancestor loss IDs distinguish changes
with equal counts. Inclusion pairs bind the paths through the target and
through surviving alternatives, including changes that leave membership
counts unchanged. Playlist and track IDs determine order. Descriptions,
names of playlists outside the affected list and target, track metadata and
eligibility, and edits outside that graph do not affect confirmation unless
they change one of the included facts.

`delete_playlist_if_confirmed(engine, playlist_id, confirmed_fingerprint=...)`
acquires SQLite writer intent with `BEGIN IMMEDIATE` before reading the target
or recomputing impact. It compares the confirmation and, on a match, deletes
the target and commits the cascades in the same transaction. A mismatch raises
`PlaylistDeletionConflictError` with `current_impact` and its fingerprint.
The dialog shows the current impact and obtains fresh confirmation.
Another change yields another conflict. A missing target ID raises
`PlaylistNotFoundError`, even when a new playlist has the same name.

Both operations raise `PlaylistGraphIntegrityError` if a cycle or dangling
reference prevents accurate impact analysis. Unrelated corrupt graph
components remain outside the analysis. Failed deletion attempts roll back.
Neither operation touches the filesystem or live gameplay state. The legacy
`delete_playlist()` remains an unconditional primitive for internal
maintenance and tests. Operator-confirmed deletion must use the conditional
operation. The administrative preview and confirmation endpoints are described
in Section 60.9. Each operation ends its transaction before operator review.

### 60.7 Resolved-song viewer

The shared read-only viewer opens as a large modal from playlist management
or the editor's Destination. It shows the authoritative direct song, immediate
playlist, and unique resolved song counts, with a filterable and sortable grid
of all resolved tracks. Destination inspection uses its unsaved working
composition. See Section 60.16 for the implemented contract.

Membership provenance appears in the resolved grid and its legend. Each song
can show direct membership and one dot per contributing immediate child.
If E includes D and D includes B, a song reaching E through B is attributed
to D in E's viewer. See Section 60.17 for display and count rules.

### 60.8 Delivery and verification

1. Establish the documentation baseline (complete).
2. Add the playlist-inclusion migration and immediate-member persistence (complete).
3. Implement shared recursive resolution and atomic create/edit, including
   cycle prevention, draft resolution, provenance, and concurrency safeguards
   (complete).
4. Integrate composite resolution with gameplay discovery and selection (complete).
5. Implement transactional deletion-impact analysis and confirmation (complete).
6. Expose administrative HTTP APIs (complete).
7. Build playlist management (Increment 6A, implemented) and the two-panel
   composition editor foundation (Increment 6B, implemented).
8. Add Source Songs filtering, selection, sorting, and bulk additions
   (Increment 6C, all seven functional acceptance phases, including the v10
   refinements, passed physical review on 2026-12-10).
9. Implement Source Playlists navigation and working-composition additions
   (Increment 6D, including the v12 refinements, physically accepted on
   2026-12-10).
10. Implement advanced Destination direct-song controls (Increment 6E,
    all eight functional phases physically accepted on 2026-12-10.
    The v14 presentation refinements and v15 Destination layout passed
    physical review).
11. Verify the integrated editor workflows (Increment 6F, Section 60.15).
    Physical integration acceptance passed on 2026-12-10.
12. Implement resolved-song inspection (Increment 7, Section 60.16).
    All six v17 functional acceptance phases and final v18 presentation
    acceptance passed.
13. Add membership provenance visualization (Increment 8, Section 60.17).
    All six v19 functional physical acceptance phases and the v20 and v21
    presentation checks passed.
14. Implement Administrative Song Preview (Increment 9, Section 60.18).
    All eight production physical acceptance phases passed on 2026-12-11
    with administrative assets v22, completing acceptance for the v0.2.0
    release baseline.

Persistence tests use isolated temporary databases. They cover upgrade and
downgrade, existing data preservation, association integrity, and immediate
reads. Composite tests cover deep nesting, diamonds, overlapping membership,
disabled and catalog-ineligible tracks, draft overlays, immediate-child
provenance, and isolation from unrelated corruption. Atomic editing tests cover
validation and late-write rollback, repeated overwrite conflicts, deleted
destinations and Save As recovery, and concurrent-access checks. Separate
SQLite connections verify writer contention and rejection of a reciprocal
inclusion after the winning commit. WAL tests interleave a reader with
independent commits and verify that saved resolution, draft resolution, and
edit-state reads each return one consistent snapshot.

Gameplay tests cover discovery snapshot consistency, diamonds and overlaps,
stored counts independent of eligibility, isolated corruption, and continued
controller operation after rejection. Selection tests cover the transaction
boundary before shuffling, zero physical music access, deck immutability across root and nested
edits or deletions, Start Game using the prepared deck, and explicit and
remembered selection from committed membership. Transport and history tests
cover answer secrecy, scored completion, and archival after playlist edits or
deletions, including games ended in the lobby. Firefox regressions cover
discovery refresh, stale responses, request failure and recovery, and explicit
reselection. The live lifecycle fixture verifies refresh against committed
playlist changes and plays the previously prepared composite deck. These
automated checks are separate from physical acceptance.

Physical acceptance completed successfully on 2026-12-09 using an isolated
copy of the development database upgraded to revision 0008. A four-playlist
diamond fixture verified recursive membership, deduplication, discovery
counts, live constituent editing, discovery refresh on reopening Controls,
and explicit same-playlist reselection. After preparing a four-song deck,
a constituent was edited to reduce resolved membership to three songs.
Start Game retained the original four-song deck. All four songs played
exactly once, followed by natural deck exhaustion. Browser reconnection
also preserved the prepared selection. No corrective code changes were
required, and the regular development database remained untouched.

Deletion tests use isolated databases and cover read-only previews, deep
ancestry, diamonds, overlapping paths, zero-loss ancestors, and stored
membership independent of eligibility. They verify order-independent
fingerprints, changed names and dependency paths, equal-count track
substitutions, repeated conflicts and reconfirmation, missing targets, local
corruption failures, exact cascade scope, and rollback after the delete runs.
Independent connections interleave a WAL preview with a committed edit and
verify writer exclusion during recomputation and after confirmation validation.
A competing edit committed before the conditional write acquires writer intent
produces a stale-confirmation conflict. Gameplay and archive regressions use
conditional deletion for prepared root and constituent deletions and verify
Start Game, explicit reselection, media preservation, and completed history.

Administrative HTTP tests exercise the actual FastAPI routes with migrated
temporary databases. They verify stored catalog fields and diagnostics,
complete and corrupt playlist listings, immediate membership, strict request
validation, atomic creation and Save, Save As, repeated overwrite conflicts,
read-only draft resolution and provenance, conditional deletion and repeated
reconfirmation, and sanitized unexpected errors. A WAL interleaving test
verifies the administrative listing snapshot. The live HTTP and WebSocket
tests cover unauthenticated administration, prepared-deck and history
isolation, current discovery and explicit reselection, pre-reveal secrecy,
and gameplay request processing during a paused administrative SQL read.
The regression commands and Firefox suites are documented in Section 51.1.

Increment 6A route tests verify the administrative page, versioned static
assets, session-independent listing, and isolation from the production and
diagnostic pages. Node tests verify JSON requests and preservation of
structured API errors, including conflict payloads. The administrative Firefox
suite uses a temporary migrated SQLite database, a real composite playlist
graph, and the live FastAPI endpoints. It exercises listing and refresh races,
form validation, repeated impact changes, missing targets, integrity errors,
and listing reconciliation after a lost confirmation response. A live
production lobby stays connected across administrative mutations and sees the
committed changes when the Songmaster reopens Controls. See Section 60.10
for the physical acceptance status.

Integrated editor acceptance is recorded in Section 60.15. Resolved-song
inspection and editor-state preservation are covered in Sections 60.16–60.18.

### 60.9 Administrative HTTP API

The existing FastAPI app mounts the administrative router at `/api/admin`.
The route handlers in `web/admin.py` use the Pydantic contracts in
`web/admin_models.py` and the lifespan's SQLAlchemy engine. The app publishes
the administrative schemas at `/openapi.json`. Responses from the endpoints
carry `Cache-Control: no-store`.

These endpoints are privileged maintenance functionality for the trusted LAN.
Anyone with access to the deployment can call them without joining a game,
holding a gameplay token, or having Songmaster authority. The API exposes
stored catalog answers and paths that gameplay projections deliberately omit.
It does not read active decks, round targets, or unrevealed live answers.
Host binding, cross-origin policy, gameplay authorization, and Controls
refresh continue to use the existing deployment and gameplay rules.

FastAPI runs the synchronous administrative handlers in its worker pool.
They call persistence directly without queuing a gameplay event. The
lightweight maintenance endpoints run on the application event loop
(Section 61.9). A catalog
read is one ordered query. Multi-query reads use an explicit SQLite `BEGIN`
snapshot where the results must agree, including metadata and counts in the
listing. Composition writes and conditional deletion use the authoritative
`BEGIN IMMEDIATE` operations with validation and mutation in the same
transaction. Handlers serialize detached results. The API works throughout
the game lifecycle and does not change the prepared selection, deck, settings,
scores, membership, game state, or completed history. A subsequent explicit
gameplay selection reads the current committed composition.

| Method and path | Success | Purpose and response |
| --- | --- | --- |
| `GET /api/admin/catalog` | 200 | Complete stored catalog as `{tracks}` |
| `GET` or `HEAD /api/admin/catalog/{track_id}/media` | 200, 206 | Administrative audio preview, including byte ranges (Section 60.18) |
| `GET /api/admin/playlists` | 200 | All saved playlists as `{playlists}` |
| `POST /api/admin/playlists` | 201 | Atomic create or Save As, returning saved edit state |
| `GET /api/admin/playlists/{playlist_id}` | 200 | Saved edit state and immediate membership |
| `PUT /api/admin/playlists/{playlist_id}` | 200 | Conditional full replacement, returning saved edit state |
| `GET /api/admin/playlists/{playlist_id}/resolved` | 200 | Saved recursive membership and provenance |
| `POST /api/admin/playlists/resolve-draft` | 200 | Proposed recursive membership and provenance |
| `GET /api/admin/playlists/{playlist_id}/deletion-impact` | 200 | Current impact and confirmation fingerprint |
| `POST /api/admin/playlists/{playlist_id}/delete` | 200 | Conditional deletion, returning `{playlist_id, deleted: true}` |

#### Catalog, listing, and immediate membership

- Each catalog track has `track_id`, UTC `created_at`, `artist`, `title`,
  `duration_seconds`, `relative_path`, `file_size_bytes`, `enabled`,
  `metadata_source`, `metadata_status`, `media_status`, and `problems`
  (an array of `{code, message}`). Tracks sort by stored relative path.
  Unknown artist, title, duration, and file size are JSON `null`. The
  relative path is portable and relative to the music root. The response
  includes disabled and problematic tracks and performs no filesystem
  inspection. The playlist editor filters and sorts the stored results.
- A `playlist` metadata object contains `playlist_id`, `name`, nullable
  `description`, and UTC `created_at`. Each listing entry wraps this object
  under `playlist` and has `direct_track_count`, `direct_child_playlist_count`,
  `resolved_track_count`, and `integrity_status`. Entries sort by normalized
  name key, then ID. Direct counts count immediate stored references, including
  any dangling references in a corrupt playlist. Resolved counts count unique
  recursively reachable stored track IDs, regardless of gameplay eligibility.
  Healthy empty playlists return zero. Corrupt roots return
  `integrity_status: "playlist_integrity_error"` and a null resolved count.
  Healthy roots return `integrity_status: "ok"`.
- Saved edit state contains `playlist`, ascending `direct_track_ids` and
  `direct_child_playlist_ids`, and `fingerprint`, all from one saved composition.
  For immediate browsing, look up song rows by ID in the catalog and child
  rows by ID in the playlist listing. Open each child by fetching its own
  edit state. Even a corrupt root's saved direct references remain readable.

#### Create, conditional Save, and overwrite

Create accepts a string `name`, optional nullable string `description`, and
both arrays `direct_track_ids` and `direct_child_playlist_ids`. Supply empty
arrays for empty membership. Save As submits the current working composition
with a new name to this same creation endpoint. Creation assigns a new
identity and retains live child references.

Save uses the destination ID in the URL and requires `name`, `description`
(string or null), both member arrays, and `expected_fingerprint`. Playlist
IDs are nonempty opaque strings. Track IDs are positive JSON integers in the
SQLite signed 64-bit range. Bodies reject extra fields and malformed types.
Persistence deduplicates repeated IDs. Fingerprints are opaque nonempty
strings issued by the server.

Send the saved edit state's `fingerprint` as `expected_fingerprint`. On
`playlist_edit_conflict`, keep the working draft and use
`detail.current_edit_state` to show the current saved state. If the operator
confirms overwrite, repeat the same PUT with the draft and that state's
`fingerprint`. Another intervening edit returns another conflict. Successful
Save preserves identity and creation time and returns the committed edit state
and fingerprint. If the destination was deleted, retain the draft and use
creation for Save As. Both initial Save and overwrite run transactional
validation.

#### Saved and draft resolution

Draft requests require both direct member arrays. Supply `playlist_id` for
an existing destination, or omit it or send null for a new playlist. The
operation overlays the proposed composition on the stored graph and performs
no writes. Save validates again when it commits.

Both resolutions return `playlist`, `direct_track_count`,
`direct_child_playlist_count`, `resolved_track_count`, `direct_children`,
and `tracks`. A new draft has a null `playlist`. An existing draft uses saved
root metadata and proposed membership. Each immediate child entry contains
`playlist` metadata and its own `direct_track_count` in the listing's name
order. Each resolved entry contains a full catalog `track` object,
`is_direct`, and `inherited_from_child_ids`. The tracks appear once each in
track ID order. Inherited source IDs are sorted immediate child IDs. A track
can have both a direct flag and several inherited sources. A catalog ID
absent from the result has no membership. Both responses include stored
membership independent of playback or filesystem eligibility.

#### Deletion confirmation

Preview is read-only. Its response contains target `playlist_id`, `name`,
`resolved_track_count`, `affected_playlists`, and `fingerprint`. Ancestors
appear once each in ID order, including indirect and zero-loss ancestors.
Each entry has `playlist_id`, `name`, `directly_references_target`,
`before_track_count`, `after_track_count`, and `lost_track_count`. All these
counts are based on unique resolved stored membership.

After operator confirmation, POST `{confirmed_fingerprint}` to the deletion
action for that target. On `playlist_deletion_conflict`, render
`detail.current_impact`, which has the same format as the preview, and seek
fresh confirmation. Send its new `fingerprint` in the next attempt. Continued
changes produce repeated conflicts. An already deleted target returns 404.
Every successful administrative deletion requires current confirmation.

#### Error responses

Expected failures and unexpected route failures return a `detail` object
with `code` and `message`. Code-specific fields appear as listed below.
Route or method mismatches use FastAPI's ordinary HTTP routing errors.

| Status | Code | Additional fields or meaning |
| --- | --- | --- |
| 400 | `invalid_request` | Request body could not be decoded |
| 422 | `invalid_request` | `issues` array with `location` segments and validation `type` |
| 422 | `invalid_playlist_name` | Name rejected by the saved playlist rules |
| 422 | `track_not_found` | `track_ids` for missing proposed tracks |
| 422 | `playlist_reference_not_found` | `playlist_id` of a missing proposed child |
| 422 | `playlist_cycle` | `cycle` array of playlist IDs returning to the proposed root |
| 404 | `playlist_not_found` | Unknown saved or draft root `playlist_id` |
| 404 | `playlist_save_destination_not_found` | Missing Save destination `playlist_id` |
| 404 | `playlist_deletion_destination_not_found` | Missing preview or delete target `playlist_id` |
| 409 | `duplicate_playlist_name` | Normalized name already reserved |
| 409 | `playlist_integrity_error` | Stored graph problem, with root `playlist_id` or null for a new draft |
| 409 | `playlist_edit_conflict` | `current_edit_state` including its current `fingerprint` |
| 409 | `playlist_deletion_conflict` | `current_impact` including its current `fingerprint` |
| 500 | `internal_error` | Generic public message and server-side exception logging |

### 60.10 Administrative playlist management (Increment 6A)

FastAPI serves `/admin` with `Cache-Control: no-store`. Its standalone
`admin.html`, `admin.css`, `admin.js`, and `admin-api.js` use the existing
`/static` mount. The stylesheet, entry module, and module imports share an
administrative query version. Increment that version when releasing changed
administrative assets. The application state lives in the page and
communicates with `/api/admin` over HTTP. It opens no WebSocket, creates no
gameplay identity, and issues no gameplay commands. Playlists is the sole
navigation destination.

Administration uses a light blue-gray desktop workspace, dark text, light
tables and dialogs, and a dark blue application header with light text and
gold active navigation. Gameplay uses dark blue surfaces with gold controls.
Both draw from the same WST palette. Administrative layouts use the
available width with compact toolbars and tables.

Administrative toolbar and dialog buttons share one visual weight. The five
states are gold with dark blue text at rest, lighter gold on hover, darker
gold while pressed, light gray with muted gray text when disabled, and gold
with a visible blue outline for keyboard focus. The toolbar Delete button
opens the impact dialog and uses the ordinary gold style. Red button styling
is reserved for enabled final destructive confirmations, including deletion
and the editor's confirmed overwrite or discard of unsaved changes.

Source mode selectors use the administrative navigation style on a light
workspace. Dark text, a gold underline on the active mode, a subtle hover
fill, and the standard blue keyboard-focus outline identify these selectors.
The breadcrumb trail uses unboxed navigation links and a bold current
location. The Up arrow and Refresh Source remain gold action buttons.

Sortable table headings use the typography, background, and alignment of
ordinary table headings. The heading contains a native button with no
individual border or gold fill, subtle row-hover feedback, and the standard
blue keyboard-focus outline. Only the active column displays a triangle,
adjacent to its heading text on the same line. The upward triangle means
ascending and the downward triangle means descending. Expose the direction
through `aria-sort`. Sortable headings are table navigation controls and
are an intentional exception to gold action-button styling. Administrative
Artist and Title searches ignore case and accent marks. Use canonical
Unicode decomposition and remove combining marks from searchable text,
while preserving the original display values and stored paths.

Song Details and Catalog Problems copy icons are contextual utility controls
and an approved exception to the gold action-button convention. They use
native buttons with an unframed resting icon, subtle hover feedback, and
the standard visible keyboard focus outline. Successful clipboard copies
are silent. Clipboard failures retain the manual-selection fallback and its
guidance.

**Application-wide sorting standard.** Apply natural text ordering for new
user-facing lists and tables where applicable. Compare case and accent
variants as equivalent and preserve the original display text. For song
tables, Artist sorts by Title on ties, Title sorts by Artist on ties, and
other primary columns use Artist then Title. Use the stable track ID as the
final tie-breaker. Use appropriate deterministic tie-breakers for other
lists. Keep secondary keys ascending when the primary direction changes,
keep missing values last in either direction, and preserve selection across
sort changes. Explicitly ranked or chronological displays retain their
intended primary order.

Before v1.0.0, audit existing administrative and player-facing lists and
tables for this standard. Increment A2a applies it to the Playlist editor
song grids and adds interactive sorting on all five main Playlists columns.
Increment A2b applies the order to the Songmaster Controls and Audio Test
playlist selectors, the voluntary transfer chooser, playlist browsing,
membership legends, directory selectors, and the audited confirmation and
inspection lists.

Operational messages use the shared `admin-messages.js` renderer and
`admin.css` styles. Each begins with a bold uppercase severity and a colon.
All severities use background `#f0f4f9` and text `#365b88`, with a font
slightly larger than ordinary body text. The border and left accent use
`#416b9c` for INFO, `#25834b` for SUCCESS, `#d29b21` for WARNING, and
`#b52935` for ERROR. The left border is 8px total. The top, right, and
bottom borders are 2px. Padding is 4px vertically and 12px horizontally,
with the same subtle radius as controls. Messages wrap and grow with their
content. Empty message regions occupy no space and remain available for
live announcements. Group related operational feedback when practical
and use ordinary text for labels, descriptions, explanations, and static
instructions.

Clicking anywhere on a playlist row selects it. The single selected row
has a pale blue highlight distinct from hover and the blue keyboard focus
outline. Tab enters the table at one row. Up, Down, Home, and End move focus
and selection, and Enter or Space selects the focused row. Native modal
dialogs support keyboard operation. The deletion impact scrolls within
the dialog so the operator can always reach the controls.

The listing loads on open and refreshes on demand and after a successful
mutation. It defaults to natural Playlist order ascending and also sorts
by Description, Direct songs, Direct child playlists, or Unique resolved
songs. Sort state persists through refresh, editor return, save, and
portable playlist import. Corrupt entries remain visible
with an integrity error and an unavailable resolved count. Delete is
available for a selected healthy entry in a current listing. Refresh retains
selection by playlist ID when present and ignores obsolete responses. A failed
refresh identifies any retained listing as stale and disables deletion until
a refresh succeeds. Listing requests retrieve playlist summaries only.

Increment 6A originally used an empty-playlist creation dialog. Increment 6B
replaces it with **New Playlist** navigation to the composition editor.
Creation in the editor uses the same atomic endpoint and saved naming rules.

**Delete** fetches authoritative impact before enabling confirmation. The
dialog names the target, gives its resolved song count, and explains that
the affected playlists include the target directly or indirectly. The table
labels are **Affected playlist**, **Dependency**, **Songs before**,
**Songs after**, and **Songs lost**. It includes playlists losing zero
songs. The dialog explains that references are removed automatically and
that other playlists, music files, and prepared or completed games are
preserved. Cancellation performs no writes. Confirmation
submits the opaque preview fingerprint once. A conflict replaces the complete
impact, marks that the consequences changed, and requires a new explicit
confirmation each time. If the target has gone, the dialog closes and the
listing refreshes. Integrity failures disable confirmation and report the
problem. If a confirmation result is uncertain, the page closes the dialog,
reports the uncertainty, and reconciles the listing before allowing another
deletion. A confirmed success refreshes the surviving counts and clears an
obsolete selection. All five phases of physical functional acceptance
passed on 2026-12-09 using an isolated acceptance database. Final operator
review also passed, including the clarified deletion-dialog wording and
the compact administrative ERROR, WARNING, and SUCCESS message styles.
Changed-impact reconfirmation and successful deletion were exercised again
with the final presentation refinements. The administrative visual design
and interaction conventions are accepted as the foundation for subsequent
administrative development. The temporary acceptance database was removed
and the regular development database remained untouched.

The administrative HTTP module handles JSON requests and responses. Its
errors retain the HTTP status, parsed response body and detail, and
code-specific payloads. Network and unexpected-response errors are
distinguishable from structured HTTP rejections. The playlist module owns
listing and dialog state and renders user and server strings as text.


### 60.11 Two-panel playlist editor foundation (Increment 6B)

**New Playlist** opens an empty editor without a persistent identity.
**Edit** and double-clicking a selected row load the current saved edit
state and its server-issued fingerprint. Single-click and keyboard row
selection retain their management behavior. The Playlists navigation stays
visible and returns to the management view through the same leave workflow
as **Cancel**. Returning from an existing editor refreshes the listing and
retains selection by ID when that playlist still exists. A successful
write refreshes the listing, selects the saved ID, and reports SUCCESS.
The Increment 6B release used administrative asset query version 6.

The editor retains the accepted colors, typography, button and row states,
and compact shared INFO, SUCCESS, WARNING, and ERROR messages. Playlist
metadata and Save, Save As, and Cancel sit above the panels. Song and
playlist tables scroll within their working areas at desktop sizes, with
column headers visible while scrolling. Narrow windows stack the panels.

The working composition holds the destination ID and expected fingerprint
when applicable, the proposed name and nullable description, and two sets
of direct member IDs. A frozen snapshot of the original values determines
whether the draft is dirty. Set ordering and row selection are irrelevant
to this comparison. Reversing edits restores the original clean state.
Opening the editor, modifying the draft, and discarding it perform no
writes. The browser leaves playlist name normalization and validation to
the server and keeps fingerprints opaque.

The editor loads the catalog and playlist summaries on entry, independently
of the top-level listing. Loading failures offer a retry. Both song tables
use regular weight for Artist and Title and retain bold column headings.
The nonwrapping Length heading and minute-and-second values are right
aligned. The column reserves room for values such as 123:45 and the active
sort indicator. Missing metadata, disabled tracks, and problematic tracks
remain available, with stored problem information shown when present.
The original single-song addition control is superseded by the Source
Songs actions in Section 60.12. The Destination shows direct songs and
**Included playlists** separately. Included playlists use natural name order and an exact ID tie-breaker. Missing display records
retain their original IDs in labeled placeholder rows, with unavailable
playlist records following named playlists in ID order. Child playlists
remain live references.

Member removal immediately updates the working draft, including grouped
removal through Remove Selected and Remove All Matching. Membership Undo
and Redo provide recovery. Persistent playlist deletion and overwrite of a
conflicting saved playlist still require their explicit confirmations.

Membership history holds only snapshots of the direct track and child-playlist
ID sets. One logical edit records one entry, including edits that affect
multiple IDs. The editor retains the newest 50 operations. A new membership
change after Undo clears Redo, while a no-op leaves both histories alone.
**Undo (n)** and **Redo (n)** show the available operation counts above the
panels, and the buttons retain their widths as the counts change. Ctrl+Z
undoes membership changes. Ctrl+Y and Ctrl+Shift+Z both redo membership
changes outside text controls.
Name and description fields retain native text editing history. Membership
history actions are blocked during modal dialogs and in-flight writes.

Each editor opens with empty membership history, which ends with the session
after a successful write or explicit discard. Rejected writes, overwrite
dialog cancellation and repeated conflicts, destination deletion and
uncertain outcomes retain the current editor history. Undo and Redo restore
membership without changing metadata or the expected saved fingerprint.
Returning to the original membership and metadata makes the draft clean,
even when Redo is available.

The Destination summary uses **Direct songs**, **Included playlists**, and
**Resolved songs**. Direct counts come from the draft sets. Unique resolved
songs come from
`POST /api/admin/playlists/resolve-draft`, using the proposed sets and the
root ID for an existing destination. After a confirmed destination deletion,
draft resolution evaluates the proposed composition as a new root for
Save As. Membership changes, including Undo and Redo, update direct counts
and request a fresh resolution. Metadata edits avoid that request. Outdated
and closed-editor responses are ignored. Pending and
unavailable counts have distinct labels. Errors report failed resolution
and provide a retry. The client retains the current resolution response,
including the provenance used by both song tables. Each Save resolves the
proposed composition independently inside its write transaction
against current committed data. A successful draft count may predate a
constituent change.

**Save** sends the entire draft as one atomic POST for creation or one
conditional PUT for changes. Writes run one at a time. Rejected writes
preserve the draft. On conflict, the dialog shows the current saved
composition and asks whether to replace it. Confirmed overwrite submits the
same payload with the fingerprint from that specific conflict. Repeated
conflicts require fresh decisions. A deleted destination disables ordinary
Save and leaves **Save As** available. Save As prompts for a new name and
creates a new identity with the working description and direct membership.
A canceled or rejected Save As retains the draft.

Leaving a dirty editor shows **Unsaved Playlist Changes** with
**Cancel** and **Discard Changes**. Cancel keeps the draft and its history.
The red Discard Changes button abandons both and returns to Playlists.
Both actions perform no writes. A clean editor returns directly to the
listing. The browser's standard `beforeunload` protection applies to dirty
drafts and pending or
unconfirmed writes where the browser supports it. Drafts live in memory.

A lost or invalid mutation response or a server failure that leaves the
outcome uncertain keeps the draft open. **Check saved state…** retrieves
the saved composition by ID for edits or the current listing for creation
and Save As. The check is read-only, preserves the draft and original
fingerprint, and must succeed before an operator can submit again. A
matching name in the listing does not confirm the earlier creation. No
mutation is retried automatically.

JavaScript tests cover dirty comparison, exact track IDs, grouped history
entries, no-op and branching behavior, the 50-operation limit, and stale
resolution. The live administrative Firefox suite exercises
editor launch and retry, working membership and counts, validation, save
and discard, conflict reconfirmation, copy and deletion recovery, and
committed writes with intentionally lost responses. It also checks button
counts and widths, keyboard and text-field undo, modal isolation, the discard
dialog, long song lengths, playlist order, and scrolling long overwrite
summaries with both confirmation controls accessible. All six initial
physical functional acceptance phases passed. The operator also accepted
the editor refinements and membership Undo and Redo. Increment 6B physical
acceptance completed successfully on 2026-12-10. Ctrl+Y did not reach
the page-level keyboard event handler in the operator's Firefox/Linux
environment. The alternative Ctrl+Shift+Z shortcut was implemented and
physically verified, along with Ctrl+Z. Both Redo bindings remain supported.
The temporary acceptance database was removed, and the regular development
database remained untouched.

### 60.12 Source Songs (Increment 6C)

The Source pane filters and sorts the complete stored catalog from
`GET /api/admin/catalog` in the browser. It retrieves the catalog on
editor entry and retries a failed load. Filtering, sorting, and selection
use the loaded records and preserve exact track IDs, including SQLite IDs
outside JavaScript's safe integer range. Disabled tracks and tracks with
catalog problems remain available. The editor neither inspects files nor
applies gameplay eligibility. Increment 6C finished with administrative asset version 10.

**Artist**, **Title**, **Directory**, and **Membership** combine with AND.
**Clear Filters** restores the all-catalog view while retaining the sort
and any still-matching selection. The compact toolbar above the scrolling
table shows total catalog songs, matching songs, and selected songs.
Filter controls, **Search help**, and addition actions remain accessible
while the table scrolls. Destination keeps its own scrolling areas.

**Search help** starts collapsed each time the editor opens. The reference
covers Searching Artist and Title, Search expression examples, Directory,
Membership, and Combined filters in that order. It explains live filtering,
incomplete expressions, operators, quoted escapes, directory subtrees, and
the five membership choices. It explains that search ignores case and accent
marks and shows that `arz` finds `Ärzte`. The combined example uses Beatles in Artist,
love in Title, and Not included in Membership. Expanded help can fill the
available space in Source and scrolls within the pane when needed. The
filter controls and collapse control remain available. The song table uses
any remaining space and immediately regains its normal layout on collapse.
Opening and closing help preserves the current editor state.

#### Search grammar

Artist and Title expressions search only their corresponding stored fields.
Terms match case- and accent-insensitive substrings. For example, both
`arz` and `ärz` find `Ärzte`, and `"arzte theme"` finds
`Ärzte Theme (Instrumental)`. The editor lowercases searchable Artist and
Title metadata, applies Unicode NFD, and removes combining marks once per
catalog load. The compiler parses the original expression and folds its
literal operands afterward, preserving the distinction between operators and
accented search terms. A literal that folds to empty text matches no metadata.
Original metadata and directory paths retain their exact text. Double quotes
enclose contiguous phrases and turn operator words into literal text. Whitespace, double
quotes, and parentheses delimit unquoted terms. Other punctuation is literal,
including backslashes outside quotes. AND, OR, and NOT are recognized
case-insensitively as whole unquoted tokens. Inside quotes, `\"` represents
a double quote and `\\` represents a backslash. Other escape sequences
and a trailing backslash inside quotes produce syntax errors. Quoted
whitespace is significant when the phrase contains nonwhitespace text.

Parentheses group nested expressions. Unary NOT binds before AND, and AND
binds before OR. Adjacency implies AND, including adjacent terms, groups,
and NOT expressions. Repeated NOT is allowed. For example,
`(Beatles OR Stones) NOT Live` excludes Live from both alternatives and
`"Rolling Stones"` requires the contiguous phrase.

Empty or whitespace-only input imposes no restriction. Empty or
whitespace-only quoted phrases, unmatched quotes or parentheses, empty
groups, missing operands, and unexpected operators produce syntax errors.
Missing Artist and Title metadata is treated as empty text. A positive term
cannot match missing metadata, and its negation can. Syntax errors leave the
typed expression in its field, display compact field-specific guidance,
and suppress results and all Source addition actions until corrected.

#### Directory and membership

Directory choices come from slash-delimited components of stored relative
paths. Options display the full relative directory path. **All directories**
includes root-level songs and every subtree. **Catalog root only** appears
when files are stored directly at the root. Other options include their
directory and descendants by exact, case-sensitive components. Selecting
`Rock` includes `Rock/Archive` and excludes `Rockabilly`.

**All songs** imposes no membership restriction. The four specific
**Membership** choices are mutually exclusive:

| Choice | Direct in the working destination | Inherited through an included playlist |
| --- | --- | --- |
| Direct only | Yes | No |
| Inherited only | No | Yes |
| Direct and inherited | Yes | Yes |
| Not included | No | No |

The working direct-song set supplies direct membership. Inheritance comes
from the current draft-resolution provenance. Multiple contributing child
playlists still yield one matching song. With child references present,
specific filters show a pending or unavailable message in place of matches
while resolution is pending or has failed. Additions are disabled for that
indeterminate set. The selected filter remains in place and resumes with a
current successful result. **Retry count** in Destination also refreshes
membership filtering. Outdated responses and responses from closed editors
are discarded. All songs remains available during resolution. With zero
included playlists the editor can determine all categories immediately.
Direct edits, child removal, Undo, and Redo update the filtered view.

#### Sorting, selection, and addition

Source starts by sorting Artist ascending, then Title ascending and track
ID ascending. Selecting Artist, Title, or Length activates that sort.
Selecting the active heading reverses its direction. The active heading
uses the shared sortable-heading convention in Section 60.10. Artist and
Title use a reused `Intl.Collator("en-US", { sensitivity: "base" })`, so
letters such as Ä and A sort together. The displayed metadata retains its
original case and accents. Length sorts by stored duration numerically.
Missing and empty metadata and missing durations sort
last for their respective columns in either direction. Secondary ordering
uses Artist and Title in that order, skipping the primary column, then
numeric track ID, all ascending.

A click selects one song. Ctrl+click toggles a song and sets the range
anchor. Shift+click selects a contiguous range in the visible sort order.
Ctrl+Shift+click adds that range to the selection. On a focused song row,
Up and Down move and select, Home and End reach the first and last rows,
and Enter and Space select the focused song. Shift extends selection from
the range anchor. Ctrl+A in the song grid selects all matching rows,
including rows outside the viewport. Text controls retain their native
shortcuts. Sorting keeps the selection and anchor by track ID. A changed
result intersects selection with the displayed IDs and drops a hidden
anchor. Invalid, pending, or unavailable results clear any hidden
selection. Restored or newly matching songs start unselected.

**Add Selected** adds the selected matching songs. It is disabled when all
selected songs are already direct members. **Add All Matching** uses every
current matching ID, including unselected songs and songs outside the
scrolling viewport. With filters cleared its scope is the whole catalog.
Double-clicking a Source song adds only that row. Inherited songs are
eligible for direct addition by any of these actions. Existing direct
references are deduplicated, included playlists are preserved, and the
Source reports how many songs were added or already directly included.
No dialog is required for these local edits. Source additions are guarded
during modal dialogs and in-flight writes.

Each membership-changing action updates the working direct set and
records one entry in the existing 50-operation history. It requests one
authoritative draft resolution for the resulting composition. Redo restores
the saved history snapshot regardless of later filter, sort, or selection
changes. Redundant additions preserve Redo and send no resolution request.
Filters, selection, and sort state do not contribute to dirty state or
history. Save and Save As remain the only ways to persist those edits.

#### Verification and scope

JavaScript tests exercise Boolean parsing and matching, directory
components, membership categories and resolution states, deterministic sort
order, and ID-based selection. The live administrative Firefox suite uses
real HTTP endpoints with isolated SQLite fixtures. It verifies combined
filters, selection and shortcut isolation, stale resolutions and retry,
exact IDs, grouped additions, a 4,100-song add/undo/redo/save cycle, and the
existing editor, management, and recovery flows. Layout checks cover
1280×800, 1920×1080, 2560×1440, and 600×640. The heading and help
regressions check appearance, keyboard sorting, the active triangle, and
keyboard scrolling in the expanded reference at desktop and narrow sizes.

In one headless Firefox run at 1280×800 with 4,100 stored tracks, a
Boolean filter took 48 ms synchronously and 150 ms through two animation
frames. Clearing filters took 48/187 ms, Length sorting 61/208 ms,
Ctrl+A 11/53 ms, Add All Matching 70/228 ms, Undo 37/53 ms, and Redo
59/230 ms. Save took about 750 ms from activation until the editor closed.
The largest UI costs coincided with changes to thousands of rendered
rows. Source reuses row elements that stay visible across result changes.
These observations come from a localhost fixture and are not latency
guarantees. The regression run passed 741 Python tests, 12 JavaScript
test files, Ruff, the whitespace check, and all three Firefox suites.

A v9 headless Firefox run on the same 4,100-track fixture measured
Artist sorting at 49/219 ms, Title at 65/215 ms, and Length at 68/217 ms
(synchronous handler and through two animation frames). The corresponding
v8 Length measurement was 63/208 ms. In a separate Node comparison on 4,100
synthetic rows with accent variants, median sort-only times went from
3.68 to 10.20 ms for Artist and from 2.94 to 6.68 ms for Title. The extra
collation time was small compared with rendering the table.

The v10 live Boolean filter measured 49 ms in the synchronous handler and
150 ms through two animation frames on the 4,100-track Firefox fixture.
The corresponding v9 measurement was 45/148 ms. These single-run samples
showed no material change in observed filtering time.

All seven Increment 6C physical functional acceptance phases passed on
2026-12-10. The operator reported excellent responsiveness across live
Boolean filtering, sorting, multi-selection, membership filtering,
authoritative resolution, and bulk addition. The operator added 627 songs
from `Rock/A`, verified grouped Undo and Redo after changing filters,
used Save As, and reopened the saved composition. The operator physically
accepted the sortable heading appearance and controls in v8 and the
alphabetical collation in v9. The expanded Search help layout, wording,
and selection preservation were also physically accepted. Final physical
acceptance of v10 accent-insensitive search, revised help wording, and
functional regression checks completed successfully on 2026-12-10.
The temporary acceptance database was removed, and the regular development
database remained untouched.

### 60.13 Hierarchical Source Playlists (Increment 6D)

The Source mode selector switches between **Songs** and **Playlists**.
Songs is the initial view in each editor session. The modes preserve their own
sort settings, selection identities and range anchors, and scroll positions.
Songs retains Artist and Title expressions, Directory and Membership choices,
and Search help state. Playlists retains its route and remembers selections
and scroll by breadcrumb path. Returning to a location reconciles selection
with its currently displayed IDs. A shared descendant can have different
saved browser selections under different parents.

The **Playlists** root lists every saved playlist, including roots with
integrity errors. Opening a playlist shows its immediate child playlists with
folder indicators, followed by its direct songs with music indicators.
Playlist names use the administrative case- and accent-insensitive collation
with an ID tiebreaker. Song rows have sortable Artist, Title, and numeric
Length columns. Double-click or Enter opens a playlist row. An ordinary
double-click first replaces the selection with that row. Returning to the
previous location restores the selection as it stood at navigation.
Double-clicking a song adds only that song directly. Management table
double-click continues to open the editor.

Pointer and keyboard selection follow the Source Songs range and toggle
conventions and can span both row types. Ctrl+A in the grid selects all
immediate displayed rows. Selection identities distinguish playlist IDs from
exact catalog track IDs. The pane shows the immediate item count, the selected
playlist and song counts, and the current saved playlist's unique resolved
song count when available. Navigation, sorting, filtering, selection, and mode
switching leave the working composition, dirty state, and history untouched.

#### Navigation trail and overflow

Playlists uses a single horizontal breadcrumb trail with slash separators.
The current location appears in bold. Ancestors and retained descendants
are links. The gold arrow labeled **Up one level** goes to the actual
parent along the current path and is disabled at the Playlists root.

Caja-style navigation keeps the previously visited suffix when the operator
uses Up or clicks an ancestor. The operator can click a retained descendant
to return directly through that path. Reopening the next playlist already
in the trail keeps the rest of the suffix. Opening a different branch
replaces the suffix beyond the current location. Switching Source modes
preserves both the retained trail and the current position.

When the trail overflows, the left and right chevrons scroll the breadcrumb
viewport, with each chevron disabled at its corresponding boundary.
Native horizontal scrolling remains available. Navigation and resizing
bring the current location into view. The Up arrow and Refresh Source sit
outside the scrolling area.

#### Saved reads and recovery

The browser uses the playlist listing for names and integrity summaries, the
saved edit state for immediate membership, and the saved resolved response for
the copy action. Song metadata comes from the catalog loaded on editor entry.
While browsing the Destination's saved identity, a notice directs the operator
to Destination for working changes. Source reads have independent lifetimes
from draft resolution. Every navigation gets a fresh request identity.
Responses for earlier locations, hidden Source Playlists views, or closed
editors are ignored.

Before returning to a retained descendant, the browser reads saved edit
states along the path and checks each required direct inclusion. Each read
is a separate server snapshot. The browser checks only the selected route
and uses the final edit-state response for the target source location's
immediate rows. A missing inclusion or a playlist-not-found response
trims the invalid suffix and leaves the current location in place when
it is still valid. Otherwise, the browser returns to the deepest verified
ancestor. A network or other read failure preserves the trail for retry.
A newer navigation, refresh, or mode change invalidates pending path checks.

Immediate and recursive reads run independently. A corrupt playlist can
still show its saved direct references. Missing catalog metadata is labeled
with the track ID. An unavailable playlist or failed read shows recovery
guidance. **Refresh Source** retries the current location and refreshes the
playlist listing. **Up** and breadcrumbs remain usable while reads are pending
or failed. The copy action stays disabled until the current location and saved
resolution are ready, and for an empty resolved set. The resolved count and
copy use the same saved resolution response. The listing, immediate state, and
resolution are separate server read snapshots. Refresh Source can retrieve
changes saved since the latest read.

#### Working membership and history

**Add Selected** adds child playlists as live references and songs as direct
members. Mixed selection is applied together. **Add All Resolved Songs**
copies the recursively resolved unique song IDs from the current saved
playlist as direct members and preserves the existing child references.
Inherited songs can be added directly. The addition feedback identifies
duplicates already directly included.

The editor submits the whole proposed membership to the existing draft
resolution endpoint before applying new child references. It also validates a
changing mixed addition with selected child references and additions of
individual songs with unavailable catalog records. Self-inclusion, indirect
cycles, missing references, and reachable corruption reject the whole
proposal. Composition edits, Save and Save As, and history actions are
guarded during validation. A successful validation response supplies the
new draft count and membership data. Save performs its own transactional
validation against current committed descendants and retains the existing
optimistic conflict workflow.

A rejected direct self-inclusion displays **A playlist cannot include itself.
No selected items were added.** The client recognizes this case from the
two equal Destination IDs in the structured cycle path. Indirect rejection
displays **Adding the selected playlist would create a circular reference.
No selected items were added.** Multiple selected playlist references use
the plural. The server's diagnostic path appears on a separate line in the
same ERROR box.

Membership-changing additions each create one entry in the 50-operation
history. A redundant addition preserves Redo and avoids a draft-resolution
request. Undo and Redo restore both recorded direct ID sets. Recorded copied
song identities are restored independently of later source changes. Recorded
child reference IDs keep their live behavior. Save and Save As remain the
persistence boundaries.

#### Verification and physical acceptance

All eight Increment 6D physical functional acceptance phases passed on
2026-12-10. The operator verified hierarchical navigation through both
parents of a shared descendant, independent Source mode state, mixed
selection, live inclusion, recursive direct-song copying, atomic cycle
rejection, grouped history, and persistence. After editing a source playlist,
the operator confirmed that the Destination's live contribution followed
the saved source changes while its copied direct song membership stayed
fixed. Ordinary double-click and selection restoration were also accepted.

The administrative assets now use query version 12. JavaScript tests cover
retained edge checks, deleted playlists, transient failures, obsolete reads,
and structured cycle messages alongside the existing selection and history
coverage. The administrative Firefox suite exercises selector styling and
keyboard use, breadcrumb overflow and resizing, navigation in both trail
directions, branch replacement, mode restoration, concurrent edits and
deletion, stale responses, and atomic cycle rejection. Existing coverage
includes a 4,100-song recursive copy through Save. Layout checks include
1280×800, 1920×1080, 2560×1440, and 600×640. The v11 regression record was
741 Python tests, 13 JavaScript files, Ruff, the whitespace check, and all
three established Firefox suites. The v11 4,100-song recursive copy took
90 ms in its synchronous click handler and 270 ms through two animation
frames with the saved resolution already loaded. The test verified the
complete copied ID set after Save. For v12, the complete administrative
Firefox suite, all 13 JavaScript test files, the Python administrative
asset smoke test, Ruff, and the whitespace check passed. The browser suite
used a temporary RAM-backed database.

Final physical acceptance of the v12 navigation and message refinements
completed successfully on 2026-12-10. The operator accepted the underlined
Source mode selectors, text-and-slash breadcrumbs, Up arrow control,
overflow chevrons, retained horizontal scrolling, and Caja-style retained
breadcrumb trails. Navigation and mode-state preservation worked as
intended. Both revised cycle error messages were physically verified,
with no changes to the working composition or membership history.
The temporary acceptance database was removed, and the regular development
database remained untouched.

### 60.14 Advanced Destination controls (Increment 6E)

The **Direct songs** table shows the working composition's direct track
IDs. **Included playlists** retains its own scroll area, established name
order, and individual **Remove Playlist** action. The composition summary
always describes the whole draft. The song controls separately show the
total direct, matching direct, and selected direct song counts.

**Artist**, **Title**, **Directory**, and **Membership** combine with AND.
Both song tables share the Boolean grammar, normalized search metadata, and
directory matching in Section 60.12. Each table has independent filter and
selection state. Original catalog metadata is displayed as stored. Directory
options come from the loaded catalog, use complete relative paths, and
match exact case- and accent-sensitive components and their subtrees.
**Catalog root only** is available when the catalog contains root-level
files. A missing catalog reference remains identifiable by track ID for
repair and does not match a specific directory.

**All direct songs** includes every direct member. **Direct only** requires
that no included playlist contributes the song. **Direct and inherited**
requires a contribution through at least one included playlist. The
Membership column displays **Direct only** or **Direct + inherited** from
the current authoritative draft resolution. Overlapping contributions still
produce one direct row. While current inheritance is being checked or is
unavailable, the column shows that state and filters that depend on it
suspend their results and removal actions. **All direct songs** remains
usable. With zero included playlists the editor knows inheritance is absent
immediately. **Retry count** refreshes both panels and obsolete responses
are ignored. Invalid Artist or Title expressions keep their text and show
field-specific errors with matching results and removal unavailable. Each
song table uses one full-width ERROR box below its filters. Field names
identify each error when both expressions are invalid, and each input keeps
its red border and its own diagnostic association.

**Clear Filters** only clears the Destination filters. **Search help** starts
collapsed, shares the expression and directory reference with Source, and
adds Destination-specific membership and removal guidance. Open help uses
available space above the song table and can scroll. Both song tables place
Artist and Title in the first row and Directory and Membership in the second,
using two equal-width columns. Narrow layouts stack the editor panels.

In v15, Destination is a transparent column with its title and overall
composition summary above two white, lightly bordered sibling panels. The
panels fill the width of the column and are separated by a workspace-colored
gap that matches the gap between Source and Destination. Source retains
its white enclosing panel. Included playlists keeps its removal action and
a bounded scroll area. Direct songs groups the filters, counts, help,
messages, removal actions, and table and takes the remaining height.
Source, Destination, Included playlists, and Direct songs use compact
dark blue heading boxes with white text. Source navigation selectors retain
dark text and an active gold underline. Ordinary actions use gold buttons, and sortable
table headings retain their table appearance and direction indicators.

Artist, Title, and Length use the Source Songs sorting rules and the same
heading design. The initial order is Artist ascending, then Title and exact
track ID. Length sorts numerically and missing values sort last. Click,
Ctrl+click, Shift+click, and Ctrl+Shift+click follow the Source selection
conventions. Arrow keys, Home, End, Shift ranges, and Ctrl+A work within the
song table while text fields retain native shortcuts. Sorting preserves IDs.
Changed results drop hidden selections and anchors. Newly matching and
restored members start unselected.

**Remove Selected** removes one or more explicitly selected matching rows.
It replaces the separate **Remove Song** button in v14. **Remove All Matching**
removes every currently matching direct song, including unselected rows and
rows outside the viewport. With filters cleared, its scope is all direct
songs. These immediate draft edits use the standard gold actions and
require no confirmation. Feedback counts direct memberships removed.
Included playlists, catalog tracks, and media files remain intact. A song
can remain in the resolved composition through an included playlist.
Destination double-click follows ordinary selection and performs no removal.

Each changing action records one entry in the existing 50-operation
membership history and uses one authoritative resolution lifecycle.
Undo and Redo replay the recorded direct and included-playlist sets without
reapplying any filter or restoring selection. An empty operation preserves
Redo. Source and Destination reconcile separately after membership changes
and use the same draft resolution. The Source Playlists browser continues
to show saved source membership. Display state leaves dirty state and
history alone. Save and Save As remain the persistence boundaries.

#### Verification and physical acceptance

The JavaScript suite covers missing catalog metadata and shared inheritance
classification alongside the established parser, sort, selection, and
history tests. The live Firefox suite covers the new filters, exact IDs,
sorting and selection, held and failed draft responses, overlapping
inheritance, removal, and exact saved membership after a large Redo. It
also saves and reopens a playlist with only child references and an empty
composition. Layout checks cover 1280×800, 1920×1080, 2560×1440, and 600×640
with both long song and included-playlist lists.

A headless Firefox sample at 1280×800 used a RAM-backed fixture with 4,100
direct songs and a child contributing 3,000 of them. Times in milliseconds
for the event handler and through two animation frames were 61/220 for
live Boolean filtering, 70/305 for Artist sort, 72/302 for Title sort,
82/351 for Length sort, and 23/97 for Ctrl+A. Removing all 4,100 selected
songs took 63/69 and undoing the removal took 93/362. Removing the 3,025
filtered matches took 43/50, Undo took 71/280, and Redo took 65/135.
Restoring and sorting thousands of rows carried the largest rendering costs.
The measurement covers browser interaction and does not wait for the
authoritative HTTP resolution. Both song tables reuse normalized catalog
metadata and retain ordinary table rendering.

The v13 automated verification passed 741 Python tests, 105 JavaScript tests
across 13 files, Ruff, the whitespace check, and all three established
Firefox suites.

The v14 administrative Firefox suite passed at all four representative
viewport sizes, including simultaneous syntax errors in both song tables,
help and scrolling, and the 4,100-song persistence workflows. All 105
JavaScript tests, the Python administrative asset smoke test, Ruff, and
the whitespace check also passed.

All eight physical functional acceptance phases passed on 2026-12-10.
The operator verified Boolean and directory filtering, inheritance indicators
and membership filters, sorting, desktop selection, independent panel state,
individual and grouped removal without confirmation, inherited membership
surviving direct removal, and synchronization through repeated Undo and Redo.
The operator removed 627 filtered songs, changed filters and sorting, and
verified that Redo replayed the recorded removal. Save and reopen preserved
the resulting 3,474 direct songs. The operator removed and restored all
3,474, then verified persistence by saving and reopening a child-only
composition. Responsiveness was reported as excellent. The 4,101-song
Acceptance Bulk editor opened in subjectively less than one second.

Physical review accepted the v14 structural heading styling, two-by-two
filter layout, consolidated syntax errors, simplified removal controls,
and Search help behavior. Final physical acceptance of the v15 Destination
layout completed successfully on 2026-12-10. The operator accepted the
transparent Destination container, separate white membership panels, and
workspace-colored separation. Direct songs table scrolling and expanded
and collapsed Search help behavior were physically verified.
The temporary acceptance database was removed, and the regular development
database remained untouched.
The v15 administrative Firefox suite passed at all four established viewport
sizes, including the sibling panel spacing and the 4,100-song workflows.
All 105 JavaScript tests, the Python administrative asset smoke test, Ruff,
and the whitespace check also passed.
Resolved-song inspection, detailed provenance visualization, and Administrative
Song Preview were planned at the end of Increment 6E.

### 60.15 Integrated playlist editor verification (Increment 6F)

Verification started on `master` at `2e8737d` with administrative assets v15
and Alembic head `0008_playlist_inclusions`. The existing regression baseline
was 741 Python tests and 105 JavaScript cases across 13 files.

Both song grids use the same query, directory, sorting, and selection
implementation with independent table state. The editor owns one working
composition and one membership history per session. One authoritative draft
resolution feeds the summary and both song grids. A successful mixed-add
validation supplies that result directly. Saved Source navigation and its
recursive-copy input use separate saved reads. Draft tickets, Source navigation
identities, and write guards cover requests that complete after a newer
operation, mode switch, or editor closure. The page installs its persistent
editor controls once and removes the unload guard after a clean return.
The route smoke tests and the static import graph verify the administrative
asset version.

The 4,100-track workflow reproduced a scroll offset carrying over into a
reopened editor. Firefox retained the previous position because the editor
reset the tables while the workspace was hidden. The editor now resets
Source Songs, Destination Direct songs, and Included playlists after the
workspace becomes visible. Source mode switches still restore the browsing
position within the current session. The browser suite covers both behaviors.
The static asset references advance together to v16 for this fix.

The administrative Firefox suite now constructs a playlist from an empty
draft. It combines Boolean Artist and Title search, directory selection,
selected and matching-song additions, a double-click addition, nested Source
navigation, live child references, one mixed addition, and recursive copying.
Both grids use active membership filters as a song becomes direct and then
inherited-only again. Removing overlapping children, removing selected and
filtered direct memberships, and replaying grouped history verify exact
request and row identities, including adjacent IDs above JavaScript's safe
integer range. The sequence checks one resolution per changing operation,
metadata and exact membership on reopen, reset table state and history, and
management and gameplay discovery counts. A concurrent child edit changes
resolution without invalidating the parent's saved fingerprint or removing
the songs it copied. Held draft and saved Source responses leave the next
new editor's composition and navigation intact when delivered after closure.

The 4,100-track Firefox workflow now combines a recursive Source copy and a
filtered Destination removal before the first Save. It replays both groups
after changing the Destination filter, checks selection reconciliation and
the exact remaining IDs, and reopens the saved result. A headless Firefox
sample measured the recursive copy at 92 ms in the handler and 339 ms
through two animation frames, excluding authoritative HTTP resolution.
Existing recovery tests cover repeated conflicts during confirmed overwrite,
deletion and Save As recovery, uncertain writes and Check saved state,
transient and invalidated Source paths, obsolete draft responses, and atomic
rejection of mixed cycle proposals. Existing lifecycle tests cover dirty
Cancel with both dialog choices, clean Cancel after Undo, Edit, Save As, and
successive editor sessions.

The live gameplay lifecycle suite builds its overlapping media-backed root
through the administrative editor before preparing and playing the deck.
It verifies current discovery and preservation of the already prepared deck
after a constituent edit. The existing controller and HTTP/WebSocket suites
also verify exact deck deduplication, explicit re-preparation, media and
duration eligibility, and completed-history isolation.

The administrative Firefox layout checks cover 1280×800, 1920×1080,
2560×1440, and 600×640. They check structural headings, separate Destination
panels, filter layout and full-width diagnostics, operational message styles,
button and navigation conventions, keyboard behavior, grid focus, and
native text shortcuts. Repeated sessions exercise action counts, scroll
restoration, and unload guard cleanup. Browser heap usage and assistive
technology were outside automated measurement.

#### Regression results

The full Python suite passed all 741 tests. The Node suite passed all 13
files, with 105 individual cases confirmed using the runner's in-process
mode. Ruff and the Git whitespace check passed. The administrative Firefox
suite passed all four viewport checks and the integrated construction,
recovery, and 4,100-track workflows. Production UI Firefox checks passed
at 1280×800 and 360×640. The live Firefox lifecycle suite
passed across three browser contexts and a server restart, including the
cross-game name collision and rejoin checks.

The default sandbox could not write the standard uv cache or open local
sockets. Verification used a writable cached dependency set, local socket
access for the live tests, and isolated RAM-backed fixture directories.
The initial v15 Firefox run reproduced the scroll defect. An intermediate
v16 run stopped in the delayed-response test when Firefox's Playwright
interception reported that a held route was already handled. The test now
keeps both interceptors installed through response delivery.
The development database and its backup retained their original SHA-256
checksums.

#### Recommended physical acceptance

Use one isolated catalog with about six stored tracks, including at least
two playable files long enough for the configured round, a nested directory,
a similarly named sibling directory, and titles suitable for Boolean
filtering. Seed two child playlists with an overlapping song and a parent
Source playlist with those children and a direct song. Create the acceptance
Destination and its copy through the interface.

1. Start a new Destination. Filter Source Songs by Artist, Title, and
   Directory and add selected and matching rows. Browse the saved hierarchy,
   add one child live, and select the other child with a direct song as a
   mixed addition. Check both panes and the retained trail after switching
   modes.
2. Use membership filters while making an inherited song direct. Remove
   selected direct songs, the matches for a filter, and an included child.
   Undo across the different operations, change the filter, and Redo.
   Keep at least one child included. Save and reopen to verify metadata,
   memberships, and management counts with fresh history.
3. Copy the saved Source's recursive songs into a working composition and
   Save As. Edit a constituent to remove a copied song and add an uncopied
   song. Reopen the playlists and verify that the live reference contributes
   the new song and the copied direct membership persists. Compare gameplay
   discovery with management and explicitly prepare a fresh deck if the
   fixture media is available.
4. Make a temporary edit, choose Cancel in the discard dialog, and verify
   the retained filter, selection, and history. Then discard and open
   another playlist or start a new one. In a separate clean session undo an
   edit back to the saved composition and close without a discard prompt.

All five physical integration acceptance phases passed on 2026-12-10.
Using an isolated copy of the development catalog, the operator verified
composite playlist construction through both Source modes, mixed membership
addition, selected and filtered removal, grouped Undo and Redo, persistence,
and fresh editor history upon reopening.

Recursive song copying and Save As preserved independent direct membership
while live references propagated subsequent constituent changes.

Editor lifecycle testing verified dirty Cancel, continued editing after
canceling the discard dialog, discarded changes, clean closure after Undo,
and new-session state isolation. The v16 scroll-position correction was
physically accepted, including within-session Source scroll restoration
and scroll reset upon reopening an editor.

Gameplay integration verified that a constituent edit increased the
available resolved composition from six to seven songs without altering
the existing six-song prepared deck. Explicit re-preparation produced
a seven-song deck, and actual song playback succeeded.

No additional defects were discovered during physical acceptance.
The temporary acceptance database was removed, and the regular development
database remained untouched.

### 60.16 Resolved-song inspection (Increment 7)

Administrative assets v18 provide a gold **View Resolved Songs** action
for the selected playlist in management and for the overall Destination
composition in the editor. The actions share a native modal with a compact
dark blue title, gold Close control, authoritative composition summary,
filters, counts, Clear Filters, expandable Search help, and an independently
scrolling song grid. At viewport widths of at least 1,000 CSS pixels, the
viewer filters share a single row in a 3:3:2:2 ratio. Narrower views use the
two-by-two layout. Consolidated syntax errors span all columns. The editor's
Source and Destination filters retain their accepted layouts. An unnamed draft is titled
**Resolved Songs — Unnamed Playlist**. A corrupt saved playlist can be
selected for inspection so the authoritative error is visible in the modal.

On each open, management reads `GET /api/admin/playlists/{playlist_id}/resolved`.
Destination POSTs a snapshot of the working direct track and child IDs to
`/api/admin/playlists/resolve-draft` using the existing draft identity rules.
A new draft has no persistent ID. A draft retained after the editor learns
its saved destination was deleted uses the new-draft identity, as it does
for other draft resolution. Both paths use the existing recursive resolver.
The browser preserves exact track IDs, rejects duplicate identities in a
resolution response, and retains the original direct-membership flags,
immediate child IDs, and child summaries for Increment 8.

The grid reuses administrative row rendering, sorting, selection, search
syntax diagnostics, physical directory choices, and Search help. It shows
Artist, Title, Length, and Status. Natural textual ordering uses numeric
collation within names and titles, with case and accents ignored. Length
sorts numerically, missing values sort last, and exact track ID breaks
remaining ties. Ascending Status starts with available and metadata review,
then unknown, disabled, invalid, inaccessible, and missing. The most severe
recorded media condition determines the sort position for a song with more
than one condition, and the cell lists the applicable conditions. Artist,
Title, Directory, and Status combine with AND. Invalid Boolean input
shows consolidated field-specific errors and an unavailable matching count.
Selection survives sorting and intersects with each new valid result.
Keyboard ranges and Ctrl+A operate on the matching rows. Activation has no
membership or playback action.

Resolved membership is the recursive union of stored references. It includes
disabled tracks and tracks with recorded problems. **Available** in the
viewer means enabled with recorded `valid` media status and no recorded
media problem. A valid record with metadata-only problems can still match
Available. Media states `missing`, `unreadable`, and `invalid`, and the
corresponding stored `file_missing`, `file_unreadable`, and `invalid_mp3`
problem codes, produce Missing, Inaccessible, or Invalid MP3 labels. Stored
problem messages are visible in the Status cell. Disabled and Media problems
may both match the same song. An unrecognized or absent media state without
a known media problem is shown as Availability unknown. Catalog status
reflects prior inspection. Gameplay eligibility is evaluated separately when
preparing a deck, using catalog health and the configured playback rules.

The modal isolates interaction, starts focus on Close, restores focus to the
launch button, and handles Escape independently of editor discard. It starts
each opening with fresh filters, sort, selection, and scroll. The resolution
request has its own session identity. Closing invalidates that identity, so
late success or failure is ignored even after switching entry points. A
failed resolution shows no membership rows and can be retried in place.
Viewer operations leave the editor and management models alone and do not
perform playlist or catalog writes, create history entries, check media
files, or prepare a deck.

#### Verification and physical acceptance

Work started from `master` at `9a7ae37` with administrative assets v16
and Alembic head `0008_playlist_inclusions`. The Python suite passed all
741 tests. The Node suite passed all 14 files, with 108 individual cases
confirmed in in-process mode. Ruff and the Git whitespace check passed.
Production UI Firefox passed at 1280×800 and 360×640. The live lifecycle
suite passed across three browser contexts and a server restart, including
the cross-game name collision and rejoin checks.

The complete administrative Firefox suite passed. Its viewer regressions
exercise nested and overlapping contributions,
tracks with IDs above JavaScript's safe integer range, empty and unsaved
compositions, catalog statuses, combined filters and syntax errors,
desktop keyboard selection, state preservation, corruption and concurrent
deletion, retries, and stale responses between viewer sessions. The bulk
fixture exercises the viewer at 1280×800, 1920×1080, 2560×1440, and 600×640.
Opening a 4,100-song saved composition through ready rows took 693–889 ms
across the four viewports. Closing took 673–753 ms. These wall times include
Playwright interactions and assertions. At 1280×800, synchronous handler
times and elapsed times through two animation frames were 63/213 ms for a
Boolean filter, 38/49 ms for Directory, 3/24 ms for Status, 88/303 ms for
Clear Filters, 87/304 ms for Status sort, 13/72 ms for Ctrl+A, and
0/97 ms and 0/69 ms (rounded) for opening and closing Search help. The automation
checked keyboard focus and layout. Physical assistive-technology review
remains outside this automated coverage.

The default sandbox denied local sockets, and the online dependency lookup
could not resolve DNS. Verification used the cached locked dependencies
offline, local loopback access, and isolated RAM-backed databases.
The development database and its backup retained their original SHA-256
checksums.

#### v17 physical acceptance and v18 refinements

The operator passed all six v17 functional acceptance phases. These covered
saved resolution and recursive deduplication, catalog statuses and overlapping
filters, Boolean search and desktop selection, empty and unsaved drafts,
editor state and membership history, and large compositions with fresh
viewer sessions. The 4,101-song view opened in less than one second. Other
tested interactions also took less than one second and often felt faster than
half a second. Selecting all 4,101 songs, filtering to 67, and clearing the
filter left those 67 songs selected.

Firefox restored actual focus to the launch button after Escape from both
management and Destination. After a pointer launch the button had focus
without matching `:focus-visible`. After a keyboard launch it matched
`:focus-visible` and showed the established outline. Tab continued from the
launch button. This matches Firefox's focus indication behavior. The focus
implementation and styles are unchanged.

The operator confirmed independent scrolling at 600×640. At the additional
640×480 viewport, Firefox reproduced the reported v17 behavior. A 175-pixel
wheel gesture over the rows moved the modal body by 175 pixels and left the
table's scroll offset at zero. The short-height minimum-content rule let the
song pane grow to the full height of its rows. In v18 the song pane takes the
remaining height, with outer scrolling reserved for exceptionally short
views. Expanded Search help uses the available height and can displace the
table. Help scrolls internally when its content exceeds that space. Closing
help restores the table's height and preserves filters, sort, and selection.

The complete v18 administrative Firefox suite passed. Viewer checks passed
at the four established viewports and
at 640×480. Tests use actual wheel and Page Down input, verify sticky
headings and stationary controls, and exercise Search help with short and
long content. The 4,100-song viewer opened in 709–1,009 ms in the full-suite
run across the five sizes, including Playwright interactions and assertions.
The JavaScript suite passed all 14 files and 108 individual cases. The
Python administrative asset smoke test, Ruff, and Git whitespace check
passed.

Final physical acceptance of the v18 refinements completed successfully
on 2026-12-10. The operator accepted the single-row desktop filter proportions
and verified full-width consolidated syntax errors. Expanded Search help
occupied only the vertical space required by its content, and collapsing
help restored the song table to its original dimensions.

Independent song-table scrolling was physically verified at both 600×640
and 640×480, with the two-by-two filter arrangement, filter controls, and
column headings remaining stationary. The existing two-by-two Source and
Destination editor filter arrangements were also verified.

All six functional acceptance phases and the final presentation refinements
are accepted. No outstanding defects were identified. The temporary
acceptance database was removed, and the regular development database
remained untouched.

Increment 8 adds detailed membership provenance and the child-playlist
color legend. Administrative Song Preview follows as a separate increment.


### 60.17 Detailed membership provenance (Increment 8)

Administrative assets v19 add a rightmost, non-sortable **Membership** column
to the resolved-song viewer. Saved playlists and unsaved working compositions
use the same read-only viewer, with fresh authoritative resolution on open.
The viewer uses the response's direct-track flag, immediate child IDs per
track, and child summaries. It preserves exact track and playlist identities.
A descendant's contribution is attributed to its immediate child in the
inspected composition. Multiple paths through one child count once for that
child. Direct membership and all contributing children may appear together.

The table and legend share solid unnumbered circles, 14 CSS pixels in
diameter including a 1-pixel dark border, with a 4-pixel gap. CSS custom
properties control diameter and gap. The column targets 15% of the table
width, bounded by 6.5rem and 12rem. Dots center vertically and wrap into
additional lines as needed. The gray direct dot (#808080) comes first.
Decision 115 gives child entries natural name order, ignoring case and
accents, with exact playlist ID as the tie-breaker. The centralized child
palette cycles in this order.

| Order | Color | Value |
| --- | --- | --- |
| 1 | Red | `#F00000` |
| 2 | Blue | `#0055FF` |
| 3 | Green | `#00B000` |
| 4 | Yellow | `#FFDF00` |
| 5 | Violet | `#8500D0` |
| 6 | Orange | `#FF8000` |
| 7 | Cyan | `#00DCE8` |
| 8 | Black | `#151515` |
| 9 | Pink | `#FF87AC` |
| 10 | Dark green | `#006030` |
| 11 | White | `#FFFFFF` |
| 12 | Brown | `#854214` |
| 13 | Magenta | `#F000C8` |
| 14 | Light blue | `#80BFFF` |
| 15 | Maroon | `#800020` |

The lightly bordered legend follows the filters and matching count. Entries
wrap, and the legend scrolls internally when its viewport-relative height
limit is reached. Long names can break within an entry. At viewport heights
up to 500 CSS pixels, expanded Search help uses tighter vertical spacing so
short help content can leave more room for the table. The legend lists direct
membership and every immediate child, including zero counts. Each count
represents unique resolved songs contributed by that source over the full
response. Overlap can make the sum greater than the unique resolved total.
Colors and counts are local to the viewer session and remain stable through
filtering, sorting, selection, and Search help.

Each dot's native hover title gives its full source name. A row's accessible
description lists all its sources in display order. With a row focused,
press **I** to reveal or hide the names in the cell. Moving focus collapses
the text. Dots retain ordinary row selection and add no Tab stops. Search
help explains the provenance, keyboard inspection, and overlapping counts.
Interactive legend filtering is deferred. The four filters, accepted table
scrolling and headings, and editor song-table presentation are preserved.
Administrative Song Preview is covered in Section 60.18.

#### Verification

Work started on clean `master` at `17e3cdf` with administrative assets
v18 and Alembic head `0008_playlist_inclusions`. The locked Python suite
passed all 741 tests. Node passed all 14 files and 110 individual cases,
including the two new provenance tests. Ruff and the Git whitespace check
passed. Production UI Firefox passed at 1280×800 and 360×640. The live
lifecycle suite passed across three browser contexts and a server restart,
including the cross-game name collision and rejoin checks. The development
database and its backup retained their original SHA-256 checksums.

The complete administrative Firefox suite passed. The viewer passed at
1280×800, 1920×1080, 2560×1440, 600×640, and 640×480. Coverage includes
saved and working compositions, nested and overlapping sources, exact
identities, hover and keyboard descriptions, zero counts, reused colors,
wrapped rows, and independent legend and table scrolling. At 640×480, the
4,100-song fixture left 87 pixels for the song table when the short help
reference fit. The full reference scrolled internally.

In the complete run, which overlapped with the Python suite, the large
viewer opened in 1,126–1,969 ms and closed in 843–1,320 ms across the five
sizes. These wall times include Playwright actions and assertions. At
1280×800, elapsed times through two animation frames were 591 ms for a
Boolean filter, 95 ms for Directory, 20 ms for Status, 711 ms for Clear
Filters, 903 ms for Status sort, and 196 ms for Ctrl+A.

A separate viewer-only run of the same size passed at all five viewports.
Opening took 998–1,325 ms and closing took 744–811 ms. At 1280×800,
elapsed times through two animation frames were 313 ms for a Boolean filter,
62 ms for Directory, 25 ms for Status, 506 ms for Clear Filters, 84 ms for
Status sort, 77 ms for Ctrl+A, and 121/136 ms for opening and closing help.

The default sandbox denied loopback sockets. The browser runs used local
loopback access, cached offline dependencies, and disposable RAM-backed
directories for test databases. The matching Firefox build was available
in the existing local Playwright browser cache outside the default browser
path.

#### Operator physical acceptance

Use an isolated acceptance database. The administrative browser suite
defines both fixtures below and a separate 4,100-song composition.

1. Open **Inspect Root**. It directly contains the shared track and includes
   **Inspect Left** and **Inspect Right**. Right also includes Left and
   directly contains the shared track. Expect five unique tracks and legend
   counts of 1 direct, 3 Left, and 5 Right. The shared track shows three dots.
   Inspect a shared row by hover and with **I**, then filter, sort, and open
   Search help to confirm that colors and counts stay stable. Open the same
   composition from Destination after an unsaved edit and check provenance
   and editor-state preservation. Also inspect a flat or empty draft.
2. Open **Inspect Wide Palette**, with 32 immediate children named
   **Palette 00** through **Palette 31** plus a long suffix. The first 31
   contribute the same directly included track. The last is empty. Check
   all 32 dots, palette reuse with distinct hover names, natural row
   wrapping, and the zero entry at the end of the scrollable legend.
3. Evaluate dot size, differentiation, Membership column width, ordinary
   row spacing, and overall visual balance at 1280×800, 1920×1080,
   2560×1440, 600×640, and 640×480. At the two smaller sizes, verify
   Close, filter controls, independent table scrolling, sticky headings,
   and expanded Search help. Repeat filter, sort, selection, and open/close
   interactions on the 4,100-song composition.

#### v19 physical acceptance and v20 refinements

All six v19 functional physical acceptance phases passed. The operator
accepted immediate-child attribution, saved and unsaved inspection, the
14-pixel solid unnumbered dots with dark borders and 4-pixel spacing, the
gray direct dot, the 15-color palette and assignment order, and the legend
counts and ordering. Hover titles and the **I** keyboard inspection passed,
including palette reuse. Responsive layouts and large-composition
inspection also passed. The 4,101-song viewer opened in about one second or
less. Sorting took about one second and sometimes slightly longer. Other
interactions remained responsive. The operator accepted the slight slowdown
relative to Increment 7.

Administrative assets v20 give only the resolved grid a fixed table layout.
The v19 automatic table layout treated the Membership heading's clamp as a
width hint and resolved competing content sizes across rows. The dot
collections and expanded provenance could widen that column, and other
columns could squeeze its heading. The fixed layout reserves 140 CSS pixels
of content plus cell padding at desktop widths. The stress row wraps to
four lines of eight dots. Below 620 CSS pixels, the column allows seven
dots per line. The heading stays on one line. The Length and Status columns
have their own widths, and Artist and Title share the remaining room.
Expanded names wrap within the cell and increase only the affected row's
height.

The legend grows naturally up to 11rem on tall displays, about twice the
v19 cap. The cap decreases at shorter heights and internal scrolling
remains available. The resolved dialog's presence locks document scrolling,
with scroll chaining contained inside the dialog. Closing the viewer
releases the document lock. The isolated scroll regions continue to scroll
independently during inspection. In Firefox with the v19 stylesheet, a
420-pixel wheel gesture at the bottom of Search help moved the underlying
listing page by 420 pixels. With v20, wheel input at the table, legend, and
help boundaries, over short help, and over Close preserved the scroll
positions for both launch points.

The Playlists workspace heading displays the count from the last successful
authoritative listing, including rows with integrity errors. An initial
failure leaves the heading uncounted. A failed refresh retains the previous
count and shows that the listing could not be refreshed. The workflow's
existing refreshes after creation, Save As, and deletion update the count.
The previous listing had no vertical size constraint, so its rows expanded
the document and carried the workspace controls off-screen. At heights of
at least 420 CSS pixels the listing fits the remaining workspace, with
independent row scrolling and sticky headings. The toolbar and operational
messages stay above it. Below that height, the workspace can scroll as a
whole.

The complete v20 administrative Firefox regression passed at 1280×800,
1920×1080, 2560×1440, 600×640, and 640×480. It also exercised the management
document-scroll fallback at 640×400. The 4,100-song viewer opened in
1,776–2,083 ms across the five sizes, including Playwright actions and
assertions. At 1280×800, status sorting took 192 ms synchronously and
478 ms through two animation frames. The JavaScript suite passed all
14 files and 110 cases. The Python administrative asset smoke test, Ruff,
and Git whitespace checks passed. Firefox and the Python smoke test used
isolated RAM-backed databases.

#### v20 physical acceptance and v21 final provenance presentation

All v20 physical checks passed. The operator accepted the fixed Membership
column, four lines of eight dots in the desktop stress test, the expanded
legend height, modal wheel isolation, the playlist count, independent
management-table scrolling, and the reduced viewport layouts.

The operator approved removing inline textual provenance expansion because
songs with many contributing playlists produced excessively tall rows and
difficult-to-read text. Administrative assets v21 remove the **I** shortcut,
inline expansion, and shortcut instructions in Search help. Rows retain
their complete accessible descriptions, and each dot retains its individual
hover title. The accepted v20 layouts and scrolling behavior carry forward.

The administrative Firefox regression passed at all five established
viewport sizes. The 32-dot stress test confirmed that pressing **I** leaves
row height and column widths unchanged, while accessible descriptions and
hover titles remain complete. The JavaScript suite (14 files, 110 cases),
administrative asset smoke test, Ruff, and Git whitespace checks passed.

Final physical acceptance of v21 completed successfully on 2026-12-11.
The operator verified four lines of eight membership dots in the desktop
stress test, removal of the I shortcut and inline expansion, preservation
of individual dot hover descriptions, and the revised Search help.

All six functional acceptance phases, the v20 presentation and usability
refinements, and the final v21 provenance presentation are accepted.
No outstanding defects were identified. The temporary acceptance database
was removed, and the regular development database remained untouched.

Increment 8 completes the composite playlist development sequence.

### 60.18 Administrative Song Preview (Increment 9)

The operator physically accepted the disposable popup proof of concept in
Firefox on Ubuntu 22.04 with MATE. It verified a compact independent window,
desktop positioning, standard Alt+Tab and taskbar navigation, named-window
reuse, position retention, updates without stealing focus, and recreation
after manual closure. Production uses that architecture with administrative
assets v22. Alembic remains at `0008_playlist_inclusions`.

**Preview Song** is available in Source Songs, Source Playlists when browsing
individual songs, Destination Direct songs, and the Resolved Songs viewer
opened from either the editor or playlist management. The action requires
exactly one selected song with a valid catalog record. Selection and
double-click keep their existing behavior. Preview leaves editor and viewer
state, membership, and Undo and Redo history intact. The Resolved Songs
header truncates long titles visually when space is tight. The complete
title remains available to assistive technology and on hover, and the
header keeps its height for the existing scroll layout.

The action synchronously opens `/admin/preview` in a named popup with an
initial 440×220 content area. Each administrative document generates its own
window name. The popup announces readiness over same-origin `postMessage`.
Both sides verify the sending window, origin, and message type. The player
also checks the request sequence, decimal track ID, and display fields.
The latest request wins. An open popup receives new songs without another
window-open call, resize, reposition, or focus request. If the popup was
closed, the next request opens a new one. A blocked popup shows an
administrative message beside the action.

The player loads a fresh HTML audio element for each requested song and
retires the previous element and its listeners. It uses the browser's actual
media duration, elapsed position, and playback events. Play and Pause share a
button. Stop pauses and resets the position to zero. Natural completion
leaves the song available for replay. Browser autoplay restrictions are
reported in the player and the operator can press Play. File, format, and
network failures are reported locally. The preview volume starts at 70% and
is stored in browser-local storage under `wst-admin-preview-volume`. Mute
keeps the volume setting intact. When storage is unavailable the current
window still supports volume changes.

The popup belongs to the administrative document. It keeps playing across
Source navigation, Resolved Songs viewer transitions, edits, saves, discards,
and returns to playlist management. The originating page closes its popup
on `pagehide`. The player also checks that the originating administrative
document is still accessible and stops and closes if it loses that owner.
The existing unsaved-changes prompt still applies to leaving the editor or
originating tab. Focus and visibility changes do not end the session.
The browser and window manager control desktop placement, focus, and stacking.
Abrupt process termination and browser event or timer suspension can prevent
or delay lifecycle callbacks. Headless Firefox verifies window creation,
reuse and application lifecycle but cannot verify desktop focus, window
position, taskbar behavior, or audible speaker output.

`GET /api/admin/catalog/{track_id}/media` and its matching HEAD request are
read-only and use the existing trusted-LAN administrative access model.
The server resolves the exact SQLite track ID, releases its catalog session,
and validates the stored relative path with the shared music-root
containment and readable regular-file checks. It accepts audio content
types and emits `nosniff` and `no-store` for successful media. The framework
streams files and handles byte ranges, including `206 Partial Content`,
malformed-range `400`, and unsatisfiable-range `416` responses with the
file length in `Content-Range`. Failed track or file lookup uses structured
administrative errors. Delivery assumes the configured music tree is under
operator control. File removal or replacement between validation and streaming
can interrupt playback and is handled as a media failure by the player.

Disabled tracks and historical media or metadata problems remain eligible
for audition. The route checks the current file and the browser decodes it.
No scan, catalog repair, metadata refresh, membership update, or preferences
write occurs on the server. Preview uses no gameplay audio capability, deck,
round settings, event queue, game session, or scoring path. It sends audio
only to the requesting administrative popup.

Verification started on clean `master` at `6b96e05`, with administrative
assets v21, 741 Python tests, and 110 JavaScript cases over 14 files.
The Increment 9 Python suite passed 761 tests. JavaScript passed 114 cases
over 15 files. Ruff and Git whitespace checks passed. All three Firefox
suites passed: the administrative suite, including the five-viewport
resolved viewer regression, the production UI suite, and the live lifecycle
suite. The administrative preview checks used generated WAV files to verify
audio position and duration, controls,
autoplay and media error recovery, rapid replacement, volume persistence,
editor/viewer transitions, and window cleanup with a separate live game
in the lobby. All regression data used isolated temporary fixtures.

#### Production physical acceptance

Production physical acceptance of administrative assets v22 completed
successfully on 2026-12-11 using the operator's Firefox browser, MATE
desktop environment, existing MP3 files, and an isolated acceptance
database upgraded to `0008_playlist_inclusions`.

All eight physical acceptance phases passed:

1. Initial audible playback, player presentation, and selection independence.
2. Playback controls, seeking in both directions, paused seeking, Stop,
   mute, volume adjustment, natural completion, and replay.
3. Desktop positioning, Alt+Tab and taskbar navigation, popup reuse without
   focus or position changes, volume persistence across window recreation,
   and rapid song replacement.
4. All four preview entry points, including both resolved viewer launch
   contexts, and selection-dependent action enablement.
5. Playback continuity through editor operations, Source navigation,
   resolved viewer entry and exit, discarded changes, playlist management,
   and opening another editor. Editor state and Undo/Redo behavior remained
   intact.
6. Successful playback of disabled and historically missing catalog tracks
   with accessible media, correct failure handling for a genuinely missing
   file reference, recovery with a playable track, and preservation of
   recorded catalog statuses.
7. Bidirectional independence between administrative preview and gameplay,
   including simultaneous audible playback, independent playback controls,
   round progression, and game-ending sound effects.
8. Player cleanup when the originating administrative tab closes or
   navigates away, successful subsequent player creation, and independent
   player ownership and cleanup across two administrative tabs.

Firefox required manual Play authorization for the first song in each
newly created player window. The standard warning message correctly
explained this condition, and subsequent requests within that window
started automatically. This behavior was accepted.

Window position was retained during reuse but not across manual closure
and recreation. Persistent desktop positioning across window lifetimes
was not a requirement and no change was requested.

Popup-blocked handling was accepted on the basis of automated regression
coverage rather than physical reproduction. Browser security settings
were not changed for acceptance testing.

The operator accepted the player presentation and missing-media error
presentation without requesting refinements. No corrective implementation
iterations were necessary following physical acceptance, and no outstanding
defects were identified.

The temporary acceptance database was removed. The regular development
database and actual music files were not modified during acceptance.

### Deferred player-facing button harmonization

Decision 118 in Section 68 supersedes the historical proposal below to
harmonize player-facing messages with Administration. The button review
proceeds under the revised Assignment B scope.

After the current playlist administration development sequence, replace
the player-facing primary and secondary action-button styles with the
standard gold action-button convention established for administration,
including consistent hover, pressed, disabled, and keyboard-focus states.

Evaluate red buttons for destructive player-facing actions individually,
subject to operator visual approval. Preserve existing gameplay behavior.
This is a deferred visual refinement, not part of the current playlist
administration implementation sequence.

During pre-v1.0.0 production-readiness polishing, also review player-facing
informational, success, warning, and error messages. Harmonize them with the
administrative INFO, SUCCESS, WARNING, and ERROR presentation where
appropriate. The operator specifically approved the administrative message
presentation during Assignment B physical review.

## 61. Catalog Administration (v0.3.0)

### 61.1 Release baseline and design status

Catalog Administration Increments 0, 1, 2A, and 2B are complete and accepted.
Sections 61.3, 61.4, and 61.6 record removal of the track flag, fingerprint
uniqueness, and Catalog Problems persistence. Section 61.5 records the
approved reconciliation engine design completed in Increment 3A.
Increment 3B implements Discovery, Increment 3C implements foundational
Analysis, Increment 3D completes pure Analysis, and Increment 3E implements
atomic Database Update. Increments 3F and 3G provide the public synchronous
operation and integrated verification. Increment 4 provides server-managed
execution, cancellation, and administrative HTTP status under Section 61.9.
Section 61.16 tracks implementation and acceptance, and Section 61.17 lists
deferred decisions.
Section 60 records the accepted v0.2.0 playlist workflows.

The Increment 3A starting checkout was clean on `master` at `ef72188`
(Implement Catalog Problems persistence), matching `origin/master`.
At that checkpoint the application version was v0.2.0, administrative assets
were v23, and the repository Alembic head was `0011_catalog_problems`. The
recorded regression baseline was 902 passing Python tests and 114 passing
JavaScript cases across 15 files. All three Firefox suites passed during
Increment 1.

At v0.2.0, `/admin` has one destination, **Playlists**, with stored catalog
reads and independent administrative preview. Startup upgrades SQLite.
Operators can use the Python `scan_music_library()` and `import_tracks()`
helpers. Import inserts rows, including inspection failures, and rejects
duplicate relative paths for the whole batch. It performs no reconciliation
or recording-fingerprint uniqueness check. Track diagnostics live in
per-track JSON and cannot represent problems for paths without track rows.
There is no persistent general Catalog Problems collection, Catalog workspace,
or server-managed reconciliation or rebuild.

The v0.2.0 `enabled` flag was initialized from inspection results and used
by the persistence model, gameplay eligibility checks, administrative read
contracts, diagnostic displays, and the resolved-song viewer's Status filter.
The v0.2.0 administrative HTTP API exposed the flag in catalog and
resolved-track data without a mutation endpoint. Administrative preview
checked current file accessibility independently of the flag and stored
diagnostics.

The initial-import scanner uses `os.walk` without an error callback, which
can omit an inaccessible subtree. Reconciliation Discovery must surface
traversal failures and follow the enumeration, ordering, and filesystem
boundary requirements in Section 61.5.

The earlier idea of a rebuild that preserves track identities and playlists
is superseded by the destructive rebuild in Section 61.15. Routine
reconciliation preserves identities and memberships, incorporates new files,
and supersedes a separate **Scan for New Songs** operation. Manual track
disabling is superseded as a product requirement. The released interfaces and
physical acceptance records remain the reference for existing behavior.

### 61.2 Maintenance boundary and operations

WST manages the catalog. The maintainer is solely responsible for the
physical music collection and uses external tools to make corrections.
WST must never create, rename, move, or delete physical music files, change
their directory structure, edit embedded metadata or ID3 tags, or provide
database-only artist or title overrides. The configured music root may be
read-only. Track paths remain relative to that root (Section 5).

Extract metadata by strictly parsing the filename using Section 6's
`Artist - Title` convention. If that fails to produce both usable fields,
read embedded metadata. Report a metadata problem if neither source supplies
both fields. The maintainer runs Reconcile Catalog after external changes
to the physical library so stored inspection facts reflect those changes.
Gameplay's live file and media checks safeguard playback. Reconciliation
is the operation that refreshes stored eligibility facts.

Provide exactly two comprehensive maintenance operations, **Reconcile Catalog**
and **Rebuild Catalog**. Discover and import new files as part of reconciliation.
The maintainer explicitly initiates maintenance. There is no startup
reconciliation, periodic scanning, or filesystem monitoring. Both operations
preserve completed-game history, playback preferences, scoring configuration,
and unrelated installation settings, and leave physical music files untouched.
Starting with an entirely fresh SQLite database is a separate installation
procedure.

### 61.3 Remove manual track disabling first

Increment 1B removes the track enabled/disabled flag from SQLite, catalog
persistence, gameplay selection, and the administrative API and interface.

Alembic revision `0009_remove_track_enabled` follows `0008_playlist_inclusions`
and drops the column using native SQLite DDL. This preserves track identities,
UTC insertion timestamps, health diagnostics, playlist associations, and the
existing `AUTOINCREMENT` sequence, including a high-water mark above all
surviving IDs. Completed-game history and installation settings remain
intact. The online migration runs the DDL and revision stamp together in
Alembic's transaction.

Downgrade restores the original non-null Boolean column with default false
and derives values from the original inspection rule. Records with complete
metadata, valid media, and present artist, title, duration, and file size
become enabled, including healthy records previously disabled manually.
Exact restoration of the old Boolean values requires a pre-upgrade backup.

Playlist selection applies those same stored-health requirements, lexical
path validation and positive finite stored duration validation. Healthy
records formerly vetoed by the flag can enter the prepared deck. A record
with ineligible stored facts stays out of the deck after a physical repair
until its catalog facts are corrected. Playback duration rules and current
availability checks continue to apply. Stored membership counts, composition,
recursive resolution, provenance, and prepared and historical snapshots retain
their existing semantics.

Administrative assets v23 consume catalog, saved-resolution, and
draft-resolution responses without `enabled`. The song tables retain problem
messages. The resolved viewer retains the Status column, sorting, and media
problem filtering. Available reflects recorded valid media without a recorded
media problem. Metadata review can coexist with media availability. Gameplay
eligibility is evaluated when preparing a deck. Administrative preview
continues to audition a selected track based on current file access and
browser playback, independently of stored catalog eligibility.

The full Python suite passed 774 tests, up from 763 at v0.2.0. The
JavaScript suite passed all 114 cases across 15 files. The administrative,
production UI, and live lifecycle suites passed with Playwright's matching
Firefox build. The administrative suite included the five-viewport
4,100-song resolved viewer and independent media preview. Ruff and Git
whitespace checks passed.

Isolated migration fixtures on SQLite 3.53.1 with Alembic 1.20.1 verified
upgrade, lossy downgrade, re-upgrade, foreign-key integrity, exact wide IDs,
retained history and settings, and sequence preservation for populated and
empty catalogs. Eligibility tests covered each stored requirement and a
physically repaired file with stale catalog facts.

#### Operator physical acceptance

All five phases and applicable subphases passed on December 12, 2026.
Increment 1 is complete, including the 1A dependency assessment and the 1B
implementation. The operator identified no outstanding defects.

- **PA1 — Database migration and preservation.** Startup migrated the isolated
  database from `0008_playlist_inclusions` to `0009_remove_track_enabled`.
  Both verifiers passed. All nine records and required stored data survived,
  including playlist composition, completed-game history, and configuration.
  The enabled column was removed, the track identity sequence stayed at 100,
  and the foreign-key check reported zero violations. Fixture audio was
  preserved.
- **PA2 — Administrative song tables.** The operator verified assets v23 and
  all nine fixture songs. The formerly disabled healthy song appeared without
  a Disabled annotation, and media and metadata diagnostics remained visible.
  Selection-dependent button enablement, editing, Undo, Redo, Save, reopening,
  and Save As passed.
- **PA3 — Resolved-song viewer.** Saved and draft inspection showed the expected
  counts and direct, inherited, and overlapping provenance. The Status filter
  omitted Disabled. Health filtering, sorting, matching counts, and selection
  counts passed. Returning to the editor preserved the unsaved draft, and
  discarding it preserved the saved composition.
- **PA4 — Gameplay eligibility and playback safeguards.** Second Chance, a
  healthy song formerly disabled manually, completed a game through playback,
  buzzing, scoring, deck exhaustion, game completion, and closure.
  PA Stored Problems showed four stored songs and returned “The selected
  playlist contains no usable tracks.” The previous selection and lobby state
  were preserved. The duration warning, eligible playback, short-song skip,
  and game completion passed. Removing Vanishing Point after preparation
  produced an unavailable-song skip, deck exhaustion, and normal game
  completion. The operator restored the fixture file.
- **PA5 — Independent administrative preview.** Restored Signal played in
  preview while its stored catalog facts kept it ineligible for gameplay.
  Missing and invalid media produced the expected preview errors. Playback,
  pause, and seeking passed. The separate game lobby remained functional
  throughout and closed normally.

The operator verified that the isolated server was stopped and the kit at
`/tmp/wst-inc1b-physical.TxuUVw` was removed. The regular development database,
its backups, and the actual music collection were untouched.

### 61.4 Track identity and fingerprint uniqueness

Retain the database-generated integer `track_id` and its non-reusing SQLite
autoincrement semantics. Track identity is independent of path, metadata, and
fingerprint. Reconciliation preserves existing track IDs, original UTC
insertion timestamps, and playlist memberships.

The recording fingerprint combines four stored values in order: artist,
title, duration in seconds, and file size in bytes. Normalize artist and title
independently with Unicode NFKC, strip surrounding whitespace, collapse each
consecutive run of whitespace to one ASCII space, then apply Unicode
`casefold()`. Preserve accents, punctuation, embedded delimiters, and leading
articles subject to those transformations. Both normalized values must be
nonempty Unicode text encodable as UTF-8. Apply no fuzzy matching or
artist-name equivalence rules.

Convert finite positive durations to integer milliseconds with round-half-up
and require at least one millisecond. Convert floating-point seconds through
their decimal string representation before rounding. Catalog and gameplay
continue to use their existing duration representation and arithmetic.
Require a positive integer file size in bytes and reject Boolean values.
Any missing or invalid component yields SQL NULL.
Stored health and diagnostic values and current file accessibility are
independent of fingerprint validity. Automatic fingerprint matching requires
a valid fingerprint. Physical copies sharing a complete, valid fingerprint
do not justify multiple track records.

Serialize the normalized artist, normalized title, integer milliseconds, and
integer byte count as a compact JSON array with `ensure_ascii=False` and
`separators=(",", ":")`. Hash the UTF-8 bytes with SHA-256 and retain the
first 64 bits as exactly 16 lowercase hexadecimal characters. Display the
fingerprint in four groups of four with hyphens between groups, such as
`ba78-16bf-8f01-cfea`. Store and compare the unhyphenated form. Fingerprint
equality is a recording-equivalence heuristic and establishes neither byte
equality nor acoustic equivalence. Whole-file hashing and acoustic
fingerprinting are outside scope.

The immutable version 1 algorithm lives in
`who_sings_that.catalog.fingerprint_v1`. The current application API in
`who_sings_that.catalog.fingerprint` re-exports the version 1 functions.
Catalog import and the standalone audit use that API. Alembic revision
`0010_track_fingerprints` imports version 1 directly. A future change to
fingerprint semantics requires a new algorithm version and an appropriate
database migration. Preserve the version used by each historical migration.

Revision `0010_track_fingerprints` adds nullable `tracks.fingerprint TEXT`.
The `ck_tracks_fingerprint` constraint requires non-NULL values to have
SQLite text storage, contain no NUL, and consist of exactly 16 lowercase
hexadecimal characters. The ordinary unique index `ux_tracks_fingerprint`
enforces uniqueness of non-NULL values and permits multiple NULLs.
SQLite enforces storage and uniqueness. Application code computes the
fingerprint.

The online migration uses one SQLite write transaction for the native column
addition, backfill from stored components, index creation, and Alembic
revision stamp. It reports every conflicting fingerprint group with track
IDs, relative paths, components, and whether canonical inputs are identical
or distinct. A conflict or operational failure rolls back the revision.
The migration preserves original track values and identities, memberships,
settings, history, and the AUTOINCREMENT high-water mark. Downgrade drops
the index and column with its check in one transaction. Re-upgrade derives
the same values from the retained source components.

The existing initial catalog import persists fingerprints atomically with
the rest of each batch. A duplicate within a batch or against an existing
track raises `DuplicateTrackFingerprintError` and rolls back the batch.
Incomplete or invalid inputs store SQL NULL when the track otherwise
satisfies the existing catalog constraints. Internal stored track reads
include the fingerprint. Initial import admission, gameplay eligibility,
and existing HTTP and WebSocket payloads retain their existing behavior.

### 61.5 Reconcile Catalog

#### Component boundaries and discrepancy handling

The engine has three independently callable and testable components.
Discovery reads the catalog and observes the physical collection, returning a
Discovery Snapshot. Analysis consumes that snapshot and returns a
Reconciliation Plan. Database Update validates and applies the plan atomically.
Use explicit internal representations at each boundary.

Analysis has no access to SQLite or the filesystem. Identical inputs yield
identical results, and synthetic matching tests can supply snapshots without
building databases or MP3 fixtures. Database Update executes the plan without
making matching, admission, or conflict-resolution decisions of its own.

Reconcile safe, unambiguous discrepancies automatically. Examples include
admitting healthy new recordings, relocating established tracks, updating
recording information, and restoring missing or unhealthy tracks that have
recovered. Catalog Problems represent outstanding issues requiring maintainer
attention through assisted or external resolution. A successful run can
correct many discrepancies and leave zero outstanding problems. The maintainer
can address a subset of the problems and reconcile again to verify external
changes.

#### Discovery Snapshot

The immutable or effectively immutable snapshot holds two independent
collections in memory.

- Existing catalog records include track ID, relative path, artist, title,
  duration, file size, recording fingerprint, metadata source and status,
  media status, diagnostics, and original creation timestamp. Reuse existing
  internal catalog representations where appropriate.
- Physical recording observations include relative path, observed artist,
  title, duration and file size, fingerprint when computable, metadata
  source and status, media status, diagnostics, and whether I/O prevented
  examination of needed embedded metadata. They carry no catalog
  identity or creation timestamp. Every enumerated eligible MP3 path
  produces an observation, including unsuccessful inspections.

Discovery reports observations without establishing catalog relationships or
deciding outcomes, and performs no persistent writes. The snapshot needs no
playlist memberships, existing Catalog Problems, game history, or unrelated
settings. Retaining both collections in memory suits the expected collection
size. Disk-backed or streaming analysis is outside scope.

#### Discovery enumeration and inspection

Recursively enumerate the complete configured music root, accepting the MP3
extension case-insensitively on ordinary regular files. Ignore other file
extensions and special entries such as named pipes, sockets, and devices.
Ignore all symbolic links beneath the root, including links to files or
directories and broken links, without generating problems for them. The
configured root itself may be a symlink to an explicitly selected directory.
Treat hard-linked files as ordinary file entries and handle duplicates by
fingerprint. Use ordinary traversal without special hard-link identity or
filesystem-specific machinery.

Retain the enumerated relative paths and sort them before sequential
inspection. The retained list supplies the file count and the inspection
inputs in one traversal. Compare paths component by component, ignoring case
and accents and following the administrative collation conventions where
practical. Use the original, unmodified relative path as the deterministic
secondary key. Preserve
its spelling, capitalization, and accents. The normalized key affects
ordering alone. Exact path equality, stored paths, fingerprints, and recording
identity use their own existing rules. Use the same ordering when selecting a
representative among previously uncataloged recordings with equal fingerprints.

Inspect every enumerated recording, including existing, new, and previously
unhealthy files. Reuse existing metadata extraction and media inspection and
preserve Section 6's filename and ID3 rules. Inspect local and network-mounted
collections under the same policy. Cached timestamps, sizes, and previous
inspection results never substitute for inspection. Initial inspection is
sequential. Consider performance optimization later if measurements warrant it.
A successfully enumerated empty root yields a valid snapshot with an empty
physical collection and skips inspection.

An individual inspection failure, including unreadable or corrupt media,
unavailable duration, invalid metadata, or file disappearance after
enumeration, yields an unsuccessful observation with the available facts and
diagnostics. Continue inspecting other files. A missing, inaccessible, or
non-directory root, an inaccessible or disappearing directory during traversal,
an unexpected traversal failure, or failure to read the catalog is fatal.
Surface traversal errors so an incomplete inventory cannot be interpreted as
a smaller collection. Fatal Discovery failure discards the incomplete snapshot
and prevents Analysis and Database Update.

The maintainer is expected to leave the physical collection stable during the
run. Discovery provides best-effort change detection. Compare size and
modification timestamp before and after each inspection. Retry once on a
detected change and retain an unsuccessful observation with a diagnostic if
the file changes again. Preserve an unsuccessful observation for an
enumerated file that disappears before or during inspection. A directory
disappearance that makes traversal incomplete aborts Discovery. Files added
after enumeration or changed after successful inspection may be picked up on
a later run. Size and timestamp checks can miss changes that leave those
values unchanged. The engine uses no transactional filesystem snapshot,
collection locks, continuous monitoring, second traversal, persistent
modification timestamps, or timestamp-based caching.

#### Discovery callbacks

Discovery accepts optional progress and cooperative cancellation callbacks
independent of HTTP, browsers, and server infrastructure. Report two internal
stages within the Discovery phase.

- **Enumeration** reports the current relative directory and running number
  of eligible MP3s discovered, with indeterminate progress.
- **Inspection** reports the current relative directory, final enumerated
  total, number examined, healthy and unhealthy counts, and progress as the
  number examined divided by the enumerated total. Count an unsuccessful
  inspection as examined and count each retried path once. The proportion
  describes examination of the enumerated files. The operation controller
  measures elapsed time, and the overall operation continues through
  Analysis and Database Update.

Check cancellation before reading the catalog, between enumeration
operations, before inspecting each recording, before retrying an inconsistent
inspection, and before returning the snapshot. Allow an inspection underway
to finish. Cancellation is distinct from failure and discards incomplete
observations. Only successful Discovery returns a complete snapshot.

#### Discovery implementation (Increment 3B)

`who_sings_that.catalog.reconciliation_discovery` owns the synchronous Python
entry point `discover_catalog(engine, music_root, *, on_progress=None,
is_cancelled=None)`, the snapshot, observations, and progress types. The caller
supplies the SQLAlchemy engine for the existing catalog and owns the returned
`DiscoverySnapshot`. It contains two tuples of frozen value objects with
frozen diagnostic entries.
`existing_tracks` reuses `StoredTrack` and preserves all stored catalog fields,
including wide IDs, original UTC creation timestamps, statuses, and NULL
fingerprints. The existing `list_tracks()` uses one SELECT of the tracks table,
converts the records in stored relative-path order, and closes its private
session before enumeration. Discovery works with a read-only SQLite
connection. `observations` contains `RecordingObservation` values in inspection
order. Each has the observed fields, a portable relative path, diagnostics,
and a computed fingerprint when available. Observations carry neither IDs
nor creation timestamps.

Discovery resolves the configured root once, accepting an explicitly
selected directory symlink. A single iterative `os.scandir()` traversal
checks entry types with no symlink following and retains regular MP3 paths.
It compares directory identity when found in the parent, before opening
for enumeration, and after scanning. Filesystem errors during
root resolution, entry classification, or traversal abort the inventory.
The stored path uses the original spelling and POSIX separators. The reusable
`reconciliation_path_sort_key()` splits that path on `/` and compares the
component tuple by Unicode code point. Each component undergoes NFD,
`casefold()`, NFD again, and removal of all Unicode mark-category characters.
This follows the administrative case and accent conventions without depending
on browser or host collation. A complete normalized tie compares the
original path by code point. Normalization applies only to ordering.

Inspection checks the ancestors and the file with `lstat()`, opens the
recording read-only, and uses the shared filename, ID3, and Mutagen inspection
core with the observed size. The inspector accepts the opened stream and
rewinds it before structural inspection. The legacy `extract_track_metadata()`
and `scan_music_library()` entry points retain their behavior and the legacy
scanner retains its traversal. Discovery compares the pre- and post-inspection
byte size and nanosecond modification timestamp. A mismatch triggers one
retry after checking cancellation. The observation uses facts from the final
attempt, including the size measured at the start of that attempt when
available. A second change is recorded with `FILE_UNREADABLE` and a diagnostic
explaining the change. A failed post-inspection check preserves observed
facts and records `FILE_MISSING` or `FILE_UNREADABLE` as appropriate.

An observation is healthy when metadata is complete and Discovery's media
status is valid, which requires a positive finite duration, positive size,
and successful consistency checks. The existing health statuses and
inspection diagnostic codes are reused. The version 1 fingerprint helper
runs on the available components independently of health, so a failed
observation may still have a fingerprint and an extremely short positive
duration may be healthy while rounding to zero fingerprint milliseconds.
There is one observation per enumerated path, including failed inspections.
Detection is best effort. Checks can miss changes that preserve both size
and timestamp, races between path checks and opening, and changes after
inspection. The maintainer must keep the collection stable.

The optional synchronous progress callback receives frozen
`EnumerationProgress` and `InspectionProgress` values with a distinct
`stage`. Both use `.` for the root relative directory. Enumeration has
`fraction=None` and emits the initial count, directory and count updates,
and a terminal update with `complete=True`. A nonempty inventory then
emits an inspection entry at zero examined and one update per completed
observation. Inspection fractions use `examined / enumerated`, even for
unhealthy observations, and reach 1 for a completed nonempty inventory.
An empty inventory finishes after Enumeration.

A true result from the optional synchronous `is_cancelled()` check raises
`DiscoveryCancelled`. Discovery checks it before catalog access, throughout
enumeration, before each inspection and retry, and before returning.
An in-flight inspection is allowed to finish. Incomplete catalog reads
or inventories raise `DiscoveryError` with the underlying error as the
cause when available. Unexpected defects and callback exceptions propagate.
Successful calls alone return a complete snapshot. Discovery neither writes
persistent state nor makes reconciliation decisions.

#### Analysis matching and existing records

Establish all exact relative-path relationships before considering
fingerprints. Then determine possible fingerprint relationships among
remaining records and observations, classify unmatched entries, resolve
and validate global final-state fingerprint ownership, and construct the plan
and its problem collection. The implementation may arrange these passes
differently if it preserves their behavior. A proposed match still requires
final-state validation. Results depend on the whole collection and are
independent of filesystem, database, and input iteration order.

An exact-path observation stays associated with the established identity.
For a healthy observation, leave identical stored fields untouched and update
changed recording information, health, and diagnostics. Restore eligibility
under the existing rules when a missing or unhealthy recording recovers.
A different healthy recording at the established path can replace the stored
recording information subject to the fingerprint policy below. Keep track ID,
original creation timestamp, and playlist memberships.

For unsuccessful inspection at an exact path, retain the coherent set of last
known recording information and fingerprint. Update applicable health and
diagnostic fields, report the appropriate Catalog Problems, and apply existing
unhealthy-record eligibility rules. Keep the established identity and
memberships. Observed partial information can appear in diagnostic or
structured problem facts. A fingerprint must never combine partial observed
components with retained stored components.

After exact-path matching, compare each absent record's valid stored
fingerprint with those of remaining healthy unmatched observations.

- With no matching observation, keep the original path and recording
  information, including the fingerprint. Set the media status to missing,
  which makes the record ineligible. Report `MISSING_RECORDING` unless a
  more specific approved diagnosis describes the absence.
- With one matching observation, propose relocation to that path and
  refresh recording information from the healthy observation. Count the
  validated update as a relocation and produce no relocation problem.
- With multiple matching observations, keep the original path and mark the
  record missing. Report one `AMBIGUOUS_RELOCATION` naming the track and
  all candidate paths. Reserve those candidates from new admission and
  defer their ordinary duplicate reporting until resolution. This problem
  replaces the ordinary missing problem for that ambiguity.

All three cases preserve identity, original creation timestamp, and
memberships. A NULL fingerprint cannot establish a relocation. Filename
resemblance, artist or title similarity, and partial metadata cannot establish
one either. When both path and fingerprint change, the original can remain
missing while the healthy new recording is admitted independently. General
song replacement can establish the intended relationship during maintenance.

#### Foundational Analysis implementation (Increment 3C)

`who_sings_that.catalog.reconciliation_analysis` provides
`analyze_catalog_foundations(snapshot, *, on_progress=None, is_cancelled=None)`.
It consumes a complete `DiscoverySnapshot` in memory. It reuses the detached
`StoredTrack` values, `RecordingObservation` values, and fingerprints supplied
by Discovery. It needs no catalog session, playlist data, file inspection,
configuration, or clock access.

The frozen `FoundationalAnalysis` contains a tuple of `ExistingTrackAnalysis`
values ordered by ascending track ID and two disjoint observation tuples for
reserved and unmatched paths. Each track result contains the original stored
row and the complete provisional row, including their fingerprints, the
exact-path observation or eligible relocation candidates, and any provisional
problem facts. It derives `UNCHANGED`, `UPDATED`, or `RELOCATED` from the
proposed path and complete stored field comparison. Problem reporting is
independent of whether a stored field changes. A frozen `ProvisionalProblem`
holds a `CatalogProblemType`, relevant paths, and a diagnostic message.
Its enclosing track result supplies the associated track identity and full
observed facts. The output uses tuples and frozen value objects throughout.

The first pass establishes every exact relationship using original path
strings. A fingerprint index then includes healthy observations with non-NULL
fingerprints outside those exact matches. An established path reserves its
observation even if inspection failed or the observation carries another
track's stored fingerprint. A unique relocation candidate is reserved for
the absent identity. Multiple eligible candidates are all reserved for one
`AMBIGUOUS_RELOCATION` fact. The candidate, reserved, and unmatched tuples use
the Discovery path sort key. All remaining observations, including unhealthy
files and duplicate fingerprints, remain available for later analysis.
Duplicate snapshot track IDs, stored paths, non-NULL stored fingerprints,
or observation paths raise `ValueError`.

Healthy exact observations and unique relocation candidates supply full
recording and health information. Unhealthy exact observations supply the
current media status and diagnostics while the proposal retains the original
recording fields, metadata source, and fingerprint. Observed metadata that
needs review proposes `NEEDS_REVIEW`. Complete observed metadata cannot
promote the status of retained metadata during an unsuccessful inspection.
An enumerated path that disappears remains an exact match with media
status `MISSING` and a `MISSING_RECORDING` fact. An absent path with no
candidate also gets a `MISSING_RECORDING` fact. Both inventory absence and
ambiguity propose missing media, retain stored metadata diagnostics, and
replace prior media diagnostics with a stable inventory-absence diagnostic.
All proposals preserve track IDs and original creation timestamps.

Decisions 24 and 25 refine two provisional classifications from 3C.
Foundations still reserve the same observations, preserve the underlying
diagnostics, and propose the same health and recording fields. An I/O
failure that prevents needed ID3 inspection can leave metadata at
`NEEDS_REVIEW` without establishing a separate `INVALID_METADATA` fact.
An exact-path observation that disappears reports `MISSING_RECORDING` in
place of the former provisional `INVALID_MEDIA`.

An optional synchronous progress callback receives `AnalysisStage.EXACT_PATHS`
and `AnalysisStage.RELOCATIONS` on entry to those passes. Progress is
indeterminate. A true `is_cancelled()` result at a pass boundary, during the
item loops, or before return raises `AnalysisCancelled` and discards the
partial result.

#### Approved final Analysis refinements (Decisions 24–30)

24. Report `INVALID_METADATA` when readable, valid media yields no usable
    artist and title from filename parsing or embedded metadata extraction.
    When I/O prevents examination of needed embedded tags and the media is
    unreadable, report `INVALID_MEDIA` alone unless independent evidence
    establishes a metadata failure. Keep all diagnostics, including failed
    filename parsing. An observed ID3 defect and an independent media defect
    can produce both problems. Apply the same evidence rule to established
    and uncataloged observations. The transient `metadata_unexamined` field
    distinguishes I/O failures from confirmed absent, unusable, or malformed
    tags without changing persisted diagnostics or stored health conventions.
25. An established path that disappears after enumeration retains its exact
    relationship, so it cannot relocate in the current run. Preserve identity,
    original path, coherent recording information, fingerprint, creation
    timestamp, and membership identity. Mark it missing and report
    `MISSING_RECORDING` with the inspection circumstances unless a
    conflict already describes that absence. Apply the normal relocation
    policy to paths absent from enumeration. A disappeared uncataloged
    observation contributes to the examined count and produces no insertion
    or problem. A present unreadable or corrupt recording remains an
    `INVALID_MEDIA` case.
26. If competing established updates are rejected and their target
    fingerprint has no final established owner, reserve it from admission
    for the current Analysis. Include unmatched healthy observations with
    that fingerprint in the applicable conflict as disputed admissions.
27. A rejected healthy update can leave stale stored fingerprint ownership.
    Include additional unmatched healthy observations blocked by that
    retained fingerprint in the conflict. Describe the stale ownership
    and preserve the observed differences. Apply this to direct and
    dependent rejections.
28. Accept the otherwise safe relocation and refreshed recording information
    of a continuing fingerprint owner even when another established update
    tries to acquire its fingerprint. Count the owner as relocated and
    report its accepted final path in the conflict.
29. Preserve `AMBIGUOUS_RELOCATION` independently when a missing owner
    also belongs to a fingerprint conflict. Reserve all eligible relocation
    candidates and suppress the ordinary missing problem and duplicate
    reporting for those candidates.
30. Report genuine physical duplicates of a continuing owner independently
    of the owner's fingerprint conflict. The healthy observation at the
    owner's path must support the fingerprint match. For an unhealthy or
    disappeared exact-path owner whose fingerprint is retained, an
    unmatched fingerprint group matches stored ownership only. Describe
    the condition explicitly without implying physical verification.

#### Final fingerprint ownership and conflicts

Validate uniqueness against the proposed final catalog. Permit transfers,
chains, and exchanges when the result is unique. For example, a record can
acquire FP2 when the former FP2 owner successfully acquires FP3, and two
established records can exchange fingerprints at their original paths.

If an otherwise healthy exact-path update would create a genuine final-state
conflict with another established track, reject the conflicting recording
information changes. Keep the involved identities, memberships, and retained
stored recording information and fingerprints. An established track that
continues to own a fingerprint keeps it. When multiple established tracks
compete for the same available fingerprint and none has a continuing claim,
reject all their competing recording information updates. The
alphabetical selection rule for new recordings gives no established track
priority in these conflicts.

A rejected update can retain a fingerprint that another proposed update
expected to acquire. Propagate these dependencies to a deterministic,
terminating result with unique final ownership. Report each connected
conflict together in a `FINGERPRINT_CONFLICT` problem with the involved
identities, paths, and relevant stored and observed facts. Continue with
unrelated safe changes. Straightforward two-track cases with healthy
corresponding files may qualify for future assistance under Section 61.7.
Complicated interconnected cases initially require external resolution.

Missing tracks retain their stored fingerprints. If a healthy exact-path
update conflicts with such a fingerprint, reject the recording information
update and mark the absent track missing under ordinary rules. Preserve both
identities and memberships. The conflict encompasses both tracks and their
circumstances and replaces the ordinary `MISSING_RECORDING` problem for
the absence it describes. This variation initially requires external
resolution. Future general deletion or song replacement can assist the
maintainer through their own workflows.

A rejected fingerprint update adds no catalog health status or
conflict-specific gameplay exclusion. Existing eligibility remains in effect,
including the ordinary rules for missing or unhealthy recordings. The
maintainer accepts the occasional gameplay inconsistency that can arise from
retained stale information. Outstanding problems alone never block game
creation or gameplay.

#### Admission of previously uncataloged recordings

Finalize established-track ownership before making new admission decisions.
A successfully relinquished fingerprint is available for new admission.
A fingerprint retained after a rejected update is still owned. A disputed
unowned fingerprint is unavailable for the current Analysis. For example,
if established A.mp3 changes from FP1 to FP2 and uncataloged B.mp3 has FP1,
A.mp3 keeps its identity and memberships and B.mp3 can receive a new identity
with FP1. Apply path precedence without inferring the maintainer's intentions
from the rearrangement.

Admit a healthy, unique, previously uncataloged recording with a new identity
and creation timestamp and no initial playlist memberships. Reject unhealthy
uncataloged recordings and apply Decisions 24 and 25 to determine their
problems. Healthy observations with NULL fingerprints cannot establish
fingerprint relationships and may each be admitted by path.

For each applicable duplicate fingerprint group, keep the established
identity when one owns the fingerprint. Otherwise, if the fingerprint is
available and several healthy uncataloged recordings compete, admit the
first path under the approved Discovery ordering. In either case report the
redundant paths together in one `DUPLICATE_RECORDING` problem for the group.
Ambiguous relocation candidates remain reserved under the relocation policy.
Disputed unowned and stale retained fingerprints follow Decisions 26 and 27
and produce no separate duplicate problem. Leave all physical recordings
untouched.

#### Reconciliation Plan and result counts

Analysis returns an immutable or effectively immutable plan with existing
record updates, new record insertions, planned Catalog Problems, and summary
statistics. An existing record update identifies the track and its complete
intended final catalog information. Omit update instructions for unchanged
tracks. The plan has no automatic deletion collection. Retain the original
catalog snapshot or an equivalent complete precondition representation.

Planned problems may reference established track IDs or proposed insertions
by their relative paths. Database Update resolves insertion references using
the identities SQLite actually assigns. Analysis never predicts, allocates,
or reserves IDs.

Each existing track is counted exactly once as **Unchanged**, **Updated**, or
**Relocated**. Updated covers recording information, health, or diagnostic
changes at the existing path. Relocated covers successful path changes
including any accompanying field changes. Also count newly cataloged
recordings, final total catalog records, physical recordings examined, and
total outstanding Catalog Problems with counts by classification. Problem
counts are independent of track categories. Field-specific counts, separate
missing or recovered track counts, and resolved-problem counts are outside
the summary. Analysis does not compare old and new problem collections.
The proposed counts become a successful result only after commit. Elapsed
time comes from orchestration.

#### Complete Analysis implementation (Increment 3D)

`who_sings_that.catalog.reconciliation_analysis.analyze_catalog(snapshot, *,
on_progress=None, is_cancelled=None)` calls the independently available
foundational matcher and consumes its exact-path and relocation reservations.
It indexes continuing claims and proposed non-NULL acquisitions, rejects all
incompatible acquisitions at each initially contested fingerprint, then
processes a queue of rejections. Each rejection restores its original claim,
if any, and can trigger rejection of a remaining acquisition. Accepted
transfers and cycles need no special ordering. Analysis never reinstates
a rejected proposal. It walks the links between ownership events and track
IDs iteratively to form one problem per connected component. A restored
owner is linked to all claims at the restored fingerprint, including claims
already rejected for a direct reason.

The resulting established rows drive admission and grouping. Missing and
unhealthy status changes still apply independently. Only established rows
whose complete final values differ produce updates. Path changes count as
relocations and other changes count as updates. A rejected proposal with no
stored change counts as unchanged. For each eligible unmatched non-NULL
fingerprint group, a continuing legitimate owner takes precedence. Where
the fingerprint is available, the first observation in Discovery path order
represents the group. The other paths are reported together. The admission
pass sends disputed and stale-owner observations to their conflict components
and handles independent invalid-media and metadata facts.

`reconciliation_plan.ReconciliationPlan` holds frozen tuples of original
`StoredTrack` values for stale-plan preconditions, complete `StoredTrack`
updates, identity-free and timestamp-free healthy `RecordingObservation`
insertions, and `PlannedCatalogProblem` values. The frozen
`ReconciliationSummary` contains the mutually exclusive existing outcomes,
admissions, final total, examined count, problem total, and a tuple of counts
for all six classifications, including zeros. Tracks and updates are ordered
by integer track ID, insertions by Discovery path order, and problems by
classification, associated IDs and associated paths. Problem path associations
use Discovery ordering. Structured facts use deterministic event and path order.

Each planned problem carries a classification, diagnostic message, existing
`track_ids`, exact `insertion_paths`, and `relative_paths`. Database Update resolves
each insertion reference through the path-to-assigned-ID mapping as part of
the write transaction. Use the explicit association fields for membership.
The frozen problem stores a strict JSON object as text. Its
`resolution_data` property decodes a fresh Python dictionary for
`NewCatalogProblem.resolution_data`. Pass wide integer track IDs as Python
integers. Stored recording facts carry ISO-format creation timestamps.
Nonfinite observed durations use JSON null with a separate string diagnostic.

Problem facts use the following fields.

- Established inspection, absence, and ambiguity use `original`, `proposed`,
  `final`, `exact_observation`, and `relocation_candidates`. Uncataloged
  inspection problems use `observation`.
- Duplicate groups use `fingerprint`, `retained`, and
  `redundant_observations`. The retained entry identifies an established
  owner and whether its physical match was verified, or a planned insertion
  by path and observation.
- Fingerprint conflicts use `tracks` with original, proposed, final, and
  observed facts, and `conflicts` with the fingerprint, relation kind,
  owner, claimants, and IDs newly rejected at that event. The kinds are
  `continuing_owner`, `competing_claims`, and `restored_owner`.
  `blocked_admissions` identifies the extra physical observations and
  whether the fingerprint was `disputed_unowned` or
  `stale_retained_owner`. `assistance_candidate` marks a straightforward
  two-track conflict with a single direct event, healthy corresponding
  observations, and no additional blocked recordings. Later assistance
  must still verify applicability under Section 61.7.

Analysis validates update identity and original creation timestamps, actual
stored changes, final path and non-NULL fingerprint uniqueness, eligible and
unreserved insertions, problem references, and summary counts before it
returns the complete plan. It fails on inconsistent internal results.
Progress reports entry to both foundation stages followed by
`FINGERPRINT_OWNERSHIP`, `ADMISSION`, and `FINAL_PLAN`. Cancellation checks
span matching, propagation, grouping, admission, construction, validation,
and the return boundary. A single sort or JSON serialization finishes
before the next cancellation check.

The indexed passes use work and memory linear in the number of tracks,
observations, and associated facts, apart from deterministic sorting.
The rejection queue and component walk use no recursion. A large conflict's
detailed facts use memory proportional to its size. Analysis uses neither
catalog access nor physical inspection, and retains the Discovery snapshot's
best-effort limits on physical observations.

#### Database Update preconditions and transaction

**Decision 31 — Database Update owns the transaction.**
`who_sings_that.catalog.reconciliation_update.apply_reconciliation_plan(engine,
plan)` opens one SQLAlchemy connection. With the project's pysqlite
configuration, SQLAlchemy establishes its root transaction bookkeeping while
the first SQL statement, `BEGIN IMMEDIATE`, opens the SQLite transaction
and reserves the writer slot. This precedes the catalog SELECT. A Session
bound to that connection with `join_transaction_mode="rollback_only"` gives
persistence helpers access to the same transaction. The Session closes
before the connection commits. The operation uses no savepoints or
intermediate commits. Empty and unchanged plans still replace the entire
Catalog Problems collection and update the maintenance timestamp.

**Decision 32 — Validate the complete original catalog.** Compare all
current rows to `plan.original_tracks` by track ID using Discovery's detached
`StoredTrack` representation. This includes exact relative paths, metadata,
duration, size, fingerprint, provenance, both health statuses, diagnostics,
and creation timestamps. Retrieval order has no effect. Any mismatch,
including additions, deletions, or changes to rows without update
instructions, raises `StaleReconciliationPlanError` before reconciliation
writes. The caller receives the error without a retry or plan adaptation.
Playlist data, settings, history, previous Catalog Problems and the
maintenance timestamp are outside the preconditions. Database Update does
no physical reinspection.

**Decision 33 — Release fingerprints selectively.** Before final writes,
set only original non-NULL fingerprints whose planned values differ to
SQL NULL. Leave continuing fingerprints and original NULLs alone in this
step. Apply complete mutable track values by ID, including exact paths,
metadata, health and diagnostics. Preserve the original track IDs and
creation timestamp storage. Rows without update instructions receive no
updates. SQLite keeps its exact-path and unique-fingerprint constraints
active throughout. Unexpected uniqueness violations fail the operation.
Insert new rows in plan order using SQLite's existing AUTOINCREMENT
allocation and collect their identities from the inserts. Existing tracks
keep all relationships. New tracks have no automatic playlist memberships.

**Decision 34 — Resolve explicit insertion references.** Map exact
insertion paths to the SQLite-assigned track IDs. After all inserts, add
those IDs to the problem track associations named by `insertion_paths`.
The only structured insertion role in the accepted Analysis contract is the
duplicate problem's `retained.insertion_path`. Add `retained.track_id` to the
fresh decoded JSON object, keeping `insertion_path` and its observation as
diagnostic context. Other strings and structured facts keep their original
meaning. Missing or inconsistent required references fail the transaction.
The plan and its JSON text remain immutable. The existing Catalog Problems
API validates strict JSON objects, preserving Unicode and integer IDs, and
replaces the parent collection and its cascaded track and path associations.
Fresh problems receive new AUTOINCREMENT IDs. Independent problems remain
independent. An empty collection removes all previous outstanding problems.

**Decision 35 — Assign UTC timestamps during application.** Preserve
established creation timestamps through metadata, health and path changes.
Capture one UTC creation timestamp before inserting new tracks and use it
for the entire insertion collection. Once the preceding writes succeed,
capture a separate UTC completion timestamp and persist it through
`set_last_successful_reconciliation_at` immediately before commit. A
failed operation preserves the prior maintenance timestamp, including NULL.

**Decision 36 — Execute to commit or failure.** Database Update has no
cancellation callback. The final cancellation check belongs to
orchestration immediately before the call. Acquisition uses the configured
SQLite timeout with no reconciliation retry. The function returns the
plan's existing summary after commit succeeds. Stale plans and operational
or consistency failures raise exceptions. A constraint violation is an
operation failure. Database Update invokes neither Discovery nor Analysis
and never edits playlists, settings, historical snapshots or game state.

On pre-commit failure the connection's transaction is rolled back and the
connection is closed. If SQLite refuses COMMIT, the configured pool reset
also rolls back any SQLite transaction still active after SQLAlchemy
clears its failed transaction bookkeeping. An explicit rollback failure
causes connection invalidation. Secondary cleanup failures are recorded
without replacing the primary exception. A connection-close exception
after successful commit is logged and the committed result is returned.
The Catalog Problems write helpers use explicit statements in the caller's
transaction so failures reach that transaction owner without an automatic
ORM flush rollback.

An independent writer cannot change the catalog after validation while
Database Update holds writer intent. Ordinary SQLite readers cannot see
temporarily released fingerprints. Tests exercise the previous committed
snapshot during release and the complete committed catalog after the write
in both DELETE journal and WAL modes. Rollback restores the original
catalog, complete problem collection, timestamp, and transactional sequence
state. Direct and composite playlist data, factory and remembered playback
settings, scoring, and completed games and their snapshots are preserved.

#### Synchronous orchestration

The public Python entry point is
`who_sings_that.catalog.reconciliation.reconcile_catalog(engine, music_root,
*, on_progress=None, is_cancelled=None)`. The caller provides the project's
SQLAlchemy SQLite engine and the configured root as a string or path-like
value. Discovery reads the catalog and observes the physical collection.
Analysis consumes the immutable Discovery Snapshot and produces the complete
immutable Reconciliation Plan. Database Update consumes the plan and owns
the write transaction under Decisions 31–36. Orchestration delegates recording
and persistence decisions to those components.

The optional synchronous `on_progress(event)` callback receives frozen values
with a `ReconciliationPhase` and a `fraction` in the range 0 to 1 or `None`
for indeterminate progress. The events supply the status changes for the
single progress bar in Section 61.13.

- `DiscoveryProgress.detail` carries the original `EnumerationProgress` or
  `InspectionProgress`. Enumeration is indeterminate and supplies the
  relative directory, discovered count, and completion marker. Inspection
  supplies the relative directory, final enumerated total, examined, healthy
  and unhealthy counts, and a fraction of examined divided by enumerated.
  A valid empty inventory skips Inspection.
- `AnalysisProgress.stage` identifies entry to each of the five internal
  stages. All five events are indeterminate.
- `DatabaseUpdateProgress` is indeterminate and announces entry to the
  noncancelable phase immediately before invoking Database Update.

The optional synchronous `is_cancelled(phase)` callback receives
`DISCOVERY` and `ANALYSIS` at those components' existing cooperative
checkpoints. A true result raises `ReconciliationCancelled` and retains
the component cancellation exception as the cause. After Analysis returns,
orchestration calls `is_cancelled(DATABASE_UPDATE)` once. This is the final
check before publishing `DatabaseUpdateProgress` and calling Database
Update. A true result raises `ReconciliationCancelled` before either step.
The server controller can use the phase argument to check pending
cancellation and close the cancellation window under the same lock.
Once that decision permits entry, late cancellation requests cannot
interrupt the transaction or change a committed outcome. Database Update
receives no cancellation callback. The engine makes no further checks.

Successful calls return a frozen `ReconciliationResult` containing the exact
`summary` returned by Database Update after commit and `elapsed_seconds`
from a monotonic clock sampled before Discovery and after Database Update
returns. A successful result can include outstanding Catalog Problems.
Operational failures propagate with their existing exception types and
causes, including `DiscoveryError` and the distinct
`StaleReconciliationPlanError`. Callback exceptions propagate. The operation
has no automatic retry and publishes no provisional result. Cancellation
and operational failure commit no reconciliation changes.

The engine is synchronous and independent of the web application.
Increment 3 contains no worker threads, asynchronous tasks, global operation
state, HTTP endpoints, or browser-facing infrastructure. Increment 4
provides the server-managed operation controller, maintenance exclusion,
game-state restrictions, progress state, and cancellation coordination
under Sections 61.8 and 61.9.

### 61.6 Catalog Problems persistence and lifecycle

A Catalog Problem is a first-class record independent of any catalog track.
It has a problem ID, a classified type, a human-readable diagnostic, zero or
more track IDs, zero or more physical relative paths, and optional structured
resolution data. Both association sets may be empty. Problems can describe
files rejected from admission. Callers use the typed classification,
associations, and resolution data directly without parsing the diagnostic.

| Python `CatalogProblemType` | Stored text | Intended resolution |
| --- | --- | --- |
| `MISSING_RECORDING` | `missing_recording` | External |
| `DUPLICATE_RECORDING` | `duplicate_recording` | External |
| `AMBIGUOUS_RELOCATION` | `ambiguous_relocation` | Assisted |
| `FINGERPRINT_CONFLICT` | `fingerprint_conflict` | Assisted where eligible, otherwise external |
| `INVALID_MEDIA` | `invalid_media` | External |
| `INVALID_METADATA` | `invalid_metadata` | External |

Future resolution logic derives available assistance from the type and
structured data. Sections 61.5 and 61.7 describe which fingerprint conflicts
may qualify for assistance and which initially require external resolution.
General catalog record deletion and song replacement have their own
workflows. Increment 2B supplies the data storage for these later features.

#### SQLite schema

| Table | Columns and constraints | Reverse lookup |
| --- | --- | --- |
| `catalog_problems` | `problem_id INTEGER PRIMARY KEY AUTOINCREMENT`. `problem_type TEXT NOT NULL` limited to the six values above. `diagnostic_message TEXT NOT NULL` requires nonempty text without NUL. `resolution_data_json TEXT` is SQL NULL or a valid JSON object. | |
| `catalog_problem_tracks` | `problem_id INTEGER NOT NULL`, `track_id INTEGER NOT NULL`. The composite primary key is `(problem_id, track_id)`. The foreign keys reference `catalog_problems.problem_id` and `tracks.track_id`, both with `ON DELETE CASCADE`. | `ix_catalog_problem_tracks_track_id` on `track_id` |
| `catalog_problem_paths` | `problem_id INTEGER NOT NULL`, `relative_path TEXT NOT NULL` with nonempty text without NUL. The composite primary key is `(problem_id, relative_path)`. The problem foreign key cascades on deletion. Paths can refer to files with no catalog entry. | `ix_catalog_problem_paths_relative_path` on `relative_path` |
| `catalog_maintenance_state` | `id INTEGER PRIMARY KEY` with `CHECK (id = 1)`. `last_successful_reconciliation_at TEXT` is nullable and uses the existing UTC ISO-8601 text format with microsecond precision and a `Z` suffix. Migration initializes row 1 with SQL NULL. Ordinary operations preserve this row. | |

The association tables define membership as unordered sets. Structured JSON
may repeat an associated ID or path to identify its role in the problem.
Resolution data records observations from reconciliation. Before making any
changes, future assisted resolution must revalidate applicable catalog records
and physical files.

The persistence layer accepts optional JSON objects with nested JSON values.
It serializes them as compact, key-sorted JSON, rejects non-finite numbers
and non-string object keys, and returns decoded objects. SQLite checks text
storage and strict JSON validity before checking the top-level object type.
It rejects malformed JSON, non-object values, JSON null, JSON5 non-finite
tokens, and binary values. SQL NULL represents absent data. Future analysis
and resolution code defines any type-specific payload structure or association
rules. The generic layer validates common fields, uses the catalog's portable
relative-path convention, and performs no physical filesystem checks.

#### Persistence interface

`who_sings_that.database.catalog_problems` exposes the following functions
through the caller's SQLAlchemy `Session` from the application SQLite engine.
The ORM maps the four tables in `database.models`. `NewCatalogProblem`
carries the input facts. `StoredCatalogProblem` carries the assigned ID,
typed classification, diagnostic, complete association sets, and decoded
optional data. `CatalogMaintenanceState` carries the optional timestamp.

| Function | Behavior |
| --- | --- |
| `list_problems(session)` | Return all current problems by ascending ID. |
| `get_problem(session, problem_id)` | Return the complete problem or `None` if absent. |
| `find_problems_by_track(session, track_id)` | Use the reverse track index and return complete problems by ascending ID. |
| `replace_problems(session, problems)` | Delete the old collection and insert the new one, returning the newly assigned problems. An empty input clears the collection. |
| `add_problem(session, problem)` | Insert one problem and its associations and return the stored problem. |
| `delete_problems(session, problem_ids)` | Delete the specified problems and their associations. Absent IDs have no effect. |
| `get_maintenance_state(session)` | Read the singleton. |
| `set_last_successful_reconciliation_at(session, completed_at)` | Normalize an aware completion datetime to UTC and write the singleton. |

Read calls return each complete result from a single SQL statement. All
mutations participate in the caller's transaction. The caller uses the same
session for catalog writes, problem replacement or other problem writes, and
the maintenance timestamp update. Commit at the end of the operation and
roll back all participating writes on failure. Problem replacement deletes rows
without resetting the AUTOINCREMENT sequence. Previously committed problem
IDs are never reused by ordinary operations, which prevents a stale browser
request from targeting a newly reported problem with the same ID.

#### Application lifecycle

- A successful reconciliation or rebuild atomically replaces the current
  problem collection and records its completion time in the same transaction
  as the catalog changes. Every inserted problem receives a new identity.
- A failed or canceled reconciliation or rebuild preserves the previous
  collection and timestamp.
- Assisted resolution explicitly deletes resolved or invalidated problems and
  inserts newly formulated problems when needed, all in the same transaction.
- When deleting catalog records, including optional deletion during playlist
  substitution, identify and remove every associated problem before removing
  the affected track IDs. The operation
  is atomic. SQLite track cascades remove only link rows. Application-level
  invalidation removes the whole problem, including any diagnostic and
  resolution data that would otherwise survive.
- External file changes leave reported problems intact until reconciliation.
  The maintainer can correct problems through available assistance or external
  tools and then reconcile again. A removed problem can reappear if the
  underlying issue remains. An empty collection alone does not establish that
  the physical library is problem-free.

The timestamp starts as NULL and records only the completion of the last
successful comprehensive reconciliation or rebuild. Assisted resolution,
ordinary problem changes, catalog record deletion or replacement, and
external corrections leave it unchanged. The current collection has no
history, acknowledgment, dismissal, or manual mark-as-resolved state.

#### Migration and rollback

Revision `0011_catalog_problems` follows `0010_track_fingerprints`. The
additive upgrade creates the four tables, checks, indexes, foreign keys, and
initial singleton. The problem collection starts empty. Existing track
diagnostics and physical files play no part in initialization. The online
migration uses the existing SQLite `BEGIN IMMEDIATE` strategy to keep
schema changes, seed data, and Alembic stamping atomic. Downgrade drops
the four tables in dependency order, discarding their contents and the
problem ID sequence. It preserves all prior schema, data, and sequence values,
including fingerprints and track IDs. Re-upgrade creates an empty collection
and a NULL timestamp with a fresh problem sequence.

### 61.7 Catalog deletion, replacement, and assisted resolution

All catalog mutations follow Section 61.9. Before committing an assisted
resolution, verify that the referenced catalog records and relevant problem
conditions remain applicable. Reject unsafe or stale requests with explicit
operational errors. Apply each action atomically and update or remove affected
problem entries consistently with the committed result.

#### Delete Songs

Allow deletion of any catalog record and support multiple selected records.
Show affected playlists and require explicit confirmation. In one transaction,
remove selected catalog records and their direct playlist membership references.
Preserve unrelated compositions and completed-game history. Derived
memberships and counts reflect the changed direct sets. If the physical file
remains, a later reconciliation may import it with a new ID. Former playlist
memberships are never automatically restored.

#### Replace in Playlists

The maintainer selects an original song with direct memberships and a
different healthy replacement using administrative search, sorting, Song
Details, and preview. The confirmation distinguishes a membership transfer
from an existing replacement membership. Playlist substitution keeps both
catalog records by default. An initially unchecked option adds deletion of
the original record and its associated problems to the same transaction.
Both choices deduplicate direct memberships and preserve the replacement
identity, physical files, and completed-game history.

#### Resolve a recording-fingerprint conflict

Offer assistance for eligible two-record conflicts with healthy corresponding
files. Use the same problem-local numbering as the diagnostic panel. Show
stored metadata and current physical observations separately, including
previews of the current files. Initially neither record is selected.
Selecting a survivor exposes the resolution summary, playlist impact,
mandatory deletion warning, and red Resolve Conflict action. Validate
persisted facts and current files before atomically combining memberships,
deleting the redundant catalog record, updating the survivor and recording
the remaining duplicates. Missing owners, complex ownership components and
conflicts with blocked admissions require external resolution.

#### Resolve an ambiguous relocation

Show the matching paths and let the maintainer choose the intended path or
cancel. Confirmation updates the existing catalog record and preserves
identity, insertion time, and memberships. Record the remaining copies
as a duplicate-file problem. Cancel leaves the problem unresolved.

#### External resolution

Show useful diagnostics and paths for malformed filenames, invalid MP3s,
individually unreadable files, and similar problems. The maintainer repairs
the physical library externally and reconciles again. Specialized WST
repair tools are outside scope.

### 61.8 Operational failures and cancellation

Discovery distinguishes unsuccessful individual MP3 observations from fatal
operational failures under Section 61.5. Analysis determines which individual
observations produce Catalog Problems. Abort on operational failure and
preserve the catalog, playlists, current problems, and maintenance timestamp.
Present a standard semantic ERROR dialog with useful diagnostics once the
administrative UI is available. Operational diagnostics stay outside the
persistent problem collection.

The engine accepts cooperative cancellation during Discovery and Analysis
and checks again immediately before entering Database Update. Once that
phase begins, cancellation is unavailable. Successful cancellation leaves
persistent data untouched and transaction failure rolls back all changes.
Increment 4 coordinates server-side cancellation requests with the engine's
authoritative transition into Database Update.

### 61.9 Server ownership and gameplay coordination

Increment 4 coordinates server-managed catalog maintenance around the
synchronous engine in Section 61.5. Decisions 37–45 define the implemented
contract and the boundaries for the next catalog assignments.

**Decision 37 — Maintenance Operation Controller.** The application lifespan
owns one `MaintenanceOperationController`. A successful admission starts a
thread that calls `reconcile_catalog` with the lifespan's SQLAlchemy engine
and configured music root. The controller owns the operation ID, type,
reservation, latest snapshot, cancellation state, and terminal outcome.
The request, browser connection, and administrative page can end while the
operation continues. The controller retains one operation and has no queue,
automatic retry, or persistent history.

**Decision 38 — Mutual exclusion with gameplay.** The application event loop
serializes maintenance admission and the Game Controller's synchronous
`CreateGameRequest` dispatch. Both paths check and establish their reservation
or game in one turn without an `await`. Maintenance start runs on that loop,
and the Game Controller checks the reservation before loading settings and
establishing a game. The Game Engine and its state transitions are preserved.
Only `NO_GAME` admits maintenance. A lobby, started game, or retained
`FINISHED` game must be closed first. Game creation during maintenance uses
the existing WebSocket command error and existing player message presentation.
Rejected requests are returned to the caller without being queued for retry.

**Decision 39 — Operation state and lifetime.** Status begins `idle`. Each
start allocates a UUID and replaces the previous snapshot. A `running`
operation holds the reservation and then publishes `succeeded`, `canceled`,
or `failed`. Each terminal outcome releases the reservation. Terminal
snapshots stay available until another start or application restart.
Worker startup failure publishes a failed snapshot, releases the reservation,
and returns an unavailable response to the caller.

**Decision 40 — Cooperative cancellation.** Cancellation targets the current
operation UUID. An accepted request records a pending flag and disables
further actionable cancellation while the state remains `running`.
Repeated requests for the same pending or canceled operation are harmless.
An obsolete UUID cannot cancel a newer operation. At the reconciliation
engine's final phase-aware checkpoint, the controller checks pending
cancellation and closes the window under the same lock used by the
cancellation request. If the worker passes this checkpoint, subsequent
cancellation is rejected and Database Update proceeds. A successful
commit always produces `succeeded`. An in-flight blocking filesystem
operation must return or fail before a cooperative checkpoint can run.

**Decision 41 — Latest progress and polling.** Status exposes an immutable
snapshot with phase, Discovery or Analysis stage, current relative directory
where applicable, discovered count, inspection total when known, examined
count, healthy and unhealthy counts, and inspection fraction from 0 to 1.
A null fraction indicates indeterminate progress. Counts from Discovery
remain available during Analysis and Database Update. The worker publishes
progress and outcomes under a short lock, which also protects reads and the
cancellation gate. Filesystem inspection, database work, and worker joins
run outside that lock. The administrative page polls ordinary HTTP status every 250 milliseconds
while observing a running operation and approximately every two seconds when
inactive. Section 61.13 defines the single progress bar.
There are no artificial phase display delays.

**Decision 42 — Orderly shutdown.** Lifespan shutdown stops maintenance
admission, asks a cancelable worker to stop cooperatively, and lets Database
Update finish after the cancellation window closes. The lifespan waits for
the worker to exit using an off-loop join before disposing of the engine.
Reconciliation owns its own read and write database scopes. The worker
shares the lifespan's engine and receives no request session. Foreground
Ctrl-C uses normal server shutdown. A stalled filesystem or NAS can delay
graceful shutdown. A restart begins Idle without resuming interrupted
operations. SQLite transaction recovery handles unexpected termination.
The reservation is local to one application-server process. Multiple
server workers or processes sharing the same database are outside the
deployment contract. Active-game persistence is out of scope. Production
systemd service configuration and installation instructions are deferred
to v1.0.0 production readiness.

**Decision 43 — Failure reporting.** Status includes a concise public
explanation on failure, including a distinct stale-plan explanation.
Server logs retain the operation ID, exception details, and traceback.
Ordinary cooperative cancellation has no error traceback. A successful
commit may report Catalog Problems as part of its summary. Failures release
the reservation and require explicit operator initiation of a fresh run.

**Decision 44 — Administrative access during maintenance.** Catalog reads,
searching and preview, Song Details, Catalog Problems browsing, and
ordinary playlist creation and editing remain available in the design.
Reconciliation is the only served catalog mutation in Increment 4.
The existing catalog routes read stored data and serve preview media.
Legacy `scan_music_library()` and `import_tracks()` are standalone
Python operator helpers with no server route or service caller. When
using them against the server's catalog, run them offline with the server
stopped. Future catalog deletion, replacement, assisted resolution, and
competing maintenance must use the same server-side admission boundary.
Rebuild-specific playlist coordination is specified in Section 64.

**Decision 45 — Administrative HTTP interface.** All three operations use
the existing trusted-LAN administrative router and access policy in Section
60.9, with `Cache-Control: no-store` and the existing `detail.code` and
`detail.message` error shape. No gameplay token or Songmaster role is
required under that policy.

| Method and route | Successful response |
| --- | --- |
| `POST /api/admin/maintenance/reconcile` | `202` with `operation_id`. Execution proceeds independently. |
| `GET /api/admin/maintenance` | `200` with the current or last snapshot. |
| `POST /api/admin/maintenance/{operation_id}/cancel` | `200` with the pending or already canceled snapshot for that UUID. |

A snapshot includes `state`, `active`, `operation_id`, `operation_type`
(`reconcile`), `progress`, `cancellation_available`, `cancellation_pending`,
`result`, and `failure`. Success includes the committed `summary` and
`elapsed_seconds` from reconciliation, measured through commit.
`409` covers a game in progress, already reserved maintenance, or unavailable
cancellation. Cancellation of an unknown or obsolete UUID returns `404`.
Malformed UUIDs return `422`. Shutdown and worker startup failure return
`503`. Rebuild reuses the controller and the status and cancellation routes
(Section 64).

### 61.10 Administrative navigation and Catalog Songs

**Decision 46 — Catalog Songs.** The approved tab order is Playlists,
Catalog Songs, Catalog Problems, Playback and Scoring, and Game History.
Decision 102 combined the two planned settings entries into a modal action.
Opening `/admin` selects Playlists. The workspace links and settings action sit
to the right of the title in the existing
dark blue administrative header. The current workspace link uses gold text
and an underline. The existing dark blue headings, light blue-gray workspaces,
gold actions, and semantic feedback styles apply.

Catalog Songs loads the complete persisted catalog in one request. Its
independently scrolling table has stationary column headings, filters, counts,
and controls. Artist, Title, Length, File Size, Relative Path, Date Added, and
Status are sortable. The initial order is Artist then Title, ascending.
Catalog Songs follows the natural ordering, fixed ascending tie-breakers,
and missing-last behavior in Section 60.10. The selected column determines
the ordering independently of previous sorts. Artist, Title, and Relative
Path use the extra width on wide displays. Length, File Size, Date Added,
and Status stay compact, and Length and File Size align right.
The browser applies Boolean Artist and Title expressions, recursive directory
filtering including the catalog root, and stored status filtering. Available
tracks have valid media and no stored media diagnostic. Metadata review can
coexist with availability. The status filter also offers Metadata needs review
and Media problems. Search Help shares the playlist editor's Boolean
explanation and adds guidance on Catalog Songs filters. Expanded help uses
available vertical space. Preview Song, Song Details, Reconcile Catalog, and
Refresh Table are available. The Catalog Songs heading stays to the left
of the actions. The actions share one row when space allows and wrap into
right-aligned rows beside the heading on narrower windows. Assignment D
adds Replace in Playlists and Delete Songs. Rebuild Catalog belongs to
Assignment F and will also start here.

**Decision 47 — Selection.** The recording table uses the playlist editor's
row selection, Ctrl toggle, Shift range, and keyboard navigation. Ctrl+A
selects all matching rows in the table, including rows outside the viewport.
Search inputs keep normal text selection. Sorting preserves selected
identities. Filtering removes identities that leave the matching set.
Preview Song and Song Details require one selection. Preview Song also
requires stored media availability.

**Decision 48 — Refresh and context.** Refresh Table retrieves persisted catalog
contents. Refresh Table and successful reconciliation clear selection and return the
table to the top. Artist and Title expressions, Status, and sort survive.
Directory survives while it remains represented, otherwise it resets to All
directories. Navigation keeps workspace context in page memory. Reload starts
a fresh session.

**Decision 49 — Preview.** Catalog Songs, Song Details, and Playlists share
the existing standalone preview session and player window. Closing Details,
changing selection, and switching workspaces leave playback running. A new
Preview request uses the same window. Catalog Songs and Details disable
Preview for stored missing, inaccessible, or invalid media. The media route
still checks the file when playback is requested. Preview is available during
gameplay and reconciliation.

### 61.11 Song Details

**Decision 50 — Song Details.** The read-only modal shows Song
Information (Artist, Title, Length, File Size, Relative Path, Date Added, and
the grouped recording fingerprint), Catalog Problems (Status, Metadata Source,
Media Status, and persisted diagnostics), and Playlist Membership (Direct,
Inherited, or Both). Membership follows the full chain of composite playlists
and lists each containing playlist once. Empty diagnostics and membership and
an unavailable fingerprint are labeled. Dark blue heading bars with white
text separate the three sections. Compact, accessible copy icons accompany
relative path, fingerprint, and individual diagnostic messages. On trusted-LAN HTTP, the
dialog attempts browser copy and selects the text for manual copying when
clipboard access is unavailable. Preview Song and Close use the existing
standalone player and modal behavior.

`GET /api/admin/catalog` retains its existing stored-track contract.
`GET /api/admin/catalog/{track_id}/details` returns the same stored track
record, the formatted fingerprint or null, a deduplicated list of stored
diagnostic messages, and playlist entries with `is_direct` and `is_inherited`.
The new route uses one SQLite read snapshot for recording facts, diagnostics,
and reverse playlist traversal. Catalog and Details do not inspect music
files. Both use the existing administrative access policy and no-store
responses. Unknown recording IDs return the existing `track_not_found` error.

### 61.12 Catalog Problems workspace

**Decision 55 — Layout and navigation.** Catalog Problems follows Catalog Songs
in the existing administrative header, with Playlists selected by default.
The workspace shows the heading, gold **Refresh Table** action, last successful
reconciliation timestamp, **Problem Type** filter, and total and matching counts.
The independently scrolling table and contextual **Problem Details** panel
share the available height. Drag the horizontal divider or use its Up, Down,
Home, and End keys to resize the panels. The sortable columns are **Problem Type**,
**Artist / Title or File**, and **Resolution**. The initial problem type sort is
ascending. Sort naturally with case and accent variants equivalent, missing
subjects last, fixed ascending secondary keys, and problem ID as the final
tie-breaker.

**Decision 56 — Selection and refresh.** Initially the detail panel prompts
the maintainer to select a problem. Click a row or use the standard
single-selection table keys. Sorting preserves selection, and filtering retains
it while the row matches. Header navigation retains filter, sort, selection,
both scroll positions, and divider setting in the current page session.
**Refresh Table** rereads persisted problems, preserves filter and sort, clears
selection, and returns the table to the top. A successful reconciliation
also clears the prior selection.

**Decision 57 — Classification.** Display **Assisted** or **External** as
ordinary text. Ambiguous relocation is Assisted. Missing file, Duplicate
song, Invalid media, and Invalid metadata are External. The server uses the
persisted reconciliation assistance candidate and confirms that two associated
records, one direct conflict, and healthy corresponding file observations
are present, with no blocked admissions. Complex conflicts and insufficient
evidence yield External. This is presentation only. Section 61.7 governs
the future assisted workflows and their applicability checks.

**Decision 58 — Status and observation.** Display the last successful
reconciliation time, or indicate that there is none. An empty collection
without a successful reconciliation displays **INFO: The catalog has not
yet been reconciled.** A successfully reconciled empty collection displays
**SUCCESS: No outstanding catalog problems.** A filter that excludes every
outstanding problem shows **No matching catalog problems** and the total
and zero matching counts. One page-wide maintenance observer refreshes
the visible Catalog Problems workspace after a successful commit or marks
its cache stale and reloads on return. The prior collection remains
available during maintenance and following cancellation or failure. Each
successful operation is processed once.

**Decision 59 — Contextual details.** Details describe the last committed
findings. They use dark blue section headers, aligned fact labels, compact
association tables, and the accepted unframed copy icons for paths,
fingerprints, and diagnostics. Copy uses the existing clipboard and HTTP
fallback. Missing file shows the expected path and stored fingerprint.
Duplicate song shows the retained catalog record, shared fingerprint, and
associated paths, with explicit verified and unverified owner qualifications.
Ambiguous relocation shows the original catalog record and every candidate
with its available observation in natural path order. A conflict shows one
section per affected song with the file path, a compact catalog/file
comparison, and file metadata and media status. Catalog details split into
original and retained rows when their relevant facts differ. Claims retain
causal order and show rejected changes and blocked admissions when present.
Affected catalog records receive sequential, problem-local references in
heading order. The claims and additional-file tables use those numbers,
with the full song name shown on hover or keyboard focus. The reference
columns stay compact, and grouped fingerprints and copy icons stay together
while descriptive columns wrap.
Invalid media and Invalid metadata show
the affected file, available artist and title, inspection diagnostics and
metadata source. Metadata that was unexamined is identified as such. Missing
optional facts are omitted or indicated as unavailable. Values are rendered
as text, preserving stored Unicode and full fingerprints. Version 1
fingerprints are displayed and copied in groups of four hexadecimal digits,
as in Song Details. Diagnostic prose uses sentence case while copying the
exact diagnostic. Exact associated catalog IDs are available under a
disclosure control.

**Decision 60 — Resolution guidance.** The final section describes practical
next steps for the specific finding. Restore or locate a missing file,
or consider future deletion of an obsolete catalog record. Review duplicate
paths before removing any unwanted copies externally. Identify the intended
candidate for an ambiguous relocation. Future assistance for a simple
fingerprint conflict will help choose the retained catalog identity.
Investigate linked or otherwise ineligible conflicts externally. Repair or
replace invalid MP3s and correct filenames or embedded metadata as appropriate.
Reconcile after external changes. Who Sings That? leaves physical MP3s
untouched. Assignment D owns assisted actions and catalog changes.

**Decision 61 — Results navigation.** The **View Problems** button in
Reconciliation Results is enabled only for a successful committed summary
with outstanding problems. It closes the dialog, opens Catalog Problems,
and reloads the collection with **All Problem Types**, no selection, and
the table at the top. The existing sort and divider position are preserved.
Reconciliation remains a Catalog Songs action.

#### Read-only HTTP interface

| Method and route | Successful response |
| --- | --- |
| `GET /api/admin/catalog-problems` | Last successful reconciliation timestamp or null, total count, and all persisted problem summaries. Each summary has an ID, type, server classification, and available subject facts. Filtering and matching counts are computed locally. |
| `GET /api/admin/catalog-problems/{problem_id}` | Summary, diagnostic message, exact associated catalog IDs and paths, and structured facts for the detail panel. |

Both routes use the trusted-LAN administrative access policy and no-store
responses. The list reads problems and timestamp from one SQLite read
snapshot. Detail is a single persisted lookup. Obsolete IDs return
`404 catalog_problem_not_found`. The browser discards outdated detail
responses, including responses to selections superseded by a refresh.
Problem IDs and nested track identities cross the HTTP boundary as decimal
strings. Wide diagnostic integers are also sent as strings when needed
for exactness. Browsing and Refresh Table use no music-file inspection or
reconciliation.

#### User-facing terminology

Use **song** for music in the catalog or a playlist, **file** for a physical
MP3, and **catalog record** when the database identity matters. Avoid
unnecessary use of “recording” in new user-facing labels, messages, and
guidance. Internal enumeration values, diagnostic facts, database fields,
and technical names retain their established meaning. The problem types
are presented as **Missing file**, **Duplicate song**, **Ambiguous relocation**,
**Fingerprint conflict**, **Invalid media**, and **Invalid metadata**.

Before v1.0.0, audit existing user-facing terminology, including Catalog
Songs reconciliation progress and results. Eventual wording includes
“Enumerating files…”, “Inspecting files…”, “Files examined”, “Unchanged
songs”, “Updated songs”, “Relocated songs”, and “New songs”. Decision 122
selects **Files examined** for the physical-inspection count in B3.

### 61.13 Maintenance progress and results

**Decision 51 — Reconciliation initiation.** Reconcile Catalog immediately
requests server admission using Section 61.9. The start button disables
while the request is outstanding. On acceptance, the Catalog Songs view
opens the progress dialog and offers Reconciliation Progress while the
operation is active. Reconciliation Progress also works for a run started
in another browser.
Start conflicts use the existing administrative error presentation and
require an explicit retry.

**Decision 52 — Progress and cancellation.** One progress bar and a short
message reflect the latest server phase.

| Status message | Progress bar | Additional information |
| --- | --- | --- |
| Enumerating recordings… | Indeterminate | Current directory and discovered count |
| Inspecting recordings… | Determinate | Directory, examined and total counts, percentage, healthy and unhealthy counts |
| Analyzing catalog… | Indeterminate | Cancellation availability from the server |
| Updating database… | Indeterminate | Transaction completion message and disabled Cancel |

Cancel requests cooperative cancellation for the observed UUID. The
server governs the cancellation window. When it reports cancellation pending,
the dialog displays Canceling… and keeps Close available. A late request can
be rejected during Database Update and the dialog continues to observe the
actual result. Close dismisses the dialog and leaves the operation and polling
running. Short phases can pass between polls.

**Decision 53 — Results and terminal outcomes.** Success displays the server's
committed elapsed time, examined, unchanged, updated, relocated, new, and
total catalog counts, including zeros, under Reconciliation Summary.
The Catalog Problems section shows the nonzero problem categories or a
no-problems message and distinguishes the total outstanding count.
Both sections use dark blue heading bars with white text. The SUCCESS
message remains the operational outcome when problems are present. Canceled and failed outcomes show
a short message, including the server's public failure explanation when
available. View Problems follows Decision 61 in Section 61.12.

A run observed in progress presents its outcome automatically when
Catalog Songs is visible, even if Progress was closed. While Playlists is
visible, successful results remain available through Reconciliation Results
and any cancellation or failure message appears in Catalog Songs. A prior
completed run discovered at page load offers Reconciliation Results without
opening a dialog. A dismissed outcome stays dismissed. The results remain
available for the server's current successful operation until another
operation begins or the server restarts.

**Decision 54 — Page-wide observation.** The administrative page requests
status on load and polls every 250 milliseconds during maintenance and
approximately every two seconds otherwise. It allows one outstanding
status request at a time, retries status after temporary connection failures,
and continues across tabs. Operation UUIDs and invalidation of pending
reads after mutation responses keep obsolete cancellation and status
responses from changing the current display. A newly observed successful
commit refreshes visible catalog contents or marks the cached catalog for
reload on return. Each completion is processed once. Observation uses
the existing HTTP maintenance interface.

### 61.14 Portable playlist export and import

Portable playlist export and import preserve curated playlists independently
of the catalog and playlist identities of an installation. Assignment E
implements Decisions 73–85 in the Playlists workspace. Section 63 records
the implementation, verification, and owner acceptance procedure.

The v1 JSON format preserves playlist descriptions, direct song references
by artist and title, and direct child references by playlist name. Selected
exports include the complete child dependency closure. Export All Playlists
produces the same format with every saved definition. A shared child appears
once. Catalog records with the same normalized artist and title can collapse
to one exported reference per playlist. Catalog records without a usable
stored artist or title have no portable reference. Both omissions are
reported by export.

The one-time v1.0.0 production initialization includes conversion of the
owner’s legacy Android playlist directory to v1 portable JSON, then import
through WST. A permanent Android conversion utility is outside the
development scope.

### 61.15 Rebuild Catalog

Rebuild establishes a fresh song catalog and deletes existing playlists.
Independent playlist export and import provide optional preservation.
Reuse reconciliation discovery, metadata extraction, validation, recording
fingerprint uniqueness, problem reporting, server operation management,
progress, cancellation, and failure handling.

1. **Discovery.** Inspect the complete physical music library.
2. **Analysis.** Construct a replacement catalog of healthy, fingerprint-unique
   recordings and a replacement problem collection.
3. **Database Update.** In one SQLite transaction, delete existing playlists,
   catalog records, and problems, populate the replacements, and update the
   last-successful-maintenance timestamp.

Allocate new catalog IDs and insertion timestamps. Preserve ID non-reuse
and retain the SQLite sequence. Preserve completed-game history and
unrelated installation settings. Discovery and Analysis leave existing
catalog and playlist data intact.

#### Destructive confirmation

Before starting, show a prominent dialog explaining the permanent removal
of existing catalog records and playlists and the replacement of the catalog
and problem collection. Show current catalog song, playlist, and problem
counts. Explain that physical music files, completed-game history, playback
preferences, and scoring configuration are preserved.

Include an ordinary gold **Export All Playlists…** action using the same
export implementation available elsewhere. The browser handles the download
and destination as usual. Export is optional, leaves the dialog open, and
does not initiate rebuild. The maintainer can still proceed or cancel. The
confirmation uses the shared portable export implementation.
Provide an ordinary **Cancel** action and a prominent red final
**Rebuild Catalog** action. Bind confirmation to the data presented so it
cannot silently authorize destruction of materially different data.
Coordinate confirmation and export with concurrent writers as specified
in Section 61.9.

#### Initializing the v1.0.0 production installation

Production starts with a fresh database created by the standalone initializer
in Assignment E. Assignment G populates its catalog using Rebuild Catalog.
Development playlists, completed-game history, playback preferences, scoring
settings, and identity sequences are excluded. Initial settings
come from the fresh installation defaults. Ordinary Rebuild Catalog on an
existing installation keeps its history, settings, and catalog ID sequence
as specified above. Both procedures leave all physical music files intact.

### 61.16 Implementation and acceptance sequence

| Increment | Scope |
| --- | --- |
| 0 | Documentation baseline. Complete and accepted. |
| 1 | Read-only dependency assessment (1A) and removal of manual song enable/disable functionality (1B). Complete and physically accepted on December 12, 2026. |
| 2 | Fingerprint uniqueness and Catalog Problems persistence. Both increments complete and accepted on December 13, 2026. |
| 3 | Catalog Reconciliation Engine. Increments 3A through 3G are complete and accepted. |
| 4 | Server-managed maintenance operations, progress, cancellation, and gameplay exclusion. Complete and accepted through automated verification. |
| 5 | Catalog Songs workspace and Song Details dialog. Complete and accepted. |
| 6 | Reconciliation controls, progress dialog, and results dialog. Complete and accepted. |
| 7 | Catalog Problems workspace. Complete and accepted. |
| 8 | Catalog deletion, song replacement, and assisted problem resolution. Complete and accepted. |
| 9 | Portable playlist export/import. Complete and accepted. |
| 10 | Rebuild Catalog, including optional playlist export. Complete and accepted. See Section 64. |
| 11 | Integrated catalog administration verification. Complete and accepted. See Section 64. |

| Assignment | Delivery sequence |
| --- | --- |
| A | Increment 4 — Server-managed maintenance operations |
| B | Increments 5 and 6 — Catalog Songs workspace, Song Details, reconciliation controls, progress, and results. Complete and accepted. |
| C | Increment 7 — Catalog Problems workspace. Complete and accepted. |
| D | Increment 8 — Catalog deletion, replacement, and assisted resolution. Complete and accepted. |
| E | Increment 9 — Portable playlist export/import. Complete and accepted. |
| F | Increments 10 and 11 — Rebuild Catalog and integrated catalog maintenance verification. See Section 64. Complete and accepted on administrative assets v37. |

Group work into cohesive implementation assignments. Close implementation,
automated verification, and documentation together. Use risk-proportionate
tests with the coverage needed for each change. Use automated verification
as acceptance for programmatically verifiable behavior, without duplicate
acceptance harnesses. Reserve operator acceptance for meaningful human
judgment and actual environmental verification. Use isolated temporary
database fixtures and synthetic music trees for automated verification.
Keep the regular development database, its backups, and the maintainer's
actual music files untouched during implementation and acceptance testing.

Preserve accepted playlist editor behavior apart from removal of manual
song enable/disable presentation. Avoid unrelated refactoring and UI
redesign.

**Acceptance responsibilities from Assignment F onward.** Codex owns
functional acceptance, including isolated end-to-end verification of the
maintenance workflow and investigation of regression failures. The owner
primarily evaluates appearance, wording, readability, layout, and
interaction ergonomics. Section 64 provides the isolated visual fixture
and results for Assignment F.

Playback and Scoring and Game History administration followed catalog
administration in v0.3.0 (Sections 65 and 66). Section 68 consolidates the
remaining production-readiness work.

#### Increment 3 delivery sequence

| Subincrement | Scope | Status |
| --- | --- | --- |
| 3A | Record and reconcile the approved detailed engine design in PROJECT.md. | Documentation complete |
| 3B | Implement the Discovery Snapshot representations, catalog snapshot retrieval, enumeration, deterministic path ordering, inspection, failure handling, and Discovery callbacks. | Complete and operator accepted on December 13, 2026. |
| 3C | Implement pure analysis foundations for exact paths, unchanged and updated tracks, unhealthy observations, missing tracks, fingerprint relocations, and ambiguous relocations. Identify behavior that depends on global fingerprint ownership in 3D. | Complete and operator accepted on December 13, 2026. |
| 3D | Complete pure analysis with final-state ownership, safe transfers, chains and exchanges, established identity conflicts and dependencies, missing-record conflicts, competing established tracks, new admission and duplicate selection, final problem generation, the plan, and summary statistics. | Complete and operator accepted on December 13, 2026. |
| 3E | Implement atomic Database Update with stale-plan validation, fingerprint release and reassignment, updates and insertions, problem reference resolution and replacement, and the maintenance timestamp. | Complete and accepted on December 13, 2026. |
| 3F | Implement the synchronous entry point, phase reporting, progress callbacks, cooperative cancellation and its final boundary, and distinct outcomes. | Complete and accepted through integrated verification. |
| 3G | Verify and accept the complete engine through automated integration and regression testing. | Complete and accepted. |

Verify and commit each implementation subincrement independently before
proceeding where practical. Use controlled isolated databases and synthetic
physical recording fixtures for integrated verification as appropriate.
Any later exercise against the regular development catalog and actual music
collection requires explicit authorization.

#### Increment 2A progress

Increment 2A.1 implements fingerprint generation and focused unit tests.
The pure catalog helper is available for future persistence, migration,
maintenance, and diagnostics. Its text normalizer is available for future
portable playlist import matching. All 46 fingerprint cases and all 820
Python regression tests passed. Ruff and Git whitespace checks passed.

Increment 2A.2 provides a standalone audit under `tools/` so it can be
run directly from the checkout without an installed application command.
From the project root with the project environment installed, run:

```bash
.venv/bin/python tools/audit_catalog_fingerprints.py wst-development.sqlite3
```

Section 34.1 identifies this as the regular development database. The
audit opened it in SQLite read-only mode and used only stored catalog
values. Its stored revision was `0007_scoring_configuration`. The audit
found 4,101 records and 4,101 distinct valid fingerprints, with zero invalid
records, duplicate groups, duplicate-group records, or redundant records.
The audit left the database and its backup intact. Increment 2A.3 was
unnecessary because there were no duplicate or invalid fingerprints.

Increments 2A.4 and 2A.5 implement schema enforcement, migration, and initial
catalog import integration. An isolated copy of the regular development
database upgraded through `0008_playlist_inclusions`,
`0009_remove_track_enabled`, and `0010_track_fingerprints`. All 4,101 stored
fingerprints matched the values computed before upgrade. Original track
fields, memberships, history, settings, and sequence values were preserved.
SQLite integrity and foreign-key checks passed.

Automated fixtures verified upgrade, downgrade, and deterministic
re-upgrade with wide track IDs, nested playlists, completed history,
non-default settings, and sequence high-water marks for populated and
empty catalogs. A duplicate migration and a failure injected during
revision stamping each preserved the original database byte for byte.
Schema and import tests verified format and uniqueness enforcement, multiple
NULLs, and whole-batch rollback. All 77 focused cases passed, including the
46 original fingerprint cases. The full Python suite passed 838 tests.
Ruff lint, formatting checks for new files and changed Python lines, and
Git whitespace checks passed.

#### Increment 2A operator acceptance

All three phases and both PA3 subphases passed on December 13, 2026.
The operator identified no defects. Increment 2A and all applicable
implementation checkpoints are complete and accepted. Increment 2A.3
was unnecessary.

- **PA1 — Multi-revision upgrade and data preservation.** An isolated copy
  of the actual development database upgraded from
  `0007_scoring_configuration` through revisions 0008 and 0009 to
  `0010_track_fingerprints`. All 4,101 catalog records retained their IDs,
  timestamps, metadata, and diagnostics. All 4,101 fingerprints matched the
  expected distinct valid values by track ID, with zero duplicate groups
  and zero invalid fingerprints. The upgrade preserved three playlists,
  128 direct memberships, 21 completed games, 51 participant records,
  21 historical playlist records, 24 Songmaster events, and 951 historical
  deck entries. Playback preferences and scoring configuration were preserved,
  and the track identity sequence remained at 4,101. SQLite integrity,
  foreign-key checks, and the standalone fingerprint audit passed.
  The fingerprint map verification SHA-256 digest was
  `a4549b3634454a4e816b4bb2a298ccbf90b969f39139695a092a7637a8ef05bc`.
- **PA2 — Downgrade and deterministic re-upgrade.** Downgrade to 0009
  removed the fingerprint column, check constraint, and unique index.
  Original catalog data, track identities, sequence values, playlists,
  history, and configuration were preserved. Re-upgrade to 0010 regenerated
  all 4,101 fingerprints identically and reproduced the PA1 digest.
  SQLite integrity and foreign-key checks passed in both directions.
- **PA3.1 — Duplicate migration rejection.** Alembic rejected the upgrade
  of a revision-0009 fixture containing two duplicate groups across four
  records and reported both groups as identical canonical inputs. The
  database remained at 0009 with no fingerprint column or index. All
  records and all four direct playlist memberships were preserved. The
  database matched its pristine reset copy byte for byte. SQLite integrity
  and foreign-key checks passed.
- **PA3.2 — Atomic duplicate import rejection.** The production import
  rejected a duplicate within an incoming batch and a duplicate conflicting
  with an existing catalog record. Both attempts resulted in zero inserts.
  Catalog records, playlists, memberships, and the identity sequence were
  unchanged.

The automated verification above stands. The JavaScript and Firefox suites
were not rerun because Increment 2A introduced no browser-facing changes.
The operator verified removal of the temporary acceptance kit at
`/tmp/wst-increment-2a-acceptance.tKrs3vQi`. The regular development database,
its backups, and the actual music collection were untouched.

#### Increment 2B implementation

Section 61.6 records the Catalog Problems schema, persistence interface,
transaction boundary, lifecycle, and timestamp policy.

All 64 focused Catalog Problems tests passed. Isolated fixtures verified
ORM and SQLite schema agreement, constraints, indexed lookups, UTC timestamp
storage, wide track IDs, UTF-8 data, identity non-reuse, and caller-owned
commit and rollback across catalog, problem, and maintenance writes.
Migration tests verified upgrade, populated downgrade, and empty re-upgrade
with original schema, data, and sequence values preserved. Injected revision
stamp failures in both directions left the database byte for byte intact.
SQLite integrity and foreign-key checks passed.

The archived checkout at `2f046ae` passed all 838 baseline Python tests.
The implementation passed all 902 Python tests. Ruff lint and formatting
checks for new files and changed Python lines passed, as did Git whitespace
checks. JavaScript and Firefox regression results remain those recorded
for the previous increments. Verification used isolated databases and
synthetic fixtures.

#### Increment 2B operator acceptance

All four phases passed on December 13, 2026. The operator identified no
defects. Increment 2B is complete and accepted. Increment 2 as a whole is
complete, including both Increment 2A and Increment 2B. At acceptance,
Catalog Reconciliation Engine was the next increment and remained unstarted.

- **PA1 — Migration and initialization.** An isolated snapshot of the actual
  development database upgraded from `0010_track_fingerprints` to
  `0011_catalog_problems`. The four new tables, constraints, foreign keys,
  and reverse lookup indexes matched the design. The problem and association
  tables were empty, and maintenance row 1 had a NULL reconciliation
  timestamp. All 4,101 catalog records and distinct fingerprints, the track
  identity sequence of 4,101, three playlists, 128 direct memberships, and
  the empty composite inclusion table were preserved. The upgrade preserved
  21 completed games, historical records and hashes, settings, and unrelated
  application data. SQLite integrity and foreign-key checks passed.
- **PA2.1 — Problem creation and retrieval.** All six classifications
  returned detached problem representations with complete track and path
  associations. Track IDs above JavaScript’s safe integer range round-tripped
  exactly, along with Unicode diagnostics and relative paths, nested JSON,
  and SQL NULL resolution data. Reverse track lookup returned the expected
  problems, and lookup by a nonexistent problem ID returned `None`.
- **PA2.2 — Deletion and replacement.** Problem deletion cascaded to its
  associations. Replacing the collection, clearing it, and adding another
  problem demonstrated identity non-reuse. IDs 1–6 were followed by IDs
  7–8 and then ID 9. The maintenance timestamp stayed NULL throughout.
- **PA2.3 — Raw track cascade.** Deleting a track removed its problem-track
  association, and the parent problem survived. The test transaction rolled
  back successfully. Future catalog maintenance operations are responsible
  for explicitly invalidating affected problems.
- **PA3.1 — Joint commit.** One caller-owned transaction committed a catalog
  path change, a replacement collection with problem IDs 3 and 4, and the
  reconciliation timestamp `2026-12-11T02:03:04.234567+00:00`.
- **PA3.2 — Joint rollback.** After all writes were issued, an injected
  exception aborted the transaction before commit. A separate connection
  saw only the preceding committed state. Rollback restored the catalog,
  preceding problem IDs, associations, diagnostics, and resolution data.
  The prior timestamp, playlist memberships, and identity sequences were
  preserved. These checks verified the transaction contract for future
  reconciliation, rebuild, and assisted resolution.
- **PA4 — Populated downgrade and re-upgrade.** The initial 0011 fixture
  contained three fingerprinted catalog records, representative playlist
  memberships, problems 9 and 10, three track associations, two path
  associations, Unicode diagnostics, and structured JSON. The timestamp was
  `2026-12-10T01:02:03.123456Z`, and the problem sequence was 11. Downgrade
  to `0010_track_fingerprints` removed all four tables and the problem
  sequence, preserving prior application data, fingerprints, and the track
  sequence. Re-upgrade to `0011_catalog_problems` initialized an empty
  collection and a singleton with a NULL timestamp. SQLite integrity and
  foreign-key checks passed at all three stages. Deliberate downgrade
  discards the problem data and maintenance state as designed.

The 64 focused and 902 full Python passes, Ruff lint, and applicable
formatting checks recorded above stand. This increment introduced no
browser-facing changes, so the prior JavaScript and Firefox results stand.
Repository-wide formatting discrepancies remain outside this increment’s
scope. The operator verified removal of the temporary acceptance kit at
`/tmp/wst-increment-2b-acceptance.WWQrkA`. The regular development database,
its backups, and the actual music collection were untouched.

#### Development database upgrade after Increment 2 acceptance

On December 13, 2026, the regular development database
`wst-development.sqlite3` was upgraded separately from the isolated
acceptance exercises. It advanced from `0007_scoring_configuration` through
`0008_playlist_inclusions`, `0009_remove_track_enabled`,
`0010_track_fingerprints`, and `0011_catalog_problems`. All four migrations
and subsequent verification passed. The database now matches the repository
Alembic head.

Verification recorded 4,101 catalog records with 4,101 valid distinct
fingerprints, zero invalid fingerprints, and zero duplicate fingerprint
groups. The database contained three playlists, 128 direct playlist
memberships, zero composite playlist inclusions, 21 completed games with
their associated historical records, and a track identity sequence of 4,101.
The Catalog Problems and association tables were empty. The initialized
catalog maintenance singleton had a NULL reconciliation timestamp.

Original catalog fields, identities, timestamps, diagnostics, playlist data,
historical hashes, and configuration were preserved, accounting for intended
schema changes. SQLite integrity and foreign-key checks passed. No physical
music files were modified.

The retained backup is
`wst-development.sqlite3.before-catalog-problems-20261213-110739.bak`.

| Database copy | SHA-256 |
| --- | --- |
| Pre-upgrade database and retained backup | `8902d41bdf783238507c68ecdb5c6ff05d6354ef37564ea369f8b27cc3dd7574` |
| Post-upgrade database | `6ba7f315483274cd00518e69ceeb6e05bcfb423864d94419982732deebcd19e5` |

#### Increment 3B implementation and acceptance

The clean starting checkout was `master` at `6a5a0b1`, matching the local
`origin/master` ref. The committed baseline passed all 902 Python tests.
Section 61.5 records the implemented contracts. The focused Discovery and
legacy scanner and metadata run passed 55 tests, including 36 new cases.
Coverage includes a read-only connection, detached records and diagnostics,
wide identities, unchanged database bytes, strict inventory and path
ordering, synthetic MP3 and ID3 inspection, injected failures, retries,
progress counts, and cancellation at each boundary. The full Python suite
passed 938 tests. An earlier run hit a SQLAlchemy listener-removal race in
the existing WebSocket regression. The affected case passed in isolation
and in the full rerun. Ruff lint, Python
formatting checks for the three changed Python files, and Git whitespace
checks passed. JavaScript and Firefox regressions retain their previous
results.

All three operator acceptance phases passed on December 13, 2026. The
operator identified no defects. Increment 3B is complete and accepted.

**PA1 — Controlled successful Discovery.** Discovery retained all four
stored catalog records and returned five observations for five eligible
physical recordings, with four healthy and one unhealthy. Inspection
followed the exact expected deterministic order. Separate hard-linked paths
had identical fingerprints. Discovery ignored symbolic links and non-MP3
entries, extracted metadata from filenames, and fell back to ID3 when
needed. Observations carried no catalog identities. The stored unhealthy
record and the corresponding physical observation retained independent
recording information. Enumeration completed before Inspection began.
Inspection reached 100% with correct examined, healthy, and unhealthy
counts. The database and physical fixtures remained unchanged.

**PA2 — Cancellation and operational failures.** All four exercises passed.

- **PA2.1.** Enumeration canceled after one eligible entry, before Inspection.
- **PA2.2.** Inspection canceled after two of five recordings, at 40%.
- **PA2.3.** A nonexistent music root raised `DiscoveryError` before reporting
  completed Enumeration or beginning Inspection.
- **PA2.4.** A valid empty music root returned all four stored records, zero
  observations, and Enumeration-only progress.

Both cancellation exercises raised `DiscoveryCancelled` without returning a
completed snapshot. The database and physical fixtures remained unchanged
throughout.

**PA3 — Actual local music collection.** The production Discovery entry
point examined `/home/chubbard/Music` using an isolated read-only copy of the
development database at Alembic revision `0011_catalog_problems`.

| Measurement | Result |
| --- | ---: |
| Existing catalog records | 4,101 |
| Enumerated physical recordings | 4,101 |
| Observations returned | 4,101 |
| Healthy observations | 4,101 |
| Unhealthy observations | 0 |
| Catalog read plus startup | 0.069 s |
| Enumeration and sorting | 0.127 s |
| Recording inspection | 9.906 s |
| Total Discovery elapsed time | 10.103 s |
| Average inspection throughput | 414.00 recordings/s |
| Peak process RSS through Discovery return | 77.80 MiB |

Timings used a monotonic clock and production progress callback boundaries.
Stage times include in-stage progress work. Peak RSS measures the whole
process through Discovery return, including the interpreter and dependencies.
Inspection progress advanced consistently and reached 100%. All snapshot
completeness, exact path uniqueness, deterministic ordering, and progress
accounting assertions passed.

The isolated database SHA-256 matched before and after Discovery:
`d07064ce4ffbe76caf3917fef6554195a22bea424368c0ba0b4f4f04495f765a`.
Database bytes remained unchanged, with no persistent reconciliation writes
or SQLite sidecar files. The regular development database, retained backups,
and physical music collection remained unchanged.

The measured local performance supports retaining sequential inspection and
the in-memory Discovery Snapshot. Enumeration and sorting accounted for
approximately 1.3% of total Discovery elapsed time. These measurements give
no reason to parallelize inspection or pursue other performance optimization.
Filesystem cache conditions were uncontrolled. Measure network-mounted
collections separately before drawing throughput conclusions for them.
The equal catalog and observation counts describe inventory size.
Recording correspondence and reconciliation correctness remain responsibilities
of the subsequent Analysis increments.

The operator removed the temporary acceptance kit at
`/tmp/wst-increment-3b-acceptance.EUIBSh` before committing Increment 3B.
Its absence was verified at the start of Increment 3C.

#### Increment 3C implementation and acceptance

The starting checkout was clean on `master` at `4b62a09` (Implement catalog
reconciliation discovery), matching the local `origin/master` ref. The
application remains at v0.2.0, with administrative assets v23 and Alembic
head `0011_catalog_problems`. Section 61.5 describes the implemented contracts.

All 39 focused cases passed using synthetic in-memory snapshots. They cover
exact path identity and global precedence, healthy refresh and recovery,
coherent information retention after failed inspection, missing and
relocation outcomes, observation reservation, deferred ownership decisions,
determinism, immutability, and cooperative cancellation. The full Python suite
passed all 977 tests, including the 938 pre-existing cases. The earlier
SQLAlchemy listener-removal race recorded in Increment 3B did not recur.
The full suite used its established isolated loopback fixtures. Ruff lint,
formatting for both added Python files, and Git whitespace checks passed.
The JavaScript and Firefox results are carried forward from prior verification.

All four operator acceptance phases passed on December 13, 2026, covering
19 exercises. The operator identified no implementation defects. Increment
3C is complete and operator accepted. Increment 3 remains incomplete.

**PA1 — Exact-path matching and recording information preservation.**
All six exercises passed.

- **PA1.1.** An identical healthy exact-path observation produced an unchanged
  outcome.
- **PA1.2.** A different healthy recording at an established path produced a
  provisional update while preserving the identity and creation timestamp.
- **PA1.3.** A previously missing recording recovered through a healthy
  exact-path observation.
- **PA1.4.** An unsuccessful observation contained a different artist, title,
  and file size with no usable duration. The proposal retained the coherent
  original recording information, metadata provenance, and fingerprint while
  updating applicable health status and diagnostics. The partial observed
  facts remained independently available.
- **PA1.5.** A recording that disappeared after enumeration retained its
  exact-path relationship. Its proposal carried missing-media status and the
  inspection diagnostic.
- **PA1.6.** An unreadable recording without usable filename metadata
  preserved the evidence that embedded metadata could not be examined.
  Decision 24 establishes the final classification in Increment 3D.

All established track identities and original creation timestamps were
preserved, including integer identities beyond JavaScript's safe integer
range.

**PA2 — Missing recordings, relocation, and reservations.**
All six exercises passed.

- **PA2.1.** An absent track without an eligible candidate retained its
  original path, recording information, fingerprint, identity, and creation
  timestamp. Analysis proposed missing media and a `MISSING_RECORDING` problem.
- **PA2.2.** Similar artist, title, or filename information did not establish
  relocation for an absent track with a NULL fingerprint.
- **PA2.3.** A unique healthy fingerprint match produced a provisional
  relocation, refreshed recording information from the observation, and
  preserved identity and creation timestamp.
- **PA2.4.** Three healthy matches produced one provisional
  `AMBIGUOUS_RELOCATION` problem with the choice deferred. All three candidates
  were reserved in the expected order.
  1. `Copies/Echo.mp3`
  2. `Copies/écho.mp3`
  3. `COPIES/Zebra.mp3`
- **PA2.5.** An unhealthy observation with a computable matching fingerprint
  remained unmatched and was ineligible for relocation.
- **PA2.6.** All ten physical observations were accounted for, with five
  reserved and five unmatched. Healthy duplicate candidates and unhealthy
  unmatched observations remained available for admission and duplicate
  analysis in 3D.

**PA3 — Deferred global fingerprint ownership.** All six exercises passed.

- **PA3.1.** An exact-path observation remained with its established identity
  and was ineligible as a relocation candidate for an absent track.
- **PA3.2.** Both proposals in a possible fingerprint transfer remained
  available.
- **PA3.3.** Both proposals in a possible fingerprint exchange remained
  available.
- **PA3.4.** The original and proposed ownership facts required for dependent
  conflict propagation were preserved.
- **PA3.5.** Both established identities proposing the same previously
  unowned fingerprint retained their proposals for 3D review.
- **PA3.6.** A potentially relinquished fingerprint and its corresponding
  unmatched observation remained available for ownership and admission review.

Final ownership validation, conflict rejection and grouping, and new-record
admission were deferred to Increment 3D and are implemented there.

**PA4 — Determinism, immutability, and cancellation.**
All three exercises passed.

- **PA4.1.** Six fixed-seed permutations of the combined synthetic snapshot
  yielded identical ordered results. All 19 physical observations were
  accounted for, with 14 reserved and five unmatched.
- **PA4.2.** All 15 established track identities and original stored facts
  were preserved. The operator verified frozen intermediate representations,
  wide integer identities, Unicode paths, and Unicode metadata.
- **PA4.3.** Progress reported `EXACT_PATHS` followed by `RELOCATIONS`.
  Deterministic cancellation on entry to `RELOCATIONS` raised
  `AnalysisCancelled` without returning a completed result.

The input snapshot remained unchanged. The operator removed the temporary
acceptance kit at `/tmp/wst-increment-3c-acceptance.qONEGc` before committing
3C. Its absence was verified at the start of 3D.

#### Increment 3D implementation, verification, and acceptance

The starting checkout was clean on `master` at `945841a` (Implement catalog
reconciliation analysis foundations), matching the local `origin/master`
ref. The release, administrative assets, and repository Alembic head are
v0.2.0, v23, and `0011_catalog_problems`. Section 61.5 records the completed
Analysis contract and Decisions 24–30. Decisions 24 and 25 resolve the two
provisional classifications left for review after Increment 3C.

All 142 focused tests passed, including the 39 foundational cases, 46
complete-plan cases, the Discovery evidence tests, and the existing metadata
tests. The full Python suite passed all 1,028 tests in approximately 157
seconds with its established isolated loopback fixtures. The intermittent
SQLAlchemy listener-removal race recorded in Increment 3B did not recur.
Repository-wide Ruff lint, formatting for the eight affected Python files,
and Git whitespace checks including the two new files passed. JavaScript and
Firefox results are carried forward from earlier verification.

In seven synthetic timing runs per snapshot, median Analysis time was about
50 ms for 4,101 unchanged tracks and 4,101 observations, and 145 ms for
4,101 tracks and 4,103 observations with a 2,400-track rejection chain, a
safe fingerprint exchange, and a new admission. The regression case asserts
results and chain completion. Timing is observational. An additional 1,000
fixed-seed ownership cases agreed with a repeated-pass reference solver.

All six operator acceptance phases passed on December 13, 2026. The
operator and design collaborator reviewed the results and accepted Increment
3D without identifying defects or requiring implementation changes. All 30
approved reconciliation design decisions have passed behavioral acceptance.
The kit exercised pure Analysis using synthetic in-memory Discovery Snapshots,
with no physical Discovery or Database Update.

- **PA1 — Ordinary reconciliation.** All nine exercises passed. The combined
  fixture produced 2 unchanged, 5 updated, 1 relocated, 2 newly cataloged,
  10 final catalog records, 13 physical observations examined, and 7
  outstanding problems. The operator verified deterministic duplicate
  representative selection and exact insertion-path problem references.
- **PA2 — Safe global ownership changes.** All six exercises passed. Safe
  transfers, exchanges, longer chains, cycles, continuing-owner field
  refresh, and admission after legitimate fingerprint release succeeded
  without conflicts.
- **PA3 — Established conflicts and dependent rejection.** All exercises
  passed, including both competing-acquisition variations. Direct, dependent,
  and interconnected conflict grouping behaved as specified. The combined
  fixture produced 4 unchanged, 4 updated, 1 newly cataloged, 9 final
  records, 9 observations examined, and 2 independent fingerprint conflicts.
  The operator verified preservation of missing owners and suppression of
  redundant missing problems.
- **PA4 — Admission and problem grouping.** All exercises passed, including
  direct and dependent stale-owner variations. The operator verified
  Decisions 26–30. The combined fixture produced 6 unchanged, 4 updated,
  1 relocated, 2 newly cataloged, 13 final records, 18 observations examined,
  and 8 problems comprising 5 fingerprint conflicts, 1 ambiguous relocation,
  and 2 duplicate problems.
- **PA5 — Metadata and disappearance classification.** All exercises passed,
  including established and uncataloged variations. The operator verified
  Decisions 24 and 25 for confirmed metadata failures, unexamined metadata,
  independent media and metadata failures, and disappearance after
  enumeration. When an unmatched healthy observation matched an unverified
  retained fingerprint, the problem described the stored fingerprint match
  without claiming verified physical duplication.
- **PA6 — Complete Reconciliation Plan integrity.** All exercises passed.
  Six distinct fixed-seed permutations produced identical ordered plans.
  The operator verified frozen representations, independent nested JSON
  objects, complete original catalog preconditions, wide integer identities,
  Unicode, strict JSON conversion, and exact problem references. The
  combined fixture produced 13 unchanged, 11 updated, 2 relocated,
  4 newly cataloged, 30 final records, 38 observations examined, and 18
  problems. Cancellation succeeded at all five Analysis stages without
  returning a completed plan. An independent retry processed a 12-record
  dependent conflict chain and admitted an unrelated recording. Empty and
  unchanged plans also passed.

The operator removed `/tmp/wst-increment-3d-acceptance.xHtMfX` and verified
its absence and the nine expected Increment 3D working-tree changes.

Increment 3D is complete, including implementation, automated verification,
and operator acceptance. Increment 3 remains incomplete.
The regular development database, retained backups, and physical music
collections were outside the verification fixtures.

#### Increment 3E implementation and verification

The clean starting checkout was `master` at `6251d73`, matching the local
`origin/master` ref. Section 61.5 records Decisions 31–36 and the synchronous
Database Update contract.

The 49 new Database Update tests use synthetic plans and isolated databases
migrated to `0011_catalog_problems`. The combined reconciliation, problem
persistence and migration run passed 239 tests. Coverage includes empty,
unchanged, mixed, and conflict plans, selective fingerprint release and
reassignment, all six problem types, exact Unicode insertion paths and wide
allocated IDs, stale detection on untouched tracks, timestamp ordering,
immutability, and preservation of playlist data, settings and game history.
The tests inspect the database through independent SQLite connections.

The full Python suite passed 1,077 tests in 165 seconds using the existing
isolated application and loopback fixtures. The SQLAlchemy listener-removal
race recorded in Increment 3B did not recur. The initial sandboxed run
stalled in an existing HTTP fixture, and the loopback-enabled rerun passed
that fixture. Repository-wide Ruff lint, formatting checks for all four
changed Python files, and tracked and untracked whitespace checks passed.
JavaScript and Firefox retain the previously recorded regression results.

Injected failures exercise the catalog read, release and final update
statements, track insertion, reference resolution, problem deletion and
insertion, both association tables, and the maintenance UPDATE. A separate
writer causes a lock acquisition failure, with one attempt and no precondition
read. The final commit test uses a real SQLite reader lock in DELETE journal
mode with a zero busy timeout on the test writer. The DBAPI COMMIT returns
`SQLITE_BUSY` after the timestamp write while SQLite still holds the
transaction. The pool receives a connection with no active transaction.
A fresh connection sees the entire previous state, including identities and
their sequences. Integrity and foreign-key checks pass, and a subsequent
independent application succeeds. The test covers a refused commit under
lock contention. Disk and power failures were outside its scope.

Timing across seven isolated migrated databases per scenario covered
transaction acquisition, all preconditions and writes, and commit. Tests
used SQLite 3.53.1 with DELETE journal mode, full synchronous writes,
foreign keys enabled and the default 5,000 ms busy timeout. Each database
started with 4,101 tracks and a previous problem. Timings are observational.

| Plan | Observations | Persisted outcome | Median | Range |
| --- | ---: | --- | ---: | ---: |
| Unchanged | 4,101 | 4,101 unchanged, previous problems cleared | 72.9 ms | 64.0–125.3 ms |
| Mixed | 4,131 | 3,954 unchanged, 122 updated, 25 relocated, 40 admitted, 30 problems | 86.4 ms | 83.4–135.2 ms |

#### Increment 3E acceptance and closure

The operator and design collaborator delegated the six programmatically
verifiable acceptance phases to Codex. All six passed on December 13, 2026
using the prepared launchers and isolated SQLite fixtures freshly migrated
to `0011_catalog_problems`. Synthetic Discovery snapshots supplied the inputs.
Independent SQLite reads checked the committed or restored logical state
against the fixture expectations.

- **PA1 — Mixed reconciliation.** Only tracks 102, 103, and 104 released
  their fingerprints before final acquisition. The exchange, relocation,
  recovery, and admissions committed with established identities and playlist
  memberships preserved. The rejected acquisition stayed unapplied. The
  summary was 3 unchanged, 5 updated, 1 relocated, and 2 newly cataloged,
  with 11 final tracks, 11 observations, and 3 problems.
- **PA2 — Problem replacement and identities.** Three case- and
  accent-distinct paths resolved to SQLite-assigned IDs
  `1152921504606847077` through `1152921504606847079`. All five replacement
  problems and their exact associations persisted, with Unicode and wide
  integers preserved. New tracks shared one UTC creation timestamp. The
  separate maintenance timestamp became visible on commit. The summary was
  1 unchanged, 1 updated, 0 relocated, and 3 newly cataloged, with 5 final
  tracks, 8 observations, and 5 problems.
- **PA3 — Stale plans.** An edit to an untouched track, an insertion, and a
  deletion each raised `StaleReconciliationPlanError` before writes and
  preserved the complete intervening state. The unrelated playlist change
  control committed with the PA1 summary and retained its new membership.
- **PA4 — Intermediate failures.** Failures after fingerprint release,
  established updates, new insertion, old problem deletion, and the
  maintenance write each restored all logical tables, including identity
  sequences. All five independent follow-up invocations committed with
  the PA1 summary.
- **PA5 — Isolation and actual commit failure.** `BEGIN IMMEDIATE`
  preceded the catalog read. During release, an independent reader saw
  the original fingerprints and a competing writer was blocked. In
  DELETE journal mode a reader lock caused the real DBAPI COMMIT to return
  `SQLITE_BUSY` after the planned writes. The transaction was still active
  at that error and inactive at pool check-in. An independent read verified
  complete rollback. A fresh invocation committed with the PA1 summary
  after contention was removed.
- **PA6 — Empty, unchanged, and unrelated state.** The empty plan initialized
  the maintenance timestamp and returned zero counts. The unchanged plan
  reported 2 unchanged tracks and 2 observations, cleared previous problems
  and associations with zero tracks-table writes, and advanced maintenance.
  The mixed run returned the PA1 summary and preserved playlist definitions
  and relationships, playback and scoring settings, and all completed-game
  history and snapshots.

Integrity and foreign-key checks passed. The operator isolation exercise
covered DELETE journal mode with bounded fixture-local timeouts. WAL was
covered by the existing automated tests. Disk and power failures were
outside the acceptance exercises. Acceptance exposed no production defects.
The automated regression baseline remains 1,077 passing Python tests, and
the recorded timing results above stand.

Codex removed `/tmp/wst-increment-3e-acceptance.KsXqxS` after acceptance
verification and confirmed its absence. The regular development database,
retained backups, and local and NAS music collections were outside all
verification fixtures. This closed Increment 3E.

#### Increments 3F and 3G implementation and acceptance

The clean starting checkout was `master` at `85c8259` (Implement atomic
catalog reconciliation database update), matching the local `origin/master`
ref. The starting suite collected 1,077 Python tests. The application
release is v0.2.0, administrative assets are v23, and the Alembic head is
`0011_catalog_problems`.

Section 61.5 defines the public operation and its phase-aware cancellation
boundary. The integration suite exercises the production entry point and
all three production components with physical synthetic MP3s and isolated
SQLite databases initialized through the current migration chain.
Independent database reads verify committed and preserved state. All 10
integration cases passed within the 249-test focused reconciliation and
Catalog Problems persistence and migration run.

- Initial and unchanged runs verify admission, inspection counts and phase
  order, the exact committed summary, monotonic elapsed time through commit,
  maintenance timestamp initialization and advancement, and replacement of
  existing problems even when track rows stay unchanged.
- Relocation preserves identity, creation time, and playlist membership.
  Missing, damaged, and untagged media exercise problem classification and
  retained recording information. Recovery refreshes recording information
  and clears the prior problems and associations. Playlist composition,
  playback and scoring settings, and completed-game history are preserved.
- Duplicate admission follows deterministic path ordering and associates
  the problem with the inserted identity. A healthy established recording
  claiming another's fingerprint produces a conflict while both catalog
  identities and their retained fingerprints survive the commit.
- An empty root is a valid inventory. Missing and inaccessible roots fail
  and preserve persistent state.
- Cancellation during enumeration, inspection, and Analysis, and at the
  final pre-update check, preserves the prior catalog, problems, timestamp,
  and sequences. A request after SQLite begins the write transaction still
  produces a committed result. An independent edit after Analysis yields
  the original stale-plan exception and preserves the intervening state.
  Fresh calls after cancellation and stale-plan failure succeed. SQLite
  integrity and foreign-key checks pass.

The full Python regression suite passed all 1,087 tests in 181 seconds
with loopback enabled for the existing HTTP and WebSocket fixtures.
Repository-wide Ruff lint, Ruff formatting for both new Python files, and
Git whitespace checks passed. The prior JavaScript and Firefox verification
continues to apply. The automated results complete acceptance for Increments
3F and 3G and close Increment 3.

No defects were identified in the existing reconciliation components.
Discovery retains its documented best-effort filesystem consistency limits.
The regular development database, retained backups, and actual local and
NAS music collections were outside the verification fixtures.

#### Increment 4 implementation and acceptance

Assignment A started from a clean `master` at `66d2c1b`, matching the
local `origin/master` ref. All 1,087 baseline Python tests passed from an
isolated archive of that commit. The application release is v0.2.0, the
administrative assets are v23, and Alembic remains at
`0011_catalog_problems`. Section 61.9 records the server-owned controller
and administrative HTTP contracts. The synchronous reconciliation
engine, Game Engine, database schema, and browser assets were preserved.

The 125-test focused suite passed. Controlled workers verified startup,
retained snapshots and results, admission races, both sides of the final
cancellation gate, sanitized failures backed by server tracebacks, and
shutdown through worker exit before engine disposal. The HTTP integration
test ran the real engine against synthetic MP3s and a migrated temporary
SQLite catalog. It verified committed results with an outstanding Catalog
Problem and exercised catalog reads, recording preview, and playlist
creation and editing while maintenance was active. A WebSocket test verified
that a blocked game creation uses the existing command-error presentation
and can be retried after maintenance terminates. The new log assertions
isolate the process-wide logging changes made by the existing Alembic CLI
migration test.

The complete Python regression suite passed all 1,101 tests with loopback
enabled for HTTP and WebSocket fixtures, including 14 new maintenance cases.
These results complete automated acceptance for Assignment A and Increment 4.
Ruff passed repository-wide lint and formatting for new Python files and
changed lines in existing Python files. Git whitespace checks passed.
JavaScript and Firefox suites were unnecessary because the existing
browser assets and message rendering path were preserved. Verification
used isolated synthetic fixtures. The regular development database,
backups, and actual local and NAS collections were untouched.

#### Increments 5 and 6 implementation status

Assignment B started from clean `master` at `6087fc9`, matching the local
`origin/master` ref. The isolated baseline passed 1,101 Python tests and
114 JavaScript cases across 15 files. The application release remains v0.2.0.
The initial implementation used administrative assets v24. Alembic remains at
`0011_catalog_problems`.

Catalog Songs, Song Details, shared standalone preview, and maintenance
presentation implement Decisions 46–54. Browser coverage combines controlled
maintenance snapshots and a real server reconciliation of synthetic MP3s.
The Firefox catalog workflow exercises a 4,103-record persisted catalog,
including scrolling with stationary headings, filtering, selecting all matches,
and reusing the same preview window in Catalog Songs, Song Details, and
Playlists. Controlled snapshots include the short reconciliation phases,
connection loss, and both accepted and late cancellation. The existing
administrative browser fixture now seeds the title it already asserted.
No engine or cancellation-boundary defect was identified. The Song Details
route uses the `/details` suffix to preserve the existing response to an
unsupported catalog record deletion request.

The focused suites passed 58 Python tests and 43 JavaScript cases. Full
regression passed 1,102 Python tests and 116 JavaScript cases across 16 files.
All three existing Firefox suites passed: administrative playlist and preview,
production UI at desktop and mobile sizes, and live lifecycle across contexts
and a server restart. The new Catalog Songs Firefox suite passed. A
representative run loaded and rendered 4,103 rows in about 0.87 seconds, applied
a filter in about 0.12 seconds, and selected all 4,103 rows in about 0.13
seconds, including the automation round trips. These measurements are
observations. Automated browser playback verified decoded audio and
independent window behavior. Desktop audio output and window placement remain
part of physical acceptance.

Repository-wide Ruff lint, formatting checks for new files and changed Python
sections, and Git whitespace checks passed. A whole-tree formatting check
reports the same 53 pre-existing files as the baseline. The generated
acceptance fixture was smoke-tested through real HTTP startup and
reconciliation. It committed one relocation and one insertion with two
outstanding problems, a missing recording and invalid media.

At the end of initial implementation, physical operator acceptance and
Assignment B completion were pending. Automation used generated media
and temporary databases. The regular development database, its backups, and
actual local and NAS music collections were untouched.

##### Operator presentation refinements (assets v25)

The operator confirmed fast search and sorting, workspace state preservation,
standalone preview, keyboard navigation, modal dismissal, and successful
reconciliation. The physical review identified excess width in compact
columns and requested clearer dialog sections, action labels, and expanded
Search Help. Assets v25 implement those presentation refinements.
Catalog Songs sorting already follows the newly approved standard in
Section 60.10. The retrospective sort audit and player-facing UI
harmonization are deferred to production readiness.

The refinement verification passed all 116 JavaScript cases and the focused
administrative asset HTTP test. The existing administrative Firefox suite
passed, including playlist editing, large catalogs, and standalone preview.
The Catalog Songs Firefox suite checked
column proportions at 1280×800 and 1920×800, full Search Help expansion at
1920×1440, keyboard copy fallback, shared preview playback, and successful
results with and without outstanding problems. Repository-wide Ruff lint,
formatting for the changed browser suite, and Git whitespace checks passed.
The full Python regression remains the Assignment B implementation result.

The v25 visual review covered ordinary and wide desktop windows, expanded
Search Help, the Song Details headings, field alignment and Preview Song,
and the two reconciliation results sections and distinguished problem total.
The remaining feedback concerned how much space expanded help could use and
the visible enclosure around copy icons.

##### Final presentation refinements (assets v26)

The operator accepted the v25 column layout, Preview Song labels, Details
sections, and reconciliation results. Assets v26 addressed the two remaining
comments. Expanded Catalog Songs Search Help follows the
Playlist editor's layout convention, with no minimum recording-table
height. Help scrolls internally when it fills the available workspace, and
collapsing it restores the normal table layout. In Song Details, the
right-aligned copy icons now rest without a visible frame or gold fill.
The icons retain accessible names, tooltips, keyboard focus, and clipboard
fallback.

Focused Firefox verification at 1280×480 confirmed that the open help
scrolls internally with no visible recording-table area and that collapse
restores the table height. The suite also checked unframed resting icons,
hover and keyboard focus, clipboard success and manual-selection fallback,
standalone preview, and reconciliation. All 116 JavaScript cases, the
administrative asset HTTP test, repository-wide Ruff lint, focused
formatting checks, and Git whitespace checks passed.

The operator successfully completed physical acceptance with assets v26.
Search Help's wording, expansion, and scrolling were accepted along with
the copy icons' unframed resting appearance, hover treatment, and visible
keyboard focus. All previously reviewed functionality and presentation
remained accepted.

##### Assignment B closure (assets v27)

The final approved Catalog Songs labels are **Song Details**,
**Reconciliation Progress**, **Reconciliation Results**, and **Refresh Table**.
**Preview Song** and **Reconcile Catalog** retain their labels. The action
group stays to the right of the heading and wraps into right-aligned rows
when horizontal space is limited. The action group fits on one row at
ordinary desktop widths.

The focused Firefox suite verified the labels and the complete available
action group at 1280, 600, and 360 pixels. It checked single-row and wrapped
layouts, right alignment, button spacing, and absence of horizontal page
overflow. The suite also verified that the renamed progress and result
actions still open their dialogs. All 116 JavaScript cases, the asset-version
HTTP test, repository-wide Ruff lint, focused formatting, and Git whitespace
checks passed.

Increments 5 and 6 and Assignment B are complete and accepted.

##### Isolated physical operator acceptance

Use a desktop Firefox session with audio output and FFmpeg on the server host.
From the repository root, use the existing locked application environment.

```bash
WST_ACCEPTANCE_DIR=$(mktemp -d /tmp/wst-catalog-acceptance.XXXXXX)
.venv/bin/python tools/prepare_catalog_acceptance.py "$WST_ACCEPTANCE_DIR" &&
env -u WST_PUBLIC_URL WST_DATABASE_PATH="$WST_ACCEPTANCE_DIR/catalog.sqlite3" \
  WST_MUSIC_ROOT="$WST_ACCEPTANCE_DIR/music" WST_HOST=127.0.0.1 WST_PORT=8066 \
  .venv/bin/python -m who_sings_that.web
```

1. Open `http://127.0.0.1:8066/admin`. Start in Playlists, then open Catalog
   Songs. Scroll the table and check that headings, counts, filters, and
   buttons stay in place. Sort by a column and try Directory, Status, and
   an Artist expression such as `Alpha OR Beta`. Use Ctrl+A in the table
   and in the search field, then narrow the matches and check selection.
2. Open Anthem's Details. Check the stored facts, grouped fingerprint,
   and the three membership examples. Copy the relative path or
   fingerprint. Preview Anthem and confirm that the tone plays in the
   standalone window. Close Details, change the selection, and switch
   between Playlists and Catalog Songs while the tone continues.
3. With a filter and sort set, choose Reconcile Catalog. Observe the phases
   that are visible and try Close and Reconciliation Progress if the run is
   still active. On success, review the summary, dismiss it, and reopen
   Reconciliation Results. The fixture stages one relocation, one addition, one missing
   recording, and one bad MP3. Check the preserved filter and sort and the
   cleared selection. Encore should now play the second tone from the same
   preview window. A fast local run can skip short phases, including the
   cancellation window. The automated cases exercise those conditions.

Stop the foreground server with Ctrl+C. Close the two browser windows and
remove the generated fixture from the same shell.

```bash
rm -r -- "$WST_ACCEPTANCE_DIR"
unset WST_ACCEPTANCE_DIR
```

#### Assignment C / Increment 7 verification and physical acceptance

The administrative assets advance to v28. The release stays v0.2.0 with
Alembic head `0011_catalog_problems`. The clean baseline passed 1,102 Python
tests and 116 JavaScript cases across 16 files. Assignment C passed 1,106
Python tests and 118 JavaScript cases across 17 files. Coverage includes the
read snapshot, all six persisted problem types, classification and diagnostics,
exact wide identities, obsolete IDs, and natural sorting. The Catalog Problems
Firefox workflow exercises selection, filtering, scrolling, divider movement,
copy fallback, stale detail responses, refresh and maintenance observation,
and the Results shortcut. The existing administrative, Catalog Songs, and
live lifecycle Firefox suites also pass. Repository-wide Ruff lint, focused
formatting, and whitespace checks pass. The repository-wide formatter reports
the same 53 files as the clean baseline. The physical review and final
closure are recorded below.

Use desktop Firefox and FFmpeg. The script requires a fresh, empty temporary
directory. It establishes nine healthy catalog records, then stages changes
for one reconciliation. From the repository root, start the isolated server.

```bash
WST_PROBLEMS_ACCEPTANCE_DIR=$(mktemp -d /tmp/wst-problems-acceptance.XXXXXX)
.venv/bin/python tools/prepare_catalog_problems_acceptance.py "$WST_PROBLEMS_ACCEPTANCE_DIR" &&
env -u WST_PUBLIC_URL WST_DATABASE_PATH="$WST_PROBLEMS_ACCEPTANCE_DIR/catalog.sqlite3" \
  WST_MUSIC_ROOT="$WST_PROBLEMS_ACCEPTANCE_DIR/music" WST_HOST=127.0.0.1 WST_PORT=8066 \
  .venv/bin/python -m who_sings_that.web
```

1. Open `http://127.0.0.1:8066/admin` in Firefox. Switch to **Catalog Songs**,
   choose **Reconcile Catalog**, and click **View Problems** in the results.
   Assess the header, workspace styling, and clarity of the transition.
2. Review the six types with the filter and keyboard. Compare the two
   Duplicate song examples and the Assisted and External Fingerprint conflict
   examples. The external conflict includes three catalog records, a restored
   claim, and a blocked file. Check whether the paths, evidence, and guidance
   make the intended next steps clear.
3. Drag the divider while reading a longer detail and scroll both panels.
   Switch workspaces and return. Check that the layout and navigation feel
   consistent with Catalog Songs. Try copying a path or fingerprint and
   assess the icon, hover treatment, and keyboard focus.

Stop the foreground server with Ctrl+C, close the Firefox tab, and remove
the isolated fixture from the same shell.

```bash
if [[ -n "${WST_PROBLEMS_ACCEPTANCE_DIR:-}" && "$WST_PROBLEMS_ACCEPTANCE_DIR" == /tmp/wst-problems-acceptance.* ]]; then
  rm -r -- "$WST_PROBLEMS_ACCEPTANCE_DIR"
fi
unset WST_PROBLEMS_ACCEPTANCE_DIR
```

##### Assignment C presentation refinement (assets v29)

The operator completed PA1, PA2, and PA3. Navigation, geometry, divider and
scrolling, filtering, sorting, single selection, keyboard interaction, state
preservation, and copying were accepted. All six detail presentations were
reviewed. At that point the operator reserved final review for the requested
presentation changes, particularly the redundant fingerprint conflict tables.

Problem Type now fits the longest supported label at ordinary desktop widths.
Resolution stays compact and Artist / Title or File uses the remaining space.
The compact assisted and external conflict views put the affected path and
copy icon above the comparison. Related paths use natural, case- and
accent-insensitive ordering. Fingerprint Claims follow the order in which
the reconciliation analysis recorded them.

The reconciliation planner creates a healthy exact-path or unique-relocation
proposal directly from the observation. A unique relocation preserves the
stored fingerprint and can change the path or other stored facts. An unhealthy
exact-path or absent-file proposal preserves stored artist, title, path, and
fingerprint while updating applicable health or diagnostics. Absent inventory
can yield no exact observation, with zero, one, or several relocation
candidates. An unhealthy observation can contain partial or unexamined
metadata. Accordingly, a claim can be contested by an owner whose file is
missing, unhealthy, or being relocated.

A rejected fingerprint acquisition retains the original record and its
proposal is represented by the healthy exact-path observation. A proposal
that survives is represented by the retained catalog record. A separate
Proposed row would repeat one of these views. Catalog (orig) and Catalog
(new) are shown when relevant facts differ, including a different relative
path or a health or metadata change. The browser identifies unavailable
observations and keeps distinct paths and specific diagnostics available.
These relationships were checked against the production planner and the
existing direct-claim, dependent-claim, recovery, and absent-owner tests.

The JavaScript suite passed all 120 cases across 17 files. The focused
asset HTTP and reconciliation-plan checks passed all 47 Python tests. The
Catalog Problems and Catalog Songs Firefox suites verified column sizing,
natural candidate ordering, grouped fingerprints, silent successful copying,
and manual-selection fallback. The Catalog Problems suite exercised both
compact conflict classifications and real reconciliation results for a unique
relocation and an absent owner. The full administrative Firefox suite also
passed. Repository-wide Ruff lint, focused formatting, JavaScript syntax, and
Git whitespace checks passed.

##### Assignment C closure (assets v30)

The operator physically accepted all six v29 refinements including column
sizing, diagnostic capitalization, grouped fingerprints, natural candidate
ordering, compact conflict details, and silent clipboard success. The final
approved change gives each identified catalog record a sequential number
local to the displayed conflict. The callouts in Owner, Claimants, Rejected
Updates, and Catalog Owner match the numbered section headings. Each
number has its own full-name tooltip on hover and keyboard focus. Unavailable
references use a dash. The catalog-record ID disclosure remains available.

Grouped fingerprints and their copy icons fit together in both claims
tables. The compact number columns leave room for the Conflict and Reason
text. The detail table scrolls horizontally when needed at narrow widths.

Focused Firefox verification covered persisted assisted and interconnected
external conflicts, along with presentation variants for multiple claimants,
missing or unavailable owners, and long artist and title strings. The test
checked reference mapping, hover and keyboard tooltips, complete grouped
fingerprints with their copy icons, and the existing claims, blocked files,
diagnostics, resolution guidance, and record IDs. It checked table sizing
at 1280 and 1920 pixels. All 120 JavaScript cases across 17 files and the
focused administrative asset-version HTTP test passed. Repository-wide Ruff
lint, focused formatting, JavaScript syntax, and Git whitespace checks passed.

Assignment C and Increment 7 are complete and accepted. The Assignment D
implementation and acceptance procedure appear in Section 62.

##### Assignment C claims table header correction (assets v31)

Physical inspection of v30 accepted the numbered references and grouped
fingerprint sizing. At ordinary desktop widths, the compact columns could
split heading words. Owner and Claimants now stay on one line. Rejected
Updates and Catalog Owner can wrap between words. All headings center
vertically and keep words intact. Fingerprints and copy icons stay together,
individual reference numbers stay on one line, and Conflict and Reason
remain flexible. Narrow layouts retain horizontal table scrolling.

Focused Firefox checks measured heading and individual word wrapping,
vertical alignment, and fingerprint fit at 1100, 1150, 1200, and 1920 CSS
pixels. They also exercised the reference tooltips at each width. The
administrative asset-version and whitespace checks passed. Assignment C
and Increment 7 remain complete and accepted.

### 61.17 Deferred implementation decisions

- **Rebuild coordination.** Confirmation, optional export, mutation
  restrictions, counts, and presentation were completed in Assignment F
  (Section 64).
- **Playlist merging.** Defer merging existing and imported playlist
  definitions beyond v1.0.0.
- **Music-root configuration.** The release takes the root from launch
  configuration. The earlier roadmap mentioned music-library configuration.
  A separate administrative configuration workflow has no agreed requirements
  in this increment.

## 62. Assignment D / Increment 8 — Catalog mutations and assisted resolution

| Decision | Implementation |
| --- | --- |
| 62 — Delete Songs | Catalog Songs accepts one or more records in any health state. The confirmation lists songs and direct playlist impacts. The transaction removes entire associated problems, direct memberships, and the records. |
| 63 — Replacement selection | The original must have a direct membership. The single-row selector excludes the original and lists healthy songs, with Boolean Artist and Title filters, shared Song Details, and standalone preview. The initial artist is escaped as a literal phrase. |
| 64 — Replacement confirmation | The playlist impact distinguishes transfers and existing replacement memberships. The unchecked deletion option retains both catalog records by default. Checking it enables the deletion warning and red Replace and Delete action. Substitution, deduplication, and any optional deletion commit together. |
| 65 — Ambiguous relocation | Resolve Relocation requires a persisted candidate and verifies the original path remains absent and the candidate group still matches. The chosen file is associated with the existing record. Other validated matches become a duplicate-song problem. |
| 66 — Simple fingerprint conflict | Resolve Conflict uses the existing persisted eligibility criteria and problem-local record numbering. Current files have separate metadata and previews. The operator chooses a survivor and reviews playlist transfers and consolidations. The transaction deletes the redundant record before assigning its fingerprint to the survivor when necessary, then records the remaining duplicate files. |
| 67 — Stale confirmations | Read-only preparation calculates choice-specific fingerprints. Execution compares the affected facts inside the write transaction and returns a conflict if they changed. Changed physical facts require reconciliation. |
| 68 — Workspace state | The active catalog workspace reloads after commit. The other catalog workspace and playlist data refresh on return. Filters, sorting, and the problems divider are preserved. Catalog selection and scroll reset. Unsaved playlist changes block operation initiation and remain in the editor. |
| 69 — Preview continuity | Mutations leave the standalone player alone. Track-ID preview messages continue to work. A second form carries a same-origin problem media URL through the same playback code. An unavailable source is reported by the normal media error handling. |
| 70 — Results and feedback | The dialogs use ordinary gold actions, red destructive confirmations, and the existing message styling. Confirmation stays open after failure. Pending submissions disable repeat activation. Success uses committed counts. |
| 71 — Problem lifecycle and timestamp | Substitution without deletion leaves problems intact. Deletions remove entire affected problems. Assisted resolution replaces the resolved problem with the applicable duplicate problem and keeps unrelated identities. All four operations preserve Last Successful Reconciliation. |
| 72 — Physical acceptance | A single generated, isolated catalog and synthetic playable MP3 library cover all workflows, including both substitution choices. The owner passed PA1–PA6. |

### 62.1 Application and HTTP interfaces

`application/catalog_mutations.py` prepares and executes the four operations.
`POST /api/admin/catalog-mutations/confirmation` returns authoritative tracks,
direct playlist memberships and names, applicable persisted problem facts,
and choice-specific tokens. `POST /api/admin/catalog-mutations` takes the same
selection, the token, and the applicable choice. The token covers the
displayed consequences and deletion-related problems. A change elsewhere
that leaves those facts intact leaves the confirmation valid. Tokens are
stateless and scoped to the operation and affected records.

The application event loop reserves execution only in NO_GAME, when
reconciliation and other catalog mutations are idle. The same reservation
guards game creation and maintenance start. An admitted request retains
the reservation through worker completion, including if the request is
canceled. `GET /api/admin/maintenance` exposes mutation availability.
`GET /api/admin/catalog` includes a map of nonzero direct playlist counts,
read in the same snapshot as the catalog.

Assisted resolution releases its read transaction before observing the
files with the existing reconciliation inspection and fingerprint code.
Then `BEGIN IMMEDIATE` serializes the final database comparison, path and
fingerprint ownership checks, and all writes. Every operation rolls back
on failure. Identity and Date Added survive for retained records.
Playlist inclusions continue to derive inherited memberships from the
direct sets. The existing conditional playlist Save includes direct
membership IDs and compares its saved-state fingerprint under
`BEGIN IMMEDIATE`, so a stale save in another session requires review.
Completed game history is immutable. There is no schema change and
Alembic remains at `0011_catalog_problems`.

Assisted validation checks the persisted paths relevant to the problem.
It does not inventory newly added files, lock files, or protect against
subsequent external changes. Reconciliation remains explicit. Complex
conflicts, file management, portable playlists, and catalog rebuild remain
outside Increment 8.

### 62.2 Problem media and workspace behavior

`GET` and `HEAD /api/admin/catalog-problems/{problem_id}/media?path=…`
serve eligible associated observations via the same file containment and
delivery safeguards as catalog preview. The file response supports ranges.
The standalone player accepts only its original track-ID form or a
root-relative URL for the administrative problem-media endpoint. Both
forms retain opener checks, request ordering, playback controls, and
unavailable-file handling.

Mutation success clears Catalog Songs and Catalog Problems selections,
resets scroll, and invalidates earlier responses. Hidden workspaces reload
on return. A clean editor that was left open while switching workspaces
reloads its catalog and saved state on return. A dirty editor must be saved
or discarded before starting any mutation. Details, search, and preview
remain available with a dirty draft.

### 62.3 Isolated physical acceptance

From the repository root, use FFmpeg and desktop Firefox. Generate the
fixture and run the server in the foreground. Open
`http://127.0.0.1:8068/admin`. Allow the standalone popup if prompted.
Leave reconciliation untouched while running the scenarios.

```bash
WST_MUTATIONS_ACCEPTANCE_DIR=$(mktemp -d /tmp/wst-mutations-acceptance.XXXXXX)
.venv/bin/python -m tools.prepare_catalog_mutations_acceptance "$WST_MUTATIONS_ACCEPTANCE_DIR" &&
env -u WST_PUBLIC_URL WST_DATABASE_PATH="$WST_MUTATIONS_ACCEPTANCE_DIR/catalog.sqlite3" \
  WST_MUSIC_ROOT="$WST_MUTATIONS_ACCEPTANCE_DIR/music" WST_HOST=127.0.0.1 WST_PORT=8068 \
  .venv/bin/python -m who_sings_that.web
```

- **PA1 — Delete Songs.** In Catalog Songs, filter Artist to Harbor. Select
  **Beacon** and Ctrl-select **Fog**. In Delete Catalog Records, confirm
  that both songs appear and that Delete Set shows two selected songs
  and Delete Encore shows one. Check the warning, initial focus on Cancel,
  and red Delete Songs action. Confirm and verify the two records leave
  the table. In Playlists, Delete Set contains only Reference and Delete
  Encore is empty. Acceptance Mix reflects the change through composition.
- **PA2 — Replace in Playlists.** Clear the Artist filter. Select
  **Elan AND Co / City Lights Studio**. In Replace in Playlists, check that
  Artist contains the quoted name and Title starts empty. Try a Boolean
  Title search such as `Live AND NOT Studio`. Select **City Lights Live**,
  try Preview Song and Song Details, then Continue. City Set transfers
  the membership and City Overlap already includes the replacement.
  Leave deletion unchecked and confirm the gold Replace Song action.
  Verify both catalog records remain and City Overlap contains one song.
- **PA3 — Replace and Delete.** Select **Harbor / Riverside Demo** and
  choose **Riverside Master**. The deletion checkbox starts unchecked.
  Check it to see the warning and red Replace and Delete action. Cancel
  and reopen the confirmation to verify the box resets. Check it and
  apply. Riverside Demo leaves the catalog, Riverside Master remains, and
  Riverside Set and Riverside Overlap contain the replacement.
- **PA4 — Resolve Relocation.** In Catalog Problems, open the ambiguity
  for **Mira / Paper Moon**. Candidate 2 precedes Candidate 10 and neither
  is selected. Select and preview each path. Candidate 2 is the lower
  tone and Candidate 10 the higher tone. Choose Candidate 2 and resolve.
  Open the resulting Duplicate song problem and confirm Candidate 10
  appears as the remaining copy. Moon Set still contains Paper Moon.
- **PA5 — Resolve Conflict.** Open the conflict with records
  **#1 Iris / North Star** and **#2 Owen / South Star**. The current
  Claimant.mp3 has North Star metadata and a higher tone than Owner.mp3.
  Preview both, then choose record #2. Check the Resolution Summary,
  including the Stars Overlap consolidation and North Set transfer.
  Apply Resolve Conflict. Catalog Songs now lists North Star at
  Conflict/Claimant.mp3, and Catalog Problems reports Conflict/Owner.mp3 as
  a duplicate copy. The former South Star catalog metadata is gone.
- **PA6 — Common behavior.** Before applying the above operations, start
  a New Playlist, enter a name, and switch to Catalog Songs or Catalog
  Problems. A mutation attempt shows a WARNING. Return to Playlists and
  discard the draft. Check that hiding and revisiting workspaces preserves
  filters and sorting, and that a committed mutation clears selection and
  resets scroll. Use keyboard navigation in the song table, Tab between
  dialog controls, and Escape to cancel. Leave the player open before
  applying a mutation and confirm it does not close or switch sources.
  The next explicit preview changes the source.

Stop the foreground server with Ctrl+C. In the same shell, remove only the
generated directory after closing the browser session.

```bash
case "${WST_MUTATIONS_ACCEPTANCE_DIR:-}" in
  /tmp/wst-mutations-acceptance.*)
    test -f "$WST_MUTATIONS_ACCEPTANCE_DIR/catalog.sqlite3" &&
      test -d "$WST_MUTATIONS_ACCEPTANCE_DIR/music" &&
      rm -rf -- "$WST_MUTATIONS_ACCEPTANCE_DIR"
    ;;
esac
```

### 62.4 Automated verification

The starting commit was `ea84a5a` with a clean working tree, admin assets
v31, and Alembic head `0011_catalog_problems`. A temporary checkout of that
commit passed 1,106 Python tests and 120 JavaScript cases across 17 files.

Increment 8 advances the administrative assets to v32. The Python
mutation tests use real SQLite and synthetic MP3 fixtures. They exercise
deletion, substitution, both eligible conflict types and retention
choices, rollback, game and maintenance admission, stale database and
file facts, conditional playlist saves, problem lifecycle, history,
timestamp preservation, and problem media authorization and range delivery.
The Firefox mutation suite uses the physical acceptance seed. It exercises
the dialogs, filtering, checked and unchecked replacement, stale and
retryable failures, the editor guard, cache refresh, preview playback, and
keyboard activation.

```bash
.venv/bin/python -m pytest -q
node --test --experimental-test-isolation=none tests/js/*.test.mjs
.venv/bin/ruff check .
git diff --check
.venv/bin/alembic heads
```

The browser runs used cached Playwright 1.65.3 with Firefox build 1572.
From the repository root with Playwright and its Firefox build available,
the commands for the browser runs are below. Each runner owns and closes
its test server.

```bash
.venv/bin/python tests/browser/run_catalog_mutation_regressions.py
.venv/bin/python tests/browser/run_catalog_regressions.py
.venv/bin/python tests/browser/run_catalog_problems_regressions.py
.venv/bin/python tests/browser/run_admin_regressions.py
.venv/bin/python tests/browser/run_live_lifecycle.py
.venv/bin/python tests/browser/run_production_ui_regressions.py
```

Final Python verification passed **1,125 tests**. JavaScript verification
passed **121 cases across 17 files**. Ruff lint and Git whitespace checks
passed. The focused Catalog Mutations suite, Catalog Songs, Catalog
Problems, full administration and standalone preview, live lifecycle,
and production UI Firefox runs passed.

### 62.5 PA6c modal focus correction (administrative assets v33)

The owner passed PA1–PA5, PA6a, and PA6b. Desktop Firefox exposed a
keyboard defect in PA6c in Delete Catalog Records, Song Details, and
Select Replacement Song. The native modal makes the background document
inert, but Firefox can still advance sequential focus into its browser
chrome when Tab or Shift+Tab crosses the end of the dialog's tab order.

All eleven administrative dialogs now open through the shared
`showAdminModal` helper. It uses the most recently opened active modal
and wraps unmodified Tab or Shift+Tab at its focus boundaries. The
current focus candidates are evaluated on each Tab. Hidden, disabled,
and inert content is skipped, and scrollable regions participate in the
cycle. If an in-flight operation temporarily leaves the dialog without
a tab stop, the dialog itself retains focus. Native navigation handles
the controls within the bounds. Initial focus, Escape, focus restoration,
browser shortcuts, and standalone preview keep their existing behavior.

The owner successfully retested PA6c in v33, including focus containment
in nested dialogs and focus restoration when closing Song Details from
the replacement selector.

Firefox verification passed the Catalog Mutations, Catalog Songs,
Catalog Problems, and full administrative regression runners, including
standalone preview. The focused test covers wrapping in both directions,
the nested selector and Song Details, scrollable regions, delayed
content, and controls that enable or disable during an operation.
The targeted Python run passed 44 tests, the JavaScript run passed all
121 cases, and Ruff lint and Git whitespace checks passed.


### 62.6 Assignment D closure

Owner physical acceptance is complete. PA1–PA6 passed, including the
PA6c retest in administrative assets v33. No outstanding defects remain.
Assignment D and Increment 8 are complete and accepted.

## 63. Assignment E / Increment 9 — Portable playlist export and import

### 63.1 Export and document contract (Decisions 73, 74, and 84)

Use **Export Selected Playlists…**, **Export All Playlists…**, or
**Import Playlists…** from Playlists. The listing accepts Ctrl toggle,
Shift range, and Ctrl+A selection, with the same keyboard navigation
as the catalog song grid. Edit, Delete, and View Resolved Songs require
one selected playlist. The editor’s **Portable Playlists** control
provides access to export during an unsaved draft.

Both exports read saved definitions in one SQLite snapshot. Selected export
follows direct child links recursively and emits each shared definition once.
Export All emits all definitions independently. Empty playlists and unhealthy
catalog memberships with usable artist and title are included. The browser
handles the download with a suggested name of `WST-{name}.json`,
`WST-Selected-Playlists.json`, or `WST-All-Playlists.json`. Unicode
filenames are passed through `Content-Disposition` and the browser download
attribute. Export feedback reports delivery to the browser.

The v1 document is UTF-8 JSON with `format: "wst-playlists"`, integer
`version: 1`, and a flat `playlists` array. Each definition includes a
`name`, string `description`, `includes` array of direct child names,
and `songs` array of direct `{artist, title}` references. Empty text and
collections use empty strings and arrays. No installation-specific
recording or playlist identifiers are stored in the document. Fixed
formatting, a trailing newline, locale-independent accent-insensitive natural
sorting, and original-text tie breaking give repeatable bytes. Recording
references with identical normalized artist and title collapse per playlist.
The first stored display pair in export order represents the group. Export
reports how many distinct memberships collapsed and separately counts
memberships whose stored artist or title cannot participate in matching.

The Export All download function and `GET /api/admin/playlists/export-all`
are available for reuse in the Assignment F Rebuild Catalog confirmation.
That integration is pending. Selected export uses
`POST /api/admin/playlists/export-selected` with the selected playlist IDs.
These are request parameters only. The downloaded file uses portable names.

### 63.2 Review, conflict handling, and commit (Decisions 75–80 and 83)

Select a file, review the proposal, and confirm with **Import Playlists**.
The server validates the file bytes, format version, required values,
playlist names, referenced definitions, and the document inclusion graph.
Every referenced child must be defined in the file. Repeated normalized
song and child references within a playlist collapse. Duplicate normalized
playlist definitions, repeated JSON fields, and invalid UTF-8 or cyclic
documents are rejected. The request accepts up to 32 MiB of playlist JSON,
8 MiB of review options, and 64 KiB of multipart overhead. There are no
separate playlist or membership count caps.

Matching uses stored artist and title, with the recording identity
normalizer (NFKC, collapsed whitespace, and case folding). Matching covers
all health states. One record matches automatically, zero matches creates
a missing pair, and multiple records require an explicit choice per pair.
Pairs and direct memberships are counted separately. Issues list the
affected destination playlists. The maintainer can choose or clear an
ambiguous candidate and use the existing eligibility rules, standalone
preview, and nested Song Details. Missing pairs and unresolved ambiguities
are omitted on commit. Definitions that become empty remain valid.
Issue lists can be copied through the browser clipboard or the selection
fallback used for trusted-LAN HTTP.

Each destination name conflict defaults to **Keep Existing**, retaining
the saved playlist and routing imported parent references to it. **Replace
Existing** preserves the saved identity and Date Added and replaces direct
memberships, direct children, and description. Existing parents therefore
resolve through the updated contents. **Import Under New Name** creates a
separate destination with the maintainer’s validated name, routes imported
references to it, and preserves the original playlist. Review validates
the mapped graph with retained existing edges and reports a cycle path
when choices would introduce a cycle. Ignored definitions are excluded
from proposed song membership counts. Replacement requires a prominent
warning and red final action. A wholly ignored or invalid proposal cannot
be confirmed.

The read-only review takes a short SQLite snapshot and returns a signed
confirmation bound to the document, destination choices, relevant catalog
match sets, replacement contents, and affected graph facts. The write
transaction reserves SQLite with `BEGIN IMMEDIATE`, recomputes those facts
and validates the final graph before writing. It allocates new playlist
identities, clears replaced direct sets, and writes final memberships and
child links together. A stale confirmation returns an error and requires
reanalysis and a new confirmation. Reanalysis can carry forward eligible
song choices and name resolutions. A replacement choice is carried forward
only if its destination identity and saved contents still match. Unrelated
database changes do not invalidate the proposal.

### 63.3 Admission, progress, and results (Decisions 81 and 82)

Export reads the saved database during gameplay, maintenance, catalog
mutation, and draft editing. Import is admitted in NO_GAME and while a
game exists. It leaves the prepared deck, playlist snapshot, and game
history intact. The existing process-owned maintenance controller
coordinates import execution with reconciliation and catalog mutation.
Read-only review has no long-lived reservation. The browser detects
unsaved changes in its local draft and rechecks before confirmation. The
server rejects requests that report such changes and independently checks
server-owned operations. Draft contents are local to each browser session.
Import and export do not traverse or inspect music files, change catalog
records or Catalog Problems, change maintenance timestamps or installation
preferences, or initiate reconciliation. Preview requests use the separate
standalone player.

Show an immediately visible progress bar and disable the initiating action
while an administrative operation is pending. Use actual determinate
progress when available and indeterminate progress otherwise. Remove the
indicator as soon as the operation completes. Do not delay rendering or
completion for presentation purposes. Export, import analysis, and import
execution use inline indeterminate progress.

Committed results show the outcome counts, omissions, and elapsed time.
Missing and unresolved issue lists remain available and can be copied until
the results close. The Playlists listing refreshes in its saved order, clears
selection, and returns to the top. Administration invalidates affected
playlist context, and Song Details obtains fresh membership and provenance
when opened. The standalone preview source and transport remain independent
of these operations.

### 63.4 Verification and performance

The verified baseline was clean `master` at `51922f8`, administrative
assets v33 and Alembic head `0011_catalog_problems`. In an isolated baseline
checkout, `python -m pytest -q` passed 1,125 tests. Executing each JavaScript
test file directly passed 121 assertions across 17 files. Assignment D /
Increment 8 was physically accepted per Section 62.6. Increment 9 used
administrative assets v34 for functional acceptance and v35 for the
cosmetic corrections. Both use the same Alembic head.

The SQLite tests cover deterministic export, concurrent snapshot reads,
validation, Unicode, catalog health, conflict resolution, deep composite
imports, rollback, stale confirmation, admission, and active game deck
preservation. The focused Firefox runner exercises file selection, downloads,
issue review and clipboard fallback, nested Song Details and preview,
conflict choices, progress, retry, stale review, and the refreshed workspace.

Automated verification commands from the repository root:

```bash
.venv/bin/python -m pytest -q --tb=short
for file in tests/js/*.test.mjs; do node "$file" || exit; done
.venv/bin/python tests/browser/run_portable_playlist_regressions.py
.venv/bin/python tests/browser/run_admin_regressions.py
.venv/bin/python tests/browser/run_catalog_regressions.py
.venv/bin/python tests/browser/run_catalog_problems_regressions.py
.venv/bin/python tests/browser/run_catalog_mutation_regressions.py
.venv/bin/python tests/browser/run_live_lifecycle.py
.venv/bin/python tests/browser/run_production_ui_regressions.py
.venv/bin/ruff check src tests tools
git diff --check
```

The Python suite passed 1,151 tests, including 26 portable playlist cases.
All 121 JavaScript cases passed across 17 files. The focused portable
playlist runner and the full administration runner passed, including
standalone preview and five-viewport listing scroll checks. The Catalog
Songs, Catalog Problems, Catalog Mutations, live lifecycle, and production
UI Firefox runners also passed. Browser verification used managed loopback
servers, Playwright Firefox, and disposable fixtures. Ruff lint and Git
whitespace checks passed.

A local synthetic run used an Intel Core i5-8265U, Python 3.14.10, and
temporary SQLite files with the application’s default engine settings.
The source had 8,000 catalog songs, 180 playlists (140 leaf and 40 composite),
18,400 direct memberships, and 239 inclusion relationships. The export
was 1,605,064 UTF-8 bytes. Each run restored into a fresh database seeded
with the same catalog. Three runs measured the database service and JSON
validation paths in milliseconds. Fixture generation, HTTP transfer,
and browser rendering were outside the timing.

| Run | Export | Validation and analysis | Validation and execution |
| --- | ---: | ---: | ---: |
| 1 | 327.5 | 478.9 | 706.1 |
| 2 | 336.3 | 516.4 | 840.4 |
| 3 | 388.0 | 503.9 | 865.2 |
| Median | 336.3 | 503.9 | 840.4 |

### 63.5 Isolated owner physical acceptance (Decision 85)

Owner functional physical acceptance passed for PA1–PA7 with no functional
defects. The PA7c sort-preservation criterion is not applicable because the
main Playlists table has no interactive column sorting. All other PA7c
criteria passed. Interactive sorting is deferred to the application-wide
v1.0.0 sorting audit in Section 60.10.

The two cosmetic findings were the midword break in the Review Playlist
Import **Action** heading and incorrect singular forms in count-dependent
copy. Assets v35 apply the Increment 7 heading conventions to portable
playlist dialog tables. Single-word headings stay intact and multiword
headings wrap at word boundaries. Long playlist names and action text can
still wrap in the body, and the existing scrolling containers remain in use.
Export and import warnings, review and results summaries, and conflict and
issue dialogs use singular wording for one and plural wording otherwise.
The owner visually accepted v35, confirming that headings wrap at word
boundaries, singular and plural wording is correct, and wrapping of
multiword action descriptions is acceptable. All applicable PA1–PA7
criteria passed. No outstanding defects remain. Assignment E / Increment 9
is complete and closed.

For v35, the focused portable playlist and administrative asset tests
passed (27 tests). The portable playlist Firefox regression suite passed
using a disposable fixture, including singular and plural wording checks
and checks for midword heading breaks at desktop viewport widths of 1024,
1280, and 1440 CSS pixels. Ruff lint, JavaScript syntax, and Git whitespace
checks passed.

The owner fixture at `/tmp/wst-portable-acceptance.glh8Qn` was preserved.
The following records the original fixture setup and acceptance procedure. It prepares
a fresh fixture directory with FFmpeg on PATH and starts the server in
the foreground. Keep the shell open and visit
`http://127.0.0.1:8319/admin`. Import files are in the printed fixture
directory. Use a browser with downloads and preview popups enabled for
this loopback site.

```bash
wst_portable_fixture=$(mktemp -d /tmp/wst-portable-acceptance.XXXXXX)
.venv/bin/python -m tools.prepare_portable_playlists_acceptance "$wst_portable_fixture"
printf '%s\n' "$wst_portable_fixture"
WST_DATABASE_PATH="$wst_portable_fixture/catalog.sqlite3" \
  WST_MUSIC_ROOT="$wst_portable_fixture/music" WST_HOST=127.0.0.1 WST_PORT=8319 \
  .venv/bin/python -m who_sings_that.web
```

1. **PA1 — Export.** Select **Élan Export 2** and export selected.
   The suggestion is `WST-Élan Export 2.json`. Confirm the description
   **Unicode résumé**, the direct **Mira / Aurora** reference, and the
   nested **Export Middle** → **Export Shared** chain. Ctrl-click
   **Export Branch 10**, export selected, and look for one **Export
   Shared** definition despite both branches using it. Export all and
   check `WST-All-Playlists.json` includes **Export Empty**. Each of
   these exports reports one collapsed membership from the two
   **Nova / Echo** takes in **Export Shared**. The unavailable
   **Nova / Horizon** membership in the same playlist is exported.
2. **PA2 — Clean import.** Select `clean.json`. Review four new
   definitions and two automatic direct matches, then import with the
   gold action. Check SUCCESS, the refreshed listing with cleared
   selection, and **Clean Mix** in View Resolved Songs. Inspect the
   shared **Clean Leaf** inclusion and its song, and check **Clean Empty**
   remains present.
3. **PA3 — Missing songs.** Review `missing.json` and open **Review
   Missing Songs…**. Copy the one **Absent Artist / Lost Signal** entry and
   paste it into a local text editor. It lists **Missing One** and
   **Missing Two**. Confirm with the warning about two omitted direct
   memberships. Review the same pair from the results, then check that
   **Missing One** retains **Aurora** and **Missing Two** appears empty.
4. **PA4 — Ambiguous matches.** Review `ambiguous.json` and open **Review
   Ambiguous Matches…**. In **Echo**, select **Take 2/Nova - Echo.mp3** and
   preview the low tone (310 Hz). **Take 10** plays a higher tone (850 Hz).
   Open Song Details for the chosen take and close it back to the match
   dialog. Go to **Horizon**, select the missing **Take 10** record, and
   observe that its Preview Song button is unavailable. Clear Selection,
   return to **Echo**, and verify the earlier choice is still selected.
   Leave **Horizon** unresolved and import. Results report two manual
   memberships, one omitted membership, and a read-only **Horizon**
   unresolved entry. **Ambiguous Mix** and **Ambiguous Leaf** share the
   selected Echo recording.
5. **PA5 — Name conflicts.** Open `conflicts.json` and compare existing
   and imported direct counts. Try the bulk buttons, then leave
   **Conflict Keep** as Keep Existing, choose Replace Existing for
   **Conflict Replace**, and use Import Under New Name with **Rehomed Set**
   for **Conflict Rename**. Confirm the replacement warning and red
   action. **Conflict Keep** retains its original description and **Aurora**.
   **Conflict Replace** shows **New replacement** and **Aurora**.
   **Conflict Rename** retains **Lantern** and **Rehomed Set** has **Aurora**.
   **Imported Conflict Parent**
   includes the kept, replaced, and renamed destinations. **Existing
   Conflict Parent** still includes the original **Conflict Rename** and
   inherits the replacement through **Conflict Replace**.
6. **PA6 — Invalid files.** Try `invalid-syntax.json` and
   `invalid-cycle.json`. Check the ERROR feedback and absence of a
   successful review. Then use `conflict-cycle.json`, choose Replace
   Existing for **Cycle Anchor**, and leave **Cycle Existing Child**
   set to Keep Existing. The review identifies the cycle and disables
   confirmation. Cancel. The saved fixture relationships remain
   available for inspection.
7. **PA7 — Common behavior.** Pause a known standalone preview and leave
   its window open. Start a new playlist and type **Unsaved portable draft**.
   Open the editor’s **Portable Playlists** control. Import shows the
   save-or-discard warning. Export All downloads the saved collection
   without the draft. Dismiss the popover, cancel the editor, and discard the
   draft. Review a file and use Tab, Shift+Tab, and Escape inside review
   and nested dialogs. Focus remains in the top modal and restores to its
   invoking control on close. Import `common.json` and look for **Common
   Restore** with **Lantern** in the refreshed listing. Verify that the
   listing keeps its saved order and scrolls to the top. PA7c's
   interactive sort-preservation check is not applicable. Check
   that the preview can still play its original recording. Progress may
   pass quickly with this small fixture. The browser test holds requests
   in flight to verify it.

Stop the foreground server with Ctrl+C. From the same shell, remove just
the generated fixture directory after confirming the path:

```bash
if [[ "${wst_portable_fixture:-}" =~ ^/tmp/wst-portable-acceptance\.[A-Za-z0-9]{6}$ ]]; then
  rm -r -- "$wst_portable_fixture"
fi
unset wst_portable_fixture
```

## 64. Assignment F — Rebuild Catalog and integrated acceptance

Assignment F and Increments 10 and 11 are complete and accepted.
Automated functional verification, integrated workflow testing,
regression testing, and owner visual acceptance are complete.
Administrative assets are v37 and Alembic remains at
`0011_catalog_problems`.

This closes the overall catalog administration development effort
encompassing Assignments A–F. No outstanding defects remain.

### 64.1 Decisions 86–94

| Decision | Implementation |
| --- | --- |
| 86 — Fresh catalog | Rebuild removes existing songs, playlists, memberships, inclusion relationships, and Catalog Problems. It stages a fresh catalog, assigns fresh IDs and Date Added values, and updates Last Successful Reconciliation. It retains completed history, settings, and physical files. Portable playlist export and import are explicit actions. |
| 87 — Admission | The shared maintenance controller reserves rebuild in NO_GAME. During confirmation validation and active rebuild it gates game creation, playlist writes and imports, catalog mutations, assisted resolution, and other maintenance. Catalog, playlist and Song Details reads, standalone preview, and portable export remain available. The initiating page uses the established save-or-discard warning. Obsolete saves are rejected by the existing playlist ID and composition validation. |
| 88 — Confirmation | Catalog Songs opens one dialog with an explicit warning, three current counts, preservation and optional export guidance, and initial focus on Cancel. Export All Playlists uses the portable download path and leaves the dialog open. The destructive action checks the reviewed fingerprint and presents a refreshed review if the underlying state changed. |
| 89 — Progress and cancellation | Rebuild uses the existing retained server status, polling, progress and cancellation gate. Enumeration, analysis, and database update are indeterminate. Inspection reports determinate progress and healthy and unhealthy counts. Closing or leaving the dialog preserves server ownership. Cancellation and failure state that the original catalog, playlists, and Catalog Problems remain unchanged. Failure includes a diagnostic. |
| 90 — Results | The existing results interface reports committed removal, inspection, insertion and problem counts, including zeros, along with elapsed time. New problems link to Catalog Problems. The results explain what was preserved and where to import an earlier export. |
| 91 — Presentation reset | A successful rebuild invalidates catalog and playlist data and restores affected workspaces to their initial state in place, including inactive workspaces. Navigation and the standalone preview window retain their context. Obsolete media URLs use the existing error response. Canceled and failed rebuilds preserve workspace state. Songmaster playlist discovery continues to fetch current availability when opened. |
| 92 — Analysis reuse | The existing discovery and analysis pipeline uses an empty catalog snapshot for rebuild. Deterministic fingerprint ownership, media and metadata checks, and problem construction are shared. A readable empty library is valid. An unavailable library fails before database replacement. |
| 93 — Atomic replacement | A single SQLite `BEGIN IMMEDIATE` transaction rechecks confirmation state, deletes affected records and relationships, inserts the new catalog and problem references, and updates Last Successful Reconciliation. Any pre-commit exception rolls back all changes, including sequence changes. SQLite's existing sequences and migrations remain in use. Backup management remains outside rebuild. |
| 94 — Acceptance | Codex owns functional acceptance for this and future assignments. The owner evaluates appearance, wording, readability, layout, and interaction ergonomics using the isolated visual fixture. |

### 64.2 Architecture

A SHA-256 fingerprint covers the ordered stored rows of songs, playlists,
playlist relationships, Catalog Problems and their references, and the
maintenance timestamp. Confirmation reads those rows in one consistent
snapshot. The controller reserves admission during the off-loop verification
read and rejects rebuild while an admitted playlist write is outstanding.
The worker verifies the fingerprint again after acquiring SQLite's write
reservation. Existing foreign-key cascades remove dependent playlist
memberships and problem references. The shared writer resolves planned
problem references using the newly allocated track IDs.

The controller retains the most recent successful rebuild ID independently
of the latest operation status. A page that misses a terminal poll can
still reset when another maintenance operation supersedes the results.
Status and its retention follow the existing server-process lifetime.
Administration resets its workspaces in the same document so the
separate preview window and audio source remain independent.

### 64.3 Automated verification

The focused Python coverage exercises same-count stale confirmation,
export without rebuild, both directions of playlist-write admission,
game and maintenance restrictions, read-only access, stale saves,
cancellation in enumeration, inspection, and analysis, and the closed
cancellation gate once database update begins. It compares complete
database dumps for cancellation and failure, including an injected
failure at the last database write and an out-of-band edit after admission.
Fresh, previously unused track IDs, current Date Added, duplicate
ownership, problem references, cascades, and an empty rebuild are checked.

The Firefox workflow drives portable export, physical rename, removal and
addition, a real rebuild, missing and ambiguous import review, restored
inclusion membership, and browser gameplay. It also exercises the
confirmation and cancellation dialogs, stale confirmation, browser refresh
and navigation during progress, simultaneous browser sessions, inactive
workspace reset, and independent preview.

The complete Python suite passed **1,161 tests**, including 10 focused
rebuild cases. All **121 JavaScript tests** passed across 17 files. Ruff,
Python compilation, administrative JavaScript syntax checks, and Git
whitespace checks passed. The Alembic head check returned
`0011_catalog_problems`.

The existing Catalog Songs, Catalog Problems, Catalog Mutations, Portable
Playlists, production UI, and live lifecycle Firefox suites passed.
Firefox 142.0.1 reproduced baseline layout assertions in the Catalog
Songs and Administration suites. Firefox 155.0 passed the Catalog Songs
suite and the Administration editor layout checks. The Administration
stale-source fixture now buffers actual responses before simulating their
late delivery. The previous fixture reproduced a Playwright route error
on the original commit.

A separate baseline probe traced native Firefox wheel input in the
4,100-song Resolved Songs check. At 640×480, the 131-pixel-high grid
received an unprevented, pixel-mode wheel event with a delta of 350.
The event moved the grid from 0 to 118 pixels. The surrounding dialog
stayed at 0. At 600×640, the 282-pixel-high grid moved 254 pixels for
the same requested delta. The measurements are consistent with Firefox
limiting the distance of an individual wheel event at small viewport
heights. The timeout was caused by the test expecting at least 200 pixels
from one event, even when the correct scroll container was moving.

The test now sends up to three real wheel events and waits for forward
movement after each one. The 200-pixel threshold, sticky table header,
stationary controls, keyboard scroll, and five viewports remain part of
the check. The complete rerun reached a second single-event assumption
in the compact membership legend. Its wheel event also moved the list,
but the final item remained outside the viewport. The same bounded
real-wheel helper now drives the legend to its lower boundary and the
playlist listing past its existing 200-pixel threshold. The legend's
visibility assertion, stationary listing controls, and scroll-isolation
checks are retained. These corrections change only browser test code.

The corrected Resolved Songs check passed all five viewports against the
baseline application. A separate focused run on the Assignment F build
passed the previously unreached saved and draft viewer, membership
overflow, management scrolling, scroll isolation, and standalone
preview checks. The complete legacy Administration rerun passed on
Firefox 155.0 with Playwright 1.56.0, including all of those checks.
Playwright logged an asynchronous `Target closed` warning during
preview teardown. The preview assertions passed and the runner exited
with status 0.

The integrated Firefox run passed. It inspected seven physical files
and committed four catalog records and three problems, one each for a
duplicate recording, invalid media, and invalid metadata. Import
restored three playlist definitions and both inclusion relationships.
The removed song was reported and omitted, and the ambiguous song was
resolved to the original recording. A scored game using the restored
playlist produced one new history archive. The original archive,
historical song data, playback preferences, and scoring configuration
were verified against the pre-rebuild values. Use the runner below
to repeat the workflow with Playwright Firefox and FFmpeg.

```bash
.venv/bin/python tests/browser/run_catalog_rebuild_regressions.py \
  --screenshots /tmp/wst-assignment-f-acceptance/screenshots
```

### 64.4 Owner visual acceptance

The owner accepted all five v36 visual scenarios covering rebuild confirmation,
optional playlist export, active progress, the cancellation outcome,
and successful results with navigation to Catalog Problems. The sole
cosmetic correction in v37 adds the colon to **WARNING:** in the
confirmation dialog, matching the administrative message convention.
The owner verified the corrected **WARNING:** message and completed
visual acceptance on v37.

The prepared fixture for this review is
`/tmp/wst-assignment-f-acceptance/owner.P4o9U0`. To use it, set
`fixture=/tmp/wst-assignment-f-acceptance/owner.P4o9U0` and run the
`serve` command below. The following commands reproduce the fixture
from scratch. A loopback smoke test verified the visual launch and the
starting counts of three songs, three playlists, and one Catalog Problem.

Run these commands from the repository root with FFmpeg and the
existing application environment.

```bash
fixture=$(mktemp -d /tmp/wst-rebuild-owner.XXXXXX)
.venv/bin/python -m tools.prepare_rebuild_acceptance prepare "$fixture"
.venv/bin/python -m tools.prepare_rebuild_acceptance serve "$fixture" --visual --port 8765
```

1. Open <http://127.0.0.1:8765/admin#catalog-workspace>. Choose **Rebuild Catalog…**
   and inspect the warning, counts, button colors, and initial focus on Cancel.
2. Choose **Export All Playlists…**. Review the browser download behavior and
   the in-dialog feedback. The confirmation stays open.
3. Choose the red **Rebuild Catalog** button. The fixture holds inspection
   for about 15 seconds so the progress dialog can be reviewed. Close and
   reopen it using **View Progress…** if desired.
4. Use **Cancel** during inspection and review the cancellation outcome.
5. Run rebuild again and let it complete. Review the results and the
   **View Catalog Problems** navigation.

Stop the fixture server with Ctrl+C. Remove the directory created by
`mktemp` with `rm -r -- "$fixture"` and remove the downloaded export from
the browser's download folder if desired. For a fresh retry, create a new
directory and repeat the preparation command.

Screenshots captured by the integrated Firefox runner are in
`/tmp/wst-assignment-f-acceptance/screenshots/`.

| View | File |
| --- | --- |
| Confirmation | `01-confirmation.png` |
| Optional export | `02-optional-export.png` |
| Active progress | `03-active-progress.png` |
| Cancellation | `04-cancellation.png` |
| Successful results | `05-results.png` |

## 65. Playback and Scoring

The combined Playback Defaults and Scoring assignment (Decisions 95–103)
is complete and accepted with administrative assets **v39** and Alembic
revision `0012_scoring_snapshots`. Automated functional verification and owner
visual acceptance are complete. No outstanding defects remain.

### 65.1 Decisions 95–103

| Decision | Implemented behavior |
| --- | --- |
| 95 — Playback Defaults | Edit the factory row. The Songmaster's Restore Factory Defaults reads the persisted values into the editor. An accepted Songmaster Save applies them to the game and remembered preferences. |
| 96 — Combined dialog | Playback Defaults and Scoring share one modal and one Save Settings action. Their persisted settings remain in separate tables. |
| 97 — Admission | Configuration is available during games and catalog maintenance. Configuration commits and game creation use SQLite snapshots. Reconciliation and rebuild preserve the two settings tables. |
| 98 — Validation | Playback uses the Songmaster's server-side `GameEngine.validate_game_settings`. Scoring validates nonnegative Artist, Title and Both integers, a nonpositive Neither integer and a finite decimal multiplier of at least 1.0. |
| 99 — Game lifetime | Validated scoring is immutable from Create Game, including the lobby, through round transitions, scoring, corrections, and archival. |
| 100 — Migration and repair | The production baseline includes the earlier scoring seed and historical snapshot columns. Revision `0003_neither_score` adds the fixed Neither value, initially zero. Missing or invalid scoring rejects game creation and remains repairable through the modal. |
| 101 — Save and cancel | The dialog reloads on open. Save Settings follows dirty state. Validation and database errors keep the draft available. A stale save requests reopening. Cancel, Escape, and Close use discard confirmation for a dirty draft. |
| 102 — Navigation | Playback and Scoring opens over the active light-mode Administration workspace. The modal reuses section styling, semantic messages, gold actions, and modal keyboard and focus behavior. |
| 103 — Acceptance | Codex verifies functional behavior against isolated databases. The owner reviews modal presentation and ergonomics using the visual fixture below. |

### 65.2 Persistence, concurrency, and validation

`GET /api/admin/playback-scoring` reads the raw factory and scoring rows in
one read transaction. It returns editable text, validation diagnostics for
stored values, and a fingerprint of row presence and contents. Blank fields
represent missing settings or unreadable field types, such as a stored BLOB.
`PUT /api/admin/playback-scoring` uses a short `BEGIN IMMEDIATE`
transaction to compare the fingerprint, validate the proposed settings,
and upsert both rows. A failed write rolls back the entire transaction. Comparison uses
raw persisted values, so another maintainer's textual edit is visible even
when numerically equivalent. A missing singleton can be re-created on save.
Only the `factory` playback row participates in the comparison and update.

The Create Game controller reads and validates the scoring row just before
creating the in-memory game. SQLite exposes one committed row even while an
administrative transaction is underway. A missing or invalid row is an
expected admission error and the controller remains running. Idle discovery
omits the Scoring Guide payload when scoring is unavailable. Games use
their own validated snapshot for all authoritative calculations and
projections.

Playback uses integer seconds and Decimal percent, with the established
nonnegative offset, positive duration, and 0–100 inclusive plateau bounds.
The server accepts at most 9,007,199,254,740,991 seconds for offset and
duration. Both fields round-trip through browser safe integers and SQLite
history integers. The Songmaster browser editor submits its plateau as a
JavaScript number. Administrative and factory persistence retain the text
precision accepted by the shared server validation.

Scoring accepts plain ASCII integers and plain decimal text. The technical
limits are 2,147,483,647 for a base award, the multiplier, and the resulting
per-answer award, plus 18 fractional multiplier digits. These bounds keep
individual scores and graph endpoints readily representable in SQLite and
JavaScript and leave headroom for cumulative scores and Decimal
calculations. The exact JSON playback preview is limited to 4,096 serialized
point-change cutoffs across Artist, Title, and Both. This bounds the
time spent calculating its exact thresholds and the snapshot size. The
limit depends on the product of each base award and the change in
multiplier. With multiplier 1.0 there are zero cutoffs. The authoritative
award uses exact rational interpolation and truncates once to an integer.
The Decimal multiplier remains available for display and archival.

Neither accepts integers from −2,147,483,647 to 0 and has no graph cutoffs.
The `completed_games` root stores four integer awards and the maximum
multiplier as exact decimal text. New Neither decisions record 1× as the
applied factor. Revision `0003_neither_score` adds zero to existing snapshots
and leaves absent snapshots unavailable. Archived rounds, scores and
hashes remain as stored. The zero default is implicit in the hash to
preserve idempotent retries for pre-upgrade games.

### 65.3 Automated verification

The complete Python suite passed **1,181 tests**. The focused Python run
passed **126 tests** covering configuration loading,
validation and boundaries, rollback and retry, stale saves, concurrent game
creation, lobby and round snapshots, correction and score reversal, archive
integrity, scoring repair, maintenance, and upgrades from existing schemas.
The complete JavaScript suite passed **121 tests** across 17 files. Ruff,
Python compilation, administrative JavaScript syntax, Git whitespace, and
the Alembic head check passed.

Firefox 155.0 with Playwright 1.56.0 passed the eight existing runners for
Administration, Catalog Songs, Catalog Problems, Catalog Mutations, Portable
Playlists, Rebuild Catalog, production UI, and live lifecycle. The
Administration runner logged its previously observed asynchronous Playwright
`Target closed` warning during preview teardown and exited successfully
after all assertions. The focused Playback and Scoring Firefox runner
passed at 1280×800 and 640×480, verified real Songmaster Restore and Save,
and captured the three screenshots below. The exact owner fixture was
smoke-tested on port 8766 and the server was stopped.

Early Python runs exposed a stalled sandboxed TestClient, a missing expected
controller rejection for invalid scoring, and foreign-key ordering in the
legacy history test fixture. The isolated suite was rerun with local socket
access after registering the rejection and correcting the fixture's insert
order. One intermediate full rerun received SIGTERM without a result.

To repeat the focused Firefox workflow with the project's Playwright Firefox
setup, run:

```bash
PYTHONPATH=. .venv/bin/python tests/browser/run_playback_scoring_regressions.py \
  --screenshots /tmp/wst-playback-scoring-v38/screenshots
```

Headless browser verification covers DOM behavior and layout. The owner
completed the v38 desktop visual review. See Section 65.5 for the follow-up.

### 65.4 Owner visual acceptance

Use desktop Firefox and the isolated fixture at
`/tmp/wst-playback-scoring-v38/owner.UF4QGR`. The fixture contains generated
catalog metadata and an empty music directory. From the repository root,
start a loopback-only server:

```bash
fixture=/tmp/wst-playback-scoring-v38/owner.UF4QGR
WST_DATABASE_PATH="$fixture/catalog.sqlite3" WST_MUSIC_ROOT="$fixture/music" \
  WST_HOST=127.0.0.1 WST_PORT=8766 .venv/bin/python -m who_sings_that.web
```

Open `http://127.0.0.1:8766/admin#catalog-workspace` and choose
**Playback and Scoring**.

1. Review the two sections, explanatory text, labels, units, fields, spacing,
   and gold actions. Edit a value to enable **Save Settings**.
2. Enter `0` for **Playback duration (seconds)** and choose **Save Settings**.
   Review the error banner, highlighted field, and field-specific message.
3. Set duration to `24` and choose **Save Settings**. Review the closed
   dialog, success message, and returned workspace. Reopen and edit a field
   if you want to review the discard confirmation.

v38 Firefox screenshots:

- `/tmp/wst-playback-scoring-v38/screenshots/01-initial-dialog.png`
- `/tmp/wst-playback-scoring-v38/screenshots/02-validation-feedback.png`
- `/tmp/wst-playback-scoring-v38/screenshots/03-successful-save.png`

To reproduce the fixture, create a fresh empty temporary directory with
`mktemp -d /tmp/wst-playback-scoring-v38/owner.XXXXXX` and pass that path to
`.venv/bin/python -m tools.prepare_playback_scoring_acceptance`. Use the new
path in the launch command. After acceptance, stop the foreground server
with Ctrl+C, close the browser tab, and remove only the fixture directory:

```bash
if [[ "${fixture:-}" =~ ^/tmp/wst-playback-scoring-v38/owner\.[A-Za-z0-9]{6}$ ]] &&
   [[ -f "$fixture/.wst-playback-scoring-fixture" ]]; then
  rm -r -- "$fixture"
fi
```

### 65.5 Owner acceptance corrections in v39

The owner completed visual acceptance of v38 and identified two presentation
issues. The Playback and Scoring dialog used an upper-right X, and zero
playback duration produced an unnecessarily technical message.

The dialog now uses footer **Cancel** and Escape, with dirty-edit confirmation
and focus restoration. Existing Administration dialogs normally use labeled
footer actions. Resolved Songs uses a labeled Close button in its header
toolbar. Other dialogs retain their existing controls.

Zero duration now reports “Playback duration must be greater than zero.”
Fractional duration reports “Playback duration must be a whole number of
seconds.” Related messages use “whole number,” “digits after the decimal
point,” and plain instructions for values that exceed playback or scoring
limits. The live preview error asks the maintainer to lower the multiplier
or base points. Validation rules, ranges, precision, and technical limits
are unchanged.

Focused verification passed 106 Python tests, including exact duration
wording, fractional input, and rejection without saving either section.
Firefox passed at 1280×800 and 640×480, including footer Cancel, Escape,
dirty-edit protection, tab wrapping, and focus restoration. Ruff, Python
compilation, administrative JavaScript syntax, and Git whitespace checks
passed. The v39 screenshots are in
`/tmp/wst-playback-scoring-v39/screenshots/`.

The owner confirmed the removal of the upper-right X and verified the
plain-language messages for zero and fractional durations.
The acceptance server initially displayed the old zero-duration message.
Restarting it loaded the updated Python validation code and resolved the
discrepancy. Owner confirmation completes acceptance of Decisions 95–103.

## 66. Game History Administration

Game History Administration (Decisions 104–112) is complete and closed
with administrative assets **v41** and Alembic revision
`0012_scoring_snapshots`. Automated functional verification and owner
visual acceptance are complete. No outstanding defects remain.

### 66.1 Decisions 104–112

| Decision | Implemented behavior |
| --- | --- |
| 104 · Navigation | Game History opens Game Details. Its Round Details action opens the selected game's encountered deck entries. Round Information opens from their listing. Both listings support single selection, a dedicated action, and double-click. |
| 105 · Workspace | Date played is the local start time. Players is the archived participant count, and Rounds counts completed rounds. For started games, Winner(s) includes every participant tied for the highest final score. Unstarted games show an em dash for Winner(s) and Winning score. All six columns sort. The default is descending start time, with unstarted games at the end. Playlist and Player filters search archived names, including players who scored zero. |
| 106 · Game Details | Game Information, Final Standings, and Scoring Configuration display archived timestamps, playlist names, counts, completion reason, competition ranks, final scores, and game-level scoring. |
| 107 · Round Details | The table starts in original deck order. All six columns sort. Artist and Title support the shared Boolean search syntax. Player searches the accepted buzz participant, and Result filters the archived outcome. The summary counts completed rounds, skipped songs, and voided rounds separately. |
| 108 · Encountered entries | Completed, skipped, and voided entries share one table. Skip reasons appear when recorded. Skipped and voided entries use muted text and an em dash for points. Completed no-buzz and incorrect rounds show the archived zero. Unused positions are excluded. The Deck Position heading is left-aligned on two lines, the other headings are vertically centered, and the deck position values are right-aligned. |
| 109 · Round Information | Song metadata, playback settings, buzz details, final points, and skip or void reasons appear where applicable. Seconds, percent, and multipliers have explicit units. Dialogs use footer Close, Escape, and the existing modal focus handling. |
| 110 · Archive integrity | The administration routes use GET and expose no editing, deletion, expiry, or reset actions. |
| 111 · Refresh and availability | History loads on entry and on demand. Refresh keeps filters and sorting, clears selection, and returns the table to the top. Navigation within Administration keeps filter, sort, selection, and scroll state and loads any newly committed games. Rebuild leaves that state intact. History uses no polling and is available independently of gameplay and catalog maintenance. Empty history and a filtered list with no matches have distinct messages. |
| 112 · Acceptance | The focused tests use isolated databases and a real Firefox server. Reproducible owner fixtures and the five visual acceptance views are documented below. |

### 66.2 Archive retrieval and presentation

`GET /api/admin/game-history` reads the list in one SQLite snapshot using
three set-based queries. SQLite counts completed positions. The other
queries return archived playlist names and participant names and scores.
The listing response includes tied winner names, the winning score, and the
participant names used for filtering. It carries no round metadata. Game
Details requests `GET /api/admin/game-history/{game_id}` for the archived
game metadata, standings, scoring fields, and counts by deck disposition.
Round Details requests `GET /api/admin/game-history/{game_id}/rounds` for
the encountered positions in that game. Round Information uses the fields
already returned with those positions. Each endpoint reads the completed
game tables exclusively. The schema and archive-writing behavior remain as
of revision `0012_scoring_snapshots`.

Accepted buzz names join on game-local participant IDs. Standings retain
every archived member and the rank and score written at completion.
Historical awards use the final archived adjudication and points, including
corrections. Original deck size counts all archived positions, including
unused positions. Dates display in the browser's local time zone and sort by
the underlying UTC timestamp, including stored fractional seconds.
Equal keys use the archive UUID or original deck position as a stable
tie-breaker. The two listings sort and filter in the browser over their
loaded records and reuse the administrative table and dialog conventions.

A game that ended before Start Game displays **Not started** and
**No playlist recorded** in Game Details when those values are absent.
Older archives without a game scoring snapshot display **Unavailable**
for all five scoring fields. Optional song or round values that are
applicable but missing also display **Unavailable** in Round Information.
The archive has final round adjudications and awards. The interface presents
those values directly. Playback offset, duration, and plateau come from the
individual deck entry. Archived decimal values for round information are
displayed to up to three decimal places. The game-level maximum multiplier
retains the archived precision.

### 66.3 Automated verification

The complete Python suite passed **1,185 tests**. The final focused Python
run passed **4 tests** covering archive projections, a genuine game with
retained and reconnected members, corrected awards, older archives,
read-only route contracts, and cache-busting. It compared archive responses
before and after live playlist changes, catalog deletion, reconciliation,
rebuild, and settings edits, and read them during an active game and both
maintenance operations. All **121 JavaScript tests** across 17 files passed.
Ruff, Python compilation, administrative JavaScript syntax, Git whitespace,
and the Alembic head check passed. Development database and backup checksums
matched their starting values.

All nine existing Firefox runners passed with Firefox 155.0 and
Playwright 1.56.0. These cover Administration, Catalog Songs, Catalog
Problems, Catalog Mutations, Portable Playlists, Rebuild Catalog, Playback
and Scoring, production UI, and live lifecycle. The Administration runner
logged its previously observed Playwright `Target closed` warning and
exited successfully after its assertions, including the preview checks.

Firefox Game History exercised both listings, the three nested dialogs,
Boolean search, the archived outcome filters, sort and selection, local
timestamps, focus and Escape, sticky headings, refresh, and presentation
state through navigation and rebuild. It exercised a **605-game listing**
and a **1,200-entry game**, including filtering, sorting, and scrolling at
1280×800 and 640×480. The browser verified that opening a game fetches
Game Details and that round retrieval waits until Round Details opens.
In the final focused run, the 1,200-entry filter, clear, and sort took
0.21 s, 0.35 s, and 1.14 s respectively, including browser input and
two animation frames. The runner captured all five owner views.

An initial Firefox 142 run failed the existing Catalog Songs assertion that
search help expands at taller viewport heights. The same assertion failed
with Firefox 142 against an isolated copy of the starting commit
`18a0407`. The Catalog Songs runner passed on Firefox 155, the previously
verified project version. The Administration and Catalog Problems
navigation assertions were updated to require the new Game History link.
The Administration suite exposed an extra navigation row at the compact
viewport, reducing the space available for the playlist table. Compact
navigation spacing restored the table's independent scrolling. The
existing management scrolling assertions passed with the adjusted layout.

```bash
.venv/bin/python -m pytest -q
node --test --experimental-test-isolation=none tests/js/*.test.mjs
.venv/bin/ruff check .
git diff --check
.venv/bin/alembic heads
PYTHONPATH=. .venv/bin/python tests/browser/run_game_history_regressions.py \
  --screenshots /tmp/wst-game-history-v40/screenshots
```

The Firefox command uses the project's Python Playwright environment and
Firefox installation. The automated checks use disposable servers and
verified layout at the tested viewport sizes. Owner acceptance is a
visual review of the five views below.

### 66.4 Owner visual acceptance

The prepared fixture directory is `/tmp/wst-game-history-v40/owner.O92GVP`.
It contains `catalog.sqlite3` with five games, `empty.sqlite3`, and an empty
`music` directory. The solo, multiplayer, and lobby archives use the game
engine and standard history writer. The legacy fixture omits the scoring
snapshot. The 1,200-round Listening Marathon expands a genuine no-buzz
archive with unique round IDs, recordings, and playback timestamps.

From the repository root, launch the populated fixture on loopback:

```bash
fixture=/tmp/wst-game-history-v40/owner.O92GVP
WST_DATABASE_PATH="$fixture/catalog.sqlite3" WST_MUSIC_ROOT="$fixture/music" \
  WST_HOST=127.0.0.1 WST_PORT=8766 .venv/bin/python -m who_sings_that.web
```

Open **http://127.0.0.1:8766/admin#game-history-workspace** in desktop Firefox.

1. Review Game History, including the tied winners in **Friday Night Mix**
   and the unstarted game. Try the Playlist or Player filter.
2. Open **Friday Night Mix** and review the three Game Details sections.
   Open **Round Details…** and review the headings, wrapping, and the
   subdued skipped and voided entries.
3. Open deck position **1** for Round Information, then compare it with
   position **2** (too short) and position **9** (voided). Use the footer
   Close buttons or Escape to return through the dialogs.
4. Optionally open **Radio Mix 10** to review the missing scoring snapshot
   or **Listening Marathon** to review the stationary controls and headings
   while scrolling a long round listing.
5. Stop the server with Ctrl+C. Repeat the launch command with
   `WST_DATABASE_PATH="$fixture/empty.sqlite3"` and review the empty
   workspace at the same address.

Firefox screenshots:

- `/tmp/wst-game-history-v40/screenshots/01-game-history.png`
- `/tmp/wst-game-history-v40/screenshots/02-game-details.png`
- `/tmp/wst-game-history-v40/screenshots/03-round-details.png`
- `/tmp/wst-game-history-v40/screenshots/04-round-information.png`
- `/tmp/wst-game-history-v40/screenshots/05-empty-game-history.png`

To regenerate both databases, create a fresh fixture directory with
`mkdir -p /tmp/wst-game-history-v40` and
`fixture=$(mktemp -d /tmp/wst-game-history-v40/owner.XXXXXX)`, then run
`.venv/bin/python -m tools.prepare_game_history_acceptance "$fixture"`.
To clean up, stop the server, close the browser tab, and run the guarded
removal with `fixture` set to the directory you launched:

```bash
if [[ "${fixture:-}" =~ ^/tmp/wst-game-history-v40/owner\.[A-Za-z0-9]{6}$ ]] &&
   [[ -f "$fixture/.wst-game-history-fixture" ]]; then
  rm -r -- "$fixture"
fi
```

### 66.5 Final acceptance corrections in v41

Architect review and owner visual acceptance of v40 identified two
corrections. The Round Details heading now left-aligns **Deck** above
**Position**, with the standard sort indicator beside **Position**.
Numeric deck positions remain right-aligned.

Unstarted games now show an em dash for both **Winner(s)** and **Winning
score**. These unavailable values sort last in either direction. Game
Details continues to show the archived participants and final scores.
Started games tied at zero still display their tied winners and a winning
score of zero. The correction only changes the history summary projection.
It uses the archived start timestamp and requires no schema or recording
change.

All four focused Python tests passed. The focused Firefox 155.0 runner
passed with the corrected heading geometry and right-aligned deck values.
It verified that unstarted winner values sort last in both directions,
started zero-point ties keep both winners, and refreshing after a lobby
completion finds the new archive through the participant filter. Ruff,
Python compilation, administrative JavaScript syntax, and Git whitespace
checks passed. Alembic remains at `0012_scoring_snapshots`.

The original owner fixture and protected development databases matched
their original checksums. The two corrected views are available at
`/tmp/wst-game-history-v41/screenshots/01-game-history.png` and
`/tmp/wst-game-history-v41/screenshots/03-round-details.png`.
The owner confirmed that unstarted games show em dashes for **Winner(s)**
and **Winning score**. The owner also verified the left-aligned two-line
**Deck Position** heading, the sort indicator beside **Position**, the
right-aligned numeric values, and the vertical centering of the other
headings.

## 67. v0.3.0 release closeout

v0.3.0 was released on December 16, 2026, at commit
`634cc8dc9c29da834ab7b007ae887f78184542c8`. The annotated `v0.3.0` tag
was pushed and verified on origin. All planned functionality and owner
physical acceptance were completed. Package metadata and the OpenAPI
application version report 0.3.0. Administrative assets are v41 and the
Alembic head is
`0012_scoring_snapshots`.

Final release verification passed 1,185 Python tests, 121 JavaScript tests
across 17 files, and all 10 Firefox regression suites using Firefox 155.0
with Playwright 1.56.0. Ruff lint, Python compilation, JavaScript syntax, and Git whitespace
checks passed. The Ruff formatter flagged the same 65 files as the starting
commit. The known Playwright `Target closed` warning during Administration
preview teardown did not affect assertions. Disposable SQLite databases
verified both a fresh migration and an upgrade from `0008_playlist_inclusions`.

## 68. Approved v1.0.0 development roadmap

### Decision 113 — v1.0.0 scope

Complete Assignments A through H in order. The approved design and
acceptance decisions in the preceding sections continue to apply. Add
functionality only when demonstrably necessary for production readiness.
Existing Ruff formatting discrepancies do not independently justify a mass
reformat.

Every browser acceptance report must record the actual browser product and
version used for each run. For automated runs, also record the automation
tool version. Verify the launched browser version when using an executable
override.

#### A — Application-wide natural sorting audit

**Closed.** See the Assignment A closeout below.

Apply the Section 60.10 rules to administrative and player-facing lists.
Include Playlist editor Source and Destination songs, the Songmaster playlist
selector, and interactive sorting on all five main Playlists columns. Preserve
selection, missing-values-last behavior, and explicitly ranked or
chronological order.

#### B — GUI harmonization and terminology (revised by Decision 118)

**Closed.** See the Assignment B closeout below.

Begin with B1, a source inventory and recommendations for architect review.
Review production screens and dialogs for both roles, including shared
controls, and consider auxiliary interfaces such as Audio Test. Apply the
established gold convention to ordinary action buttons in subsequent
implementation, with consistent hover, pressed, disabled, and visible
keyboard-focus states adapted to each theme. Evaluate red styling for final
destructive confirmations individually, subject to owner approval.

Apply Section 61.12's song, file, and catalog record terminology to progress,
results, and other user-facing text. Review playlist and role terminology,
equivalent action labels, capitalization, punctuation, and ellipses.
Preserve internal technical terminology.

#### C — Final sound assets and acceptance

**Closed.** See the Assignment C integration and physical acceptance record below.

Complete the final sound asset replacement. Review the interface sounds and
playback behavior with the owner. Preserve the accepted notification and
winner-celebration behavior.

#### D — Final code and documentation audits

**Closed.** D1 through D4 are complete. See the Assignment D closeout
below. Assignment E is next.

Conduct the independent audits in Decision 114 and resolve approved findings.
Confirm invariants and operator instructions against the installed
application, resolve defects found during stabilization, and rerun full
verification on isolated fixtures before initializing production.

#### E — Alembic consolidation and standalone database initializer

The architect and owner approved one production baseline,
`0001_wst_production_baseline`, in `0001_production_baseline.py`. It replaces
the twelve active developmental revisions and preserves the accepted
`0012_scoring_snapshots` schema and initial configuration. The retired chain
remains available at Git commit `dc815455f83e1dbd5e05f82108fe0a872e2f3882`.
There is no conversion or restamping of pre-consolidation databases.

Install `wst-init-db DATABASE_PATH` as a standalone command. Require the
destination explicitly and refuse every existing filesystem entry, including
a dangling symlink. The parent directory must exist and grant write and search
permissions. Initialize a unique temporary SQLite file in that directory.
Commit schema, defaults, and the Alembic stamp in one physical transaction.
Check the resulting revision, schema, seeds, empty application tables where
applicable, SQLite integrity and foreign keys, and close all connections
before publication. Publish through an exclusive same-filesystem hard link.
The destination must be usable as a single SQLite file. Clean owned scratch
files on failure where possible and leave another invocation's files alone.
The CLI reports the path and status independently of web and music settings.

This approval supersedes the roadmap's earlier startup auto-creation policy.
Normal server startup requires an initialized, supported database. Check
compatibility without modifying unsupported databases or their sidecars, and
direct the operator to `wst-init-db` when the database is missing or
incompatible. Preserve upgrades from recognized production revisions.

Verify the production baseline against an independent database built at
the starting developmental head. Test failures during initialization,
process interruption, safe retry, and concurrent publication. These checks
address D2-01 and cover process failure. Filesystem power-loss behavior
requires separate verification. Production setup remains in Assignments F
through H.

#### F — Production configuration and systemd service

Track the production environment template and systemd unit in the repository.
The approved Steve deployment installs the built package into `/opt/wst/venv`
with a separate Python 3.14 runtime under `/opt/wst`. Its configuration is
`/etc/wst/wst.conf` and its internal-storage database is
`/var/lib/wst/wst.sqlite3`. The SSD is UUID `14FC-C1C5`, with music at
`/mnt/extreme-ssd/WST Music`. Run one `wst.service` process as the dedicated
`wst` account, with read-only music access through `wst-music` (GID 998)
and write access to the SQLite directory. Bind `0.0.0.0:8000` and advertise
`http://steve.local:8000/` on the existing LAN.

F1 delivered the permanent SSD mount and NAS synchronization. The architect
accepted F2a and closed F2b after physical acceptance and guarded cleanup
on Steve using a disposable database. Assignment F is closed. Assignment G retains
ownership of production database initialization and catalog population.
Preserve production configuration, database and music on updates. See the
[maintainer guide](docs/development.md#production-service-on-steve).

#### G — Production catalog initialization and legacy Android playlist conversion/import

Create a fresh production database with the standalone initializer, then
populate the catalog with Rebuild Catalog. Start with fresh installation
defaults and an empty history. Keep development data out of production.

Perform the one-time conversion of the owner's legacy Android playlist
directory to portable v1 JSON and import through WST against the rebuilt
catalog. Review unmatched or ambiguous songs and name conflicts with the
owner. A permanent converter is outside the agreed scope (Section 61.14).

#### H — Production acceptance and v1.0.0 release

Verify service startup, graceful shutdown and restart, LAN connectivity,
playback and preview, playlist import and gameplay, maintenance, scoring, and
archived history. Complete automated functional verification and owner review
of visual presentation and real-device use before approving and releasing
v1.0.0.

Investigate the disabled QR code button observed during A2b owner visual
acceptance as a deferred production-readiness item.

#### Deferred beyond v1.0.0

- Playlist merging (Section 61.17).
- Interactive membership legend filtering (Section 60).
- Administrative music-root configuration (Section 61.17). Production uses
  the launch configuration for the music root.
- Long-term statistics and charts (Section 49).
- Persistent player profiles (Section 49).
- Active-game crash/restart recovery (Section 49).
- Multiple concurrent games (Section 49).
- Internet-based remote gameplay (Section 49).
- Windows packaging (Section 49).

### Decision 114 — Model selection and independent code review

GPT-6.2-Sol remains the primary implementation and functional acceptance
model. GPT-6.3-Astra is reserved for independent code audits, subject to
available work units. Run independent audits in NEW sessions with HIGH
reasoning. Auditors report findings without modifying application code.
The owner and project architect evaluate findings before authorizing
remediation. Sol implements approved corrections. Astra independently
verifies significant corrections where warranted.

The planned independent audit areas are:

- Gameplay engine.
- Persistence and catalog administration.
- Web application.
- Architecture and maintainability.

Consider a subsequent focused audit of production database initialization
and deployment machinery after Assignments E and F.

### Decision 115 — Playlist Membership legend ordering

Naturally sort child playlist names and assign child colors in that order.
Keep the gray direct-membership indicator first and synchronize all row
indicators with the legend. Color assignments need not persist.

### Decision 116 — Voluntary Songmaster transfer ordering

Naturally sort eligible recipients by player display name, with exact public
participant ID as the final tie-breaker. Preserve the selected recipient
while eligible. Voluntary transfer is a social decision. This decision
supersedes any earlier join-order rationale for listing voluntary recipients.
Automatic Songmaster recovery, failover, standings, membership ordering,
and transfer eligibility retain their existing rules.

### Decision 117 — Round Details sorting

For alternate column sorts, use original deck position ascending as the
tie-breaker. This preserves historical order within ties. Empty archived
Artist and Title values are missing and sort last in either direction.

Decisions 115 and 116 are implemented, owner-accepted, and closed with
Increment A2b. Decision 117 was implemented in Increment A2c, accepted
by the architect on the basis of automated verification, and is closed.

### Decision 118 — Revised GUI harmonization scope

The owner preserves the established player-facing message system, including
appearance, placement, timing, severity handling, and context-dependent
automatic dismissal. The approved Administration message conventions also
continue unchanged. Message wording remains eligible for terminology review.
This decision supersedes the earlier message harmonization direction in
Decision 113 and the historical deferral preceding Section 61.

Assignment B covers ordinary action-button presentation and interaction
states, individual review of destructive confirmations, and user-facing
terminology. Preserve specialized gameplay controls, including the buzzer
and answer and scoring controls. Preserve existing game layouts, responsive
behavior, navigation, functionality, mechanics, the royal blue and gold
dark gameplay theme, and the light Administration theme.

### Decision 119 — Ordinary production action buttons

Apply the production filled-gold treatment to the entry Scoring Guide,
the End Game opener, Restore Factory Defaults, Play Again and Cancel
in the player speaker check, and Go Back and Cancel in confirmations.
Use the existing production gold palette, hover and pressed fills,
muted dark-theme disabled treatment, and visible keyboard focus.
Preserve dimensions, spacing, responsive behavior, and touch targets.
Preserve Administration styling and specialized gameplay and contextual
controls, including the buzzer, reveal, scoring, the scoreboard information
icon, radio buttons, and preference checkboxes.

### Decision 120 — Confirmation action presentation

Use red solely for the enabled final production Discard Game action.
Adapt the accepted Administration destructive palette to the dark sheet.
The owner approved red in principle, pending visual acceptance on the
actual interface. Use gold for the Discard Game opener, both End Game and
Disconnect buttons, Transfer Songmaster and Save Settings, and Cancel and
Go Back. Select the final button's style independently of the sheet's
behavior flags, and reset it when reusing the sheet. Preserve wording,
placement, initial focus, keyboard navigation, focus restoration, backdrop
policy, Escape behavior, and confirmation execution.

### Decision 121 — Developer Audio Test

The Audio Test developer harness retains its existing styling, behavior,
and command flows. Decision 119 includes the player-facing speaker check
opened from Controls.

### Decision 122 — Terminology and action labels

The owner approved the concrete terminology corrections and optional
label refinements in the B1 report for B3. Use **Files examined** for
the maintenance result that counts physical file inspections. Use song
terminology for catalog entries and song outcomes. Label the draft-only
action **Load Factory Defaults**. Use the single ellipsis character on
the approved workflow openers and plain final execution labels. Use
**Refresh Table** in the main Playlists and Game History workspaces and
keep **Refresh Source** for the editor. Preserve technical diagnostic
vocabulary in stored Catalog Problems diagnostics, protocol operations,
and the Audio Test event log. B2 retains existing user-facing wording.

### Assignment A, Increment A2a

Administrative asset version 42 applies the shared case- and
accent-insensitive natural comparison to Source Songs, Source Playlists
song rows, and Destination Direct Songs. All three retain their existing
columns, numeric Length order, ascending secondary song keys, and exact
track ID ties. Catalog Songs and Resolved Songs use the same song ordering
as before.

The main Playlists table defaults to Playlist ascending. Its five sortable
headings use native buttons with visible keyboard focus and a single
active direction indicator. Description uses natural text order. The
three count columns use numeric order and right-aligned values. Missing
descriptions and unavailable resolved counts sort last. Ties use ascending
natural playlist name where applicable, followed by exact playlist ID.
Shift-range selection follows displayed order. The active sort survives
refresh, editor return, save, and portable import. Import still clears
selection and resets the table scroll position.

Verification used temporary SQLite fixtures and isolated music roots.
All 119 focused Python tests passed, including the v42 asset graph check.
The 123 JavaScript tests passed, including numeric runs with leading zeroes,
Unicode equivalence, missing values, numeric zero, and exact wide IDs.
The focused Firefox sorting runner passed for the main table, all three
editor song grids, Catalog Songs, and Resolved Songs. The portable Firefox
suite passed, including sort retention and selection and scroll reset
after import. The existing Source Songs, Destination Direct Songs, Source
Playlists, and Resolved Songs Firefox scenarios also passed when run
directly. Playwright logged a `Target closed` warning during teardown.
Both broad Firefox suites reproduced pre-existing layout assertion failures
on baseline `95cb5d4` and on A2a, in the Administration Source search help
and Catalog search help checks. The full Python invocation terminated before
completion. Its asset-version failure was corrected and retested in the
focused run. Ruff, administrative JavaScript syntax checks, and
`git diff --check` passed.

Owner visual acceptance uses the isolated fixture at
`/tmp/wst-a2a-visual.tOivcu`. It includes long descriptions, zero counts,
and two deliberately corrupt playlists with unavailable resolved counts.
Review `01-description-ascending.png` and
`02-resolved-songs-descending.png` in that directory. Start the server
with the fixture's `catalog.sqlite3` and `music` paths explicitly set,
open `/admin`, and try both directions on all five headings. Check triangle
placement, keyboard focus, description wrapping, numeric alignment, and
Shift-selection in a reordered list.

#### A2a owner acceptance and verification follow-up

The owner completed visual acceptance in Firefox 161 and approved the main
Playlists appearance, sortable headings, direction indicators, description
wrapping, numeric alignment, and natural ordering.

The main Playlists table always displays the fixed message **ERROR:
Integrity error** for an affected row. The listing response carries a
status and a null resolved count. The row also shows **Unavailable** in
Unique resolved songs. Stored inclusion cycles, missing included playlists,
and unresolved stored track membership can produce that status. The list
renderer receives only the status and uses the same short message for
each case.

The original automated A2a browser verification used Playwright 1.56.0
with its default Firefox 142.0.1 executable. The invocation records show
no executable override, and replaying that launch reported both versions.
The Administration and Catalog search-help layout failures reproduced on
unchanged baseline `95cb5d4` under the same Firefox/Playwright versions
and suite viewport settings.

The prior Codex transcript records an initial batched Python request
without a launch result. A subsequent standalone full-suite command did
launch, reached 91% progress, and returned exit status 143. The available
records do not identify the command associated with the truncated
review-timeout notice or establish the cause of the later termination.
The missing batch result is consistent with the notice.

Follow-up verification completed with isolated fixtures. The full Python
suite passed all 1,185 tests in 242.99 seconds. The administrative v42
asset graph assertion also passed in a standalone run. The complete
Administration and Catalog suites both exited successfully on Firefox
155.0 with Playwright 1.56.0, using the browser build from v0.3.0 release
verification. Both runs used their existing layout assertions. The
Administration run emitted the known Playwright `Target closed`
teardown warning and passed its assertions. `git diff --check` passed.

### Assignment A, Increment A2b

Administrative assets are v43, production assets are v27, and the Audio
Test entry point is v1. The affected views share a case- and accent-insensitive
natural comparator. Equivalent numeric runs, such as 2 and 02, use exact ID
order. The playlist selectors order available and unavailable entries
within their existing groups. Songmaster Controls still fetches a fresh
listing on reopen and keeps a selected playlist checked when search hides it.
The transfer chooser sorts connected recipients by displayed name and retains
the exact selection while eligible. The existing transfer and automatic
recovery rules continue to govern authority.

Source playlist folders precede song rows. Source folders and Destination
Included Playlists use natural name order, with unavailable names last.
Directory selectors preserve both special options and keep each exact
directory's descendants together. The playlist-deletion and catalog-mutation
impact tables and saved-state inspection lists order their displayed
playlists naturally. Delete Songs and saved composition inspection use the
shared song ordering. The legend keeps the gray direct-membership entry
first, assigns the child palette in natural name order, and shares that
palette with the rows for the current composition. Filtering and sorting
songs preserve the palette. The browser computes it again when viewing a
changed composition.

A2c retains relocation and conflict candidate refinements and Decision 117.

#### Verification

The full suite passed 1,185 Python tests in 233.36 seconds. The focused
asset, engine, and Songmaster recovery rerun passed 114 tests. All 127
JavaScript tests passed across 18 files. Coverage includes 2, 02, and 10,
composed and decomposed accents, case equivalence, exact identity ties,
folder grouping, and special directory entries.

All completed browser runs used Firefox 155.0 and Playwright 1.56.0.
The focused A2b run verified identity retention through filtering and
eligibility changes, rediscovery on reopen, Audio Test group ordering,
editor browsing, and color synchronization after sorting, filtering, and
a composition edit. The A2a sorting, Administration, Catalog Songs,
Catalog Mutations, Portable Playlists, Production UI, and live lifecycle
suites passed. The Production UI regression now checks sorted discovery
and finds the updated count by selected playlist identity. The lifecycle
run covered gameplay, voluntary transfer, automatic Songmaster recovery,
and reconnect behavior. Administration reported the known Playwright
`Target closed` warning during teardown and completed its assertions.
Ruff, Python compilation, JavaScript syntax, and Git whitespace checks
passed. The development database and both backup checksums matched their
starting values.

#### Owner presentation acceptance

Use the isolated fixture at `/tmp/wst-a2b.3Q4AwS`. It contains four synthetic
MP3 files and two intentionally unavailable playlists. Start the server
from the repository root:

```bash
fixture=/tmp/wst-a2b.3Q4AwS
WST_DATABASE_PATH="$fixture/catalog.sqlite3" WST_MUSIC_ROOT="$fixture/music" \
  WST_HOST=127.0.0.1 WST_PORT=8766 .venv/bin/python -m who_sings_that.web
```

- At **http://127.0.0.1:8766/** create a lobby and open **Controls**.
  Review the playlist labels, counts, selected-row highlight, and warning.
- Join the lobby from separate browser profiles as **Cafe Player 2** and
  **Café Player 10**. Open **New Songmaster** in the host's **Game
  Administration** section. Review readability and keyboard navigation.
  The screenshot shows the native chooser with a recipient selected.
- At **http://127.0.0.1:8766/admin** edit **Rehearsal Mix**. Switch Source
  to **Playlists** and open **Rehearsal Mix** there. Review the breadcrumb,
  folder and song grouping, and the adjacent **Included playlists** list.
  Open **View Resolved Songs** to compare the legend with the row dots.
- Concentrate on presentation and ergonomics. The automated checks cover
  ordering, filtering, selection, eligibility, and color synchronization.

The screenshots are in `/tmp/wst-a2b.3Q4AwS/screenshots/`:

- `01-songmaster-playlists.png`
- `02-transfer-songmaster.png`
- `03-playlist-editor-browsing.png`
- `04-membership-legend.png`

To regenerate the fixture and browser captures:

```bash
fixture=$(mktemp -d /tmp/wst-a2b.XXXXXX)
.venv/bin/python tests/browser/run_presentation_sort_regressions.py "$fixture" --seed
python3 tests/browser/run_presentation_sort_regressions.py "$fixture" \
  --firefox "$HOME/.cache/ms-playwright/firefox-1543/firefox/firefox"
```

The seed uses FFmpeg. The browser command uses a Python environment with
Playwright and a compatible Firefox 155 or newer executable. It writes
screenshots next to the seed and runs the application against a temporary
copy of the fixture.

After review, stop the server with Ctrl+C. With `fixture` set to the launched
directory, remove the disposable fixture and its screenshots:

```bash
if [[ "${fixture:-}" =~ ^/tmp/wst-a2b\.[A-Za-z0-9]{6}$ ]] &&
   [[ -f "$fixture/.wst-a2b-fixture" ]]; then
  rm -r -- "$fixture"
fi
```

#### A2b owner acceptance and closeout

The owner accepted the natural ordering of the Songmaster Controls
playlist selector, Transfer Songmaster chooser, main Playlists table, and
membership legend with synchronized row indicators. The owner completed
visual acceptance of administrative assets v44 in Firefox 161 at normal
half-screen browser width and fullscreen. The Playlist column fits the
fixed integrity error message without unnecessary trailing space and
maintains its compact width as the browser expands.

Assignment A2b and Decisions 115–116 are complete and closed. No A2b
defects remain. The disabled QR code button remains a deferred
production-readiness investigation. A2c retains the relocation candidate
comparator corrections, conflict candidate ordering refinements, and
Round Details changes in Decision 117.

The table inherited automatic column sizing and a 9rem numeric width hint
from the original administrative listing in `34ff964`. A2a introduced
sortable heading buttons. A2b carried forward the existing table CSS.
Running the v42 frontend at `8442e29` on a disposable copy of the owner
fixture at 1,200 px reproduced the imbalance. Playlist measured 410 px
and Description 195 px, or 36% and 17% of the table. The v44 comparison
measured 238 px and 379 px.

In v44 the Playlist column follows the actual name or rendered integrity
message, whichever is wider. Long names wrap at a 16rem content limit.
Description takes the remaining width and wraps long text and unbroken
words. The right-aligned count columns fit their headings and values.
The cell renders only the existing fixed **ERROR: Integrity error**
message for an affected row. Its width comes from the rendered message.
The sortable controls, sort state, and selection behavior were preserved.

Focused verification used Firefox 155.0 and Playwright 1.56.0. The listing
runner passed at 1,200 and 1,920 px with short and long names, short and
long descriptions, and healthy and integrity-error rows. It verified
wrapping, right alignment, and that resizing gave the extra 720 px to
Description. The existing all-column sorting, keyboard, Shift-selection,
refresh, and editor-return checks passed. The portable playlist browser
suite and 56 focused Python tests passed. All 127 JavaScript tests passed.
Ruff and Git whitespace checks passed. The owner fixture database,
development database, and both backup checksums matched their originals.

The v42 and v44 comparison on a copy of the owner fixture is in
`/tmp/wst-v44.bkBQcG/v42-before-1200.png` and
`/tmp/wst-v44.bkBQcG/v44-after-1200.png`. The remaining captures use
a separate synthetic catalog. Review the column balance and the longest
row at both desktop widths:

- `/tmp/wst-v44.bkBQcG/v44-1200-short-healthy.png`
- `/tmp/wst-v44.bkBQcG/v44-1200-short-integrity.png`
- `/tmp/wst-v44.bkBQcG/v44-1200-long-healthy.png`
- `/tmp/wst-v44.bkBQcG/v44-1200-long-integrity.png`
- `/tmp/wst-v44.bkBQcG/v44-1920-short-healthy.png`
- `/tmp/wst-v44.bkBQcG/v44-1920-short-integrity.png`
- `/tmp/wst-v44.bkBQcG/v44-1920-long-healthy.png`
- `/tmp/wst-v44.bkBQcG/v44-1920-long-integrity.png`


### Assignment A, Increment A2c

Catalog Problems and Resolve Relocation share a natural path comparator.
It treats case, accent, Unicode normalization, and equivalent digit runs
as equal for presentation, then compares exact paths. Identical paths
compare equal. The assisted chooser continues to preview and submit the
selected exact path.

Fingerprint conflict records sort by original Artist, Title, and path,
with missing values last and an exact track ID as the final tie-breaker.
Details and assisted resolution use the same order for their problem-local
numbers. Claims retain their causal sequence, and references still point to
the corresponding records in claimants, rejected updates, and catalog
owners. File rows retain natural path ordering with exact path ties broken
deterministically.

Round Details implements Decision 117. The initial order is ascending
original deck position. Alternate sorts keep equal primary values in
ascending deck order in both directions. Empty archived Artist and Title
values sort last in both directions. Sorting preserves the selected round,
the archived values displayed in Round Information, and the existing
round identities.

Administrative assets are v45. Production assets are v27, the Audio Test
entry point is v1, and Alembic head is `0012_scoring_snapshots`.
The architect accepted A2c and Decision 117 based on the automated
verification below.

#### A2c verification

Focused coverage exercises identical paths, case and accent variants,
composed and decomposed Unicode, equivalent digit runs, comparator
reflexivity, antisymmetry and transitivity, and exact path and track ID
ties. Firefox coverage verifies both directions of Round Details sorting,
ascending deck position on ties, selection retention, and preserved
archived information. The catalog regressions also verify the submitted
relocation path, the retained conflict track ID, and the claim and owner
references after reordering.

The test runs use isolated databases and synthetic media. SHA-256 checks
verified the development database and both retained backups. The changes
are limited to ordering, so automated verification serves as owner
acceptance for A2c.

The complete suites passed 1,185 Python tests in 231.73 seconds and 129
JavaScript tests. The focused suites passed 69 Python tests and six
JavaScript tests. Catalog Problems, Catalog Mutations, Game History, and
Administration passed in Firefox 155.0 with Playwright 1.56.0.
Administration emitted the known `Target closed` teardown warning and
exited successfully. Ruff lint, JavaScript syntax checks, and
`git diff --check` passed. The optional Ruff format check still flags
pre-existing formatting in the Game History runner and the administrative
asset test, confirmed against the starting revision.


### Assignment A closeout

Assignment A is complete and closed. The accepted increments account for
the approved sorting scope:

- **A2a** applied the shared song ordering to the Playlist editor song
  grids and made all five main Playlists columns sortable. Catalog Songs
  and Resolved Songs already followed the song ordering standard.
- **A2b** applied presentation ordering to the Songmaster Controls and
  Audio Test playlist selectors, the voluntary transfer chooser, playlist
  and directory browsing, membership legends, and the audited confirmation
  and inspection lists. Decisions 115 and 116 are closed.
- **A2c** completed relocation and fingerprint conflict candidate ordering
  and implemented Decision 117 for Round Details. Architect acceptance
  closes Decision 117.

The approved exceptions remain in force. Explicit ranks and chronological
displays retain their primary order. Fingerprint claims retain their causal
sequence. Round Details opens in original deck order and uses ascending deck
position on ties for alternate sorts. Playlist availability groups, folder
and song grouping, directory hierarchy and special entries, and the leading
direct-membership legend entry retain their documented precedence.

Database identity normalization, fingerprint generation, reconciliation
discovery order, portable playlist serialization, deck construction,
gameplay, scoring, standings, and automatic Songmaster recovery remain
outside the presentation sorting changes.

The QR code investigation remains deferred.

### Assignment B, Increment B1

The architect and owner accepted the
[B1 inventory and recommendations](docs/assignment-b1-gui-inventory.md).
Decisions 119–122 record the approved implementation scope.

### Assignment B, Increment B2

Production assets v28 apply Decisions 119 and 120. The final Discard Game
button uses the Administration red fills with a lighter border for the
dark sheet, the production disabled treatment, and the production gold
focus outline. The shared sheet applies the red style independently of
its behavior flags and resets the style each time it opens. Decision 121
keeps the developer Audio Test outside visual harmonization. Decision 122
is reserved for B3. Decision 118 continues to govern game messages.

The architect and owner accepted B2 and closed it after reviewing mobile
screenshots of Discard Game, Disconnect, End Game, Playback Settings, and
the player speaker check. The red final Discard Game treatment is approved.
Multi-line labels are acceptable at narrow widths where they wrap cleanly
between words. No refinements were requested.

#### B2 automated verification

The complete Python suite passed 1,185 tests in 214.60 seconds. The
complete JavaScript suite passed 129 tests with Node.js 22.23.3. The
focused production and Administration asset-serving and lifecycle suite
passed 81 tests. The production asset-serving test verified v28 throughout
the production module graph. Production UI browser regressions passed at
360×640 and 1280×800, including keyboard and touch activation, shared
confirmation reuse, speaker check, buzzer, reveal and scoring. The live
lifecycle and browser-identity regressions passed using an isolated
FastAPI server and generated media. Both browser runners used Firefox
155.0 with Playwright 1.56.0, verified from the launched browser.

The JavaScript tests verified the existing ten-second notice timer and
persistent error behavior. Message rendering and timing code and styles
were preserved. SHA-256 checks verified the development database, both
retained backups, and the B1 inventory report. Ruff and diff whitespace
checks passed.

The visual fixture checks passed at 360×640 and 1280×800 in Firefox 155.0
with Playwright 1.56.0. They covered both roles, sampled the normal, hover,
pressed, disabled and keyboard-focus states, and verified the return to
gold when the shared confirmation sheet followed Discard Game. Tests
temporarily set the DOM disabled state to sample controls that do not
normally disable during play. Pending disablement and duplicate prevention
were checked in the production UI regressions. The 16 screenshots are
in `/tmp/wst-b2/screenshots`, with viewport width in each filename.

#### B2 owner visual review

The prepared fixture at `/tmp/wst-b2/owner` contains a disposable catalog
and two synthesized MP3s. From the repository root, serve it on loopback:

```bash
fixture=/tmp/wst-b2/owner
WST_DATABASE_PATH="$fixture/catalog.sqlite3" WST_MUSIC_ROOT="$fixture/music" \
  WST_HOST=127.0.0.1 WST_PORT=8768 .venv/bin/python -m who_sings_that.web
```

Open **http://127.0.0.1:8768/** in Firefox 155 or newer using two separate
browser profiles or normal and private windows. Review the gold buttons
and focus outlines, the red destructive action, and text and button
spacing at desktop size and a 360×640 mobile viewport.

1. Connect in the first window and open **Scoring Guide** from the game
   entry screen. Close it, enter **Avery**, and create a game.
2. Connect in the second window as **Jordan** and join Avery's game.
   Open **Controls** and select **Play Music on This Device** to see
   **Play Again** and **Cancel** in the speaker-check dialog. Cancel.
3. As Avery, open **Controls** and **Playback Settings** to review
   **Restore Factory Defaults** and the form actions. Close the form.
4. In Avery's Controls, open **Discard Game**. Review the red final
   button and gold **Cancel**, then cancel. Open **Disconnect…** from
   either player's Controls to review the all-gold confirmation and cancel.
5. Return to Avery's lobby and open **End Game** to review its all-gold
   confirmation. Cancel, then stop the loopback server when finished.

Functional acceptance is delegated to the automated verification.

### Assignment B, Increment B3

Decision 122 is implemented in production assets v29, Administration
assets v46, and Audio Test entry point v2. The approved wording changes
leave B2 styling, confirmation behavior, and game messages under their
existing decisions. The maintenance summary continues to render the
original physical-inspection count and song outcomes. Catalog Problems
continues to display stored technical diagnostics verbatim.

| Location | Before | After |
|---|---|---|
| Production Playback Settings and Administration help | Restore Factory Defaults | Load Factory Defaults |
| Production workflow openers | End Game, Discard Game, Transfer Songmaster | End Game…, Discard Game…, Transfer Songmaster… |
| Production scoreboard information icon | How Scoring Works | Scoring Guide (accessible name) |
| Catalog Songs workflow openers | Replace in Playlists, Delete Songs | Replace in Playlists…, Delete Songs… |
| Main Playlists and Game History | Refresh | Refresh Table |
| Playlist editor recovery | Retry loading, Check saved state…, Retry count | Retry Loading, Check Saved State…, Retry Count |
| Maintenance discovery | Enumerating recordings…, Inspecting recordings…, Recordings discovered | Enumerating files…, Inspecting files…, Files discovered |
| Reconciliation results | Recordings examined, Unchanged/Updated/Relocated/New recordings, Total catalog recordings | Files examined, Unchanged/Updated/Relocated/New songs, Total catalog songs |
| Maintenance problem counts | Missing recording, Duplicate recording | Missing file, Duplicate song |
| Catalog Songs help | Recordings marked missing, inaccessible, or invalid | Songs with missing, inaccessible, or invalid files |
| Song Details | This recording is in no playlists. / The requested catalog track no longer exists. | This song is in no playlists. / The requested catalog record no longer exists. |
| Audio Test playlist counts | 1 tracks, N tracks | 1 song, N songs |
| Audio Test actions | Connect, Play Next / Finish, Acknowledge Prepare Failure, Buzz, Reveal | Connect to Game, Play Song, Skip This Song, Buzz In!, Reveal Answer |
| Audio Test local audio | Enable audio on this device, Disable local audio | Enable Local Audio, Disable Local Audio |

Final execution labels retain their wording and omit the workflow
ellipsis. The editor retains **Refresh Source**, and Audio Test still
switches to **Finish Game** when the authoritative state allows it.

#### B3 verification

The complete Python suite passed 1,185 tests in 297.44 seconds. The focused
asset-serving, administrative API, and WebSocket suite passed 105 tests.
The complete JavaScript suite passed 129 tests with Node.js 22.23.3,
including Audio Test's singular and plural labels and maintenance progress
wording. Asset-serving checks verified the production and Administration
module graphs and the Audio Test entry point.

Firefox 155.0 with Playwright 1.56.0 passed production UI, live lifecycle,
Administration, playlist sorting, presentation sorting, playback and
scoring, Game History, Catalog Songs, Catalog Problems, mutations, and
rebuild checks. Administration emitted the known Playwright
`Target closed` teardown warning and exited successfully. The browser
tests compared maintenance labels and counts with the result data and
checked the accessible Scoring Guide name and the opener and execution
labels. The owner captures used the same browser and tool versions, at
360×640 and 1280×800 for production. Existing responsive wrapping
accommodates the longer labels, including a second Catalog toolbar row
at 1600 pixels when all actions are visible. B3 required no styling
adjustments.

Verification used isolated databases and synthetic media. SHA-256 checks
verified the development database, both retained backups, and the B1
inventory. Ruff and diff whitespace checks passed.

#### B3 owner wording review

The architect and owner accepted B3 after reviewing screenshots of
mobile Playback Settings, mobile Songmaster actions, desktop Catalog Songs
controls, and Reconciliation Results. They accepted the terminology,
action labels, ellipses, wrapping, and presentation. No outstanding
defects or refinement requests remain.
The screenshots at `/tmp/wst-b3/screenshots` show production at 360×640
and 1280×800 and representative desktop Administration and Audio Test
views. Automated verification covers functional acceptance.

For a live wording review, start the prepared synthetic fixture from the
repository root:

```bash
fixture=/tmp/wst-b3/owner
WST_DATABASE_PATH="$fixture/catalog.sqlite3" WST_MUSIC_ROOT="$fixture/music" \
  WST_HOST=127.0.0.1 WST_PORT=8769 .venv/bin/python -m who_sings_that.web
```

- Open **http://127.0.0.1:8769/** in Firefox. Create a lobby with one
  browser profile and join from another to expose the transfer action.
  Review the lobby **End Game…** and Controls **Transfer Songmaster…**,
  **Discard Game…**, and **Load Factory Defaults** labels at desktop
  and 360×640, including wrapping. Open a confirmation and cancel
  after comparing its execution label to the opener.
- Open **http://127.0.0.1:8769/admin**. Review **Refresh Table** in
  Playlists and Game History. In Catalog Songs review the mutation
  openers and search help, then use **Reconcile Catalog** in this fixture
  to review the progress and results wording. The saved result screenshot
  shows the reconciliation result before any reruns from the owner fixture.
- Open **http://127.0.0.1:8769/audio-test**. Review the playlist counts
  and renamed controls. The labels are visible without connecting.
  The **Leaf** and **Pair** playlists illustrate the singular and plural.

Stop the fixture servers with Ctrl+C in their launch terminals before
cleanup. After acceptance, the following guarded command offers to
remove only the disposable B2 and B3 acceptance directories. Check the
printed paths and answer the removal prompts individually. These
directories also contain the screenshots and logs.

```bash
for review_dir in /tmp/wst-b2 /tmp/wst-b3; do
  resolved=$(realpath -e -- "$review_dir") || continue
  [ "$resolved" = "$review_dir" ] &&
    [ -f "$review_dir/owner/catalog.sqlite3" ] &&
    [ -d "$review_dir/owner/music" ] &&
    [ -d "$review_dir/screenshots" ] || continue
  printf '%s\n' "$review_dir"
  rm -rI -- "$review_dir"
done
```

### Assignment B closeout

Assignment B and Decisions 118–122 are complete, accepted, and closed.
Their approved requirements continue to apply.

- **B1** delivered the inventory and recommendations accepted by the
  architect and owner. The [B1 report](docs/assignment-b1-gui-inventory.md)
  remains the historical record of the review.
- **B2** delivered production button harmonization. Architect and owner
  visual acceptance approved the red final Discard Game button and clean
  word wrapping on narrow viewports. Decision 118 preserves both message
  systems, and Decision 121 preserves the developer harness presentation.
- **B3** implemented Decision 122. The architect and owner accepted
  the final wording and presentation. The automated results and visual
  acceptance records for B2 and B3 are recorded above.

The final accepted baseline is application v0.3.0, Administration assets
v46, production assets v29, Audio Test entry point v2, and Alembic head
`0012_scoring_snapshots`. The accepted complete suites passed 1,185
Python and 129 JavaScript tests. Documentation closeout reused those
results.

The deferred QR code investigation and other roadmap deferrals remain in
effect.

### Assignment C — Permanent production sound assets

#### C1 inventory acceptance

The accepted C1 inventory identified the temporary routine notifications
described in Sections 55.3 and 57: Connected, Game Created, and Welcome.
The production speaker check also used a temporary diagnostic WAV.
The winner celebration and the developer Audio Test tone were inventoried
as separate sounds with separate behavior. This record uses the supplied C1
summary, the historical sound inventory in Sections 55.3 and 57, and the
production mappings at the integration baseline.

| Sound | Existing production flow | Approved disposition |
|---|---|---|
| Connected | Explicit successful connection | Replace the temporary cue with Soft Bell D6 |
| Game Created | Explicit successful game creation | Replace the temporary cue with Soft Bell A5 → D6 |
| Welcome | Explicit successful join or change player | Replace the temporary cue with Soft Bell F♯5 → A5 → D6 |
| Speaker check | Dedicated full-length local media in Player Controls | Replace the four-beep check with the owner's spoken phrase |
| Winner celebration | Winner's local celebration subject to existing replay guards | Use the intentional owner replacement in `c0c7c7a` |
| Developer Audio Test tone | Synthesized output check within the developer harness | Retain the existing tone |

#### Decision 123 — Permanent routine notifications

Connected, Game Created, and Welcome use the original procedurally synthesized
Soft Bell timbre. The architect and owner approved auditioning original
synthesized families. The owner selected Soft Bell and accepted the final
D-major cues listed above, with durations of 0.300, 0.500, and 0.700 seconds.
Connected is 3.5 dB below the other cues in K-weighted cue energy. The filenames,
successful-action triggers, Interface Sounds preference, unlock and failure paths
remain as established. Rejected actions and passive reconnects are silent.

#### Decision 124 — Spoken production speaker check

Charlie Hubbard recorded his own voice saying “Can you hear me now?” and
processed the original recording in Audacity. Charlie, the project owner,
authorizes distribution of this recording with WST. He auditioned it on
Steve and accepted its existing level. The voice recording and three Soft Bell cues use no third-party
recordings or external instrument samples.

Production uses the recording as `audio-ready.wav`, with **Did you hear the
voice?** and **Confirm only if you heard the entire phrase.** The existing
**I Heard It**, **Play Again**, and **Cancel** actions remain. Playback evidence
and explicit confirmation are still required. Confirmation allows the phrase
to finish and enables music through the established workflow. The speaker
check operates independently of Interface Sounds, mystery music, and
Administration Preview.

#### Decision 125 — Asset revisions and winner celebration

Sound asset revision 2 serves the established WAV mappings. Production UI
asset revision 30 applies to the entry page and its module graph.
Administration remains at v46, and the developer Audio Test entry point
remains at v2 with its existing synthesized tone. Winner-only celebration
and replay guards remain as established. Charlie Hubbard intentionally
replaced `winner-cheer.wav` in `c0c7c7a` to use a louder, somewhat longer
celebration. Integration preserved that replacement byte for byte.

The owner confirmed that the replacement derives from the original
WST-generated synthetic crowd cheer described in Section 59. He normalized
and time-stretched that clip without introducing any third-party audio,
recordings, samples, or external assets. The derivative retains the
original project's authorization for redistribution with WST.

#### C2 sound-design acceptance and reproduction

The owner auditioned the Soft Bell, Glass Chime, and Digital Marimba
prototypes and accepted the final three Soft Bell alternates. The speaker
recording's level was accepted separately on Steve. The rejected prototype
families and audition sequences stay outside the application.

[`tools/synthesize_soft_bell_notifications.py`](tools/synthesize_soft_bell_notifications.py)
renders the three final notification WAVs. It adds five sine partials with
frequency ratios 1, 2.01, 2.76, 3.98, and 5.42, relative amplitudes 1, 0.24,
0.13, 0.065, and 0.027, and exponential decay constants of 99, 71, 52, 46,
and 27 ms. It uses an 11 ms smooth attack, a 70 ms release taper, and
no reverb. Note starts are 0 ms for Connected, 0 and 178 ms for Game Created,
and 0, 158, and 328 ms for Welcome. A common 400 ms energy reference with
K-weighting sets the cue levels at −29.0, −25.5, and −25.5 dB respectively.

From the repository root, use Python 3.10+ and NumPy in an environment
outside the application's runtime dependencies. Python 3.10.12 and
NumPy 1.26.4 reproduced the committed WAVs byte for byte.

```bash
wst_soft_bell_output=$(mktemp -d /tmp/wst-soft-bell.XXXXXXXX)
python3 tools/synthesize_soft_bell_notifications.py "$wst_soft_bell_output"
for cue in connected game-created welcome; do
  cmp "$wst_soft_bell_output/$cue.wav" "src/who_sings_that/web/static/sounds/$cue.wav" || break
done
```

#### C3 integration and asset measurements

This integration started on clean local `master` at `c0c7c7a`, one commit
ahead of local `origin/master` at `ba61f3a`, with Assignments A and B accepted.
All five WAVs retain their integration-baseline bytes. The diagnostic
waveform tests now verify the approved formats, sample counts, headroom,
and quiet boundaries. Notification and speaker-check behavior continue
through their existing production paths.

All measurements below are for mono, 16-bit, uncompressed PCM WAVs.
Clipping counts samples at either digital rail. Silence is measured from
each file boundary. “Quiet” uses an absolute sample threshold of 32 PCM
counts (approximately −60 dBFS) to account for dither or room tone.

| WAV | Sample rate | Duration | Peak | Clipped samples | Digital silence start / end | Quiet start / end |
|---|---:|---:|---:|---:|---:|---:|
| connected.wav | 48,000 Hz | 0.300 s | −16.17 dBFS | 0 | 0.08 / 7.29 ms | 0.65 / 20.94 ms |
| game-created.wav | 48,000 Hz | 0.500 s | −13.90 dBFS | 0 | 0.10 / 7.54 ms | 0.75 / 22.04 ms |
| welcome.wav | 48,000 Hz | 0.700 s | −14.95 dBFS | 0 | 0.10 / 39.71 ms | 0.85 / 55.92 ms |
| audio-ready.wav | 44,100 Hz | 0.931 s | −1.00 dBFS | 0 | 0.09 / 0.00 ms | 93.61 / 70.61 ms |
| winner-cheer.wav (owner replacement) | 44,100 Hz | 4.717 s | −1.00 dBFS | 0 | 0.07 / 0.00 ms | 63.52 / 81.09 ms |

#### C3 verification

The complete Python suite passed 1,188 tests, including the focused
production and WebSocket asset-serving suite of 84 tests. The complete
JavaScript suite passed 129 tests, including notification and speaker-check
workflows, music playback, the developer Audio Test and Administration
Preview. Production UI (13 scenarios) and live lifecycle (2 scenarios)
passed with the launched Firefox 155.0 and Playwright 1.56.0.

A focused real-media check on the same Firefox version played the spoken
WAV with Interface Sounds off, replayed it, confirmed during playback,
and observed the native ended event at 0.931 seconds. Canceling a retest
preserved ready status. The LAN smoke check fetched the production page
and verified all five versioned WAV responses against the packaged files.
The fixture server stopped after this check.

Verification used disposable databases and synthetic music. SHA-256 checks
confirmed the five WAVs, the development database, and its two retained
backups matched their integration-start bytes. Ruff lint and Git
whitespace checks passed.

#### Owner physical acceptance fixture

The isolated fixture at `/tmp/wst-c-integration.CEZGzMGZ/owner` uses a
disposable catalog and two synthesized MP3s. On Steve, launch it from the
repository root on the wired LAN address:

```bash
wst_c_fixture=/tmp/wst-c-integration.CEZGzMGZ/owner
WST_DATABASE_PATH="$wst_c_fixture/catalog.sqlite3" \
WST_MUSIC_ROOT="$wst_c_fixture/music" \
WST_HOST=192.168.1.32 WST_PORT=8770 \
.venv/bin/python -m who_sings_that.web
```

Open **http://192.168.1.32:8770/** on Steve and on the Pixel while connected
to the same LAN. Use normal listening volume and the built-in speakers.
Start with fresh browser sessions and **Interface Sounds** enabled.

1. On Steve, choose **Connect to Game**, enter a name, and **Create Game**.
   Listen for the single Connected note and the two ascending Game Created
   notes. On the Pixel, connect under another name and **Join Game**. Listen
   for Connected and the three ascending Welcome notes. Swap host and joiner
   in a fresh lobby if you want to audition all three cues on both devices.
2. On each device, select **Controls → Play Music on This Device**.
   Listen to the full spoken phrase, then select **Play Again** and confirm
   that it is clear on repeat.
3. Select **Play Again** once more, then press **I Heard It** as soon as it
   enables while the phrase is still playing. Verify that the end of
   “Can you hear me now?” remains audible. Once confirmed, **Test Speaker**
   reopens the check for another attempt.
4. At ordinary volume, assess cue audibility, speech intelligibility and
   relative levels, including whether the quieter Connected cue is still
   easy to hear and the voice remains comfortable. Record the device,
   browser and version, and any problem you hear. Stop the fixture with
   Ctrl+C when finished.

#### Assignment C closeout

Assignment C and Decisions 123–125 are complete, accepted, and closed.
The owner completed physical acceptance on Steve and the Google Pixel 6 Pro.
All three Soft Bell cues were clearly audible without excessive volume, and
the spoken “Can you hear me now?” recording was intelligible and comfortable
on both devices. **Play Again** reproduced the entire recording, **I Heard
It** let it finish after confirmation, and **Cancel** stopped playback
immediately. The owner completed two actual fixture games and accepted the
replacement winner cheer heard through WST on both devices. All five
production sounds were accepted at their existing levels. Browser versions
for the physical checks were not supplied.

The accepted baseline is application v0.3.0, Administration assets v46,
production assets v30, sound assets v2, Audio Test entry point v2, and
Alembic head `0012_scoring_snapshots`. Verification remains at 1,188 passing
Python tests and 129 passing JavaScript tests. The documentation closeout
reuses the existing automated results. Assignment C has no outstanding
defects or documentation questions.

#### Optional fixture and audition cleanup

Stop the fixture server with Ctrl+C in its launch terminal. The commands
below require exact canonical paths and identifying files before offering
interactive removal. They preserve the integration verification logs.

```bash
wst_fixture=/tmp/wst-c-integration.CEZGzMGZ/owner
if [ "$(realpath -e -- "$wst_fixture")" = "$wst_fixture" ] &&
   [ -f "$wst_fixture/catalog.sqlite3" ] &&
   [ -d "$wst_fixture/music" ]; then
  rm -rI -- "$wst_fixture"
fi

wst_audition=/tmp/wst-notification-c1.8yR3tX0l
if [ "$(realpath -e -- "$wst_audition")" = "$wst_audition" ] &&
   [ -f "$wst_audition/synthesize.py" ] &&
   [ -f "$wst_audition/soft-bell/sequence-d-major.wav" ]; then
  rm -rI -- "$wst_audition"
fi
```

### Assignment D1, Increment D1a

The architect and owner approved remediation of findings D1-01 through
D1-04 from GPT-6.3-Astra's independent Assignment D1 audit. The complete
[original report](docs/assignment-d1-independent-audit.md) is retained
verbatim. The reviewed baseline is `f4b8663e22dc48ed971873c5f59afd9c41cfd2c8` on `master`,
matching `origin/master`, with Assignments A through C accepted.
The baseline is application v0.3.0, Administration assets v46, production
assets v30, sound assets v2, Audio Test entry point v2, and Alembic head
`0012_scoring_snapshots`. Its accepted automated totals are 1,188 Python
and 129 JavaScript tests.

Confirm each finding against the baseline, then make the smallest correction
that preserves the approved gameplay and persistence rules. Use disposable
databases and synthetic media for focused and full verification. D1-05
through D1-09 and diagnostic exception retention are outside D1a.

#### D1-01 — Songmaster recovery continuation

With an earlier scored round, reveal the next buzzed answer and disconnect
the Songmaster before score acceptance. Both a returning incumbent and an
automatically promoted contestant recovered authority, then hit the
`AUDIO_PREPARING` previous-answer invariant on Play Song. The controller
stopped because the retained display identified the revealed void while the
invariant required the earlier scored answer.

The invariant now recognizes the revealed Songmaster-loss void from the
in-memory round history. The revealed answer remains on screen during
preparation and the new answer becomes hidden on entry to `PLAYING`, as in
the approved display sequence. Live void status clears at the established
boundary. Tests go through the controller, restore capability, start actual
playback of the third deck entry in both recovery modes, and check the
earlier award, one void, the deck pointer, and the persisted history.

#### D1-02 — Database failures during gameplay transitions

An isolated SQLite exclusive lock reproduced a controller failure during
score acceptance. The controller stopped in `ROUND_COMPLETE` after awarding
157 points, recording one completed round, and advancing the pointer to 1.
Fault injection also reproduced failures at Start Game, Play Song, timeout Reveal,
preparation failure acknowledgement, Songmaster disconnect or replacement,
and contestant playback-client disconnect or replacement. Start Game
previously scanned twice, including once after committing the game start.

An unavailable catalog read yields a retryable operation error. Requested
operations preflight their availability scan before changing live facts,
and commit the resulting deck selection once. Retry uses the same request
while its original state and authorization still hold. The scan preserves
existing missing-media and duration-ineligible outcomes when it completes.

A connection loss or replacement is an observation of an already changed
connection. It still normalizes the game and retires the relevant timers if
the catalog read fails. In this case the engine can establish duration
eligibility from the prepared deck and defers the media check to the next
Play Song scan. This is an outage-only exception to the entry scan in
Section 29. Any incomplete media scan is discarded, so a catalog outage
cannot create a media skip or false exhaustion. Preparation loss keeps the
prospective entry, while a played interruption still consumes its entry once.
Exclusive SQLite locks cover score acceptance, timeout Reveal, preparation
failure acknowledgement, and contestant playback-client loss. Regression
coverage checks the retained provisional score, duplicate acceptance rejection,
unchanged projection for rejected requests, timers, membership, normalization,
and retry with the same or next correct deck entry.

#### D1-03 — Persistable playback settings

Previously the server accepted playback seconds up to the largest finite
Python float, although the production editor already required JavaScript
safe integers. The baseline accepted 9,223,372,036,854,775,808 seconds as a
game duration through the settings payload and persisted it as remembered
text. End Game entered `FINISHED` and the SQLite integer binding stopped the
controller. A binding overflow also reproduced the controller failure at a
deck-entry write.

The shared validator caps both seconds fields at 9,007,199,254,740,991.
Remembered and factory settings, live commands, and remembered writes use
the same bound. Previously stored invalid remembered settings use the
existing default fallback and can be overwritten by an accepted settings
save. Invalid factory settings still return the existing error to the game
editor and are editable with field diagnostics in Administration. The
long-offset confirmation still applies. History conversion failures use the
existing recoverable persistence path and preserve the frozen game for retry.

Tests cover the maximum, the next integer, SQLite's signed-integer limit
and its first overflow value, including rejection through the WebSocket API, invalid stored rows, factory repair,
remembered repair followed by successful archival, and atomic rollback and
retry after binding overflow. The database schema required no migration.

#### D1-04 — Exact scoring boundaries

The default 30-second round with 10% plateau, 3× maximum, a 25.5-second
buzz, and the Both base of 60 reproduced an award of 79. Decimal division
rounded the repeating multiplier before multiplication and truncation.
The final award now retains the rational ramp through multiplication and
truncates once. This awards 80 at the boundary and 79 at the next
representable timestamp above it. The audit's second example with no plateau
and a 20.5-second buzz awards 98.

An independent weighted-endpoint oracle checks the boundary and adjacent
timestamps across varied scoring configurations. The preview cutoffs use
the same exact scoring rule, and the controller test verifies 80 in the
provisional projection, committed score, and persisted round. Existing
archived scores are read as stored. Game scoring snapshots and the Decimal
multiplier representation are preserved.

#### Verification and open items

The four approved findings were independently reproduced and checked against
the full audit. The complete regression suites passed 1,216 Python tests
and 129 JavaScript tests. The focused controller, domain scoring, settings,
and history run passed 120 Python tests. An additional fixed-seed comparison ran 6,095
exact award and preview checks across 80 valid configurations.

Firefox 155.0 with Playwright 1.56.0 passed production gameplay and scoring
at desktop and mobile sizes, live lifecycle, and Playback and Scoring.
The production suite checks the 80-point boundary and both neighboring
browser timestamps. Tests used disposable databases and synthetic media.
Checksums matched the original development database and both retained backups.
Ruff, Git whitespace validation, and the Alembic head check passed.

At the D1a handoff, findings D1-05 through D1-09 and diagnostic exception
retention were open for separately authorized work.

### Assignment D1, Increment D1b

D1b addresses D1-05 through D1-08 from the
[preserved independent audit](docs/assignment-d1-independent-audit.md).
The clean starting commit was `81b1c81` on `master`, matching
`origin/master`. D1a's starting verification totals were 1,216 Python and
129 JavaScript tests.

#### D1-05 — Audio authorization

On the baseline, a FAILED report after READY revoked the recipient's media
capability both while other audio targets were still preparing and during
playback. A FAILED report from a previous preparation also revoked the
same socket's new capability during preparation and playback. The engine
rejected these reports without changing the authoritative state. The
controller still ran the FAILED revocation on its expected-rejection path
and matched all capability records belonging to the connection.

Only a FAILED dispatch with an accepted preparation result now triggers
recipient revocation. The store matches the preparation, game, member, and
connection. The existing outcome effects still retire the preparation when
every target fails. Regression tests verify accepted revocation for one
recipient, another target's continued authorization, duplicate FAILED in
the same preparation, and late and repeated reports across preparations
and playback. They assert unchanged projections on rejected reports and
verify capability authorization through the controller's media entry point.

#### D1-06 — Discard Game scope

Replaying the original request ID and empty Discard Game payload on the
same socket discarded a subsequent game in both `LOBBY` and
`ROUND_COMPLETE`. The protocol accepted an empty payload and the adapter
substituted the socket's current game UUID.

`cancel_game` now requires `game_session_id` and the adapter checks it
against the bound game before submitting the existing connection- and
Songmaster-authorized request. Production captures the game UUID when the
confirmation opens and dismisses a confirmation whose game changes.
Audio Test sends the game UUID from its current projection. Regression
coverage replays the complete originating request in both states and checks
the newer game and projection are preserved, validates missing and malformed
scope, and verifies discard still creates no history. The browser runs
exercise the production confirmation and the real Audio Test caller.

#### D1-07 — Cancelled membership handlers

Controlled cancellation immediately after FIFO admission reproduced a
connected member with no physical socket for Create Game, Join Game,
Reconnect, and Change Player. In the incumbent cases the authoritative
Songmaster appeared connected, so recovery did not start or resume.
An orderly WebSocket close separately exercised the normal disconnect
path and started incumbent recovery. The reproduced race was cancellation
before the handler observed and bound the accepted membership result.

The transport starts controller submission at the existing ingress
boundary and shields the accompanying membership binding. Handler cleanup
waits for the membership operation to settle before releasing the physical
socket and posting the existing connection-scoped disconnect. Change Player
therefore cleans up the new member assigned to the cancelled socket.
Regression tests check both connection registries, grace and incumbent
return, and automatic promotion after a cancelled Change Player. A
controlled successor binds before the cancelled predecessor's delayed
cleanup and retains authoritative membership and Songmaster control.

#### D1-08 — State delivery order

With the sender held, an initial snapshot and a later update were pending
when Change Player inserted a replacement snapshot. The mailbox delivered
the replacement first and still held the older update. The socket client
applied both, allowing the earlier recipient role to overwrite the newer
one.

A replacement snapshot now clears state pending behind the superseded
snapshot. An in-flight send can complete, and a pending initial snapshot
still precedes subsequent updates when there is no replacement snapshot.
The audio-control and event queues and command results keep their existing
delivery rules. The socket client validates each state record's game ID and
revision, rejects stale updates and retired game captures, and accepts a
new game's snapshot with its own revision sequence. Coverage includes a
held sender across Change Player, reconnection plus Songmaster transfer,
and a replacement game on the retained socket. Tests also check control
and close-event delivery, and browser ingress with an old game's late
captures and a replacement starting at revision 1.

#### Verification and open items

Production assets are v31 and the Audio Test entry point is v3. The
application remains v0.3.0, Administration assets v46, sound assets v2,
and Alembic head `0012_scoring_snapshots`.

The complete suites passed 1,232 Python tests in 239.09 seconds and 130
JavaScript tests. The focused run passed 24 outbound delivery and audio
preparation tests, plus all six WebSocket audio and discard reproduction cases.

Firefox 142.0.1 with Playwright 1.56.0 passed the production UI suite at
desktop and mobile sizes, the live lifecycle suite, and Playback and
Scoring. The live tests included production reconnection and game
replacement across browser contexts and Audio Test discard followed by
creation and discard of a new game. Verification used disposable
databases and synthetic media. The development database and both retained
backups matched their original SHA-256 checksums. Ruff and Git whitespace
checks passed.

D1-09 and diagnostic exception retention remain open for D1c. Assignment
D1 remains open.

### Assignment D1, Increment D1c

D1c started on clean `master` at `0b8456f`, matching `origin/master`.
The accepted baseline was 1,232 Python tests and 130 JavaScript tests.
The [independent Astra audit](docs/assignment-d1-independent-audit.md)
was preserved verbatim.

#### D1-09 — Songmaster recovery timer

On the baseline, a controlled sleep returned one microsecond before the
ten-second grace deadline while eligible contestants remained connected.
The controller posted its one-shot expiry and the domain rejected it as
premature. Advancing the authoritative clock beyond the deadline left the
game in reconnect grace with no active timer and one rejection. Normal
timer expiry passed the same test setup.

Following the playback timer's remaining-time loop, the grace task now
recomputes the wait from the authoritative monotonic clock after each
wake and posts a single FIFO expiry once the deadline is reached.
Cancellation and game/recovery ID validation preserve incumbent recovery
and protect later recovery periods and games from queued stale expiries.
Controlled-clock tests exercise normal expiry, single and repeated early
wakes, incumbent return and cancellation, scheduling a new timer on a
later loss, and one automatic succession at or after the deadline.

#### Diagnostic exception retention

The baseline retained all 66 rejected events in a repeated-event probe.
In a separate probe, a rejected READY for a lobby retained an exception
whose traceback reached `_current_preparation_for_event`. That frame's
local `game` still referenced the discarded aggregate. After discard and
garbage collection, the weak reference to the game's member dictionary
was still live.

The controller now keeps the 64 most recent expected system-event
rejections as immutable records of the event type, error type, and error
message. The oldest record is evicted at capacity. These records contain
only strings, leaving the client request error and unexpected controller
failure paths intact. Regression tests check the bound, eviction and
diagnostic contents, and collection of the discarded game's member
dictionary while its rejection remains available.

#### D1 disposition

| Finding | Disposition |
| --- | --- |
| D1-01 — Recovery continuation after scoring interruption | Corrected and accepted in D1a |
| D1-02 — Database failures during gameplay transitions | Corrected and accepted in D1a |
| D1-03 — Persistable playback setting limits | Corrected and accepted in D1a |
| D1-04 — Exact scoring boundaries | Corrected and accepted in D1a |
| D1-05 — Preparation rejection and audio authorization | Corrected and accepted in D1b |
| D1-06 — Discard Game scope | Corrected and accepted in D1b |
| D1-07 — Cancelled membership handlers | Corrected and accepted in D1b |
| D1-08 — State delivery order | Corrected and accepted in D1b |
| D1-09 — Premature recovery timer wake | Corrected in D1c |
| Diagnostic exception retention | Corrected in D1c |

See the Assignment D1 closeout below for final acceptance.

#### Verification

Administration assets are v46, Production assets v31, Audio Test entry
point v3, sound assets v2, and Alembic head `0012_scoring_snapshots`.

The complete Python suite passed 1,237 tests in 229.61 seconds. The
focused controller, recovery, playback, audio preparation, and lifecycle
selection passed 122 tests. The complete JavaScript suite passed all 130
tests across 18 files using Node.js 22.23.3.
Production UI passed at desktop and mobile sizes, and the live lifecycle
suite passed across three Firefox contexts and a server restart,
including the Audio Test discard and replacement flow.
Playback and Scoring also passed. Each browser runner reported Firefox
142.0.1 and Playwright 1.56.0 from the launched browser and installed
automation package.

Verification used disposable SQLite databases, synthetic media, and
local loopback servers. SHA-256 verification matched the original
development database, both retained backups, and the preserved audit.
Existing music collections were outside the verification fixtures.
Ruff and Git whitespace checks passed.

### Assignment D1 closeout

**Closed.** D1a, D1b, and D1c are accepted. All nine findings in the
[preserved independent Astra audit](docs/assignment-d1-independent-audit.md)
and the diagnostic exception retention issue are resolved. Zero approved D1
requirements or defects remain outstanding.

Automated functional acceptance is complete, and the architect approved D1c
and the full D1 disposition. No additional owner physical or visual acceptance
is required. The accepted verification totals are 1,237 Python tests and
130 JavaScript tests.

| Component | Accepted version |
| --- | --- |
| Application | v0.3.0 |
| Administration assets | v46 |
| Production assets | v31 |
| Audio Test entry point | v3 |
| Sound assets | v2 |
| Alembic head | `0012_scoring_snapshots` |

### Assignment D2 audit disposition and remediation sequence

The architect and owner reviewed the independent persistence and catalog
administration audit at baseline `43e9572e3f3af7226cc517da3f93f7069f68bcc9`.
The [original D2 audit report](docs/assignment-d2-independent-audit.md) is
preserved verbatim. The [original D1 audit report](docs/assignment-d1-independent-audit.md)
remains the record of D1.

| Finding | Approved disposition |
| --- | --- |
| D2-01 — Interrupted developmental migrations | Transfer to roadmap Assignment E. Retire the developmental migrations as planned and carry transactional initialization, recovery from a failed initialization, and safe retry into the consolidated baseline and standalone initializer. |
| D2-02 — Overlapping Catalog Problems after assisted relocation | D2a |
| D2-04 — Valid POSIX filenames rejected by media delivery | D2a |
| D2-05 — Non-UTF-8 filesystem names | D2a |
| D2-03 — Export All can exceed the import limit | D2b |
| D2-06 — Legacy direct playlist concurrency | D2b |
| D2-07 — Completed-game commit marker retention | D2c, followed by formal D2 closeout |

The current developmental upgrade limitation remains documented. A failure
while stamping revisions 0004, 0005, or 0007 can leave schema objects behind
and prevent automatic retry. The existing migration files remain in place
until Assignment E. Assignment E must verify the consolidated schema and
seed data against the developmental head, verify transactional initialization
with an injected failure before completion, and prove a clean retry at the
requested path. The standalone initializer must refuse to overwrite an
existing database.

For D2b, the owner approved retaining the 32 MiB import limit and applying
the same limit to exports. Both directions will use a shared limit constant.
Export will measure the actual serialized UTF-8 byte count, keep the
existing JSON format, and reject an oversized result without truncating
data or omitting dependencies.

#### Assignment D2a implementation

- **D2-02.** An absent fingerprint owner had two relocation candidates
  while another established track claimed the owner's fingerprint. Choosing
  one candidate previously left the persisted conflict describing a missing
  owner. Relocation confirmation now covers associated fingerprint conflicts.
  In the same write transaction, relocation refreshes the affected conflict
  record in place, retains the unresolved claims, and recalculates its
  diagnostic, path associations, and eligibility for assistance. The
  selected file and remaining duplicate are recorded through the existing
  duplicate reporting path. Regression coverage exercises a stale overlapping
  conflict, rollback after updating the track and conflict, and a successful
  follow-up assisted resolution. It verifies the original track ID, Date
  Added, direct and inherited membership, unrelated problem identity, and
  last comprehensive maintenance time.
- **D2-04.** A synthetic `C:Artist - Song.mp3` on Linux was stored as
  healthy but its catalog preview returned HTTP 404. Discovery, persistence,
  and delivery now share relative-path validation with native filesystem
  interpretation. POSIX filenames retain their exact spelling. Existing
  traversal, absolute-path, root containment, and symlink-escape protections
  still apply. Regression coverage verifies the catalog and administrative
  preview, stable track identity during a second reconciliation, assisted
  relocation with problem preview, and protected gameplay media delivery.
- **D2-05.** A POSIX MP3 name containing byte `FF` previously reached
  SQLite text binding and failed during Database Update. Discovery now
  aborts before Analysis and Database Update with the safely escaped relative
  path and a rename instruction. Reconciliation and rebuild API regressions
  compare the complete SQLite dump before and after failure, including
  catalog, playlists, problems, history, maintenance state, and sequence
  values. Renaming the file allows a successful retry.

#### D2a verification

The full Python suite passed 1,244 tests in 258.81 seconds using
Python 3.14.10 and SQLite 3.53.1. Seven cases were added to the accepted
1,237-test baseline. Ruff lint and Git whitespace checks passed.

The full JavaScript suite passed 130 tests across 18 files using
Node.js 22.23.3. With Playwright 1.56.0, Firefox 142.0.1 passed Catalog
Problems, Catalog Mutations, and Rebuild Catalog with integrated export,
import, gameplay, and history. Firefox 155.0 passed Catalog Songs and
the live lifecycle, including restart and Audio Test. Catalog Songs
hit the same responsive search-help height assertion on both D2a
and a temporary checkout of the starting baseline in Firefox 142.0.1.
The complete Catalog Songs suite passed with the Firefox 155.0 executable.

An isolated wheel build reported application and OpenAPI version 0.3.0.
Starting that build with a fresh SQLite database reached
`0012_scoring_snapshots`, passed the integrity check, and reported no
foreign-key violations. Asset references remain at Administration v46,
Production v31, Audio Test entry point v3, and sound assets v2.

All verification used disposable databases and synthetic media. SHA-256
checks matched the development database, both retained backups, and the
original D1 audit. Existing music collections were outside the fixtures.
D2b, D2c, and roadmap Assignment E retain their approved assignments.

#### Assignment D2b implementation

- **D2-03.** On baseline `1efbbd0`, exporting 33 playlists with 1 MiB
  descriptions returned HTTP 200 and a 34,606,664-byte JSON file. Uploading
  the same file to import review returned HTTP 413. Both export endpoints
  also returned HTTP 200 for a file one byte over the limit. Export was
  missing the byte check that import already applied. The owner approved
  one inclusive 32 MiB (33,554,432-byte) limit for portable playlist export
  and import. All export actions now measure the final UTF-8 JSON bytes,
  including the trailing newline and all transitively included child
  playlists, before returning a download. An oversized export returns a
  structured HTTP 413 error with guidance about smaller selections and
  their included children. Administration displays that error through the
  existing message presentation. During Rebuild Catalog, the error appears
  in the open confirmation, where the operator can still proceed or cancel.
- **D2-06.** On the same baseline, two direct adds that overlapped at the
  membership preflight produced a raw uniqueness exception from one call.
  A committed deletion between the getter's existence check and track query
  made a nonempty playlist appear empty. The add now takes SQLite writer
  intent with `BEGIN IMMEDIATE` before preflight. The getter begins an
  explicit SQLite read transaction so both statements share a snapshot.
  Both use the existing administrative composition transaction pattern.

Python regressions exercise both export endpoints one byte below, at, and
one byte above the limit, including multibyte and escaped text, an included
child whose description drives the byte count, and review and execution
of imports at and above the boundary. Concurrent helper tests synchronize
at the database statements, verify both overlapping adds succeed with one
persisted membership, verify the reader sees the pre-deletion membership
and a fresh read reports the missing playlist, and inject an insert failure
to verify rollback and retry. The Firefox rebuild workflow exercises all
three oversized export actions, checks that no download starts, verifies
the confirmation and cancellation controls and preserved selection and
filter state, and compares the disposable database before and after.

D2 remains open. D2-07 remains assigned to D2c and D2-01 remains assigned
to roadmap Assignment E.

#### D2b verification

The complete Python suite passed 1,249 tests in 257.81 seconds with
Python 3.14.10 and SQLite 3.53.1. The complete JavaScript suite passed
130 tests across 18 files with Node.js 22.23.3. Ruff and the Git
whitespace check passed.

Firefox 155.0 with Playwright 1.56.0 passed the portable playlist,
Rebuild Catalog, and Administration suites against isolated live
servers and synthetic media. Administration emitted the previously
recorded asynchronous Playwright `Target closed` warning and exited
successfully. The oversized feedback uses the current
Administration message styling. The original architect review included
run-local captures for Export Selected (`oversized-export-selected.png`),
Export All (`oversized-export-all.png`),
and Rebuild Catalog (`oversized-export-rebuild.png`) in
`artifacts/assignment-d2b/`. These captures are outside the committed checkout.

The isolated wheel reported application and OpenAPI v0.3.0. A freshly
migrated SQLite database reached `0012_scoring_snapshots`, passed the
integrity check, and reported no foreign-key violations. Asset references
are Administration v46, Production v31, Audio Test entry point v3, and
sound v2.

The development database and both retained backups matched their starting
SHA-256 hashes. Existing music collections were outside the fixtures.
Both audit reports matched the starting commit.

#### Assignment D2c implementation

On baseline `2809c0b`, an independent controller FIFO probe created,
completed with End Game, and closed five games in one controller using
a disposable SQLite database. The archive commit marker set contained
1, 2, 3, 4, and 5 UUIDs after the respective Close Game operations.
The controller returned to `NO_GAME`, and all five archives were readable
after reopening SQLite.

A successful archive write recorded the UUID in the controller set.
Close Game used that marker to avoid another write and left it behind
after teardown. The controller now discards the UUID after successful
domain closure and controller cleanup. A refused close retains the
current game's marker. A failed archive write still prevents teardown
and keeps the finished game available for retry.

The new regression repeats the five-game cycle, refuses an unauthorized
close for each finished game, and checks that the marker survives each
refusal. It verifies one archive write per game, an empty set after every
close and at creation of the next game, and exact archive contents after
reopening SQLite. The existing failure regression now also confirms that
a failed close leaves no commit marker or archive. After an explicit
retry succeeds, the test makes any further write fail and confirms that
Close Game succeeds and releases the marker. Both retention assertions
failed against the original controller. The corrected FIFO probe
reported zero markers after each close and all five archives remained
readable.

| Finding | Disposition reviewed in D2c |
| --- | --- |
| D2-01 | Open under the approved transfer to Assignment E. The developmental upgrade limitation remains present. |
| D2-02 | Corrected and accepted in D2a. |
| D2-03 | Corrected and accepted in D2b. |
| D2-04 | Corrected and accepted in D2a. |
| D2-05 | Corrected and accepted in D2a. |
| D2-06 | Corrected and accepted in D2b. |
| D2-07 | Corrected and accepted in D2c. |

See the Assignment D2 closeout below for final acceptance.

#### D2c verification

The complete Python suite passed 1,250 tests in 261.37 seconds with
Python 3.14.10 and SQLite 3.53.1.
The complete JavaScript suite passed 130 tests across 18 files with
Node.js 22.23.3. All seven focused application history tests and both
focused D1 diagnostic retention tests passed. Ruff and Git whitespace
checks passed.

The launched Firefox 155.0 with Playwright 1.56.0 passed Production UI
at desktop and mobile sizes, Live Lifecycle across three browser contexts
and a server restart, Game History, and Playback and Scoring. The live
suite included Audio Test discard and replacement and cross-game rejoin.
Game History included a 605-game listing and a 1,200-entry archive.

An isolated wheel reported application and OpenAPI v0.3.0. A freshly
migrated SQLite database reached `0012_scoring_snapshots`, passed its
integrity check, and reported no foreign-key violations. Asset references
are Administration v46, Production v31, Audio Test entry point v3, and
sound v2.

Verification used disposable databases, local test servers, and synthetic
media. The development database, both retained backups, and both
independent audit reports matched their starting SHA-256 hashes. Existing
music collections were outside the fixtures.

### Assignment D2 closeout

**Closed.** D2a, D2b, and D2c are accepted. D2-02 through D2-07 are
resolved. Automated functional acceptance is complete, and the architect
approved D2c and the complete disposition of Assignment D2. The architect
accepted the D2b oversized-export feedback screenshots for Export
Selected, Export All, and Rebuild Catalog as presented. Zero implementation
requirements remain outstanding within the approved D2 remediation scope.

D2-01 remains unresolved under its approved transfer to Assignment E.
Its resolution requires retirement of the legacy migrations and
verification of transactional initialization, failure recovery, and safe
retry in the consolidated baseline and standalone initializer.

The accepted verification totals are 1,250 Python tests and 130
JavaScript tests.

| Component | Accepted version |
| --- | --- |
| Application | v0.3.0 |
| Administration assets | v46 |
| Production assets | v31 |
| Audio Test entry point | v3 |
| Sound assets | v2 |
| Alembic head | `0012_scoring_snapshots` |

### Assignment D3 audit disposition and remediation sequence

The architect and owner approved narrowly scoped corrections for all eight
findings from the [independent Assignment D3 audit](docs/assignment-d3-independent-audit.md).
The preserved report records the audited baseline, original reproductions,
and recommended coverage. The clean implementation baseline is
`dcd47680715ca69b7caf4ba0a78c31f56f27b7ef` on `master`, matching
`origin/master`. It passed 1,250 Python and 130 JavaScript tests.

| Increment | Approved findings |
| --- | --- |
| D3a | D3-01, D3-06, D3-08 |
| D3b | D3-02, D3-07 |
| D3c | D3-03, D3-04, D3-05 |

#### D3a implementation

**D3-01.** A disable request that lost the race to Play Song previously
cleared the browser's confirmed capability before the server rejected the
preference change. An otherwise viable preparation failed when this was
the only ready device. Production now waits for the accepted preference
result before resetting the local player and reporting capability false.
The workflow generation guards that reset and the follow-up command.
Disconnect and membership changes invalidate outstanding work. The
controller's preference guard and target snapshot remain authoritative.

**D3-06.** A late rejection from one attempt previously failed a newer
speaker-check replay. Each attempt now has its own event target and
listener lifetime. Replay retires the previous source and starts the
packaged recording at the beginning. Cancel and lifecycle resets pause the
check and invalidate its callbacks. Confirmation allows the current
recording to finish. Retesting a confirmed speaker preserves readiness.

**D3-08.** A rejected diagnostic `play()` previously abandoned the
evidence promise and left five listeners and a two-second timer until
failure or timeout. Unlock now observes playback and evidence together.
Failure, deadline, reset, and supersession retire evidence immediately.
A late `play()` result cannot change the outcome of a newer attempt.
The diagnostic releases the tone source and restores media volume on
completion or cancellation.

Production assets advance to v32 and the Audio Test entry point to v4.
The diagnostic imports the updated player at v32. Application v0.3.0,
Administration assets v46, sound assets v2, and Alembic head
`0012_scoring_snapshots` remain at the accepted baseline.

#### D3a verification

The complete Python suite passed 1,250 tests in 274.28 seconds with
Python 3.14.10 and SQLite 3.53.1. The complete JavaScript suite passed
139 tests across 18 files with Node.js 22.23.3. Ruff and Git whitespace
checks passed.

Firefox 155.0 with Playwright 1.56.0 passed Production UI at desktop and
mobile viewport sizes, Live Lifecycle, and the focused Audio Lifecycle
suite. The focused suite verified both server orderings with real
synthetic MP3 playback. An accepted disable excluded that device. When
Play Song won the race, the only ready device prepared and played despite
the rejected disable. Delayed successful responses had no effect after
disconnect, reconnect, Change Player, socket replacement, or a new game.

The same Firefox suite verified the real spoken recording restarting on
Play Again, finishing after I Heard It, and stopping on Cancel while
preserving prior readiness. It reproduced a controlled Audio Test
playback rejection, superseded a pending attempt, and enabled audio on
retry without an unhandled rejection. JavaScript tests also exercised
obsolete playback events, current failure feedback, timer and listener
cleanup, and diagnostic reset.

An isolated wheel reported application and OpenAPI v0.3.0. A fresh
database reached `0012_scoring_snapshots` and passed its integrity check.
Verification used disposable databases and synthetic media. The
development database, retained backups, packaged WAVs, and the D1 and D2
reports matched their starting checksums.

#### D3a owner physical acceptance and architect approval

The owner completed focused physical acceptance on the Google Pixel 6 Pro
using Firefox. All four checks passed:

- Speaker verification played the complete spoken recording.
- **Play Again** restarted the recording from the beginning.
- **I Heard It** during playback allowed the recording to finish naturally.
- **Cancel** during retest stopped playback immediately.

The owner remains satisfied with the spoken recording. The architect
accepted the automated functional verification and approved D3a. No
outstanding D3a defects remain.

D3-02 and D3-07 remain assigned to D3b. D3-03, D3-04, and D3-05 remain
assigned to D3c. Assignment D3 remains open.

#### D3b implementation

The starting working tree was clean at `834d818`, with `master` and
`origin/master` synchronized. The D1-07 membership cancellation and
D1-08 state ordering contracts govern both corrections.

**D3-02.** On the baseline, a controlled replacement during identity
establishment opened a third socket. In live Firefox, the first tab
automatically reconnected. The test held the successful `resume_player`
response after server binding. A second tab in the same browser context
resumed the same player and the server closed the recovering socket with
`4001`. The original tab then opened another socket and displaced the
second tab. The automatic caller treated the rejected connection promise
as retryable because replacement had left retry enabled.

The client now retires the connection generation and cancels automatic
retry before rejecting the outstanding connection promise. Promise
cleanup, identity and membership continuations, close events, and retry
callbacks are scoped to the connection or timer that scheduled them.
Explicit Connect starts a fresh attempt. The live regression failed
against the starting commit at the extra-socket assertion. On the
corrected code the newer tab kept the same public participant ID and
successfully ended the game as Songmaster. The original tab then
explicitly reconnected into the finished game and closed it. Deterministic
tests cover replacement during identity and membership establishment,
replacement after connection, a scheduled retry, and a successful
transient reconnect. Existing recovery, succession, and replacement
cleanup regressions remain in the suite.

**D3-07.** On the baseline, the live server revision map retained 32
records after 32 Create Game and Discard Game cycles on a single socket.
Live Firefox retained 12 retired UUIDs after 12 discard cycles. Server
revision guards now retire when the controller's final capture is queued
as an invalidation. The controller FIFO and refreshed membership binding
prevent later active captures from superseding it. If the sender is held,
pending mandatory membership and invalidation snapshots drain before a
subsequent game's state. The bounded closure backlog uses the existing
slow-client close path at capacity. Audio controls and protocol events
keep their existing delivery queues.

Each membership snapshot identifies the previous closed game on that
socket. The browser can validate the next game against its latest
accepted state and rejects stale snapshots and updates without a retired
UUID set. This keeps independent revision sequences, including a new
game at revision 1. The corrected live discard probe counted **zero**
revision records after 32 cycles. The server regressions counted **one**
while a game was active and **zero** after every discard or close, with
four mandatory state records pending across two finalized games during
a controlled sender stall. A separate Firefox probe ran 24 alternating
discard and End Game plus Close Game cycles. It counted **at most two**
game UUIDs in the latest state fields and **zero** after disconnect.
These measurements cover specific application records.

Production assets advance to v33 and the Audio Test entry point to v5.
Application v0.3.0, Administration assets v46, sound assets v2, and
Alembic head `0012_scoring_snapshots` retain their accepted versions.

#### D3b verification

The complete Python suite passed 1,254 tests in 311.26 seconds with
Python 3.14.10 and SQLite 3.53.1. The complete JavaScript suite passed 145
tests across 18 files using Node.js 22.23.3.
Firefox 155.0 with Playwright 1.56.0 passed Live Lifecycle,
Production UI at desktop and mobile sizes, and Audio Lifecycle.
The browser runs used loopback servers, disposable SQLite databases, and
synthetic media. A fresh migration reached `0012_scoring_snapshots`, passed
SQLite integrity and foreign-key checks, and reported OpenAPI v0.3.0.
The development database, both retained backups, and all three preserved
independent audit reports matched their starting SHA-256 hashes. Existing
music collections were outside the fixtures. Ruff lint and Git whitespace
checks passed.

D3b took approximately 14 minutes. Both Git refs remain at `834d818`
with D3b changes unstaged and the index clean.

#### D3c implementation

D3c started with a clean working tree at `32cb692` on `master`, matching
`origin/master`. The accepted baseline was 1,254 Python tests and 145
JavaScript tests. D3a and D3b were already accepted and pushed.

**D3-03.** A live loopback probe held `BEGIN EXCLUSIVE` on a second
connection to a disposable SQLite database and sent `establish_identity`.
The synchronous scoring read delayed a server-loop callback scheduled for
100 ms until **5.019 s**. The same probe with the correction and the
default five-second SQLite busy timeout ran that callback at **0.101 s**,
while the read was still outstanding. Identity could complete during the
wait, and discovery omitted scoring on read failure. The controller's
game-admission scoring read retains its existing behavior.

The transport schedules one shared off-loop idle lookup. Repeated requests
share it, with at most one pending discovery per eligible connection.
New projections supersede obsolete requests and results. Binding or
disconnecting removes a socket from the pending set. Shutdown clears
pending delivery and lets the one outstanding read release its database
connection before disposal. Tests cover a real exclusive lock, unrelated
HTTP progress, the scoring fallback and recovery, replacement sockets, and
repeated game transitions while a read is held.

**D3-04.** Live Firefox reproduced the missing entry Scoring Guide after
both Discard Game and End Game followed by Close Game. Observers who were
already idle received their guide. The transport had published discovery
before clearing the old membership, leaving former participants with
only the browser's provisional idle display. The authoritative
invalidation now queues the final state snapshot, unbinds the game, and
requests discovery through the same worker. Pending closure snapshots
retain delivery priority. A delayed binding to an invalidated game also
receives current discovery after its final snapshot. Tests exercise both
closure paths, former participants and idle observers, updated scoring
rules, failed and delayed reads, and rapid subsequent game creation.
The diagnostic now consistently displays its existing `no game` label
when the idle record arrives after closure. The Audio Test entry point
advances to v6.

**D3-05.** An already-authorized synthetic-media request returned plain
500 without cache protection while SQLite was exclusively locked. The
catalog lookup raised an uncaught operational error. The route now logs
that failure and returns a generic 503 with all protected response
headers. Coverage checks a lock acquired after successful authorization,
generic 404 for an invalid capability during the outage, successful fresh
requests after recovery, and existing capability, range, and containment
behavior.

#### D3 finding disposition

| Finding | Disposition |
| --- | --- |
| D3-01 — Rejected speaker-disable request | Corrected and accepted in D3a |
| D3-02 — Automatic reconnect after replacement | Corrected and accepted in D3b |
| D3-03 — Blocking idle scoring lookup | Corrected and accepted in D3c |
| D3-04 — Missing entry Scoring Guide after closure | Corrected and accepted in D3c |
| D3-05 — Media response during database outage | Corrected and accepted in D3c |
| D3-06 — Stale speaker-check rejection | Corrected and accepted in D3a |
| D3-07 — Per-game revision retention | Corrected and accepted in D3b |
| D3-08 — Audio Test evidence cleanup | Corrected and accepted in D3a |

#### D3c verification

The complete Python suite passed **1,263 tests** in 349.09 seconds with
Python 3.14.10 and SQLite 3.53.1. The complete JavaScript suite passed
**145 tests** with Node.js 22.23.3. Ruff and Git whitespace checks passed.
A live Uvicorn shutdown probe disconnected the last waiting socket while
the database was locked and verified that application shutdown drained the
read before engine disposal.

All **13 browser suites passed** with launched Firefox 155.0 and
Playwright 1.56.0. They covered Production UI at desktop and mobile sizes,
Live Lifecycle, Audio Lifecycle, Playback and Scoring, Game History,
Portable Playlists, Administration, catalog mutations, Catalog Problems,
catalog rebuild, Catalog Songs, playlist sorting, and presentation sorting.
The first Live Lifecycle run caught the Audio Test idle label regression.
The final run passed with v6, including the new entry guide checks for the
host, former participant, and idle observer. Administration emitted the
previously recorded Playwright `Target closed` teardown warning and
completed successfully.

An isolated wheel reported application and OpenAPI v0.3.0, Administration
assets v46, Production assets v33, Audio Test entry point v6, and sound
assets v2. A fresh database reached `0012_scoring_snapshots` and passed
SQLite integrity and foreign-key checks. Verification used disposable
databases, loopback servers, and synthetic media. The development database,
both retained backups, and all three independent audit reports matched
their starting SHA-256 hashes. Existing music collections were outside the
fixtures.

D3c took approximately 14 minutes. Both Git refs remain at `32cb692`, with
eight modified files in the working tree and an empty index.

### Assignment D3 closeout

**Closed.** The architect accepted D3a, D3b, D3c, and the complete
disposition of Assignment D3. All eight findings in the
[independent D3 audit](docs/assignment-d3-independent-audit.md) are resolved.
Zero approved D3 requirements or defects remain outstanding.

The owner completed physical acceptance of D3a on the Google Pixel 6 Pro
using Firefox. Automated functional acceptance is complete for D3b and
D3c, and the architect approved both increments. No additional owner
visual or physical acceptance is needed.

Under comparable exclusive SQLite lock conditions, the server callback
scheduled for 100 ms ran at **5.019 seconds** before the D3c correction
and **0.101 seconds** afterward. Final verification passed **1,263 Python
tests**, **145 JavaScript tests**, and **all 13 browser suites** using
Firefox 155.0 and Playwright 1.56.0.

| Component | Accepted version |
| --- | --- |
| Application | v0.3.0 |
| Administration assets | v46 |
| Production assets | v33 |
| Audio Test entry point | v6 |
| Sound assets | v2 |
| Alembic head | `0012_scoring_snapshots` |

D2-01 remains assigned to E under the approved v1.0.0 roadmap.
At D3 closeout, D4 and Assignment E had yet to begin.

### Assignment D4 implementation and architect review

The architect and owner approved all eight findings in the
[independent D4 audit](docs/assignment-d4-independent-audit.md), with
historical records and intentional repository assets preserved. The audit
records the read-only review of baseline `f0f2a6e`. The changes below are
the subsequent D4 implementation.

| Finding | Implementation |
| --- | --- |
| D4-01 | The README distinguishes the published v0.3.0 release from post-release development and links to the approved roadmap. |
| D4-02 | Local setup covers a writable SQLite parent, absolute paths, module launch, developmental migration, catalog population, playlist setup, and game start. It describes Rebuild Catalog's destructive scope. Section 51 explains the direct Uvicorn flag mapping. |
| D4-03 | The current development guide documents all 13 Firefox runners, verified tools, isolated fixtures, and the POSIX application interpreter. The shared browser launcher accepts `WST_TEST_FIREFOX` and reports actual Firefox and Playwright versions. Explicit Firefox arguments retain precedence. |
| D4-04 | The guide records the verified Node.js version and the command that reports individual JavaScript cases. |
| D4-05 | Section 53.2 documents native UTF-8 relative paths and the existing rejection and containment checks, including the accepted POSIX filename behavior. |
| D4-06 | Section 54.6 uses the current Audio Test controls and distinguishes page loading from startup migrations and gameplay persistence. Its walkthrough uses synthetic media or a disposable catalog copy with read-only media access. |
| D4-07 | The D2b captures are identified as run-local evidence. The D1 through D4 reports and historical decisions, verification, and acceptance records are retained. |
| D4-08 | Git ignores root Python build outputs and simple SQLite backup names in addition to the existing timestamped backup pattern. |

The historical D1 through D4 reports can contain paths from the original audit
machines. Recover source context with `git show REVISION:path/to/file` using
the report's baseline. The D1 baseline is `f4b8663`, D2 is
`43e9572e3f3af7226cc517da3f93f7069f68bcc9`, D3 is
`dcd47680715ca69b7caf4ba0a78c31f56f27b7ef`, and D4 is
`f0f2a6e35179dabc3d9cb4a11789d163c97f2563`. Screenshots and logs cited as
run-local evidence may be unavailable in another checkout.

The [development guide](docs/development.md) also distinguishes the installed
application and runtime data from the complete tools and regression suites in
a checkout.

#### D4 implementation verification

The local setup rehearsal started the application module against a new
SQLite path and synthetic MP3. Startup reached `0012_scoring_snapshots`.
Administration Reconcile Catalog admitted the song. A playlist created in
Administration appeared with one song in public playlist discovery, and a
production game started with that playlist. A separate Audio Test session
used the same disposable catalog to connect two players, start the game,
enable local audio, play the recording, buzz, reveal, and score.

CPython 3.14.10 passed 62 targeted media, catalog mutation, and web tests,
including the POSIX colon filename and the traversal and symlink checks.
Node.js 22.23.3 passed all 145 cases across 18 JavaScript files. The prior
1,263-test Python result remains the accepted baseline. The Python
application and its runtime assets and migrations were unchanged.

All 13 browser regression runners passed against disposable fixtures with
launched Firefox 155.0 and Playwright 1.56.0. Administration completed on
a longer retry after the initial verification timeout and emitted the
previously recorded Playwright `Target closed` warning while exiting
successfully. Production UI also passed using the documented pinned
`uv run` command from the network-fresh checkout.

The offline lock check and sdist and wheel builds passed. The installed
wheel and OpenAPI reported v0.3.0. All 62 expected web and migration resources
were present in the wheel. Administration v46, Production v33, Audio Test
v6, and Sound v2 matched the accepted baseline. The sandboxed clean `uv sync --locked` failed
at package-host DNS resolution. A separate clean checkout with an empty
cache and network access completed `uv sync --locked`. Both that install
and the disposable wheel environment passed `uv pip check`.

Current documentation links and browser command coverage, Ruff, Git
whitespace checks, and representative ignore and eligibility checks passed.
The development database and both retained backups retained their starting
SHA-256 checksums. The development virtual environment and existing music
collections were left untouched.

### Assignment D4 closeout

**Closed.** Automated functional acceptance is complete. The architect
reviewed and accepted all eight D4 corrections and their verification.
No additional owner acceptance is required for D4.

The accepted baseline is 1,263 Python tests from the previously accepted
full run, 145 JavaScript tests across 18 files, and 13 Firefox regression
suites. D4 newly passed 62 targeted Python tests, all 145 JavaScript tests,
and all 13 browser suites using Firefox 155.0 and Playwright 1.56.0.
D4 also verified a clean, empty-cache dependency installation, the sdist
and wheel, and isolated local setup and Audio Test walkthroughs.

| Component | Accepted version |
| --- | --- |
| Application | v0.3.0 |
| Administration assets | v46 |
| Production assets | v33 |
| Audio Test entry point | v6 |
| Sound assets | v2 |
| Alembic head | `0012_scoring_snapshots` |

### Assignment D closeout

**Closed.** All four independent audit areas are closed. They cover the gameplay engine
and lifecycle (D1), persistence and catalog administration (D2), the web
application and transport (D3), and documentation, repository hygiene,
and development reproducibility (D4). Across D1 through D4, 32 findings
were resolved. Zero approved implementation requirements remain
outstanding within Assignment D scope.

At Assignment D closeout, D2-01 remained open under its approved transfer
to Assignment E for developmental migration retirement and transactional
initializer recovery. The Assignment E record below gives its disposition.

### Assignment E implementation and verification

**Automated functional acceptance complete. The architect accepted
Assignment E. See the formal closeout below.**

The independent reference was initialized from an isolated Git archive of
`dc815455f83e1dbd5e05f82108fe0a872e2f3882` before the active migration chain
was replaced. Against that `0012_scoring_snapshots` database, the installed
production baseline matched all 15 application tables and 21 indexes,
including implicit indexes. Comparison covered native SQLite DDL and
metadata for columns, types, nullability, defaults, keys, checks, uniqueness,
and index definitions. Both databases had the same four seed rows across
playback, scoring, and catalog maintenance, with empty catalog, playlists,
participants, game history, and SQLite sequences. Track and catalog problem
IDs started at 1, advanced after deletion, and retained their 64-bit
high-water behavior. Both databases passed SQLite integrity checking with
zero foreign-key violations.

**D2-01 is resolved in Assignment E.** An injected failure at the Alembic
stamp rolled back the schema and seed writes. Verification and publication
failures cleaned invocation-owned files and allowed a retry at the same
destination. Process tests sent SIGKILL during stamping, before publication,
and immediately after publication. The pre-publication cases left the final
path free for retry. The post-publication case left a complete, verified
database in place. Concurrent processes produced one success and one
existing-destination refusal. A concurrent dangling symlink also blocked
publication. These tests establish process-interruption behavior.
Filesystem power-loss durability was outside the verification.

Startup tests verified refusal with the target and its surroundings unchanged
for missing paths, uninitialized databases, retired and unknown revisions,
altered schemas, and incompatible databases in WAL mode. The installed
application also refused the independent developmental reference and
successfully restarted on the production baseline. A test production
successor revision verified that recognized upgrades preserve existing
configuration.

The Python total moved from **1,263 to 1,284**. The 13 retired cases exercised
developmental migrations exclusively.

| Retired test coverage | Cases | Disposition |
| --- | ---: | --- |
| Track-only to playlist schema | 1 | The direct upgrade case is recoverable from Git. Playlist constraints, catalog persistence, and track identity remain covered. |
| Developmental history, scoring, playlist inclusion, and track-enabled migrations and downgrades | 6 | The cross-revision cases are recoverable from Git. Unstarted archives, archives with absent scoring snapshots, and configuration persistence were adapted to the production schema. |
| Fingerprint backfill, downgrade, sequence migration, and duplicate or stamp failure | 4 | These paths belonged to revision 0010. Native fingerprint validation and uniqueness, catalog ID persistence, and sequence non-reuse remain covered. |
| Catalog Problems upgrade and downgrade stamp failures | 2 | These paths belonged to revision 0011. The schema, ORM, index-use and initial-state assertions now run directly against the baseline. Stamp rollback and retry are covered by the initializer tests. |

The 34 new initializer and startup cases cover input and permissions,
existing entries, SQLite companions, fault injection, process interruption,
concurrent no-overwrite publication, startup rejection, and a recognized
future production upgrade. The accepted D1–D3 functional regressions remain
in the suites.

All **1,284 Python tests**, **145 JavaScript tests**, and **13 browser
regression suites** passed. The browser runners reported launched Firefox
155.0 and Playwright 1.56.0. Administration emitted the previously observed
Playwright `Target closed` teardown warning and passed. The verification
used CPython 3.14.10, SQLite 3.53.1, and Node.js 22.23.3. Ruff, Git
whitespace, lockfile validation, sdist and wheel builds, and installed-wheel
dependency checks passed.

The installed wheel contains the production migration and Alembic
environment and template. Its `wst-init-db` entry point was exercised without
a configured music root, including success, usage error, and destination
refusal. Installed application and OpenAPI versions are v0.3.0.
Administration v46, Production v33, Audio Test v6, and Sounds v2 match
the accepted baseline. The development database, both retained backups,
v0.3.0 release notes, and all four independent audit reports matched their
starting SHA-256 checksums.

### Assignment E closeout

**Closed.** Automated functional acceptance is complete and the architect
approved Assignment E. Zero approved Assignment E requirements remain
outstanding.

The architect accepted the consolidated production baseline
`0001_wst_production_baseline`. Its schema and seeds matched the independent
`0012_scoring_snapshots` reference built from `dc81545`, including all 15
application tables and 21 indexes, SQLite identity behavior, and all four
seed rows. Both databases passed SQLite integrity and foreign-key checks.

The architect accepted deliberate database creation through
`wst-init-db DATABASE_PATH` and its unconditional refusal to overwrite any
existing destination entry, including a dangling symlink. Acceptance covers
transactional initialization, verification before atomic non-overwriting
publication, protection against concurrent initialization, process-interruption
recovery, and safe retry. Process-interruption recovery was verified.
Filesystem power-loss durability remains unverified.

Normal server startup requires an existing, initialized, supported WST
database. It refuses missing, uninitialized, retired, and incompatible
databases without modifying them, and can upgrade recognized production
revisions. The architect accepted this startup policy.

D2-01 is resolved, completing the disposition of all **33 independent audit
findings**. Thirteen cases exclusive to retired developmental migrations were
retired and remain recoverable through Git. Applicable schema and persistence
coverage was adapted or retained, and 34 initializer and startup regression
cases were added, as recorded above.

Final verification passed **1,284 Python tests**, **145 JavaScript tests**,
and **13 browser regression suites** using Firefox 155.0 and Playwright
1.56.0.

| Component | Accepted version |
| --- | --- |
| Application | v0.3.0 |
| Administration assets | v46 |
| Production assets | v33 |
| Audio Test entry point | v6 |
| Sound assets | v2 |
| Alembic head | `0001_wst_production_baseline` |

## Assignment F1 — Production music storage and synchronization

**Accepted and closed.** The owner and architect accepted the final F1a
synchronization utility, based on `6d293f4`, the permanent SSD mount, the
physical synchronization results and the terminal presentation enhancement.
Zero approved requirements or defects remain outstanding for F1.
See the F2a and F2b records below for the remainder of Assignment F.

The Synology CIFS share remains authoritative. The architect and owner
approved the external 2 TB exFAT SSD for production music. It already
contains approximately 411 GB of unrelated data. The initial synchronization covered the three selections recorded below.
The dedicated destination is `/mnt/extreme-ssd/WST Music` on UUID
`14FC-C1C5`. The production database stays on internal storage.

`tools/sync_music.py` uses system Python and one-way rsync. The executable
defaults to itemized preview and requires `--apply` to write. The utility
validates all selected paths and both active mounts before writing. It
pins directory descriptors, checks mount identity around each transfer and
limits rsync deletions to the corresponding selected destination tree.
Removed configuration entries leave their copies in place. Before physical
acceptance, the architect and owner approved rsync's standard pathname,
size and mtime comparison. Source modification times are preserved at the
destination's available precision. At F1 the owner accepted that edits with the
same size and comparison timestamp could be skipped. Use `--checksum`
for those edits. A failed run can leave completed transfers in place and can be retried.
The operating instructions, configuration fields and installed mount entry are
in [the maintainer guide](docs/development.md#synchronize-production-music-from-the-nas).

Verification used disposable trees, real rsync 3.2.8 and controlled mount
identity fixtures. The 30 targeted cases passed. They cover first and
repeat applies, clean repeat previews, unchanged files, size changes
with matching mtimes, same-size edits with changed mtimes, the accepted
same-size/same-mtime limitation, preserved mtimes, add/rename/delete,
spaces and accents, both
missing or incorrect mount identities and missing or wrong UUID, missing
source selections, removed entries, symlink escapes, traversal, overlapping
paths, preview without destination writes, mount changes, a failed rsync
and subsequent retry, and unrelated-content preservation. A real source
read error produced rsync status 23 and suppressed deletion. A separate
CLI launch through a symlink used system Python 3.10 and rejected ordinary
directories in place of mounts.

Ruff and `git diff --check` passed during implementation verification.
The development database and both retained backups matched their starting
SHA-256 hashes.

### Physical acceptance on Steve

The owner created the `wst-music` system group with GID 998 and backed up
`/etc/fstab` before modifying it. The installed entry is:

```fstab
UUID=14FC-C1C5 /mnt/extreme-ssd exfat rw,nofail,x-systemd.device-timeout=10s,uid=1000,gid=998,fmask=0137,dmask=0027,iocharset=utf8,nosuid,nodev,noexec 0 0
```

`findmnt` verification passed without errors or warnings. The SSD was
successfully remounted at `/mnt/extreme-ssd`. The mounted root and
`WST Music` directory were both verified as `chubbard:wst-music` with mode
`0750`. The ownership and permission masks apply across the exFAT volume.

The owner’s configuration resides at `~/music-sync.json`.
`~/sync-music` is a symbolic link to the repository utility. The NAS
source root is `/mnt/synology01/audio/Music` and the SSD destination root
is `/mnt/extreme-ssd/WST Music`. The selected directories are:

- `BigBand & Jazz (mine)`
- `Ragtime`
- `Rock`

| Operation | Result | Elapsed |
| --- | --- | --- |
| Ragtime trial | 83 files, 649,216,330 bytes | 7.378 s |
| Ragtime repeat preview | Zero changes | 0.147 s |
| Remaining full synchronization | 5,102 files, 45,324,807,295 bytes | 7 min 52.855 s |
| Total synchronized | 5,185 regular files, 45,974,023,625 bytes | |
| Independent destination count | 5,183 MP3 files | |
| Final full preview | Exit status 0. Zero creations, deletions, transfers or transferred bytes across all three selections | 2.013 s |

The owner-approved pathname, size and modification-time comparison worked
on the actual CIFS and exFAT filesystems. The clean repeat previews support
keeping rsync’s default timestamp comparison window. Case-only renames
were outside the physical acceptance scope.

### Presentation enhancement

The utility displays distinct `PREVIEW` and `APPLY` headings, compact
per-directory summaries and grand totals with elapsed time. Counts and
byte values use comma separators. Terminal colors distinguish statistics,
numeric values, informational messages, successful completion, deletions
and errors. Redirected streams and runs with `NO_COLOR` omit ANSI color.
Live rsync progress, itemized changes, diagnostics and failure exit
statuses are retained. A failed run does not print grand totals or a
completion message.

The 30 existing synchronization cases and six presentation cases passed
using disposable fixtures. The new cases check column alignment, units,
terminal and redirected color behavior, `NO_COLOR`, aggregate counts
and bytes, and progress delivery before rsync finishes. The existing
failure cases also verify visible diagnostics and the absence of success
output. Ruff lint, the targeted format check and `git diff --check` passed.

### Final presentation acceptance on Steve

The owner completed visual and functional verification on Steve using the
actual NAS and SSD collection. The final formatted preview reported three
selected directories, 5,781 entries including files and directories, a
total file size of 45,974,023,625 bytes, and zero creations, deletions or
transfers. The preview took 1.885 seconds. The verified collection contains
5,185 regular files, of which 5,183 are MP3 files.

The owner and architect approved the ANSI color scheme, compact column
alignment, directory summaries, grand totals and elapsed time presentation
without further changes.


## Assignment F2a — Production package installation and service preparation

**Accepted and closed.** Implementation began from the clean `b11f09e`
baseline. The architect accepted F2a with zero outstanding approved
implementation requirements.

The repository contains `deploy/wst.service` and `deploy/wst.conf`.
The maintainer guide covers building a wheel, staging a standalone CPython
runtime and hash-locked dependency wheelhouse, offline installation,
ownership, operation, updates and rollback. F2b uses the actual unit with a
temporary environment override pointing to a disposable database. WST runs
as `wst:wst` with supplementary GID 998 supplied by systemd. The application
and configuration are root-owned. Systemd confines writes to WST's private
SQLite directory and temporary space, makes the music mount read-only in
the unit, and hides home directories. The service binds to the existing
mount and matching device units, logs to journald, retries bounded failures,
and gives cooperative shutdown up to 120 seconds. An SSD absent at boot
leaves WST down until the operator attaches it and starts the unit.

Normal startup requires the configured SSD and uses Assignment E's existing
database compatibility gate. The opt-in Linux volume guard keeps the
startup directory descriptor open and checks UUID device identity, root
inode, mount ID and directory access. Reconcile and Rebuild check at the
start and after Analysis, before the final cancellation gate and Database
Update. A missing device or fallback directory fails the operation before
writes. If the SSD is lost after the final check, Database Update can
complete the already verified plan without more media access. The unit
receives a stop on mount or device loss. Per-file Discovery semantics,
cancellation, SQLite transaction boundaries, and Assignment E's explicit
initializer policy continue to apply.

Steve's read-only inspection confirmed Ubuntu 22.04, systemd 249, system
Python 3.10.12, the live exFAT mount and UUID device, and the generated
10-second device timeout. Both music directories were `0750` and a sampled
MP3 was `0640`, all owned by UID 1000 and GID 998. Port 8000 was free.

The lockfile check, sdist and wheel builds, standalone CPython 3.14.10
download, hash-locked wheelhouse install with package indexes disabled,
installed dependency check, and systemd 249 verification passed. Static
unit verification mapped installation paths to temporary equivalents and
used Steve's generated mount configuration. The installed wheel served
HTTP, the configured invite URL and packaged sound assets from outside the
checkout with a disposable database on loopback. It refused the wrong
volume, a fallback directory and missing or uninitialized databases. It ran
one worker, shut down on SIGTERM and restarted successfully. SQLite
integrity and the empty catalog were confirmed after restart.

All **1,330 Python tests**, including 10 new volume-guard cases, **145
JavaScript cases**, and **13 browser regression suites** passed. Browser
runs used Firefox 155.0 with Playwright 1.56.0. Administration passed on a
longer rerun after the first run reached its time limit. The rerun emitted
the known Playwright `Target closed` teardown warning. Ruff, Git whitespace,
and maintainer shell snippet syntax checks passed. The development database
and both retained backups matched their starting checksums. Host
inspection was read-only.

### Assignment F2a closeout

At F2a closeout, live systemd operation, effective service-account
permissions, LAN connectivity, SSD absence and recovery, and operation
with a disposable database remained for F2b verification.

The production database remains uninitialized. Assignment G has not begun.

## Assignment F2b — Physical installation and acceptance on Steve

**Accepted and closed.** F2b began from the clean `869258c` baseline. The owner installed the
standalone CPython 3.14.10 runtime, offline WST 0.3.0 package, environment
file, and systemd unit. All application checks use the disposable
`/var/lib/wst/f2b.ywBTsL/catalog.sqlite3` database.

### Accepted startup and catalog verification

At checkpoint 5, three application startup attempts refused the missing
disposable database. The journal identified the scratch path, recommended
`wst-init-db`, and reported `Start request repeated too quickly` after
approximately 19 seconds. Steve's systemd 249 reported `Result=exit-code`,
`ActiveState=failed`, `MainPID=0`, and `NRestarts=3`. The owner confirmed
port 8000 was free and both database paths and their SQLite sidecars were
absent. The architect accepted the bounded restart evidence.

At checkpoint 6, the owner initialized the disposable database at Alembic
revision `0001_wst_production_baseline`. OpenAPI reported version 0.3.0,
and the service listened on `0.0.0.0:8000` as `wst:wst` with group IDs
997 and 998. The live environment pointed to the disposable database,
and the service mount namespace presented the music root as read-only.
The owner reached `http://steve.local:8000/` from Steve and a Google
Pixel 6 Pro with the phone's VPN disabled. The architect accepted checkpoint 6.

At checkpoint 7, Rebuild Catalog inspected 5,183 physical files and added
5,183 songs with zero Catalog Problems in 77.72 seconds. Reconcile Catalog
examined 5,183 files in 51.26 seconds. All 5,183 songs were unchanged, with
zero updates, relocations, additions, or Catalog Problems. Preview of
Die Ärzte's “Drei Tage Bart” verified playback, pause, position scrubbing,
stop, and restart.

Journald recorded `Application shutdown complete` and `Deactivated
successfully`, and port 8000 was released. WST restarted from PID 219842
to PID 220553 using the same disposable database. All 5,183 songs persisted
with zero Catalog Problems, and the same song played. The architect
accepted checkpoint 7. The production database and SQLite sidecars remain
absent, the service remains disabled at boot, and Assignment G has not begun.

### Accepted SSD absence and recovery

At checkpoint 8, stopping the SSD mount stopped WST gracefully before
exFAT was cleanly unmounted. With the SSD disconnected, systemd rejected
WST startup on the mount dependency. No WST process or port 8000 listener
remained. Reconnecting and explicitly mounting the SSD restored WST on
the same disposable database. Reconciliation confirmed 5,183 songs and
zero Catalog Problems, and the owner previewed Die Ärzte's “Claudia Teil 3”.
The architect accepted checkpoint 8. The production database and sidecars
remain absent and WST remains disabled at boot.

### On-demand SSD mounting refinement

The owner and architect approved evaluating systemd automount for the
shared photography and WST volume. The proposed fstab entry adds
`x-systemd.automount` to the existing UUID entry. It retains the mount
point, exFAT type, ownership, access masks, security options, `nofail`,
and 10-second device timeout. There is no idle unmount policy.

Steve's systemd 249 fstab generator produced the expected mount,
automount, boot wants link for the automount, and UUID device timeout from
an isolated candidate fstab. Static verification of the generated units
with the installed WST service passed. WST still depends on the actual
mount and the UUID device, and its volume guard compares filesystem
identity independently. The F1 sync utility already requires an exFAT
destination with the matching UUID device before running rsync. The 36
existing sync tests, two disposable probes for autofs placeholder and
overmounted exFAT cases, and 10 volume-guard tests passed. The application,
service unit, and sync utility required no changes.

The [maintainer guide](docs/development.md#on-demand-ssd-mounting-on-steve)
contains the owner-executed fstab change, verification, safe disconnection
and reconnection, and rollback procedures. The following record covers the host change and physical
automount acceptance with the disposable database.

### Accepted on-demand mount verification

The owner added only `x-systemd.automount` to Steve's SSD fstab entry and
retained `/etc/fstab.wst-f2b.4QXmu7` as a backup. Verification passed with
no errors or warnings. With the trigger waiting, the initial mount table
contained only autofs and `TimeoutIdleUSec` was zero. Ordinary access in
Caja mounted exFAT UUID `14FC-C1C5` without sudo or perceptible delay.

Checkpoint 10 confirmed host read/write access, the existing security
flags, and both music directories at `0750 chubbard:wst-music`. WST kept
its read-only exFAT view with the same ownership and security options and
used the disposable database. The owner previewed Die Ärzte's “2000
Mädchen”. The normal sync preview returned zero after 2.149 seconds.
It covered three selected directories, 5,781 entries and 45,974,023,625
bytes, with zero creations, deletions or transfers. The architect accepted
checkpoint 10.

At checkpoint 11, WST stopped gracefully, exFAT was cleanly unmounted,
and the automount trigger stayed active. With the SSD absent, the mount
dependency refused WST startup and sync preview exited 1 with
`[Errno 19] No such device: 'extreme-ssd'`. After reconnection, ordinary
access in Caja mounted the SSD again. WST retained its read-only mount,
all 5,183 songs and zero Catalog Problems. The owner previewed
Die Ärzte's “Grau”. The architect accepted checkpoint 11.

### Safe-removal launcher preparation

The owner approved a separate MATE launcher for shared photography and
WST use. The launcher uses Zenity, authenticated Polkit elevation,
a temporary mask of the real mount unit, and a clean unmount. It verifies
the physical USB device and UUID link are absent before rearming. The
application and service unit were left as installed. All 18 controlled
launcher cases passed, including failed WST shutdown, a busy filesystem,
an unexpected mount, cancellation, and early rearm refusal. Desktop file
validation and a systemd runtime mask and unmask round trip against a
scratch root passed. Read-only checks on Steve identified the connected
USB device and active exFAT mount and confirmed the MATE authentication
agent is running.

### Accepted safe-removal launcher verification on Steve

The owner installed the root-owned helper at
`/usr/local/libexec/wst-remove-extreme-ssd` and installed the MATE desktop
launcher successfully. Normal graphical authentication worked. Cancelling
preserved WST and SSD access. With the drive busy, the launcher stopped
WST, suspended automatic mounting, and refused to report that the drive
was safe to disconnect. Releasing the busy filesystem allowed a clean
unmount.

Rearming while the SSD was still connected was refused. Physical
disconnection followed by rearming succeeded. After reconnection, ordinary
Caja access mounted the SSD and WST restarted with the disposable
database. All 5,183 catalog songs persisted with zero Catalog Problems.
The owner and architect approved the graphical dialogs and accepted the
utility without further changes.

### F2b and Assignment F closeout

**Accepted and closed.** The owner and architect accepted installation on
Steve and physical verification of the disposable catalog, media playback,
service startup and shutdown, restart and persistence, SSD absence and
recovery, on-demand mounting, and the graphical safe-removal launcher.
Assignment F has zero outstanding approved requirements or defects.

The full application regression baseline remains the F2a run of 1,330
Python tests, 145 JavaScript cases, and 13 Firefox 155.0 regression suites
using Playwright 1.56.0. Subsequent checks were targeted coverage for
automount compatibility and the 18 controlled safe-removal utility cases,
along with the separately recorded F2b physical acceptance on Steve.

The architect accepted the final guarded cleanup. WST shut down gracefully.
The owner removed the disposable database and its acceptance directory,
the temporary service drop-in, and the temporary environment file. The
permanent installation, service configuration, helper, and desktop launcher
matched their repository counterparts. The standalone Python runtime
remains installed with WST 0.3.0, and the permanent SSD automount is active.
Systemd reported WST loaded, inactive, and disabled with `MainPID=0` and
`/etc/wst/wst.conf` as its sole environment file.

At Assignment F handoff, the production database and SQLite sidecars
were absent and Assignment G had not begun.

## Assignment G1 — Production database and catalog initialization

**Accepted and closed.** The owner and architect accepted G1 with zero
outstanding approved requirements. Work began from the clean `dd10c74`
baseline.

The owner ran the installed `/opt/wst/venv/bin/wst-init-db` as the `wst`
service account to create `/var/lib/wst/wst.sqlite3`. The file was
`0600 wst:wst` at revision `0001_wst_production_baseline`. The initial
integrity and foreign-key checks passed, with zero songs, Catalog
Problems, playlists, and completed games.

The installed service started against the production database. OpenAPI
reported WST 0.3.0. PID 226171 ran as `wst:wst`, its environment used the
production database, and its mount namespace presented the music volume
as read-only. Only the permanent environment file was in use. The
service remained active and disabled at boot.

The owner ran Rebuild Catalog in Administration. It inspected 5,183
physical files and added 5,183 new songs with zero Catalog Problems in
56.27 seconds. The owner successfully previewed ABBA's “Angel Eyes” and
confirmed the Playlists and Game History workspaces were empty.

The final read-only production database check confirmed revision
`0001_wst_production_baseline`, 5,183 tracks, zero Catalog Problems,
zero playlists, and zero completed games. SQLite integrity and
foreign-key checks passed. Playback and scoring matched factory defaults,
and no SQLite sidecars were present. WST was left running and disabled
at boot.

### Approved G2 inputs and naming

The source is the original Android WST collection on Google Drive.
Developmental server-based WST databases are outside the source scope.
The architect obtained a complete recursive inventory without downloading
the audio and saved it at
`/home/chubbard/Downloads/wst-carol-jamie-inventory.json`. The inventory
contains 961 MP3 entries, zero duplicate relative paths, and zero directory
listing errors. All filenames contain the `Artist - Title` separator.
The inventory preserves original relative paths and file sizes.

The owner selected **WST Carol and Jamie** as the production playlist name.

## Assignment G2 — Legacy Android playlist conversion and import review

**Accepted and closed.** Initial conversion and read-only production review began from
the clean `9c8d994` baseline. The standalone
[inventory converter](tools/convert_android_playlist_inventory.py) uses
the catalog filename parser and recording text normalization. It keeps
one JSON song row per valid source entry, reports rejected entries and
duplicate normalized selections by original path, and validates the
generated document with the portable playlist parser. Portable import
collapses repeated normalized selections to one reference per playlist.

The source contains 961 MP3 paths across the 283 listed folders, including
the root, with 961 distinct paths and positive integer byte sizes. The
converted file contains one v1 playlist named **WST Carol and Jamie** with
961 song rows, 961 distinct normalized references, zero conversion
exceptions and no child playlists. The original inventory's SHA-256
checksum was unchanged. The generated file is
`~/Downloads/wst-carol-and-jamie-portable-playlist-v1.json`.

Steve's first read-only **Review Playlist Import** reported one new
playlist, 959 unique automatic matches, two missing songs, zero
ambiguous matches and zero name conflicts. The owner identified the
intended recordings and explicitly approved these title mappings in the
generated JSON:

| Artist | Inventory title | Production title |
| --- | --- | --- |
| Tears for Fears | Head over Heels | Head over Heels Broken |
| U2 | Pride (In the Name of Love) | Pride |

The corrected JSON has 961 selections and zero duplicate references.
The second read-only production review reported 961 unique matches,
zero missing songs, zero ambiguous matches and zero playlist name
conflicts. It proposed creating **WST Carol and Jamie** with 961 songs.

All 40 converter and portable-playlist tests passed, including 12
converter cases. Ruff and Git whitespace checks passed.

### Import review presentation correction

Administration assets advance to v49. The Playlist Definitions table
right-aligns all three numeric headings and gives each an explicit
two-line layout. The numeric columns and Action use the width required
by their contents. Action displays “Import Under” and “New Name” on two
deliberate lines, leaving more width for Playlist and Destination.
Inspection also found
left-aligned Length and File Size columns in Review Ambiguous Matches.
Both columns now use the standard numeric alignment and size to the
heading or widest formatted value. Descriptive columns, including
Relative Path, share the remaining width.
Missing and unresolved song lists contain text columns, and the name
conflict dialog presents counts in prose.

Firefox regression coverage checks compact column widths at 900, 1024,
1280, and 1440 CSS pixels with long names and paths, all four action
labels, and large displayed values. Screenshots at 900 and 1440 CSS
pixels cover both the stress fixture and a disposable representation of
the 961-song production review.

The owner and architect reviewed all four v49 screenshots and formally
accepted the presentation of Review Playlist Import and Review Ambiguous
Matches with zero outstanding presentation defects. The full Firefox
portable playlist workflow and responsive layout checks passed on Firefox
155.0 with Playwright 1.56.0. All 29 targeted Administration asset and
portable playlist Python tests passed. The validated 961-song JSON
retained its checksum.

### First production application upgrade on Steve

The upgrade used clean master at `09075cb`. The fresh WST 0.3.0 wheel
contained Administration v49 and was verified against committed source.
The offline bundle contained 58 hash-locked dependency wheels. A
disposable offline installation passed the dependency check, served v49
over HTTP, and completed two start and graceful shutdown cycles with an
unchanged disposable database checksum.

The owner stopped WST, verified a SQLite backup, retained the prior
virtual environment at `/opt/wst/venv.previous`, and installed offline
into a fresh `/opt/wst/venv`. The installed package passed the dependency
check and verified WST 0.3.0, Administration v49, and the existing
CPython 3.14.10 runtime. Checksums for the production database, backup,
environment file, systemd unit, and fstab matched across installation.
The upgrade required no migration, initialization, or catalog rebuild.
The runtime, production configuration, SSD safeguards, and automount
were preserved. Steve serves Administration v49 and WST is running
with boot enablement disabled.

The retained backup is
`/var/backups/wst/pre-g2-update.mOJEZg/wst.sqlite3` at `0600 root:root`.
Its verified SHA-256 is
`e4a22baf142061eeefa48f8f48eeda47994ba4b4e5e33605ddcaaac84557e706`.
The retained environment contains Administration v46. For package
rollback, stop WST, move the replacement environment aside, and
restore the retained environment to `/opt/wst/venv` before starting
it. Its entry points embed that absolute path. Keep the production
database and verified backup in place. See the
[application update and rollback procedure](docs/development.md#update-or-roll-back-the-application).

### Accepted physical import and final verification

The owner imported **WST Carol and Jamie** through Administration v49.
Physical acceptance screenshots showed one new playlist, 961
automatically matched references, zero missing songs or unresolved
ambiguous matches, and successful completion in 0.056 seconds. The
saved playlist showed 961 direct songs, zero direct child playlists,
and 961 unique resolved songs. The architect accepted the physical
results.

Read-only verification resolved every normalized artist/title reference
in the corrected JSON to exactly one production track. The resulting
set of 961 track IDs exactly matched the saved direct membership set
and resolved track set. The original inventory and corrected import JSON
retained their verified checksums and remain outside the repository.

The owner's final privileged verification confirmed revision
`0001_wst_production_baseline`, SQLite integrity, and foreign-key
consistency. Production contains 5,183 tracks, zero Catalog Problems,
one playlist, 961 unique direct memberships, zero playlist inclusions,
and zero completed games. Catalog rows, playback preferences, and
scoring configuration exactly match the verified pre-upgrade backup.
Backup permissions and checksum were verified again.

### G2 and Assignment G closeout

**Accepted and closed.** The architect formally accepted G2 and
Assignment G with zero outstanding approved requirements or defects.
Assignment H has not begun.

### Agreed v1.0.0 release strategy

Complete the remaining planned acceptance requirements, then release and
deploy `v1.0.0-rc.1`. Begin an open-ended owner production evaluation
period with no predetermined duration. Maintain a feature freeze during
evaluation while permitting defect corrections, usability corrections,
and minor presentation refinements. Issue additional release candidates
as needed. Release `v1.0.0` after explicit acceptance by both the owner
and architect. Defer genuinely new functionality until after `v1.0.0`.

## Assignment H — Production acceptance and release candidate

The owner and architect approved the execution plan below. Assignments A
through G remain closed. H began from clean master at
`01b7a5fe541420909d31ba8fd75498c598eecc30`.

### Approved release and deployment decisions

- Keep WST disabled at boot on Steve and retain
  `http://steve.local:8000/` as the public invitation URL.
- Verify the actual Invite Players workflow in H4, including camera
  scanning and contestant joining from an owner device.
- Play scored physical acceptance games on a disposable copy of the
  production database. Reserve production game history for genuine owner
  use.
- H4 may use the H5 candidate installation with a temporary database
  override if it provides equivalent isolation, safeguards, and rollback.
  Before H4, verify that the production database is protected from the test
  service and that the immediate predecessor environment and backup are
  available for rollback. Verify the effective scratch database path before
  any scored game. For H5, stop the service, remove the temporary override,
  and verify the effective production path before cutover. Use a separate
  staging installation if equivalent safeguards cannot be established.
- Additional independent auditing and filesystem power-loss durability
  testing are outside the H gate unless new evidence warrants review.
- Use Git tag `v1.0.0-rc.1` and Python package version `1.0.0rc1`.
  Follow the established release publication practice, including an
  annotated tag and verification on origin.

### Approved execution sequence

1. **H1 — Scope and QR disposition.** Record the approved decisions and
   distinguish expected behavior in the A2b fixture from configured LAN
   behavior. Leave the physical invitation workflow for H4.
2. **H2 — Integrated regression.** Run the full Python and JavaScript
   suites and all 13 documented Firefox runners on disposable fixtures.
   Check lint, formatting, lockfile, and Git whitespace. Record the
   source revision, actual counts, browser and automation tool versions,
   and any infrastructure failures. Refer new defects to the architect
   before application changes.
3. **H3 — Release preparation.** Prepare version metadata, lockfile and
   release documentation, including compatibility, known limitations,
   upgrade and rollback. Build the sdist, wheel and hash-locked offline
   bundle from the reviewed release commit. Verify clean installation,
   packaged resources, the initializer and installed service on disposable
   data. Record artifact checksums and reuse the verified bundle.
4. **H4 — Owner candidate acceptance.** Review both roles on representative
   LAN devices. Scan the QR and join as a contestant. Use the imported
   WST Carol and Jamie playlist in a scored game on the disposable copy.
   Verify audible playback, buzz, reveal, scoring, completion and the
   corresponding archive, plus one representative Administration preview.
   Record devices, actual browser versions, build and outcomes. Carry
   forward the accepted import, maintenance and sound evidence unless a
   candidate change or finding calls for a focused repeat.
5. **H5 — Release, production cutover and evaluation.** After candidate
   approval, publish the annotated RC tag and release through the
   established process. Schedule a graceful stop and verify a stopped
   SQLite backup and the immediate predecessor environment. Install or
   cut over the verified bundle, preserving the production database,
   configuration and SSD safeguards. Verify versions, service identity,
   mount and database settings, journal, LAN access, graceful restart and
   persistence. Use the documented rollback if needed. Successful
   cutover starts the open-ended owner evaluation under the feature freeze.

Earlier acceptance remains applicable to the A and B presentation work,
C real-device sounds, D and E audit and initializer work, F storage and
service operation, and G production catalog and 961-song playlist import.
H adds one integrated candidate game, a real invitation scan, and RC
package and cutover verification. Further RCs may deliver defect fixes,
usability corrections or minor presentation refinements. Final v1.0.0
requires explicit owner and architect acceptance. New functionality
remains deferred until after v1.0.0.

### H1 — Invite Players disposition

The A2b visual review launched the server on loopback without
`WST_PUBLIC_URL`. An unset or blank value produces an empty invite
address and QR source. The connected Songmaster sees a disabled Invite
Players button with a configuration hint. The bind address and public
invitation address are separate settings. The application uses the
normalized configured address when generating both the displayed URL
and the QR image.

On the source baseline, a focused automated check used two live loopback
servers with disposable databases and launched Firefox 155.0 with
Playwright 1.56.0. In a connected Songmaster lobby, the blank configuration
disabled the button and showed the configuration hint. Setting
`WST_PUBLIC_URL=http://steve.local:8000/` enabled the button, opened the
dialog, displayed the configured address and loaded the server-generated
image. The Python production web tests independently compare the QR
encoding with the displayed URL. The A2b observation is expected
configuration behavior. H4 retains physical camera scanning, LAN
reachability via the scanned address, and contestant joining.

### H2 — Integrated automated verification

The source baseline was `01b7a5fe541420909d31ba8fd75498c598eecc30`,
with only this Assignment H documentation edited during the run.
Application tests and browser runners used disposable SQLite databases
and synthetic media. The first sandboxed runs encountered denied
loopback socket creation. The full Python and Firefox runs were restarted
with loopback access. The JavaScript suite and static checks ran locally.

| Check | Result |
|---|---|
| Python, CPython 3.14.10 and pytest 9.2.0 | 1,360 passed. The F2a baseline at `869258c` was 1,330. F2b added 18 safe-removal helper cases and G2 added 12 Android inventory converter cases. No collected cases were removed. |
| JavaScript, Node.js 22.23.3 | 145 passed across 18 files, matching the F2a count. |
| Ruff 0.17.3 lint | Passed. |
| Ruff 0.17.3 formatting | Check reported 73 files requiring formatting versus 72 at F2a using the same Ruff version. The additional file is `tests/browser/run_portable_playlist_regressions.py`, changed in G2. No formatting changes were made. |
| Dependency lockfile, uv 0.13.6 | Offline locked check passed with 67 resolved packages. |
| Git whitespace | Working-tree and index checks passed. |
| Firefox browser regression runners | All 13 passed, matching the F2a suite count. Every runner reported launched Firefox 155.0 with Playwright 1.56.0. |

Passing runners covered Administration, Audio Lifecycle, Catalog Mutations,
Catalog Problems, Catalog Rebuild, Catalog Songs, Game History, Live
Lifecycle, Playback and Scoring, Playlist Sort, Portable Playlists,
Presentation Sort, and Production UI. Administration emitted the previously
recorded Playwright `Target closed` teardown warning and exited successfully.
The preexisting local uv cache was read-only under the sandbox. The offline
lockfile check passed using a temporary cache. No application defects were
discovered.

### H1 and H2 architect acceptance and closeout

The architect accepted the H1 QR disposition and the H2 integrated
functional regression results. The physical invitation scan and contestant
join remain H4 acceptance checks.

The architect approved formatting only
`tests/browser/run_portable_playlist_regressions.py`. Review of the diff
and matching Python syntax trees, including type comments, verified a
formatting-only change. The targeted Portable Playlists runner passed
against a disposable fixture in launched Firefox 155.0 with Playwright
1.56.0. Ruff 0.17.3 repository-wide lint and the targeted formatting
check passed. The repository-wide formatting check reported the same
72 files as the F2a baseline. The pre-existing formatting debt is
deferred until after v1.0.0.

**H1 and H2 are accepted and formally closed.** The integrated results
above remain the accepted baseline. The targeted rerun verifies the
formatting correction.

### H3a — Release source preparation

Prepared for architect review from clean master at
`4865466ba0669030a656289389f64c60dc3c3a6a`. The candidate is
`v1.0.0-rc.1` with Python package version `1.0.0rc1`. The project version
is the only dependency lockfile change. Candidate release notes cover
changes since the published v0.3.0, readiness, installation, database
compatibility, upgrade, rollback, and known limitations. The published
v0.3.0 release record remains available.
[Candidate release notes](docs/release-notes-v1.0.0-rc.1.md)

Candidate revisions are Administration and standalone preview v49,
Production v33, Audio Test entry point v6, sound assets v2, and Alembic
`0001_wst_production_baseline`. Steve's G2 installation already uses that
schema. The published v0.3.0 database at `0012_scoring_snapshots` belongs
to the retired developmental chain.

The offline locked check passed with 67 resolved packages. A disposable
editable installation used the existing G2 wheelhouse for the 58 runtime
dependencies, verified against the lockfile hashes, because the local uv
cache lacked a locked wheel. The dependency check passed. Package and
lock metadata, FastAPI application version, and HTTP OpenAPI agreed on
`1.0.0rc1`. A disposable initialized SQLite database matched the Alembic
head and passed integrity and foreign-key checks. Asset responses matched
the recorded revisions, and all five WAVs were served. All 67 focused
Production Web, Administration Web, and database initialization tests
passed with local socket access. The accepted H2 counts remain the
integrated baseline. The 72-file formatting debt remains deferred.

H3b follows architect approval and a clean release source commit. Build
the sdist, wheel, and hash-locked offline bundle from that exact commit.
Verify the installed wheel and service with disposable fixtures, record
the source revision and artifact checksums, and retain the verified bundle
for later acceptance and cutover. The agreed open-ended evaluation and
feature freeze continue to govern the release.

### H3b — Candidate artifact acceptance

The architect formally accepted the local v1.0.0-rc.1 artifacts built
from clean master at `ba05022cddff4719cc2ddf14e0c375561a886f5c`.
The sdist, wheel and hash-locked Linux x86-64 offline bundle were verified.
The wheel was installed outside the source checkout using the extracted
bundle. The installed initializer, OpenAPI, assets, and two startup and
graceful shutdown cycles passed on disposable fixtures.

**H3 is formally closed.**

### H4 — Owner physical acceptance

**Accepted by the owner and architect. H4 is formally closed.** Steve ran the installed
candidate from `ba05022cddff4719cc2ddf14e0c375561a886f5c`. The Songmaster
used Firefox 161.0.1 (64-bit) on Steve. The contestant used Firefox 160.0.1
on a Google Pixel 6 Pro. LAN connectivity and OpenAPI version
`1.0.0rc1` were verified. Invite Players displayed the QR code, which the
owner scanned and used to join as the contestant.

The owner completed a six-round game using **WST Carol and Jamie**.
Music was audible, buzzing and scoring worked, and the winner's cheer
played. The archive agreed exactly with the played rounds and scores.
Administration song preview worked, and catalog maintenance controls
were available. The owner reported zero functional or presentation defects.

Acceptance used `/var/lib/wst/h4-rc1.ar7ShD/wst.sqlite3` under the H4
service override. The verified stopped production backup is
`/var/backups/wst/pre-rc1-h4.SaMx9O/wst.sqlite3`. The immediate rollback
environment is `/opt/wst/venv.pre-rc1-0.3.0-v49`. The older
`/opt/wst/venv.previous` remains available.

A follow-up unprivileged check on Steve confirmed the service was active
and disabled at boot, the H4 drop-in and scratch write path were still
effective, the expected SSD UUID was mounted, and the installed package
and LAN OpenAPI both reported `1.0.0rc1` before the H5 cutover.

### H5 — Production cutover

**Accepted by the owner and architect. H5 is formally closed.** Steve
reused the verified `1.0.0rc1` installation built from
`ba05022cddff4719cc2ddf14e0c375561a886f5c` and switched it to the
permanent production database. The owner verified graceful H4 shutdown,
matching production database and backup checksums, removal of the H4
overrides, and unchanged permanent configuration. Two production starts
and a graceful shutdown passed. The production service used the expected
database path and service identity with read-only SSD access. WST was
active and disabled at boot, with final PID `252888`. On a Pixel 6 Pro
using Firefox 160.0.1, the owner confirmed the game page and OpenAPI
version `1.0.0rc1` over the LAN.

The H4 acceptance materials are retained at
`/var/lib/wst/h4-rc1-retired.UF5ZAx`. The verified production backup is
`/var/backups/wst/pre-rc1-h4.SaMx9O/wst.sqlite3`. The immediate
application rollback environment is
`/opt/wst/venv.pre-rc1-0.3.0-v49`. The older
`/opt/wst/venv.previous` remains available.

### Assignment H closeout and RC evaluation

**Assignment H is formally closed with zero outstanding approved
requirements or defects.** The accepted v1.0.0-rc.1 candidate entered
open-ended owner production evaluation on **December 17, 2026**, with no
predetermined duration. The agreed feature freeze permits defect and
usability corrections and minor presentation refinements. Further RCs
may be issued as needed. New functionality and the existing 72-file
formatting debt remain deferred until after v1.0.0. Final v1.0.0 remains
pending explicit acceptance by both the owner and architect.

When created, the annotated `v1.0.0-rc.1` tag must point to the exact
verified artifact source commit
`ba05022cddff4719cc2ddf14e0c375561a886f5c`. This documentation-only
closeout will be recorded in a separate commit.

## WST-M01 and M02 — Production migration to wxclock

Charlie accepted the read-only M01 investigation. M02 authorizes source
verification and documentation only. The [migration plan](docs/production-migration.md)
governs subsequent assignments and supersedes preliminary M01 proposals.
Keep the accepted RC1 release, dedicated system service and private runtime.
Use a manually refreshed local music mirror on wxclock. SQLite and gameplay
remain independent of NAS availability. Preserve the database intact,
including song identities, playlist composition and completed games.

Live inspection found Steve enabled at boot after the H5 closeout. Preserve
that state until final wxclock acceptance. Then disable automatic startup
on Steve while retaining manual travel operation, the SSD and the independent
database. No database synchronization is planned. Defer all OTT follow-ups
until WST migration is complete.

## WST-M03 — wxclock infrastructure preparation

Charlie approved M03 and the staged local mirror design in principle.
The M02 documentation checkpoint is `5c44c780537d9213bba34716d5b1447522245bcc`.
The [installation and acceptance record](docs/wxclock-m03.md) covers the
private runtime, dedicated system service, independent port filter, LAN and
Tailscale checks, shutdown and cleanup. No production data was transferred.
The target has no production database and its music directory is empty.
The independent firewall loader is enabled. The WST application is disabled.
Shared-user authorization, physical QR join and reboot remain acceptance
items. Charlie subsequently authorized M04.

## WST-M04 — Local music mirror

Charlie accepted M03. The documentation checkpoint is
`c08548275aaffea2d951cc1d262a5d89209ab95c`.
M04 introduced a separate publisher and startup inventory condition.
DBX-02 supersedes that design. DBX-04 completed the
[wxclock transition](docs/wxclock-music.md#transition-wxclock).

The initial publication on December 21, 2026 matched all 5,183 M02
recordings, 596 directories and 45,974,022,371 audio bytes. All 80
synchronization tests passed. With the NAS masked, a disposable fixture
resolved the 961-song selection with zero exclusions and Firefox 155
played one recording per directory with audio output muted. Physical
listening and broader owner acceptance remain outstanding. The
[M04 acceptance evidence](docs/wxclock-music.md#m04-acceptance-evidence)
records the timings and limits. Wxclock WST is stopped and disabled
with no permanent database. Charlie subsequently authorized M05.

## WST-M05 — Automated backup and restoration

Charlie accepted M04. Its implementation, documentation and tests are
checkpointed in `1b18d2785d3952af6f1df33ced3f47d30e733bc2`.
Wxclock has independent local SQLite backup and NAS replication
jobs. Retain ten successful dates at each tier and pin pending copies.
Keep two distinct accepted deployment generations as they become
available. The music mirror remains outside those archives.

## WST-M05A — Key-independent recovery

Charlie explicitly rejected encryption of database backups. He prefers
straightforward restoration without the risk of losing a key. Inspection
found no live credentials or private keys in the RC1 deployment package.
Both classes now use identical unencrypted packages locally and on the
NAS, with a manifest and checksums. Read access exposes their contents.
Review future deployment inputs for secrets before capture.

The [recovery runbook](docs/wxclock-recovery.md) documents operation,
capacity limits, isolated restoration and the approval boundary for
any production replacement. The [M05A evidence](docs/wxclock-m05.md)
records retention, recovery, offline reconstruction and game acceptance
with disposable data. At M05A handoff Steve was primary. Wxclock WST
and both backup timers were stopped and disabled. Its production database
was absent.
Charlie accepted M05 and M05A and authorized M06.

## WST-M06 — Database migration rehearsal

The accepted backup checkpoint is `c405374573cf797149f764a3ea5edf71398b70e1`.
The [rehearsal record](docs/wxclock-m06.md) documents the December 21
online snapshot, protected copies, full comparison and M07 controls.
All 17 tables and M02 identity groups matched. RC1 served LAN and
Tailscale requests without changing either wxclock file. All 961
playlist members passed preparation in three runs, with a median of
0.5083 seconds. Steve's live game remained on Steve. Wxclock retains
the pristine and working databases outside production storage. WST
and both backup timers were stopped and disabled at M06 handoff. The
[standalone extractor](docs/wxclock-recovery.md#independent-restoration)
passed database and deployment tests without an installed WST utility.

## WST-M07 — Integrated readiness acceptance

Charlie accepted M06 at checkpoint `0b88b3eaffb5c55438d87248774376965607c7c4`
and authorized rehearsal testing. The [M07 record](docs/wxclock-m07.md)
covers Firefox gameplay, administration, network boundaries, local audio,
backup recovery, reboot and owner checks. Only the working copy contains
rehearsal games. After Charlie finished, the temporary rehearsal unit
was removed. At M07 handoff wxclock WST and both permanent backup timers
were stopped and disabled. Its production database was absent.
Charlie accepted M07 and confirmed simultaneous audible playback on
Steve and his Pixel. Physical QR scanning moved to M08. Defer external
shared and denied Tailscale identities until suitable testers are available.

## WST-M08 — Production cutover accepted

The [cutover record](docs/wxclock-m08.md) contains the verification
digests, recovery generations, permanent reboot results and owner
acceptance. Use <http://wxclock.local:8000/> on the LAN, with
<http://192.168.1.49:8000/> as fallback, or <http://100.126.165.88:8000/>
over authorized Tailscale. Administration is unauthenticated.

The fresh online snapshot retained all 5,183 recordings, 961 playlist
members and the 79-round archive. Charlie verified the playlist, history
and QR landing page and explicitly accepted production. WST and both
backup timers start automatically on wxclock. Local and NAS restores
passed. No release increment was made. Steve's automatic startup was
disabled only after acceptance. See [subsequent retirement](docs/wst-dbx05.md).
Keep the databases independent. No synchronization or merging is authorized.

## WST-P02 — Database-only playlist preparation

Charlie reported a 29-second first selection of the 961-song playlist after
the M07 reboot. RC1 timings and the limits of the cold-cache evidence remain
in the [M07 record](docs/wxclock-m07.md). WST-P01 confirmed synchronous
per-recording inspection. WST-P02 supersedes the RC1 live inspection and
duration rules for development builds (Section 60.3).

Charlie accepted P02 automated and physical evaluation on December 21.
All 1,437 Python tests, 146 JavaScript tests and 13 Firefox runners passed.
On Steve, the original 961-song playlist and a 10-song test playlist felt
equally immediate. Several songs played successfully, including with Steve
and Pixel connected. Switching output to Pixel, detecting its browser
disconnect and returning audio to Steve all worked normally. Only the
disposable database contained the extra playlist. The evaluation instance
on 8022 was stopped and removed. Its database passed integrity and foreign
key checks before disposal. No evaluation data was published.

The standalone “Preparing playlist…” enhancement is withdrawn. Keep local
pending-command suppression, authoritative projections and reconnect recovery.

## WST-P03 — v1.0.0-rc.2 release and deployment

Charlie accepted the wxclock production smoke test. The annotated release
tag identifies `f55c77d43b4abe4f692338e9885965030023e7c5`, the source
of the verified wheel installed on both hosts. The separate recovery
commit `c42f73a667da5eef7001297d4b24b9c32fb7e198` verifies both RCs.
The full suite passed 1,439 Python tests, including 32 backup tests,
and 146 JavaScript cases. The installed wheel also passed 1,439 Python
tests. All 13 Firefox runners passed during P02.

Wxclock's first live 961-song WebSocket selection took 67.51 ms. The median
of five was 63.68 ms. No reboot was requested. The existing production
schema, runtime, dependency pins, music, service policy and timers remain.
Steve's independent travel installation is stopped and disabled. The
[release record](docs/wst-p03.md) contains deployment checks, the NAS
reconstruction exercise, database preservation evidence and both retained
deployment identities. The v1.0.0 evaluation continues.

## Deferred work after production migration

### OTT operations

After WST migration, correct the stale firewall interface and LAN
address, reduce local and NAS database retention to ten daily snapshots
each, and explicitly verify that OTT backups on both tiers are
unencrypted. Leave OTT unchanged during WST migration.

## WST access notifications — formally accepted December 22, 2026

Charlie formally accepted the wxclock integration after the
[physical trial and production verification](docs/notify-acceptance.md)
of build `1.0.0rc2+notify.1`. [Notify](docs/notify.md)
owns both event switches and all access exemptions. The global Tailscale
list remains empty. The original database and music were unchanged at that time.
The two retained deployments then were the notification build and RC2.
[DBX-05](docs/wst-dbx05.md) subsequently retired Steve from travel use.
