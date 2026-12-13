from textwrap import dedent
import unittest

from model_server.cloud_seed import recipe


class CloudSeedTest(unittest.TestCase):
    def test_first_boot_recipe_pins_the_release_and_parses_as_python(self):
        digest = "a" * 64
        seed = recipe("v0.2.0-rc.7", digest, compact=True)
        self.assertTrue(seed.startswith("#cloud-config\n"))
        content = seed.partition("    content: |\n")[2].partition("runcmd:\n")[0]
        compile(dedent(content), "<cloud-init payload>", "exec")
        for item in (digest, "v0.2.0-rc.7", "--compact-guest", "--guest-install", "file_digest", "--compute"):
            self.assertIn(item, content)

    def test_only_exact_release_and_digest_are_accepted(self):
        with self.assertRaises(ValueError):
            recipe("main", "a" * 64)
        with self.assertRaises(ValueError):
            recipe("v0.2.0-rc.7", "unverified")
