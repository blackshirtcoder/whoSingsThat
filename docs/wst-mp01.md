# WST-MP-01 — Accepted player direction

> **Historical feasibility record.** The [approved specification](music-player.md)
> supersedes the preliminary source choices, administration access model,
> ordering terminology, dislike preference and counted-play proposals below.
> MP-04 now covers the production foundation. The withdrawn investigation
> remains out of scope.

Target v1.1.0. Steve remains development-only. Keep wxclock as the single
operational host. No change to the accepted v1.0.0 game, identities,
administrative access, scoring, previews or catalog workflows is implied.

## Application boundaries

Use a separate browser frontend and authenticated, client-independent
player router in the existing single-worker FastAPI application. Keep
queues, repeat and navigation on the client. A listener need never join
a game. Personal listening can run alongside gameplay. Share the database
engine, catalog queries, eligibility checks, playlist resolver, metadata,
music-root containment and HTTP range delivery. Separate authorization
for each use of media. Keep game capabilities, WebSockets and the
unauthenticated administrative HTTP routes out of player ingress.

Use the whole eligible catalog, a resolved static or composite playlist,
a collection or a catalog directory. Preserve existing playlist membership
and composite deduplication. Define sequential order explicitly since
resolution currently returns track IDs in order. Shuffle and least recently
played are alternative orderings. For the latter, randomize ties among
never-played tracks first, then sort by oldest personal play time and
randomize ties. Recheck file availability when opening each item. Release
database transactions before streaming. Keep filesystem sync separate
from catalog reconciliation.

## Revised owner decision on durability

Use permanent listener IDs separate from device, email and authentication
provider. Associate listener preferences and statistics with existing
recording IDs (tracks.track_id). Preserve them through ordinary nondestructive
maintenance and upgrades. Reuse existing replacement logic where simple.
Deletion, destructive replacement and catalog rebuild may discard personal
data. Reappearance under a new ID need not restore it. Do not build a
second recording identity system. The separate MP-04 investigation is withdrawn.

Votes are liked, disliked or unrated and can change or clear without changing
membership or counts. Skipping dislikes is undecided. Store count and last
played per listener and recording. Use short atomic writes with idempotent
play credit across retries and concurrent devices. Resolve short tracks,
seeking and actual listening time before adopting the proposed 30 seconds.
Exclude gameplay, previews and media fetches alone. No full event history
is required. Decide who may view personal filters before integration with
existing administration. Extend schema verification and exercise restore
with personal data before deployment. Keep credentials outside both
plaintext backup classes.

## Feasibility gates

- [MP-02A](wst-mp02a.md) proves private trusted HTTPS separately from WST.
- [MP-02B](wst-mp02b.md) established Google OIDC on the accepted private
  hostname with minimal identity scopes, explicit account approval and
  revocable persistent application sessions. Preserve the same listener
  when credentials change.
- [MP-03](wst-mp03.md) established Firefox as the supported Android
  reference browser. Keep the desktop browser client. Native Android
  development is no longer planned. The [v1.1.0 PWA requirement](wst-mp03.md#v110-pwa-requirement)
  includes separate verification of installed sign-in and playback.
