# Changelog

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
