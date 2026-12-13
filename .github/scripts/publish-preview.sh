#!/usr/bin/env bash
set -euo pipefail

[[ "$GITHUB_REPOSITORY" == ZoriyAI/Robot-System && "$GITHUB_REF" == "refs/tags/$ROBOT_PREVIEW_TAG" ]]
prerelease=true
latest=false
if [[ "$ROBOT_PREVIEW_TAG" == "v0.2.0" ]]; then
  release_title="Robot-System 0.2.0"
  prerelease=false
  latest=true
else
  [[ "$ROBOT_PREVIEW_TAG" =~ ^v0\.2\.0-(preview|rc)\.([1-9][0-9]*)$ ]]
  channel=${BASH_REMATCH[1]}
  number=${BASH_REMATCH[2]}
  if [[ "$channel" == rc ]]; then
    release_title="Robot-System 0.2.0 Release Candidate $number"
  else
    release_title="Robot-System 0.2.0 Preview $number"
  fi
fi
[[ "$ROBOT_PREVIEW_COMMIT" =~ ^[a-f0-9]{40}$ ]]
python3 -B .github/scripts/release_channel.py . "$ROBOT_PREVIEW_TAG" "$ROBOT_PREVIEW_COMMIT"
[[ "$(gh api "repos/$GITHUB_REPOSITORY/commits/$ROBOT_PREVIEW_TAG" --jq .sha)" == "$ROBOT_PREVIEW_COMMIT" ]]

kit=$1
(cd "$kit" && sha256sum --check --strict SHA256SUMS)
jq -e --arg tag "$ROBOT_PREVIEW_TAG" --arg commit "$ROBOT_PREVIEW_COMMIT" '
  .tag == $tag and .source_commit == $commit and .test_result == "pass" and .accelerator == "tcg"
  and .archive_launch and .iso_install and .recovery_disk_unchanged
' "$kit/PREVIEW-VERIFICATION.json" >/dev/null
if [[ "$latest" == true ]]; then
  review=$(git show "$ROBOT_PREVIEW_COMMIT:docs/STABLE-RELEASE-ACCEPTANCE.json")
  reviewed_tag=$(jq -er '.candidate_tag' <<< "$review")
  gh release view "$reviewed_tag" --repo "$GITHUB_REPOSITORY" --json tagName,isDraft,isPrerelease,assets |
    jq -e --argjson review "$review" '
      .tagName == $review.candidate_tag and .isDraft == false and .isPrerelease == true and
      any(.assets[]; .name == "Viewfinder-Studio-linux-x86_64.zip" and .state == "uploaded" and
        .digest == ("sha256:" + $review.candidate_assets.studio_zip_sha256)) and
      any(.assets[]; .name == "Robot-X-x86_64.iso" and .state == "uploaded" and
        .digest == ("sha256:" + $review.candidate_assets.robot_x_iso_sha256))
    ' >/dev/null
fi

proof=$(mktemp "$RUNNER_TEMP/preview-release.XXXXXXXX")
if ! gh release view "$ROBOT_PREVIEW_TAG" --repo "$GITHUB_REPOSITORY" \
    --json tagName,assets,isPrerelease,isDraft > "$proof"; then
  gh release create "$ROBOT_PREVIEW_TAG" --repo "$GITHUB_REPOSITORY" --verify-tag --draft --prerelease="$prerelease" \
    --latest=false --title "$release_title" --notes-file "$kit/RELEASE-NOTES.md" "$kit"/*
  gh release view "$ROBOT_PREVIEW_TAG" --repo "$GITHUB_REPOSITORY" \
    --json tagName,assets,isPrerelease,isDraft > "$proof"
fi

verify_readback() {
  python3 -B - "$proof" "$kit" "$ROBOT_PREVIEW_TAG" "$1" "$prerelease" <<'PY'
from hashlib import file_digest
import json
from pathlib import Path
import sys

record, kit, tag, public, prerelease = sys.argv[1:]
release = json.loads(Path(record).read_text())
assert release["tagName"] == tag and release["isPrerelease"] is (prerelease == "true")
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
  gh release edit "$ROBOT_PREVIEW_TAG" --repo "$GITHUB_REPOSITORY" --draft=false --prerelease="$prerelease" --latest="$latest"
fi
gh release view "$ROBOT_PREVIEW_TAG" --repo "$GITHUB_REPOSITORY" \
  --json tagName,assets,isPrerelease,isDraft > "$proof"
verify_readback yes
if [[ "$latest" == true ]]; then
  [[ "$(gh api "repos/$GITHUB_REPOSITORY/releases/latest" --jq .tag_name)" == "$ROBOT_PREVIEW_TAG" ]]
fi
