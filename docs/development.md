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
unset WST_DATABASE_PATH WST_MUSIC_ROOT WST_HOST WST_PORT WST_PUBLIC_URL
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
