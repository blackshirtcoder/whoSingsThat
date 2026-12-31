# MP-02B — Google sign-in feasibility

**Accepted and closed December 31, 2026.** Charlie and the architect
selected Google OIDC for the personal player. Keep the [private sign-in
prototype](https://wxclock-ts.tail0ef8e2.ts.net/) operational on wxclock
for MP-03. Local passwords and alternative HTTPS hostnames are no longer
planned. This replaces only the fixed page from [MP-02A](wst-mp02a.md).
The operational game and its administrators have no new identity or access.

[MP-03](wst-mp03.md) now extends this diagnostic. Use its rollback steps
first to restore the accepted sign-in page from `c004f16`.
The disposable store, fixed enrollment configuration and exclusion of
administration below describe the prototype. The [v1.1.0 specification](music-player.md)
adds durable listener management and separately authorized HTTPS administration.

## Registration outcome

Charlie created the WST Music Player project and an External, Testing
web application client. Google accepted the following sole redirect URI
without requiring public ingress or proof of ownership of the tailnet
domain during this test.

```text
https://wxclock-ts.tail0ef8e2.ts.net/auth/callback
```

Leave JavaScript origins empty. The browser returns to the private
callback. Wxclock needs outbound HTTPS for Google discovery, code exchange
and signing keys. No other Google services, offline access or profile
scope are requested. [Google's audience rules](https://support.google.com/cloud/answer/15549945?hl=en)
exempt this identity-only subset from the ordinary test-user list and
seven-day expiry rules. Personal mode would exclude Val. The local
allowlist remains essential. No claim is made about a future public launch
or [brand verification](https://developers.google.com/identity/protocols/oauth2/production-readiness/brand-verification).
Revisit Google policy before changing scopes or publishing.

## Boundaries and behavior

- [Prototype files](../deploy/wxclock/mp-auth/). Caddy keeps the MP-02A
  bindings, TLS helper, timer, private DNS and firewall. GET/HEAD serve
  /, /protected and /denied. POST starts, switches or ends a session under
  /auth/start, /auth/switch and /auth/logout. Only GET /auth/callback
  accepts a query. Other routes are denied. No proxy to WST.
- A single Starlette/Uvicorn process runs as dynamic user mp-auth.
  systemd supplies an inherited Unix socket /run/mp-auth.sock, root
  and mp-ingress group, mode 0660. Only Caddy is granted that supplemental
  group. The app checks the exact host, HTTPS forwarding header and exact
  browser Origin on every POST. No general proxy-header trust. No TCP
  backend, API docs, debug routes, scripts or remote assets.
- [Authlib](https://docs.authlib.org/en/stable/oauth2/client/web/starlette.html)
  handles [Google OIDC](https://developers.google.com/identity/openid-connect/openid-connect)
  with openid email, authorization code and PKCE S256. A separate opaque
  cookie binds a one-use in-memory state, nonce and verifier to the browser
  for ten minutes. At most 64 attempts survive. Restarting the worker
  cancels pending sign-ins. Validate the signed ID token with the Google
  keys, issuer, client audience, nonce and expiry. Discard provider tokens.
- Private SQLite at /var/lib/mp-auth/listeners.sqlite3 holds two internal
  UUIDs and their optional issuer/subject links. First enrollment requires
  the exact preapproved [Google-verified Gmail or hosted address](https://developers.google.com/identity/gsi/web/guides/verify-google-id-token).
  Third-party addresses without Google authority need separate owner review.
  Once linked, authenticate by issuer and subject. Editing the email list
  cannot relink or revoke an enrolled subject. Disable a lost account
  before any reviewed relinking. Preserve its UUID.
- The browser receives a random host-only Secure, HttpOnly, SameSite=Lax
  cookie. The database holds only its digest, a separate display label,
  listener reference and times. Each protected request checks listener
  enablement and both expiry limits. Activity renews a 30-day idle window
  up to 90 days from sign-in. Device labels identify sessions, not hardware.
  Sign out invalidates that session. Switch revokes it before opening the
  chooser. Neither signs out of Google. A disabled listener loses all
  sessions. Do not rely on Google logout for local revocation.
- The sign-in button uses Google's [official supplied asset](https://developers.google.com/identity/branding-guidelines)
  locally. Caddy disables request and HTTP error logging for this prototype.
  Uvicorn access logs and worker output are disabled. Callback responses set
  no-referrer and redirect to a clean path. Responses are no-store. Never
  paste callback URLs, tokens, cookies, response headers or client JSON
  into diagnostics. These restrictions trade debugging detail for privacy.

## Operator procedure

Keep WST's venv, schema, backup tool and deployment membership unchanged.
The isolated state is disposable. Its loss resets both test IDs, links
and sessions. Preserve it across ordinary updates. No production music,
listener data or credentials belong in test fixtures.

1. On Steve download the Google web client JSON privately outside the
   checkout. Run `python3 deploy/wxclock/mp-auth/install_credentials.py`
   from the repository root in a trusted terminal. Enter the path without
   quotes and confirm both exact emails at the hidden prompts. The helper
   restricts the local file to 0600 and installs only the needed fields
   via SSH standard input to root-owned /etc/mp-auth/google.json, mode
   0600 inside 0700. Keep the download in secure owner storage or remove
   it after installation. No client secret in arguments, environment,
   /etc/wst/wst.conf, tracked files or WST backup packages.
2. On wxclock create the dedicated system group mp-ingress if absent.
   Install app.py, listener.py, google.svg and requirements.txt root-owned
   0644 in /opt/mp-auth (0755). Use system Python 3.14 to create
   /opt/mp-auth/env with `python3 -m venv /opt/mp-auth/env` on a fresh
   installation. From /opt/mp-auth run as root
   `env/bin/python -I -m pip --isolated install --only-binary=:all: --require-hashes -r requirements.txt`
   and `env/bin/python -I -m pip check`. Review dependency updates separately.
3. Install mp-auth.socket and mp-auth.service under /etc/systemd/system.
   Keep a verified copy of the original MP-02A Caddyfile as
   /etc/mp-https/Caddyfile.mp02a. Install auth.conf under
   /etc/systemd/system/mp-https.service.d and the new Caddyfile under
   /etc/mp-https. Unit and configuration files are root-owned 0644.
   Validate, reload unit definitions and restart only the prototype.
   The existing HTTPS service pulls in the socket at startup. First
   access starts the worker. No additional boot enablement is needed.

```sh
sudo systemd-analyze verify /etc/systemd/system/mp-auth.service /etc/systemd/system/mp-auth.socket /etc/systemd/system/mp-https.service
sudo env CREDENTIALS_DIRECTORY=/run/mp-https-tls /opt/mp-https/caddy validate --config /etc/mp-https/Caddyfile --adapter caddyfile
sudo systemctl daemon-reload
sudo systemctl start mp-auth.socket mp-auth.service
sudo systemctl restart mp-https
sudo systemctl is-active mp-auth.socket mp-auth mp-https mp-https-input mp-https-cert.timer
```

To rotate a secret, create a replacement for the same client in Google
Auth Platform, download it immediately and repeat step 1. Restart only
mp-auth to refresh LoadCredential, verify a fresh login, then retire the
old secret. If lost, replace it through Google. Never recover it from WST.
If compromise is suspected, revoke affected app sessions separately.

For local operations on wxclock use the nonsecret device label from the
diagnostic or list. The list includes expired rows until next login.
The following commands are separate examples. Re-enabling access requires
a new sign-in.

```sh
sudo /usr/bin/python3 -IB /opt/mp-auth/listener.py list
sudo /usr/bin/python3 -IB /opt/mp-auth/listener.py revoke DEVICE_LABEL
sudo /usr/bin/python3 -IB /opt/mp-auth/listener.py disable LISTENER_NAME
sudo /usr/bin/python3 -IB /opt/mp-auth/listener.py enable LISTENER_NAME
```

## Return to the accepted HTTPS page

Verify Caddyfile.mp02a matches the repository's mp-https/Caddyfile.
Restore it as /etc/mp-https/Caddyfile. Move only auth.conf out of the
mp-https.service.d directory. Run `sudo systemctl daemon-reload`, restart
mp-https, then stop mp-auth.socket and mp-auth.service together. Recheck
both addresses for the fixed page and confirm the auth paths are gone.
Retain the certificate, timer, DNS and firewall.

For permanent retirement first confirm destruction of test identities.
Clean StateDirectory with systemd while the service is stopped and its
unit still installed. Then remove the two mp-auth units, reload systemd,
remove the dedicated group after checking its use, retire the client in
Google and remove the private credential file and /opt/mp-auth.
Do not touch /var/lib/wst or Tailscale state.

## Verification

Use the isolated Python 3.14 environment with the hash-pinned runtime
requirements and pytest 9.2.0 on Steve. From deploy/wxclock/mp-auth run
`python -B -m pytest -c /dev/null proof_checks.py -q -p no:cacheprovider`.
The separate filename avoids importing optional dependencies in WST's
normal suite. Check the owner helper against Steve's Python 3.10.

- 21 isolated checks passed using disposable SQLite and simulated provider
  HTTP responses with signed test assertions. Coverage includes PKCE,
  state binding and replay, nonce, issuer, audience, signature, expiry,
  enrollment, unknown accounts, two devices, switching, logout, restart,
  revocation, disabling, CSRF, ingress checks and installer privacy.
- Both trusted addresses passed live redirect and denial checks. Protected
  access without a session returned 401. A bogus callback did not authenticate.
  The Unix socket denied a normal local user. No backend TCP listener.
  Fresh Firefox and Chromium profiles reached Google's actual sign-in page.
  No credential values or callback indicators were found in the inspected
  service journals.
- WST 1.0.0 remained on schema 0004. WST, OTT and tailscaled kept their
  PIDs. Both paths returned 200 on 8000, 8001, 8080 and 8741. KOGR public
  and household answers and public delegation remained unchanged. No
  router, KOGR, barney, Liquidsoap or Icecast changes were made.

### Physical acceptance

Charlie completed genuine Google sign-in on Steve. The protected link
returned JSON. Closing that tab and reopening the original URL returned
the same listener and device label without another Google prompt. The
raw JSON was confusing as user feedback. A future user-facing check should
show a plain-language result.

Charlie also signed in from Firefox on his Pixel 6 Pro over cellular
with Tailscale. He saw the same listener ID and a new device label.
The isolated database confirmed two sessions for one listener. First use
was difficult on weak cellular service. Charlie could not find Google's
number-matching notification and completed the Google password prompt
after reopening Firefox. The cause of the missing notification is unknown.
No WST password was required.

Val's Pixel 11 reached the same URL in Firefox on home Wi-Fi without
Tailscale. Selecting the approved Google account and confirming the
information shared led directly to Welcome, Val, without a password
or number prompt. The server confirmed two distinct enrolled listener
IDs and three device sessions across the household.

On Steve, Switch account reopened Google's chooser. Selecting Charlie
again kept the listener identity and created a new session. Charlie
confirmed Sign out returned him to the sign-in page. He then signed back
in. The server showed the two unchanged phone sessions and a fresh
Steve session. Switching between two different approved accounts
in the same browser was verified with the simulated provider only.
A genuinely unapproved Google account has not been used. The refusal test
uses the simulated provider.

### Closeout verification

At closeout all 21 isolated checks passed again. Pi-hole and MagicDNS
returned their expected addresses. Both trusted endpoints redirected to
Google, rejected a mismatched callback and denied anonymous protected
access. The HTTPS service, firewall, renewal timer, authentication service
and Unix socket remained active. The private database passed its integrity
check with two enrolled listeners and three sessions. No restart or
repeat household sign-in was needed.
