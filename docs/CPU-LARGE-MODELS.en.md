# Two Q8_0 models in a 64 GiB CPU virtual machine

[Русский](CPU-LARGE-MODELS.md) · [Showcase charts](https://zoriyai.github.io/Robot-System/#large-cpu-models) · [Run data and answers](LARGE-CPU-MODEL-RESULTS.json)

## Conditions

Each model ran alone in a fresh Ubuntu guest configured with 64 GiB and six vCPUs. The host was an Intel Core i5‑13400F. llama.cpp b13171 ran on CPU with an 8,192-token context. The read-only share supplied the model files. The engine loaded the weights into RAM, with repacking and on-demand tensor reads disabled. Requests used temperature 0, seed 42, and up to 480 generated tokens. Both models received the same request to answer with reasoning mode disabled.

## Tasks

1. **Queue report in SQL.** Use the latest attempt of every request, including cases where an older attempt logged a higher sequence number. Run the query on three SQLite fixtures.
2. **RAM-constrained schedule.** Schedule eight dependent jobs across two workers with a 16 GiB budget. Check their start order, memory peak, finish time, and decisions to skip an eligible job that cannot fit.
3. **Incident analysis from logs.** Interpret four diagnostic excerpts covering an uncertain journal write, a verified boot followed by an API mismatch, an incomplete coding request, and a Model Server memory estimate.

## Results

| Model | Weight size, GiB | Peak RSS, GiB | Load to readiness, s | Median generation, tok/s | Exact checks |
| --- | ---: | ---: | ---: | ---: | ---: |
| Qwen3.8-27B Q8_0 | 27.05 | 28.76 | 280.24 | 1.34 | 9/13 |
| Flint 1.1 Q8_0 | 39.44 | 40.04 | 386.30 | 10.75 | 0/13 |

| Task | Model | Exact checks | First visible text, s | End-to-end, s | Generation, tok/s |
| --- | --- | ---: | ---: | ---: | ---: |
| Queue report in SQL | Qwen3.8-27B Q8_0 | 3/3 | 30.82 | 217.76 | 1.39 |
| Queue report in SQL | Flint 1.1 Q8_0 | 0/3 | — | 53.91 | 9.62 |
| RAM-constrained schedule | Qwen3.8-27B Q8_0 | 0/4 | 54.48 | 411.78 | 1.34 |
| RAM-constrained schedule | Flint 1.1 Q8_0 | 0/4 | — | 50.15 | 10.75 |
| Incident analysis from logs | Qwen3.8-27B Q8_0 | 6/6 | 68.22 | 128.04 | 1.22 |
| Incident analysis from logs | Flint 1.1 Q8_0 | 0/6 | — | 46.70 | 12.02 |

Qwen3.8‑27B answered the SQL and incident tasks correctly. On the schedule, it spent the 480-token allowance on prose and did not finish the JSON.

Flint 1.1 used all 480 tokens on reasoning and returned no visible answer on all three tasks. Time to first visible text is unavailable. The listed Flint speeds measure those generated tokens. This outcome applies to the stated limit.

Each task ran once per model. Generation speed includes all tokens counted in the llama.cpp decode timing. End-to-end time includes input processing and the wait for a response. RSS measures the engine process. Load time depends on the path serving the files. The results describe these three tasks on this machine. See the JSON for the output text and individual verdicts.

The initial attempt verified guest startup and file access. The b13171 binary refused the older `--no-mmap` flag. The repeat used `--load-mode none` and `--lazy-mode off`. The initial Flint run was held before guest launch by the host memory check. Retained temporary artifacts were moved to separate storage with hash verification.

## Reproduce

Create an Ubuntu guest with 64 GiB and six vCPUs. Download one of the pinned Q8_0 files in the guest or mount its directory read-only. Compare the SHA‑256 with the report. Use the [same llama.cpp release](https://github.com/ggml-org/llama.cpp/releases/tag/b13171).

```bash
./llama-server -m /path/to/model.gguf --alias bench-model --host 127.0.0.1 --port 8188 \
  -ngl 0 -c 8192 -t 6 -tb 6 -np 1 --jinja --load-mode none --lazy-mode off --no-repack --reasoning off
```

```bash
python3 -B docs/experiments/cpu-large-model-tasks.py --self-check
python3 -B docs/experiments/cpu-large-model-tasks.py --base http://127.0.0.1:8188 \
  --model bench-model --output model-results.json
```

- Qwen3.8-27B Q8_0 · [Pinned model revision and file](https://huggingface.co/unsloth/Qwen3.8-27B-GGUF/blob/4af51b3542f775b0a8e4b310bfb3f17e01c306c9/Qwen3.8-27B-Q8_0.gguf)
- Flint 1.1 Q8_0 · [Pinned model revision and file](https://huggingface.co/unsloth/flint-v1.1-GGUF/blob/3a53d35c54c9cc25c24d535df4d262e10ab04b33/flint-v1.1-Q8_0.gguf)

The SQL replay uses a shared clock sped up 32×. Both requests were measured in separate guests. [Replay GIF](assets/cpu-model-sql-replay.en.gif)

To render the replay yourself, use Pillow, FFmpeg, and Noto Sans. Create a new output directory and run the command below.

```bash
mkdir replay-output
python3 -B docs/experiments/render-cpu-model-replay.py docs/LARGE-CPU-MODEL-RESULTS.json replay-output
```

## Follow-up runs

[Showcase charts](https://zoriyai.github.io/Robot-System/#large-cpu-followups) · [Measurements, answers, and failures](LARGE-CPU-MODEL-FOLLOWUP-RESULTS.json)

### Qwen3.8‑27B · multi-token prediction

We enabled the draft head already present in the same GGUF and used the same guest configuration. The engine accepted 583 of 686 proposed tokens. Median generation increased from 1.34 to 2.70 tokens/s and peak RSS changed from 28.76 to 29.56 GiB. All three requests finished sooner. First visible text arrived later. The score remained 9/13.

| Task | Settings | Checks | First visible text, s | End-to-end, s | Generation, tok/s |
| --- | --- | ---: | ---: | ---: | ---: |
| Queue report SQL | Standard | 3/3 | 30.82 | 217.76 | 1.39 |
| Queue report SQL | MTP | 3/3 | 38.89 | 115.54 | 3.39 |
| RAM-constrained schedule | Standard | 0/4 | 54.48 | 411.78 | 1.34 |
| RAM-constrained schedule | MTP | 0/4 | 58.05 | 235.31 | 2.70 |
| Incident analysis | Standard | 6/6 | 68.22 | 128.04 | 1.22 |
| Incident analysis | MTP | 6/6 | 72.36 | 101.35 | 2.52 |

To reproduce, add `--spec-type draft-mtp --spec-draft-n-max 3` to the llama.cpp launch. Keep the same GGUF, output cap, and grader. [llama.cpp b13171 documentation](https://github.com/ggml-org/llama.cpp/blob/b13171/docs/speculative.md)

The first JSON-schema request returned HTTP 500 before generation. The engine rejected boolean `false` at `schedule.items.items`. The repaired schema omits that field.

The corrected request passed 0/4 checks, with valid JSON. It finished in 101.22 s.

### Flint 1.1 · 4,096-token cap

We compared two output caps with temperature 0, the same prompts, and an 8,192-token context. The only change was the grader’s `--max-tokens 4096` parameter. The publisher recommends at least 32,768 output tokens with different generation settings for hard problems. This experiment uses its stated context. [RecursiveSI model card](https://huggingface.co/RecursiveSI/flint-v1.1)

| Task | Settings | Checks | First visible text, s | End-to-end, s | Generation, tok/s |
| --- | --- | ---: | ---: | ---: | ---: |
| Queue report SQL | 480 | 0/3 | — | 53.91 | 9.62 |
| Queue report SQL | 4096 | 0/3 | — | 484.73 | 8.57 |
| RAM-constrained schedule | 480 | 0/4 | — | 50.15 | 10.75 |
| RAM-constrained schedule | 4096 | 0/4 | — | 436.13 | 9.52 |
| Incident analysis | 480 | 0/6 | — | 46.70 | 12.02 |
| Incident analysis | 4096 | 6/6 | 275.39 | 280.63 | 9.59 |

At the 4,096 cap, 1 of 3 requests produced visible text. The run passed 6 of 13 checks.

We also sent a live 480-token Flint request through Model Server. The proxy completed the HTTP transfer and the dashboard record identified the limit before reply. The record contains measurements and status.

Choose **OpenCode output limit** before exporting configuration. Actual OpenCode 1.19.0 sent 1,024 and 4,096 according to the dashboard selection to a controlled local HTTP fixture. Browser checks also verified both configuration formats.

### Flint 1.1 · separate reasoning budget for SQL

We kept the same prompt and 4,096-token output cap and added `reasoning_budget_tokens: 1024`. Flint began its visible reply in 129.04 s, finished in 142.44 s, and passed all three SQLite checks. The run without the separate reasoning budget reached 4,096 tokens in 484.73 s, before visible text. This result covers one SQL retry. [Request and result](LARGE-CPU-MODEL-FOLLOWUP-RESULTS.json)
