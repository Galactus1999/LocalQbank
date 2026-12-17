#!/usr/bin/env python3
"""Fixture/idempotence test for the Phase 27 Ben grounding overlay."""
from __future__ import annotations
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OVERLAY = ROOT / ".github/ci/rovex_phase27_ben_grounding_overlay.py"

def put(root: Path, rel: str, value: str) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(value, encoding="utf-8")

def main() -> None:
    with tempfile.TemporaryDirectory(prefix="phase27-grounding-") as temp:
        project = Path(temp)
        put(project, "app/src/main/java/com/localqbank/library/BenAnswerVerifier.kt", '''package com.localqbank.library
class BenAnswerVerifier {
    data class Verification(val acceptable:Boolean, val score:Int, val criticalClaims:List<String> = emptyList(), val citationValid:Boolean = true)
    fun verify(
        query: String,
        answer: String,
        plan: BenCognitiveArchitecture.Plan,
        evidence: List<EvidenceItem> = emptyList()
    ): Verification {
        if (answer.isBlank()) return Verification(false, 0)
        // Deterministic/local callers without grounded evidence retain the legacy lightweight gate.
        if (evidence.isEmpty()) return Verification(score >= 50, score.coerceIn(0, 100))
        return Verification(true, 70)
    }
    data class EvidenceItem(val index:Int, val hitId:Long? = null, val text:String)
}
''')
        put(project, "app/src/main/java/com/localqbank/library/BenCognitiveArchitecture.kt", '''package com.localqbank.library
class BenCognitiveArchitecture {
    fun answer(clean:String, candidate:String, plan:Plan, evidence:List<BenAnswerVerifier.EvidenceItem>, modelUsed:Boolean):String {
        if (!control.cognitiveCoreEnabled) {
            val fallback = baseAnswer?.takeIf { it.isNotBlank() } ?: deterministic.answer(clean, currentQuestion).body
            return Result(BenResponsePolicy.normalize(fallback).orEmpty(), Plan(clean, null, emptyList(), emptySet(), listOf("legacy_local_fallback"), 35), true, 35, false)
        }
        val verification = if (control.verifierEnabled || (modelUsed && evidence.isNotEmpty())) {
            verifier.verify(clean, candidate, plan, evidence)
        } else {
            BenAnswerVerifier.Verification(true, 70, emptyList(), true)
        }
        return candidate
    }
}
''')
        put(project, "app/src/test/java/com/localqbank/library/BenAnswerVerifierTest.kt", '''package com.localqbank.library
class BenAnswerVerifierTest {
    @Test fun unsupported_visual_finding_is_rejected() {
        TODO()
    }
}
''')
        put(project, "app/src/test/java/com/localqbank/library/BenMiniCpmPrimaryPathRegressionTest.kt", '''package com.localqbank.library
class BenMiniCpmPrimaryPathRegressionTest {
    @Test fun selectedModelIdentityIsPinnedAcrossBinderAndNativeRuntime() {}
}
''')
        def run():
            result = subprocess.run([sys.executable, str(OVERLAY), str(project)], capture_output=True, text=True)
            if result.returncode:
                raise AssertionError(result.stdout + result.stderr)
            return result
        run()
        verifier = (project / "app/src/main/java/com/localqbank/library/BenAnswerVerifier.kt").read_text()
        architecture = (project / "app/src/main/java/com/localqbank/library/BenCognitiveArchitecture.kt").read_text()
        tests = (project / "app/src/test/java/com/localqbank/library/BenAnswerVerifierTest.kt").read_text()
        assert "requireEvidence: Boolean = false" in verifier
        assert "if (requireEvidence) Verification(false, 0, emptyList(), false)" in verifier
        assert "control.verifierEnabled || modelUsed" in architecture
        assert "requireEvidence = modelUsed" in architecture
        assert "if (modelUsed) deterministic.answer(clean, currentQuestion).body" in architecture
        assert "neural_answer_without_retrieved_evidence_fails_closed" in tests
        before = {str(p.relative_to(project)): p.read_bytes() for p in project.rglob("*") if p.is_file()}
        run()
        after = {str(p.relative_to(project)): p.read_bytes() for p in project.rglob("*") if p.is_file()}
        assert before == after, "Phase 27 overlay is not idempotent"
        print("PASS: Phase 27 grounding overlay fixture, fail-closed neural path and idempotence")

if __name__ == "__main__":
    main()
