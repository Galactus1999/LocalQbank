package com.localqbank.library

import android.content.Context
import java.io.BufferedReader
import java.io.InputStream
import java.io.InputStreamReader
import java.util.Locale

internal data class MbbsSubjectEvidence(val subject: String, val score: Int, val matchedTerms: List<String>)

/** Offline exact-phrase vocabulary used by the actual NEET-PG/INI-CET subject index builder. */
internal class MbbsSubjectVocabulary private constructor(
    private val postings: Map<String, List<Entry>>,
    private val maxPhraseWords: Int
) {
    private data class Entry(val subject: String, val phrase: String, val weight: Int)

    fun classify(text: String): List<MbbsSubjectEvidence> {
        val normalized = normalize(text)
        if (normalized.length < 2) return emptyList()
        val words = normalized.split(' ').filter(String::isNotBlank)
        val phrases = HashSet<String>(words.size * 5)
        for (start in words.indices) {
            val phrase = StringBuilder()
            for (end in start until minOf(words.size, start + maxPhraseWords)) {
                if (phrase.isNotEmpty()) phrase.append(' ')
                phrase.append(words[end])
                phrases.add(phrase.toString())
            }
        }
        val hits = HashMap<String, MutableList<Entry>>()
        phrases.forEach { phrase -> postings[phrase].orEmpty().forEach { entry ->
            hits.getOrPut(entry.subject) { mutableListOf() }.add(entry)
        } }
        return hits.map { (subject, entries) ->
            val unique = entries.distinctBy { it.phrase }.sortedByDescending { it.weight }.take(MAX_EVIDENCE_TERMS)
            MbbsSubjectEvidence(subject, unique.sumOf { it.weight }, unique.map { it.phrase })
        }.filter { it.score >= MIN_SUBJECT_SCORE }
            .sortedWith(compareByDescending<MbbsSubjectEvidence> { it.score }.thenBy { it.subject })
    }

    companion object {
        private const val MIN_SUBJECT_SCORE = 55
        private const val MAX_EVIDENCE_TERMS = 5
        private val NON_ALPHANUMERIC = Regex("[^a-z0-9]+")
        private val WHITESPACE = Regex("\\s+")
        private val SUBJECT_IDS = setOf(
            "anatomy", "physiology", "biochemistry", "pathology", "pharmacology",
            "microbiology", "forensic_medicine", "community_medicine", "medicine",
            "paediatrics", "dermatology", "psychiatry", "surgery", "orthopaedics",
            "ent", "ophthalmology", "obgyn", "anaesthesia", "radiodiagnosis"
        )
        private val SUBJECT_LABEL_ALIASES = mapOf(
            "anatomy" to setOf("anatomy"),
            "physiology" to setOf("physiology"),
            "biochemistry" to setOf("biochemistry"),
            "pathology" to setOf("pathology"),
            "pharmacology" to setOf("pharmacology"),
            "microbiology" to setOf("microbiology"),
            "forensic_medicine" to setOf("forensic medicine", "forensic medicine and toxicology", "forensic medicine and toxicology"),
            "community_medicine" to setOf("community medicine", "social and preventive medicine"),
            "medicine" to setOf("general medicine", "internal medicine", "medicine"),
            "paediatrics" to setOf("paediatrics", "pediatrics"),
            "dermatology" to setOf("dermatology", "dermatology venereology and leprosy"),
            "psychiatry" to setOf("psychiatry"),
            "surgery" to setOf("general surgery", "surgery"),
            "orthopaedics" to setOf("orthopaedics", "orthopedics"),
            "ent" to setOf("otorhinolaryngology", "otolaryngology", "ent"),
            "ophthalmology" to setOf("ophthalmology"),
            "obgyn" to setOf("obstetrics and gynaecology", "obstetrics and gynecology", "obstetrics gynaecology", "obgyn"),
            "anaesthesia" to setOf("anaesthesiology", "anesthesiology", "anaesthesia", "anesthesia"),
            "radiodiagnosis" to setOf("radiodiagnosis", "radiology")
        )

        /** Resolve vocabulary IDs to the exact subject labels already used by the curriculum. */
        fun resolveSubjectLabel(subjectId: String, canonicalSubjects: List<String>): String? {
            val aliases = SUBJECT_LABEL_ALIASES[subjectId] ?: return null
            val matches = canonicalSubjects.filter { normalize(it) in aliases }
            return matches.singleOrNull()
        }

        @Volatile private var cachedVocabulary: MbbsSubjectVocabulary? = null

        /** The immutable 732-term index is parsed once per process, not once per screen rebuild. */
        fun load(context: Context): MbbsSubjectVocabulary {
            cachedVocabulary?.let { return it }
            return synchronized(this) {
                cachedVocabulary ?: context.applicationContext.assets
                    .open("mbbs_subject_vocabulary.tsv").use(::parse)
                    .also { cachedVocabulary = it }
            }
        }

        internal fun parse(input: InputStream): MbbsSubjectVocabulary =
            BufferedReader(InputStreamReader(input, Charsets.UTF_8)).use { reader ->
                require(reader.readLine()?.split('\t') == listOf("subject", "term", "weight")) {
                    "Invalid MBBS subject vocabulary header"
                }
                val postings = LinkedHashMap<String, MutableList<Entry>>()
                val seen = HashSet<Pair<String, String>>()
                var maxWords = 1
                var count = 0
                reader.lineSequence().forEachIndexed { index, line ->
                    if (line.isBlank()) return@forEachIndexed
                    val fields = line.split('\t')
                    require(fields.size == 3) { "Malformed MBBS vocabulary row ${index + 2}" }
                    val subject = fields[0].trim()
                    val phrase = normalize(fields[1])
                    val weight = fields[2].toIntOrNull() ?: error("Invalid vocabulary weight at row ${index + 2}")
                    require(subject in SUBJECT_IDS) { "Unknown MBBS subject '$subject' at row ${index + 2}" }
                    require(phrase.length >= 2 && weight in 1..120) { "Invalid MBBS vocabulary term at row ${index + 2}" }
                    require(seen.add(subject to phrase)) { "Duplicate MBBS vocabulary term '$phrase' for '$subject'" }
                    maxWords = maxOf(maxWords, phrase.count { it == ' ' } + 1)
                    postings.getOrPut(phrase) { mutableListOf() }.add(Entry(subject, phrase, weight))
                    count++
                }
                require(count >= 300) { "MBBS vocabulary unexpectedly incomplete: $count terms" }
                require(SUBJECT_IDS.all { subject -> postings.values.flatten().any { it.subject == subject } }) {
                    "MBBS vocabulary must cover all 19 subjects"
                }
                MbbsSubjectVocabulary(postings.mapValues { it.value.toList() }, maxWords)
            }

        internal fun normalize(value: String): String = value.lowercase(Locale.ROOT)
            .replace("&", " and ").replace(NON_ALPHANUMERIC, " ")
            .trim().replace(WHITESPACE, " ")
    }
}
