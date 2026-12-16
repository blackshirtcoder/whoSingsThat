# Who Sings That?

Who Sings That? (WST) is a music-identification party game for a trusted local
network. The server manages gameplay, music playback coordination, playlists,
scoring, and completed-game history. Players join in their browsers.

The release prepared here is **v0.3.0**. See the [release notes](docs/release-notes-v0.3.0.md)
for changes and upgrade instructions, and [PROJECT.md](PROJECT.md) for the
architecture and acceptance records. The [proposed v1.0.0 roadmap](PROJECT.md#68-proposed-v100-roadmap)
is open for architect and owner review.

## Run locally

Use Python 3.14 or newer and install the locked dependencies with
`uv sync --locked`. Run the server with explicit paths to your SQLite database
and MP3 library.

```bash
WST_DATABASE_PATH=/path/to/wst.sqlite3 \
WST_MUSIC_ROOT=/path/to/music \
uv run --locked python -m who_sings_that.web
```

Open `http://127.0.0.1:8000/` for gameplay or `http://127.0.0.1:8000/admin`
for administration. Startup applies SQLite migrations. Back up an existing
database before upgrading. The server defaults to loopback. For play on
other devices, set `WST_HOST` to a reachable LAN interface and optionally
set `WST_PUBLIC_URL` to the LAN URL for the invite QR code. Administration
has no authentication. Run a single server process on a trusted LAN.

The installed package is named `whosingsthat`. Its version also appears in
the `info.version` field of `/openapi.json`.
