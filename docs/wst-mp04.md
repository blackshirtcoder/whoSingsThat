# MP-04 production player foundation

**Formally accepted and closed by the owner and architect December 31, 2026.**
Acceptance covers the foundation verified on Steve. Wxclock remains on
v1.0.0, schema 0004, with the separate [prototype](wst-mp03.md) unchanged.
Deployment requires later authorization.

The owner and architect approved the 30-day idle and 90-day absolute
session limits, exclusion of active sessions from backups, the 30-day
counted-play retry window and natural completion after at least 90% actual
playback for recordings shorter than the threshold. The
[product specification](music-player.md) governs behavior.

## Process and ingress

One WST worker owns the game controller, event loop, maintenance admission,
music volume and SQLAlchemy engine. The TCP application retains gameplay,
the actual socket peer, invitations, audio test, playlist summaries,
factory playback defaults, WebSocket and capability media. It has **no**
administration or player routers. Even with forged Host, forwarding headers
and a valid cookie, those APIs cannot be reached there. GET/HEAD on
`/admin` and `/admin/` return 307 to the fixed
<https://wxclock-ts.tail0ef8e2.ts.net/admin> and drop any query.
Game static delivery blocks the private files after path normalization.

[Private ingress](../src/who_sings_that/web/private.py) starts a second
ASGI route table on the same loop during WST lifespan. Only systemd's
inherited Unix socket at `/run/wst-private.sock` is accepted. Root and
members of **mp-ingress** can reach this trust boundary. Grant membership
only to the private Caddy service. Treat compromise of either service or
host root as compromise of WST. Both Uvicorn listeners disable proxy header
interpretation. Only the private app checks Caddy's exact Host and HTTPS
indicator and requires a single matching Origin for all unsafe methods,
including sign-in, logout, multipart imports and JSON writes. Keep
same-origin referrers for forms and no-referrer on the callback.

Caddy and the backend both restrict routes. No gameplay, diagnostics,
documentation, WebSocket or directory server on HTTPS. Root, denial and
authentication routes can be used before sign-in. Root forwards signed-in
listeners to the protected account landing page at `/player`. An anonymous
admin page request returns to sign-in. After sign-in choose Administration.
All admin pages, alternate static assets, preview windows, audio, APIs,
read operations, imports, exports and mutations require the explicit
administrator flag. An ordinary listener gets 403. No authentication
cookie grants a contestant identity or game media capability.

## Later installation and recovery

1. Preserve the stopped v1.0.0 database, companion files, release,
   configuration, prototype and independent rollback materials as in
   [recovery](wxclock-recovery.md). Rehearse on a private copy. Use the
   wxclock [base units](wxclock-m03.md), the new offline wheel and **new**
   hash-locked runtime wheelhouse. Keep the separate metadata provider
   and [music procedure](wxclock-music.md). Never install Steve's unit.
2. Keep [MP-02A](wst-mp02a.md) certificate renewal, exact LAN DNS override,
   MagicDNS, private IP binds and both existing firewall boundaries. No
   extra port, public access, Serve, Funnel or KOGR changes. Retain the
   [MP-02B registration](wst-mp02b.md), sole redirect URI
   `https://wxclock-ts.tail0ef8e2.ts.net/auth/callback` and outbound
   Google HTTPS. Independently secure the web client download in owner
   custody. From a trusted root terminal extract just the web object's
   client_id and client_secret to a new root-owned 0600 file
   `/etc/wst-private/google.json` in a 0700 directory. For example, with
   a private 0600 download already on the host and no shell tracing,
   use the following once. Keep the source outside the checkout and backups.

   ```sh
   install -d -m 0700 /etc/wst-private
   (umask 077
    set -C
    jq -e '.web | {client_id,client_secret} | select(.client_id and .client_secret)' \
      /root/private/google-web-client.json > /etc/wst-private/google.json)
   ```

   Verify command success before proceeding. Never print the contents.
   systemd LoadCredential supplies a private copy at service startup.
   Restore from independent custody or rotate the client secret at Google
   if lost or exposed. Replace the private file, revoke sessions and
   restart with fresh credentials. No reusable secrets in wst.conf,
   unit arguments, Caddyfile, release artifacts or either backup tier.
