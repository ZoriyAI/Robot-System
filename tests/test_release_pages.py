"""Check release-to-Pages coordination against the GitHub Actions contract."""

import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / ".github/scripts/publish-release-pages.sh"
FAKE_GH = r"""
import json
import os
from pathlib import Path
import sys

args = sys.argv[1:]
root = Path(os.environ["PAGES_TEST_ROOT"])
with (root / "calls").open("a") as stream:
    stream.write(json.dumps(args) + "\n")
scenario = os.environ["PAGES_TEST_SCENARIO"]
attempt = 2 if (root / "retried").exists() else 1
commit = os.environ["ROBOT_PREVIEW_COMMIT"]
if args[:2] == ["release", "view"]:
    print('{"isDraft":false}')
elif args[1].endswith("/commits/main"):
    print("b" * 40 if scenario == "moved-main" else commit)
elif any(arg.endswith("/dispatches") for arg in args):
    assert "return_run_details=true" in args
    print(32091)
elif any(arg.endswith("/rerun-failed-jobs") for arg in args):
    assert attempt == 1
    (root / "retried").touch()
elif args[1].endswith("/jobs"):
    result = ("skipped" if scenario == "skipped"
              else "failure" if scenario == "recovered" and attempt == 1 else "success")
    print(json.dumps({"jobs": [{"steps": [{"name": "Deploy the public demo", "conclusion": result}]}]}))
else:
    assert args[1].endswith("/runs/32091")
    result = "failure" if scenario == "recovered" and attempt == 1 else "success"
    print(json.dumps({"head_sha": commit, "status": "completed", "conclusion": result, "run_attempt": attempt}))
"""


@unittest.skipUnless(shutil.which("jq"), "The release script requires jq.")
class ReleasePagesTests(unittest.TestCase):
    def run_script(self, scenario):
        with TemporaryDirectory() as directory:
            home = Path(directory)
            fake = home / "gh"
            fake.write_text(f"#!{sys.executable}\n" + FAKE_GH)
            fake.chmod(0o700)
            summary = home / "summary"
            summary.touch()
            env = {**os.environ, "PATH": str(home) + os.pathsep + os.environ["PATH"],
                   "GITHUB_REPOSITORY": "example/robot", "GITHUB_STEP_SUMMARY": str(summary),
                   "ROBOT_PREVIEW_TAG": "v0.2.0-rc.19", "ROBOT_PREVIEW_COMMIT": "a" * 40,
                   "PAGES_TEST_ROOT": str(home), "PAGES_TEST_SCENARIO": scenario}
            result = subprocess.run(["bash", str(SCRIPT)], env=env, capture_output=True, text=True, timeout=12)
            return result, summary.read_text(), (home / "calls").read_text()

    def test_failed_deployment_retries_the_same_commit_and_run(self):
        result, summary, calls = self.run_script("recovered")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(calls.count("/actions/runs/32091/rerun-failed-jobs"), 1)
        self.assertIn("Retrying the same run", summary)
        self.assertIn("on attempt 2", summary)

    def test_a_skipped_deploy_is_not_published(self):
        result, summary, calls = self.run_script("skipped")
        self.assertEqual(result.returncode, 1)
        self.assertIn("Deploy step result: skipped", result.stderr)
        self.assertNotIn("Pages deployed", summary)
        self.assertNotIn("rerun-failed-jobs", calls)

    def test_a_newer_main_does_not_dispatch_for_an_older_release(self):
        result, summary, calls = self.run_script("moved-main")
        self.assertEqual(result.returncode, 0)
        self.assertIn("dispatch skipped because main advanced", summary)
        self.assertNotIn("/dispatches", calls)


if __name__ == "__main__":
    unittest.main()
