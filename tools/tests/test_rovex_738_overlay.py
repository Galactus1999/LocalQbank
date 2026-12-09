#!/usr/bin/env python3
"""Regression tests for the pinned v8.3.735 Home accessibility overlay."""
from __future__ import annotations

import importlib.util
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OVERLAY_PATH = ROOT / ".github/ci/rovex_738_test_palette_repair_overlay.py"
SPEC = importlib.util.spec_from_file_location("rovex_738_overlay", OVERLAY_PATH)
assert SPEC and SPEC.loader
OVERLAY = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(OVERLAY)


def archive_test_source() -> str:
    archives = sorted(ROOT.glob("Rovex_v8.3.735_Material_You_Dynamic_Theme_Source.zip"))
    if len(archives) != 1:
        raise AssertionError(f"Expected exactly one pinned v8.3.735 archive, found {len(archives)}")
    member = "app/src/test/java/com/localqbank/library/RovexCompactGlassAccessibilityContractTest.kt"
    with zipfile.ZipFile(archives[0]) as archive:
        return archive.read(member).decode("utf-8")


class HomeAccessibilityOverlayTest(unittest.TestCase):
    def test_exact_v8_3_735_archive_anchor_is_repaired(self):
        result = OVERLAY.access(archive_test_source())
        self.assertIn("primaryStudyActionsPrecedeQuickAccessAndRemainEasyToTap", result)
        self.assertIn(r'sectionDivider(a,\"QUICK ACCESS\")', result)
        self.assertNotIn("withMotionSurface(benPanel", result)

    def test_repair_is_idempotent(self):
        once = OVERLAY.access(archive_test_source())
        self.assertEqual(once, OVERLAY.access(once))


    def test_duplicate_repaired_contract_fails_closed(self):
        repaired = OVERLAY.access(archive_test_source())
        with self.assertRaises(SystemExit):
            OVERLAY.access(repaired + "\\n" + repaired)

    def test_missing_anchor_fails_closed(self):
        with self.assertRaises(SystemExit):
            OVERLAY.access("unrelated test source")

    def test_duplicate_anchor_fails_closed(self):
        legacy = archive_test_source()
        with self.assertRaises(SystemExit):
            OVERLAY.access(legacy + "\n" + legacy)


if __name__ == "__main__":
    unittest.main(verbosity=2)
