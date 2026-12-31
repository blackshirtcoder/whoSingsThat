"""Private MP-02B store. Operator commands never accept or return session tokens."""

import hashlib
import sqlite3
from contextlib import closing
from pathlib import Path
from secrets import token_urlsafe
from uuid import uuid4

IDLE = 30 * 86400
LIFETIME = 90 * 86400
DATABASE = Path("/var/lib/mp-auth/listeners.sqlite3")
NAMES = ("Charlie", "Val")


def digest(value):
    return hashlib.sha256(value.encode()).digest()


def initialize(path):
    with closing(sqlite3.connect(path)) as db, db:
        db.executescript("""
            CREATE TABLE IF NOT EXISTS listeners (
                id TEXT PRIMARY KEY, name TEXT UNIQUE NOT NULL,
                enabled INTEGER NOT NULL DEFAULT 1,
                issuer TEXT, subject TEXT, UNIQUE(issuer,subject)
            );
            CREATE TABLE IF NOT EXISTS sessions (
                digest BLOB PRIMARY KEY, device TEXT UNIQUE NOT NULL,
                listener TEXT NOT NULL REFERENCES listeners(id),
                created INTEGER NOT NULL, seen INTEGER NOT NULL
            );
        """)
        for name in NAMES:
            db.execute(
                "INSERT OR IGNORE INTO listeners(id,name) VALUES (?,?)",
                (str(uuid4()), name),
            )


def connect(path):
    db = sqlite3.connect(path.as_uri() + "?mode=rw", uri=True)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    return db


def enroll(db, claims, config, now):
    issuer, subject = claims["iss"], claims["sub"]
    if not isinstance(subject, str) or not subject:
        return None
    with db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute(
            "SELECT id,enabled FROM listeners WHERE issuer=? AND subject=?",
            (issuer, subject),
        ).fetchone()
        if row is None:
            # Only an authoritative, verified address may claim a vacant slot.
            email = claims.get("email", "").lower()
            if claims.get("email_verified") is not True or not (
                email.endswith("@gmail.com") or claims.get("hd")
            ):
                return None
            name = next((n for n in NAMES if config[n] == email), None)
            row = db.execute(
                """UPDATE listeners SET issuer=?,subject=?
                WHERE name=? AND issuer IS NULL AND enabled=1 RETURNING id,enabled""",
                (issuer, subject, name),
            ).fetchone()
        if not row or not row["enabled"]:
            return None
        token = token_urlsafe(32)
        db.execute(
            "DELETE FROM sessions WHERE seen<=? OR created<=?",
            (now - IDLE, now - LIFETIME),
        )
        db.execute(
            "INSERT INTO sessions VALUES (?,?,?,?,?)",
            (digest(token), token_urlsafe(9), row["id"], now, now),
        )
        return token


def current(db, token, now):
    if not token:
        return None
    with db:
        row = db.execute(
            """SELECT l.name,l.id,s.device,s.created FROM sessions s
            JOIN listeners l ON l.id=s.listener WHERE l.enabled=1 AND s.digest=?
            AND s.seen>? AND s.created>?""",
            (digest(token), now - IDLE, now - LIFETIME),
        ).fetchone()
        if row:
            db.execute(
                "UPDATE sessions SET seen=? WHERE digest=?", (now, digest(token))
            )
        return row


def operate(db, action, value):
    with db:
        if action == "revoke":
            return db.execute("DELETE FROM sessions WHERE device=?", (value,)).rowcount
        if action in ("enable", "disable"):
            count = db.execute(
                "UPDATE listeners SET enabled=? WHERE name=?",
                (action == "enable", value),
            ).rowcount
            if action == "disable":
                db.execute(
                    "DELETE FROM sessions WHERE listener IN (SELECT id FROM listeners WHERE name=?)",
                    (value,),
                )
            return count
        raise ValueError("Unknown operation")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["list", "revoke", "disable", "enable"])
    parser.add_argument("value", nargs="?")
    args = parser.parse_args()
    with closing(connect(DATABASE)) as db:
        if args.action == "list":
            for (
                row
            ) in db.execute("""SELECT name,enabled,device,datetime(seen,'unixepoch')
                    FROM listeners LEFT JOIN sessions ON listener=id ORDER BY name,seen"""):
                print(*row)
        elif not args.value or not operate(db, args.action, args.value):
            parser.error("Expected a known listener name or device label")
