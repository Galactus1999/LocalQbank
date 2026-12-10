#!/usr/bin/env python3
import importlib.util
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ARCHIVE = ROOT / "Rovex_v8.3.735_Material_You_Dynamic_Theme_Source.zip"
OVERLAY = ROOT / ".github/ci/rovex_747_home_progress_compaction_overlay.py"
SPEC = importlib.util.spec_from_file_location("rovex_747_overlay", OVERLAY)
assert SPEC and SPEC.loader
MOD = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MOD)
HOME = Path("app/src/main/java/com/localqbank/library/RovexHomeRevolution.kt")
GRADLE = Path("app/build.gradle.kts")

class HomeProgressCompactionTest(unittest.TestCase):
    def setUp(self):
        self.assertTrue(ARCHIVE.is_file(), f"Missing pinned source archive: {ARCHIVE}")
        self.tmp = tempfile.TemporaryDirectory(prefix="rovex-747-")
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name) / "project"
        self.root.mkdir()
        with zipfile.ZipFile(ARCHIVE) as z:
            z.extractall(self.root)
        gradle = (self.root / GRADLE).read_text()
        gradle = gradle.replace("versionCode = 821", "versionCode = 822", 1)
        gradle = gradle.replace('versionName = "8.3.735"', 'versionName = "8.3.736"', 1)
        (self.root / GRADLE).write_text(gradle)
        contract = self.root / "app/src/test/java/com/localqbank/library/RovexPhase22HomeAndStudyToolsContractTest.kt"
        source_test = contract.read_text()
        source_test = source_test.replace("versionCode = 821", "versionCode = 822", 1)
        source_test = source_test.replace('versionName = "8.3.735"', 'versionName = "8.3.736"', 1)
        contract.write_text(source_test)

    def test_chart_and_action_are_rebalanced_without_changing_resume(self):
        MOD.patch(self.root)
        home = (self.root / HOME).read_text()
        self.assertIn('Today\'s Progress",13.5f', home)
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
        MOD.patch(self.root)
        first = (self.root / HOME).read_text()
        MOD.patch(self.root)
        self.assertEqual(first, (self.root / HOME).read_text())

if __name__ == "__main__":
    unittest.main(verbosity=2)
