"""Read one configured public GitHub workflow without exposing repository content."""

from datetime import datetime, timezone
import json
import os
import re
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import build_opener, HTTPRedirectHandler, Request

from model_server.cluster_enrollment import save_config
from model_server.mcp_profile import read_bytes


GITHUB_API = "https://api.github.com"
REPOSITORY = re.compile(r"[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,37}[a-zA-Z0-9])?/[a-zA-Z0-9_.-]{1,100}")
WORKFLOW = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,94}\.ya?ml")
COMMIT = re.compile(r"[0-9a-f]{40}")
MAX_DOCUMENT = 8 * 1024 * 1024
MAX_VISIBLE_JOBS = 24
STATES = ("completed", "in_progress", "queued", "requested", "waiting", "pending")
OUTCOMES = ("success", "failure", "neutral", "cancelled", "skipped", "timed_out", "action_required", "stale", "startup_failure")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def github_get(path):
    request = Request(
        GITHUB_API + path,
        headers={"Accept": "application/vnd.github+json", "User-Agent": "Robot-System",
                 "X-GitHub-Api-Version": "2022-11-28"},
    )
    try:
        with build_opener(NoRedirect()).open(request, timeout=8) as response:
            raw = response.read(MAX_DOCUMENT + 1)
        if len(raw) > MAX_DOCUMENT:
            raise ValueError("githubEvidenceUnavailable")
        return object_value(json.loads(raw))
    except HTTPError as error:
        limited = error.code == 429 or (error.code == 403 and error.headers.get("X-RateLimit-Remaining") == "0")
        if limited:
            raise ValueError("githubEvidenceRateLimit") from None
        if error.code in (403, 404):
            raise ValueError("githubEvidenceNotFound") from None
        raise ValueError("githubEvidenceUnavailable") from None
    except (OSError, UnicodeError, json.JSONDecodeError):
        raise ValueError("githubEvidenceUnavailable") from None


def object_value(value):
    if not isinstance(value, dict):
        raise ValueError("githubEvidenceUnavailable")
    return value


def identity(value):
    if type(value) is not int or not 1 <= value < 2**53:
        raise ValueError("githubEvidenceUnavailable")
    return value


def options(repository, workflow, enabled):
    if (not isinstance(repository, str) or not REPOSITORY.fullmatch(repository)
            or repository.rsplit("/", 1)[1] in (".", "..")):
        raise ValueError("githubEvidenceRepository")
    if not isinstance(workflow, str) or not WORKFLOW.fullmatch(workflow):
        raise ValueError("githubEvidenceWorkflow")
    if type(enabled) is not bool:
        raise ValueError("githubEvidenceConfiguration")
    return {"schema": 1, "repository": repository, "workflow": workflow, "enabled": enabled}


def phase(value):
    status, conclusion = value.get("status"), value.get("conclusion")
    return {"status": status if status in STATES else "unknown",
            "conclusion": conclusion if conclusion in OUTCOMES else None}


class GitHubEvidence:
    def __init__(self, node):
        self.node = node
        self.path = node.root / "github-evidence.json"

    def settings(self):
        if not self.path.exists() and not self.path.is_symlink():
            return None
        try:
            state = self.path.stat()
            if state.st_uid != os.getuid() or state.st_mode & 0o077 or state.st_size > 4096:
                raise ValueError
            stored = object_value(json.loads(read_bytes(self.path.parent, (self.path.name,))))
            if set(stored) != {"schema", "repository", "workflow", "enabled"} or stored["schema"] != 1:
                raise ValueError
            return options(stored["repository"], stored["workflow"], stored["enabled"])
        except (OSError, UnicodeError, ValueError):
            raise ValueError("githubEvidenceConfiguration") from None

    def configure(self, repository, workflow, enabled):
        desired = options(repository, workflow, enabled)
        with self.node.locked():
            self.node.load()
            if self.path.is_symlink():
                raise ValueError("githubEvidenceConfiguration")
            save_config(self.path, desired)
            if self.settings() != desired:
                raise ValueError("githubEvidenceConfiguration")
        return desired

    def read(self, pull_request, expected_head=None):
        if type(pull_request) is not int or not 1 <= pull_request <= 2_147_483_647:
            raise ValueError("githubEvidencePullRequest")
        if expected_head is not None and (not isinstance(expected_head, str) or not COMMIT.fullmatch(expected_head)):
            raise ValueError("githubEvidenceCommit")
        settings = self.settings()
        if settings is None or not settings["enabled"]:
            raise ValueError("githubEvidenceDisabled")
        project = self.node.load()["project"]
        repository, workflow = settings["repository"], settings["workflow"]
        resource = f"/repos/{repository}/pulls/{pull_request}"
        pull = pull_identity(github_get(resource), pull_request, repository)
        output = {"source": "github-actions", "project": project, "repository": repository,
                  "workflow": workflow, "pull_request": pull_request, "head_sha": pull["sha"],
                  "expected_head": expected_head, "draft": pull["draft"],
                  "pull_url": f"https://github.com/{repository}/pull/{pull_request}"}
        if expected_head and expected_head != pull["sha"]:
            return observed(output, "head_changed", run=None)
        prefix = f"/repos/{repository}/actions"
        query = urlencode({"event": "pull_request", "head_sha": pull["sha"], "per_page": 15})
        summary = github_get(f"{prefix}/workflows/{workflow}/runs?{query}")
        run = select_run(summary, pull, pull_request)
        if run is None:
            return observed(output, "no_run", run=None)
        run_id, attempt = identity(run["id"]), identity(run.get("run_attempt"))
        jobs = github_get(f"{prefix}/runs/{run_id}/attempts/{attempt}/jobs?per_page=50")
        latest = pull_identity(github_get(resource), pull_request, repository)
        if latest["sha"] != pull["sha"]:
            return observed({**output, "head_sha": latest["sha"], "draft": latest["draft"]}, "head_changed", run=None)
        return observed(output, "reported", run={
            "id": run_id, "attempt": attempt, "url": f"https://github.com/{repository}/actions/runs/{run_id}",
            "scope": "pull_request" if attached_to_pull(run, pull_request) else "commit",
            **phase(run), **attempt_jobs(jobs, run_id, attempt),
        })


