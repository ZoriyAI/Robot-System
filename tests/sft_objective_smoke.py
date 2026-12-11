"""Exercise assistant-only token weighting with the existing CPU PyTorch payload."""
from pathlib import Path
import sys
from types import SimpleNamespace

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from training.sft_objective import IGNORE, collate, supervised_loss


class TinyDecoder(torch.nn.Module):
    def __init__(self):
        super().__init__()
        self.logits = torch.nn.Parameter(torch.arange(2 * 4 * 8, dtype=torch.float32).reshape(2, 4, 8) / 13)

    def forward(self, *, input_ids, attention_mask, use_cache, logits_to_keep):
        assert not use_cache
        assert tuple(input_ids.shape) == (2, 4)
        assert attention_mask.tolist() == [[1, 1, 1, 1], [1, 1, 0, 0]]
        return SimpleNamespace(logits=self.logits[:, logits_to_keep, :])


def check():
    torch.set_num_threads(1)
    model = TinyDecoder()
    inputs, labels = collate([([4, 5], [2, 3]), ([5], [1])], pad=0)
    assert labels.tolist() == [[IGNORE, IGNORE, 2, 3], [IGNORE, 1, IGNORE, IGNORE]]
    active = [(0, 1, 2), (0, 2, 3), (1, 0, 1)]
    expected = sum(-model.logits[row, position].log_softmax(dim=0)[token]
                   for row, position, token in active) / len(active)
    measured = supervised_loss(model, inputs, labels)
    torch.testing.assert_close(measured, expected)
    measured.backward()
    positions = model.logits.grad.abs().sum(dim=-1).gt(0).nonzero().tolist()
    assert positions == [[row, position] for row, position, _ in active]
    print("Three assistant targets contributed equally. Prompt and padding gradients were zero.")


if __name__ == "__main__":
    check()
