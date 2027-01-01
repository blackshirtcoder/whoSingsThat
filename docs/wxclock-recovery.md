# wxclock WST backup and recovery runbook

Charlie chose straightforward recovery without encryption or key custody
for WST database backups. M05A uses the same key-independent format for
the reviewed deployment files. The utility only needs the operating
system's Python 3 standard library, SQLite and Pacific timezone data.
The application runtime remains separate. Install the utility at `/usr/local/sbin/wst-backup`
(root 0750), settings at `/etc/wst/backup.json` and these instructions at
`/etc/wst/RECOVERY.md` (both root 0600).

## Production scope

Wxclock uses /var/lib/wst/wst.sqlite3 and /srv/wst/music.
Only the wxclock database belongs in these rotations. Steve's archived
database and the rehearsal copies are independent. Never use them as
automatic recovery sources. Use disposable data for tests.
Keep an independently trusted copy of the utility, these instructions,
the release checksums and known package hashes for recovery.

Both tiers contain plaintext. Anyone able to read NAS files can read the
data, including game history, names, catalog and host configuration.
CIFS projects broadly readable permissions. Server ACLs were not audited.
SHA-256 and logical checks detect corruption. A writer could replace both
data and manifest. Compare with the local receipt or another trusted
digest before trusting recovered files, especially executable content.
A share writer can also delete backups. Never include credentials or
private keys. Review proposed changes to the files below before capture.

## Operations

Persistent UTC timers capture at 09:45 and replicate at 09:50, then every
four hours at 13:50, 17:50, 21:50, 01:50 and 05:50 UTC. Use the date of the
latest 09:45 UTC slot. Pre-slot catch-up after Pacific midnight skips
capture to avoid backdating. Verified retries with no pending work skip.
Capture deployment before and after accepting utility or timer changes.

For authorized commissioning or disaster recovery, keep both timers
disabled until the production database is validated. Verify the account,
source, actual device UUID and production paths. Run one successful
snapshot and replication before enabling both timers. Check the next
triggers. During normal operation leave both timers enabled.

```bash
sudo systemd-analyze verify wst-{backup,replicate}.{service,timer}
sudo systemctl start wst-backup.service
sudo systemctl start wst-replicate.service
sudo /usr/local/sbin/wst-backup status
sudo systemctl enable --now wst-backup.timer wst-replicate.timer
systemctl list-timers --all 'wst-*'
```

Inspect status and logs during normal operation or after a failed job.

```bash
sudo /usr/local/sbin/wst-backup status
systemctl show wst-{backup,replicate}.service -p Result -p ExecMainStatus
sudo journalctl -u wst-backup.service -u wst-replicate.service --since '2 days ago'
sudo journalctl -t wst-backup --since '2 days ago'
sudo du -sh /var/backups/wst/{database,deployment}
df -h /var/backups/wst
findmnt -rn -T /mnt/synology01/Other/backups/WST -o TARGET,SOURCE,FSTYPE
```

Investigate stale local dates, pending counts, verification failures and
unexpected free-space changes immediately. The journal and status command
are local indicators. No external notification channel is configured.
Before 09:50 UTC the new local date can legitimately be awaiting replication.
For a forced verification run `sudo /usr/local/sbin/wst-backup replicate`.
If the share is down, let the next retry catch up. Do not unmount it or
write to the underlying placeholder. Require CIFS `//synology01/syn01`
at `/mnt/synology01`, the normal chubbard ownership and no group or other
write bit on the destination directories.

Local root-only 0700 directories are `/var/backups/wst/database` and
`/var/backups/wst/deployment`. NAS counterparts are
`/mnt/synology01/Other/backups/WST/database` and
`/mnt/synology01/Other/backups/WST/deployment`. Each local 0600 .wst
file is one canonical UTF-8 JSON manifest line, LF, then the closed SQLite
snapshot or deployment tar. NAS publication stages and verifies this same byte
sequence before renaming it. The manifest and payload travel as one
atomic file. Keep the original filenames. Restore extracts separate
manifest.json and snapshot.sqlite3 or deployment.tar files. Do not point
SQLite directly at a .wst package. A NAS restore checks the corresponding
local .sent checksum when present and works without local backup files.

