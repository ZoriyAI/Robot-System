# Check the current commit before reviewing a pull request

[Русский](GITHUB-EVIDENCE.md) · [Team MCP](TEAM-MCP.en.md) · [Service Node](SERVICE-NODE.en.md)

Use this workflow when agents prepare changes in GitHub and you want to see which checks ran on the exact commit they reviewed. Viewfinder Studio and Team MCP read the same public repository. They show the commit, the workflow attempt and the results recorded by GitHub.

## Connect a public repository

1. In **Setup → Service Node**, open **GitHub checks for a pull request**.
2. Enter the repository as `owner/repository`. Enter the name of a workflow in its `.github/workflows` directory. Robot-System uses `source-check.yml`.
3. Enable **Allow this team to read the checks** and save. The Service Node uses anonymous HTTPS requests to the public GitHub API. It stores the repository and workflow names locally. GitHub applies its public API limits to the machine that reads the checks.
4. Enter the pull request number. If the task names a commit, also enter its 40-character SHA. Click **Read GitHub checks** and compare the shown commit with your review assignment.

If the head changed, Studio displays both commits and clears the old results. When GitHub links a run to the exact commit and branch but sends no explicit pull request link, Studio shows that association. Use the linked run to inspect the full logs in GitHub. Your project still uses its own review and merge rules.

## Give an agent the same evidence

The managed MCP profile revision 4 includes the [GitHub review skill](../.opencode/skills/github-review/SKILL.md). Use the **Viewer** connection from [Team MCP](TEAM-MCP.en.md) and call `github_checks_read` with the pull request number and the full expected SHA. The team role reads the configured repository and receives commit and workflow evidence. Saving the source happens in Studio under operator access.

An Agent Node in read-only tool mode can use the same tool. For one assigned ZeroClaw review, run the existing [Team MCP bot adapter](../model_server/team_mcp_bot.py) with its viewer endpoint, its private token file, and the following arguments for the task.

~~~sh
--github-pr 156 --expected-head 8b959c2a092cbeeda0466de38377bdb314e835b8
~~~

The live test matched four successful jobs from PR #156 and showed the previous commit as changed. The viewer request to a worker-only route was denied. ZeroClaw on Vultr used that read-only tool once and returned the matching commit and four successful checks in 59.613 seconds. The scoped MCP read took 3.718 seconds. Its JSON was about 1 KiB. The four upstream GitHub documents totaled about 59 KiB with the same JSON serialization. [Verification and exact byte counts](GITHUB-EVIDENCE-RESULTS.json) · [GitHub Actions API](https://docs.github.com/en/rest/actions/workflow-runs#list-workflow-runs-for-a-workflow)
