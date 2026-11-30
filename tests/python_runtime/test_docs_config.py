"""Validate the real docs generator configuration without running the renderer."""
from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / "docs" / "config.json"


class DocsConfigTest(unittest.TestCase):
    def setUp(self) -> None:
        self.config = json.loads(CONFIG.read_text(encoding="utf-8"))

    def test_sidebar_sources_exist(self) -> None:
        missing = []
        for section in self.config["sidebar"]:
            for entry in section[1]:
                source = entry[0]
                if not (ROOT / "docs" / "src" / f"{source}.md").is_file():
                    missing.append(source)
        self.assertEqual([], missing, f"sidebar references missing docs sources: {missing}")

    def test_version_regex_matches_project_release_subjects(self) -> None:
        pattern = re.compile(self.config["versioning"]["commit_message_pattern"])
        self.assertTrue(pattern.match("4B - Release notes"))
        self.assertTrue(pattern.match(" 12C: release notes"))
        self.assertFalse(pattern.match("fix a bug"))
        self.assertFalse(pattern.match("4B release without separator"))

    def test_source_patterns_cover_bridge_python(self) -> None:
        patterns = self.config["source_files"]["patterns"]
        self.assertIn("src/**/*.py", patterns)
        self.assertIn("docs/src/*.md", patterns)


if __name__ == "__main__":
    unittest.main()
