# Assignment D3 — Independent web application and transport audit

**Architect review disposition:** Eight actionable findings reproduced, three medium and five low. The most consequential affect the only ready playback device, automatic reconnect during socket replacement, and server responsiveness during a locked SQLite read.

The complete suites passed **1,250 Python tests, 130 JavaScript tests, and all 12 browser regression suites**. The audit used commit `dcd47680715ca69b7caf4ba0a78c31f56f27b7ef` and evaluated the implementation against the approved trusted-LAN, single-process design. I reviewed the roadmap, the D1 and D2 closeouts, and the preserved reports. The findings below concern behavior distinct from the accepted corrections. [Approved roadmap](/home/chubbard/code/whoSingsThat/PROJECT.md:9120) · [D1 closeout](/home/chubbard/code/whoSingsThat/PROJECT.md:10416) · [D2 closeout](/home/chubbard/code/whoSingsThat/PROJECT.md:10658)

## Actionable findings

### D3-01 — A rejected speaker-disable request can fail audio preparation

**Medium.** One player action can make a viable song fail preparation when that device is the only ready output. The server can continue advertising the device as ready after the browser has cleared its capability.

- **Root cause.** Unchecking music output resets the local player before `set_audio_preference(false)` succeeds. If Play Song reaches the controller first, the server freezes the device into the target set and correctly rejects the late preference change. The rejection path leaves local capability cleared. Prepare then fails locally because the player is no longer initialized. [Production UI](/home/chubbard/code/whoSingsThat/src/who_sings_that/web/static/production-ui.js:1279) · [Disable workflow](/home/chubbard/code/whoSingsThat/src/who_sings_that/web/static/music-output.js:110) · [Server preference guard](/home/chubbard/code/whoSingsThat/src/who_sings_that/domain/engine.py:674) · [Browser preparation guard](/home/chubbard/code/whoSingsThat/src/who_sings_that/web/static/audio-player.js:143)
- **Reproduction and observed impact.** In live Firefox with synthetic MP3s, make the contestant the only ready output. Intercept the contestant’s outgoing disable request, click **Play Song** as Songmaster, then release the disable request when `prepare_audio` arrives. The server returned `illegal_state`, the contestant reported `audio_preparation_failed`, and the Songmaster received the authoritative preparation-failure event. [Reproduction log](/tmp/wst-d3-audit/audio_race.log)
- **Correction and regression.** Keep confirmed local capability until the authoritative preference change succeeds. Apply the local reset only to the same membership and connection. Test both FIFO orders. An accepted disable must exclude the device, while a rejected disable must leave it able to prepare and play.

### D3-02 — Automatic reconnect can take membership back from the replacement tab

**Medium.** An older tab can displace the newer tab and interrupt its control of the game. The single-authoritative-connection rule still holds, but the wrong tab can end up current.

- **Root cause.** The close handler recognizes replacement code `4001` and returns without retrying. During connection establishment, it also rejects the outstanding connect promise. The automatic retry caller catches that rejection and schedules another attempt because replacement did not mark retries stopped. [Close and retry handling](/home/chubbard/code/whoSingsThat/src/who_sings_that/web/static/socket-client.js:318) · [Server replacement close](/home/chubbard/code/whoSingsThat/src/who_sings_that/web/transport.py:309)
- **Reproduction and observed impact.** Start automatic reconnect in the original Firefox tab. Hold its successful `resume_player` result after the live server has bound the membership. Connect a newer tab using the same browser identity. The server closes the original tab’s recovering socket with `4001`. The original tab opens a third socket, retakes the membership, and disconnects the newer tab. A separate controlled WebSocket run also reproduced the extra attempt when `4001` arrived during identity establishment. [Live reproduction log](/tmp/wst-d3-audit/replacement_race.log) · [Controlled browser log](/tmp/wst-d3-audit/browser_probe.log)
- **Correction and regression.** Make replacement terminal for the automatic retry sequence before settling the connection promise. A subsequent explicit Connect should still work. Add coverage for replacement during identity establishment and membership restoration alongside the existing test for replacement after connection. [Existing replacement test](/home/chubbard/code/whoSingsThat/tests/js/socket-client.test.mjs:186)

### D3-03 — Idle scoring discovery blocks the server event loop on a locked database

**Medium.** An optional idle Scoring Guide read can delay unrelated HTTP, WebSocket, and timer work across the one supported server process.

