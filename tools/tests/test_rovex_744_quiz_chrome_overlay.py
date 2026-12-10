#!/usr/bin/env python3
"""Regression tests for the pinned v8.3.735 quiz chrome repair overlay."""
from __future__ import annotations
import importlib.util
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ARCHIVE = ROOT / "Rovex_v8.3.735_Material_You_Dynamic_Theme_Source.zip"
BASE = Path("app/src/main/java/com/localqbank/library")

def load_overlay(name: str, filename: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / ".github/ci" / filename)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

PIXEL = load_overlay("rovex_742", "rovex_742_pixel_expressive_ui_overlay.py")
HOME = load_overlay("rovex_743", "rovex_743_pixel_home_surface_hierarchy_overlay.py")
QUIZ = load_overlay("rovex_744", "rovex_744_quiz_chrome_overlay.py")

class QuizChromeRepairTest(unittest.TestCase):
    def setUp(self):
        self.assertTrue(ARCHIVE.is_file(), f"Missing pinned archive: {ARCHIVE}")
        self.tmp = tempfile.TemporaryDirectory(prefix="rovex-744-")
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name) / "project"
        self.root.mkdir()
        with zipfile.ZipFile(ARCHIVE) as archive:
            archive.extractall(self.root)
        PIXEL.patch(self.root)
        HOME.patch(self.root)
        QUIZ.patch(self.root)

    def test_quiz_window_has_explicit_cutout_and_navigation_insets(self):
        source = (self.root / BASE / "QuizActivity.kt").read_text(encoding="utf-8")
        self.assertIn("bars.hide(WindowInsetsCompat.Type.statusBars())", source)
        self.assertIn("bars.show(WindowInsetsCompat.Type.navigationBars())", source)
        self.assertIn("WindowInsetsCompat.Type.displayCutout()).top", source)
        self.assertIn("WindowInsetsCompat.Type.navigationBars()).bottom", source)
        self.assertIn("ViewCompat.setOnApplyWindowInsetsListener(quizRoot)", source)
        self.assertNotIn("hide(androidx.core.view.WindowInsetsCompat.Type.systemBars())", source)

    def test_header_and_footer_geometry_are_compact_and_not_nested(self):
        source = (self.root / BASE / "QuizLayoutBuilder.kt").read_text(encoding="utf-8")
        self.assertIn("root.addView(top, LinearLayout.LayoutParams(-1, dp(48)))", source)
        self.assertIn("root.addView(infoRow, LinearLayout.LayoutParams(-1, dp(42)))", source)
        self.assertIn("actionWrap.addView(actionBar, FrameLayout.LayoutParams(-1, dp(44)))", source)
        self.assertIn("root.addView(actionWrap, LinearLayout.LayoutParams(-1, dp(52))", source)
        self.assertIn("ThemeManager.get(context) == ThemeManager.PIXEL", source)
        self.assertIn("RovexVisualSurfaceStyle.glass(context, 24f, true)", source)
        self.assertIn("background = android.graphics.drawable.ColorDrawable(Color.TRANSPARENT)", source)
        self.assertIn("setBackgroundColor(Color.TRANSPARENT)", source)
        self.assertNotIn("elevation = dp(4).toFloat()", source)

    def test_overlay_chain_is_idempotent(self):
        files = [self.root / BASE / "QuizActivity.kt", self.root / BASE / "QuizLayoutBuilder.kt"]
        first = [p.read_text(encoding="utf-8") for p in files]
        PIXEL.patch(self.root)
        HOME.patch(self.root)
        QUIZ.patch(self.root)
        second = [p.read_text(encoding="utf-8") for p in files]
        self.assertEqual(first, second)

if __name__ == "__main__":
    unittest.main(verbosity=2)
