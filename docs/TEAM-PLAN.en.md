# Give several agents one plan

[По-русски](TEAM-PLAN.md)

Use a Team Plan when one result needs several reviewers or implementers. Studio sends separate tasks to one Service Node. An agent can take an independent task while you review work that affects shared files.

## Make a plan in Viewfinder Studio

1. Open **Setup → Service Node for team tasks and memory** on the machine that runs the queue. Start the service and [give each agent a separate role](SERVICE-NODE.en.md).
2. Open **Split work into team tasks**. Describe the outcome and add two to eight tasks. Name the files or folders each agent may edit, one path relative to the repository per line. Leave the paths blank for a research or review task.
3. Order tasks from prerequisite to follow-up. **Preview the plan** shows which tasks share a file or folder. Download the checked JSON if you will verify commits. **Send to the queue** stores the plan. Keep its ID to reopen it and see the latest task states.
4. Give each agent its task ID and a separate Git branch or worktree. Have it return the exact base and head commits, completed checks, and any unresolved findings.
5. Open the saved plan when the agent is done. Review its patch and tests, then open **Approve this task** and record what you checked. The approval appears in the plan and in native Task Orchestrator transition history. If the agent still holds the task, have it finish and release the claim before trying again.

One preview can contain tasks for a single repository. The ordering rules apply within that plan. Keep overlapping file changes in one plan and use your regular Git review and CI to merge them.

## Verify an agent's Git change

Use the JSON downloaded from the preview and the SHA‑256 displayed in the saved plan. The task references follow the preview order, starting at `task-1`. Run the command from the unpacked Studio directory. Set the four environment variables to the full plan SHA‑256, the agent's worktree path and its full base and head commit IDs.

~~~bash
python3 -B -m service_node.workflow_verify robot-system-team-plan.json \
  --task task-1 --plan-sha256 "$PLAN_SHA256" --repo "$AGENT_WORKTREE" \
  --base "$BASE_COMMIT" --head "$HEAD_COMMIT"
~~~

A clean scope check returns `accepted: true` and the changed paths. Code 2 lists edits outside the task scope, including the original path of a rename. Code 1 indicates an invalid input, unreadable repository, plan digest mismatch or broken ancestry. Also run the project's tests and review behavior before recording approval.

## What the test showed

In an Ubuntu QEMU guest, two worker roles started independent tasks while the queue held a third. An approval attempt during the first agent's claim was rejected. After release, Studio recorded the operator's evidence, and the dependent task could be claimed. The same saved plan opened after a reload. The rendered check covered 390 px in Russian and 1280 px in English.

A separate collaboration sent two different review tasks to Qwen3.8‑27B through Main and ZeroClaw with Qwen3‑4B on Vultr. Both returned the four expected facts. The replies took 47.193 and 16.568 seconds. The combined run took 47.372 seconds. These timings describe the assigned work on the selected nodes.

[Watch the workflow on the showcase](https://zoriyai.github.io/Robot-System/#studio-team-plan) · [Verification and environment](TEAM-PLAN-RESULTS.json)
