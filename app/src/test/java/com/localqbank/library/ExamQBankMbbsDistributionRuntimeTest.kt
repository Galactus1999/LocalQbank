package com.localqbank.library

import java.io.File
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

/** Runtime-level regression coverage for the NEET-PG / INI-CET 19-subject distributor. */
class ExamQBankMbbsDistributionRuntimeTest {
    private data class Meta(
        val exam: QBankExamTrack,
        val id: String,
        val name: String,
        val feeder: String,
        val courses: List<String>
    )

    private fun asset(name: String): File = listOf(
        File("src/main/assets/$name"),
        File("app/src/main/assets/$name")
    ).firstOrNull { it.isFile } ?: error("Missing QBank catalogue asset: $name")

    private val groupsByExam: Map<QBankExamTrack, List<ExamQBankGroup>> by lazy {
        val metas = asset("exam_qbank_groups.tsv").readLines().drop(1)
            .filter { it.isNotBlank() }.map { line ->
                val fields = line.split('\t', limit = 5)
                require(fields.size == 5) { "Malformed group TSV row: $line" }
                Meta(
                    QBankExamTrack.valueOf(fields[0]), fields[1], fields[2], fields[3],
                    fields[4].split(';').map(String::trim).filter(String::isNotBlank)
                )
            }
        val topics = asset("exam_qbank_distribution.tsv").readLines().drop(1)
            .filter { it.isNotBlank() }.map { line ->
                val fields = line.split('\t', limit = 5)
                require(fields.size == 5) { "Malformed topic TSV row: $line" }
                val exam = QBankExamTrack.valueOf(fields[0])
                val meta = metas.single { it.exam == exam && it.id == fields[1] }
                ExamQBankTopic(
                    exam, fields[1], meta.name, meta.feeder, meta.courses,
                    fields[2], fields[3],
                    fields[4].split('|').map(String::trim).filter(String::isNotBlank)
                )
            }
        metas.map { meta ->
            meta.exam to ExamQBankGroup(
                meta.id, meta.name, meta.feeder, meta.courses,
                topics.filter { it.exam == meta.exam && it.groupId == meta.id }
            )
        }.groupBy({ it.first }, { it.second })
    }

    private val engine by lazy { ExamQBankClassificationEngine(groupsByExam) }

    @Test fun bothMbbsTracksRetainAllNineteenSubjectsAndEveryTopicNode() {
        val expected = setOf(
            "anatomy", "physiology", "biochemistry", "pathology", "pharmacology",
            "microbiology", "forensic_medicine", "community_medicine", "medicine",
            "paediatrics", "dermatology", "psychiatry", "surgery", "orthopaedics",
            "ent", "ophthalmology", "obgyn", "anaesthesia", "radiodiagnosis"
        )
        for (exam in listOf(QBankExamTrack.NEET_PG, QBankExamTrack.INI_CET)) {
            val groups = groupsByExam[exam].orEmpty()
            assertEquals(19, groups.size)
            assertEquals(expected, groups.map { it.id }.toSet())
            assertEquals(228, groups.sumOf { it.topics.size })
            assertTrue(groups.all { group ->
                group.topics.size == 12 && group.topics.map { it.topic }.distinct().size == 4
            })
        }
    }

    @Test fun iniCetRadiodiagnosisRetainsItsIntentionalEmptyFifthColumn() {
        val radiology = groupsByExam[QBankExamTrack.INI_CET].orEmpty()
            .single { it.id == "radiodiagnosis" }
        assertTrue(radiology.courses.isEmpty())
        assertEquals(12, radiology.topics.size)
    }

    @Test fun everyMbbsSubjectCanClassifyARepresentativeImportedSetAndItsChildren() {
        for (exam in listOf(QBankExamTrack.NEET_PG, QBankExamTrack.INI_CET)) {
            for (group in groupsByExam[exam].orEmpty()) {
                val node = group.topics.first()
                val metadata = listOf(
                    group.name, node.topic, node.subtopic, node.keywords.take(3).joinToString(" ")
                ).joinToString(" ")
                val groupMatch = engine.classifyGroup(exam, metadata)
                assertNotNull("$exam failed to classify ${group.id}: $metadata", groupMatch)
                assertEquals("$exam misclassified ${group.id}", group.id, groupMatch!!.group.id)
                val topicMatches = engine.classify(exam, metadata, 5, false, group.id)
                assertTrue("$exam did not map topic for ${group.id}", topicMatches.any { it.topic.topic == node.topic })
                val childMatches = engine.classify(exam, metadata, 5, true, group.id)
                assertTrue("$exam did not map subtopic for ${group.id}", childMatches.any { it.topic.subtopic == node.subtopic })
            }
        }
    }

    @Test fun selectedExamLaneAcceptsUnmarkedImportsButRejectsContradictoryExamMarkers() {
        assertTrue(engine.isCompatibleTrack(QBankExamTrack.NEET_PG, "General Medicine Cardiology"))
        assertTrue(engine.isCompatibleTrack(QBankExamTrack.INI_CET, "General Medicine Cardiology"))
        assertFalse(engine.isCompatibleTrack(QBankExamTrack.NEET_PG, "INI-CET General Medicine"))
        assertFalse(engine.isCompatibleTrack(QBankExamTrack.INI_CET, "NEET-PG General Medicine"))
        assertNull(engine.classifyGroup(QBankExamTrack.NEET_PG, "INI-CET General Medicine"))
        assertNull(engine.classifyGroup(QBankExamTrack.INI_CET, "NEET-PG General Medicine"))
    }
}
