import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from training import export_adapter


class AdapterExportTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name)
        self.base = root / "base"
        self.output = root / "trained"
        self.adapter = self.output / "adapter"
        self.adapter.mkdir(parents=True)
        self.base.mkdir()
        base_files = {name: hashlib.sha256(name.encode()).hexdigest() for name in export_adapter.BASE_FILES}
        for name in base_files:
            (self.base / name).write_text(name, encoding="utf-8")
        pinned = patch.object(export_adapter, "BASE_FILES", base_files)
        pinned.start()
        self.addCleanup(pinned.stop)
        (self.adapter / "adapter_config.json").write_text(json.dumps({
            "peft_type": "LORA", "task_type": "CAUSAL_LM", "r": 8, "lora_alpha": 16,
            "target_modules": ["v_proj", "q_proj"],
        }), encoding="utf-8")
        self.weights = self.adapter / "adapter_model.safetensors"
        self.weights.write_bytes(b"adapter for this test")
        self.receipt = {
            "model_revision": export_adapter.MODEL_REVISION, "model_sha256": base_files["model.safetensors"],
            "adapter_reloaded": True, "adapter_sha256": export_adapter.sha256(self.weights),
        }
        self.write_receipt()

    def write_receipt(self):
        (self.output / "result.json").write_text(json.dumps(self.receipt), encoding="utf-8")

    def test_verified_training_pair_reports_identity_without_export(self):
        verdict = export_adapter.compatibility(self.output, self.base)
        self.assertEqual(verdict["status"], "compatible")
        self.assertEqual(verdict["adapter_sha256"], self.receipt["adapter_sha256"])

    def test_refuse_modified_base_bytes_and_added_weight_shard(self):
        (self.base / "model.safetensors").write_bytes(b"a different base")
        with self.assertRaisesRegex(ValueError, "Base SHA-256 mismatch"):
            export_adapter.compatibility(self.output, self.base)
        (self.base / "unapproved.safetensors").write_bytes(b"another shard")
        with self.assertRaisesRegex(ValueError, "four-file"):
            export_adapter.compatibility(self.output, self.base)

    def test_refuse_modified_adapter_or_incompatible_training_revision(self):
        self.weights.write_bytes(b"an incompatible adapter")
        with self.assertRaisesRegex(ValueError, "Adapter SHA-256"):
            export_adapter.compatibility(self.output, self.base)
        self.receipt["model_revision"] = "a" * 40
        self.write_receipt()
        with self.assertRaisesRegex(ValueError, "supported"):
            export_adapter.compatibility(self.output, self.base)
