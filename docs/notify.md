# Who Sings That? access notifications

**Deployed and physically checked on wxclock, December 22, 2026.**
See the [acceptance report](notify-acceptance.md). Steve remains the
independent [RC2 travel installation](wst-p03.md). The notify repository
owns policy, the CLI and delivery.

## Behavior and configuration

On wxclock, edit the two Boolean entries under `[sources.wst.events]` in
`/etc/notify/sources.toml`. Both default to true. Set either to false to
mute just that event, or set `enabled = false` under `[sources.wst]` to mute
both. Use notify's docs/events.md safe reload procedure, check the result
and verify its configuration backup. A reload affects new admissions only.

| Event | Successful change | Sample body |
|---|---|---|
| game_created | A Songmaster creates a lobby | New game created by Charlie. |
| player_joined | A new membership enters an existing game | Bill joined Charlie's game. |

The transport uses the exact public views immediately before and after
a serialized membership request. Creation has its own branch. Joining
requires growth of the append-only game roster. WST uses the new public
participant ID and the Songmaster just before entry, even if recovery
promotes the newcomer. Change Player qualifies when it adds a new member.
A returning browser that actually enters a different game for the first
time also creates a new membership. Reloading or reconnecting to the same
membership never qualifies. Failed requests, connection changes, song
start, buzzing, scoring, termination and closure have no publication.

The single-worker module launcher disables Uvicorn proxy headers. Use
direct connections. Do not put a forwarding proxy in front of this setup
or enable header processing on alternate launchers. The sender passes the
initiating WebSocket peer as `--peer-ip` to `/usr/local/bin/notify` with
`--source wst --event EVENT --key KEY --stdin --quiet`. The CLI verifies
Tailscale addresses. Only the broker applies LAN and exact device exemptions.
Missing or unverifiable metadata cannot exempt an event. Display names
may appear in Signal and on the lock screen. Keep browser tokens out of
the body, arguments and logs. The peer address and public IDs can be
visible in local process arguments.

The creation key is the game UUID. The join key is that UUID and the public
participant UUID separated by a colon. No-op retries enqueue nothing.
The broker suppresses repeated submissions within its configured window.
Delivery is best effort. One daemon thread handles up to 32 waiting jobs
with one two-second CLI attempt per job. No game code awaits it. Backlog
overflow, outages or shutdown can lose alerts. An unconfirmed submission
may already have been accepted. Check the WST journal for sender warnings
and notify health, recent events and queue before diagnosing silence.