- **Root cause.** Idle discovery calls the synchronous scoring configuration reader directly from WebSocket handling and from the projection callback. The database error is caught after SQLite finishes waiting on the lock. The projection callback is intended to enqueue delivery without blocking. [Discovery publication](/home/chubbard/code/whoSingsThat/src/who_sings_that/web/transport.py:349) · [Idle scoring read](/home/chubbard/code/whoSingsThat/src/who_sings_that/web/transport.py:475) · [SQLite scoring lookup](/home/chubbard/code/whoSingsThat/src/who_sings_that/database/scoring_configuration.py:40)
- **Reproduction and observed impact.** With the live server idle, hold `BEGIN EXCLUSIVE` on a second connection to its disposable SQLite database. Send `establish_identity` while scheduling a 100 ms heartbeat on the server loop. Identity ultimately succeeded, but the heartbeat ran at **5.009 seconds**. This measures process-loop delay rather than response latency on the requesting socket alone. [Transport reproduction log](/tmp/wst-d3-audit/transport_probe.log)
- **Correction and regression.** Move the idle lookup off the event loop and guard the resulting discovery with the projection or request generation. The approved fallback can still omit scoring when the read fails. Test that unrelated work progresses during the lock, that idle scoring returns after recovery, and that a late idle read cannot overwrite discovery for a newly created game.

### D3-04 — The entry Scoring Guide disappears after Discard Game or Close Game

**Low.** Players already connected can continue to create or join games, but they lose the approved entry guide until discovery is refreshed.

- **Root cause.** The invalidating projection publishes idle discovery while former participants are still registered as members. They therefore miss that discovery. The browser handles the invalidation by constructing a `no_game` record without scoring, which hides the guide. [Discovery recipient filter](/home/chubbard/code/whoSingsThat/src/who_sings_that/web/transport.py:349) · [Transport game cleanup](/home/chubbard/code/whoSingsThat/src/who_sings_that/web/transport.py:829) · [Browser invalidation](/home/chubbard/code/whoSingsThat/src/who_sings_that/web/static/production-ui.js:671) · [Guide visibility](/home/chubbard/code/whoSingsThat/src/who_sings_that/web/static/production-ui.js:719)
- **Reproduction and observed impact.** Connect with valid scoring defaults and confirm that the entry **Scoring Guide** is visible. Create and discard a game without reloading. The guide vanished on all 12 cycles and returned after reload and reconnect. A separate live Firefox run reproduced the same loss after **End Game** and **Close Game**. [Discard reproduction](/tmp/wst-d3-audit/browser_probe.log) · [Close reproduction](/tmp/wst-d3-audit/lifecycle_probe.log)
- **Correction and regression.** Deliver current idle discovery to the newly unbound sockets, ordered after invalidation and guarded against a newer game. Verify the guide for a former participant and an idle observer after both closure paths, including a rapid subsequent Create Game.

### D3-05 — An authorized media request loses its protected error response on a database outage

**Low.** The request fails safely with no media bytes or catalog details returned. It bypasses the protected-response headers required by the media contract and generates an unhandled ASGI error.

- **Root cause.** Capability validation and filesystem failures have an explicit protected response. The intervening catalog lookup has no handler for a database operational failure, so that exception bypasses the route’s response construction. [Media route](/home/chubbard/code/whoSingsThat/src/who_sings_that/web/media.py:15) · [Catalog lookup](/home/chubbard/code/whoSingsThat/src/who_sings_that/database/catalog.py:182) · [Approved HTTP behavior](/home/chubbard/code/whoSingsThat/PROJECT.md:2766)
- **Reproduction and observed impact.** Start a preparation for a synthetic track and fetch its issued capability successfully. Hold an exclusive lock on the isolated database and request the same authorized URL during preparation. The route returned plain HTTP `500 Internal Server Error` without `Cache-Control`, and the application logged a SQLite `OperationalError` traceback. [Transport reproduction log](/tmp/wst-d3-audit/transport_probe.log)
- **Correction and regression.** Map a catalog-read outage to a safe protected response, such as HTTP 503 with the existing private, no-store headers. Preserve the generic 404 for invalid capabilities. Inject a lock after authorization and verify status, headers, absence of media bytes and private details, and successful delivery on a fresh eligible request after recovery.

### D3-06 — An earlier speaker-check rejection can overwrite a successful replay

**Low.** A player can hear the replay but get a blocked-playback message and be unable to confirm that attempt.

