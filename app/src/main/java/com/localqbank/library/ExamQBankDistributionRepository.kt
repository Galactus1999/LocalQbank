package com.localqbank.library

import android.content.Context
import java.util.Locale

enum class QBankExamTrack(val label: String) {
    NEET_PG("NEET-PG"),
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
            QBankExamTrack.NEET_SS -> BenExamProfile.NEET_SS
            QBankExamTrack.INI_SS -> BenExamProfile.INI_SS
        }
        setBenExamProfile(context, profile)
    }

    /**
     * Called by the existing Settings exam-profile setter. NEET-PG, NEET-SS and INI-SS
     * share one QBank lane preference; INI-CET and unrelated profiles intentionally do not
     * overwrite that postgraduate/super-specialty QBank choice.
     */
    fun syncFromBenProfile(context: Context, profile: BenExamProfile) {
        val track = when (profile) {
            BenExamProfile.NEET_PG -> QBankExamTrack.NEET_PG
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

class ExamQBankDistributionRepository private constructor(context: Context) {
    private val topics: List<ExamQBankTopic> = context.applicationContext.assets
        .open("exam_qbank_distribution.tsv").bufferedReader().useLines { lines ->
            lines.drop(1).mapNotNull { line ->
                val p = line.split('\t')
                if (p.size != 8) return@mapNotNull null
                val exam = runCatching { QBankExamTrack.valueOf(p[0].trim()) }.getOrNull()
                    ?: return@mapNotNull null
                ExamQBankTopic(
                    exam = exam,
                    groupId = p[1].trim(),
                    groupName = p[2].trim(),
                    feederSpecialty = p[3].trim(),
                    superSpecialtyCourses = p[4].split(';').map(String::trim).filter(String::isNotBlank),
                    topic = p[5].trim(),
                    subtopic = p[6].trim(),
                    keywords = p[7].split('|').map(String::trim).filter(String::isNotBlank)
                ).takeIf { it.groupId.isNotBlank() && it.groupName.isNotBlank() && it.topic.isNotBlank() && it.subtopic.isNotBlank() }
            }.toList()
        }

    fun groups(exam: QBankExamTrack): List<ExamQBankGroup> =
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

    fun allTopics(exam: QBankExamTrack): List<ExamQBankTopic> = topics.filter { it.exam == exam }

    /**
     * Conservative metadata classifier. A broad feeder/group label is never sufficient
     * evidence by itself: mixed tests and generic filenames must remain unclassified.
     * Topic/subtopic matches are strong evidence; keyword-only matches require corroboration.
     * Near-tied matches across distinct exam groups are treated as ambiguous.
     */
    fun classify(exam: QBankExamTrack, text: String, limit: Int = 1): List<ExamQBankMatch> {
        val hay = normalize(text)
        if (hay.length < 2) return emptyList()
        val ranked = topics.asSequence().filter { it.exam == exam }.mapNotNull { node ->
            val topicHit = containsPhrase(hay, normalize(node.topic))
            val subtopicHit = containsPhrase(hay, normalize(node.subtopic))
            val keywordHits = node.keywords.map(::normalize)
                .filter { it.length >= 2 }
                .distinct()
                .filter { containsPhrase(hay, it) }
            // Topic names can independently classify a record. Generic keywords cannot:
            // require two independent keyword hits to avoid accidental acronym collisions.
            if (!topicHit && !subtopicHit && keywordHits.size < 2) return@mapNotNull null
            val score = (if (subtopicHit) 110 else 0) +
                (if (topicHit) 78 else 0) +
                keywordHits.sumOf { 22 + it.split(' ').size.coerceAtMost(4) * 4 }
            ExamQBankMatch(node, score)
        }.sortedWith(compareByDescending<ExamQBankMatch> { it.score }.thenBy { it.topic.path })
            .distinctBy { it.topic.groupId to it.topic.topic }
            .toList()
        val best = ranked.firstOrNull() ?: return emptyList()
        val competingGroup = ranked.firstOrNull { it.topic.groupId != best.topic.groupId }
        // A mixed test with similar evidence for two paper groups is not auto-assigned.
        if (competingGroup != null && best.score - competingGroup.score < 24) return emptyList()
        return ranked.take(limit.coerceIn(1, 10))
    }

    fun hasRequiredGroups(exam: QBankExamTrack): Boolean {
        val ids = groups(exam).map { it.id }.toSet()
        return when (exam) {
            QBankExamTrack.NEET_SS -> ids.size == 15 &&
                setOf("critical_care", "medical_oncology").all(ids::contains)
            QBankExamTrack.INI_SS -> ids.isNotEmpty()
            QBankExamTrack.NEET_PG -> true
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
            term.isNotBlank() && (hay == term ||
                Regex("(?:^|\\s)${Regex.escape(term)}(?:\\s|$)").containsMatchIn(hay))
    }
}

data class ExamQBankGroup(
    val id: String,
    val name: String,
    val feederSpecialty: String,
    val courses: List<String>,
    val topics: List<ExamQBankTopic>
)