def observed(value, status, *, run):
    return {**value, "state": status, "run": run, "observed_at": datetime.now(timezone.utc).isoformat()}


def pull_identity(value, number, repository):
    head = object_value(value.get("head"))
    base = object_value(value.get("base"))
    destination = object_value(base.get("repo")).get("full_name")
    commit, branch, draft = head.get("sha"), head.get("ref"), value.get("draft")
    if (value.get("number") != number or not isinstance(destination, str)
            or destination.casefold() != repository.casefold() or not isinstance(commit, str)
            or not COMMIT.fullmatch(commit) or not isinstance(branch, str) or type(draft) is not bool):
        raise ValueError("githubEvidenceUnavailable")
    source = head.get("repo")
    repo = source.get("full_name") if isinstance(source, dict) else None
    return {"sha": commit, "branch": branch, "repo": repo.casefold() if isinstance(repo, str) else None,
            "draft": draft}


def attached_to_pull(value, number):
    links = value.get("pull_requests")
    return isinstance(links, list) and any(isinstance(item, dict) and item.get("number") == number for item in links)


def select_run(value, pull, number):
    rows = value.get("workflow_runs")
    if not isinstance(rows, list):
        raise ValueError("githubEvidenceUnavailable")
    candidates = []
    for row in rows:
        if not isinstance(row, dict) or row.get("head_sha") != pull["sha"] or row.get("event") != "pull_request":
            continue
        if row.get("pull_requests"):
            if not attached_to_pull(row, number):
                continue
        else:
            source = row.get("head_repository")
            repository = source.get("full_name") if isinstance(source, dict) else None
            if (row.get("head_branch") != pull["branch"] or not isinstance(repository, str)
                    or repository.casefold() != pull["repo"]):
                continue
        candidates.append(row)
    if not candidates:
        return None
    return max(candidates, key=lambda row: (attached_to_pull(row, number), identity(row.get("id"))))


def attempt_jobs(value, run_id, attempt):
    jobs, total = value.get("jobs"), value.get("total_count")
    if not isinstance(jobs, list) or type(total) is not int or len(jobs) > total:
        raise ValueError("githubEvidenceUnavailable")
    result = []
    for job in jobs[:MAX_VISIBLE_JOBS]:
        if (not isinstance(job, dict) or job.get("run_id") != run_id
                or job.get("run_attempt") not in (None, attempt) or not isinstance(job.get("name"), str)):
            raise ValueError("githubEvidenceUnavailable")
        result.append({"id": identity(job.get("id")), "name": job["name"][:160], **phase(job)})
    return {"jobs": result, "job_total": total, "jobs_truncated": len(result) < total}


def github_action(node, data):
    evidence = GitHubEvidence(node)
    action = data.get("action")
    if action == "settings":
        return {"settings": evidence.settings()}
    if action == "save":
        return {"settings": evidence.configure(data.get("repository"), data.get("workflow"), data.get("enabled"))}
    if action == "read":
        return evidence.read(data.get("pull_request"), data.get("expected_head"))
    raise ValueError("githubEvidenceAction")


def register_github_evidence(mcp, node):
    @mcp.tool()
    def github_checks_read(pull_request: int, expected_head: str | None = None) -> dict:
        """Read GitHub Actions for a PR head in this team's configured repository. Pass an exact commit to detect drift."""
        return GitHubEvidence(node).read(pull_request, expected_head)
