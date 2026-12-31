"""Owner-run on Steve. Never pass credentials as arguments or print their contents."""

import getpass
import json
import os
import shlex
import stat
import subprocess
import sys
from pathlib import Path

CALLBACK = "https://wxclock-ts.tail0ef8e2.ts.net/auth/callback"

# Only the SSH standard input carries private data. Install atomically on wxclock.
INSTALL = """
import os, sys, tempfile
os.umask(0o077)
directory = '/etc/mp-auth'
os.makedirs(directory, mode=0o700, exist_ok=True)
if os.path.islink(directory) or os.stat(directory).st_uid != 0:
    sys.exit(1)
os.chmod(directory, 0o700)
with tempfile.NamedTemporaryFile(dir=directory, delete=False) as f:
    f.write(sys.stdin.buffer.read())
os.replace(f.name, directory + '/google.json')
"""


def main():
    if not sys.stdin.isatty():
        sys.exit("Run interactively on Steve.")
    path = Path(
        getpass.getpass("Google web client JSON path (hidden, ~ allowed): ").strip()
    ).expanduser()
    if path.is_symlink() or not path.is_file() or path.stat().st_uid != os.getuid():
        sys.exit("Choose your own regular file.")
    if Path(__file__).resolve().parents[3] in path.resolve().parents:
        sys.exit("Move the JSON outside this repository.")
    path.chmod(stat.S_IRUSR | stat.S_IWUSR)
    client = json.loads(path.read_bytes())["web"]
    if client.get("redirect_uris") != [CALLBACK] or client.get("javascript_origins"):
        sys.exit("Expected only the approved callback and no JavaScript origins.")
    config = {name: client[name] for name in ("client_id", "client_secret")}
    if not all(isinstance(value, str) and value for value in config.values()):
        sys.exit("Incomplete client credentials.")
    for name in ("Charlie", "Val"):
        email = (
            getpass.getpass(f"{name}'s exact Google email (hidden): ").strip().lower()
        )
        if (
            email.count("@") != 1
            or email != getpass.getpass("Repeat email: ").strip().lower()
        ):
            sys.exit("Email missing or confirmation differs.")
        config[name] = email
    if config["Charlie"] == config["Val"]:
        sys.exit("Two distinct accounts are required.")
    subprocess.run(
        [
            "ssh",
            "-T",
            "-o",
            "BatchMode=yes",
            "-o",
            "StrictHostKeyChecking=yes",
            "wxclock",
            "sudo -n /usr/bin/python3 -I -c " + shlex.quote(INSTALL),
        ],
        input=json.dumps(config).encode(),
        check=True,
    )
    print("Installed the protected configuration on wxclock. No services restarted.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError, subprocess.CalledProcessError):
        sys.exit(
            "Installation failed. Check the file format, path and SSH permissions."
        )
