"""CPU training input and memory-path regressions; no model downloads."""
import hashlib
import importlib.util
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless

from training.prepare_lora import (checked_microbatch, fp32_qwen2_floor, model_identity,
                                   ram_preflight, weight_files)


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

class MemoryPreflightTest(TestCase):
    config = {"model_type": "qwen2", "hidden_size": 8, "intermediate_size": 16,
              "num_hidden_layers": 2, "vocab_size": 64, "num_attention_heads": 2,
              "num_key_value_heads": 1}

    def test_floor_excludes_activations_and_counts_grouped_query_attention(self):
        self.assertEqual(fp32_qwen2_floor(self.config), 6656)
        full_attention = {**self.config, "num_key_value_heads": 2}
        self.assertGreater(fp32_qwen2_floor(full_attention), fp32_qwen2_floor(self.config))

    def test_insufficient_ram_and_malformed_metadata(self):
        for data in ("MemTotal: 16 kB\nMemAvailable: 6 kB\n",
                     "MemTotal: 6 kB\nMemAvailable: 16 kB\n",
                     "MemTotal: 32 kB\n"):
            with self.subTest(data=data), self.assertRaises(ValueError):
                ram_preflight(self.config, data)
        actual = ram_preflight(self.config, "MemTotal: 16 kB\nMemAvailable: 12 kB\n")
        self.assertEqual(actual, {"fp32_weight_floor_bytes": 6656,
                                  "ram_total_bytes": 16384, "ram_available_bytes": 12288})

    def test_invalid_or_quantized_config_is_not_silently_supported(self):
        for fields in ({"hidden_size": True}, {"num_attention_heads": 0},
                       {"num_key_value_heads": 3}, {"quantization_config": {"bits": 4}},
                       {"model_type": "qwen2_moe"}):
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                fp32_qwen2_floor({**self.config, **fields})


@skipUnless(all(importlib.util.find_spec(name) for name in ("torch", "transformers", "peft")),
            "pinned CPU ML dependencies required")
class CheckpointingTest(TestCase):
    def test_tiny_qwen_lora_gradients_match_with_recompute(self):
        import torch
        from peft import LoraConfig, get_peft_model
        from transformers import Qwen2Config, Qwen2ForCausalLM
        from training.lora_benchmark import accumulated_loss

        def new_model(checkpoint):
            torch.manual_seed(142)
            base = Qwen2ForCausalLM(Qwen2Config(vocab_size=64, hidden_size=32,
                intermediate_size=64, num_hidden_layers=2, num_attention_heads=4,
                num_key_value_heads=2, max_position_embeddings=32, attention_dropout=0.0))
            model = get_peft_model(base, LoraConfig(r=4, lora_alpha=8, lora_dropout=0.0,
                                   target_modules=["q_proj", "v_proj"], task_type="CAUSAL_LM"))
            if checkpoint:
                base.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False})
            model.train()
            return model

        a, b = new_model(False), new_model(True)
        inputs = {"input_ids": torch.tensor([[1, 2, 3], [2, 3, 4]]),
                  "attention_mask": torch.ones((2, 3), dtype=torch.long)}
        targets, choices = torch.tensor([0, 1]), torch.arange(4)
        first = accumulated_loss(a, inputs, targets, choices, 1)
        second = accumulated_loss(b, inputs, targets, choices, 1)
        self.assertAlmostEqual(first, second, places=5)
        nonzero = False
        for (an, ap), (bn, bp) in zip(a.named_parameters(), b.named_parameters(), strict=True):
            self.assertEqual(an, bn)
            if ap.requires_grad:
                self.assertIsNotNone(ap.grad)
                self.assertIsNotNone(bp.grad)
                torch.testing.assert_close(ap.grad, bp.grad, atol=1e-6, rtol=1e-4)
                nonzero |= bool(torch.count_nonzero(ap.grad))
        self.assertTrue(nonzero)