The live file must be wst:wst 0600 under a wst:wst 0700 state directory.
SQLite opens it with mode=ro. The online copy has a 120-second progress
deadline, a one-second busy timeout and an outer ten-minute service limit.
A separate private verification copy runs with query_only after opening
a writable file so SQLite evaluates CHECK constraints. Verification
compares the exact schema and revision pair, integrity, foreign keys,
row counts and M02 logical hashes of every table including sequences.
The v1.1.0 verifier recognizes the original production baseline,
`0002_recording_metadata`, `0003_neither_score`, `0004_deck_release_year` and `0005_player`. Keep this reader
for old and new generations.
A release label alone does not determine the database revision.
Canonical JSON uses sorted keys, compact separators, unescaped Unicode
and no NaN. Each table contributes its ordered columns and rows sorted
by their JSON encoding. SHA-256 also covers the entire closed payload.

The local job never waits for the NAS lock. After a verified publication,
keep ten distinct backup dates per tier. A matching hidden .sent checksum
records a verified remote copy. Unsent dates stay pinned outside rotation.
Retry verifies existing copies and sends missing dates oldest first.
An invalid existing copy blocks destructive rotation. Isolate and
investigate it before any separately approved repair. Do not fabricate
receipts. Keep the last verified copies. Review hidden .partial-, .online-
and .verify- remnants only after confirming no active jobs or restores.
An interrupted CIFS operation can remain in kernel I/O beyond the systemd
timeout. Local snapshots still run independently.

Each job checks free space, reserving 20 GiB plus work space. The pending
warning threshold is 512 MiB or more than one queued generation. The
4 GiB pending ceiling per class stops new writes before unbounded growth.
Each payload is limited to 128 MiB. Alert Charlie and resolve capacity or
replication before reaching those limits. Never delete pending generations
to satisfy retention. Restore directories are outside rotation and must
be removed by exact path after use.

## Deployment acceptance

Keep the latest two verified, distinct deployment generations. Capture
before an approved change and again after accepting it.
Do not capture an unaccepted candidate. The
first capture of each release requires a protected input directory with the original
offline tar.gz, SOURCE-REVISION and BUNDLE-SHA256SUMS. For subsequent
same-release configuration changes the verified preceding archive supplies those
files. Unchanged inputs yield no new generation. Before capture, inspect
all files in HOST_FILES and the release inputs. Any new secret must
be excluded with a separate recovery procedure or referred to Charlie
before capture. Scheduled replication can publish a new generation
automatically.

```bash
sudo /usr/local/sbin/wst-backup capture --release-dir "$verified_release_dir"
sudo /usr/local/sbin/wst-backup capture
sudo /usr/local/sbin/wst-backup replicate --kind deployment
```

v1.0.0 retains format 1 and the DBX-16 file list.
The reader checks v1.1.0, v1.0.0, RC1, RC2, the notification build, DBX-09, DBX-12, DBX-15 and DBX-16 against
their own pinned artifacts. Keep it when rolling back the application.
Review pins for every retained release before any
later upgrade. Never relabel prior snapshots.

The archive includes the original CPython, locked wheels and WST wheel
inside the offline bundle, plus the wxclock environment, WST-only nft
file, units, both tools, settings and these instructions.
After DBX-02 the music files in the deployment are
`usr/local/sbin/sync-music` and `etc/wst/wxclock-music.json`.
The updated backup helper also verifies the exact earlier layout with
`usr/local/sbin/wst-music` and `etc/systemd/system/wst.service.d/40-local-music.conf`
instead of the shared executable. Keep the new reader for both layouts.
Never mix old and new JSON schemas or reinstall the retired condition
on a directly synchronized tree. When recovering from an older deployment,
obtain the reviewed DBX-02 utility, configuration, backup helper and
instructions separately before adopting the new layout.
The mirror is excluded. Review the explicit file
list, pinned release hashes, schema and compatibility before accepting a
different release or adding new configuration files. Record enabled
units separately. After recovery verify wst-input.service, wst.service,
wst-backup.timer and wst-replicate.timer are enabled on wxclock.
Never downgrade a live database by guessing release compatibility.

## Independent restoration

1. Record the desired date, release, manifest identity and caller's
   authorization. Inspect local or NAS filenames with sudo. Use the
   basename without .wst. Work in private local storage. Do not invoke
   database initialization, catalog maintenance or the live service.
