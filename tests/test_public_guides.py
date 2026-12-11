from pathlib import Path
import re
from unittest import TestCase
from urllib.parse import unquote


ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
GUIDES = [*sorted(DOCS.glob("*.md")), ROOT / "README.md", ROOT / "README.ru.md"]
MARKDOWN_LINK = re.compile(r"(?<!!)\[[^\]\n]+\]\(([^ \n)]+)\)")
HEADING = re.compile(r"^#{1,6} +(.+)$", re.M)


def heading_ids(source):
    return {re.sub(r"[^\w\s-]", "", title.lower()).replace(" ", "-") for title in HEADING.findall(source)}


class PublicGuidesTest(TestCase):
    def test_relative_guide_links_resolve(self):
        for guide in GUIDES:
            for link in MARKDOWN_LINK.findall(guide.read_text(encoding="utf-8")):
                filename, _, section = link.partition("#")
                if ":" in filename or not filename.endswith(".md"):
                    continue
                target = guide.parent / unquote(filename)
                with self.subTest(guide=guide.relative_to(ROOT), link=link):
                    self.assertTrue(target.is_file(), target)
                    if section:
                        self.assertIn(unquote(section).lower(), heading_ids(target.read_text(encoding="utf-8")))

    def test_user_guide_contains_four_workflows_in_both_languages(self):
        localized_heads = {
            "USER-GUIDE.en.md": {"model-server", "training-vm", "simulator-and-skills", "robot-x-and-saved-work"},
            "USER-GUIDE.md": {"model-server", "training-vm", "симулятор-и-навыки", "robot-x-и-сохранение-работы"},
        }
        for name, expected in localized_heads.items():
            with self.subTest(guide=name):
                content = (DOCS / name).read_text(encoding="utf-8")
                self.assertTrue(expected <= heading_ids(content))
                counterpart = next(item for item in localized_heads if item != name)
                self.assertIn(f"]({counterpart})", content)