With no executable at startup the sender stays off until WST restarts.
Steve needs no notify installation, group change or connection to wxclock
for [manual travel operation](development.md#operate-the-service).

## Development verification

On December 22, 2026 the working trees based on WST `88c38e6` and notify
`b1a6d77` passed 1,442 WST Python tests, 146 JavaScript cases and 80 notify
tests including a warnings-as-errors run. All 13 Firefox 155.0 runners
passed with Playwright 1.56.0. Administration again reported the known
`Target closed` teardown warning and exited successfully.
Both lint checks, Git whitespace
checks and WST's offline lock check passed. Ruff formatting passed in
notify. WST reported the same 75 files as a separate extraction of HEAD.

The WST WebSocket tests run real loopback servers on temporary databases.
They check separate initiating addresses despite spoofed headers, exact
bodies and keys, rejection, retry, cancel, disconnect, resume and reconnect.
A stalled CLI timed out and the next invocation found the executable
missing. Joining, audio preparation, playback, buzzing, reveal and score
acceptance completed while the sender was blocked. The ordinary regression
environment on steve has no installed notify CLI.

A separate stress test covered Songmaster transfer, Change Player, fresh
entry into the next game, repeated resume and CLI exit 3. With one send
stalled, all membership changes succeeded. The sender queued 32 jobs and
dropped seven excess notices before draining the backlog.

An isolated trial used WST on loopback, temporary SQLite files,
a private Unix socket, notify's actual CLI code and a simulated broker
policy with the test UID substituted for wst. No delivery worker ran.
Clients bound steve's LAN and Tailscale source addresses with contradictory
forwarding headers. Both events were LAN exempt, accepted over the Tailscale
source and suppressed on replay. An exact test pin exempted both after
local whois verification. Two jobs remained. Notify's own tests checked
the configured wst UID, unauthorized UID denial and each event switch.
These checks cover local admission. Remote routing, effective production
permissions and actual phone delivery require the following trial.

## Wxclock deployment procedure

Proceed only after development review and separate release and deployment
approval. Coordinate with **Who Sings That? upgrade** in notify's
docs/deployment.md. Leave steve stopped and disabled. Never transfer
either host's database, library, service configuration or backup history
to the other host.

1. From reviewed sources build a distinct WST release and verify its
   wheel and locked offline bundle per [application updates](development.md#update-or-roll-back-the-application).
   Verify source markers, hashes, versions, disposable installation and
   shutdown. Prepare and test matching [recovery pins](wxclock-recovery.md#deployment-acceptance)
   for the new bundle and retained releases. Keep the accepted RC2 environment.
   No schema, music, firewall or listener change is required.
2. Confirm wxclock, no active game, no clients, idle maintenance, current
   deployment capture, successful local and NAS backups, both WST timers,
   local music access, notify health and backup. Record hashes, groups and
   effective units. Reserve a maintenance window. Preserve existing
   configuration and active filters. Stop WST gracefully and take a verified
   offline SQLite backup in a fresh protected directory.
3. Follow notify's upgrade order. Install the reviewed access registry and
   restart the broker with the socket active before enabling the two events.
   Replace only the wst section, grant only the existing wst UID, validate,
   reload and verify notify backup. Add wst to notify-publish on wxclock.
   Preserve all existing group memberships and device exemptions.
4. Use a new venv and a temporary WST service override for a private,
   compatible disposable database under /var/lib/wst on the existing
   protected listener. Keep the mirror read-only. Keep test clients
   coordinated and ordinary users out. Verify the actual main process UID,
   effective notify-publish GID, scratch database path, candidate version,
   CLI execution and publish socket permissions before creating a game.
   Do not run a second production listener or modify scheduled backup paths.

## Physical acceptance with Charlie

Use separate browser profiles or devices and synthetic display names.
Record route, actual source, times, server results, broker counts and
Charlie's observations separately. Use [direct addresses](wxclock-m08.md#production-access).
Allow for broker rate limits and check the queue between trials.

1. From an authorized, unpinned Tailscale client target the Tailscale IP.
   Create as Charlie, then join as Bill from another unpinned client.
   Confirm one WST alert per row above with the right text and sound on
   the locked Pixel. Verify two admissions and no Songmaster join.
2. Reload each page, reconnect, briefly lose connectivity, retry a join,
   and try an occupied name. Play a song, listen on the selected speaker,
   buzz, reveal, score, end and close. Confirm normal timing and no further
   admissions or alerts. Check for sender warnings.
3. Repeat creation and join over the LAN, including a QR join. Expect
   successful access and silence with no queue entries. Test a LAN host
   and Tailscale joiner, then reverse routes. Only the Tailscale action
   should alert. Verify a positive control again before accepting silence.
   Keep the production Tailscale exemption list unchanged.
4. In the disposable trial only, mask the CLI for WST alone using a
   temporary service override, restart while idle and repeat gameplay.
   Expect normal operation. Leave notify, OTT and SSH running. Remove
   the trial overrides, stop the trial and verify permanent paths before
   reopening. Record owner acceptance or rollback.

After approval start the verified candidate on the original database.
Check version, journal, filters, both routes, history, 961-song playlist,
music safeguards, unchanged schema and database integrity. Confirm both
timers and notify health. Capture the accepted deployment, verify local
and NAS replication and restore independently using the recovery runbook.
Preserve ten daily dates per tier and the two accepted deployment generations.

**Rollback.** Mute the source and follow notify's coordinated rollback.
Stop the candidate, remove only trial overrides, restore the saved RC2
environment and original settings and verify the effective groups. Restart
when safe and repeat health, data and backup checks. Preserve the live
database and all backups. Any database replacement requires separate
approval. Never restore the notify queue or Signal state for this change.
