"""Validate release naming and the accepted candidate behind a regular release."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess

REGULAR_TAG = "v0.2.0"
PRERELEASE = re.compile(r"v0\.2\.0-(preview|rc)\.[1-9][0-9]*")
CANDIDATE = re.compile(r"v0\.2\.0-rc\.[1-9][0-9]*")
COMMIT = re.compile(r"[a-f0-9]{40}")
DIGEST = re.compile(r"[a-f0-9]{64}")
EVIDENCE_PATH = re.compile(r"docs/(?:[A-Za-z0-9_-]+/)*[A-Za-z0-9_.-]+\.(?:json|md)")
ACCEPTANCE = "docs/STABLE-RELEASE-ACCEPTANCE.json"
REQUIRED_CHECKS = {
    "clean_linux_install", "robot_x_recovery", "cpu_training", "simulator_api_mcp",
    "model_server_opencode", "cluster_and_cloud", "upgrade_and_rollback",
}
RELEASE_DOCUMENTS = {
    "README.md", "README.ru.md", "CHANGELOG.md", "presentation/complete.html", "presentation/complete.ru.html",
}


def channel(tag):
    if tag == REGULAR_TAG:
        return "regular"
    if PRERELEASE.fullmatch(tag):
        return "prerelease"
    raise ValueError("Use v0.2.0 or a numbered v0.2.0-preview or v0.2.0-rc tag.")


def verify_published_metadata(tag, release):
    prerelease = channel(tag) == "prerelease"
    if (release.get("tagName") != tag or release.get("isDraft") is not False
            or release.get("isPrerelease") is not prerelease):
        raise ValueError(f"Published release metadata does not match the expected channel for {tag}.")


def object_bytes(source, commit, path):
    result = subprocess.run(["git", "-C", str(source), "show", f"{commit}:{path}"],
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=15, check=False)
    if result.returncode != 0:
        raise ValueError(f"Release evidence is absent from the exact commit: {path}")
    return result.stdout


def check_release(source, tag, commit):
    if channel(tag) != "regular":
        return
    if not COMMIT.fullmatch(commit):
        raise ValueError("Use the full release commit.")
    record = json.loads(object_bytes(source, commit, ACCEPTANCE))
    candidate, revision = record.get("candidate_tag"), record.get("candidate_commit")
    if (record.get("schema") != 1 or record.get("release") != tag
            or not isinstance(candidate, str) or not CANDIDATE.fullmatch(candidate)
            or not isinstance(revision, str) or not COMMIT.fullmatch(revision)):
        raise ValueError("Record the exact accepted Robot-System release candidate.")
    ref = subprocess.check_output(["git", "-C", str(source), "rev-parse", f"refs/tags/{candidate}^{{commit}}"],
                                  text=True, timeout=15).strip()
    ref_kind = subprocess.check_output(["git", "-C", str(source), "cat-file", "-t", f"refs/tags/{candidate}"],
                                       text=True, timeout=15).strip()
    if ref != revision or ref_kind != "tag":
        raise ValueError("The recorded candidate commit differs from the annotated tag.")
    ancestor = subprocess.run(["git", "-C", str(source), "merge-base", "--is-ancestor", revision, commit], timeout=15)
    if ancestor.returncode != 0:
        raise ValueError("The accepted candidate must be an ancestor of the regular release.")
    changed = subprocess.check_output(["git", "-C", str(source), "diff", "--name-only", "-z", revision, commit],
                                      timeout=15).decode().split("\0")
    if any(path and not path.startswith("docs/") and path not in RELEASE_DOCUMENTS for path in changed):
        raise ValueError("Runtime or build source differs from the accepted candidate. Verify a new RC.")
    assets = record.get("candidate_assets")
    if not isinstance(assets, dict) or assets.keys() != {"studio_zip_sha256", "robot_x_iso_sha256"} or not all(
        isinstance(x, str) and DIGEST.fullmatch(x) for x in assets.values()
    ):
        raise ValueError("Record both exact candidate asset digests.")
    checks = record.get("checks")
    if not isinstance(checks, dict) or checks.keys() != REQUIRED_CHECKS:
        raise ValueError("Complete the required release acceptance checks.")
    for name, observed in checks.items():
        if not isinstance(observed, dict) or observed.get("result") != "pass":
            raise ValueError(f"Release check has not passed: {name}")
        path, expected = observed.get("record"), observed.get("sha256")
        if (not isinstance(path, str) or not EVIDENCE_PATH.fullmatch(path)
                or not isinstance(expected, str) or not DIGEST.fullmatch(expected)):
            raise ValueError(f"Pin a tracked result and its SHA-256 for: {name}")
        if sha256(object_bytes(source, commit, path)).hexdigest() != expected:
            raise ValueError(f"The exact release evidence differs from its SHA-256: {name}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("tag")
    parser.add_argument("commit")
    args = parser.parse_args()
    try:
        check_release(args.source, args.tag, args.commit)
    except (OSError, ValueError, TypeError, AttributeError, subprocess.SubprocessError) as error:
        parser.exit(1, f"Release gate: {error}\n")


if __name__ == "__main__":
    main()