2. Run the desired commands below. Each creates a unique root-only
   restore directory under /var/backups/wst, verifies the package and
   checks the extracted payload against its manifest. A failed command
   invalidates that attempt. Compare the reported hashes with recorded
   acceptance evidence and an independent copy when available.

```bash
sudo /usr/local/sbin/wst-backup restore database "$date"
sudo /usr/local/sbin/wst-backup restore database "$date" --nas
sudo /usr/local/sbin/wst-backup restore deployment "$generation"
sudo /usr/local/sbin/wst-backup restore deployment "$generation" --nas
```

3. For standalone extraction on a fresh machine, copy the desired
   production .wst package into a private local directory. Preserve
   its original filename. Set `backup_file` to that local path.
   Obtain the package from a surviving backup medium or an authorized
   share reader. Extraction needs only Python 3 with its standard
   library. It requires no WST installation, key, wxclock credentials,
   local receipt or surviving wxclock disk. Before trusting recovered
   content, compare the **whole package** with a separately trusted
   checksum such as the deployment hash in the M05A acceptance record.
   The embedded checksum alone detects accidental corruption.

```bash
sha256sum -- "$backup_file"
python3 -IBS - "$backup_file" <<'PY'
import hashlib, json, os, sys, tempfile
from pathlib import Path
os.umask(0o077)
src = Path(sys.argv[1]).resolve(strict=True)
raw = src.read_bytes()
line, lf, data = raw.partition(b"\n")
m = json.loads(line)
name = {"database": "snapshot.sqlite3", "deployment": "deployment.tar"}[m["kind"]]
if not (lf and m["format"] == 1 and m["scope"] == "production"
        and src.name == m["generation"] + ".wst" and len(data) == m["bytes"]
        and hashlib.sha256(data).hexdigest() == m["sha256"]):
    raise SystemExit("Invalid package or checksum")
out = Path(tempfile.mkdtemp(prefix="recovered-", dir=src.parent))
(out / "manifest.json").write_bytes(line + lf)
target = out / name
target.write_bytes(data)
if hashlib.sha256(target.read_bytes()).hexdigest() != m["sha256"]:
    raise SystemExit("Discard this failed extraction")
print(target, m["sha256"])
PY
```

   This creates a new private directory containing the manifest and
   either snapshot.sqlite3 or deployment.tar. Never execute a .wst
   file directly. For database recovery, retain the untouched extract
   and use a separate verification copy. Check SQLite integrity, foreign
   keys, revision, counts and the logical digest against the manifest
   using the M02 encoding before any production use. The next step
   recovers the application and backup utility from the deployment
   package.

4. On a clean isolated host or in an empty private reconstruction directory,
   inspect the verified deployment tar and extract into a new directory.
   The following commands assume a root shell with umask 077 and the
   verified tar path in archive. Check the release against trusted values
   before executing recovered files. Never extract over the running host.

