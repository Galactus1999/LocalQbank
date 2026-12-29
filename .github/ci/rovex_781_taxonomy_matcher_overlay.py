#!/usr/bin/env python3
"""Phase 781: precompile the MBBS taxonomy matcher to remove per-test regex/normalization churn."""
from pathlib import Path
import sys

BASE = Path("app/src/main/java/com/localqbank/library")

MATCHER = r'''package com.localqbank.library

/**
 * Immutable, precompiled matcher for the canonical medical curriculum.
 *
 * Classification uses an exact phrase posting index. It preserves the legacy score and tie
 * ordering while avoiding per-test normalization of every taxonomy node and Regex allocation.
 * Search ranking retains the legacy coverage/prefix rules but precomputes each node's terms.
 */
internal class MedicalTaxonomyMatcher(nodes: List<MedicalTaxonomyNode>) {
    private data class ClassificationTerm(val phrase: String, val score: Int)
    private data class ClassificationEntry(val node: MedicalTaxonomyNode, val terms: List<ClassificationTerm>)
    private data class SearchTerm(val phrase: String, val weight: Int, val tokens: List<String>)
    private data class SearchEntry(val node: MedicalTaxonomyNode, val terms: List<SearchTerm>)

    private val classificationEntries: List<ClassificationEntry>
    private val classificationPostings: Map<String, List<ClassificationEntry>>
    private val searchEntries: List<SearchEntry>
    private val maxPhraseWords: Int

    init {
        classificationEntries = nodes.map { node ->
            val subject = MedicalTaxonomyRepository.normalize(node.subject)
            val topic = MedicalTaxonomyRepository.normalize(node.topic)
            val subtopic = MedicalTaxonomyRepository.normalize(node.subtopic)
            val deep = node.deepTopics.map(MedicalTaxonomyRepository::normalize).toSet()
            val terms = LinkedHashMap<String, Int>()
            (listOf(node.subject, node.topic, node.subtopic) + node.deepTopics + node.aliases)
                .map(MedicalTaxonomyRepository::normalize)
                .filter { it.length >= 2 }
                .forEach { phrase ->
                    val base = when {
                        subject == phrase -> 80
                        subtopic == phrase -> 70
                        topic == phrase -> 45
                        phrase in deep -> 55
                        else -> 35
                    }
                    terms.putIfAbsent(phrase, base + phrase.split(' ').size.coerceAtMost(4) * 3)
                }
            ClassificationEntry(node, terms.map { ClassificationTerm(it.key, it.value) })
        }
        maxPhraseWords = classificationEntries.asSequence()
            .flatMap { it.terms.asSequence() }
            .map { it.phrase.count { c -> c == ' ' } + 1 }
            .maxOrNull() ?: 1
        val postings = LinkedHashMap<String, MutableList<ClassificationEntry>>()
        classificationEntries.forEach { entry ->
            entry.terms.forEach { term ->
                postings.getOrPut(term.phrase) { mutableListOf() }.add(entry)
            }
        }
        classificationPostings = postings.mapValues { it.value.toList() }

        searchEntries = nodes.map { node ->
            val fields = listOf(node.subject to 18, node.topic to 38, node.subtopic to 52) +
                node.deepTopics.map { it to 42 } + node.aliases.map { it to 34 }
            val terms = LinkedHashMap<String, Int>()
            fields.forEach { (raw, weight) ->
                val phrase = MedicalTaxonomyRepository.normalize(raw)
                if (phrase.isNotBlank()) terms.putIfAbsent(phrase, weight)
            }
            SearchEntry(node, terms.map { (phrase, weight) ->
                SearchTerm(phrase, weight, phrase.split(' ').filter(String::isNotBlank))
            })
        }
    }

    fun classify(text: String, limit: Int = 5): List<MedicalTaxonomyMatch> {
        val hay = MedicalTaxonomyRepository.normalize(text)
        if (hay.length < 2) return emptyList()
        val phrases = phraseSet(hay)
        val candidates = LinkedHashSet<ClassificationEntry>()
        phrases.forEach { phrase -> classificationPostings[phrase]?.let(candidates::addAll) }
        // Filter the original catalogue order after posting lookup so score/path ties remain
        // byte-for-byte deterministic with the legacy stable sort.
        return classificationEntries.asSequence().filter { it in candidates }.mapNotNull { entry ->
            val matched = entry.terms.filter { it.phrase in phrases }
            if (matched.isEmpty()) return@mapNotNull null
            MedicalTaxonomyMatch(entry.node, matched.sumOf { it.score }, matched.take(6).map { it.phrase })
        }.sortedWith(compareByDescending<MedicalTaxonomyMatch> { it.score }.thenBy { it.node.path })
            .take(limit.coerceIn(1, 20))
    }

    fun search(query: String, limit: Int = 12): List<MedicalTaxonomyMatch> {
        val normalizedQuery = MedicalTaxonomyRepository.normalize(query)
        val queryTokens = normalizedQuery.split(' ')
            .filter { it.length >= 2 && it !in STOP_WORDS }.distinct()
        if (queryTokens.isEmpty()) return emptyList()
        return searchEntries.mapNotNull { entry ->
            val terms = entry.terms
            val phraseHits = terms.filter { containsPhrase(normalizedQuery, it.phrase) }
            val covered = queryTokens.filter { token ->
                terms.any { term -> term.tokens.any { it == token || (token.length >= 4 && it.startsWith(token)) } }
            }
            val coverage = covered.size.toFloat() / queryTokens.size
            val exactPhrase = terms.any { it.phrase == normalizedQuery || containsPhrase(normalizedQuery, it.phrase) }
            val minimumCoverage = if (queryTokens.size == 1) 1f else 0.8f
            if (coverage < minimumCoverage || (queryTokens.size > 1 && covered.size < 2)) return@mapNotNull null
            val weightedHits = terms.filter { term ->
                queryTokens.any { token -> term.tokens.any { it == token || (token.length >= 4 && it.startsWith(token)) } }
            }
            val score = (if (exactPhrase) 120 else 0) + (coverage * 70).toInt() +
                (weightedHits.maxOfOrNull { it.weight } ?: 0) +
                phraseHits.sumOf { it.weight }.coerceAtMost(90)
            MedicalTaxonomyMatch(entry.node, score, (phraseHits.map { it.phrase } + covered).distinct().take(8))
        }.sortedWith(compareByDescending<MedicalTaxonomyMatch> { it.score }.thenBy { it.node.path })
            .distinctBy { it.node.conceptId }.take(limit.coerceIn(1, 40))
    }

    private fun phraseSet(hay: String): Set<String> {
        val words = hay.split(' ').filter(String::isNotBlank)
        if (words.isEmpty()) return emptySet()
        val result = HashSet<String>(words.size * 4)
        for (start in words.indices) {
            val endLimit = minOf(words.size, start + maxPhraseWords)
            val phrase = StringBuilder()
            for (end in start until endLimit) {
                if (phrase.isNotEmpty()) phrase.append(' ')
                phrase.append(words[end])
                result.add(phrase.toString())
            }
        }
        return result
    }

    private fun containsPhrase(hay: String, phrase: String): Boolean =
        phrase.isNotBlank() && (hay == phrase || (" $hay ").contains(" $phrase "))

    private companion object {
        val STOP_WORDS = setOf("and", "the", "for", "with", "from", "into", "of", "in", "on", "to", "a", "an")
    }
}
'''

