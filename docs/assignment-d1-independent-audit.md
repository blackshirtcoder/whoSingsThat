# Assignment D1 — Independent game engine and lifecycle audit

Recommendation: Hold release approval for the audited scope pending corrections and focused re-verification.

I identified nine actionable findings, including three High-severity defects. The most significant is a reproducible controller failure following Songmaster recovery during scoring. It can occur during ordinary gameplay.

The architecture generally follows the approved design. The serialized controller, immutable scoring configuration, connection registry, and completed-history transaction provide sound foundations. Several defects arise where individually correct operations interact across state transitions.

| Severity | Findings |
|---|---:|
| Critical | 0 |
| High | 3 |
| Medium | 5 |
| Low | 1 |

All nine findings were reproduced through isolated experiments. No repository files were modified.

## 1. High-severity findings

### D1-01 — Songmaster recovery during scoring can terminate the controller

Severity High · Confidence High · Reproduced

Source

- engine.py:1963 — Songmaster-loss voiding
- engine.py:984 — subsequent preparation
- engine.py:3660 — completed-answer validation
- engine.py:3886 — preparation invariant
- controller.py:699 — fatal failure handling

Requirement: Sections 37 and 48 require unresolved scoring to be voided on Songmaster loss, preserving committed scores and allowing subsequent gameplay.

Defect: A scoring interruption preserves the revealed answer from the voided round. ROUND_COMPLETE explicitly accommodates this display. The next Play Song clears last_voided_round, then requires the display to match the previous completed round.

Reproduction

1. Start a game containing at least three eligible songs.
2. Complete and score the first song.
3. Buzz and reveal the second song.
4. Disconnect the Songmaster before accepting the score.
5. Reconnect the Songmaster and restore audio readiness.
6. Request Play Song.

The experiment reached the following failure:

DomainInvariantError:
AUDIO_PREPARING must preserve the last completed answer display

The engine had already entered AUDIO_PREPARING. The controller stopped accepting requests.

Consequence: The current game becomes unrecoverable through normal application operations. Restarting the server loses the unfinished game.

Minimal correction: Establish consistent previous-answer display semantics for a revealed Songmaster-loss void across ROUND_COMPLETE and AUDIO_PREPARING. Preserve the approved revealed-answer behavior until transition E replaces it.

Regression test: Complete one round, interrupt a subsequent scoring round, recover authority, and successfully prepare and play another song. Exercise both incumbent recovery and automatic succession. Verify the void, preserved score, displayed answer, deck pointer, and controller health.

———

### D1-02 — A transient catalog database failure can interrupt score commitment

Severity High · Confidence High · Reproduced

Source

- engine.py:1476
- engine.py:2687
- engine.py:2716
- start_game.py:238
- controller.py:238

Requirement: Sections 4.2–4.4 require atomic authoritative operations. Transition J must commit the score, consume the entry, and establish the destination state coherently.

Defect: Transition J changes committed points, completed-round history, the deck pointer, and active-round facts before entering ROUND_COMPLETE. Entry then performs a database-backed availability check. A database read failure escapes the operational-error handling and terminates the controller.

Reproduction

1. Reach scoring with additional deck entries remaining.
2. Hold an exclusive SQLite lock on the isolated database until its read timeout expires.
3. Accept the score.
4. Release the lock.

Observed result:

OperationalError: database is locked
State: ROUND_COMPLETE
Committed award: 157
Completed rounds: 1
Deck pointer: 1
Controller running: False

Consequence: The operation reports failure after changing authoritative game facts. Releasing the database lock does not restore controller operation.

Other transitions entering ROUND_COMPLETE share the same availability dependency.

Minimal correction: Complete fallible availability work before publishing irreversible transition changes, or introduce a bounded rollback mechanism for affected transitions. Treat recoverable catalog read failures as operational errors while maintaining coherent game state. Avoid converting database failures into permanent media skips.

Regression test: Inject a real SQLite read failure during score acceptance, timeout reveal, playback-client loss, and preparation acknowledgement. Verify consistent state, controller survival, retry behavior, and exactly-once consumption and scoring.

