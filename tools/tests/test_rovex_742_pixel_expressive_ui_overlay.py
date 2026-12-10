#!/usr/bin/env python3
"""Regression tests for the pinned v8.3.735 Pixel Expressive UI overlay."""
from __future__ import annotations
import importlib.util
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ARCHIVE = ROOT / "Rovex_v8.3.735_Material_You_Dynamic_Theme_Source.zip"
OVERLAY_PATH = ROOT / ".github/ci/rovex_742_pixel_expressive_ui_overlay.py"
SPEC = importlib.util.spec_from_file_location("rovex_742_overlay", OVERLAY_PATH)
assert SPEC and SPEC.loader
OVERLAY = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(OVERLAY)
BASE = Path("app/src/main/java/com/localqbank/library")

class PixelExpressiveUiOverlayTest(unittest.TestCase):
    def setUp(self):
        self.assertTrue(ARCHIVE.is_file(), f"Missing pinned source archive: {ARCHIVE}")
        self.temp = tempfile.TemporaryDirectory(prefix="rovex-742-test-")
        self.addCleanup(self.temp.cleanup)
        self.project = Path(self.temp.name) / "source"
        self.project.mkdir()
        with zipfile.ZipFile(ARCHIVE) as archive:
            archive.extractall(self.project)

    def test_exact_archive_receives_all_visual_contracts(self):
        OVERLAY.patch(self.project)
        palette = (self.project / BASE / "RovexPremiumPalette.kt").read_text(encoding="utf-8")
        drawable = (self.project / BASE / "RovexPixelExpressiveDrawable.kt").read_text(encoding="utf-8")
        quiz = (self.project / BASE / "QuizLayoutBuilder.kt").read_text(encoding="utf-8")
        flash = (self.project / BASE / "FlashcardStudyActivity.kt").read_text(encoding="utf-8")
        gradle = (self.project / "app/build.gradle.kts").read_text(encoding="utf-8")
        self.assertIn("tertiary = rgb(218,88,76)", palette)
        self.assertIn("tertiary = rgb(255,153,132)", palette)
        self.assertIn("bg = rgb(15,27,48)", palette)
        self.assertIn("canvas.drawPath", drawable)
        self.assertNotIn("background = RovexVisualSurfaceStyle.glass(context, 17f, true)", quiz)
        self.assertNotIn("background = RovexVisualSurfaceStyle.glass(context, 15f, false)", quiz)
        self.assertIn('installMovableToggle(bookmark,"bookmark",0.025f', flash)
        self.assertIn('installMovableToggle(mark,"mark",0.025f', flash)
        self.assertIn("setMargins(dp(58),0,0,0)", flash)
        self.assertNotIn('button("SKIP"', flash)
        self.assertIn('versionName = "8.3.736"', gradle)
        self.assertIn("versionCode = 822", gradle)

    def test_overlay_is_idempotent(self):
        OVERLAY.patch(self.project)
        names = ["RovexPremiumPalette.kt", "RovexPixelExpressiveDrawable.kt", "ThemeManager.kt",
                 "RovexVisualSurfaceStyle.kt", "RovexVisualButtonStyle.kt", "QuizLayoutBuilder.kt",
                 "FlashcardStudyActivity.kt"]
        first = {n: (self.project / BASE / n).read_text(encoding="utf-8") for n in names}
        OVERLAY.patch(self.project)
        second = {n: (self.project / BASE / n).read_text(encoding="utf-8") for n in names}
        self.assertEqual(first, second)

    def test_missing_left_control_anchor_fails_closed(self):
        p = self.project / BASE / "FlashcardStudyActivity.kt"
        s = p.read_text(encoding="utf-8")
        p.write_text(s.replace('installMovableToggle(bookmark,"bookmark",0.90f,0.06f,cardFrame)',
                                'unexpected_control_anchor'), encoding="utf-8")
        with self.assertRaises(SystemExit):
            OVERLAY.patch(self.project)

if __name__ == "__main__":
    unittest.main(verbosity=2)
