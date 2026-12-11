"""Durable, idempotent submissions to the currently available robot adapters."""

from contextlib import closing
from datetime import datetime, timezone
import fcntl
import json
import sqlite3
from threading import Event, Lock, Thread
from time import monotonic
from uuid import UUID


EMERGENCY_STOP = "drive.emergency_stop"
ADAPTER_TIMEOUT_SECONDS = 5
TASK_LIMIT = 10_000
# Explicit retry scope for the simulator. Do not infer safety from arbitrary operations.
RETRYABLE_INTERRUPTED = frozenset({"camera.status", "camera.set_mode", "drive.status",
                                    "drive.safety_status", "drive.plan_to"})


class TaskConflict(ValueError):
    """A submission ID was already used for a different command."""


class TaskCapacity(ValueError):
    """The queue cannot accept a new ID without losing existing receipts."""


class TaskStopped(Exception):
    def __init__(self, status, error):
        self.status = status
        self.error = error


class TaskControl:
    """Cooperative cancellation and timeout up to the adapter's commit point."""

    def __init__(self, deadline, clock):
        self.deadline = deadline
        self.clock = clock
        self.cancelled = False
        self.committed = False
        self.lock = Lock()

    def cancel(self):
        with self.lock:
            if self.committed:
                return False
            self.cancelled = True
            return True

    def checkpoint(self, *, commit=False):
        with self.lock:
            if self.committed:
                return
            if self.cancelled:
                raise TaskStopped("cancelled", "cancel_requested")
            if self.clock() >= self.deadline:
                raise TaskStopped("failed", "adapter_timeout")
            self.committed = commit


def timestamp():
    return datetime.now(timezone.utc).isoformat()


def identifier(value):
    if not isinstance(value, str) or len(value) != 36:
        raise ValueError("request_id must be a UUID")
    return str(UUID(value))


def canonical_json(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


class TaskQueue:
    def __init__(self, path, dispatch, rejected, *,
                 timeout=ADAPTER_TIMEOUT_SECONDS, limit=TASK_LIMIT, clock=monotonic):
        self.path = path
        self.dispatch = dispatch
        self.rejected = rejected
        self.timeout = timeout
        self.limit = limit
        self.clock = clock
        self.lock = Lock()
        self.active = {}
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
                           WHERE status IN ('accepted','running','cancelling')""",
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
        if body.keys() - {"snapshot_id"} != {"request_id", "device_id", "generation", "operation", "arguments"}:
            raise ValueError("Unexpected task fields")
        task_id = identifier(body["request_id"])
        task = {key: body[key] for key in ("device_id", "generation", "operation", "arguments")}
        if "snapshot_id" in body:
            task["snapshot_id"] = identifier(body["snapshot_id"])
        if (type(task["device_id"]) is not str or type(task["generation"]) is not int
                or type(task["operation"]) is not str or type(task["arguments"]) is not dict):
            raise ValueError("Invalid task format")
        command = canonical_json(task)
        now = timestamp()
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            result = db.execute("SELECT command FROM tasks WHERE id=?", (task_id,)).fetchone()
            if result is None:
                if task["operation"] != EMERGENCY_STOP and "snapshot_id" not in task:
                    raise ValueError("New tasks require a snapshot_id")
                if db.execute("SELECT count(*) FROM tasks").fetchone()[0] >= self.limit:
                    raise TaskCapacity("task_capacity")
                db.execute("INSERT INTO tasks VALUES (?,?, 'accepted', ?, ?, NULL)",
                           (task_id, command, now, now))
            else:
                previous = json.loads(result["command"])
                previous.pop("snapshot_id", None)
                task.pop("snapshot_id", None)
                if canonical_json(previous) != canonical_json(task):
                    raise TaskConflict("request_id already used")
        self.wakeup.set()
        return self.get(task_id)

    def get(self, task_id):
        with closing(self.connect()) as db:
            row = db.execute("SELECT id,status,created,updated,response,command FROM tasks WHERE id=?", (task_id,)).fetchone()
        if row is None:
            return None
        item = dict(row)
        command = json.loads(item.pop("command"))
        if item["response"] is not None:
            item["response"] = json.loads(item["response"])
        if item["status"] == "interrupted" and isinstance(command, dict):
            operation = command.get("operation")
            if (type(operation) is str and operation in RETRYABLE_INTERRUPTED
                    and type(command.get("device_id")) is str
                    and type(command.get("generation")) is int
                    and type(command.get("arguments")) is dict):
                item["retry"] = {
                    "device_id": command["device_id"], "generation": command["generation"],
                    "operation": operation, "arguments": command["arguments"],
                    "outcome_unknown": True,
                }
        return item

    def retry(self, task_id, body):
        """Explicit fresh attempt; reuse the new UUID if the reply is lost."""
        original = self.get(task_id)
        if original is None:
            return None
        if original["status"] != "interrupted" or "retry" not in original:
            raise TaskConflict("task_not_retryable")
        if body.keys() != {"request_id", "generation", "snapshot_id"}:
            raise ValueError("Expected new request_id, current generation and snapshot_id")
        new_id = identifier(body["request_id"])
        if new_id == task_id:
            raise TaskConflict("retry_requires_new_id")
        if type(body["generation"]) is not int or body["generation"] < 1:
            raise ValueError("Expected current device generation")
        template = original["retry"]
        # Use saved inputs, not caller-supplied actions. Never replay automatically.
        return self.submit({
            "request_id": new_id, "device_id": template["device_id"],
            "operation": template["operation"], "arguments": template["arguments"],
            "generation": body["generation"], "snapshot_id": identifier(body["snapshot_id"]),
        })

    def cancel(self, task_id):
        with self.lock, closing(self.connect()) as db, db:
            row = db.execute("SELECT status,command FROM tasks WHERE id=?", (task_id,)).fetchone()
            if row is None:
                return None
            if json.loads(row["command"]).get("operation") == EMERGENCY_STOP:
                raise TaskConflict("emergency_stop_cannot_be_cancelled")
            if row["status"] == "accepted":
                db.execute("UPDATE tasks SET status='cancelled', updated=?, response=? WHERE id=?",
                           (timestamp(), '{"error":"cancel_requested"}', task_id))
            elif row["status"] == "running" and self.active[task_id].cancel():
                db.execute("UPDATE tasks SET status='cancelling', updated=? WHERE id=?",
                           (timestamp(), task_id))
        return self.get(task_id)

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
            with self.lock:
                row = self.claim()
                if row is not None:
                    command = json.loads(row["command"])
                    timeout = float("inf") if command["operation"] == EMERGENCY_STOP else self.timeout
                    control = TaskControl(self.clock() + timeout, self.clock)
                    self.active[row["id"]] = control
            if row is None:
                self.wakeup.wait(1)
                continue
            try:
                control.checkpoint()
                response = {"result": self.dispatch(command, control)}
                control.checkpoint(commit=True)
                json.dumps(response, allow_nan=False)
                status = "succeeded"
            except TaskStopped as failure:
                response, status = {"error": failure.error}, failure.status
            except self.rejected as failure:
                response, status = {"error": str(failure), **failure.details}, "failed"
            except Exception:
                response, status = {"error": "adapter_failed"}, "failed"
            with self.lock, closing(self.connect()) as db, db:
                if status == "failed":
                    try:
                        control.checkpoint(commit=True)
                    except TaskStopped as failure:
                        response, status = {"error": failure.error}, failure.status
                db.execute("UPDATE tasks SET status=?, updated=?, response=? WHERE id=?",
                           (status, timestamp(), json.dumps(response, allow_nan=False), row["id"]))
                self.active.pop(row["id"])
