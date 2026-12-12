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
