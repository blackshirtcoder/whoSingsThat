# WST v1.0.0-rc.3 release notes

December 28, 2026. Python package and OpenAPI version `1.0.0rc3`.
This candidate carries forward the [accepted DBX-12 application](wst-dbx12.md)
with updated release metadata. Wxclock remains on `1.0.0rc2+dbx.12`.
Its offline bundle, recovery pins and deployment backup retain that identity.

## Changes since RC2

- Reconcile Catalog fills missing recording metadata for Rock and Country.
  Administrators can filter by year, language and artist country, edit
  metadata individually or in bulk and use the filters in the playlist editor.
  [DBX-10](wst-dbx10.md) also expands portable playlist names.
- [I Give Up!](wst-dbx11.md) lets players surrender for one song. Playback
  ends when everyone gives up. Neither can award a fixed penalty, and
  standings can go negative. New games snapshot the configured value.
- Wxclock is the sole operational host. Use the [music procedure](wxclock-music.md)
  for manual sync and the [recovery guide](wxclock-recovery.md) for scheduled
  backups. Catalog maintenance remains separate from sync.

## Compatibility and acceptance

Back up the stopped database before upgrading. Schema revisions
`0002_recording_metadata` and `0003_neither_score` add metadata and Neither
scoring. Neither defaults to zero on migration. Wxclock now uses −30.
For rollback use the [matching pre-migration backup and application](wxclock-recovery.md#dbx-12-scoring-migration-and-rollback).

Charlie accepted physical gameplay on December 27. The [December 28
scheduled backup and restore checks](wst-dbx12.md#dbx-13-closed-on-december-28-2026)
closed DBX-13. Final v1.0.0 remains subject to owner and architect approval.
