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
