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

## Python and JavaScript

```bash
uv run --locked pytest
node --test --experimental-test-isolation=none tests/js/*.test.mjs
uv run --locked ruff check .
git diff --check
```

The Node command reports individual test cases. The accepted D4 starting
baseline was 1,263 Python tests and 145 JavaScript cases across 18 files.
Python HTTP and WebSocket tests use disposable databases and can require
ephemeral loopback sockets.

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
select their own scratch database and music root and launch a server on
loopback. Keep fixtures and screenshots in the disposable output directory.
A browser assertion that audio played does not verify that a physical speaker
was audible.
