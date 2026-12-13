# Release process

[Русский](RELEASING.md) · [English documentation](README.md)

[Changelog](../CHANGELOG.md) · [Roadmap](ROADMAP.en.md) · [GitHub Actions](https://github.com/ZoriyAI/Robot-System/actions) · [Releases](https://github.com/ZoriyAI/Robot-System/releases)

Use the [first regular release checklist](FIRST-REGULAR-RELEASE.en.md) to verify the exact public candidate, first GUI launch and safe rollback.

## Version and release channel

Use an annotated Git tag of the form `v0.2.0-preview.N` for a public engineering preview. Increase `N` for each new build and use a human-readable GitHub title such as “Robot-System 0.2.0 Preview 4.” Link directly to the published tag. Mark it **Pre-release** in GitHub.

Use `v0.2.0-rc.N` once the announced stable scope is fixed, a fresh independent first run for that scope is documented, and the required recovery and release checks pass. A release candidate is suitable for the final validation round. Publish `v0.2.0` after acceptance of the same scope.

SemVer orders `0.2.0-beta.6 < 0.2.0-preview.2 < 0.2.0-preview.10 < 0.2.0-rc.1 < 0.2.0`. The `v` belongs to the Git tag. The counter is numeric and GitHub's publication flags are separate. Preserve existing tags and assets. If a numbered draft fails verification, leave it unpublished and use the next number for the corrected commit. [SemVer 2.0.0](https://semver.org/#spec-item-9) · [.NET 11 release history](https://github.com/dotnet/core/blob/main/release-notes/11.0/README.md) · [GitHub releases](https://docs.github.com/en/repositories/releasing-projects-on-github/managing-releases-in-a-repository)

## Prerelease criteria

- **Clear first launch.** The public Studio archive and a separate ISO are downloaded, verified against SHA256SUMS, and launched from a newly extracted folder on Linux x86‑64. Studio specifies necessary dependencies.
- **Cold recovery.** The same guest disk undergoes two separate launches. Saved marks, notes, and work context are re-read. UART and `result.json` are preserved.
- **Data updates.** Confirmation of reading the old disk, creating a copy for migration, and reading the new checklist version. The previous release and its disks are kept for return.
- **Measurements.** CPU-learning speed relates to a specific configuration and library version. The guest re-evaluates the saved adapter. CSV and JSON store the measurements.
- **Integrations.** An authorized external task, a repeat with the same ID, a result after process restart, and a skill version call via MCP are checked. The drive and route in this prerelease are virtual.

## Publication

1. Open a PR. Check the sources and the cold boot of Robot X in GitHub Actions. Check the download of `robot-x-tcg-evidence` and the exact commit.
2. Launch a KVM check and scenarios affected by the change. Use a new test disk and record the hypervisor, build, and result.
3. Update README, CHANGELOG, roadmap, and the public demo if the user scenario changed.
4. After the four source jobs pass on main, push the annotated tag for that exact commit. The release workflow builds from the tag and opens a draft after verifying the archive and ISO under QEMU/TCG.
5. The workflow compares the draft asset digests with the build, publishes the selected release channel and waits for the Pages deployment of the same commit. It can retry that deployment once. The Pages step is skipped when main has already advanced. It checks an anonymous pull of the matching GHCR image in a separate job.
6. Download the public files without signing in. Verify `SHA256SUMS`, open the receipt and compare its `source_commit` with the full commit on the tag. Open the English and Russian showcase pages.
7. Record version limits and known issues. VMware, Windows/macOS, and real controllers require separate verification on the respective platform.

### Rebuild and verify a tagged release

If you want to use the system, download the Studio ZIP or Robot X ISO and the SHA-256 manifest from GitHub Releases. The following procedure is for checking how a release was made. On Ubuntu x86-64 install the [Studio and ISO prerequisites](STUDIO.en.md) including OVMF, QEMU, GCC, binutils, xorriso, Git, Python and npm with the `npm sbom` command. Use a fresh directory and set `tag` to the published preview you are checking.

```bash
tag=v0.2.0-preview.28
lab=$(mktemp -d)
git clone --depth 1 --branch "$tag" https://github.com/ZoriyAI/Robot-System.git "$lab/source"
cd "$lab/source"
commit=$(git rev-parse "$tag^{commit}")
python3 -B .github/scripts/build-preview.py --tag "$tag" --commit "$commit" \
  --output "$lab/release" --work "$lab/verification"
(cd "$lab/release" && sha256sum --check --strict SHA256SUMS)
```

The script opens Studio from the archived ZIP, boots the new ISO and reopens Robot X with the same saved disk. `PREVIEW-VERIFICATION.json` names the tag, full commit and checks that passed. Check each build against the manifest produced for that build. ISO timestamps can differ between independent builds of the same tag. [Public release workflow](https://github.com/ZoriyAI/Robot-System/actions/workflows/preview-release.yml)

### Extract the release from GHCR

Use the registry route if you already work with Docker. The image carries the Studio ZIP, Robot X ISO, proof and SBOM in `/release`. Copy the files out of the image.

```bash
image=ghcr.io/zoriyai/robot-system:v0.2.0-preview.28
docker pull "$image"
docker image inspect --format '{{index .RepoDigests 0}}' "$image"
bundle=$(mktemp -d)
container=$(docker create --entrypoint /distribution-only "$image")
docker cp "$container:/release/." "$bundle/"
(cd "$bundle" && sha256sum --check --strict SHA256SUMS)
```

Compare the digest printed by Docker with the release workflow result. `RELEASE-SHA256SUMS` is the complete GitHub release manifest. The image’s `SHA256SUMS` covers the four files it contains. The normal Studio and ISO instructions apply to the extracted files.

### Review the software inventory

The release kit includes `Robot-System.cdx.json`. It lists the libraries in the MCP and CPU LoRA wheel locks, the showcase build and browser tests, and the pinned llama.cpp distribution. Ubuntu guest packages and the model you choose have their own source and checksums. Verify the SBOM using the same `SHA256SUMS` as the Studio ZIP.

To generate the inventory from an exact source tag, use Node.js with npm and run:

~~~bash
python3 -B build_release_sbom.py --tag v0.2.0-preview.22 --output ./Robot-System.cdx.json
~~~

The Linux x86-64 CPython 3.12 wheel verification fetched 28 MCP and 47 CPU training archives with required hashes. It installed the MCP set offline and called a real Robot-System skill over stdio. Pip refused a test copy with altered bytes. The generated inventory passed the official CycloneDX 1.5 JSON schema. [Verification](DEPENDENCY-INTEGRITY-RESULTS.json) · [CycloneDX 1.5](https://cyclonedx.org/docs/1.5/json/) · [pip hash verification](https://pip.pypa.io/en/stable/topics/secure-installs/)

## Return to the previous release

Unpack the old ZIP into a separate folder. For the older Robot X version, use the source disk of that version. Leave the disk with added entries of the new checklist version in the new release folder and open it again with the new version. Preserve the release history and source data.

Requests and priorities are tracked in [roadmap](ROADMAP.en.md) and [Issues](https://github.com/ZoriyAI/Robot-System/issues). Installation scenarios, questions, and reproduction reports can be discussed in [Discussions](https://github.com/ZoriyAI/Robot-System/discussions).

## External verification

Download the ZIP or ISO and `SHA256SUMS` from the same release. Open the release on the target machine and keep its `result.json` from the first run. In the following command, set `RELEASE_TAG` and `RELEASE_COMMIT` to the release's tag and full commit, then adjust the artifact and result paths.

~~~bash
python3 -B collect_report.py --profile robot-x --environment qemu-kvm \
  --release "$RELEASE_TAG" --commit "$RELEASE_COMMIT" \
  --asset Viewfinder-Studio-linux-x86_64.zip --checksums SHA256SUMS \
  --result /path/to/result.json --output report.json
~~~

The report includes the asset digest, operating system, architecture, tool availability, guest receipt checks, and the execution environment supplied by the operator. Read it before sharing. For native VMware Workstation, select `vmware-workstation`. Include the host OS and Workstation version, the `training.vmx` used, first power-on and guest boot outcomes, and whether the guest rebooted from the same disk. Keep hostnames, local paths, tokens, and personal logs out of the published report.

Send an independent report with a short account of where the run succeeded or stopped. For a provider VM use the [Model Server checklist](MODEL-SERVER.md#verify-on-a-rented-vm). [Discussions](https://github.com/ZoriyAI/Robot-System/discussions)

## Performance release gate

Every planned feature or performance release must demonstrate at least one measured user-facing improvement on a defined workload without an unapproved regression in correctness, recovery, safety or quality. Urgent corrective releases must state honestly if no speedup was measured. Do not invent an overall score. Compare CPU throughput, peak RSS, elapsed time, Robot X boot/recovery latency and Studio request count as separate metrics. For promoted CPU/kernel timing or memory claims, use five or more controlled, interleaved repetitions per version (#22, #44), record model/dataset/host/CPU affinity, runtime versions and settings, and publish median and range with raw receipts. GPU-assisted results must be separate from CPU-only. A changed workload or hardware starts a new series. Do not claim a speedup within measurement noise.

Update `docs/RELEASE-PERFORMANCE.json` with each published release and only its new matching receipts. Existing receipts remain historical; missing values are explicitly displayed as not measured. Update both READMEs, release notes and the English showcase. Local agents perform matched runs; an independent reviewer checks the evidence and exact release commit.
