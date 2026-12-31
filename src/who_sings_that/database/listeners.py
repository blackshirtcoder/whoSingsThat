"""Household authorization, operator recovery and opaque application sessions."""

import argparse
import hashlib
from getpass import getpass
from secrets import token_urlsafe
from uuid import uuid4

from email_validator import EmailNotValidError, validate_email
from sqlalchemy.exc import IntegrityError

from .migration import open_database

ISSUER = "https://accounts.google.com"
IDLE = 30 * 86400
LIFETIME = 90 * 86400


def address(value):
    try:
        email = validate_email(value.strip(), check_deliverability=False).ascii_email
    except EmailNotValidError:
        email = None
    if not email:
        raise ValueError("Enter a valid Google email address.")
    return email.lower()


def add(db, name, email, *, administrator=False):
    key = str(uuid4())
    db.exec_driver_sql(
        "INSERT INTO listeners(id,name,email,administrator) VALUES (?,?,?,?)",
        (key, name.strip(), address(email), administrator),
    )
    return key


def revoke(db, key):
    db.exec_driver_sql("DELETE FROM listener_sessions WHERE listener=?", (key,))


def recover(db, key, email):
    if not db.exec_driver_sql(
        """UPDATE listeners SET email=?,issuer=NULL,subject=NULL,enabled=1
           WHERE id=? AND administrator=1""",
        (address(email), key),
    ).rowcount:
        raise ValueError("Unknown administrator ID.")
    revoke(db, key)


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def enroll(engine, claims, now):
    issuer, subject = claims["iss"], claims["sub"]
    if issuer != ISSUER or not isinstance(subject, str) or not subject:
        return None
    with engine.begin() as db:
        db.exec_driver_sql("BEGIN IMMEDIATE")
        row = db.exec_driver_sql(
            "SELECT id,enabled FROM listeners WHERE issuer=? AND subject=?",
            (issuer, subject),
        ).first()
        if row is None:
            email = address(claims.get("email", ""))
            if claims.get("email_verified") is not True or not (
                email.endswith("@gmail.com") or claims.get("hd")
            ):
                return None
            row = db.exec_driver_sql(
                """UPDATE listeners SET issuer=?,subject=?
                WHERE email=? AND issuer IS NULL AND enabled=1 RETURNING id,enabled""",
                (issuer, subject, email),
            ).first()
        if not row or not row.enabled:
            return None
        token = token_urlsafe(32)
        db.exec_driver_sql(
            "DELETE FROM listener_sessions WHERE seen<=? OR created<=?",
            (now - IDLE, now - LIFETIME),
        )
        db.exec_driver_sql(
            "INSERT INTO listener_sessions VALUES (?,?,?,?)",
            (digest(token), row.id, now, now),
        )
        return token


def current(engine, token, now):
    if not token:
        return None
    with engine.begin() as db:
        row = db.exec_driver_sql(
            """SELECT l.id,l.name,l.administrator,l.ordering,l.repeat,l.skip_disliked,
                      s.created,s.seen,p.threshold_seconds
               FROM listener_sessions s JOIN listeners l ON l.id=s.listener
               CROSS JOIN player_settings p
               WHERE l.enabled=1 AND s.digest=? AND s.seen>? AND s.created>?""",
            (digest(token), now - IDLE, now - LIFETIME),
        ).first()
        if row and row.seen < now:
            db.exec_driver_sql(
                "UPDATE listener_sessions SET seen=max(seen,?) WHERE digest=?",
                (now, digest(token)),
            )
        return row


def logout(engine, token):
    if token:
        with engine.begin() as db:
            db.exec_driver_sql(
                "DELETE FROM listener_sessions WHERE digest=?", (digest(token),)
            )


def main():
    parser = argparse.ArgumentParser(description="Stopped WST owner maintenance")
    parser.add_argument("database")
    parser.add_argument(
        "action", choices=("bootstrap", "list", "recover", "revoke-all")
    )
    args = parser.parse_args()
    engine = open_database(args.database)
    try:
        with engine.begin() as db:
            db.exec_driver_sql("BEGIN IMMEDIATE")
            if args.action == "bootstrap":
                if db.exec_driver_sql("SELECT 1 FROM listeners").first():
                    parser.error("Bootstrap requires an empty listener table.")
                add(
                    db,
                    "Charlie",
                    getpass("Charlie's approved Google email: "),
                    administrator=True,
                )
                add(db, "Val", getpass("Val's approved Google email: "))
            elif args.action == "list":
                for row in db.exec_driver_sql(
                    "SELECT id,name,email,administrator,enabled FROM listeners"
                ):
                    print(*row)
            elif args.action == "recover":
                key = input("Existing administrator UUID: ").strip()
                recover(db, key, getpass("Verified replacement Google email: "))
            else:
                db.exec_driver_sql("DELETE FROM listener_sessions")
    except IntegrityError, ValueError:
        parser.error("Check administrator ID and approved addresses. No changes saved.")
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
