# MP-03 — Mobile playback experiment

**Accepted and closed December 31, 2026.** Charlie and the architect
accepted MP-03 and retained the [experimental player](https://wxclock-ts.tail0ef8e2.ts.net/)
on wxclock.
The [MP-02B](wst-mp02b.md) sign-in, listener IDs, cookie sessions and Unix
socket remain in service. This prototype is independent of WST 1.0.0.
No playlist edits, listening statistics, votes or shared playback state.

## Design

The [prototype files](../deploy/wxclock/mp-auth/) add a fixed queue of
15 complete Rock recordings, 3,319.6 seconds (55:20), about 127 MB. Track
numbers are positions in this experiment. Media and the generated manifest
stay on wxclock. Artist, title and duration are embedded as escaped data in
the authenticated page. A single HTML audio element loads successive MP3s
after an explicit Play. Only a normal ended event automatically selects the
next track. A premature end is treated as an interruption.

Each client has independent in-memory transport controls. The script
registers supported Media Session actions for play, pause, previous, next,
seek to, forward, backward and stop, and publishes artist, title, playback
state and position. Successful registration cannot prove which Android or
Bluetooth controls are usable. There is no wake lock or silent media.

A stall watchdog checks for 15 seconds without movement while waiting.
A delivery failure retries the same track from the last known position
after 2, 5 and 10 seconds. Going online can expedite a pending retry.
Pause cancels retries. An autoplay denial or exhausted recovery requires a
tap. A browser can defer timers or discard the page. Reloading resets the
queue. Buffered audio can outlast a brief network outage.

### Isolation

The one-time prepare_queue.py helper uses SQLite mode=ro and query_only
to select only the specified IDs and check containment, health and size.
The player never connects to the WST database. On wxclock the MP-03
systemd drop-in mounts each selected regular file read-only under
/opt/mp-auth/audio/N.mp3. Supplementary group wst permits reading the
mounted 0640 files. The service namespace still hides /srv/wst, the
production database and configuration, NAS and backup directories.
A bind mount pins the file. After a sync or replacement, stop testing and
revalidate the selection before refreshing mounts. Keep music sync and
catalog maintenance separate.

Caddy permits only the existing named-host routes, GET/HEAD /player.js,
GET/HEAD /audio/1 through /audio/15 and same-origin POST /events. Anonymous
users receive the sign-in page at root and 401 for protected requests.
The handler checks the session before each request and closes its SQLite
connection before delivery. It verifies the fixed numeric path, rejects
symlinks and compares size, inode and modification time with the manifest.
Missing or changed media returns 404. Starlette FileResponse supplies
audio/mpeg, HEAD, progressive delivery and byte ranges. There are no path
parameters for browsing, URL tokens or administrative media proxies.

### Diagnostic evidence

Events contain a sequence number, browser timestamp in milliseconds,
event kind, queue number, position in milliseconds, page visibility and
a small numeric detail. The open detail is a support bit mask in the
action order listed above, low bit first. Error detail is the media error
code. Retry detail is the attempt. The trace contains no listener identity,
song title, cookie or request URL. The browser keeps the last 256 events
under mp03-recent in local storage. Each new page starts a fresh trace.
The expandable panel shows the latest events and retries delivery on open.

Authenticated snapshots carry a random page label and browser family and
major version. The server validates types, limits each upload to 48 KiB,
ignores older snapshots and keeps the eight latest runs in
/var/lib/mp-auth/traces. Hidden does not distinguish a locked screen from
a background tab. Confirm lock and audibility with the listener. Event
gaps measure callback timing, not acoustic silence. From Steve run

```sh
ssh wxclock 'sudo -n /usr/bin/python3 -IB -' < deploy/wxclock/mp-auth/trace_summary.py
```

Keep only useful aggregate outcomes in this record. Traces can be removed
independently of the listener database and are outside WST backup membership.

## Automated verification

- All 25 authentication and media checks passed with generated data and
  throwaway SQLite databases. Tests covered byte accuracy, suffix and open
  ranges, HEAD, malformed and unsatisfiable ranges, anonymous and disabled
  listeners, traversal, symlink, deletion, replacement and trace bounds.
- Chromium 141.0.7390.37 and Firefox 155.0 on Steve each played four
  short FFmpeg fixtures through three automatic transitions on loopback
  HTTPS with Playwright 1.56.0. Both passed scrubbing, pause, navigation,
  independent clients, missing next track, simulated network error and
  position recovery, denied play and manual retry. With the browser context
  offline, Next failed to load and diagnostics were pending. Restoring the
  network recovered the selected track and uploaded the missing evidence.
  A separate stale offline indication cleared on loaded metadata. Tests
  used a temporary certificate, synthetic sessions and no external accounts.
- On wxclock a disposable authenticated instance in the worker mount
  namespace verified all 15 full responses (126,962,100 bytes) and matching
  middle ranges. It could not read the original music tree or WST database
  or write any mount. Both live addresses verified TLS, Google redirects,
  callback denial, protected media and range denial, route limits and
  blocked WST routes. The original two identities and three sessions
  remained intact. WST, OTT, tailscaled, firewall and certificate maintenance
  remained operational. WST reported version 1.0.0 and schema 0004.
- The WST backup helper matches the repository version. No changes were
  made to WST packaging, DNS, router, KOGR or unrelated services.
- After the status change, the installed scripts, template and Caddyfile
  matched the local files. Authentication and route denials passed on
  both addresses. WST and OTT returned HTTP 200 over LAN and Tailscale.

On Steve use a disposable Python 3.14 environment with the MP-02B pinned
runtime, pytest 9.2.0 and Playwright 1.56.0. Keep the existing WST environment
unchanged. Install browser executables separately as in [development](development.md).
From the repository root, with that disposable environment active, run

```sh
python -B -m pytest -c /dev/null deploy/wxclock/mp-auth/{proof_checks,media_checks}.py -q -p no:cacheprovider
WST_TEST_FIREFOX="$HOME/.cache/ms-playwright/firefox-1543/firefox/firefox" python -B deploy/wxclock/mp-auth/browser_checks.py
.venv/bin/ruff check deploy/wxclock/mp-auth
node --check deploy/wxclock/mp-auth/player.js
```

## Field evidence and decision

Charlie confirmed Android 17 on both phones. Browser versions below are
the reported major versions. Tests ran on December 31, 2026.

| Phone | Browser | Physical result |
| --- | --- | --- |
| Pixel 6 Pro | Firefox 162 | Full queue passed, including 13 transitions while locked |
| Pixel 6 Pro | Chrome 156 | Both attempted locked transitions stalled until unlock |
| Pixel 11 | Firefox 161 | Independent LAN playback and one locked transition passed |

### Pixel 6 Pro, first listening run — December 31, 2026

The trace identified Firefox 162. Charlie reported hearing Journey
finish and ELO start automatically and locking the phone during ELO.
First playing was at 17:20:02 UTC. The page became hidden at 17:23:27
and stayed hidden through the end of track 15 at 18:15:29. That is
55:27 of elapsed playback and 52:02 hidden. All 15 tracks emitted
playing and ended in order. All 14 automatic selections led to playing,
13 with the page hidden. The end-to-playing intervals ranged from
130 to 329 ms. The 14 waiting events accompanied track changes. No pause,
stall, retry, rejection, error or manual navigation appeared during playback.
The final snapshot after unlock confirmed queue completion at 18:15:29
while still hidden. Charlie confirmed uninterrupted audible playback and
the finished message in Firefox. This passes the fundamental locked-screen
gate in Firefox. Chrome was originally planned as the reference browser.

### Pixel 6 Pro, Chrome 156 comparison — December 31, 2026

Charlie repeated the test in Chrome on the same phone. Journey to ELO
worked in the foreground (257 ms). He locked the phone during ELO.
He reported silence at the next transition, then heard Bananarama when
he unlocked the phone without touching Play. He locked it again and
confirmed Def Leppard also started only after he unlocked the phone,
again without tapping Play. He then paused Chrome.

| Transition | Ended, UTC | Time to automatic selection | Time to playing | Playing after page became visible |
| --- | --- | --- | --- | --- |
| 2 → 3 | 18:37:05 | 11 ms | 92.5 s | 211 ms |
| 3 → 4 | 18:42:26 | 29 ms | 65.3 s | 3.9 s |

Both attempts reached play, waiting and stalled while hidden at position
zero. Neither showed a rejected play, media error, offline event or explicit
freeze. Both retries were delayed well beyond the nominal stall timeout.
For the second transition the isolated worker's aggregate read count and
trace file did not advance between the last progress report and unlock.
Multi-megabyte reads resumed around unlock. This is indirect evidence of
delayed delivery. Request logging stayed disabled.

The queue advanced correctly. Chrome on this phone failed to sustain new
loads in the background. The exact browser, power or network cause is
unresolved. [Chrome's lifecycle documentation](https://developer.chrome.com/docs/web-platform/page-lifecycle-api)
describes suspended tasks, but these observations cannot establish a
specific OS policy. A freeze event appeared later, after manual pause
and switching apps. The comparison stopped after two reproductions.

### Pixel 6 Pro, Firefox 162 controls — December 31, 2026

Charlie scrubbed Journey to 2:00. Android's notification card displayed
the title and artist and followed the transition to ELO. Audio continued
in Settings. Notification Pause and Play worked at 0:51, then Next started
Bananarama. On the lock screen Pause and Play worked at 0:46 with the
page hidden. Charlie confirmed the controls and the trace matched.
A second lock-screen pause at 1:33 lasted 5:12. Playback stayed paused
until Charlie tapped Play, then resumed audibly at 1:33 while still hidden.
The next automatic transition to Def Leppard also completed while hidden.

Sony WF-1000XM5 Bluetooth earbuds carried audio. Pause, Play, double-tap
Next to Eurythmics and triple-tap Previous to Def Leppard all worked with
Firefox hidden. The last gesture actually selected the preceding recording.
See [Sony's playback gestures](https://helpguide.sony.net/mdr/2963/v1/en/contents/TP1000779848.html).

### Firefox connectivity

Charlie disabled Wi-Fi and cellular data, selected track 5 while offline
and restored Wi-Fi then cellular. Firefox recorded Next at 19:02:13 UTC,
stalled at 19:02:16 and playing at 19:02:28. Eurythmics started without a
manual retry, automatic reload or skip. This tested a fresh request during
an outage. Mid-track recovery from a forced media error was tested on Steve.

The offline warning persisted while the new track played. Charlie's local
panel showed the events. The server caught up when Firefox reported online
at 19:08:51, over six minutes after audio resumed. Heart then started
normally. Treat network events as advisory. Updated player.js to clear the
warning on new media metadata or a successful current snapshot. Routine
uploads have a 12-second timeout where supported. The panel distinguishes
no response from HTTP rejection. The original page retained its existing
script until reload. No playback or session logic changed.

With Tailscale connected and the updated script loaded, Charlie started
Journey on Wi-Fi and requested ELO on weak cellular service at 19:11:25
UTC. Three stalls triggered the three bounded retries. Restoring Wi-Fi
allowed ELO to start at 19:12:37 without another tap. The Tailscale HTTPS
binding carried the media transfers. Charlie confirmed the underlying
network changes. This demonstrates recovery and delivery through Tailscale.
Streaming on a healthy cellular connection and seamless handoff remain
unverified. A useful follow-up in good coverage is to request one fresh
song with Wi-Fi off and Tailscale connected, then return to Wi-Fi.

### Two phones and Pixel 11 confirmation

Val's Pixel 11 used Firefox 161 over the home LAN. Journey started at
19:17:20 UTC and the page became hidden ten seconds later. Charlie played
ELO in Firefox 162 on the Pixel 6 Pro, skipped to Venus at 19:17:43 and
paused it at 19:17:52. He heard Venus in his earbuds while Val's phone
continued Journey. At 19:20:42 it advanced automatically to ELO while
still locked. The event interval was 286 ms. The LAN and Tailscale HTTPS
bindings carried separate transfers consistent with the two traces.
Charlie confirmed audible independent playback. This was one locked
transition on Val's phone. Only Charlie's phone ran the full queue.

### Accepted decision

Firefox is the supported Android reference browser. Both listeners use
it by default. Keep one audio element, event-driven advancement, a queue
local to each client and bounded recovery with a manual retry. Chrome's
locked-screen limitation requires no remediation. Native Android application
development is no longer planned. Streaming in good cellular coverage
remains an operational follow-up and does not block acceptance.

One long run cannot establish reliability across browser upgrades,
aggressive power saving, long pauses or browser eviction. Repeat a locked
queue after substantial player or browser changes.

### v1.1.0 PWA requirement

The player must be installable as a progressive web app (PWA) from
Firefox on Android. Tapping its home-screen icon must open the player
in standalone mode without the ordinary browser address or navigation
bars. Offline music caching is not required.

MP-03 verified playback in browser tabs. During v1.1.0 development,
install the PWA on Android and verify launch from the icon, Google
sign-in and return to the player, session reuse after closing and
reopening, and authenticated playback. Confirm successive full tracks
advance with the screen locked and in the background, and check Android
media controls in the installed app.

## Installation and rollback

Start from the verified [MP-02B installation](wst-mp02b.md). Keep its
Caddyfile and app.py under /opt/mp-auth/mp02b (root 0700, files 0600).
Do not overwrite the MP-02A recovery copy. On wxclock run the reviewed
prepare_queue.py as wst in a new private scratch directory. Review its
output before installing as root. Install queue.json with app.py, playback.py,
player.html and player.js into /opt/mp-auth as root 0644. Create the
root-owned audio directory there (0755). Install the generated audio.conf
as root 0600 in /etc/systemd/system/mp-auth.service.d. Validate the units,
reload systemd definitions and restart only mp-auth. Validate the new
Caddyfile with the MP-02B command, install in /etc/mp-https and restart
only mp-https. Verify access on both network paths before use.

The status-only update replaced player.js atomically without a restart.
To undo just that update restore /opt/mp-auth/player.js.mp03-pre-network
as /opt/mp-auth/player.js (root 0644) and refresh the page.

To return to MP-02B, restore the saved Caddyfile and app.py with their
original 0644 modes. Restart mp-https, move only audio.conf out of the
drop-in directory, run sudo systemctl daemon-reload and restart mp-auth.
Confirm sign-in works and media paths are denied. Only after unmounting,
remove the empty audio mount placeholders, generated queue, player files
and traces if retiring the experiment. Never remove any source MP3 or
the session database. Leave the socket, certificate timer, DNS, WST and
OTT alone. Clear only mp03-recent in browser storage if needed.
