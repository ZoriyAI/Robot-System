# First regular Robot-System release

[Русский](FIRST-REGULAR-RELEASE.md) · [Release process](RELEASING.en.md) · [Acceptance issue #136](https://github.com/ZoriyAI/Robot-System/issues/136)

**Choose a task. Robot-System guides the setup.** The first regular `v0.2.0` should give a newcomer a useful result on verified Linux x86-64 and QEMU configurations. Viewfinder Studio is the starting point. State resource requirements and the next action at each step, generate settings the application can determine, and keep optional technical detail close to its action.

## What has to pass

| Gate | What a successful run must show |
| --- | --- |
| Clean Linux GUI start | Use the public candidate ZIP and ISO on a separate clean Linux setup. Verify SHA-256 and follow the published instructions. In Studio, choose a workflow, read preflight and start it without editing configuration. Open Main from Studio and try the attached help and keyboard navigation at phone and desktop widths. Record the first usable result, where help was needed, and the exact tag and commit. |
| Robot X | Import and cold-boot the public ISO in QEMU. Complete a checklist item and write a note. Power off the guest and re-open the same disk. The previously saved state is visible in the workspace. |
| CPU Training VM | Use a prepared dataset and the documented CPU/RAM profile. Produce an adapter or use the documented resume path, then verify an output on held-out data. Keep the exact guest and package configuration and measured run. |
| Simulator and MCP | Start the simulator from Studio. Discover its tools, run a real authorized skill, verify the result and test a refused action. Keep the saved task result after the supported restart path. |
| CPU Model Server and OpenCode | Import an explicitly selected GGUF, exercise a memory rejection, start a fitting model and complete a real OpenCode request. Read the declared context limit on the CPU profile. |
| Main and cloud Bot Node | Use an existing stock Ubuntu cloud guest, connect with a verified SSH fingerprint and recover a deliberate disconnect. Reinstall the chosen Bot Node, verify the same instructions and pairing, run native MCP, and check maintenance, background requests, diagnostics and the advertised placement policy. |
| Upgrade and rollback | Save the material state, update from the previous candidate and verify the result. Restore the previous app from its retained files and open its original data. Re-open the newer profile independently. |

Use exact candidate artifacts and independent evidence for all advertised modes. Current RC measurements are useful starting points. Candidate acceptance binds the real result, source commit and artifact digest. Native CUDA, Workstation and physical Robot X equipment have separate support verification. Automatic weight delivery and promotion of a new controller have their own cluster milestones.

## Publish from the accepted candidate

Record the checks in `docs/STABLE-RELEASE-ACCEPTANCE.json` for the final reviewed release commit. Use schema 1, the intended `release`, the annotated `candidate_tag` and exact `candidate_commit`, the SHA-256 of the candidate Studio ZIP and Robot X ISO in `candidate_assets`, and each passed workflow with a tracked result path and its SHA-256 in `checks`. The release gate accepts documentation and release presentation changes after the candidate. A runtime or build change needs a fresh candidate check.

Keep the normal public release tag `v0.2.0` under the protected GitHub release process. Verify its GitHub assets, SHA256SUMS, archive/ISO checks, the matching GHCR image and the English and Russian showcase anonymously. This is the first regular product release in the 0.x development line. [SemVer 2.0.0](https://semver.org/#spec-item-4) · [GitHub release flags](https://docs.github.com/en/repositories/releasing-projects-on-github/managing-releases-in-a-repository)

## Direction after the first release

| Stage | User outcome | Proof to collect |
| --- | --- | --- |
| Easier first run | A newcomer reaches a model answer, a simulation action or an installed workspace through Studio. | Browser walkthroughs with visible next steps, time to first useful result and recovery from a common setup error. |
| More useful clusters | Main sends verified model weights, keeps a matching standby, and gives operators explicit local/cloud control. | Actual transfer and cache byte counters, two matching replica runs, privacy isolation and a reproducible placement policy. |
| Broader installation support | Repeat the same workflow on verified VMware, supported GPUs and other requested Linux environments. | An independent installation receipt for each supported platform and a known path back to the previous version. |
| Physical robots | A real board boots Robot X and works with documented peripherals and safe control. | Cold recovery, supported device discovery, fault handling and stop behavior on named hardware. |
