# WST Music Player — product specification

**WST-MP-DESIGN · Accepted and closed December 31, 2026.**
The owner and architect approved this specification and resolved all four
design questions.
This specification governs v1.1.0 and supersedes conflicting feasibility
proposals. At approval [WST v1.0.0](wst-rel01.md) and the
[experimental player](wst-mp03.md) ran separately. The
[MP-08 deployment](wst-mp08.md) supersedes both installations.

**WST-111-01 · Planned for v1.1.1.** The player displays Least Recently
Played (LRP). Existing preferences and saved queues continue to use `lrh`.
The ordering and qualifying-play rules are unchanged.

| Release | Scope |
| --- | --- |
| v1.1.0 | Personal playback, Google sign-in, listener management, authenticated WST administration, standalone PWA, ratings and listening statistics |
| v1.2.0 | Use personal ratings and listening history to filter and select recordings in WST catalog and playlist curation |
| Future, subject to approval | Cross-device listening-session resumption, genre classification and other enhancements |

In v1.1.0 the player can use personal data for playback. Catalog and
playlist maintenance gain no personal filters or selection tools until v1.2.0.

## Application and access

Extend the existing FastAPI application and operational SQLite database on
wxclock. Steve remains development-only. Use a separate player interface
and authenticated player routes. Reuse catalog eligibility and metadata,
static and composite playlist resolution, reconciliation, persistence and
media delivery services. Keep personal playback independent of the game
controller and state machine. Multiple listeners and a WST game can play
simultaneously without controlling one another.

Keep [private HTTPS](wst-mp02a.md) at <https://wxclock-ts.tail0ef8e2.ts.net/>.
Preserve Caddy, Tailscale certificate maintenance, the exact Pi-hole LAN
override, MagicDNS and the LAN and tailnet firewall boundaries. Keep ingress
deny-by-default. No public exposure, new port 80 listener or KOGR changes.
Authorize each player media request, including byte ranges. Check file
availability and music-root containment and release database transactions
before streaming full recordings.

### Transition to production

Keep the experimental player operational until the authorized production
transition. Reuse the proven infrastructure and authentication configuration
where appropriate. No prototype data migration is required. Production
listener IDs, authorized account enrollment, sessions and personal metadata
may start fresh.

### Identity and permissions

Use the [MP-02B Google OIDC flow](wst-mp02b.md) for both the player and
administration. Keep minimal identity scopes, validated authorization-code
sign-in with PKCE, persistent revocable application sessions, secure
host-only cookies, CSRF protection, sign-out and account switching. Keep
Google tokens out of persistent sessions. No local passwords.

| Access | Initial authorization | Boundary |
| --- | --- | --- |
| Gameplay | Existing contestants and Songmaster | Preserve endpoints, bookmarks, identities, mechanics and access. No Google account required. |
| Player | Charlie and Val | Require an enabled, explicitly authorized listener and valid session for protected operations. |
| WST administration | Charlie only | Require an explicit administrator privilege in addition to authentication. Val and other ordinary listeners have no administrative authority. |

Give each listener a permanent internal ID independent of email, provider,
device and session. Maintain an explicit list of authorized Google email
addresses and an enabled flag. For first enrollment match verified Google
identity information to an approved address. Reject arbitrary accounts.
Bind the validated issuer and stable subject to the listener for subsequent
sign-ins. A display name or email change cannot transfer that association.

Add **Music Player Listeners** to WST administration. Administrators can
list authorized listeners, add an approved Google email address, edit
display names, enable or disable listeners and revoke existing sessions.
Disabling a listener revokes access and sessions while retaining personal
data. This is the only new administrative product feature in v1.1.0.

### Administration and owner recovery

Move administration to <https://wxclock-ts.tail0ef8e2.ts.net/admin>.
Keep its existing functionality and visual design apart from authentication
and listener management. Old page bookmarks such as
`http://wxclock-ts:8000/admin` must return a temporary HTTP redirect to
that fixed HTTPS URL without per-device configuration.

Enforce administrator authorization server-side on all administrative
pages, previews, APIs and privileged actions. Cover alternate static page
paths, reads, writes, imports, exports and maintenance. Prevent bypass via
the original HTTP listener or a direct backend connection. A page redirect
does not authorize API traffic. Preserve gameplay access to its playlist
summaries, playback defaults, WebSocket and capability-based media.

