# MP-07 integrated engineering review

**Formally closed January 1, 2027.** Charlie and the architect accepted
WST-MP-07 without reservation. The accepted baseline includes the fixes
and regressions in `c41f8e7`, the integrated review and recovery rehearsal
in `34bd269`, and the Pixel 6 Pro and restoration evidence in `a21c328`.
No release, version change, production migration or MP-08 work.

## Baseline and scope

Started on Steve at clean `84886b860b52374fef5eca62473ddffbc441c0d3`.
Verified wxclock's installed WST 1.0.0, active service, sole database file
and read-only revision `0004_deck_release_year`. Verified MP-03's Caddyfile
against Git, both private addresses, protected script and 15 audio paths.
The prototype and production WST remain independent of the test backend.
Retained Steve data and media were outside the rehearsal.

Reviewed the [specification](music-player.md), [foundation](wst-mp04.md),
[functional implementation](wst-mp05.md), [installed evaluation](wst-mp06.md),
application, migrations, backup helper, service configuration and route
tables together. No changes to interface, game, authentication or transport.

## Findings and disposition

* **Correctness, fixed.** Two tabs can restore one uncredited occurrence
  before either sees the other's storage event. The full receipt key includes
  the qualification millisecond. Before correction, concurrent submissions
  one millisecond apart with the same UUID both succeeded. The immediate
  transaction now rejects a conflicting time for that listener and UUID
  within retained receipts. Exact retries still return the aggregate.
  The new concurrent test requires one success, one rejection and one play.
* **Correctness, fixed.** A Repeat All source response could replace a
  newer ordering choice and restore stale preference or rating values.
  Selection now checks for intervening writes and repeats the read only
  when needed. Changing repeat cancels an outstanding pass. The browser
  regression holds the boundary response, changes order and checks the
  paused queue, saved mode and controls after release.
* **Limitations accepted in scope.** Browser storage can be cleared,
  blocked or damaged. Profiles shared at the OS level are not a privacy
  boundary. Playback evidence is client reported. Revocation gates the next
  request, including ranges, and cannot retract delivered bytes. Destructive
  catalog work can remove personal rows and receipts. No permanent history,
  cross-device cursor, offline cache or recording reassociation was added.
  Chrome Android lock behavior remains outside acceptance.

## Verification identity

Application and regression checkpoint
`c41f8e7aa329d3086f28a232d99e4170a5a19027`. The suites ran against this
tree on Steve. Documentation checkpoints do not change the evaluated code.
Built from a clean Git archive offline with CPython 3.14.10. The unchanged
development version alone cannot identify this build.

| Evaluation artifact | SHA-256 |
| --- | --- |
| whosingsthat-1.0.0-py3-none-any.whl | `9a6c8e902be61c09ca6cfbee2f8b9dc1b9a396f59717bd5dbdf3a9da53951783` |
| whosingsthat-1.0.0.tar.gz | `539c7cd0474fd314b19e69e6f25375be0477f71a94e7288f75b46889cc1287a2` |

* Locked export matched the cached runtime requirements. Installed the
  wheel and 64 hash-checked dependencies without an index in a fresh venv.
  Dependency checks passed. Compared packaged player files byte for byte
  and confirmed 0005, with no evaluator launcher, database or key files.
* [Development commands](development.md) passed 1,489 pytest cases and
  162 Node 22.23.3 tests. Ruff, lock and whitespace checks passed.
  Used the existing locked venv with cached Playwright 1.56.0.
* Firefox 155 and Chromium 141 passed the player scenarios with real
  disposable MP3s. Chromium installed, launched standalone, resumed,
  played, signed out and uninstalled in a disposable profile. Manifest
  identity /player, start and scope /, standard and maskable icons,
  responsive controls and protected modules passed. No service worker.
  No-store responses refresh assets on navigation. An open page may
  retain loaded code until reopened.
