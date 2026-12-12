"""Persist provisional cluster reservations and portable catalog snapshots."""

import argparse
from contextlib import closing
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import sqlite3
from uuid import uuid4

from .cluster_plan import evaluate, timestamp
from .common import model_id, read_json

SCHEMA = """
CREATE TABLE IF NOT EXISTS operation (
    id TEXT PRIMARY KEY,
    request_sha256 TEXT NOT NULL,
    plan TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS reservation (
    id TEXT PRIMARY KEY,
    operation_id TEXT NOT NULL REFERENCES operation(id),
    node_id TEXT NOT NULL,
    expires_ms INTEGER NOT NULL,
    state TEXT NOT NULL CHECK(state IN ('held', 'released', 'expired'))
);
CREATE UNIQUE INDEX IF NOT EXISTS one_reservation_per_node
    ON reservation(node_id) WHERE state = 'held';
"""
RESERVATION_TTL = timedelta(minutes=5)


def epoch_ms(value):
    if value.tzinfo is None:
        raise ValueError("Reservation clocks require an explicit time zone.")
    return round(value.timestamp() * 1000)


def prepare_database(path):
    if path.is_symlink() or (path.exists() and not path.is_file()):
        raise ValueError("Choose a regular registry file.")
    if not path.exists():
        try:
            os.close(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
        except FileExistsError:
            if path.is_symlink():
                raise ValueError("Choose a regular registry file.") from None
    connection = sqlite3.connect(path, timeout=10)
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def result_for(db, operation_id, plan):
    records = db.execute("SELECT id,node_id,expires_ms,state FROM reservation WHERE operation_id=? ORDER BY rowid",
                         (operation_id,))
    leases = [{"id":ident,"node":node,"expires_unix_ms":expires,"state":state}
              for ident,node,expires,state in records]
    return {"operation":operation_id,"plan":plan,"reservations":leases}


def reserve(registry, operation_id, deployment, inventory, now, *, observed_layout=None):
    """Reserve provisionally. Observed layout informs capacity, not the request hash."""
    ident = model_id(operation_id)
    input_digest = sha256(json.dumps(deployment, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    with closing(prepare_database(registry)) as db:
        db.executescript(SCHEMA)
        with db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("UPDATE reservation SET state='expired' WHERE state='held' AND expires_ms<=?",
                       (epoch_ms(now),))
            prior = db.execute("SELECT request_sha256,plan FROM operation WHERE id=?", (ident,)).fetchone()
            if prior:
                if prior[0] != input_digest:
                    raise ValueError("That operation ID already belongs to a different deployment.")
                return result_for(db,ident,json.loads(prior[1]))
            occupied = {row[0] for row in db.execute("SELECT node_id FROM reservation WHERE state='held'")}
            available = [{**row,"state":"busy"} if row["id"] in occupied and row["state"] == "idle" else row
                         for row in inventory]
            planning = {**deployment, "kv_layout": observed_layout} if observed_layout else deployment
            plan = evaluate(planning,available,now)
            db.execute("INSERT INTO operation VALUES(?,?,?)", (ident,input_digest,json.dumps(plan)))
            expires = epoch_ms(now + RESERVATION_TTL)
            db.executemany("INSERT INTO reservation VALUES(?,?,?,?,'held')",
                           [(uuid4().hex,ident,node,expires) for node in plan["selected_nodes"]])
            return result_for(db,ident,plan)


def refresh_reservation(registry, ident, now, *, release=False):
    """Keep one unexpired deployment reservation alive or release it on exit."""
    now_ms = epoch_ms(now)
    with closing(prepare_database(registry)) as db, db:
        if release:
            db.execute("UPDATE reservation SET state='released' WHERE id=? AND state='held'", (ident,))
            return
        updated = db.execute("UPDATE reservation SET expires_ms=? WHERE id=? AND state='held' AND expires_ms>?",
                             (epoch_ms(now + RESERVATION_TTL), ident, now_ms))
        if updated.rowcount != 1:
            raise RuntimeError("The deployment lost its reservation. Check the node before retrying.")


def snapshot_registry(registry, destination):
    """Copy a consistent local registry into a newly created inactive file."""
    if not registry.is_file() or registry.is_symlink():
        raise ValueError("The registry source must be an existing regular file.")
    os.close(os.open(destination, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
    with closing(prepare_database(registry)) as source, closing(prepare_database(destination)) as snapshot:
        source.backup(snapshot)
        if snapshot.execute("PRAGMA integrity_check").fetchone() != ("ok",):
            raise ValueError("Registry snapshot integrity check failed.")
        if snapshot.execute("PRAGMA foreign_key_check").fetchone() is not None:
            raise ValueError("Registry snapshot contains unresolved references.")



def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    hold = commands.add_parser("reserve", help="Reserve slots against verified inventory reports")
    hold.add_argument("registry", type=Path)
    hold.add_argument("inventory", type=Path)
    hold.add_argument("operation")
    hold.add_argument("--as-of", type=timestamp)
    backup = commands.add_parser("snapshot", help="Create a consistent registry snapshot")
    backup.add_argument("registry", type=Path)
    backup.add_argument("destination", type=Path)
    args = parser.parse_args()
    try:
        if args.command == "reserve":
            document = read_json(args.inventory)
            output = reserve(args.registry,args.operation,document["deployment"],document["nodes"],
                             args.as_of or datetime.now(timezone.utc))
        else:
            snapshot_registry(args.registry,args.destination)
            output = {"state":"snapshot_verified","activated":False}
    except (OSError,sqlite3.Error,ValueError,KeyError,TypeError) as error:
        parser.error(str(error))
    print(json.dumps(output,indent=2))


if __name__ == "__main__":
    main()
