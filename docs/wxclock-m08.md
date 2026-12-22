# WST-M08 — Production cutover and operating record

**Accepted December 21, 2026. Wxclock is primary. Steve is travel only.**
For the subsequent RC2 update see [WST-P03](wst-p03.md).
Times are Pacific. Charlie accepted M07 at checkpoint
`b4b65c6fafde71ab02aeb5e95470f3b65958137e` and authorized the migration.
The release remains `v1.0.0-rc.1` (package `1.0.0rc1`, source
`ba05022cddff4719cc2ddf14e0c375561a886f5c`). No rebuild or migration
of the schema was needed.

## Production access

| Use | Address |
|---|---|
| LAN and invitation QR | <http://wxclock.local:8000/> |
| LAN fallback | <http://192.168.1.49:8000/> |
| Authorized Tailscale users | <http://100.126.165.88:8000/> |
| Where MagicDNS resolves the alias | <http://wxclock-ts:8000/> |
| LAN Administration | <http://wxclock.local:8000/admin> |

Share the direct Tailscale link with trusted remote users. The LAN QR
uses mDNS. Administration has no authentication. The [WST firewall](wxclock-m03.md)
limits TCP 8000 to local loopback, the wired LAN and Tailscale subject to
existing policy. External shared and denied identities await suitable
testers. Verify that a trusted shared user off LAN can join a real lobby
and that a denied identity cannot load the same address. Keep policy intact.

## Source and transfer

Steve's PID 8517 dated from December 20. Maintenance was idle. The
WebSocket events after M06 corresponded to cutover probes. Discovery
twice confirmed the
authorized unfinished round at `round_complete`, revision 92. The game
history API reported one completed game with 79 rounds. With zero clients
connected, Steve shut down gracefully at 13:02:07. The unfinished game
was discarded in memory. No records were manually removed or archived.
Steve's boot policy stayed enabled pending production acceptance.

The 2,007,040-byte source was identical before shutdown, after shutdown
and after backup. At 13:02:08 the SQLite online backup API read Steve's
production file through a read-only transaction and produced a fresh
closed snapshot in about 23 ms. Neither rehearsal file supplied data.
The fresh snapshot matched M06 because persisted state had not changed.
SSH with host-key verification transferred the protected file to private
staging on wxclock. Independent checks passed before publication, at
the final path and after startup. Publication used a same-filesystem
link that required the production filename to be absent, followed by
removal of the staging link. The file is wst:wst 0600 inside a 0700
directory at `/var/lib/wst/wst.sqlite3`.

| File | SHA-256 |
|---|---|
| Steve source | `f2cf357e97352190d6c2bb3b8f6206d8c1b328055ae5107e5b7006b75d8da6aa` |
| Fresh snapshot, transfer and production file | `a2277e5f0ef3eeb3df613577ef6ebba3f88f77981602352b1eb077628ff792cf` |

### Database identity evidence