3. During the authorized cutover stop the prototype ingress and old
   backend and socket. Retain their files for rollback. Install
   [these nonsecret files](../deploy/wxclock/player/) as root 0644.
   Put wst-private.socket under /etc/systemd/system, 50-player.conf
   in wst.service.d and ingress.conf in mp-https.service.d **replacing**
   the drop-in requiring mp-auth.socket. Replace /etc/mp-https/Caddyfile.
   Keep the base TLS units and renewal timer. Verify units, reload systemd
   and let wst.service require its socket. Stop both WST and the socket
   for offline maintenance. Keep private ingress stopped until provisioned.
4. With a verified pre-upgrade backup and WST stopped, use the installed
   operator command as the database owner. Opening a supported older
   database upgrades it. No remote bootstrap or role editor exists.

   ```sh
   sudo -u wst /opt/wst/venv/bin/python -I -m who_sings_that.database.listeners \
     /var/lib/wst/wst.sqlite3 bootstrap
   ```

   Independently verify both addresses before entering them at the hidden
   prompts. Bootstrap requires zero listeners and commits Charlie as admin
   and Val as ordinary together. Use `list` in place of `bootstrap` to
   inspect IDs and grants privately. Start WST then mp-https. Confirm
   Charlie can administer and Val cannot, including direct calls. Check
   the old bookmark, gameplay, previews and byte ranges on LAN and tailnet.
5. In Administration → Music Player Listeners add approved Google emails,
   edit display names, revoke all devices for a listener or disable access.
   Disable revokes sessions atomically. Enabling requires fresh sign-in.
   Revocation takes effect on the next request, including the next range.
   Previously delivered audio and in-flight requests can finish. To block
   fresh sign-in, disable access. Self-disable is rejected.
6. For owner lockout or reassociation, use independent trusted owner access
   to wxclock. Stop ingress, WST and the socket. Verify the intended owner,
   UUID and replacement address out of band. Run `list`, then `recover`
   with the same command prefix. Enter the existing administrator UUID and
   verified address. This clears the old association, enables that profile
   and revokes its sessions without changing its UUID or personal data.
   Use `revoke-all` for a system-wide reset. Restart and verify fresh
   enrollment, old session denial, ordinary listener denial and retained
   settings. Never temporarily remove authentication.

## Identity and persistence