```bash
set -euo pipefail
umask 077
mkdir recovery
cd recovery
tar -xf "$archive" --no-same-owner
case "$(cat SOURCE-REVISION)" in
  "def73ccf53b36bdfcf6739bf712a529b3d54a7df")
    version=1.1.0
    archive_sha=4415a1ae223aca18a0f700b60d64915c6b403c27c07601964c3b20704048fa10
    inner_sha=ef6be6ce31e39551796aaeac62bb187be830a27e46a2ad21e63ccc65aed54d17
    ;;
  "9fc7be28c8ac0908b8a1b2f6e700c50e34d7f133")
    version=1.0.0
    archive_sha=ceb77fa8680a1f9c6c19d0951046e174e1b6b1145a16cee11dbab8c82a5e29b1
    inner_sha=2ff18e21025556f3b92a318cc0fcb14c307cf598450beb37feb78191cecad98d
    ;;
  "base 13df2047207967e18c5cec12604d8d3eda573570 + reviewed working tree, build input manifest SHA256 4a5e02c7b518c196b3801174b6ca1e95f913c329d1bc6d8b691a6bb5ad7c9094")
    version=1.0.0rc3+dbx.16
    archive_sha=9ff955d25443e72ba1497bf197d760d95fcb8c9835dbb03a45126e8aded538f6
    inner_sha=ca74f7728327db9372e71193cb2dc6ad9e92f9ca4d5dfecbf68109cfa09f9945
    ;;
  "base 76eafab163f501c15622e11fe4a64a331fa5bcfa + reviewed working tree, build input manifest SHA256 051bdef2c9ac263aba2f326497056bfbd2ec0a6fceac513bbc16cdb251784d8c")
    version=1.0.0rc3+dbx.15
    archive_sha=6368f3430ca89b56c5c6c868d760156ab02d5d809cbbd6442f0c0e4ddae52f6b
    inner_sha=8bf885b681abf8c9c8e9eb10002dd49e6423ba3e4ae52b1b8d82ac4ef97422f0
    ;;
  "base 88c38e6203702d5e4e5eccce7068ef241658ae0b + reviewed working tree, build input manifest SHA256 012b46f96e904cdf514685f83b0223007187f5d50001e44db58c7ca8064fd8dc")
    version=1.0.0rc2+notify.1
    archive_sha=af67c5027062f78087617f1294866584b854b745f522cca01dd4178692e42c42
    inner_sha=209c35d62e6dbbf748ea0a4aa36d84183b5f5140895433dcaafb9395d1327f4e
    ;;
  "base 42a9b26616cbcd5b666edaa9899e01025613a1a2 + reviewed working tree, build input manifest SHA256 5c1d99a860568fb450d589bac54818ad275dd6346a742f538df76b312b6d6366")
    version=1.0.0rc2+dbx.9
    archive_sha=a6b10f1bf50c6abda6c51f9126246ba3c1616d4ed0134ebdf0cf20ec9eb42291
    inner_sha=30dc4e76966236b819a40f20e34bc0c7648243f2e0807fdb023b28b97eeff6b7
    ;;
  "base 504b336cf58416a600ce8a3003f8bd61c40b9416 + reviewed working tree, build input manifest SHA256 226e8ff232b7f939fc67212ea401b04ee7e6dc7b6c791d5d0e2bad7e27bac9f4")
    version=1.0.0rc2+dbx.12
    archive_sha=8ad49f3d4b732538c0a83ee6cba9901addccfcfa6e9bf2aedb3bf3ac26851758
    inner_sha=b93799f79417ce0ef233f3ac373815e1853799b40770a88b539bfa1247e9efca
    ;;
  f55c77d43b4abe4f692338e9885965030023e7c5)
    version=1.0.0rc2
    archive_sha=e6120684be2646e35d3d1110d018da9d5fd44f6169925fbf9d948ff17bae0853
    inner_sha=9c060b72732bbdd1d4cbd548e7e6b44d0f60e7bf353d9514010186e8f7bdd295
    ;;
  ba05022cddff4719cc2ddf14e0c375561a886f5c)
    version=1.0.0rc1
    archive_sha=5704c27eba89e163b608836397a46fb860338d7d661ff89c7daca682f3af95f9
    inner_sha=80f299485f1a9375dd1cb2baa5e736d8b3529a353c411025f209eb509c8b6d6f
    ;;
  *) exit 1 ;;
esac
bundle=whosingsthat-$version-linux-x86_64-offline.tar.gz
echo "$archive_sha  $bundle" | sha256sum -c -
echo "$inner_sha  BUNDLE-SHA256SUMS" | sha256sum -c -
mkdir offline
tar -xzf "$bundle" -C offline --no-same-owner
(cd offline && sha256sum --quiet -c ../BUNDLE-SHA256SUMS)
offline/python/cpython-3.14.10-linux-x86_64-gnu/bin/python3.14 -I -m venv venv
venv/bin/python -I -m pip --isolated --disable-pip-version-check install --no-index --no-cache-dir --only-binary=:all: --require-hashes --find-links offline/wheelhouse -r offline/runtime-requirements.txt
venv/bin/python -I -m pip --isolated --disable-pip-version-check install --no-index --no-cache-dir --no-deps "offline/dist/whosingsthat-$version-py3-none-any.whl"
venv/bin/python -I -m pip check
venv/bin/python -IB -c 'import sys, importlib.metadata as m; print(sys.version, m.version("whosingsthat"))'
```

