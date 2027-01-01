# WST-MAINT-01 — Country collection replacement

**Formally accepted and closed by Charlie and the architect on January 1, 2027.**
This catalog maintenance followed [MP-08 deployment](wst-mp08.md). The
[wxclock desktop indexing change](wxclock-maint01.md) has a separate record.

## Production result

The Country-only filesystem sync replaced the old 500-recording selection
with the expanded NAS collection. The retained wxclock full-content checksum
preview after corrections (`corrected.verified`) reported no creations,
deletions or transfers. Its 4,560 entries include directories. The separate
[WST catalog maintenance](wxclock-music.md#operator-workflow) brought the
catalog from 5,660 to 9,644 recordings.

| Collection | Recordings at closeout |
| --- | ---: |
| BigBand & Jazz (mine) | 999 |
| Country | 4,484 |
| Ragtime | 83 |
| Rock | 4,078 |
| **Total** | **9,644** |

A read-only check on wxclock confirmed schema `0005_player`, all 9,644
recordings marked valid and zero track problems. Charlie launched the
permanent PWA from Val’s Pixel 11 home screen and audibly played Alan
Jackson and George Strait from the replacement collection. This satisfies
the remaining catalog acceptance requirement. See [household acceptance
and listener verification](wst-mp08.md#household-access-and-field-checks).

## Direct playlist memberships

Normal catalog maintenance removed the old Country references. Read-only
comparison of the two retained database packages in memory confirmed the
following direct memberships. Counts are per playlist.

| Playlist | Country before | Rock before and after | Country after |
| --- | ---: | ---: | ---: |
| 60s Rock | 137 | 105 | 0 |
| 70s Rock | 98 | 790 | 0 |
| 80s Rock | 39 | 2,000 | 0 |
| 90s Rock | 33 | 659 | 0 |
| 21st Century Rock | 11 | 514 | 0 |

Direct memberships fell from 6,636 to 6,318. All 318 removed memberships
were Country. Every non-Country playlist and track ID pair matched across
the snapshots. Both contained 12 playlists, six inclusions, 10 completed
games and 8,553 deck entries. These snapshots bracket MAINT-01, separately
from the earlier MP-08 cutover counts.

[MAINT-02](wst-maint02.md) subsequently verified the editor and APIs with
a disposable catalog. Source → Songs → Directory controls the addition
scope. Catalog and Destination choices are independent. The historical
cause remains unknown. No software correction was required.

## Retained recovery materials

Both wxclock `/var/backups/wst/` and the NAS mount
`/mnt/synology01/Other/backups/WST/` hold the following relative paths.
Whole-package SHA-256 values matched between tiers at closeout.

| Database checkpoint | Relative path | SHA-256 |
| --- | --- | --- |
| Before replacement | `maint01-20270101/2027-01-01.wst` | `c2498f283a1471f08a26f8659e0b916e178c6e9f2bddb03197aa935793b59b91` |
| After replacement | `maint01-post-20270101/2027-01-01.wst` | `53ec457b63a834e90015a68c7475db3a5d1a7ee65316739e5984959c579c581b` |

Wxclock also retains the old media at
`/var/backups/wst/maint01-20270101/Country/` alongside the 500-entry
`Country.sha256` manifest, Country-only configuration, sync logs and
correction checks. The NAS checkpoint directories contain the database
packages only. Steve’s temporary working directory
`/tmp/wst-maint01.c4ZCTt2T/` includes sync records and two original files
in `originals/`. Temporary storage is unsuitable for durable recovery.

Keep these materials for recovery review. The dated packages are separate
from routine daily rotation. Retain the old media with its matching
pre-maintenance database for possible rollback and the post-maintenance
package as the accepted catalog checkpoint. Restoring the earlier database
would also restore old memberships and lose later changes. Follow the
[recovery runbook](wxclock-recovery.md) and preserve current state before
any approved recovery. The packages contain private plaintext data.
No restore or deletion was performed at closeout. Any later cleanup is a
separate owner decision.
