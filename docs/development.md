# Development and verification

Use a disposable checkout for clean installation and acceptance verification.
Use the [local setup instructions](../README.md#run-locally) to run the game.
Run the commands below from the checkout root on a POSIX system.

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

The installed distribution is `whosingsthat`. At the D4 baseline it reports
`0.3.0`, which should match `pyproject.toml` and the `info.version` field at
`/openapi.json` on the running server. A retained editable environment can
report older metadata until synchronized.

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

The Node command reports individual test cases. The accepted D4 starting
baseline was 1,263 Python tests and 145 JavaScript cases across 18 files.
Python HTTP and WebSocket tests explicitly initialize disposable databases
and can require ephemeral loopback sockets.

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

### Installed permanent mount on Steve

The SSD is mounted at `/mnt/extreme-ssd` with the kernel exFAT driver.
The installed fstab entry uses the `wst-music` system group (GID 998):

```fstab
UUID=14FC-C1C5 /mnt/extreme-ssd exfat rw,nofail,x-systemd.device-timeout=10s,uid=1000,gid=998,fmask=0137,dmask=0027,iocharset=utf8,nosuid,nodev,noexec 0 0
```

The mount gives `chubbard` (UID 1000)
read/write access, `wst-music` read access and directory traversal, and
other unprivileged accounts no access (files 0640, directories 0750).
exFAT applies this ownership and these masks across the whole filesystem.
`/mnt/extreme-ssd/WST Music` is the dedicated synchronization directory.
Group members can also read unrelated SSD contents. The future `wst`
service account will join `wst-music` during F2 and stay outside
`chubbard`'s personal group. Keep the production database on internal storage.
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

The [unit](../deploy/wst.service) runs the installed wheel as one Uvicorn
process. The [environment template](../deploy/wst.conf) binds IPv4 port 8000
on all interfaces and sets the LAN invite URL to
`http://steve.local:8000/`. Keep that URL for production. WST assumes a
trusted LAN. Leave router and firewall configuration as installed.

### Build a release bundle

Use a clean build checkout of the revision being deployed and uv. Stage on
Steve or a compatible Linux x86-64 glibc machine. The example pins the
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

After Assignment G provides the initialized production database, start the
service with the SSD attached. Confirm HTTP is ready, then enable it for
subsequent boots. Use the unit as the only server for the production database.

```bash
sudo systemctl start wst.service
curl --fail --retry 10 --retry-connrefused -o /dev/null http://steve.local:8000/openapi.json
sudo systemctl enable wst.service

sudo systemctl status wst.service
sudo journalctl -u wst.service -b -n 100
sudo journalctl -fu wst.service
sudo systemctl stop wst.service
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

For planned removal, stop WST, let any owner synchronization finish, and
unmount the SSD before disconnecting it. If the SSD was absent at boot, WST
may show a dependency failure or be inactive. The existing `nofail` entry
allows the host to boot even if WST's 10-second device wait times out. When
the SSD is attached again, run the following.
A replug alone does not start WST.

```bash
sudo systemctl start 'mnt-extreme\x2dssd.mount'
findmnt --mountpoint /mnt/extreme-ssd -o TARGET,SOURCE,UUID,FSTYPE,OPTIONS
sudo systemctl reset-failed wst.service
sudo systemctl start wst.service
sudo systemctl status wst.service
```

### Update or roll back the application

Prepare the new release bundle first. Schedule downtime and stop WST. Keep
a verified SQLite backup of the stopped database before first start with
the new version, because a recognized schema upgrade can run during startup.
Use SQLite's backup facility and store the copy in a separate root-owned
backup directory. Keep the installed unit and configuration available for
rollback. Keep `/var/lib/wst`, `/etc/wst/wst.conf`, and the SSD in place.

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

Move `/opt/wst/venv` to a free sibling path such as
`/opt/wst/venv.previous` with `sudo mv -T`. Keep its base runtime in place.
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
   journal reports the expected path and startup refusal, the HTTP server
   never comes up, and the scratch database and its sidecars remain absent.
   Stop the unit to clear pending retries. Repeat with a zero-byte scratch
   database created by `sudo -u wst -- touch "$wst_accept/catalog.sqlite3"`.
   Confirm refusal and unchanged contents, then stop the unit and move the
   file to `"$wst_accept/incompatible.sqlite3"`.
2. Run `sudo -u wst -- /opt/wst/venv/bin/wst-init-db "$wst_accept/catalog.sqlite3"`.
   Reset the service failure state and start it. Confirm `/openapi.json`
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
   the SSD absent must fail without bringing up HTTP. During an approved
   reboot window, enable the service temporarily and reboot with the SSD
   absent to verify the boot path using the persistent disposable override.
   Confirm the host boots and WST stays down. Reattach the SSD
   and follow the recovery commands above. Verify the scratch catalog
   persists. Use the automated fault-injection cases for loss during
   Discovery and before Database Update. Avoid pulling an active writable volume.
5. Stop and disable `wst.service`. Remove only the two acceptance files
   `/etc/wst/f2b.conf` and
   `/etc/systemd/system/wst.service.d/90-f2b.conf`, then run
   `sudo systemctl daemon-reload` and
   `sudo systemctl reset-failed wst.service`. After verifying the recorded
   scratch path and its contents, remove its disposable databases and
   directory. Confirm `/var/lib/wst/wst.sqlite3` is still absent. Leave the
   service stopped and disabled for Assignment G.
