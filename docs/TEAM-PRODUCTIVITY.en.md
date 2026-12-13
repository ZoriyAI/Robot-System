# Measure how quickly the team finishes two tasks

[Русский](TEAM-PRODUCTIVITY.md) · [Agent Node](AGENT-NODE.en.md) · [Raw results](TEAM-PRODUCTIVITY-RESULTS.json)

A local Qwen3.8‑27B on the home CPU Node and ZeroClaw with Qwen3‑4B on the existing Vultr CPU Node reviewed two independent project questions. Each mode used the same models, task text and four expected facts per answer. Three paired runs alternated the starting order.

| Pair | Worked one at a time | Worked in parallel | Verified answers |
| --- | ---: | ---: | ---: |
| 1 | 69.400 s | 30.477 s | 4/4 |
| 2 | 52.692 s | 31.427 s | 4/4 |
| 3 | 52.823 s | 30.524 s | 4/4 |
| **Median** | **52.823 s** | **30.524 s** | **12/12** |

Median completion time for the pair fell **42.21%**. The measured team throughput for these tasks reached **1.73×** the sequential run. Each answer matched all four facts.

The timer covered claiming each task through Team MCP, starting it, reading it, running the selected model and releasing the claim after a lease check. The operator submitted tasks before the clock started. These measurements describe two short reviews and their coordination. This run returned no comparable token counts. The report retains individual agent times and all six mode timings.
