package com.localqbank.library

import java.io.File
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class MbbsSubjectVocabularyTest {
    private val vocabulary by lazy {
        val file = listOf(File("src/main/assets/mbbs_subject_vocabulary.tsv"), File("app/src/main/assets/mbbs_subject_vocabulary.tsv")).first { it.isFile }
        MbbsSubjectVocabulary.parse(file.inputStream())
    }

    @Test fun allNineteenSubjectsResolveMultipleClinicalAliases() {
        val cases = mapOf(
            "anatomy" to listOf("Neuroanatomy", "Brachial plexus", "Osteology"),
            "physiology" to listOf("Cardiac cycle", "Oxygen dissociation curve", "Renal clearance"),
            "biochemistry" to listOf("Urea cycle", "Glycolysis", "Inborn errors of metabolism"),
            "pathology" to listOf("Histopathology", "Granulomatous inflammation", "Amyloidosis pathology"),
            "pharmacology" to listOf("Pharmacokinetics", "Dose response curve", "Autonomic pharmacology"),
            "microbiology" to listOf("Bacteriology", "Acid fast bacilli", "Culture media"),
            "forensic_medicine" to listOf("Postmortem examination", "Thanatology", "Medical jurisprudence"),
            "community_medicine" to listOf("Epidemiology", "Biostatistics", "Cold chain"),
            "medicine" to listOf("Cardiology", "Hepatology", "Rheumatology"),
            "paediatrics" to listOf("Neonatology", "Apgar score", "Developmental milestones"),
            "dermatology" to listOf("Dermatopathology", "Pemphigus", "Leprosy reactions"),
            "psychiatry" to listOf("Psychopathology", "Schizophrenia", "Mental status examination"),
            "surgery" to listOf("Appendicitis", "Inguinal hernia", "Wound healing"),
            "orthopaedics" to listOf("Fracture fixation", "Arthroplasty", "Clubfoot"),
            "ent" to listOf("Rhinology", "Epistaxis", "Nasal polyposis", "Larynx", "Nose", "Throat", "Vestibular vertigo", "Cholesteatoma"),
            "ophthalmology" to listOf("Glaucoma", "Retinal detachment", "Fundoscopy"),
            "obgyn" to listOf("Ectopic pregnancy", "Partograph", "Preeclampsia"),
            "anaesthesia" to listOf("Spinal anaesthesia", "Difficult airway", "Malignant hyperthermia"),
            "radiodiagnosis" to listOf("Computed tomography", "Mammography", "Doppler ultrasound")
        )
        assertEquals(19, cases.size)
        cases.forEach { (subject, terms) -> terms.forEach { term ->
            assertEquals("$term should map to $subject", subject, vocabulary.classify(term).firstOrNull()?.subject)
        } }
    }

    @Test fun allVocabularyIdsResolveToTheCanonicalCurriculumLabels() {
        val labels = listOf(
            "Anatomy", "Physiology", "Biochemistry", "Pathology", "Pharmacology",
            "Microbiology", "Forensic Medicine and Toxicology", "Community Medicine",
            "General Medicine", "Paediatrics", "Dermatology, Venereology and Leprosy",
            "Psychiatry", "General Surgery", "Orthopaedics", "Otorhinolaryngology",
            "Ophthalmology", "Obstetrics and Gynaecology", "Anaesthesiology", "Radiodiagnosis"
        )
        val ids = listOf(
            "anatomy", "physiology", "biochemistry", "pathology", "pharmacology",
            "microbiology", "forensic_medicine", "community_medicine", "medicine",
            "paediatrics", "dermatology", "psychiatry", "surgery", "orthopaedics",
            "ent", "ophthalmology", "obgyn", "anaesthesia", "radiodiagnosis"
        )
        assertEquals(19, labels.size)
        ids.zip(labels).forEach { (id, label) ->
            assertEquals(label, MbbsSubjectVocabulary.resolveSubjectLabel(id, labels))
        }
    }

    @Test fun genericTitlesDoNotReceiveAnInventedSubject() {
        listOf("", "QBank", "Test 01", "Important Questions", "Mixed Revision", "Mock Test 3")
            .forEach { assertTrue("Unexpected match for '$it'", vocabulary.classify(it).isEmpty()) }
    }

    @Test fun crossSubjectTermsRemainAmbiguous() {
        assertTrue(vocabulary.classify("Histology").size >= 2)
        assertTrue(vocabulary.classify("Immunology").size >= 2)
    }

    @Test fun severalIndependentSignalsStrengthenOneSubject() {
        val match = vocabulary.classify("Rhinology Epistaxis Nasal polyposis").first()
        assertEquals("ent", match.subject)
        assertTrue(match.matchedTerms.size >= 3)
        assertTrue(match.score >= 270)
    }
}
