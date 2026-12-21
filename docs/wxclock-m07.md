# WST-M07 — Integrated readiness on wxclock

December 21, 2026, Pacific time. Charlie accepted M06. The four M06
documents passed the staged whitespace check and were committed separately
in `0b88b3eaffb5c55438d87248774376965607c7c4`. Steve remains primary.
All games on wxclock are disposable. M08 requires separate approval and
a fresh online snapshot from Steve.

## Database isolation

The [M06 procedure](wxclock-m06.md#rehearsal-controls-for-an-authorized-m07-session)
started installed RC1 with the runtime override. Both files passed the
17-table audit, byte comparison and distinct inode check before startup.

| File under /var/lib/wst-rehearsal | Mode and owner | Initial SHA-256 |
|---|---|---|
| pristine/m06.sqlite3 | 0400 root:root | `a2277e5f0ef3eeb3df613577ef6ebba3f88f77981602352b1eb077628ff792cf` |
| working/m07.sqlite3 | 0600 wst:wst | `a2277e5f0ef3eeb3df613577ef6ebba3f88f77981602352b1eb077628ff792cf` |

Each worker opened the working file. The service account in its mount
namespace could write that file and could only read published music.
It could not traverse /mnt, production database storage, pristine storage
or backup storage. The NAS stayed hidden throughout startup, selection,
play and shutdown. No host-wide NAS failure was induced. The production
backup job uses a fixed path at /var/lib/wst/wst.sqlite3. Both production
timers stayed inactive and disabled and that database remained absent.

## Automated Firefox acceptance

Headless Firefox 162.0.1 used three separate Playwright contexts on Steve.
The 1366 × 930 Songmaster connected to wxclock.local. Contestants joined
at 390 × 930 over the wired IP and 412 × 930 over the Tailscale IP.
These were narrow desktop browser viewports. Speakers were muted.

- Created the [lobby](../artifacts/wst-m07/lobby.png) and joined three
  distinct identities. Decoded the pixel capture of the displayed
  [invitation](../artifacts/wst-m07/invite.png) with OpenCV. The image,
  address label and working LAN URL all matched `http://wxclock.local:8000/`.
- Confirmed speaker controls and received prepare, play and stop messages
  twice. Firefox advanced the media clock from roughly 30.08 to 30.65
  seconds on each song. Both contestants [buzzed](../artifacts/wst-m07/contestant.png)
  in separate rounds. The Songmaster revealed answers and accepted scores.
- Corrected Blue's 180 points to Artist Only for 60. Reloading and
  reconnecting retained the same player, score and three-person roster.
  Advanced to [song two](../artifacts/wst-m07/round2.png). Gold scored
  180. End Game saved the [standings](../artifacts/wst-m07/complete.png).
  Game History showed Gold 180, Blue 60 and Host 0. Round Details showed
  Artist 60 and Both 180. Two additional playlist timing lobbies ended
  with zero rounds. They also appear in rehearsal history.
- Administration listed 5,183 songs, resolved 961 playlist rows and
  displayed the correct Song Details paths. Preview decoded track IDs
  1, 1000 and 1083 from BigBand & Jazz (mine), Ragtime and Rock. Firefox
  blocked popup autoplay. Pressing Play in each preview advanced past one
  second with readyState 4. No page errors were captured.
- Saved a one-song disposable playlist, selected it, switched back to
  the original and deleted only the disposable playlist. Changed the
  administrative playback duration from 30 to 31 seconds. SIGTERM shut
  down PID 71042 successfully. The closed database passed integrity,
  foreign-key and schema checks. Only playback preferences and completed
  game tables differed. All original archived rows remained present.
  PID 72536 retained 31 seconds and four games after restart. All three
  clients reconnected. Restoring 30 seconds returned the original
  administrative settings fingerprint.

### Playlist preparation

The actual WST Carol and Jamie selection returned all 961 direct and
resolved members, zero exclusions and the M06 sorted ID digest
`b4e30dfd7da1b50493a12f230a24c94fd39f2313552e44227133a39d85acb27a`.

| Measurement | First | Next | Third |
|---|---:|---:|---:|
| Firefox click to animation frame showing prepared selection | 562 ms | 552 ms | 564 ms |
| Installed RC1 resolver and media inspection as wst | 554 ms | 513.8 ms | 516 ms |

The browser runs used a real selection change. The first preceded the
separate read-only server measurements. Caches were left intact. These
are independent samples.

**First selection after reboot.** Charlie confirmed that the 29-second
load was the first selection of this playlist after the reboot.
Three read-only preparations after his session took
523.7, 499.5 and 492.8 ms with identical membership and no exclusions.
The local mirror is on rotational /dev/sda2. The post-boot worker's
cumulative storage reads reached 1,604,268,032 bytes. Those figures
cover its entire lifetime. A cold filesystem cache could contribute,
but the journal has no per-selection timings to establish the cause.
No caches were flushed. The journal also recorded one invalid HTTP
request warning before the first owner WebSocket. No link to playlist
latency was established. A useful future check would time the first
and second selection after a planned boot on the same device. Retain
the deferred Songmaster feedback enhancement in PROJECT.md.

## Backup integration

The installed wst-backup ran under temporary copies of the systemd
jobs with production and rehearsal paths inaccessible. An independently
initialized RC1 fixture used the utility's trial scope under /run and
a matching hidden trial folder under Other/backups/WST. No game data
entered either rotation.

At 12:38:07 the local job with /mnt masked verified a 176,128-byte
online snapshot. At 12:38:10 the isolated replication timer failed
with the same mask, one pending snapshot, no receipt and an empty
trial NAS directory. Removing just that job's mask and reloading systemd
allowed the accelerated timer to retry at 12:38:17. It verified the
CIFS mount, published a byte-identical package and logged zero pending.
No manual replication invocation was needed.

Independent local and NAS restores passed verification and byte comparison
without a key. Both had SHA-256
`f47406e4e620fa4fc7078d6d0860a987d6653a27ebf109793277ff613ea4ebb2`
and logical digest
`166891e61fcaf0ae0c0c97bc2036f1f011b8973b2e9311a0433d5bc8c7f088b0`.
The low-space warning applied to the small /run trial filesystem.
Production storage had 554 GiB available. Removed the temporary jobs,
timer, restores and trial files after verification. Both production
database directories remained empty and the two accepted deployment
generations remained in place. See [M05A](wxclock-m05.md) for rotation,
corruption and restoration testing and [M04](wxclock-music.md) for mirror
failure tests.

## Authorized reboot and connectivity

Charlie explicitly authorized one reboot. After checking for idle WST
and SFTP sync, stopped the rehearsal gracefully, removed the runtime
override and enabled only the separate test unit for this exercise.
The temporary /etc/systemd/system/wst-m07-rehearsal.service used the
installed worker, wst-input dependency, confinement and local inventory
condition. It required the working file and absence of production data,
conflicted with wst.service and used only rehearsal.conf and working/
for application state. Unit SHA-256 was
`b5c0909526728cdeb4254e9da9d88b8f834493357039c7dd0f3bc84f4e106c70`.

The reboot at 12:39:59 changed the boot ID from
`4a776257-49d1-4f13-a6b9-0687a528a259` to
`dd143ff6-c29d-4c24-af24-3d81787d6c0f`.
The boot inventory check took 14.9 seconds and validated all 5,183
files. The unit was active at 12:41:13. An early connection was refused
while RC1 was starting. PID 2026 completed application startup at
12:41:29 with zero restarts. Check HTTP readiness after systemd activation.
The working SHA-256 before reboot and after readiness matched
`3d946d1c5b951c4fcaab45767239eada8fb7c248a4fc52f79f486930e7997f4d`.
Disabled further automatic starts of the temporary unit immediately.
Permanent wst.service remained disabled. Test its real boot path in M08.

| Service | Before reboot | After reboot |
|---|---|---|
| OTT | PID 1807, HTTP 200 | PID 1865, HTTP 200 |
| piClock | PID 1799, HTTP 200 | PID 1809, HTTP 200 |
| Health Daybook | PID 1806, HTTP 200 | PID 1864, HTTP 200 |
| SSH | PID 1504 | PID 1523, administrative SSH and SFTP pwd succeeded |
| SFTP | Local unit and sync timer active | Both active, sync succeeded at 12:41:48 |
| Synology | CIFS //synology01/syn01 | Same source mounted at /mnt/synology01 |

All three web services reported zero restarts. System and user failed
unit lists were empty on the post-boot checks. OTT backup and replication
timers were scheduled. No unrelated configuration was changed.

The [M03 firewall](wxclock-m03.md) returned with unchanged rules.
The input.nft SHA-256 was
`6a295086ba63b92cf5068bfe5354b5215a35d676f36f279aed5f93d8fb0753b0`.
The permanent WST unit, configuration and music manifest also retained
their pre-boot hashes. TCP 8000 accepts loopback 127.0.0.1, enp1s0
from 192.168.1.0/24 to 192.168.1.49 and tailscale0 to 100.126.165.88
subject to existing Tailscale policy. Before and after reboot the
127.0.0.1 control succeeded and 127.0.0.2 timed out with the drop
counter increasing by two packets. This tests the host boundary only.

After readiness, wxclock.local, 192.168.1.49 and 100.126.165.88 each
served both pages, 16 JSON responses including history and resolution,
three 4,096-byte HTTP 206 audio samples and a WebSocket transport_connected
frame. Steve used 192.168.1.32 and its own Tailscale peer 100.115.253.57.
The firewall counted both interfaces. No access policies were changed.

## Physical checks and handoff

Charlie finished testing and closed both browser windows. He reported
the 29-second load and connected using wxclock-ts. Steve independently
resolved that alias to 100.126.165.88 and received HTTP 200.
Charlie formally accepted M07 and confirmed simultaneous audible playback
on Steve and his Pixel. He accepted the 29-second first selection for
RC1. Defer cold-cache performance investigation and immediate selection
feedback until after migration. Physical QR scanning moves to M08.
External shared and denied Tailscale identities await suitable testers.
The following checklist applies during an authorized rehearsal only.

1. In desktop Firefox open <http://wxclock.local:8000/> and create a
   game. Check layout and controls. Use <http://192.168.1.49:8000/>
   as the fallback if local name resolution fails.
2. Use Invite Players. Scan the QR on Android over Wi-Fi, join and check
   readability and touch targets. Select or reprepare the 961-song
   playlist once and judge the delay. Confirm audible output, buzz,
   reveal and score. End and close the game after testing.
3. During the lobby, a trusted off-LAN shared user can connect Tailscale,
   open <http://100.126.165.88:8000/> directly, connect and join.
   Confirm the player appears. The LAN QR relies on local name resolution.
   Remote invitations need the direct link unless a future enhancement
   adds a second invitation address. Anyone admitted can also reach
   unauthenticated Administration. A separate identity known to lack
   access should fail to load that URL. Leave policy unchanged.

## Final state

After Charlie finished, no TCP clients remained and maintenance was
idle. Catalog mutations were still gated. Closing both windows did
not archive an additional game. The disconnected session ended with
graceful shutdown at 12:47:51. The temporary unit was removed after
checking its hash. Systemd reported no M07 units and only the original
40-local-music.conf drop-in on wst.service. TCP 8000 had no listener.

The pristine checksum still matched M06. The working copy retained
the pre-reboot checksum. Both files passed the closed database audit.
Only the five completed-game tables differed from M06. All original
archive rows, settings, catalog, memberships and sequences were preserved.
Four games remain in the disposable working copy, including the source
archive. Neither file is a cutover input.

The permanent database directory and both database rotations were empty.
WST, wst-backup.timer and wst-replicate.timer were inactive and disabled.
All 5,183 music files passed startup validation. All three hosted web
services again returned HTTP 200 with unchanged post-boot PIDs. SSH,
SFTP, its sync timer, the CIFS mount and both OTT timers were active.
The last SFTP sync succeeded. The system and user managers had zero
failed units. Steve remained active and enabled with PID 8517.