5. Expect CPython 3.14.10, WST matching the selected release and 64 applicable dependency pins for v1.1.0, 59
   pins for v1.0.0, DBX-16, DBX-15, DBX-12 and DBX-09 (58 for earlier builds). Compare each recovered
   host file with the manifest. For a replacement host rebuild the venv at its final path. Recreate the
   non-login wst account and M03 ownership and confinement. Use the
   recovered wxclock units and configuration, ignoring SSD templates.
   Review device UUIDs, interface, addresses and firewall before enabling
   anything. Verify systemd units and nft syntax. For a DBX-02
   restoration omit the M04 drop-in and publisher. Verify the local ext4
   UUID and recreate missing /srv/wst and /srv/wst/music as root:wst 0750.
   Preserve existing media. Verify the CIFS source and configured folders,
   then preview with `sudo /usr/local/sbin/sync-music /etc/wst/wxclock-music.json`.
   Default comparison uses size and mtime. For an integrity audit add
   `--checksum` explicitly on each pass, including any corrective apply.
   Investigate unexpected removals. Append `--apply` for approved recovery,
   repeat the preview and verify wst can read but cannot write recordings.
   Correct failures and retry. Never silently remap restored track identities.
6. Test a copy of each snapshot separately as wst:wst 0600 inside its own
   0700 directory. Provide an isolated network namespace and read-only
   music. Mask /var/lib/wst, /mnt and backup directories. Set
   WST_DATABASE_PATH to the disposable absolute path, WST_MUSIC_ROOT to
   /srv/wst/music, WST_HOST to 127.0.0.1 and WST_PORT to an unused port.
   Run the recovered Python with `-IB -m who_sings_that.web` as wst in
   that namespace. Verify readiness, catalog and playlist identities,
   composite resolution, settings, archived games, preview range reads
   and a disposable game. Stop gracefully and discard the exercise copy.

## Production replacement requires Charlie's separate approval

Reserve a quiet window, verify no game or maintenance is active and
record the existing service and timer states. Pause only WST backup jobs
and stop mp-https, WST and wst-private.socket gracefully. Keep the certificate timer from restarting ingress during recovery and restore it afterward. Confirm no open SQLite handles. Preserve the
whole displaced database directory, including any WAL, SHM and journal
files, as a protected rollback generation. Never mix sidecars. Prepare
a fresh sibling directory on the same filesystem with wst:wst 0700
and a copy of the independently verified snapshot named wst.sqlite3,
wst:wst 0600. Compare checksums again. With the service stopped, move
the old directory aside and rename the new directory into place.
Confirm the effective environment, local music access, schema and logical
identities before starting. Verify service, HTTP, browser, media and
history before admitting users. Reinstate the authorized timer state.
A failed check requires stopping WST and preserving the failed directory,
then restoring the original directory and matching release as a unit.
Escalate discrepancies to Charlie. Keep recovery copies until acceptance.

## WST access notification build

The 1.0.0rc2+notify.1 helper verifies the original RC1 and RC2 packages
and the wxclock notification build. Format 1, schema, backup schedules,
storage and retention stay unchanged.
Use the v1.1.0 reader for all retained identities.
For the notification build, SOURCE-REVISION identifies the
base commit and the SHA-256 of the build input manifest in the offline
bundle. It was built before a release commit. Verify the pinned bundle
and its SHA256SUMS before use. Use the original private Python runtime
and install the versioned wheel in a fresh venv.

Restore the wst account before validating notify policy. On wxclock the
additional notify-publish group and the matching notify access registry
and policy are recovered separately per notify's recovery guide. Recheck
the running WST process groups after restart. Missing notify does not
prevent restoration or gameplay. Keep Steve’s archive separate.
The standalone MusicBrainz provider is outside WST recovery.

## DBX-09 metadata upgrade and rollback

Check game discovery and maintenance for idle before stopping WST.
Take a verified stopped SQLite backup and retain the prior environment.
Install the new reader and this guide alongside the fresh offline venv.
Keep the existing wxclock units, timers, configuration and private runtime.
The DBX-09 bundle omits Steve's templates. Startup migrates the baseline
in place. Verify the revision and integrity before Reconcile Catalog.
Allow the metadata phase to finish unattended. It can take hours.
Recovery of a populated database needs no new scan. Recreate
`/opt/musicMetadata` separately per DBX-05 for future lookups.

For a rollback after migration, stop WST, preserve the upgraded database
with all companions, and pair the previous venv at its original path with
a verified pre-upgrade database (wst:wst 0600). Never run the old build
against revision 0002. Retain the current backup reader for restored
packages. Recheck runtime version, discovery, maintenance and counts.
Follow the approval requirements above for a production restore.