* All 14 established Firefox runners passed. Administration emitted
  the previously documented Playwright Target closed teardown warning.
  Coverage included game creation, playlist preparation, identity,
  reconnect and competing tabs, audio lifecycle, buzzing, scoring,
  completion and history, settings, preview, composition and portability,
  sorting, catalog editing, reconciliation and rebuild. The legacy
  workflow fixtures use their test-only administrator. See the separate
  authenticated checks below.

### Identity and ingress

Authlib's signed mock-provider tests exercised authorization code, S256
verifier, state, nonce, issuer, audience, signature, time bounds, replay,
verified authoritative address, changed email and competing subjects.
One-use attempts expire in ten minutes. A permanent listener UUID survives
recovery. Enrollment binds issuer and subject. Role changes are unavailable
to HTTP clients. Secure host-only HttpOnly Lax cookies carry opaque handles.
Checked digest-only storage, 30-day idle and 90-day absolute limits, logout,
chooser on switch, revocation, disabling, re-enabling and owner recovery.
Keep credential delivery and private logs as specified in [MP-04](wst-mp04.md).

The new test enumerates all 39 registered admin API method/path pairs.
Anonymous and ordinary sessions were denied before validation. Forging
host, proxy indicator and a valid administrator cookie on gameplay TCP
still reached no admin handler. Invalid Origin failed every unsafe method.
Separate tests covered pages, alternate static paths, account mismatch,
player assets, ranges, playlist export, preview, mutation and maintenance.
Only the private app trusts the exact host and HTTPS indicator behind
the restricted Unix socket. Membership of mp-ingress is privileged.

On the installed wheel, initialized and restarted scratch WST. Checked
the fixed 307 from http://wxclock-ts:8000/admin to
<https://wxclock-ts.tail0ef8e2.ts.net/admin>. Ran the shared lifespan
with loopback Uvicorn gameplay and Caddy 2.11.9 over a temporary Unix
socket and test certificate. Established identity and created a game over
WebSocket. In that game concurrently fetched player media, administrator
preview and history and wrote a rating. Play count stayed zero. Verified
installation access, gameplay and docs denials, CSRF, logout, no fixture
callback code or cookie in proxy logs and controlled shutdown.
Firefox through isolated Caddy added a listener as a synthetic administrator
and signed out. The fixture needed a navigation wait before interacting.
CSP rejected a test eval predicate. A local forwarding connection closed
during teardown after successful assertions.

### Player and game

Reviewed folded natural ordering, distinct stored artist names, separate
title and artist results, composite resolution, initial song override,
skip and subsequent fresh passes. Tests exercised new queues waiting for
Play, unchanged saved membership, suffix-only reorder, random ties,
Repeat Off/All/One, cancellation, removed tracks, account isolation,
lost responses, old credits and session loss. Ratings toggle one value
without moving playback. Neither previews nor gameplay create receipts.

The persistent element updates metadata before replacing its source.
Natural advancement keeps Media Session active until exhaustion or an
interrupted pass. Explicit pause cancels retries. A no-progress check
after 15 seconds retries the same recording at 2, 5 and 10 seconds.
Errors do not advance. Browser checks covered controls, seek, previous,
automatic transitions, paused resume, interruptions and warning lifetime.
Forward playing deltas exclude seeks, buffering and paused intervals.
Short tracks require natural completion and 90 percent accumulated.
Normal credit uses the database threshold. Count, receipt and maximum
last-heard commit together. The cursor retains its terminal marker through
acknowledgement and 30-day receipt expiry. The outbox retains at most
32 entries with four attempts each. A lost submission can expire.

## Migration, backup and rollback

Verified the January 1 wxclock database package against its replication
receipt and reproduced the manifest, physical checksum and logical
inventory with the repository helper. Snapshot SHA-256
`07f777cf3799c246441d3e0f55b0286b4957b45d072ca1be7d504fef7cb1b423`.
Used a 0700 scratch directory, 0600 files and synthetic credentials.
Removed the retrieved package after checking its digest again.
The rehearsal had no access to live music or the production database.