- **Root cause.** Play Again starts a new `play()` attempt, but rejection callbacks only check whether the workflow is still `checking`. An earlier rejection can therefore fail the current attempt. [Replay and confirmation](/home/chubbard/code/whoSingsThat/src/who_sings_that/web/static/music-output.js:51) · [Playback rejection callback](/home/chubbard/code/whoSingsThat/src/who_sings_that/web/static/music-output.js:179)
- **Reproduction and observed impact.** In Firefox, load the production workflow with a controlled media double. Leave the first play promise pending, replay, emit `playing` for the second attempt, then reject the first promise. The current attempt moved to `error` with `playbackStarted` still true and reported that the voice recording was blocked. This reproduces the callback ordering with controlled promises. [Browser reproduction log](/tmp/wst-d3-audit/browser_probe.log)
- **Correction and regression.** Scope playback evidence and failures to the current check attempt. Invalidate that attempt on replay, dismissal, and reset. Verify that an earlier rejection cannot override a newer successful attempt, while a current failure still uses the approved message.

### D3-07 — Reusing one socket retains an identifier for every completed game cycle

**Low.** The retained records are small. Their count grows with successive games on a healthy, long-lived connection.

- **Root cause.** The server mailbox keeps its highest revision for each game UUID. Game cleanup clears memberships and accepted Play Song request IDs while leaving that revision map populated. The browser similarly adds retired game UUIDs to a set that is cleared at connection teardown. [Server revision map](/home/chubbard/code/whoSingsThat/src/who_sings_that/web/transport.py:98) · [Game cleanup](/home/chubbard/code/whoSingsThat/src/who_sings_that/web/transport.py:392) · [Browser retirement set](/home/chubbard/code/whoSingsThat/src/who_sings_that/web/static/socket-client.js:232)
- **Reproduction and observed impact.** Create and discard successive games over one socket. The live server retained **32 revision records after 32 cycles**, with zero active membership mappings. In a separate live Firefox run, the browser retained **12 retired UUIDs after 12 cycles**. The server session count returned to zero on disconnect. These are measured application records. The probes did not measure retained full games, audio buffers, detached DOM trees, or overall heap growth. [Server counts](/tmp/wst-d3-audit/transport_probe.log) · [Browser counts](/tmp/wst-d3-audit/browser_probe.log)
- **Correction and regression.** Retire revision records when their final outbound state can no longer be superseded. Bound browser retirement bookkeeping using the transport’s ordered membership transitions while preserving delayed-state rejection. Run repeated create/discard and finish/close cycles on one socket and assert bounded bookkeeping, correct final invalidation, and rejection of stale records.

### D3-08 — Audio Test leaves a pending evidence timer after rejected playback

**Low.** The diagnostic correctly reports failed audio enablement, then also emits an unhandled promise rejection. Its evidence listeners survive until an event or the short deadline.

- **Root cause.** The unlock method creates an evidence promise with five listeners and a two-second timer, then awaits `play()` first. When `play()` rejects, cleanup releases the unlock source, but the evidence promise is never awaited or canceled. [Unlock implementation](/home/chubbard/code/whoSingsThat/src/who_sings_that/web/static/audio-player.js:88) · [Evidence timer and listeners](/home/chubbard/code/whoSingsThat/src/who_sings_that/web/static/audio-player.js:547)
- **Reproduction and observed impact.** On the real Audio Test page in Firefox, inject a `NotAllowedError` for the blob-tone `play()` call. **Enable Local Audio** reported `failed`, followed by an unhandled `Audio output confirmation timed out.` rejection. A Node probe counted five listeners and one timer after the initial failure, with all five listeners removed at timeout and the source cleanup already called. [Firefox reproduction](/tmp/wst-d3-audit/diagnostic_browser.log) · [Listener counts](/tmp/wst-d3-audit/diagnostic_probe.log)
- **Correction and regression.** Give unlock evidence an explicit cancellation path used by early failure, reset, and supersession. Observe its rejection from the start of the attempt. Cover rejected and pending `play()` promises, reset, and rapid retry. Assert immediate timer and listener cleanup and zero unhandled rejections.

## Verified coverage and areas that cleared

