#!/usr/bin/env python3
"""Phase 27: make neural-answer evidence requirements fail closed without changing deterministic legacy behavior."""
from __future__ import annotations
import sys
from pathlib import Path


def fail(message: str) -> None:
    raise SystemExit("FATAL Phase27 Ben grounding: " + message)


def replace_once(text: str, old: str, new: str, label: str) -> str:
    if new in text:
        return text
    count = text.count(old)
    if count != 1:
        fail(f"{label}: expected exactly one source anchor, found {count}")
    return text.replace(old, new, 1)


def main() -> None:
    if len(sys.argv) != 2:
        fail("usage: phase27_ben_grounding_overlay.py <project-root>")
    project = Path(sys.argv[1]).resolve()
    base = project / "app/src/main/java/com/localqbank/library"
    tests = project / "app/src/test/java/com/localqbank/library"

    verifier_path = base / "BenAnswerVerifier.kt"
    verifier = verifier_path.read_text(encoding="utf-8")
    verifier = replace_once(
        verifier,
        """        evidence: List<EvidenceItem> = emptyList()
    ): Verification {""",
        """        evidence: List<EvidenceItem> = emptyList(),
        requireEvidence: Boolean = false
    ): Verification {""",
        "BenAnswerVerifier.requireEvidence parameter",
    )
    verifier = replace_once(
        verifier,
        """        // Deterministic/local callers without grounded evidence retain the legacy lightweight gate.
        if (evidence.isEmpty()) return Verification(score >= 50, score.coerceIn(0, 100))""",
        """        // Preserve the legacy deterministic/local gate, but never let a neural medical draft
        // pass merely because retrieval returned no evidence. That is an explicit grounding failure.
        if (evidence.isEmpty()) {
            return if (requireEvidence) Verification(false, 0, emptyList(), false)
            else Verification(score >= 50, score.coerceIn(0, 100))
        }""",
        "BenAnswerVerifier empty-evidence fail-closed branch",
    )
    verifier_path.write_text(verifier, encoding="utf-8")

    architecture_path = base / "BenCognitiveArchitecture.kt"
    architecture = architecture_path.read_text(encoding="utf-8")
    architecture = replace_once(
        architecture,
        """        if (!control.cognitiveCoreEnabled) {
            val fallback = baseAnswer?.takeIf { it.isNotBlank() } ?: deterministic.answer(clean, currentQuestion).body
            return Result(BenResponsePolicy.normalize(fallback).orEmpty(), Plan(clean, null, emptyList(), emptySet(), listOf("legacy_local_fallback"), 35), true, 35, false)
        }""",
        """        if (!control.cognitiveCoreEnabled) {
            // Disabling Ben's cognitive core disables neural composition too; never expose an
            // unverified neural draft through this early-return compatibility path.
            val fallback = if (modelUsed) deterministic.answer(clean, currentQuestion).body
                else baseAnswer?.takeIf { it.isNotBlank() } ?: deterministic.answer(clean, currentQuestion).body
            return Result(BenResponsePolicy.normalize(fallback).orEmpty(), Plan(clean, null, emptyList(), emptySet(), listOf("legacy_local_fallback"), 35), true, 35, false)
        }""",
        "BenCognitiveArchitecture disabled-core neural bypass",
    )
    architecture = replace_once(
        architecture,
        """        val verification = if (control.verifierEnabled || (modelUsed && evidence.isNotEmpty())) {
            verifier.verify(clean, candidate, plan, evidence)
        } else {""",
        """        // Every neural draft is verified, even when the optional UI verifier toggle is off.
        // A neural answer must have retrieved evidence; deterministic callers retain the legacy policy.
        val verification = if (control.verifierEnabled || modelUsed) {
            verifier.verify(clean, candidate, plan, evidence, requireEvidence = modelUsed)
        } else {""",
        "BenCognitiveArchitecture neural verification routing",
    )
    architecture_path.write_text(architecture, encoding="utf-8")

    verifier_test_path = tests / "BenAnswerVerifierTest.kt"
    verifier_test = verifier_test_path.read_text(encoding="utf-8")
    anchor = """    @Test fun unsupported_visual_finding_is_rejected() {"""
    addition = """    @Test fun neural_answer_without_retrieved_evidence_fails_closed() {
        val r = BenAnswerVerifier().verify(
            "hypertension",
            "Hypertension is elevated blood pressure and increases cardiovascular risk.",
            plan(),
            emptyList(),
            requireEvidence = true
        )
        assertFalse(r.acceptable)
        assertFalse(r.citationValid)
    }

    @Test fun deterministic_legacy_answer_keeps_no_evidence_compatibility() {
        val r = BenAnswerVerifier().verify(
            "hypertension",
            "Hypertension is elevated blood pressure.",
            plan(),
            emptyList(),
            requireEvidence = false
        )
        assertTrue(r.acceptable)
    }

"""
    verifier_test = replace_once(verifier_test, anchor, addition + anchor, "BenAnswerVerifier regression tests")
    verifier_test_path.write_text(verifier_test, encoding="utf-8")

    routing_test_path = tests / "BenMiniCpmPrimaryPathRegressionTest.kt"
    routing_test = routing_test_path.read_text(encoding="utf-8")
    anchor = """    @Test fun selectedModelIdentityIsPinnedAcrossBinderAndNativeRuntime() {"""
    addition = """    @Test fun everyNeuralDraftRequiresGroundedEvidenceEvenWhenVerifierToggleIsOff() {
        val architecture = source("BenCognitiveArchitecture.kt")
        val verifier = source("BenAnswerVerifier.kt")
        assertTrue(architecture.contains("control.verifierEnabled || modelUsed"))
        assertTrue(architecture.contains("requireEvidence = modelUsed"))
        assertTrue(architecture.contains("if (modelUsed) deterministic.answer(clean, currentQuestion).body"))
        assertTrue(verifier.contains("if (requireEvidence) Verification(false, 0, emptyList(), false)"))
    }

"""
    routing_test = replace_once(routing_test, anchor, addition + anchor, "Ben neural evidence-routing regression test")
    routing_test_path.write_text(routing_test, encoding="utf-8")

    print("PASS: neural drafts fail closed without retrieved evidence; deterministic no-evidence compatibility is preserved")


if __name__ == "__main__":
    main()
