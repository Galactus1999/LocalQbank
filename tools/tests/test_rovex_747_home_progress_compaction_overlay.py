#!/usr/bin/env python3
"""Exercise the progress overlay after its real production prerequisites."""
import importlib.util
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ARCHIVE = ROOT / "Rovex_v8.3.735_Material_You_Dynamic_Theme_Source.zip"
BASE = Path("app/src/main/java/com/localqbank/library")
HOME = BASE / "RovexHomeRevolution.kt"
GRADLE = Path("app/build.gradle.kts")
PREVIOUS = [
    ("o742", ".github/ci/rovex_742_pixel_expressive_ui_overlay.py"),
    ("o743", ".github/ci/rovex_743_pixel_home_surface_hierarchy_overlay.py"),
    ("o744", ".github/ci/rovex_744_quiz_chrome_overlay.py"),
    ("o745", ".github/ci/rovex_745_remove_theme_wallpapers_overlay.py"),
]
TARGET = ".github/ci/rovex_747_home_progress_compaction_overlay.py"

def load(name, relative):
    spec = importlib.util.spec_from_file_location(name, ROOT / relative)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

class HomeProgressCompactionTest(unittest.TestCase):
    def setUp(self):
        self.assertTrue(ARCHIVE.is_file(), f"Missing pinned source archive: {ARCHIVE}")
        self.tmp = tempfile.TemporaryDirectory(prefix="rovex-747-")
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name) / "project"
        self.root.mkdir()
        with zipfile.ZipFile(ARCHIVE) as archive:
            archive.extractall(self.root)
        # Reproduce the exact production chain. The previous fixture silently edited
        # Gradle/test versions by hand, bypassing the actual 742-745 prerequisites.
        for name, relative in PREVIOUS:
            load(name, relative).patch(self.root)
        self.target = load("o747", TARGET)

    def test_chart_and_action_are_rebalanced_without_changing_resume(self):
        self.target.patch(self.root)
        home = (self.root / HOME).read_text()
        self.assertRegex(home, r'progressTitle=tv\\(a,"Today.*13\\.5f,ThemeManager\\.text\\(a\\),true\\)')
        self.assertIn('Loading calibrated progress…",19f', home)
        self.assertIn('Using saved answers only",11f', home)
        self.assertIn('▶  Continue QBank",11.5f', home)
        self.assertIn('progressGraph,LinearLayout.LayoutParams(-1,d(108,a))', home)
        self.assertIn('continueButton,LinearLayout.LayoutParams(-1,d(40,a))', home)
        self.assertNotIn('CONTINUE MOST RECENT QBANK', home)
        self.assertIn('AppManagers.qbankLoading.loadLatestResumeTarget { target ->', home)
        self.assertIn('putExtra("testId", target.testId)', home)
        self.assertIn('putExtra("resumeLaunch", true)', home)
        gradle = (self.root / GRADLE).read_text()
        self.assertIn('versionCode = 823', gradle)
        self.assertIn('versionName = "8.3.737"', gradle)

    def test_overlay_is_idempotent(self):
        self.target.patch(self.root)
        first = (self.root / HOME).read_text()
        self.target.patch(self.root)
        self.assertEqual(first, (self.root / HOME).read_text())

if __name__ == "__main__":
    unittest.main(verbosity=2)
