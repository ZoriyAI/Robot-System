# Release process · Процесс выпуска

[Русский](RELEASING.md) · [English documentation](README.en.md)

[Changelog](../CHANGELOG.md) · [Roadmap](ROADMAP.en.md) · [GitHub Actions](https://github.com/ZoriyAI/Robot-System/actions) · [Releases](https://github.com/ZoriyAI/Robot-System/releases)

## Beta criteria

- **Clear first launch.** The public Studio archive and a separate ISO are downloaded, verified against SHA256SUMS, and launched from a fresh catalog on Linux x86‑64. Studio specifies necessary dependencies.
- **Cold recovery.** The same guest disk undergoes two separate launches. Saved marks, notes, and work context are re-read. UART and `result.json` are preserved.
- **Data updates.** Confirmation of reading the old disk, creating a copy for migration, and reading the new checklist version. The previous release and its disks are kept for return.
- **Measurements.** CPU-learning speed relates to a specific configuration and library version. The guest re-evaluates the saved adapter. CSV and JSON store the measurements.
- **Integrations.** An authorized external task, a repeat with the same ID, a result after process restart, and a skill version call via MCP are checked. The drive and route in beta are virtual.

## Publication

1. Open a PR. Check the sources and the cold boot of Robot X in GitHub Actions. Check the download of `robot-x-tcg-evidence` and the exact commit.
2. Launch a KVM check and scenarios affected by the change. Use a new test disk and record the hypervisor, build, and result.
3. Update README, CHANGELOG, roadmap, and the public demo if the user scenario changed.
4. Assemble the source package and ISO from the release commit. Attach SHA256SUMS and only agreed-upon public measurement data.
5. Create a tag and prerelease. Verify the tag SHA, all downloads without login, and the documentation page availability.
6. Record version limits and known issues. VMware, Windows/macOS, and real controllers require separate verification on the respective platform.

## Return to the previous release

Unpack the old ZIP into a separate catalog. For the older Robot X version, use the source disk of that version. Leave the disk with added entries of the new checklist version in the beta catalog and open it again with the new version. Preserve the release history and source data.

Requests and priorities are tracked in [roadmap](ROADMAP.en.md) and [Issues](https://github.com/ZoriyAI/Robot-System/issues). Installation scenarios, questions, and reproduction reports can be discussed in [Discussions](https://github.com/ZoriyAI/Robot-System/discussions).
