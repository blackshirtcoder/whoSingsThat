# WST v1.0.0-rc.2 release notes

Python package and OpenAPI version `1.0.0rc2`. This release corrects the
playlist preparation delay observed after the wxclock cutover.

## Playlist preparation

Selection, replacement, explicit reselection and remembered selection during
Create Game build a shuffled deck from one SQLite membership snapshot.
Direct and composite playlists use the same catalog health checks, stored
artist, title and positive finite duration. No music file or directory is
probed. The displayed count reflects catalog and duration eligibility.

Catalog maintenance establishes media health and duration. A changed file
can leave stale duration and offset information until maintenance and fresh
selection. Start Game and subsequent candidate scans check accessibility
and containment. Play Song rechecks availability. A readable corrupt file
can reach browser preparation and require Skip This Song. A missing library
can still yield a lobby deck. Start Game rejects it if no candidate is
available. Scoring, original deck positions and explicit completion are
unchanged. The separate loading notification has been withdrawn.

## Acceptance on Steve

For a representative 961-song playlist, seven-run server medians fell from
336.4 to 46.9 ms warm and from 1,349.7 to 46.5 ms after requesting eviction
of the disposable music data only. Firefox click-to-confirmation medians
fell from 362 to 77 ms and 1,330 to 63 ms respectively. These are development
measurements, not a reboot simulation. Guarded WebSocket tests prepared
961 unique tracks with an absent library and zero attempted library accesses.

P02 passed 1,437 Python tests, 146 JavaScript tests and 13 Firefox runners.
Charlie accepted physical evaluation using an isolated Steve database copy.
The 10-song and 961-song selections felt equally immediate. Playback,
joining from Pixel, moving audio between devices and disconnect detection
worked normally.

## Installation and recovery

Keep private CPython 3.14.10 and the existing locked dependencies. RC1 and
RC2 share `0001_wst_production_baseline`. No schema migration is required.
Use the [offline update procedure](development.md#update-or-roll-back-the-application)
and keep the RC1 environment for rollback. On wxclock use its existing units,
local mirror and access controls. Use the [recovery procedure](wxclock-recovery.md)
with pins for both releases. Steve remains an independent manual travel host.
