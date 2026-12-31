# MP-02A — Private HTTPS diagnostic on wxclock

**Accepted and closed December 31, 2026.** Charlie and the architect
formally accepted MP-02A. Retain the isolated diagnostic on wxclock for
subsequent feasibility work. [MP-01](wst-mp01.md) records the initial
boundaries. The [product specification](music-player.md) governs v1.1.0.

The [MP-02B diagnostic](wst-mp02b.md) and its [MP-03 player extension](wst-mp03.md)
use the same ingress.
The instructions below describe the accepted MP-02A rollback configuration.
For that configuration open <https://wxclock-ts.tail0ef8e2.ts.net/>. Expect **WST HTTPS works**,
the receiving network (LAN or Tailscale), HTTP and TLS versions. Use a
fresh navigation for each test. No certificate exception should be needed.

## Architecture

- Charlie approved permanent Certificate Transparency publication of
  `wxclock-ts.tail0ef8e2.ts.net` and tailnet-wide certificate availability.
  The owner enabled HTTPS certificates under Tailscale DNS. This permits
  eligible devices to request their own certificates. Only wxclock was
  provisioned here. No change to tailscaled, Serve, Funnel, subnet routes,
  router or KOGR. Keep MagicDNS enabled and the machine name unchanged.
- MagicDNS resolves the full name to 100.126.165.88 for Steve. Ordinary
  Wi-Fi clients need the exact Pi-hole A record on 192.168.1.101 pointing
  to 192.168.1.49. No wildcard or public address record is required.
  Private DNS, browser encrypted DNS and cached negative answers can
  bypass or obscure the local override. Tailscale users at home may take
  the tailnet path.
- Installed through Pi-hole v5's local DNS management command over
  authorized SSH to charlie@pihole. In /etc/pihole/custom.list the only
  addition is `192.168.1.49 wxclock-ts.tail0ef8e2.ts.net`. The previous
  kogr.live line was byte-checked before the cache reload. For recovery
  use Local DNS Records or, on this v5 installation only, after checking
  that the name is absent, run
  `sudo pihole -a addcustomdns 192.168.1.49 wxclock-ts.tail0ef8e2.ts.net false`
  followed by `sudo pihole restartdns reload`. For removal substitute
  `removecustomdns` and reload. This reload leaves the DNS process running.
- Caddy serves a fixed response directly. Only the named host, GET or
  HEAD, and the bare root are allowed. All other routes are denied.
  There is no backend, file server, reverse proxy, admin API, authentication,
  catalog, media or WST connection. Any client on the permitted LAN or
  allowed via tailnet policy can read this nonsensitive diagnostic.
- Caddy binds only the two IPv4 addresses on TCP 443. Use HTTP/1.1 and
  HTTP/2 with TLS. Automatic HTTPS, redirects, HTTP/3 and Caddy's admin
  listener are disabled. The separate inet mp_https input chain permits
  TCP 443 only from 192.168.1.0/24 on enp1s0 to the LAN address or
  100.64.0.0/10 on tailscale0 to the tailnet address. Other TCP 443
  and all UDP 443 input drop, including IPv6. This reserves 443 on
  wxclock. WST and OTT retain independent rules on 8000 and 8001.
- Preserve an independent management session through wired SSH to wxclock.
  A listener or firewall change requires a repeat check of both paths.

## Installation and renewal

