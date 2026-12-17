# Who Sings That?

Who Sings That? (WST) is a music-identification party game for a trusted local
network. The server manages gameplay, music playback coordination, playlists,
scoring, and completed-game history. Players join in their browsers.

The published release is **v0.3.0**. This checkout contains post-release work
for the [approved v1.0.0 roadmap](PROJECT.md#68-approved-v100-development-roadmap).
See the [v0.3.0 release notes](docs/release-notes-v0.3.0.md) for release changes
and upgrade instructions, and [PROJECT.md](PROJECT.md) for architecture and
acceptance records.

## Run locally

From the checkout root, install the locked dependencies with Python 3.14 or
newer and uv. Create a writable parent directory for the SQLite database and
supply absolute database and MP3 library paths. Replace the music path below
with your own. Stop the server and back up an existing database before an
upgrade.

```bash
uv sync --locked
wst_local_data="$HOME/.local/share/wst-local"
mkdir -p "$wst_local_data"
WST_DATABASE_PATH="$wst_local_data/wst.sqlite3" \
WST_MUSIC_ROOT=/absolute/path/to/music \
uv run --locked python -m who_sings_that.web
```

Startup creates or upgrades the configured SQLite database to the current
developmental Alembic head. It does not scan the music library.

1. Open `http://127.0.0.1:8000/admin`. In **Catalog Songs**, choose
   **Reconcile Catalog** to scan the configured music root and add healthy songs. **Rebuild Catalog** is a
   destructive alternative that replaces catalog records and problems and
   deletes saved playlists. It leaves the physical music files intact.
2. In **Playlists**, create and save a playlist containing at least one
   playable song, or use **Import Playlists** to import a portable playlist and
   resolve any issues against the populated catalog.
3. Open `http://127.0.0.1:8000/`, choose **Connect to Game**, enter a name,
   and choose **Create Game**. Other players can connect and choose **Join Game**
   from their browsers. As Songmaster, select the playlist in **Controls**,
   return to the lobby, and choose **Start Game**. On a player device, enable
   **Play Music on This Device** in **Controls** and confirm the speaker check
   before the Songmaster chooses **Play Song**.

The server defaults to loopback. For other devices, set `WST_HOST` to a
reachable LAN interface. Players open the server's LAN URL. Set
`WST_PUBLIC_URL` to that URL to enable the invitation QR code. Administration
has no authentication. Run one server process on a trusted LAN.

See the [development and verification guide](docs/development.md) for verified
tool versions, installed-version checks, package contents, and test commands.