———

### D1-03 — Accepted playback settings can make completed history impossible to archive

Severity High · Confidence High · Reproduced

Source

- engine.py:791
- protocol.py:74
- playback_preferences.py:77
- models.py:297
- history.py:159

Requirement: Sections 18, 35, 42 and Decision 98 require valid playback settings and durable, recoverable completed-game archival.

Defect: Playback seconds are validated against the floating-point maximum. Remembered settings are persisted as text, while completed-game history uses SQLite signed integers. These representations accept different ranges.

Reproduction

1. Create a lobby.
2. Submit a playback duration of 9223372036854775808 seconds through the supported settings payload.
3. Observe successful validation and settings persistence.
4. End the game.

Observed result:

OverflowError: Python int too large to convert to SQLite INTEGER
State: FINISHED
Controller running: False

The production browser's ordinary editor constrains numeric input more tightly. The server accepts the demonstrated value independently.

Consequence: Finalization cannot archive the accepted settings. The uncaught exception stops the controller. The remembered value can also affect subsequent games after restart.

Minimal correction: Establish a shared, persistable upper bound for playback seconds across all settings entry points. Account for existing out-of-range remembered settings. Ensure archive conversion failures follow the existing recoverable persistence-error path.

Regression test: Exercise maximum supported seconds, one above the limit, SQLite overflow boundaries, pre-existing oversized remembered values, and completed-history archival after recovery.

## 2. Medium-severity findings

### D1-04 — Decimal rounding produces incorrect boundary awards

Severity Medium · Confidence High · Reproduced

Source

- scoring.py:140
- scoring.py:158
- scoring.py:210
- projections.py:253

Requirement: Section 34 specifies truncation after multiplication. Decisions 98–99 preserve the configured scoring arithmetic throughout each game.

Defect: Decimal division rounds the multiplier before multiplication by the base score. A repeating fractional multiplier can consequently produce a value infinitesimally below an exact integer.

Using the default configuration:

| Parameter | Value |
|---|---:|
| Playback duration | 30 seconds |
| Plateau | 10% |
| Maximum multiplier | 3 |
| Buzz elapsed time | 25.5 seconds |
| Both base score | 60 |
| Exact multiplier | 4/3 |
| Required award | 80 |
| Actual award | 79 |

The pure scoring function, engine award, and live preview all reproduced the incorrect result.

Additional examples include a 30-second duration with zero plateau at 20.5 seconds, yielding 97 instead of 98.

Consequence: An exact-boundary buzz can receive one fewer point, potentially affecting standings, ties, and recorded history. Exact boundary encounters are relatively infrequent with real monotonic clocks.

Minimal correction: Compute the final truncated award using exact rational arithmetic or an equivalent integer numerator/denominator calculation. Preserve the separate multiplier representation needed for display and history.

Regression test: Use an independent rational arithmetic oracle across configurable bases, multipliers, durations, and plateau values. Include exact boundaries and adjacent representable timestamps.

———

### D1-05 — Rejected preparation failure can revoke valid playback authorization

Severity Medium · Confidence High · Reproduced

Source

- controller.py:686
- controller.py:1197
- audio.py:107
- engine.py:2050

Requirement: Sections 30, 48 and 53 require terminal preparation responses, harmless stale-event rejection, and valid READY-client media authorization during playback.

Defect: The controller executes audio effects even after an expected rejection. Its FAILED-event handling unconditionally revokes the recipient's media capabilities regardless of whether the failure was accepted.

Reproduction

1. Prepare a song on a valid audio target.
2. Report READY and enter PLAYING.
3. Verify the media capability authorizes playback.
4. Deliver a late FAILED event for that preparation and connection.

The engine correctly rejected the event. The previously valid media capability subsequently raised MediaCapabilityUnavailable. The engine remained in PLAYING.

Consequence: Subsequent range requests may fail while the authoritative game continues. A delayed failure from a prior preparation can also affect a newer capability belonging to the same connection.

Minimal correction: Revoke media for accepted failure responses only, scoped to the corresponding preparation and recipient.

