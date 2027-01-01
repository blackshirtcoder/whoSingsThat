# MP-06 — Player presentation and standalone installation

**Presentation formally accepted by the owner and architect on December 31,
2026.** All supplied screenshots and icon variants are approved. No further
presentation changes were requested. MP-06 remains open pending physical
acceptance. The [v1.1.0 specification](music-player.md)
and [owner feedback](wst-mp05.md#owner-feedback-for-mp-06) guide this work.
Wxclock still serves v1.0.0 on schema 0004 and the independent MP-03 prototype.

## Presentation review

[Open the local screenshot gallery](mp06/review.html) in a browser from the checkout.

These are live interface captures from generated audio and synthetic
listeners on Steve. Phone dimensions are desktop browser viewports.

| View | Screenshots |
| --- | --- |
| Main player | [Portrait](mp06/mobile.png) · [Playing](mp06/mobile-playback.png) · [Liked](mp06/playing.png) |
| Navigation | [Administrator account](mp06/account.png) · [Artist index](mp06/artist-index.png) · [Search](mp06/search.png) |
| Long names | [Current recording](mp06/long-names.png) · [Search results](mp06/long-search.png) |
| Other sizes | [Compact phone](mp06/compact.png) · [Landscape](mp06/landscape.png) · [Tablet](mp06/tablet.png) · [Desktop](mp06/desktop-main.png) |
| Installation | [Launcher sizes and masks](mp06/icons.png) · [Installed desktop Chromium](mp06/installed.png) |

For interactive review use the [disposable HTTPS fixture](wst-mp05.md#review-on-steve)
on Steve. Restart from the checkout with the following command.

```bash
.venv/bin/python tests/browser/player_fixture.py
```

Open the printed loopback URL in a disposable profile. Accept the fixture
certificate for this URL only. Choose Alex for administrator access or Sam
for the ordinary listener. Select **Collection → Big Band Favorites → Next**
for the mockup example. All audio is synthetic, including the 3:36 tone
labelled In the Mood. Start at low volume. Use Ctrl-C to stop the fixture.
Sign out before choosing another identity. No Google or live catalog access
is needed. Review legibility, spacing, thumb reach and icon clarity.

## Interface

The player uses the gameplay palette from `production.css`, including
#142B59, #1D3971 and #FFD166. Inline vector buttons keep native button
semantics, focus outlines and accessible names. The primary action changes
between Play, Pause and Retry. A native range input shows progress in gold
and reports elapsed time and duration to assistive technology. The selected
thumb changes from an outline to a solid gold icon. Repeat retains a visible
mode label. Normal playback status remains available to screen readers.
Buffering, retry and failure messages remain visible.

The four source cards and preferences stay available during playback.
LRH expands to Least Recently Heard for assistive technology. Skip disliked
songs still applies at queue construction. The artist grid retains the
27 categories and disables empty initials. Back returns focus to the chosen
initial. Lists scroll inside dialogs, and long titles wrap. Short landscape
windows put browsing and playback side by side. Desktop width is bounded.

The account menu shows the listener and, for administrators, the role and
Administration link. Sign out revokes the session. The subsequent Google
sign-in requests account selection. The dedicated Switch account control
is gone. The server still enforces the [MP-04 boundary](wst-mp04.md#process-and-ingress).
The MP-05 audio transport, queue and credit modules are unchanged.

## App identity and installation

The [manifest](../src/who_sings_that/web/static/player.webmanifest)
identifies WST Music Player as `/player` with short name WST Music.
Root-relative URLs keep installation on the same HTTPS origin. The start
URL and scope are both `/` so signed-out startup, sign-in return, player
and administration are in scope. Root sends an authenticated session to
`/player` and offers sign-in otherwise. No credentials appear in the manifest.

The sign-in and player pages link the same manifest. On private HTTPS only,
Caddy and FastAPI allow unauthenticated retrieval of the manifest and
exactly three installation PNGs. The CSP permits same-origin manifests.
Player HTML, CSS, JavaScript, APIs and media remain protected. The game
listener rejects the installation files. Responses keep no-store policy.
[Firefox for Android's installability check](https://github.com/mozilla-firefox/firefox/blob/main/mobile/android/android-components/components/feature/pwa/src/main/java/mozilla/components/feature/pwa/ext/SessionState.kt)
supports this approach without a service worker. No offline layer, music
cache or background synchronization was added.

The [SVG source](mp06/headphones.svg) traces the approved headphones and
play silhouette in WST colors, without the screenshot margin. Inkscape
exported full-bleed square PNGs at 192 and 512 pixels. The 512-pixel
maskable version scales the foreground to 92% around the center. Both
browsers checked that every non-background pixel lies inside the
[maskable safe circle](https://developer.mozilla.org/en-US/docs/Web/Progressive_web_apps/How_to/Define_app_icons).
The source stays in documentation. The existing wheel includes the exports
and manifest. No new runtime dependencies, migration or backup membership.

## Verification on Steve

Use the [locked environment and Firefox override](development.md#firefox-regressions),
FFmpeg, OpenSSL and Playwright 1.56.0 with both Chromium and its headless
shell installed. The following command runs the player scenarios, including
the optional desktop install check.

```bash
PYTHONPATH="$PWD" uv run --locked --with playwright==1.56.0 python \
    tests/browser/run_player_regressions.py --install --screenshots "$(mktemp -d)"
```

- 1,487 Python tests, 162 Node tests and Ruff passed. Python covered
  logged-out and logged-in entry, installation metadata, PNG dimensions,
  game listener exclusions and the existing authentication, administration,
  simultaneous playback, gameplay and database checks.
- All 14 established Firefox runners passed. Administration emitted the
  previously documented Playwright `Target closed` teardown warning.
  After a batch wrapper stopped, separate runs confirmed gameplay
  enhancements, catalog rebuild and the production interface.
- Desktop Firefox 155.0 and Chromium 141.0.7390.37 passed the MP-05 scenarios
  and presentation checks. CSS sizes included 320×568, 360×640, 380×670,
  412×780, 412×915, 448×998, 600×960, 768×1024, 1366×900, 1920×1080,
  640×360 and 915×412. Additional checks covered 320×480 search scrolling
  and the 844×390 artist grid. The phone sizes approximate small and large
  Pixel layouts. Device scaling and browser chrome still need field checks.
- Checks included 44-pixel minimum interactive areas, horizontal overflow,
  accessible names, keyboard activation, Escape, restored focus, touch
  controls, long text, account visibility, manifest parsing and icon pixels.
- Chromium reported no installability errors. The runner installed, opened
  and removed the app in a temporary desktop profile with trust scoped to
  the fixture's ephemeral key. It explicitly chose the desktop standalone
  window preference and verified the display-mode query, retained session,
  paused resume at 1:24, playback and sign-out to another listener.
- Rebuilt and installed the wheel offline in a fresh Python 3.14.10
  environment. Verified dependency compatibility, restart, loopback TLS,
  Caddy CSP, Unix-socket routing, installation assets, protected JS, denied
  routes and revocation. No production credentials were used.

## Proposed physical evaluation and rollback

**Awaiting separate owner authorization.** This is a proposed two-hour
window starting at HTTPS cutover. The plan uses the repository records
for [private ingress](wst-mp02a.md), [Google sign-in](wst-mp02b.md) and
[the experimental player](wst-mp03.md#isolation). Confirm actual host
state before staging. No MP-06 host change or physical test has occurred.

1. **Preflight.** On Steve, build and test the isolated launcher, units,
   route configuration and rollback against disposable fixtures. On wxclock
   verify current services, routes, disk space, mounts and backup exclusions. Preserve
   and validate a root-only copy of the active Caddyfile and record its
   checksum. Stop before cutover on a material mismatch or failed check.
2. **Separate application.** Stage a wheel built from the reviewed code, isolated environment
   and temporary launcher in `/opt/mp-eval`. Use runtime-only systemd units
   `mp-eval.service` and `mp-eval.socket` under `/run/systemd/system`, a
   separate service identity and `/run/mp-eval.sock` (root:mp-ingress,
   0660). Initialize the normal application lifespan and serve only its
   private ASGI application. The production launcher expects a different
   socket. Leave its checks intact. No TCP listener or development login.
3. **Disposable data.** Initialize a fresh schema 0005_player database
   under `/var/lib/mp-eval`. Use a one-time staging step to verify and
   copy only the 15 approved MP-03 recordings using the existing queue
   manifest and mount list. Use independent files, a small playlist and
   read-only media access. No production database access, music sync or
   prototype identity, session or trace import. Deny the running evaluator
   access to WST and prototype storage, the original music tree and backups.
   Deliver the existing `/etc/mp-auth/google.json` through systemd credentials.
   Use only Charlie and Val's approved addresses, with Charlie as administrator
   and Val as listener. Require real Google sign-in and fresh evaluation
   sessions. Keep credentials, codes and cookies out of logs and artifacts.
4. **Temporary ingress.** Validate a separate `/run/mp-eval-ingress/Caddyfile`
   and use a runtime-only `mp-https.service.d/90-mp-eval.conf` override to
   validate and run it. Leave `/etc/mp-https/Caddyfile`, the existing
   `auth.conf`, `mp-auth.service`, `mp-auth.socket`, `/run/mp-auth.sock`,
   prototype files and data intact. Arm a timed rollback before restarting
   `mp-https.service`. Keep the same private hostname, binds, credentials,
   certificate renewal, firewall, DNS and Google callback.
5. **Window impact.** The prototype is unavailable over HTTPS during the
   window. Close its tabs first. Root, denial and auth routes go to the
   evaluator. The [MP-06 route allowlist](../deploy/wxclock/player/Caddyfile)
   serves the player, installation assets, protected media and APIs, and
   administrator-only access to the disposable WST administration interface. Prototype
   `/protected`, `/player.js`, `/audio/1` through `/audio/15` and `/events`
   are unavailable. Check route denials, authenticated boundaries and
   ordinary service access before phone testing. No changes to WST v1.0.0,
   schema 0004, port 8000, OTT or KOGR.
6. **Rollback.** Restore immediately on a failed isolation or availability
   check, owner request, completion or timeout. Remove only the evaluation
   ingress override, reload systemd, restart `mp-https.service` and verify
   the original configuration checksum, prototype sign-in and playback,
   evaluation route withdrawal and existing service access. Stop and remove
   only evaluation units, code, credentials supplied at runtime and disposable
   data. Retain sanitized results. The timer provides a fallback if the
   operator disconnects. Do not extend the window without authorization.

The hostname and browser origin are shared. The prototype uses
`__Host-mp-*` cookies and the evaluator uses `__Host-wst-*`. The browser
can send both sets to the same host. Neither backend should consume the
other's session. Use fresh evaluation listener IDs for local queues. At
normal completion, sign out and remove the evaluation home-screen app
before rollback. Do not clear the whole origin. Removing the icon may
leave browser-local evaluation state. Emergency rollback takes priority
over phone cleanup.

### Phone checks after authorization

Only during the approved window, use normal Firefox on Android at
<https://wxclock-ts.tail0ef8e2.ts.net/>. Follow [Mozilla's installation
instructions](https://support.mozilla.org/en-US/kb/use-web-apps-firefox-android)
to choose Install from the menu and add the icon. Check the launcher mask
and open from the home screen. Record device, Firefox version and outcome.

- On the Pixel 6 Pro verify a standalone window without browser navigation,
  Google selection and return, session reuse, ordinary playback, automatic
  advancement in the background and while locked, notification and lock
  screen transport, and Bluetooth controls. Pause, close and reopen to
  check the saved queue and position.
- On the Pixel 11 verify installation, sign-in, independent preferences and
  queue while the first phone plays, then a locked transition and resume.
  Record any browser handoff or layout differences. Keep the known
  [Chrome limitation](wst-mp03.md) separate from Firefox results.

Carry accepted evidence into MP-07 with the tested build IDs. Start later
integrated review with outstanding issues, authentication and administration
boundaries, gameplay coexistence and [recovery rehearsals](wst-mp04.md#integration-still-required).
MP-07 has not started.
