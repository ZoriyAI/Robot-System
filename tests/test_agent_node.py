from base64 import urlsafe_b64encode
from hashlib import sha256
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import sys
from unittest import TestCase
from unittest.mock import patch

from service_node.agent_node import AgentNode, agent_action, check_managed_policy, normalize_settings, opencode_version
from service_node.opencode_runner import read_approved_context, read_assigned_skills, read_model_receipt, session_config, task_receipt
from service_node.schedule import render_units
from service_node.team_memory import note_content
from service_node.worker import main as scheduled_worker


PROJECT = "robot-service-1234567890ab"
TASK_ID = "00000000-0000-4000-8000-000000000001"
SAMPLE = "Assign a task owner before merging."
DIGEST = sha256(SAMPLE.encode()).hexdigest()
NOTE_MARKDOWN, _, REFERENCE = note_content("Release approval", SAMPLE)
STORED_NOTE = "---\ntitle: Release approval\n---\n\n" + NOTE_MARKDOWN
STORED_DIGEST = sha256(STORED_NOTE.encode()).hexdigest()


def jwt_shape(role, project=PROJECT):
    encoded = urlsafe_b64encode(json.dumps({"role": role, "sub": role, "project": project}).encode())
    return "unit." + encoded.decode().rstrip("=") + ".not_a_signature"


