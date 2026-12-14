import unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
OVERLAY = ROOT / ".github/ci/rovex_phase24_minicpm_qbank_audit_overlay.py"
DISCOVER = ROOT / ".github/ci/adaptive-discover.sh"

class Phase24AuditOverlayContractTest(unittest.TestCase):
    def test_model_identity_is_pinned_through_all_runtime_layers(self):
        source = OVERLAY.read_text(encoding="utf-8")
        for marker in ("KEY_MODEL_ID", "requestedModelId", "generativeProfile(requestedModelId)",
                       "modelId = profile.id", "modelId = generatorProfile.id", "generativeProfile(modelId)"):
            self.assertIn(marker, source)
    def test_large_imports_are_off_main_thread_and_serialized(self):
        source = OVERLAY.read_text(encoding="utf-8")
        for marker in ("withContext(Dispatchers.IO)", "@Synchronized", "modelImportInProgress"):
            self.assertIn(marker, source)
    def test_mbbs_topic_mapping_requires_specific_evidence(self):
        source = OVERLAY.read_text(encoding="utf-8")
        for marker in ("hasSpecificTopicEvidence", "hasSpecificSubtopicEvidence",
                       "winner.value - runnerUp.value < 18", "variants.maxBy { it.score }",
                       "hasBothMbbsMarkers"):
            self.assertIn(marker, source)

    def test_replace_helper_is_idempotent_and_fails_closed_on_ambiguity(self):
        import importlib.util
        import tempfile
        spec = importlib.util.spec_from_file_location("phase24_overlay", OVERLAY)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "source.kt"
            target.write_text("before OLD after", encoding="utf-8")
            module.rep(target, "OLD", "NEW", "first application")
            self.assertEqual(target.read_text(encoding="utf-8"), "before NEW after")
            module.rep(target, "OLD", "NEW", "repeat application")
            self.assertEqual(target.read_text(encoding="utf-8"), "before NEW after")
            target.write_text("OLD and OLD", encoding="utf-8")
            with self.assertRaises(SystemExit):
                module.rep(target, "OLD", "NEW", "ambiguous source")

    def test_phase24_runs_after_phase23_before_phase1(self):
        source = DISCOVER.read_text(encoding="utf-8")
        a=source.index("rovex_phase23_ben_minicpm_orbit_overlay.py")
        b=source.index("rovex_phase24_minicpm_qbank_audit_overlay.py")
        c=source.index("rovex_phase1_qbank_stability_overlay.py")
        self.assertLess(a,b); self.assertLess(b,c)

if __name__ == "__main__": unittest.main()
