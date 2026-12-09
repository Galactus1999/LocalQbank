#!/usr/bin/env python3
"""Regression tests for the pinned v8.3.735 Home accessibility overlay."""
from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OVERLAY_PATH = ROOT / ".github/ci/rovex_738_test_palette_repair_overlay.py"
SPEC = importlib.util.spec_from_file_location("rovex_738_overlay", OVERLAY_PATH)
assert SPEC and SPEC.loader
OVERLAY = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(OVERLAY)

LEGACY_ARCHIVE = r'''    @Test fun primaryStudyActionsPrecedeBenAndRemainEasyToTap() {
        val home = source("RovexHomeRevolution.kt")
        val progress = home.indexOf("tag=\\"rovex_home_today_progress\\"")
        val features = home.indexOf("val grid=GridLayout(a)")
        val quick = home.indexOf("content.addView(tv(a,\\"Quick Access\\"")
        val ben = home.indexOf("content.addView(withMotionSurface(benPanel")
        assertTrue(progress >= 0 && features > progress && quick > features && ben > quick)
        assertTrue(home.contains("benActions.addView(benAction(\\"ASK BEN\\",\\"__INPUT__\\",true),LinearLayout.LayoutParams(0,d(48,a)"))
        assertTrue(home.contains("minHeight = d(48,a)"))
        assertTrue(home.contains("minimumHeight=d(48,a)"))
        assertTrue(home.contains("LinearLayout.LayoutParams(-1,d(48,a))"))
    }'''


class HomeAccessibilityOverlayTest(unittest.TestCase):
    def test_exact_v8_3_735_archive_anchor_is_repaired(self):
        result = OVERLAY.access(LEGACY_ARCHIVE)
        self.assertIn("primaryStudyActionsPrecedeQuickAccessAndRemainEasyToTap", result)
        self.assertIn('sectionDivider(a,\\"QUICK ACCESS\\")', result)
        self.assertNotIn("withMotionSurface(benPanel", result)

    def test_repair_is_idempotent(self):
        once = OVERLAY.access(LEGACY_ARCHIVE)
        self.assertEqual(once, OVERLAY.access(once))

    def test_missing_anchor_fails_closed(self):
        with self.assertRaises(SystemExit):
            OVERLAY.access("unrelated test source")

    def test_duplicate_anchor_fails_closed(self):
        with self.assertRaises(SystemExit):
            OVERLAY.access(LEGACY_ARCHIVE + "\n" + LEGACY_ARCHIVE)


if __name__ == "__main__":
    unittest.main(verbosity=2)
