# How we choose what to build

[Русский](PROBLEM-DRIVEN.ru.md) · [Report a problem](https://github.com/ZoriyAI/Robot-System/issues/new?template=user-problem.yml) · [Public roadmap](PUBLIC-ROADMAP.en.md) · [Weekly status](../monitoring/status.md)

Robot-System adds capabilities that solve a documented user problem. A clear recovery step, a better error, or a small example can be the complete fix.

## From a report to a verified fix

1. **Describe the failed task.** Who was trying to do what, on which version and environment? What happened, and what would let them finish?
2. **Check the evidence.** A reproduced project failure or a direct report with reproducible steps can justify a corrective fix. For a new general-purpose capability, look for two independent user reports and show how the existing product can address them. Ideas, anonymous estimates and model suggestions stay in exploration until there is evidence.
3. **Pick the smallest remedy.** Try a clearer instruction, an earlier check, or a safer default. Spell out which part of a broad request this release covers.
4. **Agree how to test it.** Examples include a first-time visitor completing setup without help or a saved model responding after a failed change. Report the environment, numerator, denominator, and failures.
5. **Check the result after shipping.** Link the issue and the verification from the PR and changelog. Use a GitHub closing keyword only when its original acceptance criteria are met. If the evidence covers one configuration, keep the wider issue open.

Use the [User Problem form](https://github.com/ZoriyAI/Robot-System/issues/new?template=user-problem.yml) when you got stuck. Use the [proposal form](https://github.com/ZoriyAI/Robot-System/issues/new?template=proposal.yml) to describe a possible solution and link its underlying report.

## What we review each week

| Metric | Count it this way | Working target |
| --- | --- | --- |
| Independent first launch | Completed unaided reports / all recorded independent attempts, with platform and release | At least 70% after a sample exists |
| Documented recovery | Cases with observed readback / applicable cases attempted, by workflow | All named core cases |
| High-priority problems | Open issues carrying `user-problem-high`, with age and owner decision | Three or fewer active |
| Changes tied to a problem | Applicable merged PRs linking an issue or named reproduction / applicable merged PRs | At least 80% |
| Rejected model actions | Forbidden actions executed / forbidden cases exercised | Zero executions in the named suite |
| Readable training results | Complete receipts with duration, peak RSS and evaluation / completed training runs sampled | Every sampled completed run |
| Smallest fixes | Resolved problems fixed with docs, preflight, or errors / resolved user problems | At least 40% once the sample is useful |

Record numerator and denominator. Leave a metric unknown when the denominator or the reporting population is unavailable. Internal CI, local lab runs and outside reports are separate populations. Choose one or two outcomes for the next month from the observed gaps and compare them with the baseline at each weekly review.

## Local review

The local agent can draft a summary from reports and test evidence. Ask it to state the blocked task in the user's words, point to evidence, and propose one small test. Maintainers check the draft before it becomes a public claim or changes the roadmap. Start a local run with `python3 -B project_watch.py --review`. The review uses the optional resident model and saves a dated report under `.runs/project-watch/`. Keep private report contents, credentials and full logs out of public summaries.
