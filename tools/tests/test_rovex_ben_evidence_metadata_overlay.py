#!/usr/bin/env python3
import importlib.util
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OVERLAY = ROOT / ".github/ci/rovex_ben_evidence_metadata_overlay.py"
SPEC = importlib.util.spec_from_file_location("rovex_ben_evidence_metadata_overlay", OVERLAY)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(MODULE)

class BenEvidenceMetadataOverlayTest(unittest.TestCase):
    def make_project(self, root: Path) -> Path:
        (root / "app").mkdir(parents=True)
        (root / "app/build.gradle.kts").write_text(
            'android { defaultConfig { applicationId = "com.localqbank.library" } }',
            encoding="utf-8",
        )
        planner = root / "app/src/main/java/com/localqbank/library/BenContrastiveEvidencePlanner.kt"
        planner.parent.mkdir(parents=True, exist_ok=True)
        planner.write_text(
            "package com.localqbank.library\\n"
            "internal object BenContrastiveEvidencePlanner {\\n"
            "    data class Candidate(val sourceId: Long, val text: String, val score: Double = 0.0)\\n"
            "        val normalized = candidates.asSequence()\\n"
            "            .filter { it.text.isNotBlank() }\\n"
            "            .sortedBy { it.sourceId }\\n"
            "}\\n",
            encoding="utf-8",
        )
        return planner

    def test_patch_is_idempotent_and_preserves_exact_candidate_contract(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            planner = self.make_project(root)
            MODULE.patch(root)
            snapshot = {p.relative_to(root): p.read_bytes() for p in root.rglob("*") if p.is_file()}
            MODULE.patch(root)
            repeated = {p.relative_to(root): p.read_bytes() for p in root.rglob("*") if p.is_file()}
            self.assertEqual(snapshot, repeated, "second overlay application must be byte-for-byte inert")
            source = planner.read_text(encoding="utf-8")
            self.assertEqual(1, source.count(MODULE.NEW))
            self.assertNotIn(MODULE.OLD, source)
            self.assertEqual(MODULE.KOTLIN_TEST, (root / MODULE.TEST).read_text(encoding="utf-8"))

    def test_conflicting_generated_test_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.make_project(root)
            test = root / MODULE.TEST
            test.parent.mkdir(parents=True, exist_ok=True)
            test.write_text("// conflicting test", encoding="utf-8")
            with self.assertRaises(SystemExit):
                MODULE.patch(root)

if __name__ == "__main__":
    unittest.main()
