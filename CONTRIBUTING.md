# Contributing to Robot-System

[По-русски](docs/CONTRIBUTING.ru.md)

Issues, pull requests, and documentation changes are welcome in either English or Russian.

1. Read the [architecture](docs/ARCHITECTURE.en.md) and choose the affected workflow in the user guide.
2. [Report the user problem](https://github.com/ZoriyAI/Robot-System/issues/new?template=user-problem.yml) with the first step that failed and the smallest reproduction. For a proposal, link that report and say how a user would verify the fix.
3. Work from main and submit a pull request. Include a concise rationale, reproduction commands, and a description of the actual checks you ran.
4. For changes to the kernel or guest execution, attach redacted evidence from QEMU. For benchmark changes, record the model revision, vCPUs, RAM, elapsed time, peak RSS, and evaluation split.

Keep VM images, model weights, credentials and raw machine logs outside tracked files. Updates to the project are covered by its [noncommercial source license](LICENSE). Give provenance and terms when adding third-party material.

## First pull request

Fork Robot-System on GitHub. In these commands replace `YOUR_ACCOUNT` with the name of your fork. The separate working directory gives your patch its own branch and leaves your existing checkout available.

~~~bash
git clone https://github.com/YOUR_ACCOUNT/Robot-System.git
cd Robot-System
git remote add upstream https://github.com/ZoriyAI/Robot-System.git
git fetch upstream main
git worktree add -b docs/clarify-setup ../robot-system-clarify-setup upstream/main
cd ../robot-system-clarify-setup
git status --short --branch
~~~

Edit the file, review the patch, and run the checks for the affected workflow. This example stages one English guide. Include the Russian counterpart when the change affects both languages.

~~~bash
git diff --check
git add docs/QUICKSTART.en.md
git diff --cached --check
git diff --cached --stat
git commit -m "Clarify the first Robot X launch"
git push -u origin HEAD
~~~

Open a pull request from your branch into `ZoriyAI/Robot-System:main`. Use the PR template to link the problem and give your verification commands. If GitHub asks you to update the branch, fetch and merge `upstream/main` in the worktree, resolve any conflicts, then repeat the affected checks. [Git worktree](https://git-scm.com/docs/git-worktree)

## Inspect a failed Actions run

Open the failed check under the pull request and find its first failing step. Save the link to the original run, its attempt number, the first useful error, and the source commit printed by the build. A pull request can report the branch head in its run metadata and check out GitHub’s test merge commit. For a tag build, compare the receipt’s `source_commit` with the commit the tag resolves to.

~~~bash
robot_run=REPLACE_WITH_RUN_ID
robot_attempt=1
robot_evidence=$(mktemp -d)
gh run view "$robot_run" -R ZoriyAI/Robot-System --json attempt,headSha,headBranch,url
gh run view "$robot_run" -R ZoriyAI/Robot-System --attempt "$robot_attempt" --log-failed > "$robot_evidence/failed.log"
~~~

Review the log before sharing and include a short excerpt with private paths and credentials removed. A maintainer can use **Re-run failed jobs** for a transient problem. GitHub keeps the ref and commit from the original event on a rerun. A source correction needs a new commit and its own check. [GitHub Actions reruns](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/re-run-workflows-and-jobs)

## Reverse a merged change

Open a new PR to undo a change. Use the merged PR’s **Revert** button when available. For a single ordinary commit, `git revert COMMIT_SHA` on a fresh branch creates a new commit that reverses it. Run the affected checks again and link the old PR in the revert. Keep public releases and tags available for users reproducing the earlier state. [Git revert](https://git-scm.com/docs/git-revert) · [Release process](docs/RELEASING.en.md)

[Code of conduct](CODE_OF_CONDUCT.md) · [Security reporting](SECURITY.md) · [Release process](docs/RELEASING.en.md)

[How we choose fixes](docs/PROBLEM-DRIVEN.md) · [Weekly status](monitoring/status.md)