Regression test: Cover READY followed by FAILED, repeated FAILED, and an old preparation's FAILED response during a subsequent preparation and playback. Verify both authorization and game state.

———

### D1-06 — A delayed Discard Game command can discard a subsequent game

Severity Medium · Confidence High · Reproduced

Source

- protocol.py:130
- transport.py:964
- transport.py:974
- production-ui.js:1605

Requirement: Sections 4.1, 16.2 and 48 require stale-command rejection and applicable game-session identity validation.

Defect: cancel_game accepts an empty payload. The transport supplies whichever game UUID the socket currently owns. This prevents the engine from distinguishing an old discard request from a new one after that socket enters another game.

Reproduction

1. Create game A.
2. Discard A.
3. Create game B on the same socket.
4. Replay the original discard envelope, including its original request ID.

Both discard requests succeeded. Game B returned to NO_GAME.

Consequence: A delayed or duplicated destructive request can abandon the newer game without history. The requesting socket must still possess Songmaster authority.

Minimal correction: Require the originating game UUID on cancel_game, matching Finish Game, End Game, and Close Game. Validate it before dispatch.

Regression test: Replay an earlier discard against a later lobby and a later ROUND_COMPLETE game. Verify rejection and preservation of the newer game.

———

### D1-07 — Membership cancellation can leave a nonexistent connection authoritative

Severity Medium · Confidence High for the reproduced cancellation path

Source

- controller.py:615
- controller.py:652
- transport.py:763
- transport.py:836
- transport.py:404

Requirement: Sections 11, 13, 37 and 51.2 require accurate connection ownership, disconnect processing, and Songmaster recovery.

Defect: Controller submission deliberately shields accepted work from caller cancellation. If membership processing is canceled before transport binding, transport cleanup has no recorded membership to disconnect. The controller can subsequently complete the accepted membership operation.

Reproduction

1. Establish a transport session.
2. Queue Create Game.
3. Cancel the transport handler after submission and before membership binding.
4. Allow controller processing and transport cleanup to complete.

Observed state:

Game state: LOBBY
Songmaster connected: True
Authoritative connection registered: True
Physical sessions remaining: 0
Songmaster grace active: False

Consequence: A game may have an apparently connected Songmaster with no physical socket and no automatic succession timer.

I reproduced explicit task cancellation. Ordinary orderly WebSocket disconnects follow a different execution path and were not demonstrated to trigger this defect.

Minimal correction: Ensure accepted membership operations complete their binding or enqueue compensating, connection-scoped cleanup when the waiting transport disappears. Preserve the controller's accepted-work guarantee.

Regression test: Cancel create, join, reconnect, and Change Player at controlled points between submission and binding. Check registry consistency, successor protection, recovery timers, and domain membership.

———

### D1-08 — Replacing a pending membership snapshot can deliver an older role afterward

Severity Medium · Confidence High · Reproduced

Source

- transport.py:119
- transport.py:200
- transport.py:296
- socket-client.js:230

Requirement: Sections 52.6–52.7 explicitly require nonregressing state revisions and current recipient-specific synchronization.

Defect: The outbound mailbox retains a mandatory snapshot and a later-update slot. Replacing the pending snapshot with a newer membership snapshot leaves the older later-update slot populated.

Reproduction

Use a deliberately undrained outbound mailbox.

1. Alex creates a game, producing snapshot revision 1.
2. Jo joins, producing update revision 2.
3. Alex uses Change Player to become Pat, producing snapshot revision 3.
4. Drain the mailbox.

Observed delivery:

| Message | Revision | Recipient is Songmaster | Participants |
|---|---:|---|---:|
| Snapshot | 3 | False | 3 |
| Update | 2 | True | 2 |

The browser socket client accepts both payloads in delivery order.

Consequence: The replacement player may temporarily receive the former player's role and stale participant information. Server-side authorization still checks current membership.

Minimal correction: Reconcile pending state slots when inserting a replacement snapshot. Suppress superseded revisions and recipient captures. Add a defensive game-and-revision check at client ingress.

