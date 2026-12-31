# WST-REL-01 — Who Sings That? v1.0.0

Charlie and the architect approved graduation after [DBX-16](wst-dbx16.md).
See the [release notes](release-notes-v1.0.0.md) for scope and compatibility.

## Release identity

Steve and GitHub master started at `9564309e51fb40f97e7bace10bf2c592bc12ecbc`.
The build used a clean Git archive of `9fc7be28c8ac0908b8a1b2f6e700c50e34d7f133`.
The annotated tag targets that source. As for [RC2](wst-p03.md), the recovery
pins follow in a separate commit because they identify the finished archive.

Steve retains the artifacts under `build/v1.0.0-9fc7be2/`. The protected
wxclock release directory is `/root/wst-rel01/release`. Use the
[recovery guide](wxclock-recovery.md#v100-upgrade-and-rollback) and matching
reader. Neither is part of the application wheel.

| Artifact | SHA-256 |
|---|---|
| `BUNDLE-SHA256SUMS` | `2ff18e21025556f3b92a318cc0fcb14c307cf598450beb37feb78191cecad98d` |
| `SOURCE-REVISION` | `9a94f32ee91fd17f9bbbb7cf7a76ee03c9e11e50880bb60f254cd35b060d6060` |
| `whosingsthat-1.0.0-linux-x86_64-offline.tar.gz` | `ceb77fa8680a1f9c6c19d0951046e174e1b6b1145a16cee11dbab8c82a5e29b1` |
| `whosingsthat-1.0.0-py3-none-any.whl` | `4f19b65ea9729dc9b6d81d4c7e24f7521e6ec8bcb67061a3483645d5c02488f7` |
| `whosingsthat-1.0.0.tar.gz` | `716c22c643c30fa7bd16debf5e0b9c1b53bcd587b12aec7d0c2d0cffcf0a554a` |

The verified DBX-16 bundle supplied CPython 3.14.10 and 59 dependency wheels.
The locked runtime requirements and application source files matched DBX-16.
Only the project version changed in the lock. Steve used uv 0.13.6 offline.
All 4,157 inner hashes, 119 application files against source and 3,602
installed files against wheels verified. A clean offline install passed
dependency checks, scratch database initialization and two loopback starts
and graceful shutdowns with OpenAPI, game, administration, script and audio
asset checks.

## Production rehearsal

All 13 host inputs matched the accepted DBX-16 deployment. The preceding
capture reported unchanged. Both deployments and ten daily packages through
December 30 verified locally and on the NAS before cutover. The rollback
installation matched its wheels. The v1.0.0 rehearsal installed into a
private venv and opened a copy of an online SQLite snapshot on wxclock.
All 17 tables matched, including historical deck years. Fingerprints,
playlist resolution, game hashes and private backup round trips passed.
The 16-member deployment rehearsal produced a 71,157,760-byte payload
with SHA-256 `60642d195e16bcc46f801ef6c03b7934f4d68576bb5295fcd87975f57f24ea4d`.
Only the release inputs, backup reader and recovery guide change.

## Automated acceptance on Steve

The full Python suite passed twice, 1,457 tests each from source and with
the installed wheel, including upgrade, history compatibility, initialization
and backup tests. Node 22.23.3 passed 152 JavaScript cases. Ruff, locked
environment, dependency and Git whitespace checks passed.

All 14 Firefox 155.0 runners passed with Playwright 1.56.0. Coverage included
administration, preview, audio lifecycle, catalog maintenance and mutations,
rebuild and portable import, sorting, playback and scoring, game history,
mobile gameplay and multi-context reconnect across a server restart.
Administration emitted the previously recorded asynchronous Playwright
`Target closed` warning and completed its assertions with exit status zero.

The initial rebuild run read the last scoring column as the multiplier.
After Neither scoring that column holds the Neither award. Test-only commit
`697ff36` selects the fixture multiplier by name. The full rebuild runner
then passed, including preservation of all settings and prior history.
Use that correction when reproducing tests from the tag. Recovery commit
`5e6907f` and the test correction leave the tagged package unchanged.

## Production cutover

On December 30 Pacific, gameplay discovery returned `no_game` and maintenance
was idle immediately before stopping WST. The stopped SQLite backup in
`/var/backups/wst/pre-rel01/wst.sqlite3` verified before venv replacement.
Its SHA-256 is `07f777cf3799c246441d3e0f55b0286b4957b45d072ca1be7d504fef7cb1b423`.
The verified DBX-16 venv remains at `/opt/wst/venv.pre-rel01`.
The fresh venv passed dependency and 3,602 installed file checks.
OpenAPI reported 1.0.0 by 23:59:47 Pacific. WST was active and enabled
with zero automatic restarts. The journal scan found no warnings, errors,
tracebacks or HTTP 5xx responses.

The online snapshot, stopped copy and post-start snapshot shared logical
SHA-256 `cc1364174adc98f9103d9a49fb0a39546eeca1ec6276b272ef94af08041fe124`.
The live database kept its inode and revision `0004_deck_release_year`.
Integrity, foreign keys and every table digest passed. All 5,660 eligible
recordings across four collections retained their identities, fingerprints
and metadata. 5,439 had all three values and there were zero problems.
All 13 resolved playlists matched, including 6,817 direct memberships and six
inclusions. Both playback rows, scoring including Neither −30, ten game hashes
and 8,553 deck entries matched. No production game was created.

Steve verified the hostname, LAN address and Tailscale address with HTTP,
idle WebSocket discovery, administration data, scoring and a 4,096-byte
media range (206). The WST firewall table retained its access rules. Units,
environment, notifications, sync settings and separate metadata provider
were left in place. No migration, sync, reconciliation or rebuild ran.

## Accepted deployment and recovery

On December 31 at 08:00 UTC, capture reproduced the rehearsed payload.
The v1.0.0 package including its manifest was 71,159,630 bytes. Repeat
capture reported unchanged. Deployment replication verified both generations
and rotated DBX-15 off both tiers under the existing policy.

| Generation on wxclock and NAS | Release | Whole package SHA-256 |
|---|---|---|
| `20261231T080025226047Z` | v1.0.0 | `4339bd1f7977f5618dc8660dffc00a9565e3159af9272bb2302b25139235e7fe` |
| `20261229T074247818408Z` | DBX-16 | `42ba395b221fcac67fe4582a3e6530105ab8108287a042928189e098048bd4f5` |

Local and NAS restores matched byte for byte for both deployments and the
December 30 daily. Receipts and manifests passed. The recovery guide's
archive and inner checks passed on both NAS extracts, including the original
wheel hashes. The daily still bears its original DBX-16 label. Its database
matched the stopped recovery point byte for byte. Ten daily dates remain
on each tier. Both queues were empty. Both timers were active and enabled,
and both jobs last exited successfully.

## Closeout

REL-01 concluded December 31 Pacific under the joint release approval.
The schema and schedules already passed [natural-cycle acceptance](wst-dbx15.md#scheduled-follow-up).
The first daily carrying the final version is due December 31 at 09:45 UTC
with replication at 09:50 UTC. That routine cycle was still in the future
at closeout. No new scheduling or migration gate applies.

Physical acceptance remains the prior [gameplay review](wst-dbx15.md)
and [DBX-16 field work](wst-dbx16.md#field-acceptance). No new physical
trial was performed. At normal use, a song preview on the intended device
can confirm speaker routing and audible sound, which browser and HTTP
checks cannot establish. No artificial game or repeat acceptance program
is needed.