## DBX-12 scoring migration and rollback

The DBX-12 reader recognizes `0003_neither_score` and both prior production
schemas. Retain the current reader on rollback. The DBX-09 reader
cannot verify schema 0003. Deployment membership and format are unchanged.
Use the pinned offline working-tree build `1.0.0rc2+dbx.12` from
`/root/wst-dbx12-20261227/release` for this deployment. Check the inner
manifest, source revision and outer hashes against the DBX-12 reader.
Recreate the venv at its final path using the retained private runtime.
Do not capture the new deployment into rotation until Charlie accepts it.
The prior environment is `/opt/wst/venv.pre-dbx12` and the stopped recovery
point is `/var/backups/wst/pre-dbx12-20261227/wst.sqlite3`.

Before cutover, check for idle gameplay and maintenance, stop WST
and verify a fresh stopped database backup. Preserve the prior environment.
Upgrade the live database in place with the new application. Never copy a
Steve database or fixture to wxclock. Startup adds the fixed Neither setting
and snapshot column. Existing snapshots get zero. Missing snapshots stay
unavailable. No catalog rebuild, reconciliation or media sync is needed.
Verify schema, integrity, foreign keys, existing metadata including manual
edits, playlists, game history and other settings against the backup. Verify
a new backup with the updated reader.

For rollback, stop WST and preserve the upgraded database with all sidecars.
Pair the prior application with the verified pre-upgrade database following
the restore procedure above. Never start DBX-09 against revision 0003.
Keep the newer reader to handle both backup generations.

## DBX-15 deck year migration and rollback

Use the pinned release directory `/root/wst-dbx15-20261228/release`.
Its application wheel has SHA-256
`547856bb388c12a97dbc972304fbcce52b31004151e0f0e4f60ec8df2eff3a50`.
Keep the current backup reader even after rolling the application back.
The DBX-12 reader cannot verify revision 0004. Deployment membership,
backup format and timers are unchanged. Capture this release into rotation
only after Charlie accepts production.

Startup adds a nullable release year to the completed deck entries.
All pre-upgrade years remain NULL. Never backfill them from the current catalog.
Check every prior column, game hash, playlist membership, metadata and setting
against the stopped recovery point, plus SQLite integrity and foreign keys.

For rollback, stop WST and preserve the upgraded file with all sidecars.
Verify `SHA256SUMS` under `/var/backups/wst/pre-dbx15-20261228`.
Restore its revision 0003 database with the restore procedure above and
return `/opt/wst/venv.pre-dbx15` to `/opt/wst/venv` after preserving the
new environment. Never open revision 0004 with DBX-12. Account for later
games and edits before reverting. Verify the prior version, settings,
game history and access after restart.

## DBX-16 provider and rollback

Schema remains 0004. The deployment includes the wxclock unit and environment
with cache settings and a token file path. Keep the provider, reference DB,
cache and credentials outside both rotations. Never put a token value into
the environment file. Reprovision /etc/musicMetadata/discogs-token separately
(wst:wst 0600). Verify access as wst without printing the token.

Restore lookupSong.py, onlineCache.py and onlineSources.py from
git@github.com:blackshirtcoder/musicMetadata.git at
f4b51ebfd7ccef74290eec7e0ba3bbe465b8876a. Stage all three beside
/mnt/synology01/Other/MusicBrainzData/musicbrainz.sqlite copied to local
storage (15,582,461,952 bytes, SHA-256
0b1283117b807ca70f7f218c5de2bc539675404b70f08f93bd1930d149187bbe).
Check work_recordings.performance_date and performance_year, compare
the offline self-test years and verify the isolated import as wst before
switching the directory as a unit with WST stopped. Use /opt/musicMetadata
root:wst 0750 and files root:wst 0440. The service creates its own 0700
cache directory. No music sync, database initialization or rebuild is needed.

For application rollback verify idle gameplay and maintenance, stop WST,
preserve the current deployment and take a verified database snapshot.
Return /opt/musicMetadata.pre-dbx16 and /opt/wst/venv.pre-dbx16 to
their original names together. Restore wst.service and wst.conf from
/var/backups/wst/pre-dbx16-20261228 to their original locations and modes.
Reload systemd, start WST, verify readiness, integrity, counts and playback.
Keep the newer backup reader. Retain the current catalog and corrections.
Restoring the stopped wst.sqlite3 would discard later changes and requires
separate approval under the production replacement procedure above.

