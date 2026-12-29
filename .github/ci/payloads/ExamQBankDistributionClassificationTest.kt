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
        assertTrue(medicalSource.contains("it.length >= 2 && it != normalize(node.subject)"))
    }

    @Test fun mbbsActivityUsesCanonicalTaxonomyAndKeepsSsClassificationScoped() {
        val root = asset("exam_qbank_groups.tsv").parentFile
        val activity = File(root.parentFile, "java/com/localqbank/library/ExamQBankDistributionActivity.kt").readText()
            .replace(Regex("\\s+"), " ")
        // The pre-existing 19-subject MedicalTaxonomyRepository is the production
        // source of truth for MBBS subjects and topics. The newer catalogue remains
        // authoritative only for NEET-SS / INI-SS.
        assertTrue(activity.contains("MedicalTaxonomyRepository.get(applicationContext)"))
        assertTrue(activity.contains("taxonomy.classifySpecific(metadata, 40)"))
        // Subject-only metadata now uses a conservative canonical-subject resolver;
        // topic/subtopic indexes are still derived exclusively from specific taxonomy matches.
        assertTrue(activity.contains("resolveSubjectOnlyMbbsSubject(taxonomy.subjects(), metadata)"))
        assertTrue(activity.contains("val nodes = ranked.map { it.node }.filter { it.subject == subject }"))
        assertTrue(activity.contains("topicMatches[row.testId] = nodes.map { it.topic }.toSet()"))
        assertTrue(activity.contains("subtopicTopics[row.testId] = nodes.flatMap"))
        assertTrue(activity.contains("taxonomy.subjects().map { subject ->"))
        assertTrue(activity.contains("taxonomy.nodesForSubject(subject)"))
        assertTrue(activity.contains("MedicalTaxonomyRepository.get(applicationContext).search(needle, 12)"))
        assertTrue(activity.contains("catalog.classifyGroup(active, metadata)"))
        assertTrue(activity.contains("catalog.classify(active, metadata, 10, requireSubtopicEvidence = true, groupId = group.id)"))
        assertTrue(activity.contains("catalog.isCompatibleTrack(active, metadata)"))
        assertTrue(activity.contains("active == QBankExamTrack.NEET_PG || active == QBankExamTrack.INI_CET"))
    }

    @Test fun subjectOnlyLabelsRouteToUniqueCanonicalMbbsSubject() {
        val subjects = listOf(
            "Forensic Medicine", "Community Medicine", "Medicine", "Paediatrics",
            "Dermatology", "Psychiatry", "Orthopaedics", "ENT", "Ophthalmology",
            "Obstetrics and Gynaecology", "Anaesthesiology", "Radiodiagnosis",
            "Microbiology", "Pathology", "General Surgery"
        )
        assertEquals("Forensic Medicine", resolveSubjectOnlyMbbsSubject(subjects, "FMT"))
        assertEquals("Community Medicine", resolveSubjectOnlyMbbsSubject(subjects, "PSM"))
        assertEquals("Medicine", resolveSubjectOnlyMbbsSubject(subjects, "General Medicine"))
        assertEquals("Orthopaedics", resolveSubjectOnlyMbbsSubject(subjects, "Orthopedics"))
        assertEquals("Obstetrics and Gynaecology", resolveSubjectOnlyMbbsSubject(subjects, "OBGYN"))
        assertEquals("Anaesthesiology", resolveSubjectOnlyMbbsSubject(subjects, "Anesthesiology"))
        assertEquals("Radiodiagnosis", resolveSubjectOnlyMbbsSubject(subjects, "Radiology"))
        assertEquals("Community Medicine", resolveSubjectOnlyMbbsSubject(subjects, "Community Medicine"))
    }

    @Test fun unrelatedOrAmbiguousMetadataIsNotGuessedIntoAnMbbsSubject() {
        val subjects = listOf("Medicine", "Community Medicine", "Surgery", "ENT")
        assertNull(resolveSubjectOnlyMbbsSubject(subjects, "Imported Mock Test"))
        assertNull(resolveSubjectOnlyMbbsSubject(subjects, "Clinical Grand Test"))
    }

    @Test fun correctedIniSsGroupNamesAgreeWithTheirCourseFamilies() {
        val groups = groupsByExam[QBankExamTrack.INI_SS].orEmpty().associateBy { it.id }
        assertEquals("Forensic & Psychosomatic Psychiatry", groups["psychiatry"]?.name)
        assertEquals("Onco-Anaesthesia & Trauma Anaesthesia", groups["anaesthesiology"]?.name)
        assertTrue(groups["cardiac_anaesthesia"]!!.name.contains("Cardiac", ignoreCase = true))
    }
}
