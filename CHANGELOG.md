# Changelog

[По-русски](docs/CHANGELOG.ru.md)

## Unreleased showcase changes

- Dock‑17 shows the current rival-race leader and the gap in metres of track progress. A lead under one metre is shown as alongside. Both languages passed overtaking and lap-boundary checks at 568×320 in Chromium. [Race guide](examples/dock17/README.md#race-ai-rivals)

- Dock‑17 requires a descending crossing onto supported deck to clear a jump. An off-deck or below-deck arrival previously could snap the rider onto the far side. Course tests exercise edge, inside and below-deck arrivals. Chromium verified that a held key clears when pausing during the countdown and that narrow mobile gauges stay clear of the Brake control in seven layouts. Race launch now waits for the exact profile bike and modules registered for the attempt. Two browser tabs, a failed model load and a delayed load cancelled by navigation passed separate checks. [Course checks](examples/dock17/tests/course-catalog-check.mjs) · [Game guide](examples/dock17/README.md)

- Dock‑17 retries a missed jump from a stopped position with 64 metres to build speed. The HUD explains the shortfall. In the previous build a second attempt could fail under full throttle. Actual Chromium keyboard testing passed the failed-then-landed sequence, and the course tests passed recovery on all three routes. [Course verification](examples/dock17/tests/course-catalog-check.mjs)

- Dock‑17 stops AI turn look-ahead at the first qualifying bend. Matched two-lap traces remained identical on all three courses. The paired Node simulation benchmark ran 1.56–1.64 times as fast on the host. [Dock‑17 documentation](examples/dock17/README.md)

- Dock‑17 preserves analog touch throttle when Boost is pressed. An active controller brake now takes priority over a simultaneously pressed touch or keyboard throttle. Low graphics retain a faint peripheral speed cue while driving. Matched Chromium captures verified the route centre and controls stayed readable. [Source and checks](examples/dock17/README.md)

- Dock‑17 had two control faults. A focused driving button blocked the keyboard while tilt was active, and neutral steering had its full ground authority in flight. Driving keys now override tilt on those buttons. Neutral assistance follows the existing airborne steering limit. Chromium verified trusted WASD and Space over synthetic tilt. Simulated flight tests verify the quarter-strength limit. [Control checks](examples/dock17/tests/controls-check.mjs) · [Handling checks](examples/dock17/tests/simulation-check.mjs)

- Dock‑17 scales ring guidance with speed and prioritizes braking before a turn. In the first campaign chapter, the display now asks the rider to finish once the required ring is collected. [Dock‑17 campaign and controls](examples/dock17/README.md)

- Dock‑17 racers cast and receive track shadows in Standard. The gate, service arches and supports cast real shadows, and both graphics modes use a Blender contact shadow. [Dock‑17 lighting](examples/dock17/README.md)

- Dock‑17 opens a starting grid before the AI race and lists standings on the results screen. Blender-baked deck relief and short light shafts near the service arches improve the track’s material and lighting response. [Dock‑17 source and controls](examples/dock17/README.md)

- Dock‑17 adds Blender service arches and locally baked lighting, with warm and cool practicals on the rider, peripheral star streaks and twin boost wakes. The rival race supports three or five AI riders, passing lines and three difficulties. [Dock‑17 source and controls](examples/dock17/README.md)

- Dock‑17 keeps the racing view in a landscape layout while phones rotate and maps both touch and motion input into that view. The orbital background adds original Blender nebula layers, stars and an animated planet. SSAO, expanded bloom, depth of field and colour controls are available under Cinematic effects. [Dock‑17 setup](examples/dock17/README.md)

- Dock‑17 adds independently adjustable steering and pedal tilt sensitivity, softer small inputs and neutral steering stabilisation. Starting a race requests fullscreen where supported. The iPhone Home Screen web app includes original Blender icons and offline copies of both languages. Standard graphics add baked runway light pools, a lower speed-dependent chase camera and a lightweight HDR grade. [Dock‑17 source and checks](examples/dock17/README.md)

- Dock‑17 now calibrates tilt when the browser exposes motion readings alone. The complementary filter combines an accelerometer with any available rotation rates, and loss of the active stream pauses the race for manual recovery. The boost and cooling platforms use new Blender assets with the existing gameplay footprints. [Input and Blender sources](examples/dock17/README.md)

- Dock‑17 now uses original Blender Cycles albedos for the graphite deck and ceramic surfaces. The underlying material response is still evaluated by Three.js. [Blender source and provenance](examples/dock17/ASSETS.md#blender-production)

- Dock‑17 adds a first-turn exercise with a repeatable rolling start, distance to the apex, exit speed and a contact indicator. Practice uses the same vehicle physics and keeps the race and time-trial records separate. [Turn practice checks](examples/dock17/tests/corner-practice-check.mjs)

- Dock‑17 time trials record a personal ghost, show three timed comparisons and teach the basic controls during the first attempt. Old time records remain readable. Standard defers the detailed repair berth to the countdown, and Low skips its decode. Input and replay tests run with `npm test`. [Dock‑17 source and checks](examples/dock17/README.md)

- Dock‑17 gains the original Blender Iskra R2, revised shipyard lighting and clearer track boundaries. The game accepts analog input from standard gamepads. Steering takes time to reach full travel and cannot yaw a stationary bike. Braking takes priority over thrust. Race and time trial keep separate personal bests. Node checks cover the new input and physics, and the two-lap replay completes without wall contact. [Source and checks](examples/dock17/README.md)

- Restored Space activation for Dock‑17 buttons, sound and reduced-motion settings. Game shortcuts now apply during the race and countdown while native controls keep their keyboard behavior.

- Fixed Dock‑17 immediately pausing again when Escape resumed a race. One listener now handles the key, and the browser regression verifies both transitions.

- Published Dock‑17, the original browser race used to exercise Main and its model nodes. Separate touch buttons were replaced by a two-axis circular stick with larger Brake and Boost controls. Tilt setup reports the HTTPS requirement, permission denial and missing readings separately, and accepts sparse valid input during calibration. Settings, pause and results keep the last rendered frame to reduce graphics work while dialogs are open. Tested with Node and Chromium touch emulation. [Game](https://zoriyai.github.io/Robot-System/play/dock17/) · [Evidence and source](examples/dock17/).

- Fixed tower upgrades that appeared unavailable on phones. The inspector sat below the initial viewport, the upgrade button was disabled without explaining a gold shortfall, and hero targeting captured taps on occupied pads. The inspector now follows the map, shows the exact gold shortfall, and opens when the player taps an existing tower, even while targeting. On 320×640 and 390×844 mobile viewports, coordinate taps bought levels two and three with gold earned in live waves.
- Preview the next wave and its bounty. Fixed the simulation step at 60 Hz after a test at different tick rates changed an otherwise identical battle. Added top-down fantasy boards and a real recording that shows a hero skill funding a tower upgrade.
- Defeated enemies show their gold reward. An active-wave test spends a kill bounty on a tower upgrade.
- Three playable hero classes can move on the map, attack in range and spend earned XP on two training tracks. Older campaign saves retain progress, settings and Ivo. All three ComfyUI sprites use foreground alpha verified in the game. [Hero movement](https://zoriyai.github.io/Robot-System/play/moonward/notes.en.html#playable-heroes)
- ComfyUI completed the local model's shield-bearer illustration after archiving dormant temporary files and briefly unloading Huihui 9B. The first sample failed visual review. The selected Turbo render is in the help dialog and both case pages.
- Published Moonward as a playable CPU Node workload. The initial rule generation reached the 1,050-token output cap. A narrow continuation supplied the missing function tail, and the integrated campaign passed 13 waves in a Chromium touchscreen playtest. [Case and measurements](https://zoriyai.github.io/Robot-System/play/moonward/notes.en.html)
- Reworked the case as an original fantasy game called Moonward, with guard positioning, archers, frost mages, ballistas and new illustrations. Cancelling a restart now returns to the pause dialog. Browser checks cover Escape and clear spell targeting when a wave ends.
- The campaign draft put build pads too close to the paths and spawned the boss before the finale. Adjusted the layouts and moved the boss to the last wave. Both ComfyUI render attempts waited for shared RAM, so the published game uses original ImageGen illustrations. [Test record](examples/beaconline/public/evidence.json)

- Added a short English and Russian guided tour featuring the four workflows and native, keyboard-accessible cluster steps. Studio links point to the current release ZIP, and recordings open on demand. [Tour](https://zoriyai.github.io/Robot-System/tour/)

- An optional Chart.js comparison plots the measured 4- and 8-thread Model Server results from the existing JSON. Switch between prompt processing and generation. The numeric details also work without scripts.
- The bilingual cluster diagram has manual stage controls, with Motion mini transitions respecting reduced motion. The English hero now shows a real English-language Studio cold-recovery capture.
- OpenCode read, edited and passed a five-case test in three separate CPU Node sessions. It returned a final reply twice and reached the client deadline once after passing the test. [Run record](docs/OPENCODE-CPU-TOOL-TASK-RESULTS.json)

## Unreleased release-process changes

- RC10 publication stopped after five minutes while the Ubuntu source job for the tagged commit was still running. The job later passed for the same commit, and the second publication attempt succeeded. The publication gate now allows about ten minutes while still requiring all four successful source checks for that exact commit. [First publication attempt](https://github.com/ZoriyAI/Robot-System/actions/runs/49065875771) · [Source evidence](https://github.com/ZoriyAI/Robot-System/actions/runs/49065867965)
- The OCI verification for the regular channel originally required prerelease metadata. It now verifies the expected public channel for regular, release-candidate and preview tags and rejects a mismatch. [Release-channel tests](tests/test_release_channel.py)

- The RC33 push check stopped before Chromium ran because an unrelated Microsoft APT source on the hosted runner returned HTTP 403. The Chromium dependency step uses the runner’s signed Ubuntu sources. [Failed push check](https://github.com/ZoriyAI/Robot-System/actions/runs/49197208659/attempts/1)

## 0.2.0-rc.37 · 2026-12-14

- Team Mail adds addressed MCP messages, delivery receipts and replies in the same thread. Huihui, OpenCode 2, and ZeroClaw on Vultr returned correct answers through separate inboxes. The letter and receipt survived a restart. The agent skill gives the reply recipient explicitly after a local test selected its own identity. [Setup](docs/TEAM-MAIL.en.md) · [Live evidence](docs/TEAM-MAIL-RESULTS.json)

## 0.2.0-rc.36 · 2026-12-14

- The temporary JSON bridge returned HTTP 400 for two catalog methods it advertised. The outside review connector now serves them through the pinned MCP SDK and preserves the original tool names, task scope and native review receipt. [Compatibility checks](docs/GROK-MCP-DISCOVERY-RESULTS.json)
- Verified a read-only Grok routine against the same task and SHA-256. Mobile clients can call `cloud_task_read` by name if their search reports `namespace not found`. [Grok guide](docs/CLOUD-REVIEW.en.md#check-discovery-and-scheduled-reads)
- The RC35 README download links returned HTTP 404 between the merge and asset publication. Verified the published ZIP and ISO and added a link to all published builds in both READMEs. [RC35 files](https://github.com/ZoriyAI/Robot-System/releases/tag/v0.2.0-rc.35)

## 0.2.0-rc.35 · 2026-12-14

- Scheduled OpenCode workers can obtain an atomic Main permit per model before claiming a task. With one slot, the second worker stayed out of the adapter and later ran the original task. [Operator guide](docs/AGENT-WORKER.en.md#share-a-model-between-opencode-workers) · [Two live Ubuntu guests](docs/OPENCODE-SHARED-MODEL-RESULTS.json)
- The bilingual showcase explains team work, private outside reviews and the difference between a cloud VM test and verified provider-account enrollment.

- Verified that a mobile Grok MCP connector can read one synthetic release task and return the exact review receipt through a temporary HTTPS connection. [Run evidence](docs/GROK-MCP-PHONE-RESULTS.json)

## 0.2.0-rc.34 · 2026-12-14

- Service Node can start with a private IPv4 /26 range checked against existing Docker subnets and local routes. Studio distinguishes a full Docker address pool from a slow first Basic Memory read. The live Ubuntu guest kept the earlier task accessible while opening project memory on its internal network. [Setup](docs/SERVICE-NODE.en.md#choose-a-private-range-for-a-new-service-node) · [Native test](docs/SERVICE-NODE-NETWORK-RESULTS.json)

## 0.2.0-rc.33 · 2026-12-14

- The invited Bot Node adapter reads the one signed assignment and its approved skill, then sends the report and verifies the receipt. ZeroClaw 0.9.0 with Qwen3-4B on Vultr correctly held a test release and returned the same SHA-256 as the native queue. [Setup](docs/CLOUD-REVIEW.en.md#use-an-invitation-with-a-bot-node) · [Live receipt](docs/OUTSIDE-REVIEW-BOT-RESULTS.json)

## 0.2.0-rc.32 · 2026-12-14

- Studio prepares a unique report ID for the trusted issuer. A Team MCP setting can require that ID in the signed token for submissions. The Vultr test accepted a retry with the same receipt and refused extra IDs, while a read credential could still open the assigned task. [Guide](docs/CLOUD-REVIEW.en.md#issue-a-token-for-one-report-id) · [Native test](docs/CLOUD-SIGNED-INVITATION-RESULTS.json)

## 0.2.0-rc.31 · 2026-12-14

- An outside reviewer can submit a report for an approved task. Studio shows its conclusion, evidence and SHA-256 on the same task, including after access is withdrawn. Native queue storage verifies identical retries and preserves the first report when the same ID is reused with different content. [Guide](docs/CLOUD-REVIEW.en.md#receive-a-report-on-the-same-task) · [Native test](docs/CLOUD-PROPOSALS-RESULTS.json)

## 0.2.0-rc.30 · 2026-12-14

- A private outside-review route can require a signed task ID and expiration. Studio shows the selected task’s claims for the trusted issuer. Two Vultr tokens were independently restricted to their own approved tasks. [Guide](docs/CLOUD-REVIEW.en.md#limit-the-token-to-one-task) · [Test record](docs/CLOUD-TASK-TOKENS-RESULTS.json)

## 0.2.0-rc.29 · 2026-12-14

- Service Node can give an outside reviewer explicit per-task read access with a separate approved profile. Studio checks visibility and can withdraw it while keeping the native task. In an Ubuntu/Vultr run, the same valid JWT lost access immediately after withdrawal. [Guide](docs/CLOUD-REVIEW.en.md) · [Test results](docs/CLOUD-REVIEW-RESULTS.json)

## 0.2.0-rc.28 · 2026-12-14

- Studio can check the actual Team MCP queue and profile before launching OpenCode. Verify both role catalogs, read a task by ID and recompute the selected skill hash. Four native Ubuntu scenarios covered expected reads, an expired worker token and an unreadable task. [Operator guide](docs/TEAM-CONNECTION.en.md) · [Results](docs/TEAM-CONNECTION-RESULTS.json)
- The new status rows overflowed at 320 px because the value column kept its full content width. Status tables now wrap and stack on narrow screens.

## 0.2.0-rc.27 · 2026-12-14

- Service Node registers a named worker in Studio after stopping the shared queue. Team MCP provides its own role route and Agent Node displays its stable identity. A native trial preserved the old credentials and verified one claim winner, refusal for a foreign project, and the third worker’s real OpenCode result from Vultr. [Operator guide](docs/TEAM-WORKERS.en.md) · [Live test](docs/TEAM-WORKERS-RESULTS.json)
- A separate Team MCP gateway can use just the native keys needed by its selected routes. A legacy viewer-only gateway still opens the task with its one key. [Key placement](docs/TEAM-MCP.en.md#start-the-gateway)

## 0.2.0-rc.26 · 2026-12-14

- A temporary queue timeout had stopped an adapter on its first failed claim renewal. The worker now retries a transient error once within its last confirmed lease, while keeping time for shutdown. A persistent outage leaves an unconfirmed receipt in Studio, and an explicit refusal ends the attempt. [Operator guide](docs/AGENT-WORKER.en.md#when-the-queue-stops-answering)
- Six live Ubuntu trials covered a single error, persistent errors, native refusal and a 15 s claim with delayed setup. The short claim now renews in time to start the adapter. After adapter cleanup, the final ownership check uses the remaining claim time. A real Qwen3‑4B run on Vultr survived one injected HTTP 503 and submitted the exact report in 32.332 s of adapter time. [Test results](docs/WORKER-LEASE-RESULTS.json)
- Long recovery outcomes widened both mobile showcases. The outcome labels now wrap in their own rows on narrow screens. Browser regressions cover 320 px, 390 px and desktop. [Recovery case](https://zoriyai.github.io/Robot-System/#studio-lease-recovery)

## 0.2.0-rc.25 · 2026-12-14

- Open time, outcomes and recorded OpenCode tokens for a task in Studio or through `team_attempt_metrics_read`. Results show how many attempts have full input and output counts. An older receipt remains readable with unavailable usage. [Guide](docs/TEAM-METRICS.en.md)
- Three scheduled Qwen3‑4B reviews used 514–521 input tokens and 88–100 output tokens. The median adapter time was 29.932 s, and the median configuration-to-readback time was 44.168 s. Every count matched its OpenCode trace and each receipt matched its private SHA‑256. [Measured repeats](docs/TEAM-METRICS-RESULTS.json)

## 0.2.0-rc.24 · 2026-12-14

- Read a shared Agent Node receipt from the selected task in Studio or through `team_attempt_read`. A scheduled worker shares a structured summary while it holds the task. Viewers can read it, and ZeroClaw matched the four requested fields by exact ID. The queue returned the same receipt after restart. [Setup](docs/TEAM-ATTEMPTS.en.md) · [Live evidence](docs/TEAM-ATTEMPTS-RESULTS.json)
- The first trial lost its lease when the test queue timed out in a crowded 4 GiB Ubuntu guest. The private failure receipt was preserved. After stopping three retired fixture stacks, a fresh task completed and shared its result. Open **Receipt reference and hash** in Studio to check the recorded source. [Trial conditions](docs/TEAM-ATTEMPTS-RESULTS.json)

## 0.2.0-rc.23 · 2026-12-14

- Check Main's model availability before taking a queued task. A home Agent Node had been claiming tasks while its model slot was occupied, leading to HTTP 429 and repeated OpenCode attempts. An Ubuntu guest test confirmed that the task stayed available, the busy worker started zero attempts, and a second worker on Vultr submitted the same task for review. [Evidence and timings](docs/MODEL-ADMISSION-RESULTS.json)
- The Agent Node panel shows the last model availability check and its time. Main also exposes the read-only `model_availability` MCP tool and a client API for the selected model. [Guide](docs/AGENT-NODE.en.md#let-the-queue-wait-for-an-available-model)

## 0.2.0-rc.22 · 2026-12-14

- Check one public GitHub workflow from Studio and `github_checks_read`. The lookup rechecks the current PR head and hides earlier checks when the commit changes. It reports the exact run attempt, association and job conclusions. [Guide](docs/GITHUB-EVIDENCE.en.md) · [Tests](tests/test_github_evidence.py)
- Studio waits for the saved GitHub settings before enabling the repository form and preserves drafts when the panel closes and reopens. [Browser check](tests/browser/regression.spec.js)
- The managed profile adds the GitHub review skill and keeps existing customized profiles. ZeroClaw on Vultr called the scoped tool, then returned the exact commit, run ID and four successful jobs in 59.613 s. [Live results](docs/GITHUB-EVIDENCE-RESULTS.json)

## 0.2.0-rc.21 · 2026-12-14

- See ready, active and blocked team tasks from Studio or `team_status_read`. Select an ID to inspect its worker lease and dependency or gate. The Ubuntu test confirmed one worker acquired the task, the other was denied and an expired lease stayed visible. [Guide](docs/TEAM-STATUS.en.md) · [Results](docs/TEAM-STATUS-RESULTS.json)
- The queue overview and task details now keep separate read timestamps. Refreshing the queue leaves a previously inspected worker lease with its original observation time. An unreachable task service now appears as unavailable. The same task ID and reason returned after the test queue restarted. [Recovery and browser checks](docs/TEAM-STATUS-RESULTS.json)
- Agentgateway can publish local MCP call metrics. The test found one successful tool and one failed tool in successful HTTP exchanges. [Metrics setup](docs/TEAM-STATUS.en.md#observe-mcp-call-outcomes)

- A supplementary Agent Node test on the home 27B model returned prose with tool-call markup after 386.025 s. The existing receipt validator rejected the output and no tool ran. [Agent Node evidence](docs/AGENT-NODE-RESULTS.json)

## 0.2.0-rc.20 · 2026-12-14

- Set up an Agent Node in Viewfinder Studio. Choose a model from Main, give OpenCode a viewer connection and configure the queue worker's schedule using its own role. Two real worker schedules passed setup in the Ubuntu guest. [Guide](docs/AGENT-NODE.en.md) · [Results](docs/AGENT-NODE-RESULTS.json)
- Required Team Memory references now travel with the assigned task. The runner checks the stored bytes, and the model must return the matching path and SHA‑256 before the receipt is ready for review. [Read and review](docs/AGENT-NODE.en.md#give-it-a-task-and-review-the-receipt)
- The real binary prints `opencode v2.5.1`. The first Agent Node probe expected digits only and rejected this version. The corrected check accepts the OpenCode 2 display format and passed the live setup. [Regression](tests/test_agent_node.py)
- Loading a saved role could clear a field typed just as the setup opened. Studio now waits for the role settings before enabling the form and keeps its draft when the section is closed and reopened. [Browser regression](tests/browser/regression.spec.js)
- Both tool-led trials reached their deadlines. In prepared mode, a one-step limit added OpenCode's final-step summary instruction too early. The runner now gives that mode room to finish a normal answer, checks the final event, and ignores intermediate text from tool steps. Vultr returned a verified review receipt in 98.499 s. [Attempt results](docs/AGENT-NODE-RESULTS.json)
- A timer update could fail after the worker settings were saved. Agent Node now holds the polling lock across the change and restores the previous settings if the timer update fails. [Recovery regression](tests/test_agent_node.py)
- A busy worker's newer receipts could hide another worker's history. Studio now applies the receipt limit per worker. A valid replacement OpenCode executable can also be selected with the saved credentials after the old path disappears. [Activity and recovery tests](tests/test_agent_node.py)
- The prepared runner previously checked the stored-byte checksum only. It now also verifies the approved Markdown against the hash in the requested path. A regression rejects changed Markdown even if it has a matching new stored-byte checksum. [Note identity test](tests/test_agent_node.py)
- Paired tests on the same home and Vultr models measured a 42.21% reduction in median completion time for two independent reviews. All 12 answers matched the expected facts. [Method and measured timings](docs/TEAM-PRODUCTIVITY.en.md)

## 0.2.0-rc.19 · 2026-12-14

- Publish approved project notes from Studio into a separate Basic Memory volume. The team can reopen the same note by reference and verify its SHA-256 across a service restart. [Guide](docs/TEAM-MEMORY.en.md) · [Test record](docs/TEAM-MEMORY-RESULTS.json)
- Give Team MCP roles three read tools. The underlying loopback service requires its own generated key. The gateway forwards it while clients keep their separate role tokens. Three clients verified a shared note. The isolated private test note stayed outside their searches. [Access and persistence checks](docs/TEAM-MEMORY-RESULTS.json)
- A fresh vault originally failed because Basic Memory required an explicit project registration. Docker also omitted the port on the internal-only network. The setup now registers the team project and publishes its authenticated reader on the dedicated bridge through loopback.
- Managed MCP profile revision 3 includes the Team Memory skill. Studio keeps older profile files and preserves a locally customized revision two. ZeroClaw verifies an approved note through its read-only adapter. [Skill and bot](docs/TEAM-MEMORY-RESULTS.json)
- A generic instruction to consult memory yielded an incorrect merge recommendation without a verified note. Naming the read tool and checking the returned reference and SHA‑256 yielded the expected hold for a missing task owner. Documented both outcomes and the verification steps. [Decision test](docs/TEAM-MEMORY-RESULTS.json)
- Team Memory added timing rows and exposed a showcase test that counted every timing in the release section. The test now checks the two original Robot X measurements and the Team Memory case separately. [Browser scenarios](tests/browser/regression.spec.js)
- RC18 uploaded its Pages artifact, but GitHub Pages failed after queuing the deployment. The release workflow now expects the exact deployment run and successful deploy step. It retries that run once on a deploy failure. [Release workflow tests](tests/test_release_pages.py)

## 0.2.0-rc.18 · 2026-12-14

- Plan tasks for several agents in Studio. Preview overlapping paths, export the checked plan, reopen the saved plan by ID and record the operator's approval. In a live Ubuntu guest two independent tasks started at once. The overlapping task became eligible after review. [Guide](docs/TEAM-PLAN.en.md) · [Results](docs/TEAM-PLAN-RESULTS.json)
- The default queue schema completed tasks without the requested review. An operator-only approval item now gates overlapping work. Studio reads the native approval history. Opening a saved plan also required decoding the JSON string returned in the native properties field. [Regression checks](tests/test_team_workflow.py)
- Verify exact base and head commits against the approved plan's SHA‑256 and the task's paths. A detached Git worktree accepted an assigned edit and refused a rename from outside the assignment. [Git instructions](docs/TEAM-PLAN.en.md#verify-an-agents-git-change)
- The first desktop capture stretched the showcase wider than the screen. Its explicit dimensions and responsive frame now keep both editions within the viewport after lazy loading. [Browser test](tests/browser/regression.spec.js)
- Keep downloaded plans within the same size limit as submitted plans. Large valid drafts could exceed the verifier limit after indentation. Git scope checks now include committed submodule pointer changes even when the repository ignores them. [Git and browser regressions](tests/test_team_workflow.py)
- Qwen3.8‑27B through Main and ZeroClaw with Qwen3‑4B on Vultr completed two concurrent review tasks in 47.372 seconds combined, with four verified facts from each. [Measured case](docs/TEAM-PLAN-RESULTS.json)

## 0.2.0-rc.17 · 2026-12-13

- Team MCP gives each collaborator a role address for the shared queue, instructions and skills. It uses agentgateway 1.8.1 and a separate native queue credential per role. A Vultr viewer read the same task and skill over SSH in 6.257 seconds. [Guide](docs/TEAM-MCP.en.md) · [Test record](docs/TEAM-MCP-RESULTS.json)
- Verified separate task ownership with two live workers. The first successful claim excluded the other worker. Native Task Orchestrator returned `claim_held` for the losing claim and `not_claim_holder` when it attempted to release the winner's claim. Missing, expired or mismatched gateway credentials were refused.
- Package a read-only ZeroClaw adapter. The exact source ran on the existing Vultr Node with its Qwen3‑4B model. The bot's final reply matched both the task ID and the approved skill SHA‑256 in 35.009 seconds. [Connection example](docs/TEAM-MCP.en.md#give-zeroclaw-a-read-only-task)

## 0.2.0-rc.16 · 2026-12-13

- Set the adapter and poll interval for each Service Node worker in Viewfinder Studio. Start, pause and resume user-level systemd timers from the same panel. In Ubuntu, four empty polls started zero adapters. One adapter continued and saved its result when its timer paused. [Guide](docs/AGENT-WORKER.en.md#set-the-schedule-in-studio) · [Schedule verification](docs/AGENT-SCHEDULE-RESULTS.json)
- Studio's initial schedule read could return while the operator was typing and replace the entered adapter with saved defaults. The form now waits for the read before accepting edits. A Chromium regression holds the read open and verifies the exact path submitted afterwards. [Browser test](tests/browser/regression.spec.js)
- Preserve locally edited systemd units and recover a partially applied schedule through its saved settings. Verified real paths with spaces, a percent sign and a dollar sign. [Schedule tests](tests/test_worker_schedule.py)

## 0.2.0-rc.15 · 2026-12-13

- Add a scheduled Service Node worker with an atomic claim, lease renewal and a result awaiting review. Four empty polls on two real systemd timers started no adapter. A separate timer ran OpenCode 2.5.1 with Qwen3.8‑27B through Main and returned the verified skill hash in 204.357 seconds. [Guide](docs/AGENT-WORKER.en.md) · [Test record](docs/AGENT-WORKER-RESULTS.json)
- Publish a shared agent skill for task boundaries and exact Git review. Two native MCP clients read the same skill bytes. An initial lightweight model treated retrieved text as permission to expand its assignment. The revised skill states which instructions govern a supervised run. In the repeated fictional test, the model kept its assigned task. The worker enforces the claimed task ID for every result.
- Add the English and Russian agent activity panel with the full task ID and evidence. A valid multilingual receipt exceeded the original 32 KiB read limit and was omitted. The bounded reader now accepts escaped Unicode at the supported payload limits. The focused test includes the long receipt and an outside symlink. [Tests](tests/test_service_node_worker.py)
- Stop the adapter's entire process group before releasing the task. Waiting for the parent alone left child processes running after a timeout or an early parent exit. The worker now checks remaining live group members, escalates when required and keeps the claim if it cannot verify shutdown. [Tests](tests/test_service_node_worker.py)

## 0.2.0-rc.14 · 2026-12-13

- Install a local Service Node from Viewfinder Studio with an authenticated queue and private project memory. Studio verifies both services, creates a team task and offers separate reader and worker credentials. [Guide](docs/SERVICE-NODE.en.md) · [Test record](docs/SERVICE-NODE-RESULTS.json)
- Split the Basic Memory data and project directories after the indexer found its own logs. Extend the health startup window so the first SQLite migration can finish. Stage the public embedding revision and verify its weights during installation, then run the memory container with offline model loading.
- Use the Task Orchestrator 4 authenticated list operation. The removed item list route previously caused the readiness check to fail even when the queue was healthy. The live Studio flow now verifies the list and creates a task. The same task and separate memory note were recovered after a full guest reboot.

## 0.2.0-rc.13 · 2026-12-13

- Start a local MCP Node in Viewfinder Studio. Its readiness check reads the approved role instructions and skill bytes, then asks Main for current nodes. Share an expiring access key with a compatible client. A separate run saw two ready Nodes and matched the result of a context check. A mismatched project had an empty catalog. [Guide](docs/CLUSTER-MCP.en.md#mcp-node) · [Test record](docs/CLUSTER-MCP-NODE-RESULTS.json)
- Corrected a Studio state update that left the old language on the MCP card. The card now refreshes after translation and restores its address after tab reload. Chromium verified start, connection check, language switch, reload, and stop at 390 and 1280 px. The MCP doctor uses the SDK's Streamable HTTP transport and accepts the text result format used by the gateway. The showcase's direct link now leaves the title below the mobile navigation. [Test record](docs/CLUSTER-MCP-NODE-RESULTS.json)
- Documented how a team assigns work, reserves changed paths, prepares independent Git branches and reviews an exact commit. [Team workflow](docs/TEAM-WORKFLOW.en.md)

## 0.2.0-rc.12 · 2026-12-13

- Open a local Main directly from Setup in Viewfinder Studio. Studio prepares the controller settings, keeps its local address and settings through restart, and opens the panel at the first Node step. The real Chromium run started from a fresh Linux ZIP and tested both locales. [Browser results](docs/STUDIO-OPEN-MAIN-RESULTS.json)

- The English and Russian showcase and tour now open on the real cluster screen and explain model deployment and CPU training first. Robot X remains accessible as its own workflow. The 320px tour, keyboard screen switching and localized demos passed browser checks.

- After the default showcase preview changed to the cluster, two browser checks still expected Robot X to open first. The tests now check the default cluster screenshot and explicitly open Robot X when validating its proof. The Russian tour copy was shortened to keep the cluster capture in the first 320 px-wide screen.

- Review found that the generated transport key allowed command sessions. The copied key now rejects SSH commands. A live isolated OpenSSH check verified that the approved tunnel still forwards traffic.

## 0.2.0-rc.11 · 2026-12-13

- The provenance notice now follows the same product naming as the Russian interface and showcase. Viewfinder Studio is the product name in both languages. The Russian screenshot shows the current interface after Robot X recovered the same virtual disk.
- Main remembers operator-designated Node locations. A local-only job is checked when queued and immediately before dispatch. A location change holds the job until its selected local Node is eligible again. [Guide](docs/MODEL-CLUSTER.en.md#keep-a-task-on-your-own-machines)
- Live home and Vultr test verified refusal of a cloud destination for a private job, correct explicit cloud inference, and the waiting private job completing at home after restoring eligibility. [Test record](docs/CLUSTER-LOCAL-PLACEMENT-RESULTS.json)

## 0.2.0-rc.10 · 2026-12-13

- Main shows why a Node is unavailable and exports a local diagnostic JSON with aliases and measured health checks. A deliberate Vultr SSH interruption showed the correct reason while the home worker stayed ready. [Live results](docs/CLUSTER-DIAGNOSTICS-RESULTS.json)
- Added a bilingual guide to choosing a cluster workflow, with acceptance tests for standby, model distribution, data placement and recovery. [Node workflows](docs/CLUSTER-NODE-MODES.en.md)

## 0.2.0-rc.9 · 2026-12-13

- Queue a background inference request from Main and return to its saved receipt later. Waiting jobs survive a client close and Main restart. A previously dispatched job with a lost outcome remains visible for operator review. [Guide](docs/MODEL-CLUSTER.en.md#queue-a-background-inference-job)
- In the live case, a browser submitted a request to a 16 GiB Vultr Node. After closing the tab, restarting Main and resuming the Node, the Russian panel displayed the correct answer. A deliberate interruption of another job left an unknown outcome under the same request ID while the home model remained ready. [Results](docs/CLUSTER-BACKGROUND-JOBS-RESULTS.json)
- Review found that old receipts consumed the entire queue limit. Main now limits waiting and running jobs, preserves terminal receipts, and pages through history to reach older jobs. The regression covers an older queued receipt that the operator can still cancel. [Queue tests](tests/test_cluster_batch.py)
- Background requests initially skipped Main's thinking preference and used a shorter timeout than interactive inference. Both paths now use Main's preference and the 420-second worker timeout. The regression observes those values on the worker connection. [Worker request test](tests/test_cluster_batch.py)

## 0.2.0-rc.8 · 2026-12-13

- Pause or resume a Node from Main. Existing inference streams and bot chats can finish. Main asks for confirmation before pausing the last ready copy of a model and remembers the pause across restarts. [Guide](docs/MODEL-CLUSTER.en.md#pause-a-node-for-maintenance)
- In a live home and Vultr test, the cloud stream reached its final marker, new cloud requests were refused, and the home model answered. The Russian panel resumed the cloud Node after a Main restart and the model answered again. [Results](docs/CLUSTER-NODE-MAINTENANCE-RESULTS.json)
- Fixed Bot Node installation when the administrator's inherited file creation mask prevented the dedicated service account from reading its new profile. The RC7 cloud attempt rolled back to the prior active profile. The retry used the expected installer permissions.

## 0.2.0-rc.7 · 2026-12-13

- Add a remote Model Server from Main by verifying its SSH fingerprint. Main rejects a mismatch before saving and checks model readiness through the verified connection. The live Vultr panel test took 13.63 seconds to reach readiness. [Panel guide](docs/MODEL-CLUSTER.en.md#add-a-node-from-the-main-panel)
- Set up ZeroClaw as a Bot Node with a role, a skill, approved MCP tools and chat in Main. On the existing 16 GiB cloud guest, provisioning took 27.96 seconds. The bot answered with both actual model IDs after reading Main. A deliberate SSH interruption recovered in 6.32 seconds while the home Node stayed ready. [Live cloud receipt](docs/MAIN-PANEL-BOT-NODE-RESULTS.json)
- Resolved a CPU bot chat failure caused by the gateway's 30-second request timeout. The 240-second profile served the measured chat in 34.47 seconds. Bot Node reinstall verifies the existing instruction files and preserves Main's pairing. Installation can retry after an interrupted Python environment setup.
- Added a release-pinned cloud-init generator for stock Ubuntu and accelerator selection from the guest's NVIDIA devices, the verified llama.cpp backend and available VRAM. The rented CPU guest passed the template schema check. [Cloud setup](docs/MODEL-SERVER.md#use-a-provider-image-without-an-iso)

## 0.2.0-rc.6 · 2026-12-13

- Main can attach a CPU Node by IP over outbound SSH with a pinned host key and automatic reconnect. The rented Ubuntu 16 GiB compact profile used Qwen3-4B through the same Main API as a home 32 GiB Node. The live test caught a missing port in the worker Host header, corrected it and verified inference again after an intentional disconnect. [Setup](docs/MODEL-CLUSTER.en.md#connect-a-node-by-ip-from-main) · [Measurements](docs/CLUSTER-CLOUD-ASSISTANTS-RESULTS.json)
- Added an optional Main MCP tool that searches and reads the exact public upstream README in one call. The cloud bot initially selected a similarly named project and later stopped after finding the correct URL. The combined tool returned the verified source and the bot answered with a supported endpoint type. [Assistant case](https://zoriyai.github.io/Robot-System/#cluster-cloud-assistants)
- The source matcher compares the full repository-relative file path. Review caught that a README in a nested folder could match by filename suffix. A regression test now checks wrong directories and filename case.

## 0.2.0-rc.5 · 2026-12-13

- **Model Server connections.** The dashboard explains when setup, model import and OpenCode need network access. An installed QEMU/KVM guest served 12 CPU requests with loopback only. A separate authenticated SSH check and a three-part public GGUF import verified both routes. [Guide](docs/MODEL-SERVER.md#when-the-vm-needs-internet) · [Results](docs/MODEL-SERVER-NETWORK-RESULTS.json)

## 0.2.0-rc.4 · 2026-12-13

- **Training VM to Model Server.** Verify the pinned Qwen2.5 base and Training VM adapter, then export one importable F16 GGUF. On 12 held-out routing prompts, the same Model Server guest scored 3 with the base and 10 with the exported model. A base checksum mismatch was refused before changing the active model. [Guide](docs/ADAPTER-EXPORT.en.md) · [Test receipt](docs/ADAPTER-EXPORT-RESULTS.json)

## 0.2.0-rc.3 · 2026-12-13

- **Training VM.** Studio estimates optimizer time left from recent step timings and collects a fresh sample after resuming. Before launch, the training form links to measured examples. The receipt compares displayed ranges against elapsed optimizer time in both runs. [Measurements](docs/TRAINING-ETA-RESULTS.json)
- **Long Training VM jobs.** Studio could lose the estimate once the optimizer stage marker left the last 16 KiB of the log. It now uses fresh, unfinished optimizer progress when that marker ages out. A 249-record regression also verifies that evaluation clears the estimate. [Regression and commands](docs/TRAINING-ETA-RESULTS.json)
- **Simulator.** Failed task details explain the reason and show a command for a disposable replay. Three Ubuntu QEMU/KVM guests returned the same digest for six refusals. An additional guest verified both Studio languages and a read-only MCP connection check. [Evidence](docs/SIMULATOR-REJECTIONS-RESULTS.json)

## 0.2.0-rc.2 · 2026-12-12

- The English and Russian READMEs lead with the current download and quick start. The showcase moves the Studio screen into the first phone viewport.
- **Next step** in Model Server links to the relevant action from import through OpenCode setup and request inspection.
- **Context too small** shows llama.cpp’s input and context token counts in the private dashboard and JSON export. Previously this rejection appeared as a generic engine error in the summary. [Request diagnostics](docs/MODEL-SERVER.md#inspect-client-requests)

## 0.2.0-rc.1 · 2026-12-12

- An interrupted deployment can resume after an upload reveals the GGUF cache layout. Placement uses that layout without changing the original operation identity. Main refreshes a held lease before any Node mutation and stops if renewal fails.
- The phone review found low contrast on the cluster player. Its play and stop states now have distinct, high-contrast controls.
- The hosted reproducibility check caught workspace-specific paths in the bundled motion script. The showcase was rebuilt with its own locked dependencies and compared byte for byte.
- Model placement can now reserve a node for a post-drain RAM check when its current model uses part of memory. Main also rechecks the installed engine build before reusing a held reservation, before switching, and while confirming activation. The regression tests cover both faults.
- **Find all 16 demonstrations in English.** Start the cluster animation right on the showcase or open its GIF. The directory also covers OpenCode, Model Server setup, CPU training, recovery and the parallel agent run. [Cluster animation](https://zoriyai.github.io/Robot-System/#cluster-flow) · [All GIFs](https://zoriyai.github.io/Robot-System/#demo-gifs)
- Some English and Russian showcase links opened the same historical GIF. Each now opens a localized edition, with explanatory subtitles over retained terminal and UI captures. The cluster diagram can play inline, and a phone-sized test checks every download and both language routes.
- Expose Main's ready Nodes, actual context windows, and a deployment dry run through separately authenticated MCP tools. Add the `robot-system-main` skill to teach OpenCode when to use them. [Guide](docs/CLUSTER-MCP.en.md)
- Deploy from the verified Main datastore to a Model Server Node attached through a trusted tunnel, with live capacity checks, model verification, and cache reuse. The first 32 GiB KVM Node ran Qwen3.8 27B Q4_K_M through the gateway. [Guide and live evidence](docs/CLUSTER-QUICKSTART.en.md)
- After restarting the model on the only Node, the gateway briefly returned `503 no_ready_replica` until the next health poll. The guide now checks the gateway catalogue before sending the first request after a switch. [Recorded behavior](docs/CLUSTER-NODE32-RESULTS.json)
- OpenCode can send a title request and an answer request at the same time. Main now reserves one bounded waiting slot per model. For overlong requests the gateway relays the engine's verified token counts. An optional Main policy sets a thinking default while preserving the client's explicit choice. [Cluster runbook](docs/CLUSTER-QUICKSTART.en.md)
- The phone regression now selects the cluster's primary heading and checks the new GIF link explicitly. Adding a second heading previously made the browser test fail.
- Placement now uses the verified KV layout of an already installed GGUF. The previous generic estimate could refuse a cached model that fit its Node.
- Prepare NAT or bridged Workstation profiles and assign IPv4 at first boot without DHCP. Workstation returned error -19 when launched from a session with `NoNewPrivs=1`. Verify the guest route, DNS and HTTPS from a successful boot. [Runbook](docs/MODEL-CLUSTER.en.md#prepare-workstation-guests)
- Serve streamed requests through one authenticated loopback gateway. Two local llama.cpp processes completed three requests, including one after the first process exited. [Instructions and scope](docs/MODEL-CLUSTER.en.md#connect-ready-replicas)

## 0.2.0-preview.36 · 2026-12-12

- **Node placement preview.** Check the RAM budget, missing bytes, disk, engine match, and report freshness. The test uses verified GGUF identities with fixture node reports.
- **Model sync and the custom volume.** Local sync resumes and verifies each complete package. The Robot-System image reopens using its own index and rejects damaged data. [Architecture and results](docs/MODEL-CLUSTER.en.md)

- **Flint reasoning budget.** In one SQL retry at the same 4,096-token output cap, a 1,024-token reasoning allowance produced 3/3 correct results in 142.44 seconds. [Conditions](docs/CPU-LARGE-MODELS.en.md#follow-up-runs)

## 0.2.0-preview.35 · 2026-12-12

- **Output limit before reply in Model Server.** The request history distinguishes it from a visible reply, refusal, tool call, or interrupted stream. The report retains measurements. [How to read the status](docs/MODEL-SERVER.md#inspect-client-requests)
- **OpenCode output budget in connection settings.** The dashboard keeps the exported configuration within the active context. OpenCode 1.19.0 loaded the exports and sent both chosen budgets. [Verification](docs/LARGE-CPU-MODEL-FOLLOWUP-RESULTS.json)
- **64 GiB follow-up runs.** We measured MTP for Qwen3.8‑27B in the same CPU profile, with first visible text, end-to-end time, generation throughput, and the score for each task. Flint 1.1 produced visible text on 1 of 3 requests and passed 6 of 13 checks at the 4,096-token cap. [Results](docs/CPU-LARGE-MODELS.en.md#follow-up-runs)

- **SQL task replay on the showcase.** The shared timeline uses measured events. Both languages have MP4 and GIF versions. [Playback](https://zoriyai.github.io/Robot-System/#cpu-model-sql-replay)

## 0.2.0-preview.34 · 2026-12-12

- **64 GiB runs for Qwen3.8‑27B and Flint 1.1.** Matched tests cover SQL, a RAM-constrained schedule, and incident analysis. The evidence records answers, verdicts, load time, response time, generation speed, and peak RSS. Both showcase languages show when generation used its budget before returning an answer. [Results and reproduction](docs/CPU-LARGE-MODELS.en.md)

## 0.2.0-preview.33 · 2026-12-12

- **Diagnose stdio connections before calling a robot skill.** The doctor reports the failed phase and opens the actual read-only device route. Eight fixture cases verified the handshake, errors and preserved queue. [MCP verification](docs/MCP-DOCTOR-RESULTS.json)
- **Compare native and guest training with matched resources.** Five paired CPU runs used four threads and the same pinned training data. Exact adapter hashes, time, RSS and held-out scores are available. [Training evidence](docs/CPU-LORA-NATIVE-KVM-RESULTS.json)

## 0.2.0-preview.32 · 2026-12-12

- **Suggest a smaller context when the RAM estimate exceeds the budget.** The panel shows a value that fits the same current estimate. Tested at 390 pixels in both languages with real Hugging Face metadata, supplied 23 GiB, and a check of the next context step. [Recorded check](docs/MODEL-CONTEXT-FIT-RESULTS.json)
- **Measure the 1.5B CPU LoRA trade-off.** Five alternating pairs in QEMU/KVM measured peak RSS, optimizer time, input throughput and 200 held-out intent selections. [Paired summary](docs/CPU-LORA-15B-PAIRED-SUMMARY.json)

## 0.2.0-preview.31 · 2026-12-12

- **Find your problem on the showcase.** The new table takes each situation to a useful action and its recorded verification. It links to the open user problems and their acceptance criteria. Both languages work with the same links to run evidence. [Showcase](https://zoriyai.github.io/Robot-System/#user-problems) · [Roadmap](docs/PUBLIC-ROADMAP.en.md#tasks-from-user-problems)
- **Read user JSONL examples by offset.** Corpus preparation used to retain the text of both splits, and training constructed a full list of rows for each epoch. The loader now retains byte offsets and hashes normalized instructions to catch duplicates. The trainer follows the saved shuffled order and reads just the current batch. Validation still reports the line of a malformed or overlong example. [Five-pair memory test](docs/SFT-CORPUS-MEMORY-RESULTS.json) · [Reloaded adapter in both environments](docs/SFT-INDEXED-TRAINING-RESULTS.json) · [Method](docs/CPU-TRAINING.en.md#how-jsonl-is-read-during-training)
- **Document the first contribution and a failed check.** Both guides show how to isolate a change, capture the correct Actions attempt and revert a merged change through a new PR. [Contributor guide](CONTRIBUTING.md#first-pull-request)
- **Verify a published skill through both Studio and MCP.** The same task ID returned the stored camera result over stdio. The shared queue kept its original record count. [Verification](docs/STUDIO-MCP-SHARED-QUEUE-RESULTS.json)
- **Replay a stalled write on both virtual controllers.** See the original console responses and the later readback. The attempted record reached disk in both runs even though Robot X could not confirm it at the time. [Console excerpts](docs/ROBOT-X-JOURNAL-REPLAY-RESULTS.json)
- **Wait for the journal response before clearing a draft.** Studio cleared the form when the HTTP request was accepted and missed the guest's uncertain-save message. It now tracks the specific console attempt and keeps the draft if that attempt has no save confirmation. A throttled QEMU write verified both languages and cold recovery of the same disk. [Before and after](docs/STUDIO-JOURNAL-WRITE-RESULTS.json)
- **Record hosted Ubuntu startup after the phase reporting change.** Five exact main runs kept ten boot receipts. The earlier failures still have generic timeout logs. The newer reports expose the readiness stage and the later verification outcome. [Hosted records and run IDs](docs/UBUNTU-HOSTED-STARTUP-FOLLOWUP-RESULTS.json)

## 0.2.0-preview.30 · 2026-12-12

- **Read a bounded GGUF header before importing from Hugging Face.** The old link preview used a generic context allowance for every choice. It now checks up to 64 KiB of the selected variant at its pinned revision, estimates the supported F16 or Q8 cache, and shows both disk and RAM guidance. The live phone check covered a single-file model, a four-part model, a quantization switch, and a retry after a failed inspection. Full SHA‑256 checks still gate library import. [Test data](docs/MODEL-HUB-CAPACITY-RESULTS.json) · [Guide](docs/MODEL-SERVER.md#compare-memory-before-downloading)

## 0.2.0-preview.29 · 2026-12-12

- **Reject an invalid journal read destination before doing disk I/O.** The block read previously queried the backend before validating the user buffer. The kernel now validates size and range first for both single-sector and mirrored reads. A host test exercises the same range predicate compiled into Robot X. [Console error policy](docs/ARCHITECTURE.en.md#console-error-policy-and-journal-recovery)
- **Run journal failure checks on both virtual controllers.** The former smoke suite used VirtIO only. The same cases now run on emulated AHCI, including old-disk migration in a copy and write stalls. Four KVM/TCG combinations completed 36 boots and preserved the original images. [All results](docs/ROBOT-X-JOURNAL-BACKENDS-RESULTS.json)

## 0.2.0-preview.28 · 2026-12-12

- **Build the release from its tag.** The old procedure depended on a separately assembled local kit. The same tagged source now drives the ZIP, ISO, CycloneDX inventory, checksums and notes. Hosted validation opens the archived Studio, boots Robot X twice on the same disk and compares the release asset digests before publication. [Workflow](.github/workflows/preview-release.yml) · [Reproduce the build](docs/RELEASING.en.md#rebuild-and-verify-a-tagged-release)
- **Check the registry copy automatically.** A release job tests an anonymous pull from GHCR and compares the four portable files with the GitHub release. Use the release ZIP or ISO for installation. [Download and verify](docs/RELEASING.en.md#extract-the-release-from-ghcr)

## 0.2.0-preview.27 · 2026-12-12

- **Find the firmware installed on Fedora.** QEMU launch and preflight previously looked only for Ubuntu-style raw firmware paths. They now select the matching Fedora QCOW2 files and copy variables into each guest run. The signed Fedora pair passed Robot X cold recovery, simulator API, and CPU training checks on the Ubuntu host. [Verification](docs/FEDORA-FIRMWARE-RESULTS.json)
- **Retain simulator failures that occur after Ubuntu starts.** The readiness callback previously prevented a later failure from being stored. Keep the readiness time and record the separate check outcome and phase. The KVM negative control retained `failed` in `check_contract` after the guest shut down normally. [Verification](docs/UBUNTU-STARTUP-PHASE-RESULTS.json)

## 0.2.0-preview.26 · 2026-12-12

- **Choose the CPU training seed.** Studio and the offline packager accept an unsigned 32-bit seed, store it in the payload, and include it in checkpoint compatibility checks. The 20 GiB guest ran 32 steps from a sealed ISO with seed 317. The default remains 142 for older packages. [Guest receipt](docs/CPU-TRAINING-SEED-RESULTS.json)
- **Audit a classification adapter on 200 bilingual requests.** Five alternating pairs with three seeds reloaded every adapter. The model went from 66/200 to 139–154/200. Report accuracy, four-class loss, and confusion counts per language. Validate exact and near lexical overlap with the training and original held-out splits. [Method](docs/CPU-TRAINING.en.md#reproduce-training-and-check-200-requests) · [Runs](docs/CPU-INTENT-AUDIT-RESULTS.json)
- **Show a real Model Server setup and four measured batch sizes.** The live 390 px walkthrough reaches an exact reply and the OpenCode configuration. The separate 40-request comparison publishes input speed, output speed, wall time and peak RSS. [Walkthrough](https://zoriyai.github.io/Robot-System/#model-server-panel) · [All samples](docs/MODEL-PREFILL-MICROBATCH-RESULTS.json)

## 0.2.0-preview.25 · 2026-12-11

- **Find unfinished checklist items.** Robot X lists pending records by their original IDs and Studio can filter completed rows while showing the guest's full progress count. [KVM, TCG and phone validation](docs/ROBOT-X-PENDING-RESULTS.json)
- **Cleanly stop Studio-owned jobs on SIGTERM.** SIGTERM previously exited Studio before its KeyboardInterrupt cleanup could cancel the guest. Studio now enters the same cancellation path for both signals. In the KVM check, QEMU exited and the saved disk retained its SHA-256. [Verification](docs/ROBOT-X-PENDING-RESULTS.json)

## 0.2.0-preview.24 · 2026-12-11

- **Replay the same editing task in two agents.** The English and Russian showcase includes the paired timer, tool events, independent scores and the unchanged result of the local timeout. [Test data](docs/AGENT-JOURNAL-REPLAY-RESULTS.json)
- **Measure CPU LoRA batch grouping.** Lower peak RSS in the local test accompanied mixed quality and timing. Preserve the default sampler. [Pilot results](docs/CPU-LENGTH-GROUPING-RESULTS.json)

## 0.2.0-preview.23 · 2026-12-11

- **Let one Model Server request wait.** A second authenticated client can wait up to 12 seconds. Further requests receive HTTP 429 and a retry interval. The admin summary shows queue time, time to first visible text, full response time, and reported generation rate. [Guest and phone checks](docs/MODEL-CLIENT-QUEUE-RESULTS.json)
- **Keep download links on the current prerelease.** GitHub Pages builds the Studio ZIP, ISO and SBOM links from the same tag that gates publication. Previously the main links remained on Preview 17 after newer releases.

## 0.2.0-preview.22 · 2026-12-11

- **Verify dependency artifacts and include a release inventory.** The MCP Actions job uses the Linux x86-64 CPython 3.12 hash lock, training wheel archives carry SHA‑256, and the kit contains the CycloneDX SBOM under its checksum manifest. [Downloads, negative check, and actual MCP run](docs/DEPENDENCY-INTEGRITY-RESULTS.json)
- **Generate the browser test inventory reliably.** The npm test harness now declares its version in the manifest and lock, allowing npm to generate its package URLs.

## 0.2.0-preview.21 · 2026-12-11

- **Show CPU LoRA progress as it runs.** The dashboard tracks training stages, the optimizer count and the input rate from the live VM. It preserves checkpoint and loss readings and links the final report. [Live QEMU and phone verification](docs/STUDIO-TRAINING-LIVE-RESULTS.json)
- **Read checkpoint ISO files from RAM-backed directories.** Studio previously refused checkpointing for an ISO in `/dev/shm`. The probe opens the selected regular file as filesystem input and accepts the path format used by both the dashboard and CLI.

## 0.2.0-preview.20 · 2026-12-11

- **Load settings from matched benchmarks.** With the same model, context, workload, llama.cpp build and vCPU count, the dashboard can highlight the lowest median among two or more profiles with at least three exact runs each. Loading the result fills the settings form, with a separate button to apply it. [Actual guest and browser checks](docs/MODEL-PROFILE-COMPARISON-RESULTS.json)

## 0.2.0-preview.19 · 2026-12-11

- **Continue interrupted Hugging Face downloads.** The guest retains partial GGUF files for the exact revision. A continued transfer checks its byte range, every complete SHA‑256 and GGUF headers before the library entry appears. If the source sends the full file, the transfer can start over when additional disk space permits. [Live VM proof and phone checks](docs/MODEL-DOWNLOAD-RESUME-RESULTS.json)

## 0.2.0-preview.18 · 2026-12-11

- **Inspect real Model Server requests.** After an external completion, the dashboard can show timing and token counts reported by the engine. The most recent 64 observations are visible with a dashboard key and can be exported as JSON. Request and response content is excluded. [Seven live request records and bilingual browser check](docs/MODEL-TRAFFIC-RESULTS.json)

## 0.2.0-preview.17 · 2026-12-11

- **Choose TCG and see simulator startup progress.** Studio shows the latest recognized guest stage and exports the startup report. The Skills KVM session reached the guest API and stopped cleanly. The Tools TCG session passed the full fixed simulator check. The bilingual mobile layout and the selected hosted TCG receipts are available on the showcase. [Live verification](docs/STUDIO-SIMULATOR-STARTUP-RESULTS.json) · [Hosted startup timings](docs/HOSTED-SIMULATOR-STARTUP.json)

## 0.2.0-preview.16 · 2026-12-11

- **Batch held-out answer generation for CPU training.** Training VM uses up to four examples per generation call, preserves per-example answer limits and keeps padding within the chosen context. The before and after tests returned the same decoded answers as the single-example path, including a partial last group. A fresh 20 GiB Training VM ran the normal offline ISO and reloaded the adapter. [Paired timings](docs/SFT-BATCHED-EVAL-RESULTS.json)

## 0.2.0-preview.15 · 2026-12-11

- **Show memory before activating an installed model.** The panel calculates the context cache for recognized Qwen3 GGUF layouts, includes estimated weights and workspace, and checks the current engine budget. Existing manifests and other formats can still use the general estimate. The selected F16 or Q8 type is checked again on launch. [Six engine readbacks and bilingual browser check](docs/MODEL-KV-CACHE-RESULTS.json)

## 0.2.0-preview.14 · 2026-12-11

- **Apply the measured weight layout on a known CPU and model.** Auto avoids repacking for Qwen3‑4B on i5‑13400F with four generation threads, four prompt threads and a 4096-token context. A paired series compared weight layout, flash attention, physical batch size and a 0.6B draft model. All 40 outputs matched. [Timings and scope](docs/MODEL-CPU-REPACK-RESULTS.json)

## 0.2.0-preview.13 · 2026-12-11

- **Exercise Robot X journal recovery over SATA.** A QEMU-only q35 lab image accepts an explicitly tagged journal on the emulated ICH9 controller with the expected sector size and header. Both KVM and TCG recovered the same state and refused the wrong disks without changing them. The production ISO uses VirtIO. [Design](docs/ARCHITECTURE.en.md#qemu-sata-journal-experiment) · [Recorded results](docs/ROBOT-X-SATA-RESULTS.json)

## 0.2.0-preview.12 · 2026-12-11

- **Benchmark a follow-up in Model Server.** The built-in registry task runs two streamed requests with an identical prefix. It reports both first-text times, both total times, reused input tokens and reference accuracy. The result is saved and exported with the other measurements. [QEMU/KVM measurements](docs/MODEL-WARM-PREFIX-RESULTS.json)
- **Keep section links intact on GitHub Pages.** The two published presentations now send anchored guide links to the matching section of the GitHub document. The standalone HTML still uses local documentation paths.

## 0.2.0-preview.11 · 2026-12-11

- **Choose two JSONL files in Studio.** Users previously entered both paths. The file picker now copies each split through an authenticated loopback route, reports incomplete transfers, and passes the saved copies to the existing offline package builder. Manual paths are available under the form. A Chromium run in both languages verified the selected data hashes and the new ISO hash. [Result](docs/STUDIO-TRAINING-FILE-RESULTS.json)

## 0.2.0-preview.10 · 2026-12-11

- **Recover a faulted Robot X console.** An invalid instruction in the ring‑3 console previously stopped the guest. The first such exception now clears the user stack and reenters the immutable console, which reopens the existing state disk. A second exception stops the console. KVM and TCG both reproduced the recovery and confirmed that the saved note and checklist remained readable, a new command worked, and the recovery limit was enforced. The ordinary production boot still performs cold disk recovery. [Checks](docs/ROBOT-X-CONSOLE-RECOVERY-RESULTS.json) · [Design](docs/ARCHITECTURE.en.md#console-exception-recovery)

## 0.2.0-preview.9 · 2026-12-11

- **Build a private training ISO in Studio.** Creating a JSONL training package previously required the command line. Studio now validates both splits, packages the selected Qwen2 snapshot and CPU dependencies, and makes the resulting ISO available after a reload. Chromium checked both languages. A 20 GiB QEMU/KVM guest consumed the selected ISO, trained for 24 steps and raised exact held-out answers from 3/12 to 10/12. [User guide](docs/CPU-TRAINING.en.md#build-the-training-iso-in-studio) · [Live verification](docs/TRAINING-STUDIO-PACKAGER-RESULTS.json)
- **Browser disconnects.** Reloading Studio sometimes printed a traceback when the old tab closed its in-flight status request. The response now treats that client disconnect as complete. The rerun passed after the page restarted and selected its saved ISO. Opening the training package disclosure now triggers its first check, avoiding an extra request at Studio startup.

## 0.2.0-preview.8 · 2026-12-11

- **Measurements survive a reload.** Speed checks were previously held in the current browser tab. The dashboard now saves the last 24 results on the guest disk, compares measured settings for the matching workload/model/context, and exports a JSON. Four results survived a cold boot of the same VM, page reload and export. If saving fails, the result stays visible in the browser. The export includes fixed-test scores, timestamps, settings and metrics. [Verification](docs/MODEL-BENCHMARK-HISTORY-RESULTS.json)
- **CPU preset measurements.** Qwen3‑4B on a 32 GiB, four-vCPU Ubuntu guest completed 48 fixed trials with matching responses. N‑gram/F16 increased median repeated-JSON decode from 13.574 to 25.432 tokens/s and reduced total task time from 9.262 to 5.839 s. Standard/F16 completed registry and camera tool fixtures faster. View each result with its quality and observed scope. [Measurements](docs/MODEL-CPU-PRESET-RESULTS.json)

## 0.2.0-preview.7 · 2026-12-11

- **Model Server live memory.** The import and launch screen previously showed an estimate only. The running model now reports its actual cgroup charge, peak, cap and swap. The launch estimate stays visible if the kernel counters are unavailable. A separate engine version check prevents the previous model's readings from appearing during a switch. [Panel guide](docs/MODEL-SERVER.md#read-live-memory)
- **Verify the running engine.** Two live Qwen GGUFs provided cgroup readings and a provider stream in a 32 GiB QEMU/KVM guest. Re-applying settings kept the same running PID. Stopping cleared active memory, and the next model received a fresh reading. A test harness initially caught a transitional sample with the job marked complete; it now waits for the active model and stable engine revision before recording a measurement. [Memory observations](docs/MODEL-MEMORY-RESULTS.json)

## 0.2.0-preview.6 · 2026-12-11

- **Simulator startup diagnostics.** A missing QEMU control socket and an Ubuntu guest that has yet to report ready used to end with a generic boot failure. Startup now records each milestone, the readiness deadline, and fixed kernel or cloud-init labels from the end of the local console. The report omits local paths, credentials and raw console data. CI retains it for successful runs as well as failures that reach QEMU. [Troubleshooting](docs/ROBOT-SIMULATION.en.md#when-the-simulator-is-still-starting)
- **KVM and TCG readiness.** Added a repeatable trial runner and bilingual chart. Five fresh boots per accelerator reached the guest readiness message in a median of 10.201 s in KVM and 111.152 s in TCG. Each 0.100 s measurement is the local QEMU control socket appearing. All ten separately passed the authenticated HTTP checks. The intermittent startup issue remains open across other environments. [All samples](docs/UBUNTU-SIMULATOR-STARTUP.json) · [Issue #37](https://github.com/ZoriyAI/Robot-System/issues/37)

## 0.2.0-preview.5 · 2026-12-11

- **First launch and recovery.** The overview explains which of four workflows solves a visitor's task. The 20-second Studio tour shows an actual KVM run, checklist, and cold reopen. The guides explain current buttons and link directly to their evidence. [Guide](docs/USER-GUIDE.en.md) · [Tour and verification](docs/DEMONSTRATIONS.en.md#first-studio-launch-and-cold-reopen)
- **Host readiness.** Studio used to give the same KVM error for a missing device and a device that the current session could not open. The doctor now probes the API and reports the reason. The browser saves a JSON of the host checks. [Troubleshooting](docs/STUDIO.en.md#when-kvm-is-unavailable)
- **Bilingual seed checklists.** An actual Studio run showed Russian starter tasks with the English UI. Fresh disks now select the current Studio language. The console default is English and the Russian example can be selected explicitly. The live run checked both languages and reopened a saved disk. [Verification](docs/STUDIO-FIRST-LAUNCH-RESULTS.json)
- **Public downloads and figures.** Historical tooling linked a draft as a release and surfaced the older Stories260K experiment before current Qwen results. The showcase now links the draft to its tagged source, waits for both public installer assets, and builds the Qwen table from its evidence. Corrected a broken Russian heading link and the browser test's ambiguous glossary selector when the troubleshooting panel was added. A long Russian chart heading widened the 320 px layout and a redundant changelog link made the target ambiguous. Both were corrected and the rendered pages are checked together.
- **Issue intake and local monitoring.** Added a user-problem form and a small proposal template. The local review reads public issue and discussion metadata and keeps metrics without denominators unknown. [Process](docs/PROBLEM-DRIVEN.md) · [Weekly status](monitoring/status.md)

## 0.2.0-preview.4 · 2026-12-11

- **Robot X slow-storage recovery.** The previous draft sometimes reported an uncertain journal append after recovering an interrupted write. The same symptom was reproduced with QEMU write throttling. The driver now uses a bounded guest timer deadline. Delayed writes and both durability flushes must complete before acknowledgement. A longer stall remains unacknowledged and blocks further writes in that session. Nine TCG boots verify cold recovery, slow completion, and the stalled path. [Evidence and procedure](docs/ROBOT-X-STORAGE-RESULTS.json)
- **Hosted package setup.** The first exact main attempt stopped at an HTTP 403 from a third-party package source before QEMU ran. Both guest jobs now use Ubuntu's archive for their Ubuntu packages. The job uploads boot evidence only after reaching the boot step. [Failed run and retry](https://github.com/ZoriyAI/Robot-System/actions/runs/48819339570)
- **Release continuity.** The `preview.3` tag remains attached to the draft. Its verified JSONL training, signed Ubuntu images, and Model Server recovery ship in this prerelease.

## 0.2.0-preview.3 · 2026-12-11

- CPU LoRA accepts a local UTF-8 instruction/response JSONL package. It checks data and memory before loading weights, reports held-out loss and greedy answers, and can continue after interruption. [Example and real results](docs/SFT-RESULTS.json)
- Model Server leaves unchanged settings active and restores the previous model after a failed replacement when memory permits. [Paired trials](docs/MODEL-ACTIVATION-RESULTS.json)
- Studio authenticates Ubuntu checksums with Canonical's signature and reuses completed downloads across the Ubuntu workflows. [Image validation](docs/UBUNTU-IMAGE-RESULTS.json)

### Errors, fixes, and verification

| Observed issue | Correction and verification |
| --- | --- |
| The LoRA profile only accepted the bundled intents. Input validation and memory needs for private instruction/response data were missing. | Separate bounded JSONL splits reject duplicates and invalid lengths. A 2 GiB guest refused the job before weights loaded. The 20 GiB VM matched native CPU output and cold-resumed at step 8. |
| The frozen Qwen2.5 base model gave zero exact answers on the sample after four or ten epochs, even as its loss fell. | Used the instruction-tuned snapshot with its chat template. The controlled example rose from 3 to 10 out of 12, with the majority answer baseline at 4. Both model variants remain in the evidence. |
| Full vocabulary projection evaluated the entire padded sequence. An elementwise gradient check flagged very small FP32 differences between matrix shapes. | The trainer projects assistant target positions. On the reference batch, 298 positions became 3 and median forward/backward time went from 11.421 to 8.292 s. The loss difference was 4.77 × 10⁻⁷. Relative gradient L2 was 1.01 × 10⁻⁵. |
| Submitting unchanged settings restarted llama.cpp. A missing next model left the previous connection offline. | The same healthy engine stays loaded. Median repeated settings activation went from 1,411.4 to 4.8 ms in five alternating pairs. The missing-file check restored the previous model and streamed a reply with the previous client configuration. |
| Ubuntu checksum validation trusted an unsigned list. Simulator and Model Server could miss a completed Studio download. | First verify the signature with the pinned Canonical key. Reuse the signed download after it completes. The simulator ran on the signed image and both VM installers selected its exact hash. |

## 0.2.0-preview.2 · 2026-12-11

- The first page leads with the four problems Robot-System addresses. Each workflow has a practical explanation, first-run guide, measured result, and a glossary in both languages.
- A Training VM can save and continue local CPU LoRA from an optimizer step. Studio presents the current step, retains cancelled artifacts, and restarts the original guest disk. [Live run](docs/LORA-RECOVERY-RESULTS.json)
- Robot X reads the two mirrored journal sectors together. The before-and-after chart includes both the populated disk and mixed standard-checklist results. [Paired measurements](docs/ROBOT-X-PAIRED-RESPONSE.json)

### Errors, fixes, and verification

| Observed issue | Correction and verification |
| --- | --- |
| Stopping a fine-tuning run discarded completed optimizer steps because the trainer only saved the final adapter. | An explicit checkpoint interval saves the adapter, AdamW, RNG, and sampler state atomically. A QEMU/KVM guest killed at step 8 resumed on the original disk to step 32 and produced identical final tensors. |
| A write stopped before the checkpoint was published, or a committed file was damaged. | A partial staging directory is ignored. A committed file with a wrong checksum is rejected, as is a checkpoint with different training settings. Native CPU tests interrupted a real partial write and verified identical tensors after multiple resumes. |
| Clicking **Prepare training VM** immediately after editing its checkpoint interval could do nothing. Input had already been checked, and blur fired a second check that disabled the button during the click. | Studio checks the edit once. A 390 px Chromium run started on the first click, stopped, switched languages and resumed from step 8. The browser suite exercises the click sequence. |
| Older LoRA ISOs lack the checkpoint-aware trainer. | Training requirements and the CLI ask for a rebuilt ISO before launching a checkpointed job. The original no-checkpoint workload still accepts its legacy package. |
| The populated Robot X journal issued two reads per mirrored record. | Read the two sectors in one request and verify both copies. Seven TCG boots passed journal recovery, corruption rejection, legacy migration, and snapshots. Median first journal reply for 96 tasks was 330.6 → 225.1 ms. On the standard checklist it was 129.0 → 178.3 ms in this series. |
| A first-time visitor could not tell which problem each profile solved. The introduction named components before giving outcomes. | The new first screen and four linked walkthroughs put the user's task first, explain common terms, then show requirements, commands, results, and current verification scope. |
| The hosted Chromium check placed the Russian demo button at 634.5 px. The new introduction wrapped to more lines with the runner's fonts. | Shortened first-screen copy and tightened vertical spacing on phones. The complete explanations remain in the four walkthroughs. |

The first native corruption test used a different ISO manifest and hit the expected settings rejection before reading the tensors. The test used the original manifest on the second pass and reached both rejection paths. A presentation build with symlinked dependencies embedded machine-specific dependency paths in the JavaScript comments. A build with the pinned packages installed locally reproduced the bundle. Two browser checks still used the original link and demo title. They now exercise the new workflow links and heading. [Training results](docs/LORA-RECOVERY-RESULTS.json) · [Browser checks](tests/browser/regression.spec.js)

## 0.2.0-preview.1 · 2026-12-11

- Viewfinder Studio defaults to English and switches to Russian in place. The current guest and unsaved form inputs stay open.
- A Skills workspace publishes immutable skill versions, runs them through the existing simulator queue, and shows original results alongside a single durable retry.
- The simulator's control socket now works from deeply nested installation folders.
- Model Server separates its engine lifecycle, GGUF library, and measurements into their own modules.
- `collect_report.py` records first-run evidence and compares a Model Server library before and after a guest reboot.
- `benchmark_robot_x.py` measures boot-to-console and journal replies with one boot image and identical initial journal disks. [Five raw repetitions](docs/ROBOT-X-RESPONSE.json)

### Errors, fixes, and verification

| Observed issue | Correction and verification |
| --- | --- |
| A simulator installed in a deep folder failed with `AF_UNIX path too long`. The absolute socket address exceeded Linux's limit. | Reused short relative socket binding and descriptor-based connection. Live Studio started its Ubuntu guest from a nested extraction. [Studio run](docs/STUDIO-SKILLS-RESULTS.json) |
| The simulator stop request reached Ubuntu, but Studio's seven-second grace period could expire before power-off. | The Ubuntu simulator now has a 20-second grace period. Live Studio stopped it with exit code 0 and zero fallback signals. [Studio run](docs/STUDIO-SKILLS-RESULTS.json) |
| A failed or interrupted task had a saved result but no dedicated retry action. | SQLite records the new attempt and lineage atomically. Six simultaneous API requests and replay after process restart retained one ID. Browser and Ubuntu checks preserve the original error. [Queue test](tests/test_robot_tasks.py) · [Studio run](docs/STUDIO-SKILLS-RESULTS.json) |
| The header still used a translated product name. | Viewfinder Studio and Model Server keep their product names in both languages. Browser tests check that the language switch preserves the running Robot X session and the form. [Browser regression](tests/browser/regression.spec.js) |
| Model Server showed a generic measurement failure when a 158-token prompt exceeded a 128-token model context. | The dashboard shows both counts. The native guest returned HTTP 422 with `measurement_context`. A model with a longer context completed the measurement. [Native result](docs/MODEL-SERVER-RUNTIME-RESULTS.json) |
| Rebuilding the FAT boot image between timings produced different disk bytes. | Build one read-only boot image. Copy the same base journal for each pair and compare SHA-256. Five fresh boots and five reopens passed. [Raw results](docs/ROBOT-X-RESPONSE.json) |

During verification, the extracted GGUF module initially lacked its `re` import. The import was restored and the model tests passed. Playwright's bundled browser path was missing, so the browser checks used installed Chrome. The showcase screenshot assertion now waits for the lazy image to decode before checking its width. The default local assistant endpoint refused the connection. The running Huihui model supplied the queue review.

- Edited the Russian guides and kept original product names. Documented Model Server as the fourth profile and added a rented-VM verification checklist in both languages.
- Redesigned the showcase opener with real Robot X and Model Server screens, responsive phone captures, and a keyboard-accessible switch that respects reduced motion.

## 0.2.0-beta.6 · 2026-12-11

- Added a bilingual Model Server import panel for the catalog, public Hugging Face GGUF links, and local GGUF files. It shows disk capacity and estimated runtime memory before adding a model.
- Added complete split-GGUF imports from pinned Hugging Face revisions with per-file size and SHA‑256 checks and atomic registration. The active model can keep serving during import.
- Made the release chart checks use the number of reported measurements from the release data, while retaining assertions for historical results.
- Added a recorded import walkthrough, bilingual guides, and a public verification receipt.

## 0.2.0-beta.5 · 2026-12-11

- Added the CPU Model Server installation profile for Ubuntu x86-64 guests, with local QEMU setup and a guest installer for rented VMs.
- Added a verified GGUF library, one active engine with a cgroup memory limit, and OpenCode provider settings over SSH.
- Verified a cold Studio resume and a local OpenCode read-and-edit task. Published bilingual setup instructions and CPU benchmark charts.

- Separated llama.cpp prompt and generation threads in Model Server. Added independent repack, N‑gram and lower-memory context cache settings, plus a pinned Qwen3‑4B catalog entry.
- Added performance presets and three repeatable in-panel tasks with per-phase timings and reference checks. The camera tool trial scores both the read and the requested update.
- Refreshed the Robot X, CPU LoRA, MCP and parallel agent replays. Added GIF guides for Model Server setup and the measured N-gram preset.
- Reduced the simulator camera task's median input size from 477 to 136 tokens. Published single-stream CPU tuning, stock Linux comparisons and model measurements in the showcase.

## 0.2.0-beta.4 · 2026-12-11

- Robot X starts and shuts down from deeply nested Studio installations. QEMU uses a short monitor socket name inside its run directory.

- The bilingual showcase opens with a real Studio screenshot, direct ZIP download, and an on-demand video of the verified MCP workflow. The language switch keeps the current section.

- Studio shows separate entry points for the workspace, installation, and diagnostic tools. Pick 20, 30, or 50 GiB for CPU training or enter a custom value. Editing RAM checks the configured operation only.
- Robot X reports completed and total checklist tasks in its workspace status. Studio shows the count. QEMU checks the count after a cold boot.

## 0.2.0-beta.3 · 2026-12-11

- Run one simulator skill through MCP in Studio and recover the same task ID and result from the Robot X journal after a cold boot.
- Reproduce the published simulator response contract in a TCG guest on pull requests.
- Check the model operation policy against both documentation languages in CI.
- Keep Studio's job lifecycle and prerequisite checks in independent modules with the same HTTP and CLI behavior.
- Verify recovery, legacy migration, and repeat completion on compacted journals in seven real TCG boots. Test interrupted mirrored writes at every sector boundary.

## 0.2.0-beta.2 · 2026-12-11

- Cancel Studio builds, downloads, simulation, training and Robot X without leaving a running guest process. Studio retains logs and partial artifacts.
- See requirements beside each operation, with separate checks for build-only activities and KVM-backed launches.
- Verify the public presentation in CI at 320, 390, 768 and 1440 px. Commands can be focused and copied, and the site respects the system motion preference.
- Start with a direct download and two real demonstrations in both READMEs. The clips show cold recovery in Robot X and CPU LoRA progress with held-out results.
- The public presentation shows Studio, the Robot X ISO, Skills and MCP, and links to the public roadmap.
- QEMU verification accepts asynchronous QMP events before the monitor greeting.
- Use the Russian and English guides from the README and the public presentation.
- Recover an interrupted Robot X append with the mirrored RBTLOG02 journal. Migrate older disks or continue a full session from a compact snapshot while keeping the source disk.
- Cancel queued and in-flight tasks before the adapter commits changes. The simulator reports a timeout at the next checkpoint and retains existing receipts when the database reaches its task limit.
- Use an independent snapshot lease for device actions. The virtual drive rejects steps outside its workspace and can latch its emergency stop during another adapter operation.

## 0.2.0-beta.1 · 2026-12-11

First beta for Linux x86-64 and QEMU.

### Added

- Pull requests boot a real Robot X guest with TCG and publish recovery evidence.
- New Robot X disks hold up to 1,024 records. Studio can copy a legacy journal and import a versioned checklist while preserving its source disk. Studio restores the most recent panel when reopened.
- The Ubuntu simulator stores external task IDs, statuses and results in SQLite. A repeated submission returns the same receipt.
- Versioned skills and the optional MCP stdio adapter run a bounded set of simulated operations.
- The virtual drive reports its pose, plans a straight-line route and latches emergency stop until explicitly reset.

### Fixed

- Automated guest reads use an uninterrupted console pipe and wait for QMP shutdown acknowledgement.
- Updated esbuild, Transformers and Accelerate. Revalidated the CPU-only LoRA payload with the updated dependencies.

### Compatibility

Linux x86-64 with QEMU is the supported beta target. Native VMware, physical device adapters and live media pipelines have their own open acceptance tasks. [Release process](docs/RELEASING.md) · [Roadmap](docs/ROADMAP.md)

## 0.1.0-alpha.2

- Viewfinder Studio provides a local graphical installer, a Robot X workspace and diagnostic utilities.
- Robot X builds a compact UEFI ISO. Studio or the CLI installs it into VM disks.
- Measured CPU training results include a repeat launched from Studio and reproducible CSV exports.
- GitHub Discussions and a public contributor audit give newcomers a place to share feedback and reproducible runs.

## 0.1.0-alpha.1

First public engineering preview.

- Robot X boots through UEFI and reaches a ring-3 console. The guest writes a checklist, session description and notes to VirtIO and recovers them at the next cold boot.
- Ubuntu training profiles support configurable CPU, RAM and storage. Published CPU LoRA runs cover Qwen2.5‑0.5B at 20/30/50 GiB and 1.5B at 50 GiB.
- The simulated robot exposes an API for a local language model and verifies the applied virtual-camera state.
- The GitHub project includes an English/Russian overview, a handbook, benchmark receipts and a browser demonstration.

Native VMware and physical robot acceptance remain separate. [Roadmap](docs/ROADMAP.md)
