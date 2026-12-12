#!/usr/bin/env python3
"""Regression checks against the exact generated source produced by adaptive-discover."""
from pathlib import Path
import importlib.util
import shutil
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("rovex_760", ROOT / ".github/ci/rovex_760_qbank_explorer_popup_overlay.py")
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)

class QBankExplorerPopupOverlayTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if len(sys.argv) < 2:
            raise RuntimeError("expected ADAPTIVE_PROJECT path argument")
        cls.source = Path(sys.argv[1]).resolve()
        if not (cls.source / "app/build.gradle.kts").is_file():
            raise RuntimeError("ADAPTIVE_PROJECT does not contain the generated Android source")
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="rovex-760-")
        self.addCleanup(self.temp.cleanup)
        self.project = Path(self.temp.name) / "source"
        shutil.copytree(self.source, self.project)
    def test_popup_replaces_congested_inline_selectors(self):
        source = (self.source / "app/src/main/java/com/localqbank/library/ExamQBankDistributionActivity.kt").read_text()
        for token in ("showExplorerMenu","Exam & questions","PopupMenu","rovex_qbank_explorer_options"): self.assertIn(token, source)
        for token in ("val tabs = LinearLayout(this)","val lenses = HorizontalScrollView(this)","val browseRoutes = ComposeView(this)"): self.assertNotIn(token, source)
        for exam in ("NEET_PG","INI_CET","NEET_SS","INI_SS"): self.assertIn("QBankExamTrack." + exam, source)
    def test_ini_cet_has_its_own_instrumented_load_and_search(self):
        source = (self.source / "app/src/androidTest/java/com/localqbank/library/RovexQBankExplorerInstrumentedTest.kt").read_text()
        self.assertIn("iniCetTrackLoadsCurriculumAndSearchesIndependently", source)
        self.assertIn("QBankExamTrack.INI_CET", source)
        self.assertIn("rovex_qbank_explorer_options", source)
    def test_mbbs_tracks_keep_all_compatible_imports_accessible(self):
        source = (self.source / "app/src/main/java/com/localqbank/library/ExamQBankDistributionActivity.kt").read_text()
        for token in ("All eligible imported questions","catalog.isCompatibleTrack(active","selectedTests = eligible","explicit other-exam markers are excluded"): self.assertIn(token, source)
    def test_version_identity_and_contracts_advance_together(self):
        gradle = (self.source / "app/build.gradle.kts").read_text()
        self.assertIn('applicationId = "com.localqbank.library"', gradle)
        self.assertIn("versionCode = 834", gradle); self.assertIn('versionName = "8.3.748"', gradle)
        for name in ("RovexPhase22HomeAndStudyToolsContractTest.kt","RovexQBankExplorerAndInteractiveGraphContractTest.kt"):
            contract = (self.source / "app/src/test/java/com/localqbank/library" / name).read_text()
            self.assertIn("versionCode = 834", contract); self.assertIn('versionName = "8.3.748"', contract)
    def test_overlay_is_idempotent_on_generated_source(self):
        activity = self.project / "app/src/main/java/com/localqbank/library/ExamQBankDistributionActivity.kt"
        before = activity.read_bytes()
        MODULE.patch(self.project)
        self.assertEqual(before, activity.read_bytes())

if __name__ == "__main__":
    # unittest interprets the source path as a test-name filter; remove it first.
    source = sys.argv.pop(1)
    unittest.main(argv=[sys.argv[0]])
