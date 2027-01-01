# MP-06 — Player presentation and standalone installation

**WST-MP-06 formally accepted and closed by the owner and architect
January 1, 2027.** They approved the presentation, all screenshots and
icon variants on December 31, 2026. Final acceptance covers standalone
PWA installation, physical playback, authentication, listener isolation,
queue restoration, listening statistics and evaluation cleanup.
Both corrections are approved. Commit `5a2ad66` prevents stale play-credit
warnings from carrying over to a new play. Commit `b294a29` keeps the
Media Session active during automatic recording changes.

The [v1.1.0 specification](music-player.md) and
[owner feedback](wst-mp05.md#owner-feedback-for-mp-06) guided the work.
Wxclock still serves v1.0.0 on schema 0004. The independent MP-03
prototype is back on private HTTPS.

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
The presentation build retained the MP-05 audio transport, queue and
credit modules. See the [subsequent playback test](#second-locked-transition-january-1).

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
  Pixel layouts. See the physical results below for the installed apps.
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

## Physical evaluation and rollback

**Authorized by the owner and architect.** The owner requested a fresh
48-hour window on January 1, 2027. The host confirmed automatic rollback
for **January 3 at 08:18:57 PST** before and after the HTTPS restart.
Testing and device cleanup finished early. The original experimental
environment was [restored January 1](#evaluation-closeout) and the
fallback timer retired.
The [evaluation files](../deploy/wxclock/mp-eval)
are separate from the WST distribution. The procedure uses the existing
[private ingress](wst-mp02a.md), [Google sign-in](wst-mp02b.md) and
[experimental player](wst-mp03.md#isolation).

### Window history

- **December 31, 2026.** No physical testing took place. The two-hour
  timer fired at 20:27:44 PST. Systemd recorded successful completion at
  20:27:46. The original HTTPS configuration was restored, the evaluation
  service and socket stopped and the disposable application, recordings,
  credentials and database were removed.
- **January 1, 2027, before restaging.** Verified the completion markers,
  original configuration and application checksums and 15 readable,
  read-only media mounts under the prototype's service identity. From
  Steve both private addresses returned the MP-03 sign-in page, 401 for
  protected JS and all 15 audio routes, and 404 for evaluation routes.
  Authenticated audio playback was not exercised. Port 8000 served WST.
  Stopped the elapsed timer and removed the verified temporary unit files
  and ingress staging directory. Confirmed all four units absent after
  reload and no remaining evaluation paths on wxclock.
- **January 1 at 08:18:57 PST.** Armed the new timer with a fresh
  evaluation identifier. Reused the verified wheel below with a new
  installation, database, listener IDs and independent recording copies.
  Repeated the Firefox cleanup and rollback rehearsal, offline package
  checks, systemd and Caddy validation, database and isolation checks,
  private socket and both live HTTPS checks. All passed. The original
  MP-03 and WST processes remained running.

### Deployment evidence

- Steve built the wheel from `2e8a2eb` with the existing distribution
  version. Its SHA-256 is
  `a466b8d66ed906f37c7f3c30a55349eaf4e6b7a128aa2386bbcd338c0717b3d4`.
  The offline install, package hashes, dependency check, Ruff, shell
  syntax and 28 focused player tests passed.
- [checks.py](../deploy/wxclock/mp-eval/checks.py) passed on Steve with
  synthetic tracks, test credentials and local Caddy TLS. It checked
  changed-source rejection, the rollback script with temporary paths
  and simulated service commands, real socket routing, a 15-entry playlist,
  HTTP 206 and scoped Firefox cleanup including session revocation.
  Run unprivileged with `CADDY` and `WST_TEST_FIREFOX` pointing to test
  executables, `CREDENTIALS_DIRECTORY` containing a disposable localhost
  certificate and key as `chain.pem` and `key.pem`, and
  `uv run --locked --with playwright==1.56.0 python deploy/wxclock/mp-eval/checks.py`.
- Wxclock validated both Caddy configurations and the runtime systemd units.
  The evaluation Caddyfile changes the player template's socket to
  `/run/mp-eval.sock`. Verified the dynamic service user's access to its
  private database and read-only media mount and denial of the original
  music, service storage, backup, TLS and configuration paths. The new
  database passed integrity and foreign-key checks with 15 recordings,
  two authorized listeners with the expected roles and zero initial sessions.
- The private socket passed before switching. After switching, Steve checked
  TLS over both LAN and Tailscale. Root, manifest, standalone settings,
  three PNGs, Google discovery and authorization redirect with PKCE and
  account selection passed. Cross-origin sign-in was rejected. Unauthenticated
  requests to player assets, media, cleanup and administration were denied
  or led to sign-in. Prototype, documentation and game socket paths returned
  404. Port 8000 still served the game and original administration. Neither
  the WST nor MP-03 backend process restarted. Google completion and Android
  behavior require the phones.

### Isolation procedure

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
6. **Rollback.** Restore on failed isolation, evaluation service failure,
   owner request, testing and cleanup completion or timeout. Continuous
   WST availability is optional during development and acceptance testing.
   Preserve production data and the original installation. Remove only the evaluation
   ingress override, reload systemd, restart `mp-https.service` and verify
   the original configuration checksum, prototype sign-in and playback,
   evaluation route withdrawal and existing service access. Stop and remove
   only evaluation units, code, credentials supplied at runtime and disposable
   data. Retain sanitized results. The timer provides a fallback if the
   operator disconnects. Do not extend the window without authorization.

### Phone checks

Only during the approved window, use normal Firefox on Android at
<https://wxclock-ts.tail0ef8e2.ts.net/>. Follow [Mozilla's installation
instructions](https://support.mozilla.org/en-US/kb/use-web-apps-firefox-android)
to choose Install from the menu and add the icon. Check the launcher mask
and open from the home screen. Record device, Firefox version and outcome.
Choose **Playlist → Listening test** and play. Seek near the end of a
recording to shorten the wait for a natural transition.

- On the Pixel 6 Pro verify a standalone window without browser navigation,
  Google selection and return, session reuse, ordinary playback, automatic
  advancement in the background and while locked, notification and lock
  screen transport, and Bluetooth controls. Pause, close and reopen to
  check the saved queue and position.
- On the Pixel 11 verify installation, sign-in, independent preferences and
  queue while the first phone plays, then a locked transition and resume.
  Record any browser handoff or layout differences. Keep the known
  [Chrome limitation](wst-mp03.md) separate from Firefox results.

### Initial phone observation, January 1

The owner installed the PWA on a Pixel 6 Pro, launched it from the Android home screen,
signed in with Google and started the Listening test playlist. After
seeking to about 20 seconds before the first song ended and locking
the phone, the owner heard the transition and about 3–5 seconds of the
second song, followed by silence. This transition does not establish
sustained locked playback. The launch icon had a Firefox badge and Firefox
was the default browser. The exact browser and version were not measured.

Before unlock, HTTPS and the evaluation worker were active with no
restarts. Only the first sequential recording had a credited play.
The second evaluation copy decoded locally for 217.44 seconds. Each
of the first 45 seconds contained audio, as did seconds 58–68.

The lock-screen card showed the second song and roughly 20% progress.
After unlock the player showed **Retry**, a stationary 1:02 and
“Recording unavailable. Check your connection, then retry.” One tap
restored sound immediately on Undercover Angel by Alan O’Day. The owner
paused at 1:49 and observed “A play could not be saved.” The second
song still had zero credited plays. Elapsed time on a display alone
cannot establish audible playback or the time the warning appeared.

In a disposable fixture on Steve, a pause followed by a simulated media
error at 1:02 reproduced the same Retry state. Desktop Firefox and Chromium
both resumed the same occurrence and credited it once with the accelerated
threshold. In a separate Firefox run, blocking all four credit submissions
produced the save warning before Pause. Reconnection after exhaustion did
not resubmit the credit. This is one way to produce the warning. The
phone's media error code and request outcomes remain unknown because the
evaluation build has no MP-03 event trace.

### Foreground comparison, January 1

The owner reselected the playlist on the same phone, sought near the end
of the Al Stewart recording and kept the installed player visible and the
phone unlocked. The transition completed normally. Undercover Angel played
continuously until the owner paused at 1:20. The warning was visible by
1:10. Its onset was unknown.

The evaluation database showed that the first song advanced from one
credited play to two and the second from zero to one. Both submissions
succeeded in this run. The evaluation build leaves a previous credit
failure visible through playlist selection, automatic advancement and a
successful submission. This explains why the warning could remain even
when the new play was credited. The [locked retest](#pixel-6-pro-retest-january-1)
passed after the Media Session correction.

On Steve the player now clears the play warning on a new occurrence,
labels a delayed failure as an earlier play and clears that warning on a
successful current credit without removing unrelated notices. This change
does not alter retries, playback or credit accounting. The initial phone
runs used the original wheel. Steve passed 162 JavaScript
tests, 28 focused Python tests and the desktop Firefox and Chromium
player scenarios. The new test delays a rejection across a replay of
the same recording and verifies that the next successful save clears
only the credit warning. It passed separately on Firefox after correcting
test timing. Chromium also passed its standalone installation check.

### Second locked transition, January 1

Undercover Angel resumed from 1:20 and finished normally with the phone
locked. Bananarama's Venus began automatically. The owner timed less than
four seconds of audible playback before silence. On unlock the owner
heard Venus resume without tapping Play, saw about 0:48 and a brief
buffering message, then saw the previous save warning. The owner paused
at 2:11.

The third recording decoded through 228.65 seconds with audio at the
reported interruption. Both services stayed up. At 08:57:52 PST Venus
had zero credits. At 08:58:13 the server had received one credit with
a qualification timestamp near 08:57:11. This is evidence of a delayed
submission and client-reported progress. It cannot establish how much
audio reached the listener. Both locked transitions failed while the
foreground comparison passed.

Desktop Firefox and Chromium showed the player explicitly setting Media
Session to playing, none, paused, playing, none for two successive songs.
The MP-03 prototype kept the session active during the transition. The
candidate restores that behavior, sets metadata before changing the source
and avoids a redundant pause and a premature queue completion announcement.
The browser regression checks for both playing events and a single final
stop. See the [Pixel 6 Pro retest](#pixel-6-pro-retest-january-1) below.

### Evaluation update, January 1 at 09:02 PST

After the second locked interruption the disposable application received
`player.html`, `player.js` and `player-audio.js` from `b294a29`, including
the warning correction in `5a2ad66`. The original wheel and installed
backend stayed in place. Only the evaluator's static files changed.
The original three files and before/after checksums were kept under
`/opt/mp-eval/protected/handoff` for reversal within this window.
Rollback removed these with the evaluation tree. The update preserved
the systemd deadline and original ingress configuration.

Steve passed 162 JavaScript tests, 28 focused Python tests, Ruff,
the desktop Firefox and Chromium player scenarios and standalone
Chromium installation. The running evaluation identity verified all
three replacement hashes. LAN and Tailscale HTTPS checks passed,
including denial of anonymous access to both scripts, media and APIs.
No services restarted. The previous paused position was 2:11 on Venus.

### Pixel 6 Pro retest, January 1

The owner heard Venus advance automatically to Walking Down Your Street
by The Bangles. The new recording remained audible past 1:15 with the
phone still locked. At 09:06:50 PST the evaluation database already
showed one credited play for that recording. Venus still had one credit.
The owner then heard Big Bad Voodoo Daddy start and continue playing.
At 09:08:57 PST the database showed one credit each for Venus, The
Bangles and Big Bad Voodoo Daddy. The two new qualification timestamps
were 183 seconds apart, consistent with the 182.81-second Bangles track.
The owner confirmed audibility and the server confirmed credit. These
two transitions are encouraging evidence for the revised build. The
original failure mechanism remains unconfirmed.

During Big Bad Voodoo Daddy the owner woke the locked screen, paused
from the media card and let the screen go dark. After about 15 seconds
the owner woke the screen and resumed from the card without unlocking.
Playback continued normally. At 09:10:59 PST the recording still had
one credit with the original qualification time.

The owner unlocked the Pixel 6 Pro, returned to the home screen and
opened another app. Playback continued in the background. Pause and
Resume in the notification shade worked during Big Bad Voodoo Daddy.
The owner then heard the automatic transition to Bon Jovi, and the
open notification shade updated to It's My Life with the correct artist.
At 09:13:51 PST the evaluation database showed one play for each song.

With Bluetooth earbuds, Next selected Def Leppard's Animal. Previous
restarted Animal. A second Previous within the first three seconds
returned to Bon Jovi's It's My Life. At 09:15:35 PST Animal had no
credited plays and It's My Life had two, consistent with a short visit
to Animal and a qualifying replay after returning to Bon Jovi.
The owner paused It's My Life using the earbuds for about 20 seconds
and resumed from the same position. At 09:17:04 PST the play count was
still two and the qualification timestamp was unchanged.

The owner paused It's My Life at 2:01 in the foreground, swiped the
installed player away and relaunched it from the home-screen icon.
The same song opened paused at 2:01, resumed there on Play and was
paused again at 2:17. At 09:19:48 PST the evaluator still had one
session dating from the original sign-in. The play count remained two
and the last-heard time was unchanged. The owner confirmed the restored
queue position was 6 of 15. The standalone window showed the Android
notification bar without Firefox's address bar or navigation controls.

### Pixel 11 evaluation, January 1

The owner installed the PWA on Val's Pixel 11 and confirmed standalone
launch, Val's account with no Administration option and no music selected.
At 09:29:11 PST the evaluation database had one valid session each for
Charlie and Val. Only Charlie had administrator privileges. Both listeners
had Sequential, Repeat Off and Skip disliked songs enabled. Val had zero
counted plays and Charlie had eight before the simultaneous playback test.

With both phones unlocked, the owner paused the Pixel 6 Pro and Val's
Pixel 11 continued playing. At 09:32:11 PST Skip disliked songs was
off for Val and still on for Charlie. Val had one play of Al Stewart's
On the Border. Charlie still had eight total plays, including two for
Bon Jovi. Both sessions remained active.

With the Pixel 6 Pro paused and unlocked, the owner locked the Pixel 11.
The owner heard Undercover Angel start automatically at approximately
09:33:22 PST and continue for 75 seconds while locked, timed with a
stopwatch. At 09:34:10 PST
Val had one credit each for On the Border and Undercover Angel.
Charlie's count remained at eight.

The owner unlocked the Pixel 11 after 75 seconds, paused Undercover Angel
at 1:22, swiped the app away and reopened it from the home-screen icon.
It opened paused on the same recording at 1:22. At 09:36:16 PST Val's
original session remained active, Skip disliked songs was still off in
the database and both play counts were unchanged. Charlie's session,
preference and eight credited plays were unaffected.

The owner confirmed the restored Listening test queue showed 2 of 15
and Skip disliked songs remained unchecked. Play resumed at 1:22 and
the owner paused again at 1:32. At 09:37:59 PST Val still had exactly
one play of each recording, with the same last-heard times. Charlie
still had eight credits and Skip disliked songs enabled. This completed
the planned phone checks.

### Evaluation closeout

**January 1, 2027, all times PST.** The owner confirmed both phones
were cleaned up, both home-screen icons removed and WST tabs closed.
Unrelated Firefox tabs on Val's phone stayed open. At 09:44:50 the
disposable database had zero sessions, passed SQLite integrity checks
and had no foreign-key violations.

The authorized rollback service completed successfully at 09:45:01.
Only the HTTPS proxy restarted. The original Caddyfile checksum matched,
and MP-03 and WST kept their original backend processes. From Steve, LAN
and Tailscale HTTPS both returned the MP-03 sign-in page and required
authentication for the player script and all 15 audio routes. The tested
evaluation pages, assets, cleanup and API paths returned 404. The WST
game and administration pages on port 8000 both returned 200.

By 09:45:23 all four evaluation units, including the fallback timer,
were absent. No evaluation override, staging area, private socket,
runtime credentials, application, copied recordings or state directory
remained on wxclock. The original ingress controls and certificate timer
were active. All 15 original read-only mounts matched the prototype
inventory. The installed MP-03 media handler returned exact 1,024-byte
middle ranges with HTTP 206 for every recording under the original service
identity. No authenticated phone playback was repeated after restoration.

### Procedure used for the isolated window

1. **Before normal rollback**, pause and close the installed window and
   all other player tabs so they cannot save state again. On each phone
   use the same regular Firefox profile to open
   [evaluation cleanup](https://wxclock-ts.tail0ef8e2.ts.net/api/player/cleanup).
   If signed out, sign in at the root as the tested listener and return
   to cleanup. Tap **Remove evaluation queue and sign out** and verify the
   Google sign-in screen returns. Repeat for every tested listener in
   each profile. Remove the evaluation home-screen app and close its tabs.
   Report any removal error or separate app storage before ending the test.
2. The evaluation-only page requires a session. The button removes and
   verifies the current listener's `wst.player.v1.<uuid>` and `.queue`
   entries, including pending plays, then uses normal logout. The prototype
   uses `__Host-mp-*` cookies and the evaluator uses `__Host-wst-*` on the
   same origin. Preserve the prototype cookies, `mp03-recent`, other listeners
   and Google accounts. Do not clear the whole origin. Emergency rollback
   takes priority. If the window has closed, the cleanup page is unavailable.
   Record any remaining device cleanup separately. Server retirement
   invalidates the evaluation sessions but cannot remove local queues.
3. On completion request `systemctl start mp-eval-rollback.service` on
   wxclock while armed. The timer and evaluator failure trigger the same
   [restore script](../deploy/wxclock/mp-eval/restore.sh) independently.
   Check the `completed` marker in `/run/mp-eval-ingress`, absence of the
   override, evaluation socket, service credentials, state and application,
   and the original Caddyfile SHA-256
   `39bf66bfa14c589fd4a9a3e84351362631eb029ac115f420cd416935878e131a`.
   A reboot drops the runtime units and override. Check for residual
   evaluation files and their identity before removing them in that case.
4. From Steve recheck both HTTPS addresses for original sign-in, protected
   MP-03 routes including audio and withdrawal of evaluation routes.
   Recheck WST on port 8000. Confirm prototype playback with a retained
   session where available. Once verified, stop the evaluation timer,
   remove only the staged runtime units and ingress staging directory,
   reload systemd and record the result. Preserve the original services,
   configuration, databases, recordings and backups.

## Evidence for MP-07

Carry forward the [Pixel 6 Pro retest](#pixel-6-pro-retest-january-1)
and [Pixel 11 evaluation](#pixel-11-evaluation-january-1), including the
original interruptions and the successful retests. The phones used the
isolated `2e8a2eb` wheel with the [three updated player assets](#evaluation-update-january-1-at-0902-pst)
from `b294a29`, including `5a2ad66`. The Pixel 6 Pro sustained two
consecutive locked transitions and a background transition. The Pixel 11
stayed audible for 75 seconds after a locked transition. Both phones
restored their respective song, queue position and paused playback time.
The exact cause of the initial interruptions was not established.

**Include a sustained locked-screen listening session on the final
integrated build.** Use the installed player on Android and leave the
phone locked across successive natural track changes. Record the build,
device, browser version, elapsed listening time, audible transitions and
any interruptions. Check the corresponding play credits separately.
The earlier trials showed that a play credit alone cannot establish
audibility. Retain the accepted results for the other scenarios without
repeating the entire physical test matrix.

The isolated evaluation leaves integrated administration and gameplay
coexistence, migration, backup and [recovery rehearsals](wst-mp04.md#integration-still-required)
for later review. MP-07 has not started.
