package com.localqbank.library

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class MedicalSubjectDistributionEngineTest {
    private val subjects = listOf(
        "Anatomy", "Physiology", "Biochemistry", "Pharmacology", "Pathology", "Microbiology",
        "Forensic Medicine", "Community Medicine / PSM", "General Medicine", "Dermatology",
        "Psychiatry", "Pediatrics", "Radiology", "Anesthesiology", "General Surgery",
        "Orthopedics", "ENT", "Ophthalmology", "Obstetrics & Gynecology"
    )
    private val nodes = listOf(
        MedicalTaxonomyNode("General Medicine", "Cardiology", "Ischemic heart disease", listOf("Acute coronary syndrome"), listOf("cardiology"), "gm.cardio.ihd"),
        MedicalTaxonomyNode("Community Medicine / PSM", "Biostatistics", "Statistical tests", listOf("Sensitivity and specificity"), listOf("biostatistics"), "psm.bio.tests"),
        MedicalTaxonomyNode("General Surgery", "Trauma", "Initial trauma management", listOf("ATLS"), listOf("trauma surgery"), "surgery.trauma"),
        MedicalTaxonomyNode("Radiology", "Chest imaging", "Thoracic radiology", listOf("Chest X-ray"), listOf("chest radiology"), "radio.chest")
    )
    private val distributor = MedicalSubjectDistributionEngine(subjects, nodes)

    @Test fun allNineteenCanonicalSubjectNamesResolveToTheirOwnBucket() {
        subjects.forEach { subject ->
            assertEquals(subject, distributor.classify(subject, "Test 1", "Marrow")?.subject)
        }
    }

    @Test fun commonIndianQbankLabelsResolveWithoutCrossSubjectContamination() {
        val cases = listOf(
            "Anat Test 1" to "Anatomy",
            "Physio Test 1" to "Physiology",
            "Biochem Test 1" to "Biochemistry",
            "Pharma Test 1" to "Pharmacology",
            "Patho Test 1" to "Pathology",
            "Micro Test 1" to "Microbiology",
            "Gen Med Test 1" to "General Medicine",
            "Med Test 1" to "General Medicine",
            "Gen Surg Test 1" to "General Surgery",
            "Surg Test 1" to "General Surgery",
            "Derm Test 1" to "Dermatology",
            "Psych Test 1" to "Psychiatry",
            "Paeds Test 1" to "Pediatrics",
            "Peds Test 1" to "Pediatrics",
            "Radio Test 1" to "Radiology",
            "Anaes Test 1" to "Anesthesiology",
            "Anes Test 1" to "Anesthesiology",
            "Ortho Test 1" to "Orthopedics",
            "Gynae Test 1" to "Obstetrics & Gynecology",
            "Med-legal Test 1" to "Forensic Medicine",
            "Orthopaedic Surg Test 1" to "Orthopedics",
            "Medicine" to "General Medicine",
            "Medicine Test 1" to "General Medicine",
            "Internal Medicine Test" to "General Medicine",
            "Surgery Test 1" to "General Surgery",
            "PSM Test 1" to "Community Medicine / PSM",
            "FMT Test 1" to "Forensic Medicine",
            "OBG Test 1" to "Obstetrics & Gynecology",
            "OBGY Test 1" to "Obstetrics & Gynecology",
            "Paediatrics Test 1" to "Pediatrics",
            "Radiodiagnosis Test 1" to "Radiology",
            "Anaesthesia Test 1" to "Anesthesiology",
            "DVL Test 1" to "Dermatology",
            "ENT Test 1" to "ENT",
            "Ophthal Test 1" to "Ophthalmology"
        )
        cases.forEach { (label, expected) ->
            assertEquals("Failed to classify '$label'", expected, distributor.classify("", label, "Marrow")?.subject)
        }
    }

    @Test fun genericTestSuffixCannotTurnMedicineIntoCommunityMedicine() {
        assertEquals("General Medicine", distributor.classify("", "Medicine Test 1", "Imported")?.subject)
        assertEquals("General Medicine", distributor.classify("", "Medicine Module 02", "PrepLadder")?.subject)
    }

    @Test fun communityAndForensicMedicineAreProtectedFromBareMedicineAlias() {
        assertEquals("Community Medicine / PSM", distributor.classify("", "Community Medicine Test", "Marrow")?.subject)
        assertEquals("Forensic Medicine", distributor.classify("", "Forensic Medicine Test", "Marrow")?.subject)
    }

    @Test fun ambiguousMixedTestsRemainUnclassifiedInsteadOfBeingForced() {
        assertNull(distributor.classify("", "Medicine and Surgery Grand Test", "Imported"))
        assertNull(distributor.classify("", "Grand Test 01", "Marrow"))
        assertNull(distributor.classify("", "Custom Module", "Imported"))
    }

    @Test fun specificChildSubjectOverridesBroadOfficialSyllabusUmbrella() {
        assertEquals("Dermatology", distributor.classify("General Medicine", "Dermatology Test", "Marrow")?.subject)
        assertEquals("Radiology", distributor.classify("General Surgery", "Radiodiagnosis Test", "Marrow")?.subject)
        assertEquals("Orthopedics", distributor.classify("General Surgery", "Orthopaedics Test", "Marrow")?.subject)
    }

    @Test fun explicitSourceHierarchySelectsOnlyARecognizedChildSubject() {
        assertEquals("Dermatology", distributor.classify("General Medicine / Dermatology", "Test 1", "Marrow")?.subject)
        assertEquals("Orthopedics", distributor.classify("General Surgery / Orthopedics", "Test 1", "Marrow")?.subject)
        assertNull(distributor.classify("Medicine / Surgery", "Grand Test", "Marrow"))
        assertNull(distributor.classify("General Medicine / Dermatology / Psychiatry", "Grand Test", "Marrow"))
    }

    @Test fun providerLabelDoesNotCreateTopicEvidence() {
        val assignment = distributor.classify("", "Medicine Test 1", "Cardiology")
        assertEquals("General Medicine", assignment?.subject)
        assertTrue(assignment?.topicNames?.isEmpty() == true)
    }

    @Test fun conflictingOrMultipleChildSubjectEvidenceAbstains() {
        assertNull(distributor.classify("General Medicine", "Dermatology and Psychiatry Grand Test", "Marrow"))
        assertNull(distributor.classify("General Medicine", "Dermatology and Surgery Grand Test", "Marrow"))
        assertNull(distributor.classify("General Medicine", "Surgery Test", "Marrow"))
    }

    @Test fun sourceNativePathOutranksGenericTitleAndProvider() {
        assertEquals("Community Medicine / PSM", distributor.classify("INI-CET / PSM / Biostatistics", "Test 1", "Marrow")?.subject)
        assertEquals("General Medicine", distributor.classify("Medicine / Cardiology", "Test 1", "Marrow")?.subject)
    }

    @Test fun specificTopicAndSubtopicEvidenceStayInsideWinningSubject() {
        val assignment = distributor.classify("General Medicine / Cardiology / Ischemic heart disease", "Test 1", "Marrow")
        assertEquals("General Medicine", assignment?.subject)
        assertTrue(assignment?.topicNames?.contains("Cardiology") == true)
        assertTrue(assignment?.subtopicTopics?.contains("Ischemic heart disease" to "Cardiology") == true)
    }

    @Test fun distributorRequiresExactlyNineteenCanonicalSubjects() {
        try {
            MedicalSubjectDistributionEngine(subjects.dropLast(1), nodes)
            throw AssertionError("Expected a 19-subject contract failure")
        } catch (expected: IllegalArgumentException) {
            assertTrue(expected.message.orEmpty().contains("exactly 19"))
        }
    }
}
