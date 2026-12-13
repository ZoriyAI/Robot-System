---
name: github-review
description: Verify GitHub Actions for the assigned pull request and exact commit through Team MCP.
---

# GitHub review

1. Read the assigned pull request number and the full commit SHA before requesting evidence. The Service Node operator chooses the public repository and workflow file.
2. Call `github_checks_read` once with `pull_request` and `expected_head`. In a ZeroClaw review assigned to one pull request, call `team__read_github_review_checks`.
3. Compare `head_sha` with the assigned commit. If the state is `head_changed`, send both commits back to the operator and wait for a new assignment. For `no_run` or an unavailable source, state exactly what could be confirmed.
4. For `reported`, record the workflow run ID, attempt and results. `scope: commit` identifies checks for the exact commit from the matching repository and branch. `scope: pull_request` means GitHub also linked the run to the requested pull request. Report waiting, skipped and failed jobs as returned.
5. Leave the review decision to the operator. Any implementation or publication needs its own approved task assignment.