Regression test: Hold the sender, enqueue snapshot/update/replacement-snapshot sequences, then drain. Verify monotonically increasing revisions and correct recipient identity across Change Player, reconnect, and game replacement.

## 3. Low-severity finding

### D1-09 — An early grace-timer wake can leave recovery suspended indefinitely

Severity Low · Confidence High for the timer behavior, lower for occurrence frequency

Source

- controller.py:1968
- controller.py:1906
- engine.py:1842

Requirement: Section 37 requires automatic election after the ten-second grace period when eligible contestants are connected.

Defect: The grace timer sleeps once and posts its expiry event. An early wake can produce an event that the engine correctly rejects as premature. The timer then exits without scheduling another attempt.

The playback timer already handles this condition by rechecking the authoritative clock.

Reproduction: With an injected monotonic clock and a controlled sleep returning one microsecond early, disconnect the Songmaster while contestants remain connected. Process the expiry and advance the clock beyond the deadline.

Observed result:

Recovery status: RECONNECT_GRACE
Grace timer active: False
Rejected system events: 1

Consequence: Automatic succession may stall until another qualifying connection operation causes recovery evaluation.

Minimal correction: Apply the existing playback timer's remaining-time loop to Songmaster grace scheduling.

Regression test: Simulate early wakes, repeated early wakes, cancellation, and eventual deadline arrival. Require exactly one successful expiry and correct election.

## 4. Significant test-coverage gaps

The following gaps are distinct from the demonstrated defects.

| Area | Existing coverage | Missing protection |
|---|---|---|
| Multi-round recovery | test_songmaster_recovery.py:174 | Continue gameplay after a scoring interruption with an earlier completed answer retained. |
| Scoring boundaries | test_scoring.py:28 | Compare awards against an independent mathematical oracle, including recurring division. |
| Operational database failure | test_application_history.py:270 | Exercise failures during gameplay availability reads and actual conversion failures during archival. |
| Preparation rejection | test_application_audio_preparation.py:422 | Assert capability survival alongside engine-state preservation after rejected events. |
| Cancellation | test_application_controller.py:589 | Verify transport cleanup after the shielded controller operation completes. |
| Outbound ordering | test_outbound_delivery.py:83 | Replace a pending snapshot after a coalesced update has already been queued. |
| Timer reliability | test_application_buzz_timeout.py:515 | Apply equivalent early-wake testing to Songmaster recovery. |
| Lifecycle replay | test_websocket_transport.py:2724 | Replay destructive requests across successive games on one retained socket. |

### Tests that may encode incorrect assumptions

Scoring preview consistency. The preview test derives its expected award from the same calculate_points implementation used to generate the cutoffs. It verifies agreement successfully, including agreement on an erroneous result. Retain this test and supplement it with independently calculated expectations.

Scoring acceptance compatibility. Existing tests directly accept a supplied scoring choice without a separately projected selection. Sections 33 and 40 describe committing the displayed provisional contribution, while Sections 51.4 and 52 explicitly preserve the earlier combined selection-and-acceptance API. The implementation follows that compatibility provision. I have not classified this documented compatibility behavior as a defect.

Recovery normalization. Verifying that each interrupted state normalizes successfully does not establish that the resulting state can continue through a subsequent round. D1-01 demonstrates the missing continuation check.

## 5. Nonblocking maintainability observations

- Rejected-event retention. controller.py:337 and controller.py:2036 retain an unbounded list of exception objects. I confirmed that a rejected preparation event's traceback retained a discarded game through its frame locals. A bounded diagnostic record with detached exception information would reduce long-running memory retention.
- Duplicated availability work. engine.py:590 and engine.py:2723 perform separate candidate scans during Start Game. Besides the duplicate work, these introduce two observations of mutable filesystem availability within one transition.
- Transition failure classification. The distinction between expected rejection and fatal controller failure is centralized and clear. Fallible infrastructure calls inside entry actions make that classification harder to maintain. D1-02 is the concrete consequence.

## 6. Intentional limitations and accepted behavior

I examined the following behaviors and found no reason to classify them as defects under the approved design.

