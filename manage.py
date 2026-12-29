"""Operator commands. Run with the same storage and environment as the web service."""

import argparse
from pathlib import Path
import os
import sqlite3
import tempfile
import zipfile
from cryptography.fernet import Fernet


def local_backup(root, destination):
    """Offline, encrypted SQLite snapshot. The storage key is deliberately excluded."""
    root = Path(root)
    if not (root / "workspace.sqlite3").is_file():
        raise SystemExit("No local research database found.")
    key = os.environ.get("HA_BACKUP_KEY")
    if not key:
        raise SystemExit("Provide a separately stored HA_BACKUP_KEY.")
    cipher = Fernet(key)
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        snapshot = Path(tmp) / "workspace.sqlite3"
        src = sqlite3.connect(root / "workspace.sqlite3")
        target = sqlite3.connect(snapshot)
        try:
            src.backup(target)
            names = [r[0] + ".bin" for r in target.execute("SELECT id FROM resources")]
        finally:
            target.close()
            src.close()
        with zipfile.ZipFile(destination, "x", allowZip64=True) as archive:
            archive.writestr("workspace.sqlite3.enc", cipher.encrypt(snapshot.read_bytes()))
            for name in names:
                archive.writestr(name, cipher.encrypt((root / name).read_bytes()))


def restore(archive, destination):
    """Stage a recovery in a new directory, never overwrite a running installation."""
    import re

    cipher = Fernet(os.environ["HA_BACKUP_KEY"])
    root = Path(destination)
    root.mkdir(mode=0o700, exist_ok=False)
    with zipfile.ZipFile(archive) as source:
        for name in source.namelist():
            if not re.fullmatch(r"[0-9a-f]{32}\.bin|workspace\.sqlite3\.enc", name):
                raise SystemExit("Invalid backup entry.")
            with (root / name.removesuffix(".enc")).open("xb") as out:
                out.write(cipher.decrypt(source.read(name)))
    if not (root / "workspace.sqlite3").is_file():
        raise SystemExit("Missing database.")
    db = sqlite3.connect(root / "workspace.sqlite3")
    try:
        if db.execute("PRAGMA integrity_check").fetchone()[0] != "ok" or any(
            not (root / (r[0] + ".bin")).is_file() for r in db.execute("SELECT id FROM resources")
        ):
            raise SystemExit("Backup incomplete.")
    finally:
        db.close()
    print("Snapshot verified. Restore its matching storage.key separately before starting the app.")


def main():
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("keys")
    for name in ("recover", "invite", "revoke-invite"):
        commands.add_parser(name).add_argument("email")
    commands.add_parser("purge")
    commands.add_parser("backup").add_argument("destination")
    cmd = commands.add_parser("restore")
    cmd.add_argument("archive")
    cmd.add_argument("destination")
    args = parser.parse_args()
    if args.command == "keys":
        from secrets import token_urlsafe

        for name in ("HA_DATA_KEY", "HA_BACKUP_KEY"):
            print(name + "=" + Fernet.generate_key().decode())
        for name in ("HA_SESSION_KEY", "POSTGRES_PASSWORD", "REDIS_PASSWORD"):
            print(name + "=" + token_urlsafe(48))
        return
    if args.command == "restore":
        return restore(args.archive, args.destination)
    from private import configure_railway
    configure_railway()
    from app import app, setup_workspace, PROJECT_ROOT

    hosted = bool(os.getenv("HA_DATABASE_URL"))
    if args.command == "backup":
        if hosted:
            raise SystemExit("Use a coordinated PostgreSQL and encrypted storage snapshot.")
        return local_backup(
            os.getenv("HA_STORAGE", PROJECT_ROOT / "database" / "private"), args.destination
        )
    from backend.accounts import issue_reset, issue_registration, revoke_registration, purge_expired

    setup_workspace(hosted)
    with app.app_context():
        if args.command in ("invite", "revoke-invite") and not hosted:
            raise SystemExit("Registration codes require the hosted research database.")
        if args.command == "invite":
            print(issue_registration(args.email))
        elif args.command == "revoke-invite":
            print("Revoked" if revoke_registration(args.email) else "No outstanding code.")
        elif args.command == "recover":
            print(issue_reset(args.email) or "Account not found.")
        else:
            print(purge_expired(), "expired files removed.")


if __name__ == "__main__":
    main()
