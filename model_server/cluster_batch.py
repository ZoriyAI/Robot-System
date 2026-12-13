"""Operator-owned background inference receipts on Main."""

from contextlib import closing
from datetime import datetime, timezone
import fcntl
from http.client import HTTPException
import json
import logging
import os
import sqlite3
from threading import Event, Thread
from uuid import UUID

from .common import INFERENCE_TIMEOUT, Conflict, model_id

MAX_ACTIVE_JOBS = 256
MAX_OUTPUT = 2 * 1024**2
PAGE_SIZE = 25
logger = logging.getLogger(__name__)


def timestamp():
    return datetime.now(timezone.utc).isoformat()


def request_id(value):
    if not isinstance(value, str) or str(UUID(value)) != value:
        raise ValueError("Choose a canonical UUID for this request.")
    return value


class BatchQueue:
    def __init__(self, path, routing, connect, *, default_thinking=None):
        self.path = path
        self.routing = routing
        self.connect = connect
        self.default_thinking = default_thinking
        self.stopping = Event()
        self.wake = Event()
        self.thread = Thread(target=self.work, name="cluster-batch", daemon=True)

    def database(self):
        db = sqlite3.connect(self.path, timeout=5)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA journal_mode=PERSIST")
        db.execute("PRAGMA synchronous=FULL")
        db.execute("PRAGMA temp_store=MEMORY")
        return db

    def __enter__(self):
        self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        lock_file = self.path.with_name(self.path.name + ".lock")
        descriptor = os.open(lock_file, os.O_CREAT | os.O_WRONLY, 0o600)
        self.owner = os.fdopen(descriptor, "w")
        try:
            fcntl.flock(self.owner, fcntl.LOCK_EX | fcntl.LOCK_NB)
            if not self.path.exists():
                os.close(os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
            if not self.path.is_file() or self.path.stat().st_mode & 0o077:
                raise ValueError("The background task database must be a private file.")
            with closing(self.database()) as db, db:
                db.execute("""CREATE TABLE IF NOT EXISTS batch_jobs (
                    id TEXT PRIMARY KEY, node TEXT NOT NULL, model TEXT NOT NULL,
                    prompt TEXT NOT NULL, max_tokens INTEGER NOT NULL, status TEXT NOT NULL,
                    created TEXT NOT NULL, updated TEXT NOT NULL, result TEXT,
                    placement TEXT NOT NULL DEFAULT 'selected'
                )""")
                if "placement" not in {row["name"] for row in db.execute("PRAGMA table_info(batch_jobs)")}:
                    db.execute("ALTER TABLE batch_jobs ADD COLUMN placement TEXT NOT NULL DEFAULT 'selected'")
                db.execute("""UPDATE batch_jobs SET status='interrupted', updated=?, result=?
                              WHERE status='running'""",
                           (timestamp(), json.dumps({"reason": "main_restarted_before_result"})))
        except (OSError, ValueError, sqlite3.Error):
            self.owner.close()
            raise
        self.thread.start()
        return self

    def __exit__(self, *_exc):
        self.stopping.set()
        self.wake.set()
        self.thread.join(timeout=3)
        if not self.thread.is_alive():
            self.owner.close()

    def submit(self, body):
        ident = request_id(body.get("request_id"))
        node, model = model_id(body.get("node")), model_id(body.get("model"))
        prompt, max_tokens = body.get("prompt"), body.get("max_tokens")
        placement = body.get("placement", "selected")
        if not isinstance(placement, str) or placement not in {"selected", "local_only"}:
            raise ValueError("Choose the selected Node or local-only placement.")
        if not isinstance(prompt, str) or not 1 <= len(prompt.strip()) <= 4000:
            raise ValueError("Enter a prompt of up to 4,000 characters.")
        if type(max_tokens) is not int or not 1 <= max_tokens <= 2048:
            raise ValueError("Choose an output limit between 1 and 2,048 tokens.")
        fields = (node, model, prompt.strip(), max_tokens, placement)
        with closing(self.database()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            prior = db.execute("SELECT node, model, prompt, max_tokens,placement FROM batch_jobs WHERE id=?",
                               (ident,)).fetchone()
            if prior is None:
                target = self.target(node, model)
                if target is None:
                    raise ValueError("Choose a configured Node and its current model.")
                if placement == "local_only" and target["location"] != "local":
                    raise Conflict("Choose a Node explicitly designated local for a local-only job.")
                active = db.execute("SELECT COUNT(*) FROM batch_jobs WHERE status IN ('queued','running')").fetchone()[0]
                if active >= MAX_ACTIVE_JOBS:
                    raise Conflict("The background queue is full. Waiting or running jobs must finish or be cancelled.")
                at = timestamp()
                db.execute("""INSERT INTO batch_jobs(id,node,model,prompt,max_tokens,placement,status,created,updated)
                              VALUES (?,?,?,?,?,?,'queued',?,?)""", (ident, *fields, at, at))
            elif tuple(prior) != fields:
                raise Conflict("This request ID is already assigned to another job.")
        self.wake.set()
        return self.get(ident)

    def target(self, node, model):
        return next((item for item in self.routing.status()["nodes"] if item["id"] == node and item["model"] == model), None)

    def list(self, before=None):
        columns = "SELECT id, node, model, max_tokens, placement, status, created, updated FROM batch_jobs"
        with closing(self.database()) as db:
            where, args = "", ()
            if before is not None:
                marker = db.execute("SELECT created,id FROM batch_jobs WHERE id=?", (request_id(before),)).fetchone()
                if marker is None:
                    raise ValueError("Choose a receipt from this job history.")
                where, args = " WHERE (created,id)<(?,?)", tuple(marker)
            query = columns + where + " ORDER BY created DESC,id DESC LIMIT ?"
            jobs = [dict(row) for row in db.execute(query, (*args, PAGE_SIZE + 1))]
        return {"jobs": jobs[:PAGE_SIZE], "next_before": jobs[PAGE_SIZE - 1]["id"] if len(jobs) > PAGE_SIZE else None}

    def get(self, ident):
        with closing(self.database()) as db:
            row = db.execute("SELECT * FROM batch_jobs WHERE id=?", (request_id(ident),)).fetchone()
        if row is None:
            return None
        value = dict(row)
        if value["result"] is not None:
            value["result"] = json.loads(value["result"])
        if value["status"] == "queued" and value["placement"] == "local_only":
            target = self.target(value["node"], value["model"])
            value["awaiting_local_node"] = target is None or target["location"] != "local"
        return value

    def cancel(self, ident):
        ident = request_id(ident)
        with closing(self.database()) as db, db:
            db.execute("UPDATE batch_jobs SET status='cancelled', updated=? WHERE id=? AND status='queued'",
                       (timestamp(), ident))
        result = self.get(ident)
        if result is not None and result["status"] != "cancelled":
            raise Conflict("This job has already left the queue.")
        return result

    def next_job(self):
        with closing(self.database()) as db:
            candidates = list(db.execute("SELECT * FROM batch_jobs WHERE status='queued' ORDER BY created, id"))
        for job in candidates:
            replica = self.routing.take_background(job["node"], job["model"], job["placement"])
            if replica is None:
                continue
            claimed = False
            try:
                with closing(self.database()) as db, db:
                    changed = db.execute("UPDATE batch_jobs SET status='running', updated=? WHERE id=? AND status='queued'",
                                         (timestamp(), job["id"]))
                claimed = changed.rowcount == 1
                if claimed:
                    return job, replica
            finally:
                if not claimed:
                    self.routing.finish(replica)
        return None

    def execute(self, job, replica):
        payload = {"model": job["model"], "stream": False, "max_tokens": job["max_tokens"],
                   "messages": [{"role": "user", "content": job["prompt"]}]}
        if self.default_thinking is not None:
            payload["chat_template_kwargs"] = {"enable_thinking": self.default_thinking}
        try:
            with closing(self.connect(replica, INFERENCE_TIMEOUT)) as peer:
                peer.request("POST", "/v1/chat/completions", body=json.dumps(payload),
                             headers={"Authorization": "Bearer " + replica.token,
                                      "Content-Type": "application/json"})
                with peer.getresponse() as response:
                    if response.status != 200:
                        return "failed", {"reason": "worker_refused", "http_status": response.status}
                    raw = response.read(MAX_OUTPUT + 1)
                    if len(raw) > MAX_OUTPUT:
                        return "failed", {"reason": "response_too_large"}
                    length = response.getheader("Content-Length")
                    if length and length.isdecimal() and len(raw) < int(length):
                        return "interrupted", {"reason": "worker_outcome_unknown"}
                    parsed = json.loads(raw)
                    answer = parsed["choices"][0]["message"]["content"]
                    if not isinstance(answer, str) or not answer.strip():
                        return "failed", {"reason": "empty_worker_answer"}
                    return "completed", {"answer": answer}
        except (OSError, HTTPException):
            return "interrupted", {"reason": "worker_outcome_unknown"}
        except (ValueError, TypeError, KeyError, IndexError):
            return "failed", {"reason": "invalid_worker_response"}

    def work(self):
        while not self.stopping.is_set():
            self.wake.clear()
            try:
                candidate = self.next_job()
            except sqlite3.Error:
                logger.error("Could not read or claim a background inference job.")
                self.stopping.wait(1)
                continue
            if candidate is None:
                self.wake.wait(0.75)
                continue
            job, replica = candidate
            try:
                status, result = self.execute(job, replica)
            finally:
                self.routing.finish(replica)
            while not self.stopping.is_set():
                try:
                    with closing(self.database()) as db, db:
                        db.execute("UPDATE batch_jobs SET status=?, updated=?, result=? WHERE id=?",
                                   (status, timestamp(), json.dumps(result), job["id"]))
                    break
                except sqlite3.Error:
                    logger.error("Could not persist a background inference result.")
                    self.stopping.wait(1)
