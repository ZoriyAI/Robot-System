from copy import deepcopy
import json
from pathlib import Path
from unittest import TestCase

from robot_workflow import verify_workflow


ROOT = Path(__file__).resolve().parents[1]


class WorkflowEvidenceTest(TestCase):
    def setUp(self):
        self.expected = json.loads((ROOT / "docs" / "WORKFLOW-RESULTS.json").read_text(encoding="utf-8"))

    def test_an_independent_run_may_produce_different_ids_and_hashes(self):
        observed = deepcopy(self.expected)
        workflow = observed["workflow"]
        old_id = workflow["correlation_id"]
        new_id = "10000000-0000-4000-8000-000000000001"
        workflow["correlation_id"] = workflow["task"]["id"] = new_id
        journal = workflow["robot_x"]
        for field in ("checkpoint", "checklist_line"):
            journal[field] = journal[field].replace(old_id, new_id)
        journal["state_sha256"] = {"before": "1" * 64, "saved": "2" * 64, "after_cold_read": "2" * 64}
        verify_workflow(observed, self.expected)

    def test_inconsistent_stage_results_are_rejected(self):
        for path, replacement in (
            (("task", "id"), "10000000-0000-4000-8000-000000000002"),
            (("readback", "stop_latched"), False),
            (("robot_x", "checkpoint"), "MCP checkpoint missing"),
            (("robot_x", "state_sha256", "after_cold_read"), "0" * 64),
        ):
            with self.subTest(field=path):
                observed = deepcopy(self.expected)
                parent = observed["workflow"]
                for key in path[:-1]:
                    parent = parent[key]
                parent[path[-1]] = replacement
                with self.assertRaises(ValueError):
                    verify_workflow(observed, self.expected)
