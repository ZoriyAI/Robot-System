# Contributing to Robot-System

[По-русски](docs/CONTRIBUTING.ru.md)

Issues, pull requests, and documentation changes are welcome in either English or Russian.

1. Read the [architecture](docs/ARCHITECTURE.md) and choose the affected environment, Robot X, robot simulation, or training VM.
2. Open an [issue](https://github.com/ZoriyAI/Robot-System/issues/new/choose) for a substantial change. Explain the scenario and how to verify it.
3. Work from main and submit a pull request. Include a concise rationale, reproduction commands, and a description of the actual checks you ran.
4. For changes to the kernel or guest execution, attach redacted evidence from QEMU. For benchmark changes, record the model revision, vCPUs, RAM, elapsed time, peak RSS, and evaluation split.

Keep VM images, model weights, credentials and raw machine logs outside tracked files. Updates to the project are covered by its [noncommercial source license](LICENSE). Give provenance and terms when adding third-party material.

[Code of conduct](CODE_OF_CONDUCT.md) · [Security reporting](SECURITY.md) · [Release process](docs/RELEASING.md)