| Area | Verification |
|---|---|
| HTTP and WebSocket transport | The Python suite covered malformed, binary and oversized commands, identity and current-socket binding, stale predecessor cleanup, command permissions, duplicate and delayed operations, bounded outbound delivery, send deadlines, snapshot ordering, and orderly lifespan shutdown. The accepted D1 cancellation, state ordering, stale FAILED, and cross-game discard regressions passed. |
| Production browser | Desktop and mobile viewport runs covered lobby discovery, playlist and playback settings, overlapped submissions, buzz, reveal, exact scoring boundaries, correction, final standings, winner rendering, invitation controls, and confirmation focus. Live Firefox runs covered refresh, Change Player and cross-game identity, Songmaster recovery, and restart. An additional back-navigation probe restored the existing host through explicit reconnect on both visits. |
| Audio and media | Coverage passed for capability scope, expiry and revocation, exact socket targeting, protected ranges in the normal path, pre-reveal privacy, missing files, path containment, and ordinary prepare/play/stop cleanup. The preview regressions exercised actual synthetic MP3 playback, popup reuse, source replacement, isolation between owner documents, and cleanup on owner navigation. |
| Administration | The browser suites covered catalog reconciliation, progress, cancellation, refresh, preserved filters and selections where required, sorting, assisted resolution, playlist composition and conditional save, portable import and export, rebuild, nested Game History dialogs, and Playback and Scoring. The accepted D2 path, assisted-resolution and portable size-limit regressions passed. |
| Delivery and startup | Entry cache policy, production and Administration module versions, and sound package-data checks passed. A wheel built from the audited commit reported package and OpenAPI version **v0.3.0**. Fresh initialization from that wheel reached **`0012_scoring_snapshots`** and passed SQLite `integrity_check`. Administration **v46**, Production **v31**, Audio Test **v3**, and sound assets **v2** matched the baseline. |

**Verification record.** Python **3.14.10**, SQLite **3.53.1**, **1,250 passed** in 257.93 seconds. Node.js **22.23.3**, **130 passed** across 18 JavaScript files. All **12 browser suites passed** with actual launched **Firefox 155.0** and **Playwright 1.56.0** on Linux. Those suites covered Administration, catalog mutations, Catalog Problems, rebuild, Catalog Songs, Game History, live lifecycle, Playback and Scoring, playlist sorting, portable playlists, presentation sorting, and production UI. The first presentation-sort invocation omitted the required Firefox argument. The corrected invocation passed. The checkout’s editable environment carried older package metadata, so the suites used current source with isolated v0.3.0 metadata that matched the newly built wheel. Ruff and Git whitespace checks passed. [Audit logs and reproduction scripts](/tmp/wst-d3-audit)

## Non-actionable maintainability observations

- Several Administration dialogs discard obsolete results through request identity or dialog state, while Game History also aborts superseded reads. The varied patterns make lifecycle review less uniform. The audit did not reproduce stale dialog updates in the exercised workflows.
- The production sound manager retains one page-owned audio context and caches a fixed set of decoded sound assets. Administration keeps the latest workspace or dialog state for reuse. These bounded, reachable objects are distinct from the measured per-game growth in D3-07. No unbounded detached-DOM, preview-element, or notification-buffer growth was demonstrated.
- The Administration run emitted the documented nonblocking Playwright `Target closed` warning during response teardown and exited successfully. No additional application failure accompanied it. [Administration run log](/tmp/wst-d3-audit/run_admin_regressions.log)

## Intentional limitations and deferred features

- The approved trust boundary is one WST process on a trusted LAN. Administration access is intentionally unauthenticated. Game commands retain their server-side identity and role checks. Public-Internet authentication, concurrent games, and crash recovery remain outside this release.
- In-flight authorized media transfers may finish after revocation. Protocol v1 handles post-READY playback failures locally. Catalog cancellation remains cooperative around filesystem calls. These are approved boundaries.
- The QR invitation investigation remains in production readiness. The known Firefox 142 layout differences remain in their existing disposition. D2-01 remains assigned to E for transactional initialization and safe retry. The approved player and Administration message conventions apply to any follow-up. [Roadmap and deferred work](/home/chubbard/code/whoSingsThat/PROJECT.md:9177) · [Message conventions](/home/chubbard/code/whoSingsThat/PROJECT.md:9289)

## Verification limitations

Headless Firefox and synthetic media verified software behavior. They leave physical audibility, mobile background suspension, NAS latency, and desktop popup placement unverified. The back-navigation probe loaded fresh documents and did not exercise restoration from the back-forward cache. The resource probes counted specific retained records and listeners rather than profiling the full browser heap. D3-06 and D3-08 used controlled media failures, so their frequency on physical devices is unknown. Every actionable finding was independently reproduced under the conditions stated.

## Final Git status and data protection

`git status --short --branch` reported `## master...origin/master` with a clean working tree and index. Both refs remained at `dcd47680715ca69b7caf4ba0a78c31f56f27b7ef`, **0 ahead and 0 behind**. No tracked files changed and no stage, commit, push, or tag operation was performed.

The development database and both retained backups matched their starting SHA-256 checksums, sizes, modification times, and change times. All databases, synthetic media, package builds, screenshots, and probes used `/tmp`. Existing music collections were outside the fixtures.

**Elapsed time:** approximately **11 minutes 25 seconds**. Assignment D3 is complete for architect review. Remediation and Assignment D4 remain pending authorization.
