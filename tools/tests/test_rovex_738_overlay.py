#!/usr/bin/env python3
"""Regression tests for the pinned v8.3.735 source-repair overlay."""
from __future__ import annotations

import importlib.util
import re
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OVERLAY_PATH = ROOT / ".github/ci/rovex_738_test_palette_repair_overlay.py"
SPEC = importlib.util.spec_from_file_location("rovex_738_overlay", OVERLAY_PATH)
assert SPEC and SPEC.loader
OVERLAY = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(OVERLAY)

ARCHIVE_NAME = "Rovex_v8.3.735_Material_You_Dynamic_Theme_Source.zip"
TEST_PATH = Path("app/src/test/java/com/localqbank/library/RovexCompactGlassAccessibilityContractTest.kt")
OLD_PATTERN = re.compile(
    r"(?ms)^    @Test fun primaryStudyActionsPrecedeBenAndRemainEasyToTap\(\) \{.*?^    \}",
)
NEW_PATTERN = re.compile(
    r"(?ms)^    @Test fun primaryStudyActionsPrecedeQuickAccessAndRemainEasyToTap\(\) \{.*?^    \}",
)


class HomeAccessibilityOverlayTest(unittest.TestCase):
    def setUp(self):
        matches = list(ROOT.glob(ARCHIVE_NAME))
        self.assertEqual(len(matches), 1, f"Expected exactly one pinned archive, found {len(matches)}")
        self.temp = tempfile.TemporaryDirectory(prefix="rovex-738-test-")
        self.addCleanup(self.temp.cleanup)
        self.project = Path(self.temp.name) / "source"
        self.project.mkdir()
        with zipfile.ZipFile(matches[0]) as archive:
            archive.extractall(self.project)
        self.test_file = self.project / TEST_PATH
        self.assertTrue(self.test_file.is_file())

    def test_exact_v8_3_735_archive_is_repaired(self):
        OVERLAY.patch(self.project)
        result = self.test_file.read_text(encoding="utf-8")
        self.assertEqual(len(NEW_PATTERN.findall(result)), 1)
        self.assertEqual(len(OLD_PATTERN.findall(result)), 0)
        self.assertIn(r'sectionDivider(a,\"QUICK ACCESS\")', result)
        home = (self.project / "app/src/main/java/com/localqbank/library/RovexHomeRevolution.kt").read_text()
        self.assertNotIn("benPanel", home)

    def test_repair_is_idempotent(self):
        OVERLAY.patch(self.project)
        first = self.test_file.read_text(encoding="utf-8")
        OVERLAY.patch(self.project)
        self.assertEqual(first, self.test_file.read_text(encoding="utf-8"))

    def test_missing_anchor_fails_closed(self):
        source = self.test_file.read_text(encoding="utf-8")
        match = OLD_PATTERN.search(source)
        self.assertIsNotNone(match)
        self.test_file.write_text(source[:match.start()] + source[match.end():], encoding="utf-8")
        with self.assertRaises(SystemExit):
            OVERLAY.patch(self.project)

    def test_duplicate_legacy_anchor_fails_closed(self):
        source = self.test_file.read_text(encoding="utf-8")
        match = OLD_PATTERN.search(source)
        self.assertIsNotNone(match)
        self.test_file.write_text(source + "\n" + match.group(0) + "\n", encoding="utf-8")
        with self.assertRaises(SystemExit):
            OVERLAY.patch(self.project)

    def test_duplicate_repaired_contract_fails_closed(self):
        OVERLAY.patch(self.project)
        source = self.test_file.read_text(encoding="utf-8")
        match = NEW_PATTERN.search(source)
        self.assertIsNotNone(match)
        self.test_file.write_text(source + "\n" + match.group(0) + "\n", encoding="utf-8")
        with self.assertRaises(SystemExit):
            OVERLAY.patch(self.project)


if __name__ == "__main__":
    unittest.main(verbosity=2)
