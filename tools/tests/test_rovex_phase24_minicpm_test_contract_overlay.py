import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OVERLAY = ROOT / ".github/ci/rovex_phase24_minicpm_test_contract_overlay.py"
DISCOVER = ROOT / ".github/ci/adaptive-discover.sh"

class Phase24MiniCpmTestContractOverlayTest(unittest.TestCase):
    def test_discovery_applies_contract_alignment_after_phase24(self):
        source = DISCOVER.read_text(encoding="utf-8")
        phase24 = source.index("rovex_phase24_minicpm_qbank_audit_overlay.py")
        repair = source.index("rovex_phase24_minicpm_test_contract_overlay.py")
        phase1 = source.index("rovex_phase1_qbank_stability_overlay.py")
        self.assertLess(phase24, repair)
        self.assertLess(repair, phase1)

    def test_stale_and_phase23_assertions_are_rewritten_and_overlay_is_idempotent(self):
        variants = (
            'assertTrue(pipeline.contains("inference.generateStream(prompt, if (miniCpm) 128 else 256)"))\\n',
            'assertTrue(pipeline.contains("inference.generateStream(prompt, if (miniCpm) 128 else 256, generatorProfile.id)"))\\n',
        )
        for initial in variants:
            with self.subTest(initial=initial), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                target = root / "app/src/test/java/com/localqbank/library/BenMiniCpmPrimaryPathRegressionTest.kt"
                target.parent.mkdir(parents=True)
                target.write_text(initial, encoding="utf-8")
                subprocess.run([sys.executable, str(OVERLAY), str(root)], check=True, capture_output=True, text=True)
                result = target.read_text(encoding="utf-8")
                self.assertIn("modelId = generatorProfile.id", result)
                subprocess.run([sys.executable, str(OVERLAY), str(root)], check=True, capture_output=True, text=True)
                self.assertEqual(result, target.read_text(encoding="utf-8"))

if __name__ == "__main__":
    unittest.main()
