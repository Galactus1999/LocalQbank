package com.localqbank.library

import java.util.Locale

/**
 * Deterministic, source-metadata-only distributor for the 19 MBBS subjects used by NEET-PG
 * and INI-CET. It deliberately does not inspect question stems or manufacture assignments.
 * Path hierarchy outranks test title, which outranks the provider/file label. Ambiguous mixed
 * sets remain unclassified and stay reachable through the Imported/Mixed route.
 */
internal class MedicalSubjectDistributionEngine(
    subjects: List<String>,
    nodes: List<MedicalTaxonomyNode>
) {
    data class Assignment(
        val subject: String,
        val score: Int,
        val runnerUpScore: Int,
        val topicNames: Set<String>,
        val subtopicTopics: List<Pair<String, String>>
    )

    private enum class Field { PATH, TITLE, SOURCE }
    private data class Evidence(val subject: String, val score: Int, val field: Field, val segment: String, val depth: Int)
    private data class PreparedNode(
        val node: MedicalTaxonomyNode,
        val topicTerms: List<String>,
        val subtopicTerms: List<String>
    )

    private val canonicalSubjects = subjects.distinct()
    private val preparedNodes = nodes.map { node ->
        PreparedNode(
            node,
            (listOf(node.topic, node.subtopic) + node.deepTopics + node.aliases)
                .map(::normalize).filter { it.length >= 2 }.distinct(),
            (listOf(node.subtopic) + node.deepTopics).map(::normalize).filter { it.length >= 2 }.distinct()
        )
    }
    private val aliasesBySubject: Map<String, List<String>> = SUBJECT_ALIASES.mapNotNull { (canonical, aliases) ->
        canonicalSubjects.firstOrNull { normalize(it) == normalize(canonical) }?.let { subject ->
            subject to (aliases + canonical).map(::normalize).filter(String::isNotBlank).distinct()
        }
    }.toMap()

    init {
        require(canonicalSubjects.size == 19) { "NEET-PG/INI-CET distributor requires exactly 19 canonical MBBS subjects" }
        require(aliasesBySubject.size == 19) { "Every canonical MBBS subject must have a subject-alias contract" }
        require(preparedNodes.isNotEmpty()) { "Medical taxonomy nodes are required" }
    }

    fun classify(path: String, title: String, source: String): Assignment? {
        val pathSegments = splitPath(path)
        val titleSegments = splitTitle(title)
        val sourceSegments = splitTitle(source)
        val evidence = ArrayList<Evidence>(32)

        fun collect(segments: List<String>, field: Field) {
            segments.forEachIndexed { index, raw ->
                val segment = normalize(raw)
                if (segment.isBlank()) return@forEachIndexed
                aliasesBySubject.forEach { (subject, aliases) ->
                    aliases.forEach aliasLoop@ { alias ->
                        if (!matchesAlias(segment, alias, subject)) return@aliasLoop
                        val exact = segment == alias
                        val base = when (field) {
                            Field.PATH -> if (exact) 160 else 142
                            Field.TITLE -> if (exact) 138 else 118
                            Field.SOURCE -> if (exact) 88 else 68
                        }
                        // Later path components are more specific than their parent folders.
                        val depth = if (field == Field.PATH) index.coerceAtMost(8) * 3 else 0
                        evidence.add(Evidence(subject, base + depth, field, raw, if (field == Field.PATH) index else -1))
                    }
                }
            }
        }
        collect(pathSegments, Field.PATH)
        collect(titleSegments, Field.TITLE)
        collect(sourceSegments, Field.SOURCE)
        if (evidence.isEmpty()) return null

        val scores = evidence.groupBy { it.subject }.mapValues { (_, hits) -> hits.maxOf { it.score } }
        // Some source-native/teaching hierarchies group Dermatology/Psychiatry under Medicine and
        // Orthopaedics/Anaesthesia/Radiodiagnosis under Surgery. Commercial QBanks split
        // those into the canonical 19 subjects; a specific test title must beat its umbrella.
        val titleSubjects = evidence.filter { it.field == Field.TITLE && it.score >= 118 }.map { it.subject }.distinct()
        val pathEvidence = evidence.filter { it.field == Field.PATH && it.score >= 142 }
        val pathSubjects = pathEvidence.map { it.subject }.distinct()
        val pathChildren = pathEvidence.filter { child ->
            pathEvidence.any { parent ->
                parent.depth < child.depth && UMBRELLA_CHILDREN[parent.subject].orEmpty().contains(child.subject)
            }
        }.map { it.subject }.distinct()
        if (pathChildren.size > 1) return null
        val pathChild = pathChildren.singleOrNull()
        if (pathSubjects.size > 1) {
            if (pathChild == null) return null
            val allowedPathSubjects = pathEvidence.filter { UMBRELLA_CHILDREN[it.subject].orEmpty().contains(pathChild) }
                .map { it.subject }.toSet() + pathChild
            if (pathSubjects.any { it !in allowedPathSubjects }) return null
        }
        val titleChildren = titleSubjects.filter { child ->
            pathSubjects.any { parent -> UMBRELLA_CHILDREN[parent].orEmpty().contains(child) }
        }
        if (titleChildren.size > 1) return null
        val titleChild = titleChildren.singleOrNull()
        if (pathChild != null && titleChild != null && pathChild != titleChild) return null
        val umbrellaChild = pathChild ?: titleChild
        if (pathSubjects.isNotEmpty()) {
            val conflictingTitleSubjects = titleSubjects.filter { it != umbrellaChild && it !in pathSubjects }
            if (conflictingTitleSubjects.isNotEmpty()) return null
        }
        val ranked = scores.entries.sortedByDescending { it.value }
        val winner = umbrellaChild ?: ranked.firstOrNull()?.key ?: return null
        val winnerScore = scores[winner] ?: return null
        val runnerUp = ranked.firstOrNull { it.key != winner }?.value ?: 0
        if (umbrellaChild == null && runnerUp > 0 && winnerScore - runnerUp < MIN_WINNER_MARGIN) return null
        if (winnerScore < MINIMUM_SUBJECT_EVIDENCE) return null

        val topicNodes = preparedNodes.filter { prepared ->
            prepared.node.subject.equals(winner, ignoreCase = true) &&
                prepared.topicTerms.any { term -> (pathSegments + titleSegments).any { containsPhrase(normalize(it), term) } }
        }
        val subtopicPairs = topicNodes.asSequence().filter { prepared ->
            prepared.subtopicTerms.any { term -> (pathSegments + titleSegments).any { containsPhrase(normalize(it), term) } }
        }.flatMap { prepared ->
            (listOf(prepared.node.subtopic) + prepared.node.deepTopics).asSequence()
                .filter(String::isNotBlank).map { it to prepared.node.topic }
        }.distinct().toList()

        return Assignment(
            subject = winner,
            score = winnerScore,
            runnerUpScore = runnerUp,
            topicNames = topicNodes.map { it.node.topic }.toSet(),
            subtopicTopics = subtopicPairs
        )
    }

    private fun matchesAlias(segment: String, alias: String, subject: String): Boolean {
        if (!containsPhrase(segment, alias)) return false
        // Bare "medicine" is a common label for General Medicine, but it must not steal
        // Community Medicine or Forensic Medicine folders.
        if (subject == "General Medicine" && alias in setOf("medicine", "med") &&
            listOf("community medicine", "forensic medicine", "nuclear medicine", "med legal", "medico legal", "medicolegal")
                .any { containsPhrase(segment, it) }) return false
        // Orthopaedics is a separate subject; "orthopaedic surg(ery)" is not General Surgery.
        if (subject == "General Surgery" && alias in setOf("surgery", "surg") &&
            listOf("orthopedic surgery", "orthopaedic surgery", "orthopedic surg", "orthopaedic surg")
                .any { containsPhrase(segment, it) }) return false
        return true
    }

    private fun splitPath(value: String): List<String> = value.split(PATH_SEPARATOR)
        .map(String::trim).filter(String::isNotBlank)

    private fun splitTitle(value: String): List<String> = (listOf(value) + value.split(TITLE_SEPARATOR))
        .map(String::trim).filter(String::isNotBlank).distinct()

    private fun containsPhrase(haystack: String, needle: String): Boolean =
        needle.isNotBlank() && (haystack == needle || (" $haystack ").contains(" $needle "))

    private fun normalize(value: String): String = value.lowercase(Locale.ROOT)
        .replace('&', ' ')
        .replace(Regex("[^a-z0-9]+"), " ")
        .replace(Regex("\\s+"), " ")
        .trim()

    companion object {
        private const val MINIMUM_SUBJECT_EVIDENCE = 68
        private const val MIN_WINNER_MARGIN = 26
        private val PATH_SEPARATOR = Regex("[/\\\\|›>]+")
        private val TITLE_SEPARATOR = Regex("\\s*[|:]\\s*")

        private val UMBRELLA_CHILDREN = mapOf(
            "General Medicine" to setOf("Dermatology", "Psychiatry"),
            "General Surgery" to setOf("Orthopedics", "Anesthesiology", "Radiology")
        )

        private val SUBJECT_ALIASES: Map<String, List<String>> = linkedMapOf(
            "Anatomy" to listOf("anatomy", "anat", "gross anatomy", "embryology", "histology", "neuroanatomy", "anatomical sciences"),
            "Physiology" to listOf("physiology", "physio", "human physiology"),
            "Biochemistry" to listOf("biochemistry", "biochem", "biochemical sciences", "clinical biochemistry"),
            "Pharmacology" to listOf("pharmacology", "pharma", "pharm", "pharmaco", "pharmacotherapeutics"),
            "Pathology" to listOf("pathology", "patho", "histopathology", "clinical pathology", "systemic pathology", "morbid anatomy"),
            "Microbiology" to listOf("microbiology", "micro", "bacteriology", "virology", "mycology", "parasitology"),
            "Forensic Medicine" to listOf("forensic medicine", "forensic", "fmt", "forensic medicine and toxicology", "medical jurisprudence", "med legal", "medico legal", "medicolegal"),
            "Community Medicine / PSM" to listOf("community medicine", "communitymedicine", "psm", "preventive and social medicine", "social and preventive medicine", "preventive social medicine", "public health"),
            "General Medicine" to listOf("general medicine", "gen med", "medicine", "med", "internal medicine", "medicine and allied", "medicine allied", "medical and allied", "respiratory medicine", "pulmonology", "chest medicine", "tb and chest", "tb chest"),
            "Dermatology" to listOf("dermatology", "dermatological", "derm", "dvl", "dermatology venereology leprosy", "skin and venereal diseases", "venereology"),
            "Psychiatry" to listOf("psychiatry", "psychiatric", "psych", "mental health", "behavioral sciences", "behavioural sciences"),
            "Pediatrics" to listOf("pediatrics", "paediatrics", "paediatric", "pediatric", "paeds", "peds", "child health"),
            "Radiology" to listOf("radiology", "radio", "radiodiagnosis", "radio diagnosis", "radiodiagnostic", "diagnostic radiology"),
            "Anesthesiology" to listOf("anesthesiology", "anaesthesiology", "anaes", "anes", "anesthesia", "anaesthesia", "anesthetics", "anaesthetics", "anesthesia and critical care", "anaesthesia and critical care"),
            "General Surgery" to listOf("general surgery", "gen surg", "surgery", "surg", "surgical sciences", "surgery and allied", "surgery allied", "surgical"),
            "Orthopedics" to listOf("orthopedics", "orthopaedics", "orthopedic", "ortho", "orthopaedic", "orthopedic surgery", "orthopaedic surgery", "orthopedic surg", "orthopaedic surg", "trauma and orthopaedics"),
            "ENT" to listOf("ent", "otorhinolaryngology", "otolaryngology", "ear nose throat"),
            "Ophthalmology" to listOf("ophthalmology", "ophthalmic", "ophthal", "eye"),
            "Obstetrics & Gynecology" to listOf("obstetrics and gynecology", "obstetrics and gynaecology", "obstetrics", "gynecology", "gynaecology", "gynae", "obg", "obgy", "obgyn", "obs and gynae", "obs gynae")
        )
    }
}
