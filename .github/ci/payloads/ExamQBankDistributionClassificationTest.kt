package com.localqbank.library

import java.io.File
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class ExamQBankDistributionClassificationTest {
    private data class GroupMeta(
        val exam: QBankExamTrack,
        val id: String,
        val name: String,
        val feeder: String,
        val courses: List<String>
    )

    private fun asset(name: String): File = listOf(
        File("src/main/assets/$name"), File("app/src/main/assets/$name")
    ).firstOrNull { it.isFile } ?: error("Missing QBank catalogue asset: $name")

    private fun catalog(): Map<QBankExamTrack, List<ExamQBankGroup>> {
        val metas = asset("exam_qbank_groups.tsv").readLines().drop(1).filter({ it.isNotBlank() }).map { line ->
            val p = line.split('\t', limit = 5)
            require(p.size == 5)
            GroupMeta(QBankExamTrack.valueOf(p[0]), p[1], p[2], p[3], p[4].split(';').map(String::trim).filter({ it.isNotBlank() }))
        }
        val topics = asset("exam_qbank_distribution.tsv").readLines().drop(1).filter({ it.isNotBlank() }).map { line ->
            val p = line.split('\t', limit = 5)
            require(p.size == 5)
            val exam = QBankExamTrack.valueOf(p[0])
            val meta = metas.single { it.exam == exam && it.id == p[1] }
            ExamQBankTopic(exam, p[1], meta.name, meta.feeder, meta.courses, p[2], p[3], p[4].split('|').map(String::trim).filter({ it.isNotBlank() }))
        }
        return metas.map { meta ->
            meta.exam to ExamQBankGroup(meta.id, meta.name, meta.feeder, meta.courses, topics.filter { it.exam == meta.exam && it.groupId == meta.id })
        }.groupBy({ it.first }, { it.second })
    }

    private val groupsByExam by lazy { catalog() }
    private val engine by lazy { ExamQBankClassificationEngine(groupsByExam) }

    @Test fun mbbsDistributionRetainsTheOriginalNineteenSubjectsAndCanonicalNodes() {
        val rows = asset("medical_taxonomy.tsv").readLines().drop(1).filter({ it.isNotBlank() }).map { it.split('\t') }
        assertEquals(121, rows.size)
        assertEquals(19, rows.map { it[0] }.distinct().size)
        assertEquals(rows.size, rows.map { it[5] }.distinct().size)
        assertTrue(rows.all { it.size == 6 && it.take(3).all({ it.isNotBlank() }) && it[5].isNotBlank() })
    }

    @Test fun fourExamTracksKeepTheirIndependentGroupAndTopicCounts() {
        assertEquals(19 to 228, groupsByExam[QBankExamTrack.NEET_PG]!!.size to groupsByExam[QBankExamTrack.NEET_PG]!!.sumOf { it.topics.size })
        assertEquals(19 to 228, groupsByExam[QBankExamTrack.INI_CET]!!.size to groupsByExam[QBankExamTrack.INI_CET]!!.sumOf { it.topics.size })
        assertEquals(15 to 149, groupsByExam[QBankExamTrack.NEET_SS]!!.size to groupsByExam[QBankExamTrack.NEET_SS]!!.sumOf { it.topics.size })
        assertEquals(51 to 283, groupsByExam[QBankExamTrack.INI_SS]!!.size to groupsByExam[QBankExamTrack.INI_SS]!!.sumOf { it.topics.size })
        assertTrue(groupsByExam.values.flatten().all { it.topics.isNotEmpty() })
    }

    @Test fun unmarkedSharedCourseNamesAreResolvedInsideTheSelectedExamLane() {
        assertEquals("medical", engine.classifyGroup(QBankExamTrack.NEET_SS, "DM Cardiology")?.group?.id)
        assertEquals("cardiology", engine.classifyGroup(QBankExamTrack.INI_SS, "DM Cardiology")?.group?.id)
        assertNull(engine.classifyGroup(QBankExamTrack.NEET_SS, "INI-SS DM Cardiology"))
        assertNull(engine.classifyGroup(QBankExamTrack.INI_SS, "NEET-SS DM Cardiology"))
    }

    @Test fun everySuperSpecialtyGroupLabelResolvesWithinItsOwnTrack() {
        listOf(QBankExamTrack.NEET_SS, QBankExamTrack.INI_SS).forEach { exam ->
            groupsByExam[exam].orEmpty().forEach { group ->
                val result = engine.classifyGroup(exam, group.name)
                assertNotNull("${exam.name}/${group.id} label did not classify: ${group.name}", result)
                assertEquals("${exam.name}/${group.id}", group.id, result!!.group.id)
            }
        }
    }

    @Test fun mbbsSubjectAliasesClassifyClinicalAnatomyTermsWithoutAnEntMarker() {
        val cases = listOf(
            "Rhinology" to "ent",
            "Epistaxis" to "ent",
            "Nasal polyposis" to "ent",
            "Chronic rhinosinusitis" to "ent",
            "Tympanoplasty" to "ent",
            "Cholesteatoma" to "ent",
            "Audiogram and sensorineural hearing loss" to "ent",
            "Laryngoscopy" to "ent",
            "Vocal cord paralysis" to "ent",
            "Pharyngitis" to "ent",
            "Mastoidectomy" to "ent"
        )
        listOf(QBankExamTrack.NEET_PG, QBankExamTrack.INI_CET).forEach { exam ->
            cases.forEach { (title, expected) ->
                assertEquals("$exam / $title", expected, engine.classifyGroup(exam, title)?.group?.id)
            }
        }
    }

    @Test fun mbbsAliasesDoNotLeakIntoSuperSpecialtyTracks() {
        assertEquals("medical", engine.classifyGroup(QBankExamTrack.NEET_SS, "DM Cardiology")?.group?.id)
        assertEquals("cardiology", engine.classifyGroup(QBankExamTrack.INI_SS, "DM Cardiology")?.group?.id)
    }

    @Test fun uniqueCourseNamesResolveToTheirOwningSuperSpecialty() {
        listOf(QBankExamTrack.NEET_SS, QBankExamTrack.INI_SS).forEach { exam ->
            val groups = groupsByExam[exam].orEmpty()
            val owners = groups.flatMap { group -> group.courses.map { ExamQBankDistributionRepository.normalize(it) to group.id } }
                .groupBy({ it.first }, { it.second })
            groups.forEach { group -> group.courses.forEach { course ->
                val ids = owners[ExamQBankDistributionRepository.normalize(course)].orEmpty().distinct()
                if (ids.size == 1) {
                    val result = engine.classifyGroup(exam, course)
                    assertEquals("${exam.name}/${group.id}: $course", group.id, result?.group?.id)
                }
            } }
        }
    }

    @Test fun crossListedHeadNeckCourseUsesTheOncologySpecificFamily() {
        assertEquals("head_neck_oncology", engine.classifyGroup(QBankExamTrack.INI_SS, "MCh Head-Neck Surgery and Oncology")?.group?.id)
    }

    @Test fun oneUniqueClinicalKeywordCanClassifyAChildButGenericParentCannot() {
        val result = engine.classify(QBankExamTrack.NEET_SS, "LVAD", 10, true, "medical")
        assertEquals(1, result.size)
        assertTrue(result.single().topic.subtopic.contains("Heart failure", ignoreCase = true))
        assertTrue(engine.classify(QBankExamTrack.NEET_SS, "Cardiology", 10, true, "medical").isEmpty())
        assertTrue(engine.classify(QBankExamTrack.NEET_SS, "ACS", 10, true, "medical").isEmpty())
    }

    @Test fun parentTopicEvidenceDoesNotFanOutIntoChildSubtopics() {
        val parent = engine.classify(QBankExamTrack.NEET_SS, "Cardiology", 10, false, "medical")
        val children = engine.classify(QBankExamTrack.NEET_SS, "Cardiology", 10, true, "medical")
        assertFalse(parent.isEmpty())
        assertTrue(children.isEmpty())
    }

    @Test fun iniCetRadiodiagnosisIsNotDroppedWhenItsCourseFieldIsIntentionallyEmpty() {
        val group = groupsByExam[QBankExamTrack.INI_CET]!!.single { it.id == "radiodiagnosis" }
        assertTrue(group.courses.isEmpty())
        assertEquals(12, group.topics.size)
    }

    @Test fun superSpecialtyGroupMatchingUsesPrecompiledPhrasePostings() {
        val root = asset("exam_qbank_groups.tsv").parentFile
        val engineSource = File(root.parentFile, "java/com/localqbank/library/ExamQBankClassificationEngine.kt").readText()
        assertTrue(engineSource.contains("groupMatcherByExam"))
        assertTrue(engineSource.contains("index.postings[phrase]"))
        assertTrue(engineSource.contains("phraseSet(hay, index.maxPhraseWords)"))
    }

    @Test fun catalogParsersFailClosedInsteadOfSilentlyDroppingRows() {
        val root = asset("exam_qbank_groups.tsv").parentFile
        val distributionSource = File(root.parentFile, "java/com/localqbank/library/ExamQBankDistributionRepository.kt").readText()
        val medicalSource = File(root.parentFile, "java/com/localqbank/library/MedicalTaxonomyRepository.kt").readText()
        assertTrue(distributionSource.contains("line.split('\\t', limit = 5)"))
        assertTrue(distributionSource.contains("groupMetadata.size == 104"))
        assertTrue(distributionSource.contains("topics.size == 888"))
        assertTrue(medicalSource.contains("Malformed medical_taxonomy.tsv row"))
        assertTrue(medicalSource.contains("Unable to load the canonical medical curriculum taxonomy"))
        assertTrue(medicalSource.contains("hasValidCurriculum"))
    }

    @Test fun activityScopesTopicAndSubtopicEvidenceToTheSelectedSpecialty() {
        val root = asset("exam_qbank_groups.tsv").parentFile
        val activitySource = File(root.parentFile, "java/com/localqbank/library/ExamQBankDistributionActivity.kt").readText()
        val pipelineSource = File(root.parentFile, "java/com/localqbank/library/QBankDistributionIndexPipeline.kt").readText()
        assertTrue(pipelineSource.contains("catalog.classify(active, metadata, 10, groupId = group.id)"))
        assertTrue(pipelineSource.contains("requireSubtopicEvidence = true, groupId = group.id"))
        assertTrue(activitySource.contains("Your imported QBanks remain unchanged"))
    }

    @Test fun correctedIniSsGroupNamesAgreeWithTheirCourseFamilies() {
        val groups = groupsByExam[QBankExamTrack.INI_SS].orEmpty().associateBy { it.id }
        assertEquals("Forensic & Psychosomatic Psychiatry", groups["psychiatry"]?.name)
        assertEquals("Onco-Anaesthesia & Trauma Anaesthesia", groups["anaesthesiology"]?.name)
        assertTrue(groups["cardiac_anaesthesia"]!!.name.contains("Cardiac", ignoreCase = true))
    }
}
