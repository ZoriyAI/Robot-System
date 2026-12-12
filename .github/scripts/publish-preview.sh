#!/usr/bin/env bash
set -euo pipefail

[[ "$GITHUB_REPOSITORY" == ZoriyAI/Robot-System && "$GITHUB_REF" == "refs/tags/$ROBOT_PREVIEW_TAG" ]]
[[ "$ROBOT_PREVIEW_TAG" =~ ^v0\.2\.0-(preview|rc)\.([1-9][0-9]*)$ ]]
channel=${BASH_REMATCH[1]}
number=${BASH_REMATCH[2]}
if [[ "$channel" == rc ]]; then
  release_title="Robot-System 0.2.0 Release Candidate $number"
else
  release_title="Robot-System 0.2.0 Preview $number"
fi
[[ "$ROBOT_PREVIEW_COMMIT" =~ ^[a-f0-9]{40}$ ]]
[[ "$(gh api "repos/$GITHUB_REPOSITORY/commits/$ROBOT_PREVIEW_TAG" --jq .sha)" == "$ROBOT_PREVIEW_COMMIT" ]]

kit=$1
(cd "$kit" && sha256sum --check --strict SHA256SUMS)
jq -e --arg tag "$ROBOT_PREVIEW_TAG" --arg commit "$ROBOT_PREVIEW_COMMIT" '
  .tag == $tag and .source_commit == $commit and .test_result == "pass" and .accelerator == "tcg"
  and .archive_launch and .iso_install and .recovery_disk_unchanged
' "$kit/PREVIEW-VERIFICATION.json" >/dev/null

proof=$(mktemp "$RUNNER_TEMP/preview-release.XXXXXXXX")
if ! gh release view "$ROBOT_PREVIEW_TAG" --repo "$GITHUB_REPOSITORY" \
    --json tagName,assets,isPrerelease,isDraft > "$proof"; then
  gh release create "$ROBOT_PREVIEW_TAG" --repo "$GITHUB_REPOSITORY" --verify-tag --draft --prerelease \
    --latest=false --title "$release_title" --notes-file "$kit/RELEASE-NOTES.md" "$kit"/*
  gh release view "$ROBOT_PREVIEW_TAG" --repo "$GITHUB_REPOSITORY" \
    --json tagName,assets,isPrerelease,isDraft > "$proof"
fi

verify_readback() {
  python3 -B - "$proof" "$kit" "$ROBOT_PREVIEW_TAG" "$1" <<'PY'
from hashlib import file_digest
import json
from pathlib import Path
import sys

record, kit, tag, public = sys.argv[1:]
release = json.loads(Path(record).read_text())
assert release["tagName"] == tag and release["isPrerelease"] is True
if public == "yes":
    assert release["isDraft"] is False
actual = {file["name"]: file["digest"] for file in release["assets"] if file["state"] == "uploaded"}
expected = {}
for item in Path(kit).iterdir():
    with item.open("rb") as stream:
        expected[item.name] = "sha256:" + file_digest(stream, "sha256").hexdigest()
if actual != expected:
    raise SystemExit("This release contains different assets. Existing files were preserved.")
print(f"Verified {len(expected)} published or staged digests for {tag}.")
PY
}

verify_readback staged
if jq -e '.isDraft' "$proof" >/dev/null; then
  gh release edit "$ROBOT_PREVIEW_TAG" --repo "$GITHUB_REPOSITORY" --draft=false --prerelease --latest=false
fi
gh release view "$ROBOT_PREVIEW_TAG" --repo "$GITHUB_REPOSITORY" \
  --json tagName,assets,isPrerelease,isDraft > "$proof"
verify_readback yes
