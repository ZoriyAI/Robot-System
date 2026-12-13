#!/bin/bash
set -euo pipefail

repository="repos/${GITHUB_REPOSITORY:?}"
source_commit="${ROBOT_PREVIEW_COMMIT:?}"
tag="${ROBOT_PREVIEW_TAG:?}"

record() {
  printf '%s\n' "$1" >> "${GITHUB_STEP_SUMMARY:?}"
}

gh release view "$tag" --repo "$GITHUB_REPOSITORY" --json isDraft | jq -e '.isDraft == false' >/dev/null
main_commit=$(gh api "$repository/commits/main" --jq .sha)
if [[ "$main_commit" != "$source_commit" ]]; then
  record "Pages dispatch skipped because main advanced beyond $tag."
  exit 0
fi

run_id=$(gh api --method POST -H 'X-GitHub-Api-Version: 2026-03-10' \
  "$repository/actions/workflows/pages.yml/dispatches" -f ref=main -F return_run_details=true --jq .workflow_run_id)
[[ "$run_id" =~ ^[1-9][0-9]*$ ]]
run_path="$repository/actions/runs/$run_id"
record "Pages publication: https://github.com/$GITHUB_REPOSITORY/actions/runs/$run_id"

for expected_attempt in 1 2; do
  deadline=$((SECONDS + 660))
  details=''
  while (( SECONDS < deadline )); do
    if details=$(gh api "$run_path"); then
      actual_commit=$(jq -er '.head_sha' <<< "$details")
      if [[ "$actual_commit" != "$source_commit" ]]; then
        record "Pages run $run_id checked out a newer main commit. No deployment was confirmed for $tag."
        exit 0
      fi
      if jq -e --argjson expected "$expected_attempt" \
        '.run_attempt >= $expected and .status == "completed"' <<< "$details" >/dev/null; then
        break
      fi
    fi
    sleep 10
  done
  if [[ -z "$details" ]] || ! jq -e --argjson expected "$expected_attempt" \
    '.run_attempt >= $expected and .status == "completed"' <<< "$details" >/dev/null; then
    echo "Pages run $run_id did not complete in the allowed time." >&2
    exit 1
  fi
  attempt=$(jq -er .run_attempt <<< "$details")
  steps=$(gh api "$run_path/attempts/$attempt/jobs")
  deploy=$(jq -r '[.jobs[].steps[] | select(.name == "Deploy the public demo") | .conclusion] | first // "missing"' <<< "$steps")
  if [[ "$deploy" == success ]] && jq -e '.conclusion == "success"' <<< "$details" >/dev/null; then
    record "Pages deployed $tag from $source_commit on attempt $attempt."
    exit 0
  fi
  if [[ "$deploy" == failure && "$attempt" == 1 && "$expected_attempt" == 1 ]] &&
     [[ "$(gh api "$repository/commits/main" --jq .sha)" == "$source_commit" ]]; then
    record "Pages deployment failed on its first attempt. Retrying the same run."
    gh api --method POST "$run_path/rerun-failed-jobs"
  else
    echo "Pages run $run_id did not publish $tag. Deploy step result: $deploy." >&2
    exit 1
  fi
done
