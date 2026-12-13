import unittest

from model_server.cluster_research import upstream_readme


class UpstreamSourceTest(unittest.TestCase):
    def test_requires_the_right_upstream_and_file(self):
        actual = "https://github.com/ggml-org/llama.cpp/blob/tag/tools/server/README.md"
        matches = [
            "https://llama.app/docs/api.md",
            "https://github.com/ggml-org/llama.cpp-notes/blob/tag/tools/server/README.md",
            "https://github.com/ggml-org/llama.cpp/blob/tag/README.md",
            "https://github.com/ggml-org/llama.cpp/blob/tag/examples/tools/server/README.md",
            "https://github.com/ggml-org/llama.cpp/blob/tag/tools/server/readme.md",
            "https://github.com.example/ggml-org/llama.cpp/blob/tag/tools/server/README.md",
            actual + "?plain=1#L42",
        ]
        self.assertEqual(upstream_readme(matches, "ggml-org/llama.cpp", "tools/server/README.md"), actual)
        self.assertIsNone(upstream_readme(matches[:-1], "ggml-org/llama.cpp", "tools/server/README.md"))
        self.assertIsNone(upstream_readme([actual], "ggml-org/llama.cpp", "README.md"))
