# WST-M03 — wxclock installation and operational record

This is the M03 checkpoint. The [M04 runbook](wxclock-music.md) covers
the subsequent music installation and additional service drop-in. The
empty fixture described below was specific to M03.

December 21, 2026. Charlie accepted M02 and authorized infrastructure
preparation with disposable data. Steve is still primary. On wxclock
`wst.service` is inactive and disabled. Its database is absent and
`/srv/wst/music` is empty. Do not start the permanent configuration at
this checkpoint. M04 owns local mirror validation. See the
[migration plan](production-migration.md) for subsequent gates.

## Installation

Use the established administrative SSH connection to `chubbard@wxclock`.
Verify the host before privileged operations. M03 used wxclock's
`codex-sudo` pane for account and directory setup and noninteractive
administrative sudo over SSH for the installation and acceptance.

The system account `wst:wst` has UID 997 and GID 973 on this host,
a locked password, shell `/usr/sbin/nologin`, home field `/nonexistent`,
no created home and no additional groups. Use account names in commands.

| Path | Owner | Mode |
|---|---|---|
| `/opt/wst`, `/opt/wst/python`, `/opt/wst/venv` | root:root | 0755 |
| `/etc/wst` | root:root | 0750 |
| `/etc/wst/wst.conf`, `/etc/wst/input.nft` | root:root | 0600 |
| `/etc/systemd/system/wst.service`, `/etc/systemd/system/wst-input.service` | root:root | 0644 |
| `/var/lib/wst` | wst:wst | 0700 |
| `/var/backups/wst` | root:root | 0700 |
| `/srv/wst`, `/srv/wst/music` | root:wst | 0750 |

