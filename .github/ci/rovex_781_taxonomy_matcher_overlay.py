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
    private val searchPostings: Map<String, List<SearchEntry>>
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
        // Query-token and prefix postings restrict search to nodes that can cover at least
        // one query token. Filtering original catalogue order preserves deterministic ties.
        val searchIndex = LinkedHashMap<String, MutableList<SearchEntry>>()
        searchEntries.forEach { entry ->
            entry.terms.flatMap { it.tokens }.distinct().forEach { token ->
                searchIndex.getOrPut(token) { mutableListOf() }.add(entry)
                if (token.length >= 4) {
                    for (length in 4..token.length) {
                        val prefix = token.substring(0, length)
                        if (prefix != token) searchIndex.getOrPut(prefix) { mutableListOf() }.add(entry)
                    }
                }
            }
        }
        searchPostings = searchIndex.mapValues { it.value.distinct() }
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
            .take(limit.coerceIn(1, 20)).toList()
    }

    fun search(query: String, limit: Int = 12): List<MedicalTaxonomyMatch> {
        val normalizedQuery = MedicalTaxonomyRepository.normalize(query)
        val queryTokens = normalizedQuery.split(' ')
            .filter { it.length >= 2 && it !in STOP_WORDS }.distinct()
        if (queryTokens.isEmpty()) return emptyList()
        val candidates = LinkedHashSet<SearchEntry>()
        queryTokens.forEach { token -> searchPostings[token]?.let(candidates::addAll) }
        return searchEntries.asSequence().filter { it in candidates }.mapNotNull { entry ->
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
            .distinctBy { it.node.conceptId }.take(limit.coerceIn(1, 40)).toList()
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

def replace_between(path: Path, start: str, end: str, new: str, label: str, required: tuple[str, ...]) -> None:
    source = path.read_text(encoding="utf-8")
    if new in source:
        return
    if source.count(start) != 1 or source.count(end) != 1:
        raise SystemExit(f"{label}: bounded method anchors changed; refusing a broad patch")
    begin = source.index(start)
    finish = source.index(end, begin + len(start))
    if finish <= begin:
        raise SystemExit(f"{label}: invalid method boundaries")
    old_region = source[begin:finish]
    missing = [marker for marker in required if marker not in old_region]
    if missing:
        raise SystemExit(f"{label}: source semantics changed; missing reviewed guards: {missing}")
    path.write_text(source[:begin] + new + source[finish:], encoding="utf-8")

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

    # Apply the same precompiled phrase-posting strategy to the larger 888-node SS catalogue.
    engine = root / BASE / "ExamQBankClassificationEngine.kt"
    once(engine,
        """    private val keywordNodeFrequencyByGroup: Map<Pair<QBankExamTrack, String>, Map<String, Int>> by lazy(LazyThreadSafetyMode.PUBLICATION) {
        val counts = HashMap<Pair<QBankExamTrack, String>, MutableMap<String, Int>>()
        topics.forEach { node ->
            node.keywords.map(ExamQBankDistributionRepository::normalize).filter { it.length >= 2 }.distinct().forEach { keyword ->
                val bucket = counts.getOrPut(node.exam to node.groupId) { HashMap() }
                bucket[keyword] = (bucket[keyword] ?: 0) + 1
            }
        }
        counts.mapValues { it.value.toMap() }
    }
""",
        """    private val keywordNodeFrequencyByGroup: Map<Pair<QBankExamTrack, String>, Map<String, Int>> by lazy(LazyThreadSafetyMode.PUBLICATION) {
        val counts = HashMap<Pair<QBankExamTrack, String>, MutableMap<String, Int>>()
        topics.forEach { node ->
            node.keywords.map(ExamQBankDistributionRepository::normalize).filter { it.length >= 2 }.distinct().forEach { keyword ->
                val bucket = counts.getOrPut(node.exam to node.groupId) { HashMap() }
                bucket[keyword] = (bucket[keyword] ?: 0) + 1
            }
        }
        counts.mapValues { it.value.toMap() }
    }

    private data class TopicEvidence(
        val node: ExamQBankTopic,
        val topic: String,
        val subtopic: String,
        val keywords: List<String>,
        val distinctiveKeywords: Set<String>
    )
    private data class TopicMatcherIndex(
        val entries: List<TopicEvidence>,
        val postings: Map<String, List<TopicEvidence>>,
        val maxPhraseWords: Int
    )
    private val topicMatcherIndex: TopicMatcherIndex by lazy(LazyThreadSafetyMode.PUBLICATION) {
        val entries = topics.map { node ->
            val keywords = node.keywords.map(ExamQBankDistributionRepository::normalize)
                .filter { it.length >= 2 }.distinct()
            val frequency = keywordNodeFrequencyByGroup[node.exam to node.groupId].orEmpty()
            val distinctive = keywords.filter { keyword ->
                val raw = node.keywords.firstOrNull { ExamQBankDistributionRepository.normalize(it) == keyword }.orEmpty()
                val letters = raw.filter(Char::isLetter)
                val shortClinicalAcronym = letters.length in 2..4 && letters.all(Char::isUpperCase)
                (keyword.length >= 3 || shortClinicalAcronym) && frequency[keyword] == 1
            }.toSet()
            TopicEvidence(node, ExamQBankDistributionRepository.normalize(node.topic),
                ExamQBankDistributionRepository.normalize(node.subtopic), keywords, distinctive)
        }
        val postings = LinkedHashMap<String, MutableList<TopicEvidence>>()
        entries.forEach { entry ->
            (listOf(entry.topic, entry.subtopic) + entry.keywords).filter { it.isNotBlank() }.distinct().forEach { phrase ->
                postings.getOrPut(phrase) { mutableListOf() }.add(entry)
            }
        }
        val maxWords = entries.asSequence().flatMap { (listOf(it.topic, it.subtopic) + it.keywords).asSequence() }
            .filter { it.isNotBlank() }.map { it.count { c -> c == ' ' } + 1 }.maxOrNull() ?: 1
        TopicMatcherIndex(entries, postings.mapValues { it.value.toList() }, maxWords)
    }
""",
        "precompile SS topic, subtopic and keyword evidence")
    old_engine_classify = '''    fun classify(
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
    }'''
    new_engine_classify = '''    fun classify(
        exam: QBankExamTrack,
        text: String,
        limit: Int = 1,
        requireSubtopicEvidence: Boolean = false,
        groupId: String? = null
    ): List<ExamQBankMatch> {
        val hay = ExamQBankDistributionRepository.normalize(text)
        if (hay.length < 2) return emptyList()
        val index = topicMatcherIndex
        val phrases = phraseSet(hay, index.maxPhraseWords)
        val candidates = LinkedHashSet<TopicEvidence>()
        phrases.forEach { phrase -> index.postings[phrase]?.let(candidates::addAll) }
        val ranked = index.entries.asSequence()
            // Keep catalogue order before the stable score/path sort; equal paths retain their
            // original deterministic order exactly as in the previous full scan.
            .filter { it in candidates && it.node.exam == exam && (groupId == null || it.node.groupId == groupId) }
            .mapNotNull { evidence ->
                val node = evidence.node
                val topicHit = evidence.topic in phrases
                val subtopicHit = evidence.subtopic in phrases
                val keywordHits = evidence.keywords.filter { it in phrases }
                val distinctiveKeywordHits = keywordHits.filter { it in evidence.distinctiveKeywords }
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

    private fun phraseSet(hay: String, maxWords: Int): Set<String> {
        val words = hay.split(' ').filter(String::isNotBlank)
        val result = HashSet<String>(words.size * 4)
        for (start in words.indices) {
            val phrase = StringBuilder()
            for (end in start until minOf(words.size, start + maxWords)) {
                if (phrase.isNotEmpty()) phrase.append(' ')
                phrase.append(words[end])
                result.add(phrase.toString())
            }
        }
        return result
    }'''
    replace_between(
        engine,
        "    fun classify(\n        exam: QBankExamTrack,",
        "\n    private fun rankedGroups(",
        new_engine_classify,
        "replace repeated SS topic classification",
        ("keywordNodeFrequencyByGroup", "distinctiveKeywordHits", "groupId: String? = null", "competingGroup")
    )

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
