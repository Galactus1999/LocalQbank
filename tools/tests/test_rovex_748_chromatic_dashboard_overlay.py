#!/usr/bin/env python3
"""Verify the full pinned Pixel/Home overlay chain and chromatic dashboard policy."""
import importlib.util
import tempfile
import zipfile
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]
ARCHIVE = ROOT / "Rovex_v8.3.735_Material_You_Dynamic_Theme_Source.zip"
BASE = Path("app/src/main/java/com/localqbank/library")

def load(name, path):
    spec = importlib.util.spec_from_file_location(name, ROOT / path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

CHAIN = [
    ("o742", ".github/ci/rovex_742_pixel_expressive_ui_overlay.py"),
    ("o743", ".github/ci/rovex_743_pixel_home_surface_hierarchy_overlay.py"),
    ("o744", ".github/ci/rovex_744_quiz_chrome_overlay.py"),
    ("o745", ".github/ci/rovex_745_remove_theme_wallpapers_overlay.py"),
    ("o747", ".github/ci/rovex_747_home_progress_compaction_overlay.py"),
    ("o748", ".github/ci/rovex_748_chromatic_dashboard_overlay.py"),
]

class ChromaticDashboardOverlayTest(unittest.TestCase):
    def setUp(self):
        self.assertTrue(ARCHIVE.is_file(), f"Missing pinned source archive: {ARCHIVE}")
        self.tmp = tempfile.TemporaryDirectory(prefix="rovex-748-")
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name) / "project"
        self.root.mkdir()
        with zipfile.ZipFile(ARCHIVE) as archive:
            archive.extractall(self.root)

    def apply_chain(self):
        for index, (name, path) in enumerate(CHAIN):
            module = load(name, path)
            module.patch(self.root)

    def test_dashboard_panels_are_distinctly_coloured_and_semantically_safe(self):
        self.apply_chain()
        style = (self.root / BASE / "RovexVisualSurfaceStyle.kt").read_text()
        home = (self.root / BASE / "RovexHomeRevolution.kt").read_text()
        self.assertIn("fun dashboardAccent(context: Context, variant: Int): Int", style)
        self.assertIn("Color.rgb(72, 132, 255)", style)
        self.assertIn("Color.rgb(20, 178, 164)", style)
        self.assertIn("Color.rgb(255, 112, 132)", style)
        self.assertIn("Color.rgb(160, 122, 245)", style)
        self.assertIn("Color.rgb(111, 190, 112)", style)
        self.assertIn("Color.rgb(255, 180, 66)", style)
        self.assertIn("Color.TRANSPARENT", style)
        self.assertIn("glass(context, radiusDp, true)", style)
        self.assertIn("ThemeManager.get(context) != ThemeManager.PIXEL", style)
        self.assertIn("RovexVisualSurfaceStyle.homePanel(c,18f,index)", home)
        self.assertIn("RovexVisualSurfaceStyle.homeFeature(a,18f,when(title)", home)
        self.assertIn("background=card(a,0)", home)
        self.assertIn("background=card(a,5)", home)
        self.assertIn("ThemeManager.text(a)", home)
        self.assertIn("loadLatestResumeTarget", home)
        gradle = (self.root / "app/build.gradle.kts").read_text()
        self.assertIn('versionCode = 824', gradle)
        self.assertIn('versionName = "8.3.738"', gradle)

    def test_full_overlay_chain_is_idempotent(self):
        self.apply_chain()
        home_path = self.root / BASE / "RovexHomeRevolution.kt"
        style_path = self.root / BASE / "RovexVisualSurfaceStyle.kt"
        first_home = home_path.read_text()
        first_style = style_path.read_text()
        load("o748_repeat", CHAIN[-1][1]).patch(self.root)
        self.assertEqual(first_home, home_path.read_text())
        self.assertEqual(first_style, style_path.read_text())

if __name__ == "__main__":
    unittest.main(verbosity=2)