The [M02 comparison](production-migration.md#repeatable-logical-comparison)
covers all columns, sorted rows with duplicates and exact membership
sets. Source, fresh snapshot, destination and both isolated restores
matched every digest below. SQLite integrity was ok and foreign-key
checks returned zero rows. Alembic was at `0001_wst_production_baseline`
with DELETE journaling. The only sequence was tracks = 5183.
All 5,183 recordings had complete metadata, valid media status and
distinct reproducible fingerprints. WST Carol and Jamie had 961 direct
and resolved members and no inclusions. The archive retained one
participant, 961 deck entries, 79 played rounds and four Songmaster events.

| Table | Rows | SHA-256 |
|---|---:|---|
| `alembic_version` | 1 | `f5e9e26529c9ad9224e9bd22972d1525e233a79d65407834b9478d4b9641795f` |
| `catalog_maintenance_state` | 1 | `8df625f31b74f8c8def91716091b8b2796aee968f91bb0ac27c2041a1bf615b1` |
| `catalog_problem_paths` | 0 | `4699bbcf478244598e5d7932d25589bac165f50eb6f9169a6030fd73703360ff` |
| `catalog_problem_tracks` | 0 | `373f30c0e34bb172bcfe8cddc7a184c96b1669101f76e9313f116d88381f4cef` |
| `catalog_problems` | 0 | `248c536520b6e651841f7535151542757bbc54b73ea2f69c0a8e2e418d9c1c7e` |
| `completed_game_deck_entries` | 961 | `dc4dd266fa5d2f16fa46c307b4205f0fd2c9d74fce800a6a21470653c257149d` |
| `completed_game_participants` | 1 | `5195086f998683abc0e3aa476493e61e1224b858bc4bd6dbdb5ded8e799c6525` |
| `completed_game_playlists` | 1 | `3c1e3769f9f3b65623fa880cbb078e78fb99148157aa344201fa13b0a72754db` |
| `completed_game_songmaster_events` | 4 | `f70924031052a91d5dacfcd2896175d140b3dd01e0a8347d06cbfe65d0553acc` |
| `completed_games` | 1 | `b1ca7108096159a2dadfeda68bd136cdfed50adcb69a31beac3ddb872d9cead8` |
| `playback_preferences` | 2 | `fac71fc307cf7518d8c7a4099772dcbae38c5c7e1643dc9996bd1e350633eb96` |
| `playlist_inclusions` | 0 | `c72dbff2476ad246b57578e24258a72b10e7743c6473d00f6b854282c4ac25bd` |
| `playlist_tracks` | 961 | `5c537d324b7feb80bc9cb5680be9968f2f5328033590386b1083ab88228aa0ad` |
| `playlists` | 1 | `4803262c700ae5e38235f69175b90ba6fc3cc4531c9c0e084f2dc0f5b019eaa5` |
| `scoring_configuration` | 1 | `7580fa0d2f16604cd9f653982e57995c7c18e33521a38eccede9eae539ed03cf` |
| `sqlite_sequence` | 1 | `caebf78fdbca774606980aa89ea198b4cc87582c73e026245be394b27797a6d8` |
| `tracks` | 5183 | `55c923356a6aa552670d15b991ff1e87164cbe45979653dd82c3010b13352fdf` |

| Comparison | SHA-256 |
|---|---|
| All 17 tables | `9d860b19a1e5c111a23bdee242af4f7762712014f3544e9ac34807d52c23dfb3` |
| Sorted recording IDs | `b13f4017bec010872640a1a0d32bca1e3cdb45c2c705edadc81e4c79e4493b4a` |
| Maintenance and problem tables | `fea9d316d5a7949a032ff29433cd2d30466806090ddf4b19ad61eb6fa144209f` |
| All completed game tables | `42ae89702aba65c1d15a8e02d7ea9a962b17819e446798126eb715c1c2d497a2` |
| IDs, paths and fingerprints | `b5badcec9f6cad00aa744f268e100f5c087a543b5d829bfafcb38f9de6a999b6` |
| Paths, artist, title, duration, size and fingerprint | `6eecd0c01f10a90bc95e6e5c04e3d0f91a1a40bfa1b8db3e4e69e6494798527c` |
| Paths and sizes | `72283f52087a058ff6f26e3b3e6a141ebd16f576588b1b97c1aae1cff3622348` |
| Playback and scoring | `3f3467141dfd3a02e8607fec3df30052b4d397088fc2b432f412c202327a2159` |
| IDs, paths and creation timestamps | `55bdc704abbcfe5e4ff62409091eaa29362c311a861a3ae9b441f5350faf96dd` |
| Schema | `12bccf8170f8c573400218490d8a446e51875544f1d5b87969bcc46d888c76e2` |
| Playlist ID | `4c3f8ac27320a7cc48a6a525f5031bc8acbb452c5c15c349366a5d3a66b00d19` |
| Direct and resolved member IDs, each | `b4e30dfd7da1b50493a12f230a24c94fd39f2313552e44227133a39d85acb27a` |

## Production verification

The permanent system unit started one worker, PID 8855, at 13:02:41
under wst with CPython 3.14.10 and SQLite 3.53.1. It used /etc/wst/wst.conf,
strict system protection, /var/lib/wst for writes, read-only /srv/wst/music
and the permanent 40-local-music.conf condition. The running namespace
denied access to /mnt, backups, staging and the previous collection.
The worker had the permanent database open. No rehearsal units, trial
paths or runtime overrides were active.

The hostname, LAN IP and Tailscale IP each served the game, Administration,
OpenAPI, catalog, settings, playlist and history endpoints and three
4,096-byte HTTP 206 samples. WebSockets returned no_game. Muted Firefox
162.0.1 played preview tracks 1, 1000 and 1083 from all three selections
past one second with readyState 4. No scored production game was created.

## Backup commissioning

See the [operations and restoration runbook](wxclock-recovery.md). The
installed /etc/wst/RECOVERY.md matches the reviewed instructions.
Both timers are persistent. Ten verified daily backups per tier are
retained, with pending local copies protected under capacity limits.
Local backup runs at 04:00 Pacific, replication at 04:15 with catch-up
checks at 08:15, 12:15, 16:15, 20:15 and 00:15. The first runs were
manual. The first production snapshot completed at 13:03:59.
Local and NAS packages compared byte for byte. Each copy restored
independently to its own protected directory without a key. Both
restores matched each other byte for byte. Only offsets 98 and 99
of the SQLite header differed from the installed migration image.
All logical checks passed and the temporary extracts were removed.

| Recovery item | SHA-256 |
|---|---|
| database/2026-12-21.wst | `9005670f91146f82e19e9b58d142365a70a5e36718b4cbac22cba1a344d4c68f` |
| Extracted SQLite file | `815744695b43c067141e6410ce0f7ec3bd18d2efdc0ee4dd58bc8e68d91fd214` |
| deployment/20261221T210402678150Z.wst | `c2cc9b6f7c3aa6e8b96a9555896be9440e609a9a641b48731f9a59b70e9ebcf4` |
| Extracted deployment tar | `c3a528de1f98e26527451e1b17e32ac145922bf2326e8477010b622f8ad41474` |
| Predecessor deployment/20261221T192242597010Z.wst | `cef5f54307dc2e5a4620eb2ad1362160967c16d00ff31ee233e4fd0d51ea23ff` |

Both tiers retained the current and preceding deployment. Only recovery
instructions changed relative to the previously reviewed 17-member set.
No secret or key was added. The older third generation rotated out.
The NAS copy uses //synology01/syn01 under Other/backups/WST. The
packages are plaintext. Share readers can read their contents. Preserve
independently trusted digests outside the backup locations.

## Permanent startup acceptance

After both restores passed, enabled wst.service and both persistent
timers. Charlie authorized one production reboot immediately before
13:08:36. The boot ID changed from
`dd143ff6-c29d-4c24-af24-3d81787d6c0f` to
`7ede013c-0a9a-453a-93e9-4aadec4b0b9d`.
With no rehearsal override, the music condition validated 5,183 files
in 19.0 seconds. Worker 2119 completed startup at 13:10:10. HTTP
readiness was confirmed at 13:10:14. Early connection refusals during
boot cleared without intervention. Zero restarts were recorded.

The worker opened the permanent file and all logical and physical checks
matched again. All three network routes passed the same 10 JSON requests,
game and Administration pages, audio ranges and idle WebSocket discovery.
The WST input unit succeeded. Configuration, unit, firewall and music
manifest hashes were unchanged. The first timer triggers remained
December 21 at 16:15 for the catch-up check and December 22 at 04:00
for the next snapshot, followed by 04:15 replication. No database or
deployment package was pending.

| Service | Before reboot | After reboot |
|---|---|---|
| OTT | HTTP 200, PID 1865 | HTTP 200, PID 1905 |
| piClock | HTTP 200, PID 1809 | HTTP 200, PID 1852 |
| Health Daybook | HTTP 200, PID 1864 | HTTP 200, PID 1904 |
| SSH | PID 1523 | PID 1575, administrative session verified |
| SFTP | Local unit and timer active | Both active, SFTP pwd succeeded, sync successful at 13:10:25 |
| Synology | CIFS //synology01/syn01 | Same source, NAS database package reverified |

All three hosted web services reported zero restarts. Both OTT timers
were active. No system or user units were failed. No other service
configuration was changed.

After boot the firewall accepted the 127.0.0.1 control and dropped
two packets from the 127.0.0.2 test. Both deployment packages still
matched the NAS byte for byte. The current 17-member deployment passed
verification with zero differences from the live recovery inputs.

## Owner acceptance and travel operation

Charlie inspected the migrated playlist and history, physically scanned
the production invitation QR and confirmed the landing page. The QR was
rendered from RC1's own invitation image without creating a lobby.
He explicitly accepted wxclock and authorized disabling Steve's automatic
startup. At 13:11:31 Steve's boot link was removed. The verified unit
remained loaded, inactive, disabled, PID 0, with RefuseManualStart=no.
Steve's source checksum and logical audit still matched its pre-stop
record. The installed application, configuration, exFAT SSD, music,
sync utility and its private configuration remain in place.

For [travel operation on Steve](development.md#operate-the-service),
attach the original SSD, check its UUID and run
`sudo systemctl start wst.service`. Use <http://steve.local:8000/>.
Finish the game and any maintenance before `sudo systemctl stop wst.service`.
Confirm inactive before removing the SSD. Manual startup was verified
through systemd configuration, executable and storage checks. Steve
remained stopped throughout. Its unit verification succeeded with an
unrelated warning about RestartMode in snapd.service. No change was made
to snapd.

At 13:11:43 the live wxclock database still matched the fresh snapshot.
The worker had zero restarts and the timers were enabled, active and
scheduled. No backups were pending. Both installations now have
independent databases. Never synchronize, merge or overwrite either
with the other. Use the [wxclock music workflow](wxclock-music.md) for
manual mirror updates. The NAS remains authoritative for music only.

## Rollback and deferred work

Rollback was unnecessary. If a cutover check fails before new activity,
stop wxclock WST, preserve evidence, return its WST startup and timers
to their previous disabled states and restore Steve's prior service and
boot policy. Confirm source identity and readiness before redirecting
users. If either installation has new activity, preserve both states and
obtain Charlie's explicit recovery decision before any replacement.
Use the [restore procedure](wxclock-recovery.md) only with authorization.

Charlie accepted the 29-second first selection after the M07 reboot
for RC1. Defer cold-cache investigation and immediate preparation feedback.
Shared-user and denied-identity checks remain open until testers are
available. OTT firewall correction, ten daily copies per tier and explicit
verification that OTT backups are unencrypted remain separate work.
