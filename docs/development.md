# Development and verification

Use a disposable checkout for clean installation and acceptance verification.
Use the [local setup instructions](../README.md#run-locally) to run the game.
Run the commands below from the checkout root on a POSIX system.

Wxclock is primary. See the [RC2 installation and recovery record](wst-p03.md).
Use the [M08 production record](wxclock-m08.md) for URLs,
cutover evidence and host roles. See the
[production migration plan and acceptance gates](production-migration.md)
for the deployment design. Never copy the Steve SSD unit over wxclock.
For wxclock backups use the [recovery runbook](wxclock-recovery.md)
and [acceptance record](wxclock-m05.md). Keep the backup utility on
system Python with its standard library, outside the application venv.
Both backup classes are unencrypted. Check deployment inputs for secrets
before capture and verify trusted checksums before recovery.
Use the [wxclock operational record](wxclock-m03.md) for the installed
system units, access boundary, verification and disposable test procedure.
See the [M04 music runbook](wxclock-music.md) for the current local
publication and startup condition. The M03 empty music fixture predates
that condition. Subsequent disposable tests should use the verified local
mirror and redirect only the database to private test storage.
The SSD synchronization and unit installation procedures below remain
specific to Steve. Never initialize over a migration database.

## Toolchain and installation

The accepted toolchain used CPython **3.14.10**, Node.js **22.23.3**,
Playwright **1.56.0**, and an explicitly selected **Firefox 155.0** executable.
These are verified versions. The package requires Python 3.14 or newer.
Use a Node release that provides the APIs used by the tests, including
`Promise.withResolvers()` and `Array.prototype.toSorted()`. Browser runs that
generate MP3s require FFmpeg on PATH with the `libmp3lame` encoder.

```bash
uv lock --check
uv sync --locked
uv run --locked python --version
uv run --locked python -c 'from importlib.metadata import version; print(version("whosingsthat"))'
uv pip check --python .venv/bin/python
node --version
ffmpeg -hide_banner -encoders 2>/dev/null | grep libmp3lame
```

The installed distribution is `whosingsthat`. For v1.0.0-rc.1, it reports
`1.0.0rc1`, which should match `pyproject.toml`, the project entry in
`uv.lock`, and the `info.version` field at `/openapi.json` on the running
server. A retained editable environment can report older metadata until
synchronized.

The application wheel contains the runtime Python code, Alembic migrations
and template, and the web assets, including sounds. The full checkout contains
the lockfile, documentation, developer tools and fixture seeders, and the
complete Python, JavaScript, and browser suites. Use the checkout for
verification and repository diagnostic commands. Use `uv build` in a disposable
checkout to build the sdist and wheel.

## Database initialization

Use `wst-init-db DATABASE_PATH` before the first startup for a new database.
There is no default destination. In a checkout, run the command through the
locked environment. This example creates a disposable database and empty
music directory.

```bash
wst_test_data=$(mktemp -d "${TMPDIR:-/tmp}/wst-local.XXXXXX")
mkdir "$wst_test_data/music"
uv run --locked wst-init-db "$wst_test_data/catalog.sqlite3"
WST_DATABASE_PATH="$wst_test_data/catalog.sqlite3" \
WST_MUSIC_ROOT="$wst_test_data/music" \
uv run --locked python -m who_sings_that.web
```

The parent directory must exist and allow the invoking user to write and
traverse it. On Linux, use a filesystem that supports hard links. The
initializer refuses any existing destination entry, including a broken
symlink. An existing SQLite journal, WAL, or shared-memory file at the
intended database name also prevents publication. Choose a fresh path in
either case.

Exit status 0 reports a verified database at revision
`0001_wst_production_baseline` and includes the destination. Initialization
requires only the path. There are two playback rows with offset 30 seconds,
duration 30 seconds, plateau 10 percent, and no selected playlist. The scoring
seed is 20 points for artist, 20 for title, and 60 for both, with a maximum
multiplier of 3. The catalog maintenance record has no last successful run.
Songs, playlists, catalog problems, and all game history and participants
start empty.

Usage errors exit with status 2. Initialization failures report the path
and cause and return a nonzero status. The initializer builds a uniquely named
database in the destination directory, commits the schema, seeds and Alembic
revision in one SQLite transaction, verifies the database, and closes its
connections before publishing with an exclusive hard link. If the process
stops before publication, the final path remains free unless another process
has claimed it. Fix the reported error and retry using that path. After
publication the path contains the complete database, so a repeated command
refuses it. A killed process can leave its private `.wst-init-*` or
`.wst-init_alt-*` files behind. The initializer never removes another run's
scratch files. These guarantees were tested for process interruption.
Filesystem power-loss durability has not been verified.

Point server startup at an initialized database. The runtime checks
compatibility before applying recognized production upgrades. The twelve
developmental revisions through `0012_scoring_snapshots` are retired.
Databases created by that chain, including the v0.3.0 release database, are
incompatible with the production baseline. There is no in-place conversion.
The retired migration files and their upgrade tests are available in
Git at `dc815455f83e1dbd5e05f82108fe0a872e2f3882`. Use a fresh disposable
database for current development and keep pre-consolidation databases and
their backups intact.

## Python and JavaScript

```bash
uv run --locked python -m pytest
node --test --experimental-test-isolation=none tests/js/*.test.mjs
uv run --locked ruff check .
git diff --check
```

The Node command reports individual test cases. The accepted H2 baseline
was 1,360 Python tests and 145 JavaScript cases across 18 files, and all
13 Firefox runners below passed.
Python HTTP and WebSocket tests explicitly initialize disposable databases
and can require ephemeral loopback sockets.

## Playlist preparation verification (WST-P02)

Use a disposable SQLite database. Selection reads one stored membership
snapshot and builds the shuffled deck from catalog health and stored
duration. The prepared count reflects duration eligibility. Physical
availability is checked during gameplay, including Start Game and Play Song.
A recording changed since maintenance can have stale duration or fail in
browser preparation. Preserve containment and readability checks there and
at protected delivery. See [the gameplay contract](../PROJECT.md#603-gameplay-integration).

Run the focused regression with loopback available.

```bash
uv run --locked python -m pytest tests/test_application_start_game.py \
    tests/test_websocket_transport.py -k 'playlist or preparation or media or selection or music_guard'
```

`test_database_only_preparation_over_websocket` uses 961 eligible records
and an absent music root. It records attempted accesses even if the caller
handles the error. Require zero attempts for direct selection, composite
selection, replacement, reselection and remembered Create Game. Measure
first and repeated click-to-confirmation times separately from Start Game
and Play Song. Avoid machine-dependent timing thresholds and host cache
flushes. The standalone loading indicator was withdrawn after P02 physical
acceptance. Preserve pending-command suppression and authoritative recovery.

## Firefox regressions

The server subprocesses and fixture seeders expect the default POSIX
`.venv/bin/python` created at the checkout root. Keep that environment even
when using a separate Playwright environment. Set `WST_TEST_FIREFOX` to the
absolute path of a Playwright-compatible Firefox 155.0 executable. In the
accepted runs this was the Playwright Firefox build in the `firefox-1543`
browser directory. Use the actual file location on your machine. Playwright
1.56.0's default installation (`python -m playwright install firefox` in its
environment) supplies Firefox 142.0.1 and has known Administration and Catalog
layout differences. Use the accepted executable for those assertions.

Run the following in Bash. The runners report the actual launched Firefox and
Playwright versions. Presentation Sort requires an explicit `--firefox` path
and Firefox 155 or newer. Playlist Sort also supports an explicit override.
Leave the optional Game History `--fixture` unset for synthetic data. If
Playwright 1.56.0 is already installed in an isolated verification environment,
the wrapper can invoke that environment's Python directly in place of
`uv run --locked --with playwright==1.56.0 python`. Keep the working directory
and the fixture arguments the same.

```bash
unset WST_DATABASE_PATH WST_MUSIC_ROOT WST_MUSIC_VOLUME_UUID WST_HOST WST_PORT WST_PUBLIC_URL
unset WST_LOG_LEVEL WST_MAX_WEBSOCKET_MESSAGE_BYTES WST_MEDIA_CAPABILITY_LIFETIME_SECONDS
export WST_TEST_FIREFOX=/absolute/path/to/firefox-1543/firefox/firefox
export PYTHONPATH="$PWD"

wst_browser_output=$(mktemp -d "${TMPDIR:-/tmp}/wst-browser.XXXXXX")
mkdir "$wst_browser_output/playlist-sort" "$wst_browser_output/presentation-sort"

wst_browser() {
    uv run --locked --with playwright==1.56.0 python "tests/browser/$1.py" "${@:2}"
}

wst_browser run_admin_regressions
wst_browser run_audio_lifecycle_regressions
wst_browser run_catalog_mutation_regressions
wst_browser run_catalog_problems_regressions
wst_browser run_catalog_rebuild_regressions --screenshots "$wst_browser_output/rebuild"
wst_browser run_catalog_regressions
wst_browser run_game_history_regressions --screenshots "$wst_browser_output/history"
wst_browser run_live_lifecycle
wst_browser run_playback_scoring_regressions --screenshots "$wst_browser_output/scoring"
wst_browser run_playlist_sort_regressions "$wst_browser_output/playlist-sort"
wst_browser run_portable_playlist_regressions
.venv/bin/python tests/browser/run_presentation_sort_regressions.py \
    "$wst_browser_output/presentation-sort" --seed
wst_browser run_presentation_sort_regressions "$wst_browser_output/presentation-sort" \
    --firefox "$WST_TEST_FIREFOX"
wst_browser run_production_ui_regressions
```

Use a shell with no inherited WST launch overrides as shown above. Live runners
explicitly initialize or copy a compatible scratch database and launch a
server on loopback with isolated music fixtures. Keep fixtures and screenshots in the disposable output directory.
A browser assertion that audio played does not verify that a physical speaker
was audible.

## Synchronize production music from the NAS

The following instructions apply to **Steve**. On wxclock use the
[separate administrator command](wxclock-music.md#operator-workflow).

Use [music-sync.example.json](../tools/music-sync.example.json) as a template
for a private UTF-8 JSON file outside the checkout. The standalone
[sync_music.py](../tools/sync_music.py) runs on Linux with system Python
3.10 or newer and `rsync` on `PATH`. It works as `chubbard` through a
symbolic link in the home directory.

```bash
ln -s /absolute/path/to/whoSingsThat/tools/sync_music.py "$HOME/sync-music"
"$HOME/sync-music" "$HOME/music-sync.json"
"$HOME/sync-music" "$HOME/music-sync.json" --apply
```

Run the preview first and review the itemized copies and deletions before
using `--apply`. The NAS is authoritative. Each selected folder is mirrored
at its corresponding relative path. Remove a selection from the JSON to
stop managing that folder. Its existing copy stays on the SSD unless a
subsequent selection covers it as a descendant.

| JSON key | Value |
| --- | --- |
| `source_mount` | Absolute CIFS mount point, such as `/mnt/synology01`. |
| `source_mount_source` | Exact Linux CIFS source identity, such as `//synology01/syn01`. |
| `source_root` | Absolute NAS music directory on that share. |
| `destination_mount` | Absolute mount point for the kernel exFAT filesystem. |
| `destination_uuid` | exFAT filesystem UUID, such as `14FC-C1C5`. |
| `destination_root` | Dedicated directory directly below the SSD mount, such as `/mnt/extreme-ssd/WST Music`. |
| `folders` | Nonempty list of selected directory paths relative to the music roots. Use slash separators. Spaces and Unicode are supported. |

The utility displays live rsync progress and itemized changes under
`PREVIEW` or `APPLY` headings, followed by compact per-folder summaries.
A successful run ends with grand totals and elapsed time. In preview,
transfer and deletion counts describe proposed changes. ANSI colors are
enabled on terminals and omitted for redirected streams or when
`NO_COLOR` is set.

Use normalized absolute paths. Symlink path components, missing source
selections, nested mounts, overlapping selections and case-conflicting
selection names abort the run. Use names that exFAT can represent inside
each selected tree, including unique names under case-insensitive
comparison. Review case-only renames on Steve before relying on them.
The utility verifies active Linux mount identities and resolves the UUID
through `/dev/disk/by-uuid`. It processes only the selected directories
using pinned directory descriptors.

Rsync matches files by relative pathname and uses its standard size and
modification-time comparison at whole-second precision. An edit that
preserves both size and comparison timestamp may be skipped. The utility
preserves source modification times and uses rsync's default timestamp
window. Physical acceptance on Steve produced clean repeat previews with
CIFS and exFAT, so the default window remains in use. Rsync skips symlinks
and special files. See the [rsync manual](https://download.samba.org/pub/rsync/rsync.1).
Unix ownership and permission metadata are omitted. A nonzero status
means the run failed. Successfully transferred files can already be present
after a failure. Restore access or fix the reported error, then preview
and retry. Rsync suppresses its deletion pass on detected source I/O errors.

### Steve's SSD mount established in F1

The SSD is mounted at `/mnt/extreme-ssd` with the kernel exFAT driver.
The original F1 fstab entry uses the `wst-music` system group (GID 998).
See [on-demand SSD mounting on Steve](#on-demand-ssd-mounting-on-steve)
for the F2 refinement and physical acceptance.

```fstab
UUID=14FC-C1C5 /mnt/extreme-ssd exfat rw,nofail,x-systemd.device-timeout=10s,uid=1000,gid=998,fmask=0137,dmask=0027,iocharset=utf8,nosuid,nodev,noexec 0 0
```

The mount gives `chubbard` (UID 1000)
read/write access, `wst-music` read access and directory traversal, and
other unprivileged accounts no access (files 0640, directories 0750).
exFAT applies this ownership and these masks across the whole filesystem.
`/mnt/extreme-ssd/WST Music` is the dedicated synchronization directory.
Group members can also read unrelated SSD contents. The WST unit supplies
`wst-music` as a supplementary service group. Keep the production database
on internal storage.
The systemd `nofail` option allows boot when the SSD is absent. The sync
utility still requires both configured mounts to be present and verified.
See the [Linux exFAT mount options](https://www.kernel.org/doc/html/latest/filesystems/exfat.html)
and [Ubuntu 22.04 systemd mount documentation](https://manpages.ubuntu.com/manpages/jammy/man5/systemd.mount.5.html).

On Steve, the owner runs `~/sync-music ~/music-sync.json` for a preview.
The link points to the repository utility. The private configuration
selects folders under `/mnt/synology01/audio/Music` and mirrors them into
`/mnt/extreme-ssd/WST Music`. See the [F1 physical acceptance record](../PROJECT.md#physical-acceptance-on-steve).

Run the targeted verification from the checkout:

```bash
.venv/bin/python -m pytest -q tests/test_sync_music.py
.venv/bin/ruff check tools/sync_music.py tests/test_sync_music.py
git diff --check
```

## Production service on Steve

Steve is now the independent travel installation. The following unit
and SSD instructions apply only to that host. For daily operation use
[manual travel startup and shutdown](#operate-the-service).

The [unit](../deploy/wst.service) runs the installed wheel as one Uvicorn
process. The [environment template](../deploy/wst.conf) binds IPv4 port 8000
on all interfaces and sets the LAN invite URL to
`http://steve.local:8000/`. Keep that URL on Steve only. WST assumes a
trusted LAN. Leave router and firewall configuration as installed.

### Build a release bundle

For release candidates, use a clean build checkout of the exact approved release source
commit and uv. Record the commit and SHA-256 checksums of the artifacts
and offline bundle. Verify an offline install of the wheel in a fresh
environment with an initialized disposable SQLite database and disposable
music root. Verify installed metadata, OpenAPI, packaged resources,
initialization, and startup and restart. Retain the verified bundle for
candidate acceptance and cutover.

Stage on Steve or a compatible Linux x86-64 glibc machine. The example pins the
previously verified CPython 3.14.10. Use a reviewed newer 3.14 patch build
when updating the runtime, and record the exact versions and source
revision shipped. Runtime and dependency downloads happen in this build
step. Transfer the complete bundle to Steve if building elsewhere.
[uv command reference](https://docs.astral.sh/uv/reference/cli/)

```bash
wst_bundle=$(mktemp -d /tmp/wst-release.XXXXXX)
wst_python=3.14.10
wst_runtime=cpython-$wst_python-linux-x86_64-gnu

uv python install --no-bin --no-registry --install-dir "$wst_bundle/python" "$wst_python"
uv build --out-dir "$wst_bundle/dist"
uv export --locked --no-dev --no-emit-project --format requirements-txt \
    --output-file "$wst_bundle/runtime-requirements.txt" >/dev/null
"$wst_bundle/python/$wst_runtime/bin/python3.14" -I -m pip --isolated download \
    --only-binary=:all: --require-hashes --dest "$wst_bundle/wheelhouse" \
    -r "$wst_bundle/runtime-requirements.txt"
install -m 0644 deploy/wst.service deploy/wst.conf "$wst_bundle/"
```

There should be one WST wheel in `dist`. Retain the bundle for repeat
installation or rollback. The deployment runs from internal storage,
including the copied CPython runtime, installed package, dependencies,
configuration and SQLite database. The service does not invoke uv, access
the checkout or owner's home, contact the NAS, or download dependencies.

### Install the runtime, package and unit (F2b)

Perform these commands on Steve only after approval of F2a. Set
`wst_bundle` to the verified bundle and `wst_runtime` to its CPython
directory name if they were built elsewhere. First check the existing
SSD configuration from F1. The filesystem is exFAT and its mount options
should give the music group GID 998, file mode `0640`, and directory mode
`0750`. The owner can continue to synchronize the SSD as described above.

```bash
getent group wst-music
findmnt --mountpoint /mnt/extreme-ssd -o TARGET,SOURCE,UUID,FSTYPE,OPTIONS
stat -c '%a %U:%G %n' /mnt/extreme-ssd '/mnt/extreme-ssd/WST Music'
sudo ss -ltn 'sport = :8000'
```

Check for name collisions before creating the dedicated account and primary
group. The account has no home directory or login shell. Only the service
adds `wst-music` as a supplementary group. The application, runtime, and
service configuration are root-owned. The state directory is private to
`wst` so SQLite can create journals or other sidecars there.

```bash
getent passwd wst
getent group wst
# For a first install with both names free:
sudo useradd --system --user-group --no-create-home --home-dir /nonexistent \
    --shell /usr/sbin/nologin wst
sudo install -d -o root -g root -m 0755 /opt/wst /opt/wst/python
sudo install -d -o root -g root -m 0750 /etc/wst
sudo install -d -o wst -g wst -m 0700 /var/lib/wst
sudo cp -a --no-preserve=ownership -- "$wst_bundle/python/$wst_runtime" /opt/wst/python/
```

Install into a fresh venv at the final path. Run this block from a shell
that stops on an unexpected error, or stop on the first error yourself.

```bash
sudo /opt/wst/python/"$wst_runtime"/bin/python3.14 -I -m venv /opt/wst/venv
sudo /opt/wst/venv/bin/python -I -m pip --isolated --disable-pip-version-check install \
    --no-cache-dir --no-index --only-binary=:all: --require-hashes \
    --find-links "$wst_bundle/wheelhouse" -r "$wst_bundle/runtime-requirements.txt"
sudo /opt/wst/venv/bin/python -I -m pip --isolated --disable-pip-version-check install \
    --no-cache-dir --no-index --no-deps "$wst_bundle"/dist/whosingsthat-*.whl
sudo -u wst -- /opt/wst/venv/bin/python -I -m pip check
sudo -u wst -- /opt/wst/venv/bin/python -I -c \
    'from importlib.metadata import version; import sys; print(sys.base_prefix, version("whosingsthat"))'
```

On first install, copy the environment template. Retain the host's
`wst.conf` on application updates.

```bash
sudo install -o root -g root -m 0600 "$wst_bundle/wst.conf" /etc/wst/wst.conf
sudo install -o root -g root -m 0644 "$wst_bundle/wst.service" /etc/systemd/system/wst.service
sudo systemd-analyze verify /etc/systemd/system/wst.service
sudo systemctl daemon-reload
```

Proceed to the disposable acceptance procedure below. Leave
`/var/lib/wst/wst.sqlite3` absent and leave the service stopped and disabled
at F2b handoff. Assignment G owns deliberate initialization of that path.
Normal startup uses Assignment E's compatibility and migration checks.

### Operate the service

For travel, attach Steve's original SSD. Confirm that /mnt/extreme-ssd
is the exFAT volume with UUID 14FC-C1C5 and the music directory exists.
Use the retained database and the system unit. Keep startup disabled.
Games and edits made here stay on Steve. Never sync, merge or copy the
two databases back and forth. Use a trusted network for Administration.

```bash
findmnt -T '/mnt/extreme-ssd/WST Music' -o TARGET,FSTYPE,UUID
test -d '/mnt/extreme-ssd/WST Music'
sudo systemctl start wst.service
curl --fail --retry 10 --retry-connrefused -o /dev/null http://steve.local:8000/openapi.json
systemctl show wst.service -p ActiveState -p UnitFileState
```

Use `sudo systemctl status wst.service` and
`sudo journalctl -u wst.service -b -n 100` for diagnostics. Finish play
and maintenance, then stop WST and verify inactive before ejecting the SSD.

```bash
sudo systemctl stop wst.service
systemctl show wst.service -p ActiveState -p UnitFileState
```

Use `sudoedit /etc/wst/wst.conf` for host configuration. This is a systemd
environment file. Quote values with spaces as in the template. Restart with
`sudo systemctl restart wst.service` to apply edits. For unit file changes,
reload systemd before restarting. Keep the configured UUID and mount
dependencies consistent with the F1 mount. The guarded music root must be
absolute. Development launches without `WST_MUSIC_VOLUME_UUID` may use
ordinary fixture directories.

Crash and startup failures can be retried after five seconds, with at most
three starts within 60 seconds. Use `sudo systemctl reset-failed wst.service`
after correcting an error that hit the start limit. Uvicorn sends its logs and
the server's error output to journald. An orderly stop sends SIGTERM and
allows the lifespan to cancel or drain maintenance according to its existing
cancellation boundary. After 120 seconds systemd can send SIGKILL. A task in
uninterruptible kernel I/O may remain until the kernel operation returns.
Wait for the old process to exit before attempting another start or touching
database files. A restarted process begins with idle maintenance and a new
game lifecycle. SQLite recovers an interrupted write transaction.

The unit is bound to both the F1 mount and the SSD UUID device. Removal of
either causes a stop. The application also checks the volume at startup,
before Discovery and before entering Database Update. A missing UUID link,
wrong device, changed directory or mount, or directory I/O failure at a
check aborts maintenance before writes. A healthy empty inventory still has
its usual meaning. Once Database Update begins, it can finish applying the
verified plan without accessing music storage. The checks guard against
mount loss and path fallback. They cannot diagnose every device fault.
A media request already in progress can fail on loss.
[Ubuntu 22.04 systemd unit dependencies](https://manpages.ubuntu.com/manpages/jammy/man5/systemd.unit.5.html)

For planned removal, close applications using the SSD, let owner
synchronization finish, and use the clean unmount procedure below. The
existing `nofail` entry allows the host to boot if the SSD is absent. A
WST start requested without the SSD can fail after the 10-second device
wait. Once the SSD is attached, use the following to mount it explicitly
and start WST. With on-demand mounting armed, ordinary directory access
can perform the mount first. A replug alone does not start WST.

```bash
sudo systemctl start 'mnt-extreme\x2dssd.mount'
findmnt --mountpoint /mnt/extreme-ssd -t exfat -o TARGET,SOURCE,UUID,FSTYPE,OPTIONS
if systemctl is-failed --quiet wst.service; then
    sudo systemctl reset-failed wst.service
fi
sudo systemctl start wst.service
sudo systemctl status wst.service
```

### On-demand SSD mounting on Steve

The F2 refinement adds `x-systemd.automount` to the existing SSD entry.
Ordinary directory access triggers the exFAT mount, including access from
a file manager or Darktable. The trigger can wait with the SSD absent.
The actual mount keeps the existing 10-second device timeout. No idle
timeout is configured. [systemd 249 automount options](https://www.freedesktop.org/software/systemd/man/249/systemd.automount.html)

```fstab
UUID=14FC-C1C5 /mnt/extreme-ssd exfat rw,nofail,x-systemd.automount,x-systemd.device-timeout=10s,uid=1000,gid=998,fmask=0137,dmask=0027,iocharset=utf8,nosuid,nodev,noexec 0 0
```

WST depends on the actual `.mount` and the UUID device. Systemd excludes
autofs entries when tracking real mounts. The application compares the
opened music directory's device with the UUID block device. The sync
utility verifies the opened mount's exFAT type and UUID device before
rsync. An autofs entry beneath the active exFAT mount is compatible with
both checks. [systemd 249 mount tracking](https://github.com/systemd/systemd/blob/v249/src/core/mount.c#L1556-L1562)

#### Apply the fstab refinement during F2b

Keep the disposable database override in place and WST disabled at boot.
Close applications using the SSD, finish sync and catalog maintenance,
and move shell working directories away from it. With the drive connected
and WST running, stop `mnt-extreme\x2dssd.mount` using systemctl. Confirm
WST stops gracefully and the exFAT mount is gone using
`findmnt --kernel --nocanonicalize --mountpoint /mnt/extreme-ssd -t exfat`.
If the stop fails or an exFAT entry remains, resolve the open users first.

Make a uniquely named backup and add only `x-systemd.automount` to the SSD
line in fstab. Record the backup path for rollback.

```bash
wst_fstab_backup=$(sudo mktemp /etc/fstab.wst-f2b.XXXXXX)
sudo cp -a -- /etc/fstab "$wst_fstab_backup"
printf 'fstab backup %s\n' "$wst_fstab_backup"
sudoedit /etc/fstab
sudo diff -u -- "$wst_fstab_backup" /etc/fstab
sudo findmnt --verify --verbose
```

After verifying the edit, reload and arm the trigger without starting WST.

```bash
sudo systemctl daemon-reload
sudo systemctl start 'mnt-extreme\x2dssd.automount'
systemctl show 'mnt-extreme\x2dssd.automount' -p ActiveState -p SubState -p TimeoutIdleUSec
systemctl show 'mnt-extreme\x2dssd.mount' -p ActiveState -p What -p Where -p Type
findmnt --kernel --nocanonicalize --mountpoint /mnt/extreme-ssd -o TARGET,SOURCE,FSTYPE
```

Before opening the directory, confirm the automount is waiting, the idle
timeout is disabled, and the mount table shows only autofs at that path.
If a background application already triggered exFAT, close it and repeat
the clean unmount check before testing first access.

#### Verify on-demand access, absence, and recovery

1. As the owner, run `ls -A -- /mnt/extreme-ssd` without sudo and open a
   known RAW file in the usual application. Verify the actual exFAT UUID
   and options with `findmnt -M /mnt/extreme-ssd -t exfat -o TARGET,SOURCE,UUID,FSTYPE,OPTIONS`.
   Verify owner and group, directory mode `0750`, and file mode `0640`.
2. Start WST with the disposable override. Verify HTTP and that its live
   environment points to the disposable database. Check that
   `sudo findmnt -N PID -T '/mnt/extreme-ssd/WST Music' -t exfat -o TARGET,OPTIONS`
   shows `ro` using the actual WST PID. Confirm 5,183 songs and zero
   Catalog Problems, and preview a song. If the NAS is available, run
   `~/sync-music ~/music-sync.json` in preview mode to verify the sync
   utility accepts the mounted SSD.
3. For safe disconnection, close applications using the SSD, finish
   synchronization and maintenance, and move shells away from the path.
   Stop `mnt-extreme\x2dssd.mount` and verify that WST shuts down gracefully
   and no exFAT mount remains. Leave the automount armed for later
   reconnection. Avoid accessing the directory between the clean unmount
   check and unplugging because access can remount a connected SSD. If the
   mount reappears or the stop fails, keep the drive connected and resolve
   the open users. Stop the automount itself only after confirming exFAT
   has been cleanly unmounted.
4. With the SSD disconnected and autofs waiting, request a WST start.
   Verify a mount dependency failure, no WST process, and no port 8000
   listener. If the NAS is available, check the normal sync preview
   refuses the unavailable destination before any rsync work. During an
   agreed reboot window, verify Steve boots without the SSD, with the
   automount waiting, no exFAT entry, and WST disabled.
5. After reconnecting, wait for the UUID device and open the path again as
   the owner without sudo. Confirm the UUID and exFAT mount, then start
   WST with the same disposable database. Verify the catalog, preview,
   and read-only service mount again. Confirm the production database and
   sidecars remain absent and WST is still disabled at boot.

For rollback, close SSD users and cleanly stop the exFAT mount. Check that
exFAT is gone before stopping the automount. Remove the added option with
`sudoedit /etc/fstab` using the backup as a reference. Verify fstab, reload
systemd and explicitly start the original mount. Verify its UUID before
starting WST with the disposable override.

### Safely Remove Extreme SSD launcher

The optional MATE launcher uses Zenity for confirmation and authenticated
Polkit elevation through `pkexec`. It runs separately from WST and uses
Ubuntu's system Python. The helper offers two fixed operations for Steve's
SSD. It needs no sudoers entry or custom Polkit authorization rule.
[Ubuntu 22.04 pkexec documentation](https://manpages.ubuntu.com/manpages/jammy/man1/pkexec.1.html)

Install both files as the owner from the reviewed checkout. Check that
`zenity` and `pkexec` are available. The executable and its parent directory
must be controlled by root. Launch it as the logged-in MATE user so the
normal desktop authentication prompt is available.

```bash
command -v zenity pkexec
sudo install -d -o root -g root -m 0755 /usr/local/libexec /usr/local/share/applications
sudo install -o root -g root -m 0755 tools/remove_extreme_ssd.py \
    /usr/local/libexec/wst-remove-extreme-ssd
sudo install -o root -g root -m 0644 deploy/wst-remove-extreme-ssd.desktop \
    /usr/local/share/applications/wst-remove-extreme-ssd.desktop
stat -c '%a %U:%G %n' /usr/local/libexec /usr/local/libexec/wst-remove-extreme-ssd \
    /usr/local/share/applications/wst-remove-extreme-ssd.desktop
```

Open **Safely Remove Extreme SSD** from the MATE applications menu, or add
a **Custom Application Launcher** to the panel with the same name and
command `/usr/local/libexec/wst-remove-extreme-ssd`. Close photo apps,
file managers and shells using the SSD, and finish any synchronization
or maintenance. Confirm that WST can stop, then authenticate. Wait for
the launcher to say the drive can be disconnected.

The helper stops running WST using systemd. It then temporarily masks the
real mount unit in `/run` to block new mount requests while leaving the
autofs machinery intact. It performs an ordinary exFAT unmount and
checks the kernel mount table. Stopping the automount unit itself on
systemd 249 can detach a stacked filesystem, so the launcher keeps that
unit separate from the clean data-volume unmount.
[Ubuntu systemctl mask behavior](https://manpages.ubuntu.com/manpages/jammy/man1/systemctl.1.html) ·
[systemd 249 autofs teardown code](https://github.com/systemd/systemd/blob/v249/src/core/automount.c#L78-L94)

Disconnect the SSD after the success dialog, then choose **Rearm
automount** and authenticate again. The helper checks that both the
original physical USB device and the UUID link are absent. Rearming
allows ordinary access after the next connection. Start WST separately
if needed.

Cancelling the first confirmation or authentication leaves the existing
state alone. Choosing **Leave suspended** after preparation keeps the
runtime mask in place. Reopen the launcher after unplugging to rearm.
If an error occurs after masking, the launcher reports the resulting
states. A busy drive stays mounted and must stay connected. Close the
reported users and retry from the launcher. If the volume has already
been cleanly unmounted but the second authentication was cancelled,
disconnect it and reopen the launcher to rearm. Any runtime mask and
pending marker clear on reboot. Keep the SSD connected during a failed
or interrupted removal until a clean unmount has been verified.

#### Owner acceptance with the disposable database

1. Verify the installed executable and parent directory are root-owned
   and that the executable is not writable by the owner. Open the
   launcher and cancel the first confirmation. Confirm WST and the
   two mount layers are still active.
2. With WST idle on the disposable database, hold a shell's working
   directory on the SSD in a second terminal. Start the launcher and
   authenticate. Verify the busy error, exFAT still mounted, WST stopped,
   and automatic mounting suspended. Keep the drive connected. Move
   the second terminal away from the SSD and retry from the launcher.
3. Verify the launcher reports safe disconnection only after exFAT has
   disappeared and the real mount unit is masked. Try **Rearm automount**
   with the drive still connected. Authenticate and confirm rearming is
   refused. Reopen the launcher while still connected if needed to bring
   back the safe-disconnection prompt.
4. Unplug only after the clean unmount and success confirmation.
   Choose **Rearm automount** and authenticate. Confirm the automount
   is active and waiting, then reconnect the drive and open the path
   in Caja without sudo. Confirm UUID `14FC-C1C5` is mounted as exFAT.
   Start WST separately, verify the same disposable catalog, and leave
   the service disabled at boot.

Inspect mount and WST state without triggering a new directory lookup:

```bash
findmnt --kernel --nocanonicalize --mountpoint /mnt/extreme-ssd \
    -o TARGET,SOURCE,FSTYPE
systemctl show 'mnt-extreme\x2dssd.mount' -p LoadState -p ActiveState
systemctl show 'mnt-extreme\x2dssd.automount' -p ActiveState -p SubState
systemctl show wst.service -p ActiveState -p MainPID -p UnitFileState
```

### Update or roll back the application

For [RC2](release-notes-v1.0.0-rc.2.md), verify the source revision,
bundle and inner checksums. The verified RC1 runtime and wheelhouse can be
reused after matching the locked export. Keep the installed Python runtime
and build a fresh venv. Preserve the prior environment. On wxclock check
game discovery and maintenance for idle state, preserve the existing units
and configuration and follow the [deployment capture procedure](wxclock-recovery.md#deployment-acceptance).
Keep Steve stopped and disabled after manual verification.

Prepare the new release bundle first. Schedule downtime and stop WST. Keep
a verified SQLite backup of the stopped database before first start with
the new version, because a recognized schema upgrade can run during startup.
Use SQLite's backup facility and store the copy in a separate root-owned
backup directory. Keep the installed unit and configuration available for
rollback. Keep `/var/lib/wst`, `/etc/wst/wst.conf`, and the SSD in place.
Inspect the stopped database revision before cutover. Steve's post-release
G2 installation and the RC share `0001_wst_production_baseline`. The
published v0.3.0 database at `0012_scoring_snapshots` requires its matching
application. See the [RC compatibility notes](release-notes-v1.0.0-rc.1.md#installation-and-compatibility).

```bash
sudo systemctl stop wst.service
sudo install -d -o root -g root -m 0700 /var/backups/wst
wst_backup=$(sudo mktemp -d /var/backups/wst/pre-update.XXXXXX)
sudo /opt/wst/venv/bin/python -I - "$wst_backup/wst.sqlite3" <<'PY'
import sqlite3
import sys
from contextlib import closing

with closing(sqlite3.connect("file:/var/lib/wst/wst.sqlite3?mode=ro", uri=True)) as source:
    with closing(sqlite3.connect(sys.argv[1])) as backup:
        source.backup(backup)
        if backup.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
            raise SystemExit("WST database backup failed integrity checking")
PY
```

Move `/opt/wst/venv` to a free sibling path with `sudo mv -T` and record
that path for rollback. On Steve, `/opt/wst/venv.previous` already holds
an older environment from G2. Choose a different free path and keep both
environments and their base runtimes available.
Install the new bundle into a fresh venv at `/opt/wst/venv` using the
package commands above. Install a changed runtime alongside the old one
under `/opt/wst/python`. Apply reviewed unit changes with
`sudo install -m 0644 ... /etc/systemd/system/wst.service` and
`sudo systemctl daemon-reload`. Start once ready, then check HTTP, service
status and the journal. Never run the moved venv directly. Its entry point
paths refer to the final installation path.

If installation or startup fails, stop the service and move the failed venv
aside. Move the retained venv back to `/opt/wst/venv`. Restore any prior
unit or environment file needed by that release. If the new version already
upgraded the schema, use the pre-update database backup with the prior
version. Preserve the newer database and any SQLite companions together
while the service is stopped, and restore the backed-up file as
`wst:wst`, mode `0600`, at the production path. Reload systemd if the unit
changed, then start and verify the restored installation.

### F2b physical acceptance with a disposable database

Start with the installed service stopped and disabled. Keep the accepted F1
mount and verify the SSD identity. Check permissions without writing a test
file on the SSD. On an existing readable MP3, confirm a small actual read
using `sudo -u wst -g wst-music -- head -c 32 -- "$wst_sample" >/dev/null`
with `wst_sample` set to the absolute MP3 path.

```bash
sudo -u wst -g wst-music -- test -r '/mnt/extreme-ssd/WST Music'
sudo -u wst -g wst-music -- test -x '/mnt/extreme-ssd/WST Music'
sudo -u wst -g wst-music -- test ! -w '/mnt/extreme-ssd/WST Music'
sudo -u wst -- test -w /var/lib/wst
sudo -u wst -- test ! -w /opt/wst/venv
sudo test ! -e /var/lib/wst/wst.sqlite3
sudo test ! -L /var/lib/wst/wst.sqlite3
```

Add a temporary drop-in for the actual unit. Use a persistent drop-in
during this test so it survives the optional reboot. A second environment
file overrides the configured database path. The unique scratch
directory tests the real SQLite write permissions and confinement.

```bash
wst_accept=$(sudo -u wst -- mktemp -d /var/lib/wst/f2b.XXXXXX)
printf '%s\n' "$wst_accept"  # Record the exact directory for cleanup after reboot.
sudo install -d -o root -g root -m 0755 /etc/systemd/system/wst.service.d
printf 'WST_DATABASE_PATH=%s/catalog.sqlite3\n' "$wst_accept" |
    sudo tee /etc/wst/f2b.conf >/dev/null
printf '[Service]\nEnvironmentFile=/etc/wst/f2b.conf\n' |
    sudo tee /etc/systemd/system/wst.service.d/90-f2b.conf >/dev/null
sudo chmod 0600 /etc/wst/f2b.conf
sudo systemctl daemon-reload
sudo systemctl cat wst.service
```

1. Start the unit with the scratch database still missing. Confirm the
   journal reports the expected path and recommends `wst-init-db` on each of
   the three startup attempts. Wait for the journal entry
   `Start request repeated too quickly` to confirm the retry limit. On Steve,
   systemd 249 reported `Result=exit-code` with that entry, `MainPID=0`,
   `NRestarts=3`, and `ActiveState=failed`. Use the attempt count and journal
   entry to verify the limit regardless of the `Result` value. Confirm the
   unit is disabled, that port 8000 has no listener, and that both database
   paths and their SQLite sidecars remain absent. The architect accepted
   this evidence for F2b checkpoint 5.

   Stop the unit before changing the scratch fixture. To test refusal of an
   uninitialized database, create a zero-byte scratch database with
   `sudo -u wst -- touch "$wst_accept/catalog.sqlite3"`.
   Confirm refusal and unchanged contents, then stop the unit and move the
   file to `"$wst_accept/incompatible.sqlite3"`.
2. Run `sudo -u wst -- /opt/wst/venv/bin/wst-init-db "$wst_accept/catalog.sqlite3"`.
   If `systemctl is-failed --quiet wst.service` succeeds, reset the failure
   state before starting. A unit that has never started or was stopped and
   unloaded may have no state to reset. Confirm `/openapi.json`
   reports the installed release, `systemctl status` shows one WST process,
   and `ps -o pid,user,group,args -p "$(systemctl show -p MainPID --value wst.service)"`
   shows user and group `wst`. Inspect that process's `Groups:` line in
   `/proc/PID/status` for GID 998 and absence of the owner's personal group.
   Confirm the live database path before starting maintenance with
   `sudo cat /proc/PID/environ | tr '\0' '\n' | grep '^WST_DATABASE_PATH='`.
   Run `sudo findmnt -N PID -T '/mnt/extreme-ssd/WST Music' -o TARGET,OPTIONS`
   with the actual PID to verify the service sees a read-only mount.
3. From a second device on the LAN, open `http://steve.local:8000/`. Verify
   the invitation URL or scanned QR code, Administration and Audio Test.
   Rebuild and reconcile only the disposable catalog. Confirm scanned
   recordings and audible preview, then restart and confirm those changes
   persist. While the disposable service is idle, record its PID and run
   `sudo systemctl kill --kill-who=main --signal=SIGKILL wst.service`.
   Confirm systemd starts a new PID after the restart delay and the same
   disposable catalog remains available. Record the actual browser and
   version. Verify runtime
   independence with the NAS unavailable and no WAN connectivity if those
   conditions can be arranged without disrupting other host users. Keep
   LAN access for the browser. Run the service with the checkout out of use.
4. When the owner confirms no other process is using the SSD, stop
   `mnt-extreme\x2dssd.mount` via systemd while WST is running. Verify WST
   stops as part of the mount stop and the journal records graceful
   shutdown. Safely disconnect the unmounted SSD. A service start with
   the SSD absent must fail without bringing up HTTP. Follow the on-demand
   SSD verification above to check the boot path with WST disabled.
   Confirm the host boots and WST stays down. Reattach the SSD
   and follow the recovery commands above. Verify the scratch catalog
   persists. Use the automated fault-injection cases for loss during
   Discovery and before Database Update. Avoid pulling an active writable volume.
5. After physical acceptance, verify the two acceptance files point to
   the recorded scratch database, then stop WST gracefully. Confirm no
   WST process or port 8000 listener remains and the unit is disabled.
   Remove only `/etc/wst/f2b.conf` and
   `/etc/systemd/system/wst.service.d/90-f2b.conf`. In the recorded scratch
   directory, remove only the known disposable database files and their
   SQLite sidecars by name. Use `rmdir` for the empty directory. If any
   unexpected entry is present, stop and inspect it before removing files.
   Run `sudo systemctl daemon-reload` and verify the permanent unit and
   environment file, the inactive and disabled service, and the absence
   of the production database and its SQLite sidecars. Leave the Python
   installation, WST account, SSD automount, and safe-removal launcher in
   place.
