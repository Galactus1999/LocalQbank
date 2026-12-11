from pathlib import Path
import unittest
ROOT = Path(__file__).resolve().parents[2]
JAVA = ROOT / "app/src/main/java/com/localqbank/library"
OVERLAY = ROOT / ".github/ci/rovex_746_exam_distribution_overlay.py"
class ExamSelectionContractTest(unittest.TestCase):
    def test_four_exam_tracks_are_available_and_synced_to_ben(self):
        repo=(JAVA/"ExamQBankDistributionRepository.kt").read_text()
        for name in ("NEET_PG", "INI_CET", "NEET_SS", "INI_SS"):
            self.assertIn(f"{name}(\"", repo)
            self.assertIn(f"QBankExamTrack.{name} -> BenExamProfile.{name}", repo)
    def test_settings_selector_and_qbank_routes_are_integrated_by_overlay(self):
        overlay=OVERLAY.read_text()
        self.assertIn("NEET-PG / INI-CET / NEET-SS / INI-SS", overlay)
        self.assertIn("val choices=listOf(BenExamProfile.NEET_PG, BenExamProfile.INI_CET, BenExamProfile.NEET_SS, BenExamProfile.INI_SS)", overlay)
        self.assertIn("QBankExamTrack.valueOf(selected.name)", overlay)
        self.assertIn('if (active == "qbank")', overlay)
        self.assertIn('if (requested == "qbank")', overlay)
        self.assertIn("Intent(a, MainQBankLibraryActivity::class.java).putExtra(\"showImported\", true)", overlay)
        self.assertIn("startActivity(Intent(this, ExamQBankDistributionActivity::class.java))", overlay)
    def test_explicit_exam_markers_prevent_cross_track_leakage(self):
        repo=(JAVA/"ExamQBankDistributionRepository.kt").read_text()
        activity=(JAVA/"ExamQBankDistributionActivity.kt").read_text()
        for marker in ("hasNeetPgMarker","hasIniCetMarker","hasNeetSsMarker","hasIniSsMarker"):
            self.assertIn(marker,repo)
        self.assertIn("fun isCompatibleTrack(exam: QBankExamTrack, text: String)",repo)
        self.assertIn("catalog.isCompatibleTrack(active, metadata)",activity)
    def test_mixed_neet_ss_and_ini_ss_metadata_is_not_auto_assigned(self):
        repo=(JAVA/"ExamQBankDistributionRepository.kt").read_text()
        self.assertIn("hasNeetSsMarker && hasIniSsMarker", repo)
        self.assertIn("exam == QBankExamTrack.NEET_SS && hasIniSsMarker", repo)
        self.assertIn("exam == QBankExamTrack.INI_SS && hasNeetSsMarker", repo)
        self.assertIn("(first.second - otherBest) in -12..12", repo)
    def test_settings_selection_updates_ben_and_qbank_context(self):
        repo=(JAVA/"ExamQBankDistributionRepository.kt").read_text()
        overlay=OVERLAY.read_text()
        self.assertIn("fun select(context: Context, track: QBankExamTrack)", repo)
        self.assertIn("setBenExamProfile(context, profile)", repo)
        self.assertIn("QBankExamTrackStore.select(activity, QBankExamTrack.valueOf(selected.name))", overlay)
    def test_existing_ben_profile_setter_syncs_qbank_track(self):
        overlay=OVERLAY.read_text()
        self.assertIn("QBankExamTrackStore.syncFromBenProfile(context, profile)", overlay)
        self.assertIn("ROVEX_EXAM_DISTRIBUTION_BEN_PROFILE_SYNC_ANCHOR_MISSING", overlay)
    def test_settings_changes_refresh_active_distribution(self):
        activity=(JAVA/"ExamQBankDistributionActivity.kt").read_text()
        self.assertIn("QBankExamTrack.values().forEach", activity)
        self.assertIn("val persisted = QBankExamTrackStore.selected(this)", activity)
        self.assertIn("track = persisted", activity)
        self.assertIn("currentBenExamProfile(this).toTrackOrDefault()", activity)
        self.assertNotIn("chooseTrack(initial", activity)
    def test_global_cursor_deletion_uses_explicit_source_ownership(self):
        overlay=OVERLAY.read_text()
        instrumentation=(ROOT/".github/ci/adaptive-instrumentation.sh").read_text()
        self.assertIn("globalCursorBelongsToSource(sourceId, globalResume)", overlay)
        self.assertIn("parts.size == 4 &&", overlay)
        self.assertIn("parts[1].toIntOrNull() != null", overlay)
        self.assertIn("parts[3].toLongOrNull() != null", overlay)
        self.assertIn("return testOwnerSourceId?.let { it == sourceId } ?: (explicitSourceId == sourceId)", overlay)
        self.assertIn('sourceId, progressMeta("last_resume_global").orEmpty()', overlay)
        self.assertIn('db.putProgressMeta("last_resume_global"', overlay)
        self.assertIn("globalCursorUsesLiveTestOwnerBeforeEncodedFallback", overlay)
        self.assertIn("for attempt in 1 2 3; do", instrumentation)
    def test_visual_capture_is_opt_in_without_assumption_failure(self):
        overlay=OVERLAY.read_text()
        self.assertIn("if (!explicitlySelected) return", overlay)
        self.assertIn("org.junit.Assume.assumeTrue(\\n", overlay)
if __name__ == "__main__": unittest.main()
