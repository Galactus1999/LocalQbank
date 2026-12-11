package com.localqbank.library

import android.content.Context
import java.util.Locale

enum class QBankExamTrack(val label: String) {
    NEET_PG("NEET-PG"),
    INI_CET("INI-CET"),
    NEET_SS("NEET-SS"),
    INI_SS("INI-SS")
}

object QBankExamTrackStore {
    private const val PREFS = "qbank_exam_distribution"
    private const val KEY = "active_track"

    fun selected(context: Context): QBankExamTrack? = runCatching {
        val raw = context.applicationContext.getSharedPreferences(PREFS, Context.MODE_PRIVATE).getString(KEY, null)
        raw?.let(QBankExamTrack::valueOf)
    }.getOrNull()

    fun select(context: Context, track: QBankExamTrack) {
        context.applicationContext.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
            .edit().putString(KEY, track.name).apply()
        // Keep Ben's exam framing aligned with the QBank lane the user explicitly selected.
        val profile = when (track) {
            QBankExamTrack.NEET_PG -> BenExamProfile.NEET_PG
            QBankExamTrack.INI_CET -> BenExamProfile.INI_CET
            QBankExamTrack.NEET_SS -> BenExamProfile.NEET_SS
            QBankExamTrack.INI_SS -> BenExamProfile.INI_SS
        }
        setBenExamProfile(context, profile)
    }

    /**
     * Called by the existing Settings exam-profile setter. Each supported exam profile maps
     * to its own QBank lane; INI-CET and NEET-PG reuse the existing MBBS taxonomy, while the
     * two super-specialty tracks use their independent specialty/course catalogs.
     */
    fun syncFromBenProfile(context: Context, profile: BenExamProfile) {
        val track = when (profile) {
            BenExamProfile.NEET_PG -> QBankExamTrack.NEET_PG
            BenExamProfile.INI_CET -> QBankExamTrack.INI_CET
            BenExamProfile.NEET_SS -> QBankExamTrack.NEET_SS
            BenExamProfile.INI_SS -> QBankExamTrack.INI_SS
            else -> null
        } ?: return
        context.applicationContext.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
            .edit().putString(KEY, track.name).apply()
    }

    fun clear(context: Context) {
        context.applicationContext.getSharedPreferences(PREFS, Context.MODE_PRIVATE).edit().remove(KEY).apply()
    }
}

data class ExamQBankTopic(
    val exam: QBankExamTrack,
    val groupId: String,
    val groupName: String,
    val feederSpecialty: String,
    val superSpecialtyCourses: List<String>,
    val topic: String,
    val subtopic: String,
    val keywords: List<String>
) {
    val path: String get() = listOf(groupName, topic, subtopic).joinToString(" › ")
}

data class ExamQBankMatch(val topic: ExamQBankTopic, val score: Int)
data class ExamQBankGroupMatch(val group: ExamQBankGroup, val score: Int, val margin: Int)

private data class ExamQBankGroupMeta(
    val exam: QBankExamTrack,
    val groupId: String,
    val groupName: String,
    val feederSpecialty: String,
    val courses: List<String>
)

class ExamQBankDistributionRepository private constructor(context: Context) {
    private val groupMetadata: Map<Pair<QBankExamTrack, String>, ExamQBankGroupMeta> =
        context.applicationContext.assets.open("exam_qbank_groups.tsv").bufferedReader().useLines { lines ->
            lines.drop(1).mapNotNull { line ->
                val p = line.split('\t')
                if (p.size != 5) return@mapNotNull null
                val exam = runCatching { QBankExamTrack.valueOf(p[0].trim()) }.getOrNull()
                    ?: return@mapNotNull null
                val meta = ExamQBankGroupMeta(
                    exam = exam,
                    groupId = p[1].trim(),
                    groupName = p[2].trim(),
                    feederSpecialty = p[3].trim(),
                    courses = p[4].split(';').map(String::trim).filter { it.isNotBlank() && it != "—" && !it.equals("not applicable", ignoreCase = true) }
                )
                meta.takeIf { it.groupId.isNotBlank() && it.groupName.isNotBlank() }
                    ?.let { (exam to it.groupId) to it }
            }.toMap()
        }

