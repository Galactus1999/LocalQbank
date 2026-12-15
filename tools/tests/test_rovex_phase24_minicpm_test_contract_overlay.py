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

    def test_phase25_read_only_insight_routing_contract_is_repaired_and_idempotent(self):
        q = chr(92) + '"'
        fixture = '''class BenMiniCpmPrimaryPathRegressionTest {
    @Test fun BenRetainsItsOwnGeneratorAndFullGroundedContext() {
        assertTrue(pipeline.contains("inference.generateStream(prompt, 256, modelId = generatorProfile.id)"))
    }
    @Test fun optionalSlmCanReadQBankAndFlashcardSignalsWithoutOwningTheirData() {
        val tools = source("BenToolRegistry.kt")
        val engine = source("ExperiencePerformanceManager.kt")
        assertTrue(engine.contains("__QUOTE__what should i study__QUOTE__"))
        assertTrue(engine.contains("__QUOTE__study plan__QUOTE__"))
        assertTrue(engine.contains("fastDeterministicFallback(command)"))
    }
}'''.replace("__QUOTE__", q)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "app/src/test/java/com/localqbank/library/BenMiniCpmPrimaryPathRegressionTest.kt"
            target.parent.mkdir(parents=True)
            target.write_text(fixture, encoding="utf-8")
            subprocess.run([sys.executable, str(OVERLAY), str(root)], check=True, capture_output=True, text=True)
            result = target.read_text(encoding="utf-8")
            self.assertIn('source("BenGroundedNeuralPipeline.kt")', result)
            self.assertIn('engine.contains("neuralPipeline.run(command, chatHistory)")', result)
            self.assertIn("val actionRouting = engine.substringAfter", result)
            self.assertFalse(any("assertTrue(engine.contains" in line and "what should i study" in line for line in result.splitlines()))
            subprocess.run([sys.executable, str(OVERLAY), str(root)], check=True, capture_output=True, text=True)
            self.assertEqual(result, target.read_text(encoding="utf-8"))

    def test_phase25_partial_or_ambiguous_contract_fails_closed(self):
        q = chr(92) + '"'
        fixture = '''class BenMiniCpmPrimaryPathRegressionTest {
    @Test fun BenRetainsItsOwnGeneratorAndFullGroundedContext() {
        assertTrue(pipeline.contains("inference.generateStream(prompt, 256, modelId = generatorProfile.id)"))
    }
    @Test fun optionalSlmCanReadQBankAndFlashcardSignalsWithoutOwningTheirData() {
        assertTrue(engine.contains("__QUOTE__what should i study__QUOTE__"))
    }
}'''.replace("__QUOTE__", q)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "app/src/test/java/com/localqbank/library/BenMiniCpmPrimaryPathRegressionTest.kt"
            target.parent.mkdir(parents=True)
            target.write_text(fixture, encoding="utf-8")
            result = subprocess.run([sys.executable, str(OVERLAY), str(root)], capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("Ben read-only learner-insight contract mismatch", result.stderr)

if __name__ == "__main__":
    unittest.main()