1. Opened a separate restored copy with the installed evaluation wheel.
   Integrity and foreign keys passed. All preexisting table digests except
   alembic_version matched, including 5,660 recordings, 13 playlists,
   6,817 memberships, six inclusions, maintenance and problem state, both
   playback rows, scoring, ten games, 15 participants, 8,553 historical
   deck entries, playlist and Songmaster history.
2. Confirmed an empty listener table. Provisioned fresh administrator
   and ordinary identities. Exercised binding, LRH, Repeat All, skip off,
   a 17-second developer threshold, a rating and qualifying play.
   Captured and restored a trial snapshot. Every table digest except
   sessions matched. One live session became zero in the restored copy.
   The old token failed, fresh authentication retained the ID and retry
   left one play. Recovered the administrator, verified revocation,
   fresh binding and retained rating. CLI bootstrap and refusal cases
   also passed on fixtures.
3. Opened a separate original snapshot with the retained REL-01 v1.0.0
   environment. The full 0004 logical digest matched. The newer database
   remained intact. Tests also covered simulated NAS recovery, earlier
   formats, exact deployment membership and rejecting private additions.
   No new production archive or 1.1 release hashes were registered.

## Physical evaluation and restoration

Carry forward [MP-03](wst-mp03.md) and the [MP-06 phone evidence](wst-mp06.md#evidence-for-mp-07),
including two early silent transitions of unknown cause, the corrected
Pixel 6 Pro and Pixel 11 results, standalone sign-in, independent queues,
preferences and resume. Statistics alone cannot establish audibility.

On January 1 verified both kernel filter tables, expected music volume,
private DNS resolution from Steve, certificate timer, Caddy binary and
original configuration, available space and independent SSH. A connection
from wxclock to its own LAN HTTPS address timed out as expected under
the interface rules. Steve reached both addresses with certificate validation.
No DNS, firewall, renewal, router or KOGR changes. Offline systemd
verification of copies of the actual four base units with the proposed
socket and drop-ins passed using executable stand-ins. Local netplan
permission and snapd version warnings concerned unrelated Steve units.

Rehearsed [the existing evaluator](wst-mp06.md#isolation-procedure)
including synthetic rollback and scoped Firefox cleanup. On wxclock
verified staging checksums, both Caddy configurations, runtime units,
offline dependency check, dynamic-user isolation, read-only media, private
state, root:mp-ingress 0660 socket, integrity, FKs, Charlie administrator,
Val ordinary and zero initial sessions. The 15 approved copies total
55 minutes 20 seconds. No production or prototype data import.

Armed independent rollback before switching private HTTPS at approximately
10:51 PST. Deadline January 3 at 10:51:33 PST. Steve verified both
addresses, installation assets, login initiation with account selection
and S256, invalid Origin denial, protected operations, excluded game,
docs and prototype routes and continuing v1.0.0 HTTP access. The HTTP
admin redirect belongs to the candidate only. Port 8000 continued to serve
v1.0.0 throughout.

### Pixel 6 Pro listening evidence

January 1, 2027, PST. Charlie installed the PWA with Firefox 162 on
the Pixel 6 Pro and loaded the test playlist. The evaluator had no sessions
or credits at 10:57. At 11:20 Charlie had one session, the bound
administrator identity, Sequential, Repeat Off and the standard
30-second threshold. Val had no session. The live evaluation identifier
matched the reviewed commit.

Read-only checks of the disposable database found one credit at 11:20,
three at 11:27, eight at 11:45 and 15 at 12:10:57. Every track received
one credit, with 15 distinct receipts in the expected sequence. The
first credit was at 11:19:20.406 and the last at 12:10:55.867.
For each of the 14 transitions, the difference between consecutive
qualification times exceeded the preceding track's duration by 0.30
to 1.08 seconds. Neither the evaluator nor Caddy restarted during those
checks. No extra tracking was installed.

At 12:15:04 PST there were still exactly 15 plays, one per track.
Integrity and foreign keys passed. Charlie kept the Pixel locked until
the apparent end and then confirmed “Queue finished” below the rating
controls and 15 of 15 on Listening test. Charlie reported continuous
audible playback without intervention. This confirms approximately
55 minutes of locked playback across 14 natural transitions, including
the final recording through queue exhaustion. The sustained listening
requirement passed. This does not establish the cause of the original
MP-06 interruptions.

Charlie also confirmed that Administration opened on the Pixel 6 Pro
and Music Player Listeners showed the correct administrator and listener
roles. Val's phone was not needed. Retain MP-06's physical listener
evidence and the independent API denials above.

### Cleanup and restoration

Charlie confirmed the [scoped cleanup](wst-mp06.md#procedure-used-for-the-isolated-window)
returned to sign-in, removed the evaluation app and closed the WST tabs.
Before rollback the disposable database had zero sessions, 15 plays
across 15 recordings, successful integrity checks and no FK violations.

The rollback service finished by **12:21:09 PST** on January 1.
The restored Caddyfile matched both the protected original and SHA-256
`39bf66bfa14c589fd4a9a3e84351362631eb029ac115f420cd416935878e131a`.
WST and MP-03 kept their original backend processes. Production remained
at 1.0.0 with revision `0004_deck_release_year`. Only private ingress
needed a restart.

* Steve verified the MP-03 sign-in page over LAN and Tailscale. The
  prototype script and all 15 audio endpoints required authentication.
  Evaluation API, player, manifest, cleanup and HTTPS administration
  returned 404. HTTP game and v1.0.0 administration returned 200.
* All 15 prototype mounts were read-only. The installed media handler
  returned HTTP 206 and matched 1,024 middle bytes of every original.
  The check required the service's supplementary wst group and an ASGI
  receive callback. Both corrections were confined to the test harness.
  No new phone session was used for this restoration check.
* By **12:21:52 PST** the four runtime units including the fallback timer
  were absent. Verified removal of the temporary override, staging,
  socket, runtime credential directory, application, music copies and
  state. The active ingress had only the original auth.conf drop-in.

## Readiness assessment

The reviewed application passed repository, installed-artifact, recovery
and field checks. No known release-blocking defect remains. Carry the
accepted automated results, artifact identity, recovery rehearsal and
physical evidence forward to MP-08. The operational installation and verification
of the newly versioned release belong to MP-08. Healthy-signal cellular
streaming and the next actual certificate renewal remain observations.

## Recommended MP-08 sequence after acceptance

1. Identify approved source, update version and lock, build a clean
   offline bundle and verify installed behavior again. Register the new
   release and artifact hashes in the backup helper while retaining prior
   release mappings. Verify actual units, paths, permissions, credentials,
   independent access, certificate health and both network paths.
2. Check game and maintenance activity. Preserve independent rollback
   copies of v1.0.0, prototype, configuration, base units and operator
   tools. Quiesce backup jobs and stop ingress, prototype socket/service
   and WST. Preserve the stopped database and companions and verify a
   fresh SQLite backup, schema and logical inventory.
3. Follow [MP-04 installation](wst-mp04.md#later-installation-and-recovery).
   Keep wxclock's base installation, metadata provider and real library.
   Install a fresh environment, socket, WST drop-in and Caddy configuration.
   Replace the prototype dependency drop-in. Provision root-only Google
   credentials separately. Verify units and Caddy before opening access.
4. Run the stopped owner bootstrap with verified addresses. Compare
   all prior digests, grants, integrity and FKs. Start WST with its
   required socket, then ingress. Verify actual socket activation, HTTP
   redirect, unauthenticated gameplay, both roles, Google return, ranges,
   simultaneous use, service restart, persistence and revocation.
5. Verify both backup classes locally and on NAS with isolated restores.
   A normal capture may reuse today's 0004 snapshot. Require a distinct
   verified 0005 recovery point and check the next daily generation.
   Restore timers. Retire prototype activation after verification.
   Observe future certificate renewal and healthy cellular playback.
6. On failure stop writes and preserve the newer database with companions.
   Prefer repairing forward. Follow the [rollback decision](wxclock-recovery.md#player-rollback-decision)
   before restoring any older database. Verify the matching application,
   access boundary, data and recovery capability before reopening.
