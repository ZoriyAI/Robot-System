"""Claim at most one queued task and run an explicitly selected local agent adapter."""

import argparse
from contextlib import contextmanager, nullcontext
from dataclasses import dataclass
from datetime import datetime, timezone
import fcntl
import json
import os
from pathlib import Path
import secrets
import signal
import subprocess
from time import monotonic, sleep
from uuid import UUID

from model_server.cluster_enrollment import save_config
from model_server.team_roles import is_worker_role
from .attempt_usage import validated_usage
from .manager import QueueUnavailable, ServiceNode


MAX_RESULT_BYTES = 65536
STOP_RESERVE_SECONDS = 9.25
HEARTBEAT_TIMEOUT = 4


class AdapterCleanupError(ValueError):
    """The adapter did not stop. Retain its task state for operator review."""


class LeaseUnconfirmed(ValueError):
    """The worker did not regain certainty before its last confirmed lease deadline."""


@dataclass
class WorkerLease:
    confirmed_until: float

    def safe_seconds(self, shutdown_reserve=STOP_RESERVE_SECONDS):
        return self.confirmed_until - monotonic() - shutdown_reserve


@contextmanager
def worker_lock(root, role):
    if root.is_symlink() or root.stat().st_mode & 0o077:
        raise ValueError("Use an owner-only Service Node directory.")
    path = root / (role + ".poll.lock")
    handle = os.open(path, os.O_CREAT | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
    with os.fdopen(handle, "w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            yield False
        else:
            yield True


class TaskWorker:
    def __init__(self, node, role, runner, *, run_timeout=600, lease_seconds=120, check_capacity=None,
                 admission=None, share_attempt=None, read_usage=False):
        if not is_worker_role(role):
            raise ValueError("Choose a worker role from the Service Node.")
        self.node = node
        self.role = role
        self.runner = Path(runner).expanduser().resolve(strict=True)
        if not self.runner.is_file() or not os.access(self.runner, os.X_OK):
            raise ValueError("The approved adapter must be an executable file.")
        if type(run_timeout) is not int or not 1 <= run_timeout <= 3600:
            raise ValueError("Use a runner time limit between 1 and 3600 seconds.")
        if type(lease_seconds) is not int or not 15 <= lease_seconds <= 900:
            raise ValueError("Use a lease between 15 and 900 seconds.")
        self.run_timeout = run_timeout
        self.lease_seconds = lease_seconds
        self.check_capacity = check_capacity
        self.admission = admission
        self.share_attempt = share_attempt
        self.read_usage = read_usage

    def locked(self):
        return worker_lock(self.node.root, self.role)

    def advance(self, config, operation, **options):
        result = self.node.task_operation(config, self.role, "advance", {"atomic": True, "ops": [operation]}, **options)
        records = result.get("results")
        record = records[0] if isinstance(records, list) and len(records) == 1 else None
        if not isinstance(record, dict) or record.get("ok") is not True:
            raise ValueError("The task service did not confirm the requested action.")
        return record

    def renew(self, config, item_id, lease, *, shutdown_reserve=STOP_RESERVE_SECONDS):
        operation = {"op": "heartbeat", "itemId": item_id, "ttlSeconds": self.lease_seconds}
        for _ in range(2):
            remaining = lease.safe_seconds(shutdown_reserve)
            if remaining <= 0.1:
                break
            started = monotonic()
            try:
                updated = self.advance(config, operation, timeout=min(HEARTBEAT_TIMEOUT, remaining))
            except QueueUnavailable:
                continue
            if updated.get("claimed") is not True:
                raise ValueError("The worker no longer owns the task.")
            # The native write cannot have happened before this request started.
            lease.confirmed_until = started + self.lease_seconds
            return
        raise LeaseUnconfirmed("The task service did not confirm the worker's lease.")

    def release(self, config, item_id, lease):
        remaining = lease.confirmed_until - monotonic()
        if remaining <= 0.1:
            return False
        try:
            return self.advance(config, {"op": "release", "itemId": item_id}, timeout=min(3, remaining)).get("released") is True
        except ValueError:
            return False

    def tick(self):
        with self.locked() as locked:
            if not locked:
                return {"status": "busy", "runner_started": False}
            config = self.node.load()
            if self.admission is not None:
                route = self.admission(config, self.run_timeout)
            else:
                route = nullcontext(self.check_capacity(config) if self.check_capacity is not None else "ready")
            with route as state:
                if state not in ("ready", "legacy"):
                    return {"status": "waiting_for_model", "reason": state, "runner_started": False}
                return self.run_claim(config)

    def run_claim(self, config):
        attempt = secrets.token_hex(12)
        lease = WorkerLease(monotonic() + self.lease_seconds)
        receipt = self.advance(config, {"op": "claim", "ttlSeconds": self.lease_seconds, "claimRef": attempt,
            "select": {"role": "queue", "type": "task", "tags": [config["project"]], "orderBy": "oldest"}})
        if receipt.get("claimed") is not True:
            return {"status": "idle", "reason": receipt.get("reason", "empty_queue"), "runner_started": False}
        item_id = str(UUID(receipt["itemId"]))
        try:
            item = self.node.task_operation(config, self.role, "items_read", {"select": "get", "itemId": item_id})
            if item.get("id") != item_id or not isinstance(item.get("title"), str):
                raise ValueError("The task returned after claim does not match the queue item.")
            self.advance(config, {"op": "transition", "itemId": item_id, "trigger": "start"})
            result = self.execute(config, item_id, attempt, item, lease)
            if self.share_attempt is not None:
                self.record_publication(config, receipt, result)
        except AdapterCleanupError:
            raise
        except Exception:
            self.release(config, item_id, lease)
            raise
        result["claim_released"] = result["status"] != "lease_lost" and self.release(config, item_id, lease)
        return result

    def record_publication(self, config, claim, result):
        private = self.node.root / result["receipt_path"]
        try:
            publication = self.share_attempt(config, claim, result, private)
        except (OSError, ValueError):
            publication = {"state": "unconfirmed"}
        if publication is None:
            return
        result["publication"] = publication
        try:
            save_config(private.with_name("publication.json"), publication)
        except OSError:
            result["publication_recorded_locally"] = False

    def execute(self, config, item_id, attempt, item, lease):
        directory = self.node.root / "attempts" / item_id / attempt
        directory.mkdir(mode=0o700, parents=True, exist_ok=False)
        final = directory / "receipt.json"
        input_doc = {"task_id": item_id, "title": item["title"], "description": item.get("description"),
                     "project": config["project"], "attempt_id": attempt}
        started = monotonic()
        status, runner_result = "lease_unconfirmed", None
        may_start = False
        try:
            if lease.safe_seconds() <= 0.1:
                # With no adapter running, renew before setting aside time to stop one.
                self.renew(config, item_id, lease, shutdown_reserve=0)
            may_start = lease.safe_seconds() > 0.1
        except LeaseUnconfirmed:
            pass
        except ValueError:
            status = "lease_lost"
        if may_start:
            status, runner_result = self.run_adapter(config, item_id, directory, input_doc, lease)
        receipt = {"task_id": item_id, "attempt_id": attempt, "role": self.role, "status": status,
                   "runner_started": may_start, "elapsed_s": round(monotonic() - started, 3),
                   "recorded_at": datetime.now(timezone.utc).isoformat(), "result": runner_result}
        save_config(final, receipt)
        return {**receipt, "receipt_path": str(final.relative_to(self.node.root))}

    def run_adapter(self, config, item_id, directory, input_doc, lease):
        env = {key: os.environ[key] for key in ("PATH", "LANG", "LC_ALL", "TZ") if key in os.environ}
        # The adapter receives the task as JSON, without queue or operator credentials.
        with (directory / "stdout.log").open("xb") as output, (directory / "stderr.log").open("xb") as errors:
            process = subprocess.Popen([self.runner], cwd=self.runner.parent, env=env, start_new_session=True,
                                       stdin=subprocess.PIPE, stdout=output, stderr=errors)
            budget = monotonic() + self.run_timeout
            interval = min(self.lease_seconds // 3, 30)
            payload = json.dumps(input_doc, ensure_ascii=False).encode("utf-8") + b"\n"
            try:
                while True:
                    try:
                        wait_for = min(interval, budget - monotonic(), lease.safe_seconds() - HEARTBEAT_TIMEOUT)
                        process.communicate(input=payload, timeout=max(0.05, wait_for))
                        break
                    except subprocess.TimeoutExpired:
                        payload = None
                        if monotonic() >= budget:
                            return "runner_timeout", None
                        try:
                            self.renew(config, item_id, lease)
                        except LeaseUnconfirmed:
                            return "lease_unconfirmed", None
                        except ValueError:
                            return "lease_lost", None
            finally:
                stop_adapter(process)
            if process.returncode != 0:
                return "runner_failed", None
        try:
            self.renew(config, item_id, lease, shutdown_reserve=0)
        except LeaseUnconfirmed:
            return "lease_unconfirmed", None
        except ValueError:
            return "lease_lost", None
        result = load_result(directory / "stdout.log", item_id, read_usage=self.read_usage)
        return ("awaiting_review", result) if result is not None else ("invalid_result", None)


def signal_group(group, signum):
    try:
        os.killpg(group, signum)
        return True
    except ProcessLookupError:
        return False


def running_group(group):
    expected = str(group).encode("ascii")
    for path in Path("/proc").glob("[0-9]*"):
        try:
            fields = (path / "stat").read_bytes().rpartition(b") ")[-1].split()
            if len(fields) > 2 and fields[2] == expected and fields[0] not in (b"Z", b"X"):
                return True
        except (FileNotFoundError, PermissionError, ProcessLookupError):
            continue
    return False


def wait_for_group(process, seconds):
    deadline = monotonic() + seconds
    while True:
        process.poll()
        if not signal_group(process.pid, 0) or not running_group(process.pid):
            return True
        remaining = deadline - monotonic()
        if remaining <= 0:
            return False
        sleep(min(remaining, 0.05))


def stop_adapter(process, grace=3):
    try:
        # The selected adapter starts a new group. Its children can outlive the leader.
        signal_group(process.pid, signal.SIGTERM)
        if not wait_for_group(process, grace):
            signal_group(process.pid, signal.SIGKILL)
            if not wait_for_group(process, 3):
                raise AdapterCleanupError("The adapter process group did not stop. Review the task before requeueing it.")
        process.wait(timeout=3)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise AdapterCleanupError("The adapter shutdown could not be verified. Review the task before requeueing it.") from error


def load_result(path, item_id, *, read_usage=False):
    with path.open("rb") as output:
        raw = output.read(MAX_RESULT_BYTES + 1)
    if len(raw) > MAX_RESULT_BYTES:
        return None
    try:
        value = json.loads(raw)
    except (UnicodeError, ValueError):
        return None
    if not isinstance(value, dict) or value.get("task_id") != item_id:
        return None
    summary, evidence = value.get("summary"), value.get("evidence")
    if not isinstance(summary, str) or not 1 <= len(summary.strip()) <= 4000:
        return None
    if not isinstance(evidence, list) or len(evidence) > 12:
        return None
    if not all(isinstance(item, str) and 1 <= len(item.strip()) <= 600 for item in evidence):
        return None
    result = {"summary": summary.strip(), "evidence": evidence}
    if read_usage and value.get("usage") is not None:
        try:
            result["usage"] = validated_usage(value["usage"])
        except ValueError:
            pass
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state", type=Path, required=True)
    parser.add_argument("--role", required=True)
    parser.add_argument("--runner", type=Path, required=True, help="Local adapter executable that reads a task from stdin")
    parser.add_argument("--timeout", type=int, default=600, help="Maximum adapter wall time in seconds")
    parser.add_argument("--agent-node", action="store_true", help="Use the saved Team MCP role of this Agent Node")
    args = parser.parse_args()
    try:
        if args.agent_node:
            from .agent_node import AgentNode
            worker = AgentNode(args.state, args.role).worker(args.timeout, runner=args.runner)
        else:
            worker = TaskWorker(ServiceNode(args.state), args.role, args.runner, run_timeout=args.timeout)
        result = worker.tick()
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        parser.exit(1, f"Service worker: {error}\n")
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