    private val topics: List<ExamQBankTopic> = context.applicationContext.assets
        .open("exam_qbank_distribution.tsv").bufferedReader().useLines { lines ->
            lines.drop(1).mapNotNull { line ->
                val p = line.split('\t')
                if (p.size != 5) return@mapNotNull null
                val exam = runCatching { QBankExamTrack.valueOf(p[0].trim()) }.getOrNull()
                    ?: return@mapNotNull null
                val groupId = p[1].trim()
                val meta = groupMetadata[exam to groupId] ?: return@mapNotNull null
                ExamQBankTopic(
                    exam = exam,
                    groupId = groupId,
                    groupName = meta.groupName,
                    feederSpecialty = meta.feederSpecialty,
                    superSpecialtyCourses = meta.courses,
                    topic = p[2].trim(),
                    subtopic = p[3].trim(),
                    keywords = p[4].split('|').map(String::trim).filter(String::isNotBlank)
                ).takeIf { it.topic.isNotBlank() && it.subtopic.isNotBlank() }
            }.toList()
        }
    private fun buildGroups(exam: QBankExamTrack): List<ExamQBankGroup> =
        topics.filter { it.exam == exam }.groupBy { it.groupId }.values.map { rows ->
            val first = rows.first()
            ExamQBankGroup(
                id = first.groupId,
                name = first.groupName,
                feederSpecialty = first.feederSpecialty,
                courses = rows.flatMap { it.superSpecialtyCourses }.distinct(),
                topics = rows
            )
        }

    private val groupsByExam: Map<QBankExamTrack, List<ExamQBankGroup>> by lazy(LazyThreadSafetyMode.PUBLICATION) {
        QBankExamTrack.values().associateWith(::buildGroups)
    }

    fun groups(exam: QBankExamTrack): List<ExamQBankGroup> = groupsByExam[exam].orEmpty()

    private data class GroupEvidence(val group: ExamQBankGroup, val terms: List<Pair<String, Int>>)

    private val groupEvidenceByExam: Map<QBankExamTrack, List<GroupEvidence>> by lazy(LazyThreadSafetyMode.PUBLICATION) {
        groupsByExam.mapValues { (exam, examGroups) -> examGroups.map { group ->
            val weights = LinkedHashMap<String, Int>()
            fun add(term: String, weight: Int) {
                val normalized = normalize(term)
                if (normalized.length >= 3) weights[normalized] = maxOf(weights[normalized] ?: 0, weight)
            }
            add(group.name, if (exam == QBankExamTrack.NEET_PG || exam == QBankExamTrack.INI_CET) 34 else 18)
            add(group.feederSpecialty, 20)
            group.courses.forEach { add(it, 34) }
            group.topics.forEach { node ->
                add(node.topic, 46)
                add(node.subtopic, 62)
                node.keywords.forEach { add(it, 14) }
            }
            GroupEvidence(group, weights.entries.map { it.key to it.value }.sortedByDescending { it.second })
        } }
    }

    fun allTopics(exam: QBankExamTrack): List<ExamQBankTopic> = topics.filter { it.exam == exam }
    fun classify(exam: QBankExamTrack, text: String, limit: Int = 1, requireSubtopicEvidence: Boolean = false): List<ExamQBankMatch> {
        val hay = normalize(text)
        if (hay.length < 2) return emptyList()
        val ranked = topics.asSequence().filter { it.exam == exam }.mapNotNull { node ->
            val topicHit = containsPhrase(hay, normalize(node.topic))
            val subtopicHit = containsPhrase(hay, normalize(node.subtopic))
            val keywordHits = node.keywords.map(::normalize)
                .filter { it.length >= 2 }
                .distinct()
                .filter { containsPhrase(hay, it) }
            // Topic names can classify a broad topic card. Subtopic cards require a direct
            // subtopic phrase or at least two independent keyword hits; a broad topic label
            // alone must never populate every child subtopic.
            if (requireSubtopicEvidence && !subtopicHit && keywordHits.size < 2) return@mapNotNull null
            if (!topicHit && !subtopicHit && keywordHits.size < 2) return@mapNotNull null
            val score = (if (subtopicHit) 110 else 0) +
                (if (topicHit) 78 else 0) +
                keywordHits.sumOf { 22 + it.split(' ').size.coerceAtMost(4) * 4 }
            ExamQBankMatch(node, score)
        }.sortedWith(compareByDescending<ExamQBankMatch> { it.score }.thenBy { it.topic.path })
            .distinctBy { Triple(it.topic.groupId, it.topic.topic, it.topic.subtopic) }
            .toList()
        val best = ranked.firstOrNull() ?: return emptyList()
        val competingGroup = ranked.firstOrNull { it.topic.groupId != best.topic.groupId }
        // A mixed test with similar evidence for two paper groups is not auto-assigned.
        if (competingGroup != null && best.score - competingGroup.score < 24) return emptyList()
        return ranked.take(limit.coerceIn(1, 10))
    }

