# Who Sings That?

Who Sings That? (WST) is a music-identification party game for a trusted local
network. The server manages gameplay, music playback coordination, playlists,
scoring, and completed-game history. Players join in their browsers.

[**v1.0.0**](docs/release-notes-v1.0.0.md) packages the game and administration
features accepted through [DBX-16](docs/wst-dbx16.md). Wxclock is the sole
operational host. See the [deployment and verification record](docs/wst-rel01.md).
Use [wxclock over Tailscale](http://100.126.165.88:8000/) when traveling.
[DBX-05](docs/wst-dbx05.md) covers Steve’s retirement, isolated development
and the standalone MusicBrainz lookup on wxclock.

Use the [recovery guide](docs/wxclock-recovery.md) for deployment backups
and rollback. Find the approved
roadmap and acceptance records in [PROJECT.md](PROJECT.md).
The [music player specification](docs/music-player.md) describes the plans
for v1.1.0 and v1.2.0.
The published [v0.3.0 release notes](docs/release-notes-v0.3.0.md) remain
available for that release.

[Access notifications](docs/notify.md) are enabled on wxclock.

The release includes the accepted [Administration enhancements](docs/wst-dbx10.md)
and [gameplay enhancements](docs/wst-dbx11.md). Administration → Playback
and Scoring can set a fixed, nonpositive Neither award for new games.
During playback, **I Give Up!** forfeits one player’s buzz for the song
without changing their score. When everyone eligible and connected gives up,
the Songmaster can reveal immediately.

## Run locally

The [DBX-14 update](docs/wst-dbx14.md) adds the playlist name
beside the song counter, a year or `(----)` on reveal and three sortable
metadata columns in View Resolved Songs. Use a scratch database for review.
This development checkout upgrades earlier supported schemas to
`0005_player`. The [MP-04 foundation](docs/wst-mp04.md) moves administration
to a private HTTPS backend. Local TCP startup serves gameplay. Use only
disposable fixtures and the [development suites](docs/development.md)
for local administration checks. The old /admin bookmark redirects to
wxclock, which still runs the separate prototype and v1.0.0 game.

From the checkout root, install the locked dependencies with Python 3.14 or
newer and uv. Create a writable parent directory for the SQLite database and
supply absolute database and MP3 library paths. Replace the music path below
with your own. Stop the server and back up an existing database before an
upgrade.

```bash
uv sync --locked
wst_local_data="$HOME/.local/share/wst-local"
mkdir -p "$wst_local_data"
uv run --locked wst-init-db "$wst_local_data/wst.sqlite3"
WST_DATABASE_PATH="$wst_local_data/wst.sqlite3" \
WST_MUSIC_ROOT=/absolute/path/to/music \
uv run --locked python -m who_sings_that.web
```

Run `wst-init-db DATABASE_PATH` once per new database. The path is required.
Its parent must already exist and grant write and search permissions. The
initializer verifies the database, reports its path and Alembic revision, and
exits. It needs no music root. A new database contains factory playback and
scoring settings, initial remembered playback settings, and a catalog maintenance
record with no previous run. Songs, playlists, participants, and completed game
history are empty.

Any existing destination, including a dangling symlink, is refused. If
initialization fails before publication, correct the reported cause and retry
the same path. If the path is occupied, choose another path. An interrupted
process can leave a scratch file in the parent directory.

Normal server startup requires an existing WST database and can upgrade
recognized production revisions. Startup leaves missing and unsupported
databases untouched and directs you to the initializer. The pre-consolidation
databases from the developmental migration chain, including the published
v0.3.0 schema at `0012_scoring_snapshots`, are incompatible with this
checkout. Keep those databases and backups for use with their matching
release. See the
[initializer and recovery guide](docs/development.md#database-initialization).

The following workflow describes the released v1.0.0 installation.

1. Open its administration page. In **Catalog Songs**, choose
   **Reconcile Catalog** to scan the configured music root and add healthy songs.
   In this checkout, the same operation then [fills missing recording
   metadata](docs/wst-dbx16.md) across all four collections with the local provider and online fallback.
   To [edit recording metadata](docs/wst-dbx07.md), click a Year, Language or
   Country cell or press F2 on a row. Use [Set Metadata…](docs/wst-dbx10.md)
   to update selected rows or all filtered matches across collections.
   Use File columns for path and size.
   **Rebuild Catalog** is a
   destructive alternative that replaces catalog records and problems and
   deletes saved playlists. It leaves the physical music files intact.
2. In **Playlists**, create and save a playlist containing at least one
   playable song, or use **Import Playlists** to import a portable playlist and
   resolve any issues against the populated catalog. In **Source → Songs**,
   [filter by release year or range, sung language and artist country](docs/wst-dbx08.md).
   **Clear Filters** resets all Source song filters.
3. Open `http://127.0.0.1:8000/`, choose **Connect to Game**, enter a name,
   and choose **Create Game**. Other players can connect and choose **Join Game**
   from their browsers. As Songmaster, select the playlist in **Controls**,
   return to the lobby, and choose **Start Game**. On a player device, enable
   **Play Music on This Device** in **Controls** and confirm the speaker check
   before the Songmaster chooses **Play Song**.

The server defaults to loopback. For other devices, set `WST_HOST` to a
reachable LAN interface. Players open the server's LAN URL. Set
`WST_PUBLIC_URL` to that URL to enable the invitation QR code. Administration
in v1.0.0 has no authentication. Run one server process on a trusted LAN.

See the [development and verification guide](docs/development.md) for verified
tool versions, installed-version checks, package contents, and test commands.


## December 24 UTC backup revision

Capture at 09:45 UTC, replicate at 09:50 UTC and every four hours. See docs/wxclock-recovery.md. Earlier schedules describe prior deployments.
