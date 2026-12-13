"""Check an exact Git change against a team task's approved editable paths."""

import argparse
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess

from .workflow import MAX_PLAN_BYTES, prepare_plan


def full_commit(value):
    if not isinstance(value, str) or not re.fullmatch(r"(?:[0-9a-f]{40}|[0-9a-f]{64})", value):
        raise ValueError("Provide an exact Git commit ID.")
    return value


def verify_changes(repo, base, head, paths):
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    base, head = full_commit(base), full_commit(head)
    git = ["git", "--no-optional-locks", "-C", str(repo)]
    for commit in (base, head):
        subprocess.run([*git, "cat-file", "-e", commit + "^{commit}"],
                       env=env, check=True, capture_output=True, timeout=10)
    ancestor = subprocess.run([*git, "merge-base", "--is-ancestor", base, head],
                              env=env, capture_output=True, timeout=10)
    if ancestor.returncode == 1:
        raise ValueError("The head commit must descend from the approved base.")
    ancestor.check_returncode()
    diff = subprocess.run([*git, "diff", "--name-only", "--no-ext-diff", "--no-textconv", "--no-renames",
                           "--ignore-submodules=none", "-z", base, head, "--"],
                          env=env, check=True, capture_output=True, timeout=15).stdout
    changed = [os.fsdecode(name) for name in diff.split(b"\x00") if name]
    roots = [PurePosixPath(path) for path in paths]
    outside = [name for name in changed if not any(PurePosixPath(name).is_relative_to(path) for path in roots)]
    return {"base": base, "head": head, "changed_paths": changed, "outside_paths": outside, "accepted": not outside}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("--task", required=True, help="Task reference from the plan preview")
    parser.add_argument("--plan-sha256", required=True, help="SHA-256 shown on the approved plan in Studio")
    parser.add_argument("--repo", required=True, type=Path, help="Git repository or worktree to inspect")
    parser.add_argument("--base", required=True)
    parser.add_argument("--head", required=True)
    args = parser.parse_args()
    try:
        with args.plan.open("rb") as source:
            raw = source.read(MAX_PLAN_BYTES + 1)
        if len(raw) > MAX_PLAN_BYTES:
            raise ValueError("The plan exceeds 32 KiB.")
        plan = prepare_plan(json.loads(raw))
        if args.plan_sha256 != plan["sha256"]:
            raise ValueError("The file does not match the approved plan SHA-256.")
        item = next((task for task in plan["items"] if task["ref"] == args.task), None)
        if item is None:
            raise ValueError("The task reference is absent from the approved plan.")
        result = verify_changes(args.repo, args.base, args.head, item["paths"])
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        parser.exit(1, f"Team plan verification failed: {error}\n")
    print(json.dumps({"plan_sha256": plan["sha256"], "task_ref": item["ref"], **result}, indent=2))
    if not result["accepted"]:
        parser.exit(2)


if __name__ == "__main__":
    main()
