"""Guard downstream overlay version handling against stale fixed-version allow-lists."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]
CI = ROOT / ".github/ci"


class DownstreamOverlayVersionContractTest(unittest.TestCase):
    def source(self, name: str) -> str:
        return (CI / name).read_text(encoding="utf-8")

    def test_source_version_uses_the_current_workflow_run_number(self):
        source = self.source("rovex_762_source_contract_overlay.py")
        self.assertIn('os.environ.get("GITHUB_RUN_NUMBER"', source)
        self.assertIn("versionCode = {TARGET_CODE}", source)
        self.assertIn('TARGET_NAME = "8.3.762"', source)

    def test_pixel_overlay_accepts_only_the_audited_downstream_version_contract(self):
        source = self.source("rovex_765_gone_pixel_cube_theme_overlay.py")
        self.assertIn("def is_downstream(text)", source)
        self.assertIn("or is_downstream(g)", source)
        self.assertIn("or is_downstream(gs)", source)

    def test_minicpm_and_flashcard_overlays_preserve_monotonic_version_contract(self):
        for name in (
            "rovex_769_minicpm_pixel_orbit_flashcard_overlay.py",
            "rovex_770_flashcard_rating_monochrome_pixel_overlay.py",
            "rovex_771_flashcard_first_card_latency_overlay.py",
        ):
            source = self.source(name)
            self.assertIn("def is_downstream(text)", source, name)
            self.assertIn("or is_downstream(g)", source, name)
            if name == "rovex_771_flashcard_first_card_latency_overlay.py":
                self.assertIn("selected_name = re.search", source, name)
                self.assertIn("version_name_pattern", source, name)
                self.assertIn('p.write_text(s, encoding="utf-8")', source, name)
            else:
                self.assertIn(r'versionName = \"8.3.762\"', source, name)

    def test_phase_775_preserves_workflow_version_while_applying_qbank_repair(self):
        source = self.source("rovex_775_qbank_pixel10_distribution_overlay.py")
        self.assertIn("preserved_version = is_downstream(version)", source)
        self.assertIn("or is_downstream(final_version)", source)
        self.assertIn("if not preserved_version:", source)


if __name__ == "__main__":
    unittest.main(verbosity=2)