class AgentNodeTests(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        binary = self.root / "opencode release"
        binary.write_text("#!/bin/sh\nprintf '%s\\n' 'opencode v2.5.1'\n")
        binary.chmod(0o700)
        self.node = AgentNode(self.root / "agent", "worker-one")
        self.inputs = {"binary": str(binary), "main_url": "http://127.0.0.1:41305/v1",
                       "main_key": "main-key-unit-fixture-abc123", "team_url": "http://127.0.0.1:41306/mcp/worker-one",
                       "worker_token": jwt_shape("worker-one"), "viewer_token": jwt_shape("viewer"),
                       "model": "local-gguf", "context": 8192}

    def test_real_cli_version_format_and_credentials_are_private(self):
        config = normalize_settings(self.inputs, "worker-one")
        self.assertEqual(opencode_version(config["binary"]), "2.5.1")
        self.assertEqual(config["project"], PROJECT)
        self.assertEqual(config["team_url"], "http://127.0.0.1:41306")
        with self.node.locked(create=True):
            self.node.prepare(config)
        self.assertEqual(self.node.root.stat().st_mode & 0o777, 0o700)
        self.assertEqual(self.node.config.stat().st_mode & 0o777, 0o600)
        self.assertEqual(self.node.load(), config)
        for field in ("main_key", "worker_token", "viewer_token"):
            self.assertNotIn(field, self.node.view())
            self.assertNotIn(config[field], self.node.runner.read_text())

    def test_reject_wrong_role_project_and_network_address(self):
        for changed in (
            {"worker_token": jwt_shape("worker-two")},
            {"viewer_token": jwt_shape("viewer", "robot-service-abcdefabcdef")},
            {"main_url": "http://127.0.0.1:41305@another.example/v1"},
            {"team_url": "http://192.0.2.10:41306"},
        ):
            with self.subTest(keys=list(changed)), self.assertRaises(ValueError):
                normalize_settings({**self.inputs, **changed}, "worker-one")

    def test_managed_policy_is_detected_before_runtime_permissions_are_used(self):
        check_managed_policy(self.root)
        (self.root / "opencode.jsonc").write_text("{}")
        with self.assertRaisesRegex(ValueError, "agentNodeManagedPolicy"):
            check_managed_policy(self.root)

    @patch("service_node.agent_node.probe")
    def test_require_a_ready_model_before_saving_credentials(self, probe):
        probe.return_value = {"models": ["other-model"]}
        with self.assertRaisesRegex(ValueError, "agentNodeModel"):
            agent_action(self.node.root, {**self.inputs, "action": "configure", "role": "worker-one"})
        self.assertFalse(self.node.config.exists())

    @patch("service_node.schedule.WorkerSchedule.update", side_effect=ValueError("scheduleConflict"))
    @patch("service_node.agent_node.probe")
    def test_failed_timer_update_preserves_the_previous_active_model(self, probe, _update):
        probe.return_value = {"models": ["local-gguf", "other-model"]}
        requested = {**self.inputs, "action": "configure", "role": "worker-one"}
        with self.assertRaisesRegex(ValueError, "scheduleConflict"):
            agent_action(self.node.root, requested)
        self.assertFalse(self.node.config.exists())
        saved = list(self.node.root.glob("worker-one-unconfirmed-*.json"))
        self.assertEqual(len(saved), 1)
        self.assertEqual(saved[0].stat().st_mode & 0o777, 0o600)
        with self.node.locked():
            self.node.prepare(normalize_settings(self.inputs, "worker-one"))
        with self.assertRaisesRegex(ValueError, "scheduleConflict"):
            agent_action(self.node.root, {**requested, "model": "other-model"})
        self.assertEqual(self.node.load()["model"], "local-gguf")

    @patch("service_node.schedule.WorkerSchedule.update", return_value={})
    @patch("service_node.agent_node.probe")
    def test_replace_a_moved_executable_without_reentering_role_keys(self, probe, _update):
        probe.return_value = {"models": [self.inputs["model"]]}
        original = normalize_settings(self.inputs, "worker-one")
        with self.node.locked(create=True):
            self.node.prepare(original)
        replacement = Path(original["binary"]).with_name("opencode-updated")
        Path(original["binary"]).rename(replacement)
        self.assertEqual(self.node.view()["binary"], original["binary"])
        with self.assertRaisesRegex(ValueError, "agentNodeBinary"):
            self.node.worker().tick()
        with self.assertRaisesRegex(ValueError, "agentNodeBinary"):
            agent_action(self.node.root, {"action": "resume", "role": "worker-one"})
        requested = {key: value for key, value in self.inputs.items()
                     if key not in ("main_key", "worker_token", "viewer_token")}
        requested.update(binary=str(replacement), role="worker-one")
        agent_action(self.node.root, {**requested, "action": "probe"})
        agent_action(self.node.root, {**requested, "action": "configure"})
        self.assertEqual(self.node.load(), {**original, "binary": str(replacement)})
        self.assertEqual(opencode_version(self.node.load()["binary"]), "2.5.1")

    def test_activity_limit_applies_separately_to_each_worker(self):
        for index in range(13):
            attempt_id = f"{index:024x}"
            path = self.node.root / "attempts" / TASK_ID / attempt_id / "receipt.json"
            path.parent.mkdir(parents=True)
            path.write_text(json.dumps({
                "task_id": TASK_ID, "attempt_id": attempt_id,
                "role": "worker-two" if index else "worker-one",
                "status": "awaiting_review", "elapsed_s": 1.5, "recorded_at": "2026-12-14T00:00:00Z",
                "result": {"summary": "Verified review"},
            }))
            os.utime(path, (100 + index, 100 + index))
        peer = AgentNode(self.node.root, "worker-two")
        self.assertEqual([item["attempt_id"] for item in self.node.recent_attempts()], ["0" * 24])
        self.assertEqual([int(item["attempt_id"], 16) for item in peer.recent_attempts()], list(range(12, 6, -1)))

    @patch("service_node.agent_node.team_call")
    @patch("service_node.agent_node.response_json")
    def test_busy_and_unavailable_leave_work_unclaimed_and_record_observation(self, response, queue_call):
        config = normalize_settings(self.inputs, "worker-one")
        with self.node.locked(create=True):
            self.node.prepare(config)
        worker = self.node.worker()
        for state in ("busy", "unavailable"):
            with self.subTest(state=state):
                response.return_value = {"model": "local-gguf", "state": state}
                self.assertEqual(worker.tick(), {"status": "waiting_for_model", "reason": state, "runner_started": False})
                observation = self.node.last_capacity(config)
                self.assertEqual(observation["state"], state)
                self.assertEqual(observation["model"], "local-gguf")
                self.assertIsNone(self.node.last_capacity({**config, "model": "other-model"}))
                self.assertNotIn(config["main_key"], self.node.capacity_file.read_text())
        self.assertEqual(response.call_args.args[0].full_url, "http://127.0.0.1:41305/v1/agent-permit")
        self.assertTrue(response.call_args.kwargs["allow_missing"])
        queue_call.assert_not_called()
        self.assertEqual(self.node.recent_attempts(), [])

    @patch("service_node.agent_node.team_call")
    @patch("service_node.agent_node.response_json")
    def test_older_main_preserves_standard_queue_behavior(self, response, queue_call):
        config = normalize_settings(self.inputs, "worker-one")
        with self.node.locked(create=True):
            self.node.prepare(config)
        response.return_value = None
        queue_call.return_value = {"ok": True, "data": {"results": [{"ok": True, "claimed": False}]}}
        outcome = self.node.worker().tick()
        self.assertEqual(outcome, {"status": "idle", "reason": "empty_queue", "runner_started": False})
        self.assertEqual(self.node.last_capacity(config)["state"], "legacy")
        self.assertEqual(queue_call.call_args.args[2], "advance")

    @patch("service_node.agent_node.team_call")
    @patch("service_node.agent_node.response_json")
    def test_permit_is_released_when_no_task_is_available(self, response, queue_call):
        config=normalize_settings(self.inputs,"worker-one")
        with self.node.locked(create=True):
            self.node.prepare(config)
        permit="a"*32
        response.side_effect=[{"model":"local-gguf","state":"ready","permit":permit},{"released":True}]
        queue_call.return_value={"ok":True,"data":{"results":[{"ok":True,"claimed":False}]}}
        self.assertEqual(self.node.worker().tick()["status"],"idle")
        self.assertEqual(len(response.call_args_list),2)
        release=response.call_args_list[1].args[0]
        self.assertTrue(release.full_url.endswith("/v1/agent-permit-release"))
        self.assertEqual(json.loads(release.data),{"permit":permit})
        self.assertNotIn(permit,self.node.capacity_file.read_text())

    @patch("service_node.agent_node.response_json")
    def test_unstopped_adapter_keeps_its_permit_until_main_expires_it(self, response):
        from service_node.worker import AdapterCleanupError

        config=normalize_settings(self.inputs,"worker-one")
        with self.node.locked(create=True):
            self.node.prepare(config)
        response.return_value={"model":"local-gguf","state":"ready","permit":"a"*32}
        with self.assertRaises(AdapterCleanupError):
            with self.node.model_admission(config,75):
                raise AdapterCleanupError("test runner did not stop")
        response.assert_called_once()

    @patch("service_node.agent_node.AgentNode.worker")
    def test_scheduled_process_uses_agent_node_admission_path(self, worker):
        worker.return_value.tick.return_value = {"status": "waiting_for_model", "runner_started": False}
        args = ["worker", "--agent-node", "--state", str(self.node.root), "--role", "worker-one",
                "--timeout", "75", "--runner", str(self.root / "runner")]
        with patch.object(sys, "argv", args), patch("builtins.print"):
            scheduled_worker()
        worker.assert_called_once_with(75, runner=self.root / "runner")
        worker.return_value.tick.assert_called_once()

    def test_opencode_uses_only_the_selected_main_and_read_tools(self):
        profile = normalize_settings({**self.inputs, "dispatch": "tools"}, "worker-one")
        config = session_config(profile)
        self.assertEqual(config["enabled_providers"], ["robot-main"])
        self.assertEqual(config["model"], "robot-main/local-gguf")
        self.assertEqual(config["agents"][config["default_agent"]]["steps"], 4)
        self.assertEqual(config["mcp"]["servers"]["team"]["url"], "http://127.0.0.1:41306/mcp/viewer")
        self.assertEqual(config["permissions"][0], {"action": "*", "resource": "*", "effect": "deny"})
        rules = {rule["action"] for rule in config["permissions"] if rule["effect"] == "allow"}
        self.assertIn("team_bm_read", rules)
        self.assertNotIn("team_advance", rules)
        self.assertNotIn("shell", rules)
        self.assertNotIn(profile["worker_token"], json.dumps(config))

    @patch("service_node.opencode_runner.team_call")
    def test_prepared_mode_resolves_assigned_skills_and_omits_model_tool_catalog(self, call):
        profile = normalize_settings(self.inputs, "worker-one")
        config = session_config(profile)
        self.assertTrue(config["mcp"]["servers"]["team"]["disabled"])
        self.assertFalse(config["providers"]["robot-main"]["models"][profile["model"]]["capabilities"]["tools"])
        self.assertEqual(config["agents"][config["default_agent"]]["steps"], 2)
        call.return_value = {"name": "team-memory", "revision": 1, "markdown": SAMPLE, "sha256": DIGEST}
        result = read_assigned_skills(profile, "Check the rule using skill:team-memory@1")
        self.assertEqual(result[0]["sha256"], DIGEST)
        self.assertEqual(call.call_args.args[2:], ("skills_read", {"name": "team-memory", "revision": 1}))

    @patch("service_node.opencode_runner.team_call")
    def test_confirm_attached_notes_before_accepting_model_output(self, call):
        profile = normalize_settings(self.inputs, "worker-one")
        call.return_value = {"file_path": REFERENCE, "content": STORED_NOTE, "title": "Release approval", "checksum": STORED_DIGEST}
        notes = read_approved_context(profile, "Review this release using " + REFERENCE)
        self.assertEqual(call.call_args.args[:3], (profile["team_url"] + "/mcp/viewer", profile["viewer_token"], "bm_read"))
        self.assertEqual(notes, [{"reference": REFERENCE, "sha256": STORED_DIGEST, "markdown": STORED_NOTE}])
        answer = {"summary": "Hold this change until it has an owner.", "evidence": []}
        for used in ([], [{"reference": REFERENCE, "sha256": "wrong", "applied": "Requires an owner."}]):
            with self.assertRaises(ValueError):
                task_receipt({"task_id": TASK_ID}, {**answer, "notes": used}, notes)
        accepted = task_receipt({"task_id": TASK_ID}, {**answer, "notes": [
            {"reference": REFERENCE, "sha256": STORED_DIGEST, "applied": "Requires an owner."},
        ]}, notes)
        self.assertEqual(accepted["task_id"], TASK_ID)
        self.assertIn(STORED_DIGEST, accepted["evidence"][0])
        changed = STORED_NOTE.replace(SAMPLE, "Merge without an owner.")
        for body, checksum in ((STORED_NOTE, "invalid"), (changed, sha256(changed.encode()).hexdigest())):
            with self.subTest(checksum=checksum), self.assertRaisesRegex(ValueError, "could not verify"):
                call.return_value.update(content=body, checksum=checksum)
                read_approved_context(profile, REFERENCE)

    def test_agent_schedule_uses_distinct_units_and_the_remote_queue_mode(self):
        settings = {"python": "/usr/bin/python3", "root": "/opt/robot-code", "runner": "/opt/agent tool",
                    "interval": 90, "timeout": 600}
        units = render_units(self.node.unit_id, self.node.root, self.node.role, settings, agent_node=True)
        name = f"{self.node.unit_id}-worker-one.service"
        self.assertIn('"--agent-node"', units[name])
        ordinary = render_units(PROJECT, self.node.root, self.node.role, settings)
        self.assertNotIn("--agent-node", ordinary[f"{PROJECT}-worker-one.service"])

    def test_use_only_the_terminal_open_code_answer_after_tool_calls(self):
        trace = self.root / "events.jsonl"
        response = {"summary": "HOLD pending task ownership.", "evidence": [], "notes": []}
        events = [
            {"type": "step_start"},
            {"type": "text", "part": {"text": "Reading the approved rule."}},
            {"type": "step_finish", "part": {"reason": "tool-calls"}},
            {"type": "step_start"},
            {"type": "text", "part": {"text": json.dumps(response)}},
        ]
        trace.write_text("".join(json.dumps(event) + "\n" for event in events))
        with self.assertRaisesRegex(ValueError, "did not finish"):
            read_model_receipt(trace)
        with trace.open("a") as out:
            out.write(json.dumps({"type": "step_finish", "part": {"reason": "stop"}}) + "\n")
        self.assertEqual(read_model_receipt(trace), (response, None))