def once(path: Path, old: str, new: str, label: str) -> None:
    source = path.read_text(encoding="utf-8")
    if new in source:
        return
    count = source.count(old)
    if count != 1:
        raise SystemExit(f"{label}: expected exactly one anchor, found {count}")
    path.write_text(source.replace(old, new, 1), encoding="utf-8")

def patch(root: Path) -> None:
    repo = root / BASE / "MedicalTaxonomyRepository.kt"
    source = repo.read_text(encoding="utf-8")
    matcher_file = root / BASE / "MedicalTaxonomyMatcher.kt"
    if matcher_file.exists():
        if matcher_file.read_text(encoding="utf-8") != MATCHER:
            raise SystemExit("Phase 781: MedicalTaxonomyMatcher.kt exists with unexpected content")
    else:
        matcher_file.write_text(MATCHER, encoding="utf-8")

    once(repo,
        "    private val nodes: List<MedicalTaxonomyNode> = load(context.applicationContext)\n",
        "    private val nodes: List<MedicalTaxonomyNode> = load(context.applicationContext)\n    private val matcher: MedicalTaxonomyMatcher by lazy(LazyThreadSafetyMode.PUBLICATION) { MedicalTaxonomyMatcher(nodes) }\n",
        "precompiled matcher owner")
    once(repo,
        "    fun search(query: String, limit: Int = 12): List<MedicalTaxonomyMatch> = rankNodes(nodes, query, limit)\n",
        "    fun search(query: String, limit: Int = 12): List<MedicalTaxonomyMatch> = matcher.search(query, limit)\n",
        "route taxonomy search through precompiled matcher")

    old_classify = '''    fun classify(text: String, limit: Int = 5): List<MedicalTaxonomyMatch> {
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
    }'''
    new_classify = '''    fun classify(text: String, limit: Int = 5): List<MedicalTaxonomyMatch> =
        matcher.classify(text, limit)'''
    once(repo, old_classify, new_classify, "replace repeated taxonomy classification")

    # The dashboard cache is invalidated after committed answers, but this Activity must
    # also reload its displayed aggregate when the child QuizActivity returns.
    activity = root / BASE / "ExamQBankDistributionActivity.kt"
    once(activity,
        "    private var refreshAfterLibrary = false\n",
        """    @Volatile private var refreshAfterLibrary = false
    private val distributionInvalidationListener: () -> Unit = { refreshAfterLibrary = true }
""",
        "thread-safe dashboard invalidation flag")
    once(activity,
        "    override fun onCreate(savedInstanceState: Bundle?) {\n        super.onCreate(savedInstanceState)\n",
        """    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        AppState.registerForReasons(
            setOf("progress_changed", "import_completed", "qbank_delete_requested", "qbank_deleted",
                "qbank_metadata_changed", "qbank_content_changed", "qbank_legacy_tombstones_recovered", "backup_restored"),
            distributionInvalidationListener
        )
""",
        "subscribe to dashboard data invalidation")
    once(activity,
        "    override fun onDestroy() {\n        loadGeneration++\n",
        "    override fun onDestroy() {\n        AppState.unregisterForReasons(distributionInvalidationListener)\n        loadGeneration++\n",
        "release dashboard invalidation listener")

    test = root / "app/src/test/java/com/localqbank/library/MedicalTaxonomyMatcherParityTest.kt"
    test_content = r'''package com.localqbank.library

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class MedicalTaxonomyMatcherParityTest {
    private val nodes = listOf(
        MedicalTaxonomyNode("Medicine", "Cardiology", "Acute coronary syndrome",
            listOf("ST elevation myocardial infarction", "non ST elevation myocardial infarction"),
            listOf("ACS", "coronary syndrome"), "med:cardio:acs"),
        MedicalTaxonomyNode("Medicine", "Cardiology", "Heart failure",
            listOf("HFrEF", "HFpEF", "cardiogenic pulmonary edema"),
            listOf("congestive heart failure", "CHF"), "med:cardio:hf"),
        MedicalTaxonomyNode("Surgery", "Neurosurgery", "Intracranial haemorrhage",
            listOf("epidural hematoma", "subdural hematoma"),
            listOf("intracranial bleeding", "ICH"), "surg:neuro:ich"),
        MedicalTaxonomyNode("Pathology", "Hematology", "Acute myeloid leukemia",
            listOf("AML", "acute myelogenous leukemia"),
            listOf("myeloid leukaemia"), "path:heme:aml")
    )
    private val matcher = MedicalTaxonomyMatcher(nodes)

    private fun referenceClassify(text: String, limit: Int): List<MedicalTaxonomyMatch> {
        val hay = MedicalTaxonomyRepository.normalize(text)
        if (hay.length < 2) return emptyList()
        return nodes.asSequence().mapNotNull { node ->
            val terms = (listOf(node.subject, node.topic, node.subtopic) + node.deepTopics + node.aliases)
                .map(MedicalTaxonomyRepository::normalize).filter { it.length >= 2 }.distinct()
            val matched = terms.filter { term -> hay == term || (" $hay ").contains(" $term ") }
            if (matched.isEmpty()) return@mapNotNull null
            val score = matched.sumOf { term ->
                when {
                    MedicalTaxonomyRepository.normalize(node.subject) == term -> 80
                    MedicalTaxonomyRepository.normalize(node.subtopic) == term -> 70
                    MedicalTaxonomyRepository.normalize(node.topic) == term -> 45
                    node.deepTopics.any { MedicalTaxonomyRepository.normalize(it) == term } -> 55
                    else -> 35
                } + term.split(' ').size.coerceAtMost(4) * 3
            }
            MedicalTaxonomyMatch(node, score, matched.take(6))
        }.sortedWith(compareByDescending<MedicalTaxonomyMatch> { it.score }.thenBy { it.node.path })
            .take(limit.coerceIn(1, 20)).toList()
    }

    @Test fun exactClassificationMatchesLegacyScoringAndOrdering() {
        val queries = listOf(
            "cardiology", "Medicine Cardiology acute coronary syndrome",
            "ST elevation myocardial infarction", "ACS", "coronary syndrome",
            "heart failure HFrEF", "CHF", "epidural hematoma", "intracranial bleeding",
            "acute myelogenous leukemia", "unrelated text", "precardiology", "cardiologyx"
        )
        queries.forEach { query ->
            (1..20).forEach { limit ->
                assertEquals("query=$query limit=$limit", referenceClassify(query, limit), matcher.classify(query, limit))
            }
        }
    }

    @Test fun searchMatchesLegacyCoveragePrefixAndRanking() {
        val queries = listOf("cardiology", "cardio", "acute coronary syndrome", "myeloid leukemia",
            "intracranial hemorrhage", "hematology acute", "unrelated", "CHF")
        queries.forEach { query ->
            (1..40).forEach { limit ->
                assertEquals("query=$query limit=$limit",
                    MedicalTaxonomyRepository.rankNodes(nodes, query, limit),
                    matcher.search(query, limit))
            }
        }
    }

    @Test fun phraseIndexRejectsSubstringFalsePositivesAndPreservesAliases() {
        assertTrue(matcher.classify("precardiology").isEmpty())
        assertTrue(matcher.classify("cardiologyx").isEmpty())
        assertEquals("med:cardio:acs", matcher.classify("ACS").single().node.conceptId)
    }
}
'''
    test.parent.mkdir(parents=True, exist_ok=True)
    if test.exists():
        if test.read_text(encoding="utf-8") != test_content:
            raise SystemExit("Phase 781: parity test exists with unexpected content")
    else:
        test.write_text(test_content, encoding="utf-8")

    invalidation_test = root / "app/src/test/java/com/localqbank/library/ExamQBankDistributionInvalidationTest.kt"
    invalidation_content = """package com.localqbank.library
import java.io.File
import org.junit.Assert.assertTrue
import org.junit.Test
class ExamQBankDistributionInvalidationTest {
    @Test fun explorerRefreshesProgressAggregatesWhenReturningFromQuiz() {
        val source = File("src/main/java/com/localqbank/library/ExamQBankDistributionActivity.kt").readText()
        assertTrue(source.contains("@Volatile private var refreshAfterLibrary = false"))
        assertTrue(source.contains("AppState.registerForReasons("))
        assertTrue(source.contains("\\\"progress_changed\\\""))
        assertTrue(source.contains("else if (refreshAfterLibrary)"))
        assertTrue(source.contains("AppState.unregisterForReasons(distributionInvalidationListener)"))
    }
}
"""
    if invalidation_test.exists():
        if invalidation_test.read_text(encoding="utf-8") != invalidation_content:
            raise SystemExit("Phase 781: invalidation test exists with unexpected content")
    else:
        invalidation_test.write_text(invalidation_content, encoding="utf-8")
    print("PASS: Phase 781 precompiled taxonomy matcher and dashboard invalidation repair applied.")

if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: rovex_781_taxonomy_matcher_overlay.py PROJECT_DIR")
    patch(Path(sys.argv[1]).resolve())