[Authlib](https://docs.authlib.org/en/stable/oauth2/client/web/starlette.html)
handles discovery, authorization code, S256 PKCE, state, nonce, signature
and ID-token validation. Require Google issuer, client audience and live
expiry. One-use browser handles select at most 64 in-memory login attempts
lasting ten minutes. Restart cancels them. First binding requires an
enabled vacant profile with the exact approved address and
[Google authority](https://developers.google.com/identity/gsi/web/guides/verify-google-id-token)
(verified Gmail or hosted account). Third-party mail without that assurance
cannot enroll. Subsequent matching uses issuer and subject, even if the
email changes. Review address ownership before enabling an unclaimed slot.

The host-only Secure, HttpOnly, SameSite=Lax cookie holds a random opaque
token for up to 90 days. Store only its SHA-256 digest. Every protected
request checks enablement, 30-day inactivity and 90-day absolute expiry.
POST /auth/start, /auth/switch and /auth/logout use same-origin forms.
Switch revokes the old session before the Google chooser. Logout affects
that browser and leaves Google signed in. No Google tokens persist.
Keep access and proxy error logging disabled, debug and tracing off, and
callback URLs, headers, HAR files and provider errors out of diagnostics.

Alembic `0005_player` adds listeners (UUID, approval, association, role,
preferences), listener_sessions, player_settings, personal_tracks and
play_receipts without rewriting existing rows. Change the single positive
integer threshold_seconds in player_settings only through a developer
maintenance change. Existing counts are never recalculated. Catalog edits
retaining track_id retain personal data. Deleting a track cascades to its
personal rows and receipts. Destructive replacement and rebuild may lose
them. No matching across identities. Gameplay and previews never credit
personal listening.

Backups remain plaintext, including emails, identifiers and listening
data. Limit NAS and local access. The system Python utility verifies the
exact schema, revision, integrity, foreign keys and per-table inventory
through 0005. Online capture deletes session digests only in the snapshot.
For any other restored copy run `revoke-all` before allowing ingress.
Verify the approved identities and roles against current owner intent
before reopening, particularly after reverting to an older allowlist.
Retain receipt data so recent retries remain safe. For rollback to 0004
restore the corresponding stopped database with its matching release.
Keep the newer file and sidecars separate. Deployment membership for
1.1.x adds the four nonsecret files above. MP-08 must register actual
artifact hashes and release ID. Historical layouts remain recognized.
Recover base TLS and Google credentials independently.

## MP-05 API contract

[MP-05](wst-mp05.md) added partial preference writes and the optional
`X-WST-Listener` precondition. A mismatch with the current session returns
401. The header cannot grant access or choose a different identity.

Use same-origin cookies and JSON under `/api/player`. No listener ID in
request bodies. A missing, expired or revoked session returns 401.
Use the internal UUID from `me` to partition browser storage. On account
change stop using the previous queue and discard pending UI responses.
IDs of recordings travel as decimal **strings** to preserve SQLite precision.

| Method and suffix | Contract |
| --- | --- |
| GET /me | id, name, administrator, threshold_seconds and preferences |
| PUT /preferences | Send all three fields. ordering is sequential, shuffle or lrh. repeat is off, all or one. skip_disliked is boolean. Returns saved object. Defaults sequential, off, true. |
| PATCH /preferences | Send one or more non-null fields from PUT. Other preferences remain unchanged. Returns all three fields. |
| GET /library | collections of eligible tracks, artists map with # and A–Z arrays, playlists with id and name. Omit unresolved graphs. |
| GET /search?q=… | Nonblank query up to 256 characters. artists contains name matches. songs contains title matches with track_id, artist and title. Debounce typing and discard stale responses. |
| GET /source?kind=artist&value=… | kind is artist, collection or playlist. URL-encode exact displayed artist or collection, or playlist ID. Returns tracks in sequential order including dislikes. Empty inventory is valid. Missing playlist returns 404, damaged graph 409. |
| GET /tracks/{id} | One current recording. Deleted or ineligible returns 404. |
| PUT /tracks/{id}/rating | Send rating as liked, disliked or unrated. Returns updated recording. |
| POST /tracks/{id}/plays | Send qualification evidence below. Returns current recording even for a successful retry. Invalid submissions return 422. |
| GET or HEAD /tracks/{id}/media | Full MP3, no URL credential. Standard byte ranges, 206 and Content-Range. Missing or inaccessible returns 404, malformed range 400, unsatisfiable 416. |

Recording fields are track_id, artist, title, duration_seconds, release_year,
sung_language, artist_country, rating, play_count and last_heard_ms.
Optional metadata and never-heard times are null. Collections use the first
directory component. Root files remain available via artist, playlist and
search. Sources use stored catalog eligibility and WST composite resolution.
Natural comparison folds case and combining marks, with numeric digit runs.
Distinct spellings remain distinct artist identities. No media path is sent.
The shared file resolver verifies containment and readability after catalog
lookup releases its connection. No database transaction spans the stream.

The player starts with `me`, then restores or builds its local queue.
Apply skip_disliked on new queues only. An explicit search song selects its
artist and overrides exclusion for that song on the first pass. Follow the
[ordering and repeat rules](music-player.md#ordering-and-queue-construction)
including null-first LRH and randomized ties. Re-resolve on Repeat All.
Do not rebuild the live queue after ratings or credits.

At qualification persist the request before sending it. Construct the body as follows.

```js
const credit = {
  occurrence: Date.now() + "." + crypto.randomUUID(),
  played_seconds: accumulatedPlayback,
  completed: naturalEnd
}
```

Keep one immutable key and qualification timestamp per occurrence, including
retries and browser restoration. Preserve accumulated playback and credit
through pauses, seeks, Previous restarts and reloads. Reset for a new queue,
navigation away and back, or a Repeat One pass. Measure only actual playback.
Normally submit at threshold. For shorter tracks require natural completion
and at least 90% of duration accumulated. The server checks reported values
against the current threshold on first credit. It cannot verify audibility.
Keep device clocks synchronized. Keys contain Unix milliseconds and a
lowercase v4 UUID. Reject over one minute ahead or over 30 days old.
Purge expired keys on new submissions. Never regenerate expired retries.
A SQLite immediate transaction serializes receipt checks, increments and
the maximum last-heard timestamp. No full event log or queue resides on
the server.

**MP-05 regression to cover.** Restore a saved occurrence more than 30 days
after qualification, once the server has pruned its receipt. Test both a
confirmed credit and a credit whose response was lost. Preserve the original
occurrence and its credit state. Resuming it must leave both play count and
last-heard unchanged. A genuinely new qualifying occurrence still counts.

## Development evidence on Steve

Started at clean `09b58e3` on December 31, 2026. The operational baseline
comes from PROJECT.md and the acceptance records. No remote inspection
or change. All SQLite files, media, mock keys, test certificates and
installation targets used here were disposable.

* CPython 3.14.10, locked uv environment. Full pytest run passed 1,485
  cases. The 66-case focused run covered administration, the private app,
  startup and backup suites. One test held a streaming response open
  during WebSocket game creation and a rating write. Zero connections
  were checked out at the stream boundary.
  Ruff and whitespace checks passed.
* Node 22.23.3 passed 152 tests. All 14 documented Firefox 155.0 runners
  passed with Playwright 1.56.0 across the run and focused reruns.
  Updated navigation assertions for Account. Fixed header wrapping, duplicate
  breadcrumb controls and short-screen scrolling. Administration exercised
  listener creation, renaming, disabling, enabling and revocation alongside
  the established editor and preview checks. It emitted the previously
  recorded Playwright `Target closed` teardown warning and exited successfully.
  Legacy workflow runners use a test-only administrator on disposable
  loopback fixtures. Authentication coverage is separate.
* Real Authlib against a mock discovery, token and signing-key service.
  Tested the PKCE verifier, invalid signatures, claims, nonce and state,
  replay, Google authority, stable binding, idle and absolute expiration,
  enablement, role enforcement, credential recovery, CSRF and forged
  backend access. Verified authenticated playlist creation, export and
  preview, independent player range requests, missing media and symlink
  escape. Concurrent retries and late credits retained correct aggregates.
* Upgraded a populated 0004 fixture with unchanged prior table digests
  except the revision. Verified local and simulated NAS capture and
  restore, identities, preferences, ratings, counts, last-heard and
  session removal. Checked prior generations and rejection of additional
  credential members. The backup verifier checks SQLite integrity and FKs.
* Two service-level runs with 5,660 synthetic eligible tracks on Steve
  measured 143–201 ms for grouped artists, 169–172 ms for folded search
  and 170–186 ms for one collection. These exclude network time. Debounce
  searches and measure on wxclock during integration.
* Built a disposable sdist and wheel at the unchanged development version.
  Installed 64 hash-verified runtime wheels and WST offline in a fresh
  environment. Checked dependencies, packaged assets, initialization and
  restart. Validated systemd units offline with executable stand-ins and
  the proposed Caddyfile with pinned Caddy 2.11.9 and a test certificate.
  Exercised a disposable copy using a loopback high port and temporary
  socket with uvloop. Verified named-host TLS, protected routes, logout,
  CSRF, unrelated route denial and absence of fixture callback code and
  cookie in proxy logs. No host configuration was installed.
* A separate Firefox 155.0 check routed only the private hostname through
  a temporary loopback proxy to the isolated Caddy process. With a synthetic
  administrator session and disposable certificate it opened the protected
  account and administration pages, added an authorized listener, signed
  out and reached the sign-in prompt. No live Google exchange. System
  Python 3.10.12 with SQLite 3.37.2 also verified the 0005 inventory.

### Integration still required

No production sign-in, listener provisioning, migration or deployment has
occurred. During authorized integration verify socket ownership and
activation with the real units, certificate renewal, LAN and tailnet access,
Google return and account switch, session persistence across service restart,
Charlie and Val privileges, revocation and an independently rehearsed owner
recovery. Rehearse migration, backup restoration and rollback with the
production deployment configuration before cutover. Evaluate browser layout
and previews with the owner. Physical device checks, including installed
Firefox playback, remain on the [roadmap](music-player.md#implementation-roadmap).
