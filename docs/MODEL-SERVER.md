# Run Model Server

[На русском](MODEL-SERVER.ru.md) · [Documentation](README.md) · [Measured performance and candidate models](MODEL-SERVER-DESIGN.md)

The pinned Qwen2.5-0.5B Training VM adapter can be checked and exported to one GGUF for Model Server. [Export guide and tested example](ADAPTER-EXPORT.en.md)

The **Model Server** profile uses Ubuntu 24.04 x86‑64 and the bundled installation recipe for the CPU build of llama.cpp. Start with **32 GiB of VM RAM**. Use 64 GiB when you want more room for larger weights and context. GGUF files stay on the virtual disk between runs. One model serves requests at a time. OpenCode runs its project tools on your computer.

Choose this workflow when your model is already trained and you want it to answer requests. For an initial check, run a small model in QEMU and connect OpenCode. You can try a different model from the same library once that route works. [User guide](USER-GUIDE.en.md#model-server)

[![Model Server checking disk space and estimated RAM before importing a split Hugging Face model](assets/model-server-import.png)](assets/model-server-import-preview.gif)

A separate llama.cpp b13171 experiment compared Qwen3.8‑27B and Flint 1.1 in 64 GiB guests. It records response times, peak memory, and results on three tasks. [Measurements and settings](CPU-LARGE-MODELS.en.md)

## Try it on your computer

1. Open Viewfinder Studio from the [Studio ZIP on Releases](https://github.com/ZoriyAI/Robot-System/releases) or an equivalent source checkout using `./start-studio.sh`.
2. In **Setup → Model Server**, select a new VM and set the RAM, vCPU count, and virtual disk capacity. A first run can use 32 GiB, 4 vCPUs and a 96 GiB sparse disk. The computer needs the VM RAM plus an 8 GiB reserve. Leave room on the physical disk for the files you will actually store.
3. Use **Download and verify Ubuntu** under the training VM settings or supply an Ubuntu 24.04 minimal amd64 cloud image with the matching `SHA256SUMS` and `SHA256SUMS.gpg` alongside it.
4. Select **Start Model Server**. The installer creates a new disk in `.runs/`, installs llama.cpp and its required libraries inside Ubuntu, and checks the guest SSH host key through the VM's boot channel.
5. Select **Open model library** in the resulting job. This opens the dashboard through the local SSH tunnel. Keep the Studio job running during use. Resume the same saved VM to reuse its library.

The terminal entry point starts the same service. The local route uses QEMU/KVM, `qemu-img`, `xorriso`, `gpgv` for the signed Ubuntu image, and the OpenSSH client tools.

```bash
python3 -B install.py model-server --ram-gib 32 --vcpus 4 --disk-gib 96 --run --open
```

To use a different verified Ubuntu image, add `--ubuntu-image /path/to/noble-minimal-cloudimg-amd64.img`. Use `--resume .runs/model-server-YYYYMMDDTHHMMSSffffffZ --open` to reopen the previously printed run path.

To prepare a Workstation VM with NAT or bridged networking, use the [Workstation profile](MODEL-CLUSTER.en.md#prepare-workstation-guests).

## Set up a rented Ubuntu VM

1. Choose Ubuntu 24.04 x86‑64, at least 32 GiB of memory and enough SSD space for your model library. Enable key-based SSH through your provider.
2. In the **VM**, obtain this source checkout and run the guest installer. The same command can use `--engine-archive` with a local copy of the exact [pinned llama.cpp CPU archive](https://github.com/ggml-org/llama.cpp/releases/tag/b13171). Guest setup verifies its SHA‑256 before unpacking.

```bash
git clone https://github.com/ZoriyAI/Robot-System.git
cd Robot-System
sudo python3 -B install.py model-server --guest-install
```

For a dedicated 16 GiB guest running a small CPU model, add `--compact-guest` to the install command. Run the model memory check with your intended context before activation. Follow the [outbound connection guide](MODEL-CLUSTER.en.md#connect-a-node-by-ip-from-main) to attach it to Main.

### Use a provider image without an ISO

Create an Ubuntu 24.04 x86-64 VM from your provider's image. Use its console to verify the host key. If the provider has a **user data** field, generate a cloud-init recipe with the exact release tag and Linux Studio ZIP SHA-256. Obtain the hash from that release's `SHA256SUMS`.

```bash
python3 -B -m model_server.cloud_seed YOUR_RELEASE_TAG YOUR_ZIP_SHA256 --compact-guest > robot-system-user-data.yaml
```

Paste the recipe before the first boot. Put your public SSH key in the provider's SSH-key setting. The recipe downloads the release, verifies the archive and runs the guest installer. After boot, check `cloud-init status --wait` and `systemctl is-active robot-model-dashboard.service`. If user data is unavailable, use the SSH installation earlier in this section. Continue in the [Main panel](MODEL-CLUSTER.en.md#add-a-node-from-the-main-panel).

On an installed guest, `--compute auto` can use the pinned CUDA runtime when an NVIDIA device is available and the runtime detects it. Model activation checks free VRAM for the weights, context cache and working memory. Auto can use CPU when available VRAM is too small. Use `--compute gpu` to require CUDA or `--compute cpu` to select CPU. [Pinned llama.cpp builds](https://github.com/ggml-org/llama.cpp/releases/tag/b13171)

3. In the provider console, run `sudo ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub` to get the authoritative host fingerprint. Match it when adding the VM's host key to your SSH known hosts. Use the provider console or a verified SSH session to read the dashboard key with `sudo cat /var/lib/robot-model-server/admin.key`.
4. On your computer, open the SSH tunnel to the guest, then visit `http://127.0.0.1:18788` and enter the dashboard key. Keep the SSH process running. The dashboard and inference service listen on guest loopback. [OpenSSH forwarding options](https://man.openbsd.org/ssh#L)

```bash
ssh -o StrictHostKeyChecking=yes -o ExitOnForwardFailure=yes -NT \
  -L 127.0.0.1:18788:127.0.0.1:8788 ubuntu@YOUR_VM
```

## Store and activate a GGUF

1. Open **Add a model**. In **Catalog**, choose a pinned GGUF such as **Qwen3 4B Instruct**. In **Paste a link**, paste a public Hugging Face model page or the link to a GGUF file and select **Check link**. Pick a quantization if several are listed. The dashboard groups all parts of a split model. In **Upload a file**, choose a single GGUF on your computer. You can edit its API model ID and supply a SHA‑256 from its publisher.
2. Read **Before adding**. Disk space includes the full download plus a 256 MiB margin. The RAM estimate uses the context under **Performance settings** and shows the runtime budget available at the time of the check. The guest can store a larger model for later when disk space is sufficient. Select **Add to library** to start the transfer.
3. Open **Model library** after import and choose **Activate**. The VM checks RAM again, stops the previous engine after its in-flight request, and verifies a visible streaming answer before advertising the new model. Use **Prepare connection** to export the active model to OpenCode.
4. **Stop model** frees the engine's active working memory. Close the Studio job or shut down the rented VM to end the session. Restart the same VM to reuse the library.

Hugging Face links support public repositories and their `tree`, `blob`, and `resolve` pages. For a split model, paste a link to any of its parts. The server resolves the link to a commit, checks the exact size and SHA‑256 for every file, and commits the full entry to the library. For a restricted model, download an authorized standalone GGUF through your account and upload that file. A stopped or interrupted transfer can be retried from the panel.

[Live import recording](assets/model-server-import-preview.gif) · [Mobile view](assets/model-server-import-mobile.png) · [32 GiB QEMU/KVM test receipt](MODEL-IMPORT-RESULTS.json)

To update an existing Model Server VM, transfer the chosen release source into that guest. From the new release directory **inside the VM**, stop the two guest services with `sudo systemctl stop robot-model-dashboard.service robot-model-engine.service`, then rerun `sudo python3 -B install.py model-server --guest-install`. Keep `--compact-guest` for a 16 GiB guest. Reopen the panel through the same SSH tunnel. The model library and access keys stay under `/var/lib/robot-model-server`.

### Compare memory before downloading

1. In **Paste a link**, check a public Hugging Face link and select the GGUF variant you want. **Disk** shows how much space the download needs and how much is free on the VM. For a model with multiple parts the check counts all of them.
2. Follow **Change the context and cache**. Start with the context your task actually needs. Compare F16 and Q8. For a supported layout the panel shows the estimated context cache. For other layouts it labels a general context allowance.
3. Compare **Estimated RAM** with your current runtime budget. If RAM is tight, try a shorter context. If space on disk is short, use a smaller variant or allocate more disk space before adding it. A model that fits on disk can be stored for later. Activation checks memory again and restricts the guest to one active model.

If the estimate exceeds the current budget, the panel suggests the largest smaller context that fits the same estimate when one is available. Enter that number in **Performance settings** and check again. The suggestion uses the current VM budget. An active model can change the amount of available memory, so activation checks again before loading.

A 390 px dashboard test used real Hugging Face metadata and a supplied 23 GiB budget. For Qwen3‑30B‑A3B Q4, F16 at 32,768 tokens estimated 24.15 GiB. The panel suggested 19,456 tokens, estimated at 22.93 GiB. The next step at 20,480 estimated 23.02 GiB. Changing to Q8 at 32,768 estimated 22.74 GiB. These values describe the metadata check. The separate launch calibration is tracked in issue 93. [Dashboard test](MODEL-CONTEXT-FIT-RESULTS.json) · [Launch calibration](https://github.com/ZoriyAI/Robot-System/issues/93)

These are the live preflight estimates at 32,768 context tokens. They include space for runtime work in addition to weights and context.

| Public model and variant | Download | Cache estimate | Total RAM estimate |
| --- | ---: | ---: | ---: |
| Qwen3‑30B‑A3B Q4_K_M, F16 | 17.3 GiB | 3.0 GiB | 24.1 GiB |
| Qwen3‑30B‑A3B Q4_K_M, Q8 | 17.3 GiB | 1.6 GiB | 22.7 GiB |
| Qwen3‑Coder‑Next Q4_K_M, four parts | 45.1 GiB | General context allowance | 64.1 GiB |

A 32 GiB VM is a practical starting point for the first example when the panel confirms enough available RAM. In a 64 GiB VM try a shorter context first for the second example and use the budget the panel reports. The figures are capacity estimates derived from real public file metadata. Generation speed and answer quality need an activation run with the exact model and workload. [Live receipt](MODEL-HUB-CAPACITY-RESULTS.json) · [Qwen3 phone screen](assets/model-hub-capacity.en.png) · [Coder phone screen](assets/model-hub-hybrid.en.png)

### Continue a download

After an interrupted Hugging Face transfer, reopen the same VM. In **Add a model**, choose the same catalog entry or check the pinned Hugging Face file link again. **Before adding** shows **Already on disk** under the model name. The disk requirement covers the remaining bytes plus the usual 256 MiB reserve. Select **Continue download**.

The service resumes where the previous file stopped and verifies all GGUF parts before it adds the model. If Hugging Face returns a full file, the service checks whether the VM can restart the transfer while retaining the previous partial file. A local browser upload starts again from the selected file.

A QEMU/KVM test cut a real Qwen3 0.6B transfer at 96 MiB and restarted the dashboard. It fetched the remaining 513.8 MiB with HTTP 206. The full SHA‑256 matched, and the model appeared in the same library. [Run data](MODEL-DOWNLOAD-RESUME-RESULTS.json) · [Phone view](assets/model-download-resume.en.png) · [HTTP range specification](https://www.rfc-editor.org/rfc/rfc9110.html#section-14.4)

### Keep the current model through setting changes

Applying the same model, context, cache, and thread settings keeps the running engine. The dashboard confirms when the settings are already active. Use **Stop model** followed by **Activate** when you want a fresh load.

If a different model fails to load, Model Server tries the previous library entry and its saved settings within the guest memory limit. Once the dashboard shows it active, the existing OpenCode configuration can send requests again. The dashboard keeps the failed switch visible for diagnosis.

In five alternating QEMU/KVM trials on a 32 GiB, 4-vCPU VM, the median time to apply unchanged settings went from **1,411.4 ms to 4.8 ms**. The candidate kept the same engine process in every separate process-ID check. With a missing file in the next library entry, it restored the old model and the same client credentials streamed a response. [Measurements and recovery evidence](MODEL-ACTIVATION-RESULTS.json)

### Read live memory

Start a model and open **Memory used by the active model**. The **Launch estimate** adds a reserve for runtime buffers and the chosen context to the GGUF size. During generation, **Currently used** and **Service peak** are Linux cgroup v2 counters for the current llama.cpp service. **Service limit** is its ceiling inside the VM. Check **Swap in use** to see whether Linux has moved part of that service's memory to swap. Readings may change after the first request. During a switch the panel waits for the next model.

Some model pages may already be cached by another guest process. Linux can charge those pages elsewhere. Check the VM's available memory at the top of the dashboard as well. A low service number alone cannot predict whether another model or a larger context will fit. If counters are unavailable, the launch estimate remains useful. [Linux cgroup memory ownership](https://docs.kernel.org/admin-guide/cgroup-v2.html#memory-ownership) · [QEMU measurement](MODEL-MEMORY-RESULTS.json)

## Tune inference

Start with the standard preset and a representative request. Keep the model, prompt, number of requested output tokens, and acceptance check fixed when adjusting one setting. Compare a short reply and a task like the one you actually use, because OpenCode may send a long instruction, file excerpt, or result from a tool before the model speaks.

| Goal | First setting to check | What to compare |
| --- | --- | --- |
| Load a model that is close to the RAM limit | Context length and the lower-memory cache preset | Estimated and measured memory, then whether the task still fits. |
| Reduce the pause before the first reply | Prompt-processing threads and the input length | Time to first visible text for the same prompt. |
| Make a long reply arrive faster | Generation threads, then the applicable decoding preset | Output tokens per second and a check of the answer. |
| Choose between a small and larger model | Use each model on the same task with the same expected result | Correctness, elapsed time, and memory on the same machine. |

[Watch a live Model Server setup](https://zoriyai.github.io/Robot-System/#model-server-panel) · [Download the setup GIF](assets/model-server-panel.en.gif) · [Watch the measured N-gram comparison](assets/model-server-speed-preview.gif)

Choose **Tool calls for reading and updating** to test two simulated camera actions. The model must read the specified camera and use the returned revision to request the exact new width. The dashboard reports reading and updating separately. Qwen3‑4B passed both actions in three release trials on the 32 GiB CPU VM. Use the recorded OpenCode task to assess a longer coding workflow. [Recorded checks and conditions](MODEL-SERVER-RESULTS.json)

[![The live dashboard compares generation settings and reference checks](assets/model-server-speed-panel.png)](assets/model-server-speed-panel.png)

1. Activate a model, choose **Speed and accuracy → Repeated JSON**, then select **Measure active model**. Record the reference result with **General use**. It uses standard decoding, the F16 context cache and automatic weight repacking.
2. Try **Repeated JSON and code** under **Settings preset**. On four vCPUs this selects four generation threads and three prompt threads. It enables N‑gram decoding and disables weight repacking. Click **Apply to active model**, wait for activation, and measure the same task again. You can also choose the settings manually.
3. Use **Find a registry record** to measure a longer prompt. Choose a context of at least 3,072 tokens. With a memory-constrained model, compare **Lower RAM** with **General use**. The Q8 cache trades prompt performance for a smaller working set on the measured CPU.
4. Run each setting at least three times. The most recent six results stay in the tab with the exact settings, prompt and decode rates, whole request time, generated tokens, and the reference check. For an interactive task, prefer the lower whole request time among settings with correct answers. Measure a representative task in OpenCode before using the setting daily.

For a thread sweep, keep the model, context, cache, decoding and repacking fixed. On a four-vCPU guest try two, three and four generation threads, and keep the same prompt thread count. Then fix generation threads and repeat with different prompt thread counts. On an eight-vCPU guest try four, six and eight. The panel's probe runs with prompt caching disabled. Use the shorter context that still fits the instructions, tool results and expected answer. The guest checks RAM again when you apply settings.

### Reading long prompts

During prompt processing, llama.cpp splits input into physical batches (`--ubatch-size`). We compared `128`, `256`, `512` and `1024` in a 32 GiB, four-vCPU guest with Qwen3‑4B, context `8192`, logical batch `2048`, and llama.cpp b13171. Every combination got five interleaved repeats on each of two registry lookups. All 40 answers passed. The median 86-record request took 80.44 s at `512` and 77.92 s at `1024`. The observed ranges overlap. Input throughput was 46.88 and 48.25 tok/s, while output throughput was 6.31 and 6.17 tok/s. Inspect all rows, peak RSS and both timing ranges before using the result for your own deployment. [Charts](https://zoriyai.github.io/Robot-System/#model-prefill-microbatch) · [Raw samples](MODEL-PREFILL-MICROBATCH-RESULTS.json)

- **Generation threads** and **Prompt threads** control separate llama.cpp thread pools. Start with the defaults and compare both the first visible answer and generation speed on a representative prompt.
- **Weight repacking** defaults to **Auto**. When the engine has enough headroom it normally repacks the weights for CPU use. Auto skips repacking on the measured i5‑13400F, Qwen3‑4B GGUF and eight-thread combination. **Off** is available for comparison.
- Choose **N‑gram speculative decoding** for repeated outputs such as structured JSON and repeated code. On the measured Qwen3‑4B task, median generation rose from 13.66 to 22.28 tokens/s with identical decoded JSON in all trials. Keep the standard setting for general use until you compare your own workloads. Both settings use one model.
- **Context cache → Lower RAM · Q8** is available for memory-constrained inference. In a 1,781-token input test, the Qwen3‑4B process used 537 MiB less resident memory and both variants returned the expected data. The whole request took longer with Q8 on this CPU. Use **Standard · F16** for general use.

| What to maximize | A setting to try | Best observed rate in this test |
| --- | --- | ---: |
| Correct repeated JSON, Qwen3‑4B | 32 GiB, 4 vCPUs, 4 generation / 3 prompt threads, repacking off, N‑gram | 22.28 decode tok/s, median |
| Standard decode, Qwen3‑4B | 64 GiB, 8 vCPUs and 8 threads, repacking off | 16.50 decode tok/s, short synthetic test |
| Short connectivity check | Qwen3‑0.6B Q8_0, 32 GiB and 4 vCPUs | 53.21 decode tok/s, short synthetic test |
| Larger model in 64 GiB | Nemotron 3.5 Bolt 74B‑A9B, 8 vCPUs and 8 threads | 5.51 decode tok/s, short synthetic test |

[Benchmark and kernel notes](MODEL-SERVER-DESIGN.md#linux-kernel-and-runtime)

### Save and compare measurements

1. Choose a **Workload** and select **Measure active model**. A result shows how long the job took, the prompt and generated token rates, and whether the answer matched.
2. Change one setting, apply it and run the same test again. Repeat each setting a few times. Compare settings for the same active model and context under **Measurements on this VM**. The comparison shows median elapsed time and matches out of all runs.
3. Choose **Download results as JSON** for the saved records. The last 24 results follow the guest disk across visits and restarts. Only settings and fixed-test measurements are saved; private chat stays out of this file.

For Qwen3‑4B on the measured i5-13400F VM, standard/F16 was the quickest choice for the long registry and short camera tool tasks. N‑gram/F16 saved about 37% of total time on repeated JSON. N‑gram predicts repeated continuations; your benefit depends on how repetitive the output is. [Plot and detailed method](MODEL-CPU-PRESET-RESULTS.json)

### Measure a follow-up on the same context

Choose **Follow-up on the same registry** in the workload list. The test reads one entry from a fixed registry, then looks up a different entry with the same registry in the conversation prefix. The panel shows time to visible text, total request time, the number of reused prompt tokens and whether both answers matched. The saved history includes those fields.

On the measured 32 GiB, four-vCPU CPU guest with Qwen3‑4B, five cold/warm pairs reached first visible text in median **31.686 s** cold and **0.567 s** after a separate priming request. Median total time fell from **36.147 s** to **5.074 s**. The service reused **1,783 prompt tokens**. Median generation was **8.38** and **8.83 tokens/s**, respectively. This test measures the second request after the first one has paid the cost of reading the registry. A different model, a different system prefix or a restart can require the model to process it again. [Paired samples](MODEL-WARM-PREFIX-RESULTS.json) · [llama.cpp b13171 server](https://github.com/ggml-org/llama.cpp/blob/b13171/tools/server/README.md)

In a separate CPU placement test, moving the owned QEMU process to six physical P cores reduced the repeated-JSON median from 9.789 s to 9.518 s, while the long registry median rose from 35.663 s to 36.043 s. All 20 responses matched. The ordinary launcher uses the system scheduler. [CPU placement samples](MODEL-CPU-AFFINITY-RESULTS.json)

### Compare weight repacking at 4096 context

Weight repacking changes how the engine arranges the stored weights for CPU computation. It can help on some processors and needs additional memory while loading. In **Performance settings**, choose an active Qwen3‑4B, a context of 4096, four generation threads and four prompt threads. The **Auto** setting chooses the measured layout for the tested GGUF and CPU. The **Off** setting lets you check the original layout on another CPU.

In the 32 GiB QEMU/KVM test on an i5‑13400F, repacking raised the median time for repeated JSON from 9.309 to 10.826 s and the registry task from 36.210 to 40.268 s. The repeated JSON generated 13.51 tokens/s with repacking off and 11.95 with it on. Forced F16 flash attention and a 1024-token physical batch showed no consistent advantage in these two tasks. A draft Qwen3‑0.6B produced 81 accepted proposals out of 95 on repeated JSON, yet its full response took 10.036 s. Prepare a matched test for your own tasks before using these results to choose settings. [All 40 scored requests](MODEL-CPU-REPACK-RESULTS.json)

### Use settings measured on this VM

1. Choose a task under **Speed and accuracy**. Measure one settings profile at least three times. Repeat with another profile at the same context length, using the same model.
2. Open **Measurements on this VM → Compare active model settings**. To show **Fastest among matched runs**, the dashboard needs at least two profiles with three or more exact runs each. It compares runs from the same llama.cpp build, test version and vCPU count.
3. Select **Load these settings**, review the values in **Performance settings**, then select **Apply to active model**. Auto repacking checks the available memory again at activation.

In a 32 GiB four-vCPU test, Qwen3‑4B at 4096 context answered all six repeated-JSON prompts exactly. Median end-to-end time was 9.61 s in Standard and 5.73 s with N‑gram. Reported generation medians were 13.03 and 25.28 tokens/s. Use the workload closest to your own request and compare its correctness. [Complete measurements](MODEL-PROFILE-COMPARISON-RESULTS.json) · [Build and memory mapping tests](MODEL-SERVER-DESIGN.md#cpu-build-and-weight-mapping)

### Estimate RAM before loading

1. Add the GGUF to the library. Under **Performance settings**, set the context length and select **F16** or **Q8** for the context cache.
2. Open **Check if the model will fit in RAM**, choose a library entry and select **Estimate RAM**. The result includes weights, an allowance for backend workspace, and a context budget. For recognized Qwen3 layouts the panel shows the calculated cache size separately. For other layouts it shows the general estimate.
3. Compare the estimate with the current budget. A running engine and other guest processes can reduce available RAM. Model Server checks again when starting and keeps one active engine. If repacking requires extra room, Auto checks that separately.

The Qwen3‑4B cache grew from 576 MiB at 4096 tokens to 4608 MiB at 32,768 tokens using F16. The same contexts used 306 and 2448 MiB with Q8. Two Qwen3‑0.6B checks at 4096 used 448 and 238 MiB. All six calculated values matched the allocation reported by llama.cpp b13171. Total memory is a separate estimate with a workspace reserve. For larger models or rented machines, check the preview against a real start and the CPU throughput you need. [Recorded values and browser verification](MODEL-KV-CACHE-RESULTS.json) · [llama.cpp cache implementation](https://github.com/ggml-org/llama.cpp/blob/b13171/src/llama-kv-cache.cpp)

## When the VM needs internet

Once an installed GGUF is active, it can answer without internet access from the VM. To use it from another computer, keep a network route to the guest's SSH service.

| Step | Connection | What travels |
| --- | --- | --- |
| Prepare a new VM | The workstation downloads the signed Ubuntu image when needed. The guest may need its configured Ubuntu package mirror and the pinned llama.cpp GitHub release. | Image, package and engine downloads. A verified local engine archive can replace the GitHub download. |
| Add a public model by link | Model Server in the guest connects to Hugging Face and its allowed delivery hosts over HTTPS. | The public model reference, metadata and verified GGUF parts. |
| Upload a GGUF you already have | The browser sends the file to the guest dashboard over the SSH tunnel. | The selected file and the authenticated request. |
| Ask the active model from OpenCode | OpenCode sends the model request to the local SSH forward. Inside the guest, the dashboard forwards it over loopback to llama.cpp. | The prompt, any context the client included and the generated answer. |
| Run an OpenCode tool | OpenCode, its extensions and MCP servers have their own configuration and permissions. | Web search, shell commands, plugins and remote MCP servers can make their own connections. Review them separately. [OpenCode permissions](https://opencode.ai/docs/permissions/) |

The dashboard and inference engine listen on guest loopback. The dashboard and model API use separate keys. Open **OpenCode connection → When the VM needs internet** in the dashboard for a short reminder.

In a 40 GiB, six-vCPU Ubuntu QEMU/KVM guest, Model Server started and handled **12 authenticated inferences** while both processes shared a loopback-only network namespace. Two unauthenticated POST requests returned HTTP 403. A separate SSH tunnel check reached the model list with the client key and returned HTTP 404 without it. During an explicit public GGUF import, the installed dashboard contacted `huggingface.co` and `us.aws.cdn.hf.co`, and all **three** weights files matched their pinned SHA‑256 hashes. Download hosts may differ by model or region. [Network test and exact settings](MODEL-SERVER-NETWORK-RESULTS.json)

## Connect OpenCode

**Next step** at the top of the dashboard takes you from adding a model to activating it, setting up OpenCode, and inspecting requests. Send a short question from OpenCode to verify the configuration.

1. Check `opencode --version`. In the dashboard, select OpenCode **1.x** or **2.x**, choose an **OpenCode output limit**, then select **Prepare connection**. The default is 1,024 tokens, subject to the active context.
2. Copy the `opencode.json` example. In a new project save it at the project root. In an existing project, merge the generated provider entry with your settings. The URL is your current loopback tunnel, and the selected ID is `robot-cpu/<model-id>`.
3. Copy the API key separately. In Bash, launch OpenCode with the key in its environment. Paste the key at the hidden prompt below. OpenCode's file tools run in the local project. Prompt and project content sent to the selected model travels to the VM. [OpenCode v1 configuration](https://opencode.ai/v1/docs/providers/#llamacpp) · [OpenCode v2 configuration](https://opencode.ai/docs/providers/#custom)

```bash
read -rsp "Model Server API key: " ROBOT_MODEL_API_KEY
printf '\n'
export ROBOT_MODEL_API_KEY
opencode -m robot-cpu/connection-check
```

Use your real active ID in the last command. If the tunnel moves to another local port, prepare the connection again. Send a short question to confirm the connection, then try the intended tool workflow.

## Inspect client requests

1. Send a request from OpenCode. Open Model Server with your dashboard key and choose **Recent client requests** near the performance measurements.
2. Keep the section open while the request runs. The list updates after it completes. **First text** measures how long a streaming request took to show its first visible text. **Total** covers the request through completion. **Generation** is the output rate reported by llama.cpp. A tool call can finish without visible text. Counts are shown when the engine sends usage data.
3. Select **Download request summary** to save a report. The dashboard keeps up to 64 recent observations while its service runs. The panel shows the most recent 12. The panel and export omit prompt and response text, file contents, tool arguments, and access keys.

In the 32 GiB QEMU/KVM check, OpenCode 1.19.0 used its local read tool and returned the expected value. That command took 76.36 seconds end to end and generated three API calls. Four separate compatibility checks returned the expected output. Each language showed all seven observations on a 390-pixel viewport, and the client key alone could not open the report. [Timings and environment](MODEL-TRAFFIC-RESULTS.json) · [Phone view](assets/model-traffic-phone.en.png)

**Context too small** shows the input token count and the limit reported by llama.cpp when it rejects a request. OpenCode can send session history, tool descriptions and tool results alongside your question. Try a new session or send fewer results. If your task still needs a larger window, check RAM before increasing it. The exported summary carries the same counts. [Live rejection on an 8,192-token node](CLUSTER-NODE32-RESULTS.json)

**Token limit before reply** means a completed response reached the output limit during reasoning without returning visible text or a tool call. Check the output-token limit in the client. With an 8,192-token context, Model Server allows up to 4,096 output tokens. Requests that omit an output limit use 1,024 tokens, subject to the same cap. The available context also has to hold the prompt and conversation history. **Generation** includes reasoning tokens counted by the engine. [Observed behavior on two models](CPU-LARGE-MODELS.en.md)

### Read, edit, and test on a CPU Node

Qwen3.8‑27B Q4_K_M read, edited, and passed the test in 3/3 OpenCode sessions through Main on one 32 GiB KVM CPU Node. A final reply arrived in 2/3 sessions. OpenCode 1.19.0 ran in disposable Git repositories. The active llama.cpp model had an 8,192-token context, F16 KV, six threads, and a 512-token output limit. Each session received the same incorrect Python check for whether an answer and its input fit together in the model's context. The agent could read the two fixture files, edit the implementation, and run one named test command.

| Session | Result | Elapsed |
| ---: | --- | ---: |
| 1 | Test and final reply | 260.8 s |
| 2 | Test passed, client timed out | 390.2 s |
| 3 | Test and final reply | 291.9 s |

The original test failed in each fresh session. The intended one-line edit changed the bound to `incoming + reserved_output <= context`. Each tool workflow preserved the test, executed it through OpenCode and passed an independent repeat over five cases. The timings cover the entire local-client workflow, including the model's several turns.

For your own check, use a spare Git directory. Start a new OpenCode session with a short prompt and restrict the permitted tools to the files and test command you intend to use. Keep **Recent client requests** open. A completed tool call may have a blank **First text** field. A 429 means the client reached an occupied queue or its waiting limit. A context rejection includes both counts when confirmed by llama.cpp. The preliminary wait-limit run and the numeric timings are in the machine-readable record. [Fixture and observations](OPENCODE-CPU-TOOL-TASK-RESULTS.json)

## When a client waits for its turn

The gateway runs one inference request at a time. One more authenticated request can wait up to 12 seconds. A client receives HTTP `429` and `Retry-After: 2` if the waiting place is taken, the wait expires, or a model switch is in progress. Those requests have yet to enter the inference engine. Allow the first command to finish if the same client is repeatedly busy.

Open **Recent client requests**. **Wait** measures the time spent waiting for the engine. **First text** and **Total** include that wait. Generation rate covers the engine's output phase. A busy response has no generation or token count.

The 32 GiB QEMU/KVM test ran two exact requests with Qwen3‑4B at 8,192 context tokens. The second waited 10.94 seconds. A third received 429 immediately. A longer test reached the 12-second limit and a fresh request succeeded afterward. The dashboard and JSON download were checked in both languages at 390 pixels. [Test data](MODEL-CLIENT-QUEUE-RESULTS.json) · [Phone view](assets/model-client-wait.en.png)

### Several clients and overall throughput

A separate llama.cpp test used four clients per wave, the same Qwen3‑4B with four vCPUs, and 4,096 context tokens per slot. Each row is the median of three waves. All 36 responses matched.

| Engine slots | Median full wave | Aggregate output |
| --- | ---: | ---: |
| 1 | 91.39 s | 3.10 tokens/s |
| 2 | 86.07 s | 3.29 tokens/s |
| 4 | 85.94 s | 3.29 tokens/s |

The aggregate includes prompt processing and all waiting through the last response. Model Server keeps one inference slot so the configured context and memory budget apply to the active model. [Raw requests, ranges, and model hash](MODEL-CLIENT-QUEUE-RESULTS.json)

## Verified local workflow

A 32 GiB, four-vCPU QEMU guest downloaded Qwen3 0.6B from the catalog and accepted a second GGUF upload. It switched active IDs, rejected a concurrent control action, and kept both models after a guest upgrade and a cold resume through Studio. OpenCode 1.19.0 completed an isolated read-and-edit task with the Qwen3 4B model. File readback and the final confirmation both matched. [Machine-readable evidence](MODEL-SERVER-RESULTS.json)

## Diagnose

| Symptom | Check |
| --- | --- |
| Waiting for Ubuntu | Open the Studio job journal and the `boot-*.log` in its artifact directory. Check image integrity, RAM, and guest internet access. |
| GGUF download or upload fails | Check VM disk space. Use a llama.cpp GGUF export and compare its checksum with the exact revision. |
| Model cannot start | Look at `sudo journalctl -u robot-model-engine.service -n 60` in the guest. Check RAM, context and GGUF compatibility. The service has a cgroup memory ceiling and a single inference slot. |
| OpenCode cannot find the model | Check the SSH tunnel, copied API key, and active model ID. Get updated settings after switching models. |
| Long agent requests are slow | Compare with the [local benchmarks](MODEL-SERVER-DESIGN.md#64-gib-lab), then measure a representative OpenCode task on the planned CPU. |

The integrated local path uses QEMU/KVM. The Ubuntu VM install command is also available for rented guests that expose systemd and cgroup v2. Provider-specific availability and speed depend on the selected VM.
[Model Server measurements](MODEL-SERVER-DESIGN.md)

## Verify on a rented VM

The published verification used QEMU/KVM. Confirm the rented Ubuntu profile with a separate report from the provider VM.

1. Record the provider, region, plan, architecture, vCPUs, and disk size. Inside Ubuntu, record `MemTotal` and `MemAvailable` from `/proc/meminfo`. Use the OS figures when choosing a plan. A plan advertised at 32 GB may provide approximately 29.8 GiB.
2. Get the SSH host fingerprint from the provider's console before the first connection. Verify it, install Model Server, and open the tunnel from the [rented VM instructions](#set-up-a-rented-ubuntu-vm).
3. Add a GGUF, record its revision and SHA‑256, activate it, and obtain a short reply in OpenCode. Also test rejection of a model that exceeds the memory budget. Record the message and the active model ID before and after the attempt.
4. Switch models while a request is running. Record the request outcome, the replacement model, and the unit state with `systemctl show robot-model-engine.service -p ActiveState -p ControlGroup -p EffectiveMemoryMax`. The API should expose one active ID after switching.
5. Close the SSH tunnel, reopen it with the same verified host key, and repeat the OpenCode request. After a clean shutdown and boot, check the model library and the SHA‑256 hashes of the imported files.

Include the tag and commit, VM resources, memory observations, the result of each step, and redacted API replies. [Project discussions](https://github.com/ZoriyAI/Robot-System/discussions) · [Local baseline report](MODEL-IMPORT-RESULTS.json)

### Collect and compare the reports

Check the SSH host fingerprint through the provider console. You can inspect the key offered to your SSH client with `ssh-keyscan` and `ssh-keygen -lf`. Add it to your dedicated known-hosts file after matching the fingerprint. Use `StrictHostKeyChecking=yes` for installation, reconnection, and the tunnel. [OpenSSH host-key guidance](https://man.openbsd.org/ssh-keyscan)

Run the collector **inside** the Ubuntu VM from the source folder. The service user's files require local access on the VM. Run it after importing and testing your model.

~~~bash
sudo python3 -B collect_report.py --profile model-server --environment rented-ubuntu \
  --admin-key /var/lib/robot-model-server/admin.key \
  --model-dir /var/lib/robot-model-server/models --output before.json
~~~

After booting that VM again, repeat the same command with `--compare before.json --output after.json` in place of `--output before.json`. The report records the change in boot identity, compares registered manifests, and rehashes installed model files. Supply `--operator-checks checks.json` for the human-observed steps. Include only completed observations, marking each true or false from the actual outcome.

~~~json
{
  "ssh_host_key_verified": true,
  "low_memory_refusal_verified": true,
  "drain_and_switch_verified": true,
  "open_code_answer_verified": true,
  "tunnel_reconnect_verified": true,
  "cold_boot_library_verified": true
}
~~~

Review the two reports before sharing them with the provider and plan, tag, full commit, and redacted OpenCode observation. Help the next reader reproduce any failure by including the exact step and symptom. The current [public roadmap](PUBLIC-ROADMAP.en.md) tracks independent acceptance.
