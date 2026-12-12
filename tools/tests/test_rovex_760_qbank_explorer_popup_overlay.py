#!/usr/bin/env python3
"""Regression tests for the v8.3.748 QBank explorer popup and MBBS access."""
from pathlib import Path
import importlib.util
import tempfile
import unittest
import zipfile
ROOT = Path(__file__).resolve().parents[2]
ARCHIVE = ROOT / "Rovex_v8.3.735_Material_You_Dynamic_Theme_Source.zip"
SPEC = importlib.util.spec_from_file_location("rovex_760", ROOT / ".github/ci/rovex_760_qbank_explorer_popup_overlay.py")
MODULE = importlib.util.module_from_spec(SPEC); SPEC.loader.exec_module(MODULE)
class QBankExplorerPopupOverlayTest(unittest.TestCase):
    def setUp(self):
        self.assertTrue(ARCHIVE.is_file(), f"Missing pinned source archive: {ARCHIVE}")
        self.temp = tempfile.TemporaryDirectory(prefix="rovex-760-"); self.addCleanup(self.temp.cleanup)
        self.project = Path(self.temp.name) / "source"; self.project.mkdir()
        with zipfile.ZipFile(ARCHIVE) as archive: archive.extractall(self.project)
        names = ["742_pixel_expressive_ui","743_pixel_home_surface_hierarchy","744_quiz_chrome","745_remove_theme_wallpapers",
                 "746_exam_distribution","747_home_progress_compaction","748_chromatic_dashboard","749_dashboard_proportion_audit",
                 "750_home_today_glass","751_home_continue_qbank_footer","752_aurora_progress_graph","753_semantic_color_ownership",
                 "754_qbank_explorer_graph","756_compose_kotlin_alignment","755_clinical_route","757_qbank_catalog_terminal",
                 "758_flashcard_session_snapshot","759_pixel_dynamic_theme_typography"]
        for name in names:
            filename = next((ROOT / ".github/ci").glob("rovex_" + name + "_overlay.py"))
            spec = importlib.util.spec_from_file_location(name, filename)
            module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module); module.patch(self.project)
        MODULE.patch(self.project)
    def test_popup_replaces_congested_inline_selectors(self):
        source = (self.project / "app/src/main/java/com/localqbank/library/ExamQBankDistributionActivity.kt").read_text()
        for token in ("showExplorerMenu","Exam & questions","PopupMenu","rovex_qbank_explorer_options"): self.assertIn(token, source)
        for token in ("val tabs = LinearLayout(this)","val lenses = HorizontalScrollView(this)","val browseRoutes = ComposeView(this)"): self.assertNotIn(token, source)
        for exam in ("NEET_PG","INI_CET","NEET_SS","INI_SS"): self.assertIn("QBankExamTrack." + exam, source)
    def test_ini_cet_has_its_own_instrumented_load_and_search(self):
        source = (self.project / "app/src/androidTest/java/com/localqbank/library/RovexQBankExplorerInstrumentedTest.kt").read_text()
        self.assertIn("iniCetTrackLoadsCurriculumAndSearchesIndependently", source)
        self.assertIn("QBankExamTrack.INI_CET", source)
        self.assertIn("rovex_qbank_explorer_options", source)
    def test_mbbs_tracks_keep_all_compatible_imports_accessible(self):
        source = (self.project / "app/src/main/java/com/localqbank/library/ExamQBankDistributionActivity.kt").read_text()
        for token in ("All eligible imported questions","catalog.isCompatibleTrack(active","selectedTests = eligible","explicit other-exam markers are excluded"): self.assertIn(token, source)
    def test_version_identity_and_contracts_advance_together(self):
        gradle = (self.project / "app/build.gradle.kts").read_text()
        self.assertIn('applicationId = "com.localqbank.library"', gradle)
        self.assertIn("versionCode = 834", gradle); self.assertIn('versionName = "8.3.748"', gradle)
        for name in ("RovexPhase22HomeAndStudyToolsContractTest.kt","RovexQBankExplorerAndInteractiveGraphContractTest.kt"):
            contract = (self.project / "app/src/test/java/com/localqbank/library" / name).read_text()
            self.assertIn("versionCode = 834", contract); self.assertIn('versionName = "8.3.748"', contract)
    def test_overlay_is_idempotent(self):
        path = self.project / "app/src/main/java/com/localqbank/library/ExamQBankDistributionActivity.kt"
        before = path.read_bytes(); MODULE.patch(self.project); self.assertEqual(before, path.read_bytes())
if __name__ == "__main__": unittest.main(verbosity=2)
