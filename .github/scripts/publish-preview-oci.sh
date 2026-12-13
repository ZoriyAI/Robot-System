#!/usr/bin/env bash
set -euo pipefail

[[ "$GITHUB_REPOSITORY" == ZoriyAI/Robot-System && "$GITHUB_REF" == "refs/tags/$ROBOT_PREVIEW_TAG" ]]
[[ "$ROBOT_PREVIEW_TAG" =~ ^v0\.2\.0(-(preview|rc)\.[1-9][0-9]*)?$ && "$ROBOT_PREVIEW_COMMIT" =~ ^[a-f0-9]{40}$ ]]
[[ "$(gh api "repos/$GITHUB_REPOSITORY/commits/$ROBOT_PREVIEW_TAG" --jq .sha)" == "$ROBOT_PREVIEW_COMMIT" ]]
bundle=$(mktemp -d "$RUNNER_TEMP/preview-oci.XXXXXXXX")
archive="$bundle/release"
image="ghcr.io/zoriyai/robot-system:$ROBOT_PREVIEW_TAG"
auth=$(mktemp -d "$RUNNER_TEMP/oci-auth.XXXXXXXX")
anonymous=$(mktemp -d "$RUNNER_TEMP/oci-anonymous.XXXXXXXX")
files=(Viewfinder-Studio-linux-x86_64.zip Robot-X-x86_64.iso PREVIEW-VERIFICATION.json Robot-System.cdx.json)
mkdir "$archive"
gh release view "$ROBOT_PREVIEW_TAG" --repo "$GITHUB_REPOSITORY" --json isDraft,isPrerelease,tagName,assets > "$bundle/release.json"
patterns=()
for file in "${files[@]}" SHA256SUMS; do
  patterns+=(--pattern "$file")
done
gh release download "$ROBOT_PREVIEW_TAG" --repo "$GITHUB_REPOSITORY" --dir "$archive" "${patterns[@]}"
PYTHONPATH="$(dirname -- "${BASH_SOURCE[0]}")" python3 -B - "$bundle/release.json" "$archive" "${files[@]}" <<'PY'
from hashlib import file_digest
import json
import os
from pathlib import Path
import sys

from release_channel import verify_published_metadata

metadata, folder, *names = sys.argv[1:]
release = json.loads(Path(metadata).read_text())
verify_published_metadata(os.environ["ROBOT_PREVIEW_TAG"], release)
assets = {asset["name"]: asset["digest"] for asset in release["assets"] if asset["state"] == "uploaded"}
root = Path(folder)
sums = root / "SHA256SUMS"
checks = {}
for line in sums.read_text().splitlines():
    digest, name = line.split(maxsplit=1)
    name = name.removeprefix("*").removeprefix("./")
    if name in checks:
        raise ValueError(f"Repeated release checksum: {name}")
    checks[name] = digest
for name in (*names, "SHA256SUMS"):
    with (root / name).open("rb") as stream:
        actual = file_digest(stream, "sha256").hexdigest()
    if assets.get(name) != f"sha256:{actual}" or (name != "SHA256SUMS" and checks.get(name) != actual):
        raise ValueError(f"Release bytes differ from published digests: {name}")
sums.rename(root / "RELEASE-SHA256SUMS")
sums.write_text("".join(f"{checks[name]}  {name}\n" for name in names))
PY
jq -e --arg commit "$ROBOT_PREVIEW_COMMIT" '.source_commit == $commit and .test_result == "pass"' \
  "$archive/PREVIEW-VERIFICATION.json" >/dev/null

verify_image() {
  local reference=$1 extracted container
  extracted=$(mktemp -d "$RUNNER_TEMP/oci-extract.XXXXXXXX")
  container=$(docker create --entrypoint /distribution-only "$reference")
  docker cp "$container:/release/." "$extracted/"
  (cd "$extracted" && sha256sum --check --strict SHA256SUMS)
  diff --brief --recursive "$archive" "$extracted"
}

if ! docker --config "$anonymous" manifest inspect "$image" > "$bundle/manifest.before.json"; then
  printf '%s' "$GH_TOKEN" | docker --config "$auth" login ghcr.io --username "$GITHUB_ACTOR" --password-stdin
  if docker --config "$auth" manifest inspect "$image" > "$bundle/manifest.authenticated.json"; then
    echo 'The OCI tag already exists and is inaccessible anonymously.' >&2
    exit 1
  fi
  printf 'FROM scratch\nCOPY release/ /release/\n' > "$bundle/Dockerfile"
  docker --config "$auth" build --network none --tag "$image" \
    --label "org.opencontainers.image.source=$GITHUB_SERVER_URL/$GITHUB_REPOSITORY" \
    --label "org.opencontainers.image.url=$GITHUB_SERVER_URL/$GITHUB_REPOSITORY/releases/tag/$ROBOT_PREVIEW_TAG" \
    --label "org.opencontainers.image.revision=$ROBOT_PREVIEW_COMMIT" \
    --label "org.opencontainers.image.version=$ROBOT_PREVIEW_TAG" \
    --label 'org.opencontainers.image.title=Robot-System release distribution' \
    --label 'org.opencontainers.image.description=Studio ZIP, bootable Robot X ISO and checksums for extraction' \
    --label 'org.opencontainers.image.licenses=LicenseRef-Robot-System-Noncommercial' "$bundle"
  verify_image "$image"
  docker --config "$auth" push "$image"
fi

docker --config "$anonymous" manifest inspect "$image" > "$bundle/manifest.anonymous.json"
docker --config "$anonymous" pull "$image"
verify_image "$image"
digest=$(docker image inspect "$image" --format '{{index .RepoDigests 0}}')
[[ "$digest" =~ ^ghcr\.io/zoriyai/robot-system@sha256:[a-f0-9]{64}$ ]]
jq -n --arg tag "$ROBOT_PREVIEW_TAG" --arg commit "$ROBOT_PREVIEW_COMMIT" --arg digest "$digest" \
  '{tag:$tag,source_commit:$commit,digest:$digest,anonymous_pull:true,release_asset_checksums_match:true}' \
  > "$RUNNER_TEMP/preview-oci-verification.json"
printf 'Verified an anonymous OCI pull and extraction: `%s`\n' "$digest" >> "$GITHUB_STEP_SUMMARY"
