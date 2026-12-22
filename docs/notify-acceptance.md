# WST access notifications on wxclock

December 22, 2026. Times are Pacific. Charlie accepted development and
authorized the [deployment and physical trial](notify.md). This record
separates the live checks from the earlier simulations on steve.

## Installation evidence

The working tree based on `88c38e6203702d5e4e5eccce7068ef241658ae0b`
supplied the local build `1.0.0rc2+notify.1`. No release commit or tag was
used. The input manifest covers the entire packaged source, README,
project metadata and lockfile. Keep the private offline artifacts on steve
under `build/wst-notify-20261222/`.

| Item | SHA-256 |
|---|---|
| SOURCE-SHA256SUMS | `012b46f96e904cdf514685f83b0223007187f5d50001e44db58c7ca8064fd8dc` |
| SOURCE-REVISION | `95aeb721f3d973268ef8ce6347abef4be41122a381c491edd9357850760a94bc` |
| BUNDLE-SHA256SUMS | `209c35d62e6dbbf748ea0a4aa36d84183b5f5140895433dcaafb9395d1327f4e` |
| Offline archive | `af67c5027062f78087617f1294866584b854b745f522cca01dd4178692e42c42` |
| Wheel | `4775e443ed83a18342fcb317d7088db020eb3afd78c75adbd2cc76a9f9d64625` |
| Source archive | `6e5b056cacb85c6cb5349ed0868171b8fa2a2b6d6aab8dd73212452889486800` |

RC2's offline runtime and hash-locked requirements matched. Both hosts
verified 3,854 inner checksums. The 113 WST files matched the wheel and
source. On steve the extracted bundle passed pip check, database
initialization, two startup and graceful shutdown cycles, version and
page checks. The recovery helper passed all 32 regression tests and
accepted the new pinned inputs. Steve's installed service was untouched.

The hostname-guarded codex-sudo tmux session verified the transfer and
baseline on wxclock. The 5,183-file mirror passed inspection. Both backup
timers were active. The pre-change deployment capture was unchanged.
Local and NAS deployment and daily database hashes matched. Notify
reported ten accepted and ten submitted events with no pending work.
The prior policy matched its NAS backup.

Charlie authorized discarding the unfinished game. Immediately before
shutdown WST confirmed round_complete revision 117, no connected players
and idle maintenance. The verified stopped SQLite backup at
`/var/backups/wst/pre-notify-20261222/wst.sqlite3` had SHA-256
`60b4e224e056eaff0200a244b9c96522cbdbcbb4bb170aa170e81e6d25e68750`.
Integrity, foreign keys, revision and all 17 logical tables matched the
stopped file. The catalog had 5,183 tracks, one playlist with 961 members
and two completed games. The previous environment is
`/opt/wst/venv.pre-notify-rc2`. Root-only staging and rollback records
are under `/root/wst-notify-20261222`.

## Isolated service trial

The new environment passed pip check and installed file comparison.
The existing listener served a private copy under
`/var/lib/wst/notify-trial-20261222`. The original database checksum stayed
unchanged. The main process had UID 997 and groups 973 and 972. An external
test -w probe reported a false negative on the socket. The wst identity
passed a direct Unix socket connection and executable access check.
Both LAN addresses and the Tailscale IP served the expected version,
playlist and history endpoints. The global exemption list stayed empty
for Tailscale. LAN exemption remained enabled for 192.168.1.0/24.

### Tailscale and game lifecycle

Two profiles on steve used its Tailscale source 100.115.253.57. Charlie
confirmed one creation notification for Charlie, one later join
notification for Bill and normal gameplay. The broker recorded the
following ID prefixes.

| Event | Admission | Submission | ID prefix |
|---|---|---|---|
| game_created | 07:59:58 | 08:00:01 | 93054ec9 |
| player_joined | 08:00:26 | 08:00:28 | bcdd24c3 |

Two more WebSocket connections at 08:00:56 and 08:00:57, two completed
rounds with buzzes and accepted scores, and End Game left the counts at
12 admissions and 12 submissions. The results screen remained at finished
revision 27. End Game saves the archive. Close Game releases the lobby.
At Charlie's request a restart cleared the trial results screen with
the permanent database checksum still unchanged.

### LAN and mixed routes

