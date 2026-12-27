# WST-P03 — RC2 deployment and recovery record

**Accepted December 21, 2026 (Pacific).** Charlie accepted the P02
development evaluation and the RC2 wxclock smoke test. Production remains
[wxclock](wxclock-m08.md#production-access). Steve’s then-independent travel installation
was retired in [DBX-05](wst-dbx05.md). The RC1 migration record describes the earlier
cutover. No OTT, music publication or network changes were made for RC2.

## Release identity

The annotated tag `v1.0.0-rc.2` identifies application source
`f55c77d43b4abe4f692338e9885965030023e7c5`. The clean build used uv 0.13.6.
The separate recovery commit `c42f73a667da5eef7001297d4b24b9c32fb7e198`
pins the finished archive and its source marker. Keep that helper and its
matching recovery instructions with the release. Neither changes the wheel.
The RC1 tag still identifies `ba05022cddff4719cc2ddf14e0c375561a886f5c`.

Steve retains the offline release under `build/v1.0.0-rc.2-f55c77d/`.
Compare with these independently recorded SHA-256 values before installation.

| Artifact | SHA-256 |
|---|---|
| whosingsthat-1.0.0rc2-linux-x86_64-offline.tar.gz | `e6120684be2646e35d3d1110d018da9d5fd44f6169925fbf9d948ff17bae0853` |
| whosingsthat-1.0.0rc2-py3-none-any.whl | `7f81e09fb710762821690ccc28796985756b5ad5612ce9a9c339641e29569fd8` |
| whosingsthat-1.0.0rc2.tar.gz | `127d0281c55309c12684ccaf399c53eed3da5eb8c62b97cc02e091b8c12d4ad0` |
| SOURCE-REVISION | `2437e38fadcec470a27ef98bb17645080cd3b7d08dbec5d79d62388df7c994c9` |
| BUNDLE-SHA256SUMS | `9c060b72732bbdd1d4cbd548e7e6b44d0f60e7bf353d9514010186e8f7bdd295` |

Only the project version changed in the lock. The offline requirements
matched RC1 byte for byte. All 3,854 inner checksums passed. The 112 WST
wheel files matched the candidate checkout. A disposable offline installation
passed initialization, OpenAPI and asset checks and two graceful shutdowns.
Both hosts kept private CPython 3.14.10 and installed into fresh venvs using
58 locked dependency wheels and the RC2 wheel. All 2,966 checked installed
files matched, and pip check passed. Both reported `1.0.0rc2`.

## Update and acceptance

Wxclock had no active game, no connected players and idle maintenance.
The preceding verified RC1 deployment capture was unchanged. Each host kept
its own stopped-database online backup at
`/var/backups/wst/pre-update-p03/wst.sqlite3` and its own rollback environment
at `/opt/wst/venv.pre-rc2-1.0.0rc1`. Follow the
[rollback procedure](development.md#update-or-roll-back-the-application)
before using it. No database was moved between hosts.

Both databases passed integrity, foreign key, revision and all 17 logical
table checks against the [M08 identity record](wxclock-m08.md#database-identity-evidence).
No schema migration was needed. Immediately after deployment verification,
including the automated timing lobby, each live file still matched its own
pre-update checksum.

| Host | Live SHA-256 at update | Pre-update snapshot SHA-256 |
|---|---|---|
| wxclock | `a2277e5f0ef3eeb3df613577ef6ebba3f88f77981602352b1eb077628ff792cf` | `815744695b43c067141e6410ce0f7ec3bd18d2efdc0ee4dd58bc8e68d91fd214` |
| steve | `f2cf357e97352190d6c2bb3b8f6206d8c1b328055ae5107e5b7006b75d8da6aa` | `397081bdb730b785ca8d7e4abf52b15dffb77ac5c900a74d0e8d7acddf49d311` |

Wxclock loopback WebSocket command round trips for 961 songs took 67.51,
64.56, 63.68, 63.24 and 61.84 ms. The unstarted lobby was deselected and
discarded. Read-only catalog resolver times as wst were 66.98, 50.43, 45.84,
47.04 and 46.95 ms. All 961 IDs matched M08 with zero exclusions. These
times exclude browser painting. No reboot or cache flush occurred.

Charlie then confirmed the production smoke test. A subsequent read found
a finished game and one additional archive with no new played rounds.
All original rows remained intact. The separate post-acceptance snapshot
in the pre-update directory passed integrity and foreign key checks.
The game and archive were left untouched. No scored acceptance game was
created by the automated checks.

Wxclock remains enabled and active under wst with strict protection and a
read-only local mirror. LAN hostname, LAN IP and Tailscale IP returned RC2
from Steve. The enabled firewall loader is a successful oneshot. Its four
WST rules remain loaded. Both timers remain active and enabled. Steve
verified its SSD UUID, manual startup, HTTP, WebSocket, catalog, playlist
and history access. It shut down cleanly and remains stopped and disabled.

## Recovery acceptance

The [recovery helper](wxclock-recovery.md) and runbook were the only
changed deployment host files. Both local and NAS tiers verified these
plaintext format-1 packages with zero pending replication.

| Generation | Whole package SHA-256 |
|---|---|
| RC2 deployment `20261222T003725180267Z` | `3f54df976b89c86639919ff85365bd2fef18117b37db229f12ba1195807a0a0b` |
| RC1 predecessor `20261221T210402678150Z` | `c2cc9b6f7c3aa6e8b96a9555896be9440e609a9a641b48731f9a59b70e9ebcf4` |
| Daily database `2026-12-21` | `9005670f91146f82e19e9b58d142365a70a5e36718b4cbac22cba1a344d4c68f` |

Keep ten distinct daily dates per tier. Only the first day's snapshot
existed at P03. Same-day verification preserved it. It predates the owner
smoke test. The regular daily schedule continues.

Both deployment generations and the daily database restored from both
tiers. Standalone extraction of the NAS RC2 archive produced tar SHA-256
`c499c05a27b11615a08da9fc3740ac86f75b84b3cac69e76b3ff40e808820ddd`.
The recovered bundle rebuilt offline. The reconstructed runtime served a
copy of the standalone NAS database extract as wst on a private network
with production state, backup storage and installed runtime paths masked.
The catalog, history, playlist and WebSocket selection checks passed.
The disposable lobby was discarded. Shutdown was graceful and the snapshot
checksum was unchanged. No key or installed WST tool was needed for extraction.

## Owner check for later routine use

Open <http://wxclock.local:8000/>, create a lobby and select WST Carol
and Jamie. Check the 961-song count and responsiveness, then prepare it
again. Use Discard Game for a temporary lobby. Observe the first selection
after the next natural reboot if convenient. No dedicated reboot is needed.
