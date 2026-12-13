"""Regression checks for stored Team Plans and Git path assignments."""

import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from uuid import uuid4

from service_node.manager import ServiceNode
from service_node.workflow import prepare_plan, read_plan
from service_node.workflow_verify import verify_changes


def draft(paths, request_id=None):
    return {
        "request_id": request_id or str(uuid4()),
        "title": "Refresh cluster documentation",
        "outcome": "Explain how to connect an agent.",
        "tasks": [{"title": f"Task {index}", "outcome": "Check the guide.", "paths": allowed}
                  for index, allowed in enumerate(paths, start=1)],
    }


class TeamPlanTests(unittest.TestCase):
    def test_preview_compares_directories_and_files_by_component(self):
        value = draft([["docs/setup", "docs/setup/"], ["docs/install.md"], ["docs/setup/guide.md"], []])
        plan = prepare_plan(value)
        self.assertEqual(plan["items"][0]["paths"], ["docs/setup"])
        self.assertEqual([(edge["from"], edge["to"]) for edge in plan["dependencies"]], [("task-1", "task-3")])
        self.assertEqual(prepare_plan({**value, "request_id": str(uuid4())})["sha256"], plan["sha256"])
        value["tasks"][0]["paths"] = ["docs/setup-archive"]
        self.assertEqual(prepare_plan(value)["dependencies"], [])
        self.assertNotEqual(prepare_plan(value)["sha256"], plan["sha256"])

    def test_preview_rejects_paths_outside_repository(self):
        for name in ("../README.md", "/etc/hosts", "docs/.git/config", ".runs/runner.key", r"\\server\share"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                prepare_plan(draft([[name], []]))

    def test_read_normalizes_native_json_metadata_and_reads_approval_history(self):
        root, first, dependent, gate = (str(uuid4()) for _ in range(4))
        with TemporaryDirectory() as directory:
            service = ServiceNode(Path(directory) / "service")
            project = service.initialize(31522)["project"]

            def item(identity, tags, props, **fields):
                return {"id": identity, "tags": tags, "properties": json.dumps({"robotSystem": props}), **fields}

            records = {
                root: item(root, [project], {"plan": 1, "sha256": "a" * 64,
                                            "dependencies": [["task-1", "task-2"]]}, title="Team plan"),
                first[:8]: item(first, [project], {"ref": "task-1", "paths": ["docs"]},
                                parentId=root, title="Guide", role="terminal"),
                dependent[:8]: item(dependent, [project], {"ref": "task-2", "paths": ["docs/setup.md"]},
                                    parentId=root, title="Quickstart", role="queue"),
                gate[:8]: item(gate, [project + "-approval"], {"approval_for": "task-1"},
                               parentId=root, role="terminal"),
            }

            def native(config, role, tool, request):
                self.assertEqual((role, tool), ("operator", "items_read"))
                if request["select"] == "get":
                    return records[request["itemId"]]
                if request["select"] == "list":
                    return {"items": [{"id": key} for key in records if key != root]}
                self.assertEqual(request, {"select": "history", "itemId": gate, "limit": 1})
                return {"items": [{"toRole": "terminal", "summary": "Verified the exact commit and tests."}]}

            with patch.object(service, "task_operation", side_effect=native):
                receipt = read_plan(service, root)
        self.assertEqual([item["id"] for item in receipt["tasks"]], [first, dependent])
        self.assertEqual(receipt["approvals"][0]["evidence"], "Verified the exact commit and tests.")
        self.assertEqual(receipt["dependencies"][0]["approval_id"], gate)

    def test_git_verification_checks_renames_and_hidden_gitlinks(self):
        with TemporaryDirectory() as directory:
            repo = Path(directory)

            def git(*args):
                return subprocess.check_output(["git", "-C", directory, "-c", "user.name=Robot System test",
                                                "-c", "user.email=testing@example.invalid", *args],
                                               text=True, stderr=subprocess.DEVNULL).strip()

            def commit(message):
                git("add", ".")
                git("commit", "-m", message)
                return git("rev-parse", "HEAD")

            git("init", "-b", "main")
            (repo / "docs").mkdir()
            (repo / "docs" / "setup.md").write_text("Starting guide\n")
            (repo / "existing.md").write_text("Existing document\n")
            base = commit("Base fixtures")
            (repo / "docs" / "setup.md").write_text("Updated guide\n")
            selected = commit("Update assigned file")
            self.assertTrue(verify_changes(repo, base, selected, ["docs"])["accepted"])
            git("mv", "existing.md", "docs/moved.md")
            renamed = commit("Move an unassigned file")
            result = verify_changes(repo, base, renamed, ["docs"])
            self.assertFalse(result["accepted"])
            self.assertEqual(result["outside_paths"], ["existing.md"])
            self.assertFalse(verify_changes(repo, base, selected, [])["accepted"])
            with self.assertRaises(ValueError):
                verify_changes(repo, renamed, base, ["docs"])
            with self.assertRaises(ValueError):
                verify_changes(repo, base[:8], selected, ["docs"])
            (repo / ".gitmodules").write_text('[submodule "vendor"]\n\tpath = vendor\n'
                                               '\turl = ../existing\n\tignore = all\n')
            git("add", ".gitmodules")
            git("update-index", "--add", "--cacheinfo", f"160000,{base},vendor")
            git("commit", "-m", "Add ignored submodule fixture")
            module_base = git("rev-parse", "HEAD")
            git("update-index", "--cacheinfo", f"160000,{selected},vendor")
            git("commit", "-m", "Update ignored submodule fixture")
            module_head = git("rev-parse", "HEAD")
            changed_link = verify_changes(repo, module_base, module_head, [])
            self.assertEqual(changed_link["outside_paths"], ["vendor"])
            self.assertFalse(changed_link["accepted"])


if __name__ == "__main__":
    unittest.main()
