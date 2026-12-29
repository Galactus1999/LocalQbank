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
        engine_fixture = '''    private val keywordNodeFrequencyByGroup: Map<Pair<QBankExamTrack, String>, Map<String, Int>> by lazy(LazyThreadSafetyMode.PUBLICATION) {
        val counts = HashMap<Pair<QBankExamTrack, String>, MutableMap<String, Int>>()
        topics.forEach { node ->
            node.keywords.map(ExamQBankDistributionRepository::normalize).filter { it.length >= 2 }.distinct().forEach { keyword ->
                val bucket = counts.getOrPut(node.exam to node.groupId) { HashMap() }
                bucket[keyword] = (bucket[keyword] ?: 0) + 1
            }
        }
        counts.mapValues { it.value.toMap() }
    }
''' + '''    fun classify(
        exam: QBankExamTrack,
        text: String,
        limit: Int = 1,
        requireSubtopicEvidence: Boolean = false,
        groupId: String? = null
    ): List<ExamQBankMatch> {
        val hay = ExamQBankDistributionRepository.normalize(text)
        if (hay.length < 2) return emptyList()
        val ranked = topics.asSequence()
            .filter { it.exam == exam && (groupId == null || it.groupId == groupId) }
            .mapNotNull { node ->
                val topicHit = phrase(hay, ExamQBankDistributionRepository.normalize(node.topic))
                val subtopicHit = phrase(hay, ExamQBankDistributionRepository.normalize(node.subtopic))
                val keywordHits = node.keywords.map(ExamQBankDistributionRepository::normalize)
                    .filter { it.length >= 2 }.distinct().filter { phrase(hay, it) }
                val frequency = keywordNodeFrequencyByGroup[exam to node.groupId].orEmpty()
                val distinctiveKeywordHits = keywordHits.filter { keyword ->
                    val raw = node.keywords.firstOrNull { ExamQBankDistributionRepository.normalize(it) == keyword }.orEmpty()
                    val letters = raw.filter(Char::isLetter)
                    val shortClinicalAcronym = letters.length in 2..4 && letters.all(Char::isUpperCase)
                    (keyword.length >= 3 || shortClinicalAcronym) && frequency[keyword] == 1
                }
                val enoughKeywordEvidence = distinctiveKeywordHits.isNotEmpty() || keywordHits.size >= 2
                // A single keyword is accepted only when it uniquely identifies one child node
                // inside the selected specialty. Broad terms cannot fan out across subtopics.
                if (requireSubtopicEvidence && !subtopicHit && !enoughKeywordEvidence) return@mapNotNull null
                if (!topicHit && !subtopicHit && !enoughKeywordEvidence) return@mapNotNull null
                val genericKeywordHits = keywordHits.filterNot { it in distinctiveKeywordHits }
                val score = (if (subtopicHit) 140 else 0) +
                    (if (topicHit) 90 else 0) +
                    distinctiveKeywordHits.sumOf { 72 + it.split(' ').size.coerceAtMost(4) * 5 } +
                    genericKeywordHits.sumOf { 18 + it.split(' ').size.coerceAtMost(4) * 4 }
                ExamQBankMatch(node, score)
            }
            .sortedWith(compareByDescending<ExamQBankMatch> { it.score }.thenBy { it.topic.path })
            .distinctBy { Triple(it.topic.groupId, it.topic.topic, it.topic.subtopic) }
            .toList()
        val best = ranked.firstOrNull() ?: return emptyList()
        val competingGroup = ranked.firstOrNull { it.topic.groupId != best.topic.groupId }
        if (groupId == null && competingGroup != null && best.score - competingGroup.score < 24) return emptyList()
        return ranked.take(limit.coerceIn(1, 10))
    }
    private fun rankedGroups(exam: QBankExamTrack, hay: String): List<Pair<ExamQBankGroup, Int>> = emptyList()
''' 
        (base / "ExamQBankClassificationEngine.kt").write_text(engine_fixture, encoding="utf-8")
        module.patch(root)
        repo = (base / "MedicalTaxonomyRepository.kt").read_text(encoding="utf-8")
        assert "private val matcher: MedicalTaxonomyMatcher" in repo
        assert "matcher.search(query, limit)" in repo
        assert "matcher.classify(text, limit)" in repo
        matcher = (base / "MedicalTaxonomyMatcher.kt").read_text(encoding="utf-8")
        assert "classificationPostings" in matcher
        assert "searchPostings" in matcher
        assert "queryTokens.forEach" in matcher
        assert "phraseSet(hay)" in matcher
        engine = (base / "ExamQBankClassificationEngine.kt").read_text(encoding="utf-8")
        assert "topicMatcherIndex" in engine
        assert "phraseSet(hay, index.maxPhraseWords)" in engine
        assert "evidence.distinctiveKeywords" in engine
        test = root / "app/src/test/java/com/localqbank/library/MedicalTaxonomyMatcherParityTest.kt"
        assert test.is_file()
        before = {p: p.read_bytes() for p in base.parent.parent.rglob("*") if p.is_file()}
        module.patch(root)
        after = {p: p.read_bytes() for p in base.parent.parent.rglob("*") if p.is_file()}
        assert before == after, "Phase 781 is not idempotent"
    print("PASS: Phase 781 patch anchors, parity test generation and idempotence.")

if __name__ == "__main__":
    main()