- Single-process execution with a single authoritative FIFO consumer.
- Loss of unfinished games across process restarts.
- Synchronous playlist resolution and inspection during serialized gameplay operations.
- Token-based membership and trusted-network operation without user accounts.
- Immutable game-level scoring configuration and frozen round timing.
- First valid buzz wins, with a strict exclusive playback deadline.
- Reconnecting eligible contestants retaining their snapshotted buzz eligibility.
- Late arrivals observing an active round without gaining buzz eligibility.
- Playback-client interruption voiding and consuming the affected round.
- Manual Songmaster transfer restrictions and deterministic automatic succession.
- Indefinite suspension when no eligible successor exists.
- Score correction by replacement and net delta, including zero-point correction through Neither. The approved design provides no separate general-purpose score undo stack.
- Explicit finalization after deck exhaustion, including the retained final correction window.
- Competition ranking for tied scores and suppression of winner celebration for all-zero results.
- Retained FINISHED history and idempotent archival retry for handled database write failures.
- Maintenance and catalog-mutation admission exclusion while a game exists.

The focused admission and shutdown tests supported the existing maintenance coordination design.

## 7. Review and verification record

### Baseline

| Component | Verified or recorded baseline |
|---|---|
| Local master | f4b8663 |
| Local origin/master | f4b8663 |
| Application | v0.3.0 |
| Administration | v46 |
| Production | v30 |
| Sound assets | v2 |
| Audio Test | v2 |
| Alembic | 0012_scoring_snapshots |
| Accepted complete regression baseline | 1,188 Python and 129 JavaScript tests |

### Files and subsystems reviewed

The review used PROJECT.md, including the authoritative state machine, architectural rules, membership contract, scoring rules, recovery overlay, history boundary, maintenance admission requirements, and Decisions 95–103, 113–116 and 123–125. No applicable repository AGENTS.md was found.

| Subsystem | Principal files |
|---|---|
| Domain state machine | engine.py, models.py |
| Deck and eligibility | deck.py, playback.py |
| Scoring | scoring.py, projections.py |
| Controller and lifecycle | controller.py, messages.py, connections.py |
| Playlist admission and media authorization | start_game.py, audio.py |
| Maintenance and shutdown | maintenance.py, app.py |
| Transport boundaries | transport.py, protocol.py |
| Persistence boundaries | history.py, database models, playback_preferences.py |
| Adjacent browser behavior | socket-client.js, production-ui.js, scoring-graph.js |

### Focused verification

18 selected existing Python tests passed in 3.77 seconds.

These covered maintenance/game admission, shutdown during maintenance, catalog mutation exclusion, failed archive retry, scoring correction and finalization, early playback timer wake, Songmaster interruption normalization, playback-client replacement, outbound coalescing, and concurrent identity changes.

The first sandboxed test invocation stalled after one case. I terminated that invocation after the identical focused selection completed successfully outside the sandbox.

Additional isolated experiments reproduced:

- Multi-round scoring interruption and subsequent controller failure.
- SQLite availability lookup failure after an award mutation.
- Playback-setting overflow during completed-game persistence.
- Incorrect exact-boundary scoring and matching preview error.
- Stale FAILED-event capability revocation.
- Cross-game discard replay.
- Cancellation between controller submission and transport binding.
- Outbound revision regression after membership replacement.
- Premature grace expiry and missing timer retry.
- Exception traceback retention of discarded game state.

The experiments used temporary SQLite databases, synthetic domain fixtures, controlled clocks, and in-memory transport sessions. No complete regression suite was run. Browser rendering and physical device behavior were outside this audit.

## 8. Final disposition

D1 review is complete. Remediation requires architect and owner evaluation.

I recommend addressing D1-01 through D1-03 before release approval, followed by the Medium-severity findings and the grace-timer correction. The subsequent independent verification should include the demonstrated failure sequences.

Final Git status:

## master...origin/master

The working tree is clean at f4b8663. No application files, documentation, tests, sound assets, development databases, or music collections were modified. Nothing was staged, committed, pushed, or tagged.

Elapsed audit time: approximately 6 minutes.