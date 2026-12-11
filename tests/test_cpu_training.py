"""CPU training input and memory-path regressions; no model downloads."""
import hashlib
import importlib.util
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless

from training.prepare_lora import checked_microbatch, model_identity, weight_files


class ModelFilesTest(TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(TemporaryDirectory()))

    def index(self, mapping):
        (self.folder / "model.safetensors.index.json").write_text(json.dumps({"weight_map": mapping}))

    def test_single_weight_preserves_historical_hash(self):
        path = self.folder / "model.safetensors"
        path.write_bytes(b"weights")
        self.assertEqual(weight_files(self.folder), (path.name,))
        sha = hashlib.sha256(path.read_bytes()).hexdigest()
        self.assertEqual(model_identity({path.name: sha}), (sha, "single_file_sha256"))

    def test_sharded_snapshot_and_stable_manifest_hash(self):
        names = ["model-00001-of-00002.safetensors", "model-00002-of-00002.safetensors"]
        for name in names:
            (self.folder / name).write_text(name)
        self.index({"layer2": names[1], "layer1": names[0], "other": names[0]})
        self.assertEqual(weight_files(self.folder), ("model.safetensors.index.json", *names))
        hashes = {name: hashlib.sha256((self.folder / name).read_bytes()).hexdigest()
                  for name in weight_files(self.folder)}
        identity, kind = model_identity(hashes)
        self.assertEqual(kind, "weight_file_manifest_sha256")
        self.assertEqual(model_identity(dict(reversed(list(hashes.items())))), (identity, kind))
        hashes[names[0]] = "0" * 64
        self.assertNotEqual(model_identity(hashes)[0], identity)
        (self.folder / names[1]).unlink()
        with self.assertRaisesRegex(ValueError, "Missing"):
            weight_files(self.folder)

    def test_bad_index_is_rejected(self):
        for mapping in ({}, {"layer": "../model.safetensors"}, {"layer": 5},
                        {"layer": "model-00001-of-00002.safetensors"},
                        {"layer": "model-00000-of-00001.safetensors"}):
            with self.subTest(mapping=mapping):
                self.index(mapping)
                with self.assertRaises(ValueError):
                    weight_files(self.folder)

    def test_ambiguous_snapshot_is_rejected(self):
        (self.folder / "model.safetensors").write_bytes(b"weights")
        self.index({"layer": "model-00001-of-00001.safetensors"})
        with self.assertRaisesRegex(ValueError, "Ambiguous"):
            weight_files(self.folder)

    def test_microbatch_options(self):
        for value in (1, 2, 4):
            self.assertEqual(checked_microbatch(value), value)
        for value in (0, 3, 8, True, "2", None):
            with self.subTest(value=value), self.assertRaises(ValueError):
                checked_microbatch(value)


@skipUnless(importlib.util.find_spec("torch"), "CPU torch available in the training environment")
class AccumulationTest(TestCase):
    def test_uneven_last_microbatch_matches_full_gradient_and_update(self):
        import torch
        from types import SimpleNamespace
        from training.lora_benchmark import accumulated_loss

        class TinyClassifier(torch.nn.Module):
            def __init__(self):
                super().__init__()
                self.linear = torch.nn.Linear(3, 4)

            def forward(self, input_ids, attention_mask, **kwargs):
                return SimpleNamespace(logits=self.linear(input_ids).unsqueeze(1))

        torch.manual_seed(142)
        inputs = {"input_ids": torch.randn(3, 3), "attention_mask": torch.ones(3, 1)}
        targets = torch.tensor([0, 1, 2])
        choices = torch.arange(4)
        baseline = TinyClassifier()
        split = TinyClassifier()
        split.load_state_dict(baseline.state_dict())
        a = accumulated_loss(baseline, inputs, targets, choices, 4)
        b = accumulated_loss(split, inputs, targets, choices, 2)
        self.assertAlmostEqual(a, b, places=6)
        for p, q in zip(baseline.parameters(), split.parameters(), strict=True):
            torch.testing.assert_close(p.grad, q.grad)
        torch.optim.SGD(baseline.parameters(), lr=0.1).step()
        torch.optim.SGD(split.parameters(), lr=0.1).step()
        for p, q in zip(baseline.parameters(), split.parameters(), strict=True):
            torch.testing.assert_close(p, q)