## v1.0.0 upgrade and rollback

Use the release inputs in `/root/wst-rel01/release` and check the source,
archive and inner hashes above. DBX-16 and v1.0.0 share schema 0004, the
same CPython runtime, all dependency pins and the DBX-16 provider.
Preserve the existing units, environment, media, provider and database.
Use a fresh venv at the final path. Install the matching backup reader
and this guide before capturing the accepted release.

For rollback confirm no active game or maintenance, stop WST and take a
verified SQLite backup. Preserve the v1.0.0 venv under a free sibling name.
Return `/opt/wst/venv.pre-rel01` to `/opt/wst/venv`. Keep the v1.0.0
backup reader and guide. Start WST, check the DBX-16 version, service,
database integrity, logical hashes and media access. Preserve the live
database. Replacing it with the stopped copy in
`/var/backups/wst/pre-rel01` would lose subsequent changes and requires
separate approval. The DBX-16 provider rollback above applies only to
the earlier transition from DBX-15.

## v1.1.0 and schema 0005

Use /root/wst-mp08/release and the verification steps above. Recover
the shared mp-https base services, mp-ingress group, restricted network,
DNS, Tailscale certificate timer and Caddy binary separately per MP-02A.
Restore the four private ingress files from the deployment with no
prototype overrides. Provision /etc/wst-private (root 0700) and google.json
(root 0600, only client_id and client_secret from the registered web client).
Keep the exact HTTPS callback /auth/callback. Preserve the DBX-16 provider.
Enable wst.service and mp-https-cert.timer. WST requires its socket and
the certificate job starts ingress. Verify root:mp-ingress 0660 on
/run/wst-private.sock, both private addresses, sign-in, admin denial
for ordinary listeners and HTTP game discovery.

With ingress, WST and socket stopped, run as wst using
`/opt/wst/venv/bin/python -I -m who_sings_that.database.listeners /var/lib/wst/wst.sqlite3 list`.
Use bootstrap instead of list only on initial upgrade with no listeners.
For lockout privately verify the owner UUID and address before using recover.
It resets the binding and revokes owner sessions while keeping the UUID.
See the [operator procedure](wst-mp04.md#later-installation-and-recovery).
Preserve the existing 0004 release and its stopped
backup. Verify the new schema digest, listener approvals, settings and
personal counts after a test restore. The new capture clears sessions
only in the snapshot. Run operator `revoke-all` on any alternative recovery
copy before starting services. Review restored grants for stale approvals.
Treat email addresses and listening information as private plaintext.
Keep /etc/wst-private/google.json and all TLS key material outside both
backup classes. Reprovision them separately. The 1.1 deployment allowlist
includes the private socket, WST and ingress drop-ins and Caddyfile.
The separate cutover package under /var/backups/wst/mp08 and
/mnt/synology01/Other/backups/WST/mp08 is outside daily rotation.
Use standalone extraction above. Prefer newer verified 0005 dailies.

### Player rollback decision

A v1.0.0 rollback requires a matching 0004 recovery point. Stop ingress,
WST and its socket and preserve the entire newer database and sidecars
separately, with an independently verified snapshot. Compare the recovery
point with subsequent listener, catalog, settings and game activity.
If newer data exists, obtain an explicit owner decision on recovery and
possible data loss before restoring the older snapshot. Prefer recovering
forward on 0005. Never run a downgrade or overwrite the newer copy.

Restoring 0004 loses all production player accounts, ratings, preferences,
listening data and any later game or catalog changes. Use the stopped
/var/backups/wst/pre-mp08/wst.sqlite3 and /opt/wst/venv.pre-mp08
at the original paths after approval. Restore REL-01 base units, remove
the player drop-ins and socket, reload systemd and keep private ingress
and its start timer stopped. The former LAN admin has no login. Review
that exposure before restarting. Retain the current backup reader
for both generations. Restore the matching runtime and access configuration
and verify access and data before resuming backups. A same-day daily
capture can reuse an earlier generation. Inspect the restored revision
and logical inventory before relying on it. See the [MP-07 rehearsal](wst-mp07.md#migration-backup-and-rollback).
