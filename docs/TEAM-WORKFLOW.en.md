# Work on one goal with a team

[Русский](TEAM-WORKFLOW.md) · [MCP Node](CLUSTER-MCP.en.md#mcp-node) · [Public roadmap](PUBLIC-ROADMAP.en.md)

Use a single parent task for the outcome. For example, “Add a status card for an MCP Node and demonstrate it on a phone.” Attach a versioned operating profile, the base commit, the target workflow and the evidence that will count as acceptance.

| Role | Work | Evidence |
| --- | --- | --- |
| Lead | Describes the result, breaks it into dependent tasks and assigns file ownership. | Parent ID, base commit, file scopes and validation plan. |
| Implementer | Opens one branch and worktree for the assigned task. | Commit and change summary tied to the task. |
| Verifier | Reviews the exact commit and runs the real workflow without writing to the implementer's branch. | Tool calls, test output, screenshots or failure reproduction. |
| Integrator | Sequences overlapping changes, confirms required checks and merges the reviewed proposal. | PR, merge commit and exact release check. |

Run independent scopes in parallel. A task that changes the API contract blocks dependent UI and client integration until its interface is ready. A shared migration, protocol schema or release manifest gets one owner per round. Separate worktrees keep checkouts and uncommitted files independent. Locks on a queue item coordinate who may take a task. Path ownership and PR checks govern what may be merged. [Git worktrees](https://git-scm.com/docs/git-worktree) · [Protected branches and required checks](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches)

Open a pull request from the assigned branch. Check that its files belong to the declared scope, rerun required checks after a new commit, and record the verified head. If parallel changes overlap, the integrator assigns an order or moves the shared change into a dependency. Require tests against the current target branch or a merge queue when the repository supports it. Give cloud researchers and reviewers read permissions by default. Give an implementer a separate credential that can push only within its approved scope. [GitHub MCP server read-only mode](https://github.com/github/github-mcp-server#read-only-mode)

The MCP Node serves the approved instructions and skills now. Automatic graph execution, workspace assignment and wakeup receipts for a multi-node team are staged in the cluster roadmap. On the first live team run, compare total time, manual handoffs and rework with the same task handled in one session.
