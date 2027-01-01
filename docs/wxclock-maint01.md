# WXCLOCK-MAINT-01 — Disable desktop file indexing

Applied January 1, 2027 at 15:19:54 PST on wxclock (Ubuntu 26.04.1).
Scope is the chubbard account, the only logged-in desktop user, with
a lingering user manager and a GNOME Wayland session. The GDM greeter
runs separately. Repeat the review if another desktop account is added.

## Findings and change

The user journal recorded an oomd kill at 14:39:07 and a successful
LocalSearch start at 14:39:45. The indexer monitored the home directory
recursively. This does not establish what caused the memory pressure.

GNOME's gnome-session-services.target wants the static indexer unit.
All three static units specify Restart=on-failure. The session bus maps
both LocalSearch3 and legacy Tracker3 names to these units.

| User unit | Role | Final state |
| --- | --- | --- |
| localsearch-3.service | Filesystem indexer | masked, inactive |
| localsearch-control-3.service | Indexing proxy | masked, inactive |
| localsearch-writeback-3.service | Metadata writeback | masked, inactive |

As chubbard on wxclock, this command created persistent masks in
`~/.config/systemd/user/` pointing to /dev/null and stopped the services.
The previously absent user desktop entry shadows the package's
`/etc/xdg/autostart/localsearch-3.desktop` direct launch fallback.
That entry already skips systemd-managed startup.

```sh
systemctl --user mask --now localsearch-3.service localsearch-control-3.service localsearch-writeback-3.service
```

Contents of `~/.config/autostart/localsearch-3.desktop`

```ini
[Desktop Entry]
Type=Application
Name=LocalSearch
Hidden=true
```

Extractor and endpoint helpers have no separate installed user units.
Indexed desktop searches and LocalSearch metadata writeback are unavailable.
Packages, existing index data, GSettings, application files, backup inputs,
oomd policy and swap were left intact. No reboot or logout was needed.

## Live verification

- All three direct starts and all six session bus StartServiceByName
  requests returned masked-unit errors. D-Bus activation entries remain
  installed. At 15:20:26 all three units still had MainPID=0 and no
  LocalSearch, Tracker or extractor process was present.
- GNOME Shell, piClock, Firefox kiosk, OTT, WST, private HTTPS, SSH,
  Tailscale, notify-signal and oomd retained their running PIDs.
  No failed system or user units appeared. Swap remained 4 GiB.
- piClock, OTT and WST returned HTTP 200 on local ports 8080, 8001
  and 8000. Steve received HTTPS 200 from WST over Tailscale before
  and after. Wxclock's own private hostname request timed out both times.
  Tailscale reported online.
- A temporary home file passed write and read checks. SFTP from Steve
  returned the working directory and filesystem statistics. The jail
  mount and publication services stayed active. SFTP sync succeeded
  after the change.
- WST and notify backup and replication timers and backup monitoring
  remained scheduled with successful previous runs. Signal had zero
  automatic restarts and no new error-priority journal entries.
  No forced backup, test message or physical kiosk inspection was performed.

## Reversal

Run as chubbard on wxclock. Confirm the desktop entry still matches the
override above before removing it. The proxy and writeback return to
on-demand activation.

```sh
rm -- "$HOME/.config/autostart/localsearch-3.desktop"
systemctl --user unmask localsearch-3.service localsearch-control-3.service localsearch-writeback-3.service
systemctl --user start localsearch-3.service
systemctl --user is-active localsearch-3.service
```

Start the indexer in the active graphical user session or let GNOME
start it at the next login. No enable step is needed for static units.
