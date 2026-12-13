"""Verify which GitHub evidence is associated with a scoped pull request head."""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from service_node.github_evidence import GitHubEvidence, github_action
from service_node.manager import ServiceNode


REPO = "example/robot-system"
HEAD = "c" * 40
LATER = "d" * 40


def pull(sha=HEAD):
    return {"number": 12, "draft": False, "head": {"sha": sha, "ref": "review", "repo": {"full_name": REPO}},
            "base": {"repo": {"full_name": REPO}}}


def run(**changes):
    return {"id": 40, "event": "pull_request", "head_sha": HEAD, "head_branch": "review",
            "head_repository": {"full_name": REPO}, "pull_requests": [], "run_attempt": 2,
            "status": "completed", "conclusion": "success", **changes}


def jobs():
    return {"total_count": 1, "jobs": [{"id": 45, "run_id": 40, "run_attempt": 2, "name": "Verify",
                                        "status": "completed", "conclusion": "success", "steps": ["private data"]}]}


class GitHubEvidenceTests(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.node = ServiceNode(Path(temp.name) / "project")
        self.node.initialize(35591)
        self.github = GitHubEvidence(self.node)

    @patch("service_node.github_evidence.github_get")
    def test_configuration_is_private_and_disabled_source_makes_no_web_calls(self, fetch):
        self.assertEqual(github_action(self.node, {"action": "settings"}), {"settings": None})
        with self.assertRaisesRegex(ValueError, "githubEvidenceRepository"):
            self.github.configure("another.test/../other", "ci.yml", True)
        self.github.configure(REPO, "ci.yml", False)
        self.assertEqual(self.github.path.stat().st_mode & 0o777, 0o600)
        with self.assertRaisesRegex(ValueError, "githubEvidenceDisabled"):
            self.github.read(12)
        fetch.assert_not_called()

    @patch("service_node.github_evidence.github_get")
    def test_reads_exact_run_attempt_and_leaves_out_workflow_steps(self, fetch):
        self.github.configure(REPO, "ci.yml", True)
        fetch.side_effect = [pull(), {"workflow_runs": [run(head_sha=LATER, id=99), run()]}, jobs(), pull()]
        result = self.github.read(12, HEAD)
        self.assertEqual(result["state"], "reported")
        self.assertEqual(result["head_sha"], HEAD)
        self.assertEqual(result["run"]["scope"], "commit")
        self.assertEqual(result["run"]["jobs"], [{"id": 45, "name": "Verify", "status": "completed", "conclusion": "success"}])
        paths = [call.args[0] for call in fetch.call_args_list]
        self.assertEqual(paths, [
            "/repos/example/robot-system/pulls/12",
            f"/repos/example/robot-system/actions/workflows/ci.yml/runs?event=pull_request&head_sha={HEAD}&per_page=15",
            "/repos/example/robot-system/actions/runs/40/attempts/2/jobs?per_page=50",
            "/repos/example/robot-system/pulls/12",
        ])

    @patch("service_node.github_evidence.github_get")
    def test_hides_green_results_if_head_changes_before_or_during_read(self, fetch):
        self.github.configure(REPO, "ci.yml", True)
        fetch.return_value = pull(LATER)
        earlier = self.github.read(12, HEAD)
        self.assertEqual(earlier["state"], "head_changed")
        self.assertIsNone(earlier["run"])
        self.assertEqual(fetch.call_count, 1)
        fetch.reset_mock()
        fetch.side_effect = [pull(), {"workflow_runs": [run()]}, jobs(), pull(LATER)]
        later = self.github.read(12, HEAD)
        self.assertEqual(later["state"], "head_changed")
        self.assertIsNone(later["run"])
        self.assertEqual(later["head_sha"], LATER)

    @patch("service_node.github_evidence.github_get")
    def test_refuses_results_for_a_different_branch_or_pull_request(self, fetch):
        self.github.configure(REPO, "ci.yml", True)
        fetch.side_effect = [pull(), {"workflow_runs": [
            run(head_branch="elsewhere"), run(pull_requests=[{"number": 13}]),
            run(head_repository={"full_name": "other/repository"}),
        ]}]
        result = self.github.read(12, HEAD)
        self.assertEqual(result["state"], "no_run")
        self.assertIsNone(result["run"])

    @patch("service_node.github_evidence.github_get")
    def test_prefers_direct_pull_link_and_does_not_label_a_running_job_as_passed(self, fetch):
        self.github.configure(REPO, "ci.yml", True)
        current = run(pull_requests=[{"number": 12}], status="in_progress", conclusion=None)
        running = jobs()
        running["jobs"][0].update(status="in_progress", conclusion=None)
        fetch.side_effect = [pull(), {"workflow_runs": [run(id=99), current]}, running, pull()]
        result = self.github.read(12)
        self.assertEqual(result["run"]["scope"], "pull_request")
        self.assertEqual(result["run"]["status"], "in_progress")
        self.assertIsNone(result["run"]["jobs"][0]["conclusion"])

    @patch("service_node.github_evidence.github_get")
    def test_short_head_and_invalid_pull_are_rejected_without_traffic(self, fetch):
        self.github.configure(REPO, "ci.yml", True)
        with self.assertRaisesRegex(ValueError, "githubEvidenceCommit"):
            self.github.read(12, HEAD[:7])
        with self.assertRaisesRegex(ValueError, "githubEvidencePullRequest"):
            self.github.read("12", HEAD)
        fetch.assert_not_called()
