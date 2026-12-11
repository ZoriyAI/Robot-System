"""Durable, idempotent submissions to the currently available robot adapters."""

from contextlib import closing
from datetime import datetime, timezone
import fcntl
import json
import sqlite3
from threading import Event, Thread
from uuid import UUID


class TaskConflict(ValueError):
    """A submission ID was already used for a different command."""


def timestamp():
    return datetime.now(timezone.utc).isoformat()


def identifier(value):
    if not isinstance(value, str) or len(value) != 36:
        raise ValueError("request_id must be a UUID")
    return str(UUID(value))


class TaskQueue:
    def __init__(self, path, dispatch, rejected):
        self.path = path
        self.dispatch = dispatch
        self.rejected = rejected
        self.wakeup = Event()
        self.stopping = Event()
        self.thread = Thread(target=self.work, daemon=True)

    def connect(self):
        db = sqlite3.connect(self.path, timeout=6)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA synchronous=FULL")
        return db

    def __enter__(self):
        self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.owner = self.path.with_suffix(".lock").open("a")
        try:
            fcntl.flock(self.owner, fcntl.LOCK_EX | fcntl.LOCK_NB)
            with closing(self.connect()) as db, db:
                db.execute("""CREATE TABLE IF NOT EXISTS tasks (
                    id TEXT PRIMARY KEY, command TEXT NOT NULL, status TEXT NOT NULL,
                    created TEXT NOT NULL, updated TEXT NOT NULL, response TEXT
                )""")
                db.execute("""UPDATE tasks SET status='interrupted', updated=?, response=?
                           WHERE status IN ('accepted','running')""",
                           (timestamp(), '{"error":"runtime_restarted_before_result"}'))
        except (OSError, sqlite3.Error):
            self.owner.close()
            raise
        self.thread.start()
        return self

    def __exit__(self, *exc):
        self.stopping.set()
        self.wakeup.set()
        self.thread.join()
        self.owner.close()

    def submit(self, body):
        if body.keys() != {"request_id", "device_id", "generation", "operation", "arguments"}:
            raise ValueError("Unexpected task fields")
        task_id = identifier(body["request_id"])
        task = {key: body[key] for key in ("device_id", "generation", "operation", "arguments")}
        if (type(task["device_id"]) is not str or type(task["generation"]) is not int
                or type(task["operation"]) is not str or type(task["arguments"]) is not dict):
            raise ValueError("Invalid task format")
        command = json.dumps(task, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
        now = timestamp()
        with closing(self.connect()) as db, db:
            db.execute("INSERT OR IGNORE INTO tasks VALUES (?,?, 'accepted', ?, ?, NULL)",
                       (task_id, command, now, now))
            result = db.execute("SELECT command FROM tasks WHERE id=?", (task_id,)).fetchone()
            if result["command"] != command:
                raise TaskConflict("request_id already used")
        self.wakeup.set()
        return self.get(task_id)

    def get(self, task_id):
        with closing(self.connect()) as db:
            row = db.execute("SELECT id,status,created,updated,response FROM tasks WHERE id=?", (task_id,)).fetchone()
        if row is None:
            return None
        item = dict(row)
        if item["response"] is not None:
            item["response"] = json.loads(item["response"])
        return item

    def claim(self):
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT id,command FROM tasks WHERE status='accepted' ORDER BY created,id LIMIT 1").fetchone()
            if row:
                db.execute("UPDATE tasks SET status='running', updated=? WHERE id=?", (timestamp(), row["id"]))
            return row

    def work(self):
        while not self.stopping.is_set():
            self.wakeup.clear()
            row = self.claim()
            if row is None:
                self.wakeup.wait(1)
                continue
            try:
                response = {"result": self.dispatch(json.loads(row["command"]))}
                status = "succeeded"
            except self.rejected as failure:
                response, status = {"error": str(failure)}, "failed"
            except Exception:
                response, status = {"error": "adapter_failed"}, "failed"
            with closing(self.connect()) as db, db:
                db.execute("UPDATE tasks SET status=?, updated=?, response=? WHERE id=?",
                           (status, timestamp(), json.dumps(response, allow_nan=False), row["id"]))
