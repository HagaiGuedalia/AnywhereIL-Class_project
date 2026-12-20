"""Create/verify an isolated SQLite development backup; never reads .env.

Run in fullbackend: python backup_development.py /data/application.db /data/backups
Copies use SQLite's online backup API. The source remains untouched; recovery
must target a separate NEW file, then be tested before a human switches paths.
"""
import argparse
from contextlib import closing
import datetime
import pathlib
import sqlite3
import time


def backup(source, destination_dir):
    source = pathlib.Path(source).resolve(strict=True)
    destination_dir = pathlib.Path(destination_dir).resolve()
    destination_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    destination = destination_dir / f"anywhereil-{stamp}.sqlite3"
    # Avoid accidentally creating a source DB on a misspelled path.
    with closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)) as reader:
        with closing(sqlite3.connect(destination)) as writer:
            reader.backup(writer)
            result = writer.execute("PRAGMA integrity_check").fetchone()[0]
            if result != "ok":
                raise RuntimeError("Backup failed integrity check")
    return destination


def restore(source, destination):
    source = pathlib.Path(source).resolve(strict=True)
    destination = pathlib.Path(destination).resolve()
    # A restore never replaces existing data, even when called by mistake.
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("xb"):
        pass
    with closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)) as reader:
        if reader.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise RuntimeError("Source failed integrity check")
        with closing(sqlite3.connect(destination)) as writer:
            reader.backup(writer)
    return destination


def daily(source, destination_dir):
    """One verified backup daily; retain at least 14 days of snapshots."""
    previous = None
    while True:
        today = datetime.datetime.now(datetime.timezone.utc).date()
        if today != previous:
            try:
                created = backup(source, destination_dir)
                cutoff = datetime.datetime.now(datetime.timezone.utc).timestamp() - 15 * 86400
                for candidate in created.parent.glob("anywhereil-*.sqlite3"):
                    if candidate.is_file() and candidate.stat().st_mtime < cutoff:
                        candidate.unlink()
                print(f"Verified daily development backup: {created.name}", flush=True)
                previous = today
            except (OSError, sqlite3.Error, RuntimeError):
                print("Development backup failed; will retry in 60 seconds", flush=True)
        time.sleep(60)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source")
    parser.add_argument("destination")
    parser.add_argument("--restore", action="store_true", help="Restore to a NEW file only")
    parser.add_argument("--daily", action="store_true", help="Daily verified backup worker; retain 15 days")
    args = parser.parse_args()
    if args.daily and args.restore:
        parser.error("Choose daily backup or one-time restore")
    if args.daily:
        daily(args.source, args.destination)
    else:
        print((restore if args.restore else backup)(args.source, args.destination))
