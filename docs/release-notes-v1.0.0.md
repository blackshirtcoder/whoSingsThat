# Who Sings That? v1.0.0

December 30, 2026. Tag `v1.0.0`, Python package and OpenAPI version
`1.0.0`. Charlie and the architect approved the final release after
[DBX-16 acceptance](wst-dbx16.md#field-acceptance). This ends candidate
evaluation with the same game, administration and schema as DBX-16.

## Playing a game

Play solo or invite friends to join from a browser. The Songmaster plays
along without seeing the answers in advance. The server shuffles the deck,
coordinates playback, orders buzzes and keeps score. Players can reconnect
and transfer control. **I Give Up!** skips a player's chance to buzz on
the current song. When everyone gives up, playback ends for reveal.
The game shows the current playlist and reveals the recording year when known.

## Managing the collection

- Prepare playlists from the database, combine playlists, inspect the
  resolved songs and their origins, preview recordings and exchange portable
  playlists. WST checks media availability at play time.
- Reconcile changed files, review catalog problems and edit individual or
  grouped recordings. Optional lookup fills missing year, language and artist
  country across Rock, Country, Big Band & Jazz and Ragtime. Existing edits
  survive enrichment. Cancel between lookups and reconcile again to resume.
  Review uncertain dates, especially compositions and reissues.
- Configure playback and scoring, including a possible penalty for Neither.
  Scores can go negative. Game History preserves completed games with their
  scoring rules. Older decks can have no recorded year.

## Operating and upgrading

Wxclock is the sole operational installation. Keep [music synchronization](wxclock-music.md)
separate from catalog maintenance. Preserve the [DBX-16 provider](wst-dbx16.md#matched-provider-installation)
and provision its credentials separately. Access notifications, offline
installation, scheduled SQLite backups and NAS replication remain in place.

Follow the [recovery runbook](wxclock-recovery.md) before upgrading.
DBX-16 already uses `0004_deck_release_year`. No migration, initialization
or rebuild is needed there. Earlier supported production databases can
migrate on startup. Retired development databases are incompatible.

See [RC1](release-notes-v1.0.0-rc.1.md), [RC2](release-notes-v1.0.0-rc.2.md)
and [RC3](release-notes-v1.0.0-rc.3.md) for the candidate history.
Personal music playback and curation are planned for v1.1.0.
Genre classification remains deferred.

> **Roadmap update, December 31, 2026.** The [approved player specification](music-player.md)
> supersedes the release-time forecast above. Playback, ratings and listening
> statistics target v1.1.0. Personal metadata in curation targets v1.2.0.
