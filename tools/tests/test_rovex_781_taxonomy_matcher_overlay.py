#!/usr/bin/env python3
"""Patch-contract and idempotence test for Phase 781."""
from pathlib import Path
import importlib.util
import tempfile

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("phase781", ROOT / ".github/ci/rovex_781_taxonomy_matcher_overlay.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

OLD = '''package com.localqbank.library
class MedicalTaxonomyRepository {
    private val nodes: List<MedicalTaxonomyNode> = load(context.applicationContext)
    fun search(query: String, limit: Int = 12): List<MedicalTaxonomyMatch> = rankNodes(nodes, query, limit)
    fun classify(text: String, limit: Int = 5): List<MedicalTaxonomyMatch> {
        val hay = normalize(text)
        if (hay.length < 2) return emptyList()
        return nodes.asSequence().mapNotNull { node ->
            val terms = (listOf(node.subject, node.topic, node.subtopic) + node.deepTopics + node.aliases)
                .map(::normalize).filter { it.length >= 2 }.distinct()
            val matched = terms.filter { containsPhrase(hay, it) }
            if (matched.isEmpty()) return@mapNotNull null
            val score = matched.sumOf { term ->
                when {
                    normalize(node.subject) == term -> 80
                    normalize(node.subtopic) == term -> 70
                    normalize(node.topic) == term -> 45
                    node.deepTopics.any { normalize(it) == term } -> 55
                    else -> 35
                } + term.split(' ').size.coerceAtMost(4) * 3
            }
            MedicalTaxonomyMatch(node, score, matched.take(6))
        }.sortedWith(compareByDescending<MedicalTaxonomyMatch> { it.score }.thenBy { it.node.path })
            .take(limit.coerceIn(1, 20)).toList()
    }
}
'''

def main():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        base = root / "app/src/main/java/com/localqbank/library"
        base.mkdir(parents=True)
        (base / "MedicalTaxonomyRepository.kt").write_text(OLD, encoding="utf-8")
        (base / "ExamQBankDistributionActivity.kt").write_text("""    private var refreshAfterLibrary = false
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
    }
    override fun onDestroy() {
        loadGeneration++
    }
    else if (refreshAfterLibrary)
""", encoding="utf-8")
        module.patch(root)
        repo = (base / "MedicalTaxonomyRepository.kt").read_text(encoding="utf-8")
        assert "private val matcher: MedicalTaxonomyMatcher" in repo
        assert "matcher.search(query, limit)" in repo
        assert "matcher.classify(text, limit)" in repo
        matcher = (base / "MedicalTaxonomyMatcher.kt").read_text(encoding="utf-8")
        assert "classificationPostings" in matcher
        assert "phraseSet(hay)" in matcher
        test = root / "app/src/test/java/com/localqbank/library/MedicalTaxonomyMatcherParityTest.kt"
        assert test.is_file()
        before = {p: p.read_bytes() for p in base.parent.parent.rglob("*") if p.is_file()}
        module.patch(root)
        after = {p: p.read_bytes() for p in base.parent.parent.rglob("*") if p.is_file()}
        assert before == after, "Phase 781 is not idempotent"
    print("PASS: Phase 781 patch anchors, parity test generation and idempotence.")

if __name__ == "__main__":
    main()
