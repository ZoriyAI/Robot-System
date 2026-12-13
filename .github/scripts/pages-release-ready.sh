#!/bin/bash
set -euo pipefail

tag=$(jq -er '.releases[-1].tag | select(test("^v[0-9]+\\.[0-9]+\\.[0-9]+(-(preview|rc)\\.[0-9]+)?$"))' docs/RELEASE-PERFORMANCE.json)
manifest=$(mktemp "${RUNNER_TEMP}/pages-release.XXXXXXXX")
status=$(curl --silent --show-error --retry 3 --connect-timeout 10 --max-time 25 \
  --output "$manifest" --write-out '%{http_code}' \
  -H "Authorization: Bearer ${GH_TOKEN}" -H 'Accept: application/vnd.github+json' \
  "https://api.github.com/repos/${GITHUB_REPOSITORY}/releases/tags/${tag}")
case "$status" in
  200)
    if jq -e --arg tag "$tag" '
      .tag_name == $tag and .draft == false and .prerelease == ($tag | contains("-")) and
      ([.assets[] | select(.state == "uploaded").name] |
       contains(["Viewfinder-Studio-linux-x86_64.zip", "Robot-X-x86_64.iso"]))
    ' "$manifest" >/dev/null; then
      echo 'ready=true' >> "$GITHUB_OUTPUT"
      exit 0
    fi
    ;;
  404) ;;
  *) echo "GitHub release check failed with HTTP $status" >&2; exit 1 ;;
esac
echo "Showcase deploy waits for the public Studio ZIP and Robot X ISO in $tag."
echo 'ready=false' >> "$GITHUB_OUTPUT"
