#!/usr/bin/env python3
"""Phase 3: reject malformed Ben retrieval metadata before evidence ranking."""
from pathlib import Path
import sys

PLANNER = Path("app/src/main/java/com/localqbank/library/BenContrastiveEvidencePlanner.kt")
TEST = Path("app/src/test/java/com/localqbank/library/BenContrastiveEvidencePlannerMetadataTest.kt")
OLD = "            .filter { it.text.isNotBlank() }"
NEW = "            .filter { it.sourceId > 0L && it.score.isFinite() && it.text.isNotBlank() }"

KOTLIN_TEST = """package com.localqbank.library

import com.localqbank.library.ai.context.toEvidencePack
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class BenContrastiveEvidencePlannerMetadataTest {
    @Test
    fun invalidCandidateMetadataIsFilteredBeforeRanking() {
        val result = BenContrastiveEvidencePlanner.plan(
            "Question",
            listOf(
                BenContrastiveEvidencePlanner.Candidate(10L, "valid low", 0.4),
                BenContrastiveEvidencePlanner.Candidate(0L, "zero id", 0.99),
                BenContrastiveEvidencePlanner.Candidate(-1L, "negative id", 0.98),
                BenContrastiveEvidencePlanner.Candidate(20L, "valid high", 0.8),
                BenContrastiveEvidencePlanner.Candidate(20L, "NaN duplicate", Double.NaN),
                BenContrastiveEvidencePlanner.Candidate(30L, "NaN score", Double.NaN),
                BenContrastiveEvidencePlanner.Candidate(40L, "positive infinity", Double.POSITIVE_INFINITY),
                BenContrastiveEvidencePlanner.Candidate(50L, "negative infinity", Double.NEGATIVE_INFINITY)
            )
        )
        assertEquals(listOf(20L, 10L), result.candidates.map { it.sourceId })
        assertTrue(result.candidates.all { it.sourceId > 0L && it.score.isFinite() && it.text.isNotBlank() })
    }

    @Test
    fun duplicateSourceKeepsHighestFiniteScoreAndStableTieOrder() {
        val result = BenContrastiveEvidencePlanner.plan(
            "Question",
            listOf(
                BenContrastiveEvidencePlanner.Candidate(22L, "older duplicate", 0.7),
                BenContrastiveEvidencePlanner.Candidate(22L, "best duplicate", 0.95),
                BenContrastiveEvidencePlanner.Candidate(33L, "tie b", 0.9),
                BenContrastiveEvidencePlanner.Candidate(11L, "tie a", 0.9),
                BenContrastiveEvidencePlanner.Candidate(44L, "lower", 0.1)
            ),
            maxCandidates = 3
        )
        assertEquals(listOf(22L, 11L, 33L), result.candidates.map { it.sourceId })
    }

    @Test
    fun questionAndCandidatesShareOneCharacterBudget() {
        val result = BenContrastiveEvidencePlanner.plan(
            "QUERY",
            listOf(BenContrastiveEvidencePlanner.Candidate(101L, "1234567890", 0.8)),
            maxCandidates = 2,
            maxTotalChars = 12
        )
        assertEquals("QUERY", result.question.single().text)
        assertEquals("1234567", result.candidates.single().text)
        assertEquals(12, result.totalChars())
    }

    @Test
    fun retrievedRecordsRemainCandidatesUntilVerifierChecksThem() {
        val pack = BenContrastiveEvidencePlanner.plan(
            "Q",
            listOf(BenContrastiveEvidencePlanner.Candidate(101L, "retrieved record", 0.8)),
            maxContrastive = 8
        ).toEvidencePack()

        assertEquals(listOf(-1L), pack.questionEvidence.map { it.sourceId })
        assertEquals(listOf(101L), pack.candidateEvidence.map { it.sourceId })
        assertTrue(pack.contrastiveEvidence.isEmpty())
        assertEquals(listOf(101L), pack.candidatesForClaimVerification().map { it.sourceId })
    }

    @Test
    fun zeroCharacterBudgetAdmitsNoRetrievedCandidates() {
        val result = BenContrastiveEvidencePlanner.plan(
            "Q",
            listOf(BenContrastiveEvidencePlanner.Candidate(101L, "retrieved record", 0.8)),
            maxTotalChars = 0
        )
        assertTrue(result.candidates.isEmpty())
        assertEquals(0, result.totalChars())
    }
}
"""

def replace_once(path: Path, old: str, new: str, label: str) -> None:
    source = path.read_text(encoding="utf-8")
    old_count = source.count(old)
    new_count = source.count(new)
    if old_count == 0 and new_count == 1:
        return
    if old_count != 1 or new_count != 0:
        raise SystemExit(
            f"FATAL Ben evidence {label}: expected exactly one original or patched block "
            f"(original={old_count}, patched={new_count})"
        )
    path.write_text(source.replace(old, new, 1), encoding="utf-8")

def patch(root: Path) -> None:
    root = root.resolve()
    gradle = (root / "app/build.gradle.kts").read_text(encoding="utf-8")
    if 'applicationId = "com.localqbank.library"' not in gradle:
        raise SystemExit("FATAL Ben evidence: unexpected applicationId")

    planner_path = root / PLANNER
    if not planner_path.is_file():
        raise SystemExit("FATAL Ben evidence: planner source is missing")
    planner = planner_path.read_text(encoding="utf-8")
    if "data class Candidate(val sourceId: Long, val text: String, val score: Double = 0.0)" not in planner:
        raise SystemExit("FATAL Ben evidence: planner Candidate contract changed")
    replace_once(planner_path, OLD, NEW, "candidate metadata filter")

    test_path = root / TEST
    test_path.parent.mkdir(parents=True, exist_ok=True)
    if test_path.exists():
        if test_path.read_text(encoding="utf-8") != KOTLIN_TEST:
            raise SystemExit("FATAL Ben evidence: Kotlin regression test collision")
    else:
        test_path.write_text(KOTLIN_TEST, encoding="utf-8")

    final = planner_path.read_text(encoding="utf-8")
    if final.count(NEW) != 1 or OLD in final:
        raise SystemExit("FATAL Ben evidence: postcondition failed")
    print("PASS: Ben candidate sourceId/finite-score validation overlay")

if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: rovex_ben_evidence_metadata_overlay.py PROJECT_DIR")
    patch(Path(sys.argv[1]))