Only the [M02 offline archive](production-migration.md#accepted-release-and-host-layout)
was transferred. The original artifact set remains on Steve. For a separately
authorized fresh install, verify that archive's SHA-256 before extraction into
a private root-owned staging directory. Verify the inner SHA256SUMS against
the original BUNDLE-SHA256SUMS and check every entry. Require the tagged
source revision. Follow the [private runtime and locked pip procedure](development.md#install-the-runtime-package-and-unit-f2b)
for the Python copy, venv and wheel installation only. Remove group and
other write permissions on the runtime. Keep the wxclock files below
instead of installing the bundled SSD unit or Steve environment. Never
overlay an existing environment. Verify before removing staged files.

The installed private executable is
`/opt/wst/python/cpython-3.14.10-linux-x86_64-gnu/bin/python3.14`.
All 3,854 inner checksums passed. The interpreter reported CPython
3.14.10 and SQLite 3.53.1. The venv contains whosingsthat 1.0.0rc1, all
58 applicable runtime pins and the bundled venv installer pip 26.2.2.
The Linux wheels matched their individual export hashes and installed
versions. All 2,966 checked payload files from 59 wheels matched, including
112 WST files. The comparison excluded generated installation records
and mapped wheel data to its installed location. Dependency checking passed.
No runtime or venv file inspected was writable by group or others.

## Permanent files on wxclock

These are host-specific deployment records. Steve's templates remain intact.

### /etc/wst/wst.conf

```ini
WST_DATABASE_PATH=/var/lib/wst/wst.sqlite3
WST_MUSIC_ROOT=/srv/wst/music
WST_HOST=0.0.0.0
WST_PORT=8000
WST_PUBLIC_URL=http://wxclock.local:8000/
WST_LOG_LEVEL=info
```

### /etc/systemd/system/wst.service

```ini
[Unit]
Description=Who Sings That?
Requires=wst-input.service
After=wst-input.service
StartLimitIntervalSec=60s
StartLimitBurst=3

[Service]
Type=exec
User=wst
Group=wst
WorkingDirectory=/opt/wst
EnvironmentFile=/etc/wst/wst.conf
ExecStart=/opt/wst/venv/bin/python -I -B -u -m who_sings_that.web
Restart=on-failure
RestartSec=5s
KillSignal=SIGTERM
TimeoutStopSec=120s
StandardOutput=journal
StandardError=journal

UMask=0077
NoNewPrivileges=yes
CapabilityBoundingSet=
ProtectSystem=strict
ProtectHome=yes
ReadOnlyPaths=/srv/wst/music
ReadWritePaths=/var/lib/wst
InaccessiblePaths=-/mnt -/srv/sftp -/var/backups/wst
PrivateTmp=yes
DevicePolicy=closed
ProtectKernelTunables=yes
ProtectKernelModules=yes
ProtectControlGroups=yes
RestrictSUIDSGID=yes
RestrictAddressFamilies=AF_UNIX AF_INET AF_INET6

[Install]
WantedBy=multi-user.target
```

The service uses one Uvicorn worker. The state directory is its only
writable persistent application path. Masking the local `/mnt` parent
keeps the service away from the NAS without resolving the remote mount.
No SSD, NAS or network mount dependency is present. The empty local music
directory is a placeholder until M04. Its permissions alone cannot certify
a complete inventory.

### /etc/wst/input.nft

```nft
# Only replace WST's own table in a single nft transaction.
destroy table inet wst_input
table inet wst_input {
    chain input {
        type filter hook input priority filter - 5; policy accept;
        iifname "lo" ip saddr 127.0.0.1 ip daddr 127.0.0.1 tcp dport 8000 counter return
        iifname "enp1s0" ip saddr 192.168.1.0/24 ip daddr 192.168.1.49 tcp dport 8000 counter return
        iifname "tailscale0" ip saddr 100.64.0.0/10 ip daddr 100.126.165.88 tcp dport 8000 counter return
        tcp dport 8000 counter drop
    }
}
```

### /etc/systemd/system/wst-input.service

```ini
[Unit]
Description=Who Sings That? TCP 8000 input restrictions
After=nftables.service ufw.service
Before=wst.service

[Service]
Type=oneshot
ExecStart=/usr/sbin/nft -f /etc/wst/input.nft

[Install]
WantedBy=multi-user.target
```

## Access boundary and operating checks

The separate firewall loader is enabled at boot and required before
every WST start. It exits successfully after applying the rules. Its
normal idle state is inactive, with the kernel table still present.
The nft transaction replaces only `inet wst_input`. The rules return
permitted traffic to the remaining host policy. No existing firewall
table or tailnet policy was changed. The loader ran successfully twice.
Reboot persistence still needs physical acceptance.

TCP 8000 admits IPv4 loopback at 127.0.0.1, wired 192.168.1.0/24 traffic
to 192.168.1.49 and Tailscale IPv4 clients arriving through tailscale0
to 100.126.165.88 subject to the existing tailnet policy. Other inbound
TCP 8000 traffic, including IPv6, is dropped. Review the exact interface
and addresses if connectivity changes. A change can prevent access.
The application listens on all IPv4 interfaces. Any admitted client
can reach unauthenticated Administration as well as gameplay. Keep the
filter loaded while WST is running. Do not flush the host ruleset.

Before installation Tailscale was online with Shields Up off and no
reported health issues. The received policy included a TCP 8000 grant
for two source entries and a broader pre-existing rule covering the
port. No tailnet settings were changed. Steve's peer test does not
establish another user's effective access. In a later authorized test
window Charlie should verify an intended shared user, a denied peer and
a physical phone QR scan followed by a successful contestant join.
The QR uses the LAN hostname. Remote users should use the Tailscale
IPv4 URL if local multicast name resolution is unavailable.

Run these checks on wxclock. Keep the application stopped if policy
validation fails. After an approved rule edit, syntax-check it, run the
one-shot loader and inspect the resulting table before opening service.
After unit edits run systemd verification and daemon-reload.

```bash
sudo systemd-analyze verify wst.service wst-input.service
sudo nft --check -f /etc/wst/input.nft
sudo nft list table inet wst_input
systemctl show wst.service wst-input.service -p Id -p ActiveState -p UnitFileState -p Result -p MainPID
systemctl show wst.service -p EnvironmentFiles -p DropInPaths -p ReadWritePaths -p ReadOnlyPaths
sudo ss -ltnp 'sport = :8000'
sudo -u wst /opt/wst/venv/bin/python -IB -m pip --isolated --disable-pip-version-check --no-cache-dir check
sudo journalctl -b -u wst.service -u wst-input.service --no-pager -n 30
```

## Disposable acceptance and cleanup

1. In an authorized test window create a unique root:wst 0750 directory
   under `/run` with a wst:wst 0700 data subdirectory and root:wst
   0750 empty music directory. Run `/opt/wst/venv/bin/wst-init-db`
   as wst only for the new disposable SQLite path under that data directory.
   Record the checksum. Leave `/var/lib/wst/wst.sqlite3` absent.
2. Use a root-only test environment derived from the permanent configuration
   with both paths redirected. Use a runtime drop-in under
   `/run/systemd/system/wst.service.d/`. Clear EnvironmentFile and
   ReadWritePaths before assigning the temporary environment and data
   directory. Mask `/var/lib/wst`, add the temporary music path to
   ReadOnlyPaths, set Restart=no and limit runtime to ten minutes.
   Reload, verify the effective settings and confirm TCP 8000 is free.
3. Start only wxclock WST without enabling it. Wait for HTTP readiness,
   query the catalog to open SQLite, then verify the live paths, open
   database descriptor, worker count, service namespace and rule counters.
   Test both client routes. Keep all scored games off production data.
4. Stop WST gracefully. Check journal completion, database checksum,
   integrity and foreign keys. Remove only the recorded temporary override,
   reload systemd and confirm the permanent configuration. Remove the
   known test files and empty directories. Recheck startup state and port.

M03 ran with `/run/wst-m03.afxIo23v/data/disposable.sqlite3`. PID 29261
was the sole service process and listener at 0.0.0.0:8000. After readiness,
the process held the disposable database open. Namespace checks confirmed
read-only music and runtime, writable temporary data, masked production
storage, inaccessible backups, SFTP and mount paths, empty effective and
bounding capabilities, no new privileges and umask 0077.

Steve used wired LAN and Tailscale independently. Each route passed 14
GET checks covering the game, Administration, preview, audio test, game
and admin JavaScript, OpenAPI, catalog, playlists, problems, game history,
maintenance, playback/scoring and public playlists. Both WebSocket upgrades
returned 101 with valid accept headers. The game contained the intended
invitation URL and an SVG QR source. Asset revisions were v33 and v49.
Two disallowed local source probes timed out and the drop counter advanced.
LAN and Tailscale counters each recorded 41 packets.

The journal confirmed application shutdown and successful deactivation
on SIGTERM. No restart occurred. The 176,128-byte disposable database
retained its checksum and passed integrity and foreign-key checks.
The test override, database, music fixture and staging copies were removed.
The permanent environment is the sole environment file. No override,
production database, sidecars, music or backups remain on wxclock.
The application is inactive, disabled, MainPID 0, with no TCP 8000 listener.

## Other services

Before and after M03 the local root pages for OTT (8001), piClock
(8080) and Health Daybook (8741) returned HTTP 200 with unchanged PIDs
1807, 1799 and 1806 and no restarts. SSH remained active at PID 1504.
SFTP local service and timer activation times and mounts were unchanged.
The sync job reported success before and after. An administrative SFTP
session successfully queried its working directory without file transfer.
OTT's stateless firewall table digest matched before and after. These
checks cover availability, not a full user workflow for each service.
Steve WST remained active and enabled at PID 8517.
