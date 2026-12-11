# Changelog

## 0.1.0-alpha.1

First public engineering preview.

- Robot X boots through UEFI and reaches a ring-3 console. The guest writes a checklist, session description and notes to VirtIO and recovers them at the next cold boot.
- Ubuntu training profiles support configurable CPU, RAM and storage. Published CPU LoRA runs cover Qwen2.5‑0.5B at 20/30/50 GiB and 1.5B at 50 GiB.
- The simulated robot exposes an API for a local language model and verifies the applied virtual-camera state.
- The GitHub project includes an English/Russian overview, a handbook, benchmark receipts and a browser demonstration.

Native VMware and physical robot acceptance remain separate. [Roadmap](docs/ROADMAP.md)
