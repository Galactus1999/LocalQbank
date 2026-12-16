import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OVERLAY = ROOT / ".github/ci/rovex_phase25_independent_minicpm_overlay.py"
DISCOVER = ROOT / ".github/ci/adaptive-discover.sh"

class Phase25IndependentMiniCpmOverlayTest(unittest.TestCase):
    def test_overlay_payload_is_pinned_and_all_parts_are_present(self):
        source = OVERLAY.read_text(encoding="utf-8")
        self.assertIn('EXPECTED_PATCH_SHA256 = "485f2bfd371952d945e2e0a5f31727b998419e179a8c3e98955739d28782d61f"', source)
        for i in range(1, 5):
            self.assertTrue((OVERLAY.parent / f"rovex_phase25_independent_minicpm.patch.part{i}").is_file())

    def test_overlay_is_scheduled_after_phase1_phase2_and_test_copy(self):
        source = DISCOVER.read_text(encoding="utf-8")
        p1 = source.index("rovex_phase1_qbank_stability_overlay.py")
        p2 = source.index("rovex_phase2_flashcard_performance_overlay.py")
        cp = source.index("RovexQBankBackNavigationInstrumentedTest.kt")
        p25 = source.index("rovex_phase25_independent_minicpm_overlay.py")
        self.assertLess(p1, p2)
        self.assertLess(p2, cp)
        self.assertLess(cp, p25)

    def test_overlay_enforces_isolated_process_and_single_orbit_destination(self):
        source = OVERLAY.read_text(encoding="utf-8")
        for marker in (
            'android:process=":minicpm_process"',
            'fun isMiniCpmProcess(): Boolean = currentProcessName().endsWith(":minicpm_process")',
            'MiniCPM is a fully separate private process',
            'RovexApplicationContextHolder" not in mini_branch',
            'MiniCpmOrbitOverlay.attach(activity)',
            'MiniCpmActivity::class.java',
            'orbit.count("startActivity(") == 1',
            '"MiniCPM" not in lab',
            '"minicpm" not in registry.lower()',
            'withTimeout(INFERENCE_TIMEOUT_MS)',
        ):
            self.assertIn(marker, source)

if __name__ == "__main__":
    unittest.main()