[Nonsecret configuration](../deploy/wxclock/mp-https/) is separate from
the WST release. Install as root on wxclock only. Use the official
[Caddy v2.11.9 release](https://github.com/caddyserver/caddy/releases/tag/v2.11.9)
Linux amd64 archive. Its SHA-256 is
`5b8cb7faf8726a2028ad96a66e54e6e81e8f361bc6175e5d22bbd997cc5177fb`.
The extracted binary is
`a563843e11cbce39c557bd429ebb787d56f49d51d9bbb3292cd9b36b37a60cdf`.
Review upstream security updates separately from apt. No distribution
Caddy unit or default listener is needed.

| Location | Owner and use |
|---|---|
| /opt/mp-https/ | root 0755, caddy and refresh-cert executables 0755 |
| /etc/mp-https/ | root 0755, Caddyfile and input.nft 0644 |
| /etc/systemd/system/ | root 0644 copies of the four mp-https units |
| /var/lib/tailscale/certs/ | Tailscale's root-only cache, leave under daemon management |
| /run/mp-https-tls/ | root 0700, temporary chain.pem and key.pem 0600 |
| /run/mp-https/ | private runtime HOME of the dynamic mp-https service user |

Only mp-https-cert.timer is enabled. At boot and every six hours it
invokes the root oneshot. A healthy certificate with over 14 days left
causes a start check without replacing the running process. Otherwise
the helper obtains the [Tailscale certificate](https://tailscale.com/docs/how-to/set-up-https-certificates)
with a 336-hour minimum, validates trust, name, lifetime and key match,
then replaces the runtime files and restarts only the diagnostic. Allow
a brief interruption at renewal. Failure retries after 15 minutes.
Investigate persistent failures promptly. No separate alerting was added.

The Caddy unit requires the nftables oneshot and runs validation before
serving. systemd LoadCredential supplies read-only service credentials.
Caddy has no Tailscale management permission. No secrets belong in the
checkout, wst.conf or either WST backup class. The installed WST backup
helper matches the repository and its explicit file list excludes all
these paths. Recover the prototype separately.

## Recovery and verification

On a fresh or restored wxclock, first confirm the approved name is still
listed in Tailscale CertDomains, the two addresses and interfaces match,
ports 80 and 443 are unused and there is no conflicting Serve configuration.
Restore the verified binary and reviewed files above. Confirm the exact
Pi-hole override. Use the existing Tailscale registration to retrieve the
certificate. Do not copy private keys from another machine.

```sh
sudo nft -c -f /etc/mp-https/input.nft
sudo systemd-analyze verify /etc/systemd/system/mp-https*.service /etc/systemd/system/mp-https-cert.timer
sudo systemctl daemon-reload
sudo systemctl start mp-https-input.service
sudo systemctl start mp-https-cert.service
sudo systemctl enable --now mp-https-cert.timer
sudo systemctl list-timers mp-https-cert.timer
sudo journalctl -u mp-https-cert -u mp-https -n 30
sudo nft list table inet mp_https
sudo ss -lntup
```

After a firewall reload that removed the table, stop the diagnostic,
restart mp-https-input and start mp-https. Check the current rules.
From Steve, compare DNS and test both paths with normal certificate checks.

```sh
host=wxclock-ts.tail0ef8e2.ts.net
dig +short @192.168.1.101 "$host" A
dig +short @100.100.100.100 "$host" A
curl --noproxy '*' -fsS "https://$host/"
for ip in 192.168.1.49 100.126.165.88; do
    curl --noproxy '*' --resolve "$host:443:$ip" -fsS "https://$host/"
    curl --noproxy '*' --resolve "$host:443:$ip" -I "https://$host/admin"
done
```

## Rollback and removal

Disable the timer first, stop the helper and diagnostic, verify TCP 443 is
closed, then remove only the prototype table. Stopping the firewall
oneshot alone leaves the rules installed.

```sh
sudo systemctl disable --now mp-https-cert.timer
sudo systemctl stop mp-https-cert.service mp-https.service
sudo ss -lntup
sudo systemctl stop mp-https-input.service
sudo nft delete table inet mp_https
```

For complete removal, remove only the listed unit files and prototype
files, including both exported PEMs under /run/mp-https-tls, then remove
the empty dedicated directories and run sudo systemctl daemon-reload.
Delete only the matching Pi-hole record. Leave Tailscale state intact.
Disabling the tailnet-wide feature requires an owner decision because
other machines can depend on it. Certificate publication is permanent.
Recheck KOGR DNS and the existing services on both paths after rollback.

## Automated verification

Pi-hole and the router returned 192.168.1.49. MagicDNS returned
100.126.165.88. Both DNS answers led to the expected trusted page.
The Pi itself uses public DNS for its own OS, which returned no address.
Using its local DNS service's answer over eth0 reached the LAN page.
The Pi-hole process retained its PID. No resolver defaults were changed.

Steve reached both addresses with trusted HTTP/1.1 and HTTP/2. The
Let's Encrypt YE1 certificate covers the exact name and expires March 31,
2027 at 14:14:06 UTC. System curl and /usr/bin/openssl with the system CA
bundle verified both paths. Steve's separate /usr/local/bin/openssl needed
the explicit system CA bundle. No trust store was changed. Fresh headless
Firefox 155 and Chromium 141 profiles accepted the normal tailnet URL,
and Chromium also passed with a temporary test-only LAN address mapping.
The timer took the healthy-certificate branch.

Both paths denied unexpected methods, query strings, admin, API, game,
static, docs and media requests. A mismatched Host returned 421. TCP 80
refused connections. A loopback request to the LAN address timed out
and incremented the drop counter. Local IPv6 TCP and IPv4/IPv6 UDP
probes also incremented the drop counters. Only the two intended 443 listeners
were present. WST, OTT, tailscaled and the pre-existing HTTP processes
retained their PIDs. Ports 8000, 8001, 8080 and 8741 returned 200 via both
paths. Public and household KOGR answers remained unchanged.

## Physical acceptance

Charlie confirmed all five checks passed using the same URL. Every
successful connection showed the expected path without certificate
warnings or manual CA installation.

| Device and network | Observed result |
|---|---|
| Steve with MagicDNS | Tailscale |
| Charlie’s Pixel 6 Pro on home Wi-Fi, Tailscale off | LAN |
| Charlie’s Pixel 6 Pro on cellular, Tailscale on | Tailscale |
| Charlie’s Pixel 6 Pro on cellular, Tailscale off | Unreachable as expected |
| Val’s Pixel 11 on home Wi-Fi without Tailscale | LAN |

The cellular check complements the listener and firewall inspection.
No router settings were changed.

## Operational follow-up

At the first actual renewal, check the certificate dates and trusted
responses on both paths. After the next routine reboot, confirm the
timer, firewall and diagnostic recover automatically. Neither event was
forced or observed during MP-02A. Both are routine follow-up observations
and MP-02A is closed.

## Google callback outcome

[Google's web flow](https://developers.google.com/identity/protocols/oauth2/web-server)
uses an exact registered HTTPS redirect reached by the browser.
[OAuth policy](https://developers.google.com/identity/protocols/oauth2/policies)
requires an owned or authorized domain. The [public suffix list](https://publicsuffix.org/list/public_suffix_list.dat)
includes ts.net. If [brand verification](https://developers.google.com/identity/protocols/oauth2/production-readiness/brand-verification)
requires proof for the registrable tailnet domain, a certificate for the
machine alone does not establish that proof. [MP-02B](wst-mp02b.md)
subsequently confirmed registration and successful Google sign-in on
the existing hostname for both household listeners.
