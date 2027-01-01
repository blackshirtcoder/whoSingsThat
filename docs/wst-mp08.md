# MP-08 · Who Sings That? v1.1.0 on wxclock

**Deployed January 1, 2027 Pacific. Formally accepted and closed by Charlie
and the architect the same day. The v1.1.0 development program is complete.**
See the [release notes](release-notes-v1.1.0.md) for installation, use and limitations.

## Household access and field checks

| Destination | Access |
|---|---|
| [Music player](https://wxclock-ts.tail0ef8e2.ts.net/) | Approved Google listeners on LAN or Tailscale |
| [Administration](https://wxclock-ts.tail0ef8e2.ts.net/admin) | Charlie, including Music Player Listeners |
| [Short bookmark](http://wxclock-ts:8000/admin) | Fixed 307 to private HTTPS administration |
| [LAN game](http://wxclock.local:8000/) and [travel game](http://100.126.165.88:8000/) | No Google login |

Charlie installed the permanent production player on his Pixel and confirmed
successful operation. He installed the permanent PWA on Val’s Pixel 11,
launched it from the home-screen icon and heard recordings by Alan Jackson
and George Strait from the replacement Country collection. This completes
household playback and catalog acceptance.

A read-only query of the live wxclock database at closeout confirmed exactly
two enabled listeners with Google issuer and subject bindings. Charlie is
the sole administrator. Val has listening privileges only. This confirms
the grants independently of the phone observations. The unbound profiles
described under cutover were the initial bootstrap state.

[WST-MAINT-01](wst-maint01.md) replaced the 500 Country recordings after
cutover. The final catalog has 9,644 recordings, including 4,484 Country,
and zero catalog problems. The 5,660-track verification and backup results
below describe the deployment before maintenance. The subsequent
[playlist investigation](wst-maint02.md) found no reproducible defect.

## Earlier physical evidence and nonblocking observations

[MP-06](wst-mp06.md) covers standalone presentation, locked playback, Bluetooth,
controls, listener isolation and queue restoration. [MP-07](wst-mp07.md)
covers Charlie’s uninterrupted 15 tracks and 14 transitions over about
55 minutes with one credit each. No changes to player or PWA code.
Chrome Android locked playback remains outside acceptance. Observe
healthy-signal cellular streaming and the next actual certificate renewal.
Personal curation, genres and cross-device continuation are outside this release.

## Release identity

Started at synchronized `90b031363aab12c49fd1329633f3158cfafc2538`.
The annotated tag `v1.1.0` targets clean build source
`def73ccf53b36bdfcf6739bf712a529b3d54a7df`. Recovery pins follow in
`86c59b4` as in [REL-01](wst-rel01.md). Keep the current reader for
both releases. The tag identifies the application source.

Steve retains the release set with SHA256SUMS in `build/v1.1.0-def73cc/`.
Wxclock retains the three deployment inputs in `/root/wst-mp08/release/`.

| File | SHA-256 |
|---|---|
| whosingsthat-1.1.0-linux-x86_64-offline.tar.gz | `4415a1ae223aca18a0f700b60d64915c6b403c27c07601964c3b20704048fa10` |
| SOURCE-REVISION | `9ff2e44b91fa768143ae2fdc8b0bc118491b718ee89c4852efb44c5566cdefbc` |
| BUNDLE-SHA256SUMS | `ef6be6ce31e39551796aaeac62bb187be830a27e46a2ad21e63ccc65aed54d17` |
| whosingsthat-1.1.0-py3-none-any.whl | `e341215348fa4ac7ed146875986aac0fdc4ce128e52840b054937049f2a6dd3e` |
| whosingsthat-1.1.0.tar.gz | `80a7bebb2918700242474143f7b3ab8316aa275f676d94ce8a7bfafa1fb3efc3` |

Built offline with uv 0.13.6 from git archive, CPython 3.14.10 from the
verified previous bundle and 64 dependency wheels installed against the
locked hashes. Verified 4,162 inner sums, 139 application files against
source and 4,106 installed files against wheels, including the final wxclock
venv. Dependency checks and scratch initialization passed. Package and live
OpenAPI report 1.1.0.

## Verification

Steve passed 1,489 Python tests with loopback, 162 Node tests, Ruff,
lock and whitespace checks. The restricted first Python run stalled and
was replaced by the complete loopback run. Reused MP-07’s 14 Firefox game
and administration suites, signed Google mock tests and coexistence evidence.
The application and deployment trees match `c41f8e7`.
Reran the disposable player suite on Firefox 155 and Chromium 141 with
Playwright 1.56.0. Both passed discovery, queue restoration, controls,
credit, seeking, repeat, switching, isolation, delayed responses, damaged
storage and interruption recovery. Chromium also passed installation,
standalone launch, resume, playback, sign-out and uninstall.

On wxclock the staged release ran the private ASGI app on a copy of the
actual catalog with synthetic identities. The first harness gave maintenance
a second event loop. Sharing the game loop as in production resolved it.
Checked administrator pages, listener list, maintenance, catalog, export,
history and scoring, ordinary denial, all four collections, 13 resolved
playlists, 27 artist groups, 840 distinct artists, folded accent search,
title search, ordering preferences, rating, retry-safe play credit, isolation,
session exclusion and owner recovery. Library took 0.156 s, sources
0.013–0.263 s and two searches 0.309 and 0.352 s in that run. Authenticated
audio matched 6,929,433 original bytes and a 4,096-byte range returned 206.
No synthetic accounts, plays or games were added to production.

## Cutover and preservation

Verified the existing deployment against REL-01 and both backup tiers.
Maintenance was idle and WebSocket discovery returned no_game. Paused
timers and stopped ingress, prototype and WST. Preserved the stopped tree,
unit, environment, reader, instructions and independent SQLite backup under
`/var/backups/wst/pre-mp08/`. Kept `/opt/wst/venv.pre-mp08`.
The stopped backup SHA-256 was
`07f777cf3799c246441d3e0f55b0286b4957b45d072ca1be7d504fef7cb1b423`.

Installed the fresh venv, private socket, WST and ingress drop-ins and
Caddyfile. The stopped listener bootstrap as wst migrated 0004 to
`0005_player`. The approved addresses came directly from the protected
registration on wxclock. Verified fresh enabled Charlie administrator
and Val ordinary UUID profiles with no bindings, sessions, ratings or
plays. Only the client ID and secret went into root-only
`/etc/wst-private/google.json` via local processing. systemd delivers them
with LoadCredential. See [owner recovery and revocation](wst-mp04.md#later-installation-and-recovery).

The online and stopped 0004 logical digest was
`cc1364174adc98f9103d9a49fb0a39546eeca1ec6276b272ef94af08041fe124`.
After provisioning, startup and controlled restart the 0005 digest was
`6d17180867fd6e3ed6a1c9220a6c555bde462e90e3008965ea17314ac4f83b77`.
Two snapshot writers differed only in SQLite header bytes 96–99
(writer versions 3.46.1 and 3.53.1). All other bytes matched.
Integrity, foreign keys and all earlier table digests except the revision
marker matched, including sequences, both playback rows, scoring with
Neither −30, 10 games and 8,553 deck entries. Recomputed game hashes,
recording fingerprints and independent recursive playlist membership
passed. All 6,817 direct memberships and six inclusions survived.
All 5,660 eligible files matched size and were readable and unwritable
as wst. 5,439 recordings had all three metadata values. No catalog
problems, sync, reconciliation, media writes or metadata maintenance.

Steve verified both private IPs before and after restart and after retirement.
Firefox followed the bookmark to sign-in and fetched the standalone manifest
and three icons. Google launch returned the registered HTTPS callback,
openid and email only, state, nonce and S256. Anonymous APIs and audio were
denied. Private HTTPS excluded gameplay and docs. Gameplay HTTP excluded
admin APIs and static pages. WebSocket discovery passed on both IPs,
wxclock.local and wxclock-ts. A self-connection from wxclock to its own
LAN address timed out as expected under the 443 interface restrictions.
The route uses loopback. The socket and external LAN and Tailscale paths
worked. Firewall tables, DNS, certificate mechanism and metadata provider
were preserved. The certificate expires March 31, 2027 UTC.

WST is enabled with its required root:mp-ingress 0660 socket. The enabled
certificate timer starts private ingress. Certificate check, systemd verification
and service health passed with zero automatic restarts. Removed mp-auth units,
socket, overrides, private state, traces, environment, placeholders, old
credential copy and obsolete Caddy files. The 15 prototype bindings were
read-only and unmounted before removal. No evaluator, rollback timer or
experimental backend remains. The post-cutover journal scan found no
warnings, errors, tracebacks or 5xx responses. Historical sources and records are retained.

## Backup and recovery

The [runbook](wxclock-recovery.md#v110-and-schema-0005) covers installation,
private prerequisites and recovery. Both tiers kept ten daily dates and two
deployments with no pending replication. Local and NAS restores matched.
Verified both inner bundles, all 17 current host files against the installed
versions and three release inputs against their pins. Deployment excludes secrets. Database snapshots clear sessions
and contain private listener data in plaintext.

| Package | Whole package SHA-256 |
|---|---|
| Deployment 20270101T203528746233Z · v1.1.0 | `669b6f7eec9868b39a001886cedb65ddbca33d6c57663615501ebb15c4761a9d` |
| Deployment 20261231T080025226047Z · v1.0.0 | `4339bd1f7977f5618dc8660dffc00a9565e3159af9272bb2302b25139235e7fe` |
| Daily 2027-01-01 · 0004 | `a24a93005e21a6250dd0b4b488757a5f0fb9643d0de83449eee42757935b329b` |
| Separate mp08/2027-01-01.wst · 0005 | `f7bbad61dbef57d2b46d8385d25d9b190ff437e90860e0cba01da3edd405917c` |

The January 1 daily matched the stopped backup exactly. The old venv
opened its restored copy. The separate cutover package was verified under
`/var/backups/wst/mp08/` and `/mnt/synology01/Other/backups/WST/mp08/`.
The new venv opened the NAS extract with all 5,660 eligible tracks.
Both timers are active and enabled. Check the January 2 09:45 UTC daily
for 0005 and 09:50 replication. No future cycle is claimed.

Prefer repair forward. Returning to 0004 loses all new player data and
subsequent game, configuration or catalog changes. Preserve the newer
database and sidecars and obtain explicit owner approval before replacing
anything. Review the older unauthenticated admin exposure before reopening.
