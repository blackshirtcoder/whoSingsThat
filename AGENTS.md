# Working on Who Sings That?

- Start with the current status in [PROJECT.md](PROJECT.md). Older milestone sections document what was tested at that time. Keep field acceptance distinct from repository verification.
- Follow [development.md](docs/development.md) for the locked Python environment, browser tests and Steve's SSD. Run targeted tests from the repository root with `.venv/bin/python -m pytest` and lint with `.venv/bin/ruff check`.
- Use disposable music and explicitly initialized scratch databases in tests. Preserve existing SQLite files, sidecars, backups and local media. Keep catalog maintenance separate from filesystem sync.
- Wxclock is the sole operational host. Steve is development only. Keep its retired database and legacy `deploy/wst.service` off wxclock. See [DBX-05](docs/wst-dbx05.md) for recovery and the separate read-only metadata provider.
- Check the [music procedure](docs/wxclock-music.md), [wxclock base units](docs/wxclock-m03.md) and [recovery instructions](docs/wxclock-recovery.md) for operational changes. Review `tools/wxclock_backup.py` deployment membership and compatibility when changing installed files.