Charlie confirmed LAN creation and successful QR joining over Wi-Fi,
with no alerts. The two peers were 192.168.1.32 and 192.168.1.7.
The broker counts remained at 12. The QR always encodes the configured
`http://wxclock.local:8000/`, regardless of the Songmaster's route.
Share `http://100.126.165.88:8000/` directly for remote access.

Two scripted games from steve alternated these roles on the trial.

| Songmaster | Bill | Expected event | Admission | Submission | ID prefix |
|---|---|---|---|---|---|
| LAN | Tailscale | player_joined | 08:08:27 | 08:08:30 | d86dd479 |
| Tailscale | LAN | game_created | 08:08:40 | 08:08:43 | d4f43c8b |

In each game the server rejected duplicate creation and a reserved
name, accepted the new player, handled a duplicate join request and
resumed both memberships on fresh sockets. Explicit reconnect also
succeeded. The first lobby was discarded. The second game started,
ended and closed. Only two new submissions were recorded in total.

Charlie confirmed exactly the expected two messages in that order.

### Failure isolation

A temporary WST-only systemd bind mount placed /usr/bin/false over
/opt/notify/bin/notify in the trial process's mount namespace. The CLI
remained intact on the host. The scratch service logged an unconfirmed
game_created at 08:11:14 and player_joined at 08:11:44. The broker
stayed at 14 admissions and submissions. Charlie reported normal play
and no alerts during the requested audio, buzz and scoring test. The
trial archive recorded two players, two rounds, two buzzes and two
scores. The game closed and both clients disconnected.

## Formal deployment and acceptance report

**Charlie formally accepted the WST integration on wxclock on December 22, 2026.**
He confirmed one alert
each for the separate OTT and WinSCP controls. The broker admitted
the OTT sign-in at 08:14:28 and submitted it at 08:14:31
(`eb1b362c`). The SSH monitor's jeneral_login record and broker agreed
at 08:14:52, followed by submission at 08:14:55 (`8d3a36bd`).
Those controls worked with the WST failure mask still active. The
broker reached 16 accepted and 16 submitted with no outstanding work.
The two Tailscale WST clients used separate browser profiles on steve.
Phone confirmation establishes counts and content. No separate sound
or lock-screen observation was recorded.

At 08:15 Pacific the idle scratch instance stopped and both runtime
overrides were retired. The original unit and permanent database path
were verified in service. The mounted CLI matched the real host CLI.
The stopped and reopened production database SHA-256 was
`d069a6b04d511cd0a499cb8176cdbb091a6d514315a90bcb62377ea043647fe5`.
All 17 logical tables, integrity, foreign keys, revision, playlist
metadata and history matched. Only the original two games remained.
Trial games were confined to the retired copy. Both LAN addresses and
the Tailscale address passed read-only HTTP and WebSocket checks.
The service ran as wst with the read-only mirror verified again.
All four WST port rules were present. The enabled firewall oneshot
had exited successfully. Both backup timers were active and enabled.

### Recovery verification

The new helper and guide were installed after cutover. The two-generation
policy rotated RC1 out of the deployment tiers and kept RC2 as predecessor.
The ten-date daily policy remains in force with both available dates intact.
Both deployments and the latest database restored successfully from local
and NAS storage. The extracted database matched the pre-update snapshot.
Replication showed no pending packages.

| Package | Whole package SHA-256 |
|---|---|
| Notification deployment `20261222T161611995133Z` | `0cc23b2536a004ffde4ec10f613e0f7af37fff82143230d98065a6794f3a9f3f` |
| RC2 deployment `20261222T003725180267Z` | `3f54df976b89c86639919ff85365bd2fef18117b37db229f12ba1195807a0a0b` |
| Daily database `2026-12-22` | `1640265338e043ce4971b6c9b22780cc0b47bcaca0a76e1b04eff2fa48e5c52a` |

The notify NAS configuration digest is
`3a7beb3795582b0c7ec4e49336c9ca18677e276d44c253ea415b281e7080fdd9`.
Follow [independent restoration](wxclock-recovery.md#independent-restoration)
and notify's docs/recovery.md. Preserve the distinct service group grant
on wxclock only. No changes were deployed to steve. Charlie authorized committing and
pushing the accepted changes to both upstream master branches after
physical acceptance. Release tagging remains deferred.
