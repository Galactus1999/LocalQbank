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
                val p = line.split('\t', limit = 5)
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
                val p = line.split('\t', limit = 5)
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

    init {
        check(groupMetadata.size == 104) { "Exam QBank group catalogue is incomplete: ${groupMetadata.size}/104 groups" }
        check(topics.size == 888) { "Exam QBank topic catalogue is incomplete: ${topics.size}/888 rows" }
        check(topics.all { it.keywords.isNotEmpty() }) { "Exam QBank topic catalogue contains an empty keyword set" }
        check(topics.distinctBy { listOf(it.exam.name, it.groupId, it.topic, it.subtopic) }.size == topics.size) {
            "Exam QBank topic catalogue contains duplicate topic/subtopic keys"
        }
        QBankExamTrack.values().forEach { exam ->
            check(hasValidCatalog(exam)) { "Invalid ${exam.label} QBank catalogue; refusing to build a misleading distribution" }
        }
    }

    fun groups(exam: QBankExamTrack): List<ExamQBankGroup> = groupsByExam[exam].orEmpty()

    // ROVEX_PHASE_775_QBANK_PIXEL10_CLASSIFIER_V1
    // One classifier implementation owns all four exam lanes.
    private val classifier: ExamQBankClassificationEngine by lazy(LazyThreadSafetyMode.PUBLICATION) {
        ExamQBankClassificationEngine(groupsByExam)
    }

    fun allTopics(exam: QBankExamTrack): List<ExamQBankTopic> = topics.filter { it.exam == exam }

    fun classify(
        exam: QBankExamTrack,
        text: String,
        limit: Int = 1,
        requireSubtopicEvidence: Boolean = false,
        groupId: String? = null
    ): List<ExamQBankMatch> = classifier.classify(exam, text, limit, requireSubtopicEvidence, groupId)

    fun isCompatibleTrack(exam: QBankExamTrack, text: String): Boolean = classifier.isCompatibleTrack(exam, text)

    fun classifyGroup(exam: QBankExamTrack, text: String): ExamQBankGroupMatch? = classifier.classifyGroup(exam, text)

    fun hasValidCatalog(exam: QBankExamTrack): Boolean {
        val expected = when (exam) {
            QBankExamTrack.NEET_PG, QBankExamTrack.INI_CET -> 19 to 228
            QBankExamTrack.NEET_SS -> 15 to 149
            QBankExamTrack.INI_SS -> 51 to 283
        }
        val examGroups = groups(exam)
        val examTopics = allTopics(exam)
        return examGroups.size == expected.first && examTopics.size == expected.second &&
            examGroups.all { group -> group.topics.isNotEmpty() && group.topics.all { it.exam == exam && it.groupId == group.id } } &&
            examTopics.distinctBy { listOf(it.groupId, it.topic, it.subtopic) }.size == examTopics.size
    }

    fun hasRequiredGroups(exam: QBankExamTrack): Boolean = hasValidCatalog(exam) && when (exam) {
        QBankExamTrack.NEET_SS -> groups(exam).map { it.id }.toSet().containsAll(setOf("critical_care", "medical_oncology"))
        QBankExamTrack.INI_SS -> groups(exam).size == 51
        QBankExamTrack.NEET_PG, QBankExamTrack.INI_CET -> groups(exam).size == 19
    }

    companion object {
        @Volatile private var instance: ExamQBankDistributionRepository? = null
        fun get(context: Context): ExamQBankDistributionRepository =
            instance ?: synchronized(this) {
                instance ?: ExamQBankDistributionRepository(context).also { instance = it }
            }

        internal fun normalize(value: String): String = value.lowercase(Locale.ROOT)
            .replace('&', ' ')
            .replace(Regex("\\band\\b"), " ")
            .replace(Regex("[^a-z0-9]+"), " ")
            .replace(Regex("\\s+"), " ")
            .trim()

        internal fun containsPhrase(hay: String, term: String): Boolean =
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