The [MP-04 runbook](wst-mp04.md#later-installation-and-recovery) covers
these cases for rollout.

1. **Provisioning.** Explicitly grant Charlie's approved listener identity
   the initial administrator privilege. Verify that Charlie can administer
   WST and an ordinary listener cannot.
2. **Revocation.** Use listener management to revoke affected sessions or
   disable access. Verify old sessions can no longer use protected routes.
3. **Owner lockout.** Use independent, trusted owner access to wxclock.
   Verify the owner's identity and intended listener association, restore
   authorized administrator access and revoke compromised sessions. Confirm
   fresh Google sign-in and privilege checks. Keep authentication enforced
   throughout. Preserve the internal listener ID and personal data.

## Main player

Use one mobile-first interface with a responsive desktop layout and WST's
dark blue and gold where practical. Show the listener and account controls.
Keep the four source choices and three mutually exclusive order controls
available during playback. Favor simple, intuitive operation, especially
for Val. Evaluate spacing, navigation and controls with the owner during
implementation.

This example illustrates the structure. Exact layout and spacing can vary.

```text
WST Music Player                         Listener/account
Collection          Playlist          Artist       Search
( ) Sequential         ( ) Shuffle          ( ) LRP

Selected source                                 31 of 125
                        Song title
                       Artist name
1:24  ==============o------------------------------- 3:36
             Previous     Play/Pause     Next
                 Thumbs down     Thumbs up
                        Repeat Off
```

### Finding music

Use eligible catalog recordings. Keep directories, paths, folder hierarchy
and album browsing out of the player. There is no **All Music** option.
Use WST's existing case- and accent-insensitive normalization for search,
natural sorting and alphabetical grouping. Normalization does not establish
artist identity. Keep distinct stored artist names separate even when
their normalized forms match. Preserve original spelling for display.

| Choice | Behavior |
| --- | --- |
| Collection | Select eligible recordings in one music collection. |
| Playlist | Use existing WST membership, resolution and deduplication rules, including composite playlists. |
| Artist | Show 27 categories, **#** and **A–Z**, then the sorted artists in the chosen category. Group every normalized initial outside A–Z under **#**. Use catalog artist metadata across collections. |
| Search | Update results as the listener types across the entire eligible catalog, independently of the current queue. |

Search shows two sections. **Artists** matches artist names only and
selecting one behaves exactly like alphabetical navigation. **Songs**
matches titles only. Show each song's artist for identification. Selecting
a song sets its artist as the source and puts that recording first in the
initial queue only. The queue stays with that artist. There is no single-song
playback mode.

### Ordering and queue construction

Remember the listener's last ordering preference across devices. Start
with **Sequential** on first use. Apply the dislike preference described
below when building each new queue.

| Mode | Normal queue | First pass after selecting a song in Search |
| --- | --- | --- |
| Sequential | Sort by artist, then title. | Selected song first, then subsequent titles by that artist in order. Omit earlier songs for this pass. |
| Shuffle | Random order without duplicates. | Selected song first, then shuffle the artist's remaining songs without duplicates. |
| Least Recently Played (LRP) | Songs with no qualifying plays for this listener come first. Sort the rest by the listener’s last qualifying play, oldest first. Randomize all ties. | Selected song first, then apply LRP to the artist's remaining songs. |

Browsing and backing out leave the current session untouched. Confirming
a source replaces the queue with a complete ordered list. Wait for explicit
**Play**, including after a song selection.

Persist the selected source, actual ordered membership, queue index,
recording position and applicable ordering state in browser-local storage
separately for each listener on that device/browser. After closing,
reopening or an ordinary restart, restore that exact queue paused and ready
to resume. Handle missing or deleted recordings gracefully. Changes to
playlists, ratings or listening statistics do not rebuild or reorder the
current queue. Neither active playback nor queue position syncs across
devices in v1.1.0.

Changing order mid-queue preserves previous entries and the current track
and position without interrupting playback. Reorder only upcoming entries
in the new mode and persist the result.

### Playback and repeat

Show current source, queue position and total, title, artist, elapsed time,
duration and a position scrubber. Provide Previous, combined Play/Pause
and Next. Omit a separate Stop button. **Previous** restarts the current
recording after more than three seconds of playback. At three seconds or
less it goes to the preceding queue entry.

Use the [MP-03 playback approach](wst-mp03.md) with a persistent audio
element, automatic advancement on genuine completion, Media Session
metadata and controls, background, notification, lock-screen and Bluetooth
operation. Recover from interruptions with bounded retries on the same
recording, resume at the appropriate position and give clear feedback and
a manual retry when needed. Respect deliberate pauses.

Remember the listener's repeat preference. First use defaults to **Off**.

| Mode | Behavior |
| --- | --- |
| Off | Stop at queue exhaustion. |
| All | At each pass boundary build a fresh queue from the selected source with current preferences and ordering mode. Resolve current playlist membership. Generate a new random order for Shuffle or recalculate priorities for LRP. |
| One | Repeat the current recording until the listener changes mode or navigates manually. Each qualifying replay counts separately. |

After a song selection in Search, every subsequent **Repeat All** pass
starts with the artist's full eligible inventory and applies the current
ordering mode and listener preferences. The original song has no reserved
position or exemption from **Skip disliked songs** on later passes.

## Personal data

### Ratings

Store one rating per listener and recording, **Liked**, **Disliked** or
**Unrated**. Tapping the active thumb clears it. Tapping the opposite
thumb changes the rating. Rating never interrupts playback, advances or
edits the current queue, deletes music or changes WST playlist membership.

Persist **Skip disliked songs** per listener, initially enabled. Exclude
disliked songs when building new queues if enabled. An explicit song
selection in Search overrides exclusion for that recording in the initial
queue only.

### Listening statistics

Count once per playback occurrence when accumulated actual playback
reaches **30 seconds** by default. Store the developer-configurable
threshold in SQLite. Provide no user control and never apply changes
retroactively. Exclude paused time, buffering and jumps caused by seeking.
A recording shorter than the threshold qualifies only on natural completion
after at least 90% of its duration in actual playback. Seeking directly to
the end does not qualify.

| Action | Effect on play credit |
| --- | --- |
| Pause, resume, seek, restart the current recording with Previous, or restore saved playback | Continue the same occurrence, retaining accumulated playback and any credit already given. |
| Navigate away from a recording and return, begin another Repeat One pass, or construct a new queue | Start a new occurrence. Each occurrence must independently qualify for credit. |

At qualification, atomically increment that listener's play count for the
recording and update the time of its last qualifying play. Preserve enough occurrence
state to avoid duplicate credit across network retries, duplicate requests,
reopening and queue restoration. Gameplay, administrative previews and
media requests alone never contribute. Avoid permanent per-play histories.

**MP-05 restoration requirement.** The 30-day retry window limits how long
a submission can be retried. Credit already given for an occurrence never
expires. Restoring older saved playback must never count that occurrence
again, even after the server has discarded its receipt. Never assign a
fresh occurrence ID or qualification time to retry an expired submission.

### Durability

Store listener identities, preferences, ratings and statistics in the
operational WST SQLite database. Key recording data directly to existing
`tracks.track_id` values. Preserve it through normal use, nondestructive
catalog maintenance, upgrades, migrations, backup and restore. Reuse
recording replacement mechanisms where straightforward. Deletion,
destructive replacement or a full catalog rebuild may lose associated
metadata. No detached recording identities, historical associations or
elaborate reassociation are required.

Extend [backup and recovery verification](wxclock-recovery.md) for new
schema revisions and durable data. Keep secrets and reusable credentials
out of both unencrypted WST backup classes.

## Installation and supported browsers

Provide convenient **standalone PWA installation** with an appropriate
application name, icon, web app manifest and required assets. The phone's
home-screen icon launches the player without ordinary browser navigation
controls. Desktop browser access works independently of installation.
Offline music caching and synchronization are outside scope.

Firefox on Android is the supported reference. Verify installation,
standalone launch, Google sign-in and return, session reuse, playback,
background and locked transitions, media controls and local queue
persistence in installed mode. MP-03 tested browser tabs. Chrome's observed
Android locked-screen limitation requires no v1.1.0 remediation. Native
Android development is unplanned. Healthy-signal cellular streaming remains
an operational follow-up.

## Implementation roadmap

| Assignment | Deliverable |
| --- | --- |
| MP-04 · Production player foundation | Integrate Google sign-in, listener and administrator authorization, HTTPS administration and redirects, listener management, migrations, durable data, player APIs, protected media and backup/recovery compatibility. |
| MP-05 · Music player functionality | Source selection, artist navigation, search, ordering, repeat, persistent local queues, controls, recovery, ratings and counted plays. |
| MP-06 · Presentation and PWA | Responsive WST styling and usability, app identity and icons, standalone installation and physical owner evaluation. |
| MP-07 · Integrated acceptance | Independent engineering and security review, comprehensive automated regressions, administration bypass checks, gameplay coexistence, device/browser and installed acceptance, migration, backup, recovery and release readiness. |
| MP-08 · v1.1.0 release | Prepare and verify artifacts, deploy to wxclock, verify data preservation and operation, accept backup and recovery, create an annotated release tag and formally close. |

Assignment boundaries may be refined. MP-04 replaces the withdrawn
standalone metadata preservation investigation.