    /**
     * Explicit exam labels override semantic topic similarity. This prevents a NEET-PG or
     * INI-CET test titled "Cardiology" from leaking into a super-specialty lane, and vice versa.
     * Unmarked tests remain eligible for conservative curriculum-based classification.
     */
    fun isCompatibleTrack(exam: QBankExamTrack, text: String): Boolean {
        val hay = normalize(text)
        val hasNeetPgMarker = containsPhrase(hay, "neet pg") || containsPhrase(hay, "neetpg")
        val hasIniCetMarker = containsPhrase(hay, "ini cet") || containsPhrase(hay, "inicet")
        val hasNeetSsMarker = containsPhrase(hay, "neet ss") ||
            containsPhrase(hay, "neetss") || containsPhrase(hay, "nbems")
        val hasIniSsMarker = containsPhrase(hay, "ini ss") || containsPhrase(hay, "iniss")
        return when (exam) {
            QBankExamTrack.NEET_PG -> !hasIniCetMarker && !hasNeetSsMarker && !hasIniSsMarker
            QBankExamTrack.INI_CET -> !hasNeetPgMarker && !hasNeetSsMarker && !hasIniSsMarker
            QBankExamTrack.NEET_SS -> !hasNeetPgMarker && !hasIniCetMarker && !hasIniSsMarker
            QBankExamTrack.INI_SS -> !hasNeetPgMarker && !hasIniCetMarker && !hasNeetSsMarker
        }
    }

    /**
     * Conservative group-level classification. It scores independent evidence classes and
     * refuses close ties rather than silently placing a mixed/ambiguous test in one specialty.
     */
    private fun rankedGroups(exam: QBankExamTrack, hay: String): List<Pair<ExamQBankGroup, Int>> =
        groupEvidenceByExam[exam].orEmpty().mapNotNull { evidence ->
            val score = evidence.terms.asSequence()
                .filter { (term, _) -> containsPhrase(hay, term) }
                .take(4)
                .sumOf { it.second }
            if (score < 28) null else evidence.group to score
        }.sortedWith(compareByDescending<Pair<ExamQBankGroup, Int>> { it.second }.thenBy { it.first.name })

    /**
     * Exam markers disambiguate shared DM/MCh course names. Without a marker, if the same
     * metadata is similarly plausible in both super-specialty catalogs, leave it unclassified.
     */
    fun classifyGroup(exam: QBankExamTrack, text: String): ExamQBankGroupMatch? {
        val hay = normalize(text)
        if (hay.length < 3 || !isCompatibleTrack(exam, hay)) return null
        val hasNeetSsMarker = containsPhrase(hay, "neet ss") ||
            containsPhrase(hay, "neetss") || containsPhrase(hay, "nbems")
        val hasIniSsMarker = containsPhrase(hay, "ini ss") || containsPhrase(hay, "iniss")
        if (hasNeetSsMarker && hasIniSsMarker) return null
        if (exam == QBankExamTrack.NEET_SS && hasIniSsMarker) return null
        if (exam == QBankExamTrack.INI_SS && hasNeetSsMarker) return null

        val ranked = rankedGroups(exam, hay)
        val first = ranked.firstOrNull() ?: return null
        val secondScore = ranked.getOrNull(1)?.second ?: 0
        val explicitExamMarker = when (exam) {
            QBankExamTrack.NEET_SS -> hasNeetSsMarker
            QBankExamTrack.INI_SS -> hasIniSsMarker
            else -> true
        }
        val adjustedScore = first.second + if (explicitExamMarker) 30 else 0
        val margin = adjustedScore - secondScore
        if (secondScore > 0 && margin < 10) return null

        if (!explicitExamMarker && exam in setOf(QBankExamTrack.NEET_SS, QBankExamTrack.INI_SS)) {
            val otherExam = if (exam == QBankExamTrack.NEET_SS) QBankExamTrack.INI_SS else QBankExamTrack.NEET_SS
            val otherBest = rankedGroups(otherExam, hay).firstOrNull()?.second
            if (otherBest != null && (first.second - otherBest) in -12..12) return null
        }
        if (adjustedScore < 28) return null
        return ExamQBankGroupMatch(first.first, adjustedScore, margin)
    }

    fun hasRequiredGroups(exam: QBankExamTrack): Boolean {
        val ids = groups(exam).map { it.id }.toSet()
        return when (exam) {
            QBankExamTrack.NEET_SS -> ids.size == 15 &&
                setOf("critical_care", "medical_oncology").all(ids::contains)
            QBankExamTrack.INI_SS -> ids.size >= 50
            QBankExamTrack.NEET_PG, QBankExamTrack.INI_CET -> true
        }
    }

    companion object {
        @Volatile private var instance: ExamQBankDistributionRepository? = null
        fun get(context: Context): ExamQBankDistributionRepository =
            instance ?: synchronized(this) {
                instance ?: ExamQBankDistributionRepository(context).also { instance = it }
            }

        internal fun normalize(value: String): String = value.lowercase(Locale.ROOT)
            .replace('&', ' ')
            .replace(Regex("[^a-z0-9]+"), " ")
            .replace(Regex("\\s+"), " ")
            .trim()

        private fun containsPhrase(hay: String, term: String): Boolean =
            term.isNotBlank() && (" $hay ").contains(" $term ")
    }
}

data class ExamQBankGroup(
    val id: String,
    val name: String,
    val feederSpecialty: String,
    val courses: List<String>,
    val topics: List<ExamQBankTopic>
)
