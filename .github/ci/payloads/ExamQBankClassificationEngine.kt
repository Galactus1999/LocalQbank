package com.localqbank.library

/**
 * Pure, bounded classifier shared by the read-only QBank projection and JVM regression tests.
 * The selected exam lane is authoritative when imported metadata has no explicit exam marker;
 * only an explicit contradictory marker excludes a row from that lane.
 */
internal class ExamQBankClassificationEngine(
    private val groupsByExam: Map<QBankExamTrack, List<ExamQBankGroup>>
) {
    private val topics: List<ExamQBankTopic> = groupsByExam.values.flatten().flatMap { it.topics }

    /**
     * Curated MBBS subject aliases derived from standard curriculum terminology.
     * These are exact phrases, not token fragments: one distinctive clinical term can
     * identify its owning subject without weakening the global ambiguity threshold.
     */
    private val mbbsSubjectAliases: Map<String, List<String>> = mapOf(
        "anatomy" to listOf("gross anatomy", "regional anatomy", "embryology", "neuroanatomy", "histology", "anatomical relations", "brachial plexus", "cranial nerve"),
        "physiology" to listOf("cardiovascular physiology", "respiratory physiology", "renal physiology", "neurophysiology", "endocrine physiology", "action potential", "nerve muscle physiology"),
        "biochemistry" to listOf("clinical biochemistry", "molecular biology", "metabolism", "inborn errors of metabolism", "urea cycle", "glycolysis", "oxidative phosphorylation"),
        "pathology" to listOf("histopathology", "cytopathology", "surgical pathology", "haematopathology", "neoplasia", "granulomatous inflammation", "amyloidosis"),
        "pharmacology" to listOf("pharmacokinetics", "pharmacodynamics", "drug interactions", "adverse drug reaction", "autonomic pharmacology", "therapeutic index"),
        "microbiology" to listOf("bacteriology", "virology", "mycology", "parasitology", "immunology", "culture sensitivity", "sterilization disinfection"),
        "forensic_medicine" to listOf("forensic pathology", "medical jurisprudence", "postmortem examination", "autopsy", "thanatology", "toxicology in forensic medicine", "age estimation"),
        "community_medicine" to listOf("epidemiology", "biostatistics", "national health programme", "primary health care", "preventive medicine", "screening programme", "demography"),
        "medicine" to listOf("internal medicine", "cardiology", "gastroenterology", "hepatology", "nephrology", "neurology", "rheumatology", "endocrinology", "infectious diseases", "clinical medicine"),
        "paediatrics" to listOf("neonatology", "newborn resuscitation", "growth and development", "developmental milestones", "paediatric nutrition", "childhood immunization", "pediatric"),
        "dermatology" to listOf("dermatoses", "dermatopathology", "venereology", "leprosy", "psoriasis", "pemphigus", "eczema", "cutaneous manifestations"),
        "psychiatry" to listOf("psychopharmacology", "psychopathology", "mental status examination", "schizophrenia", "mood disorder", "anxiety disorder", "substance use disorder"),
        "surgery" to listOf("general surgery", "gastrointestinal surgery", "hepatobiliary surgery", "acute abdomen", "surgical abdomen", "wound healing", "hernia repair", "appendicitis"),
        "orthopaedics" to listOf("orthopedic", "orthopaedic", "fracture fixation", "arthroplasty", "osteomyelitis", "bone tumour", "clubfoot", "scoliosis", "meniscal injury"),
        "ent" to listOf(
            "otorhinolaryngology", "otolaryngology", "rhinology", "otology", "laryngology", "neurotology", "audiology",
            "nasal cavity", "nasal septum", "nasal obstruction", "nasal polyposis", "nasal polyp", "paranasal sinus",
            "rhinosinusitis", "sinusitis", "rhinitis", "epistaxis", "rhinorrhea", "rhinorrhoea", "anosmia", "hyposmia",
            "septoplasty", "functional endoscopic sinus surgery", "fess", "choanal atresia", "nasopharynx", "angiofibroma",
            "otitis media", "otitis externa", "chronic suppurative otitis media", "csom", "acute suppurative otitis media",
            "asom", "otitis media with effusion", "ome", "cholesteatoma", "otosclerosis", "tympanic membrane",
            "tympanoplasty", "mastoidectomy", "myringotomy", "eustachian tube", "hearing loss", "sensorineural hearing",
            "conductive hearing", "audiogram", "tuning fork", "tinnitus", "vertigo", "meniere disease", "cochlear implant",
            "vestibular schwannoma", "facial nerve palsy", "pharyngitis", "tonsillitis", "adenoid hypertrophy",
            "adenotonsillar", "oropharynx", "hypopharynx", "larynx", "laryngitis", "vocal cord", "vocal fold",
            "hoarseness", "dysphonia", "laryngeal paralysis", "laryngoscopy", "stridor", "tracheostomy",
            "deep neck space infection", "salivary gland", "head and neck cancer", "neck dissection", "dysphagia"
        ),
        "ophthalmology" to listOf("ophthalmic", "ophthalmoscopy", "retinopathy", "glaucoma", "cataract", "uveitis", "corneal ulcer", "visual acuity"),
        "obgyn" to listOf("obstetrics", "gynaecology", "gynecology", "antenatal", "intrapartum", "puerperium", "labour room", "partograph", "menstrual disorder", "infertility"),
        "anaesthesia" to listOf("anesthesiology", "anaesthesiology", "general anaesthesia", "regional anaesthesia", "spinal anaesthesia", "epidural anaesthesia", "airway management", "neuromuscular blockade"),
        "radiodiagnosis" to listOf("radiology", "radiodiagnosis", "computed tomography", "magnetic resonance imaging", "ultrasonography", "mammography", "radiographic signs", "image guided intervention")
    )

    private data class GroupEvidence(val group: ExamQBankGroup, val terms: List<Pair<String, Int>>)

    private val keywordNodeFrequencyByGroup: Map<Pair<QBankExamTrack, String>, Map<String, Int>> by lazy(LazyThreadSafetyMode.PUBLICATION) {
        val counts = HashMap<Pair<QBankExamTrack, String>, MutableMap<String, Int>>()
        topics.forEach { node ->
            node.keywords.map(ExamQBankDistributionRepository::normalize).filter { it.length >= 2 }.distinct().forEach { keyword ->
                val bucket = counts.getOrPut(node.exam to node.groupId) { HashMap() }
                bucket[keyword] = (bucket[keyword] ?: 0) + 1
            }
        }
        counts.mapValues { it.value.toMap() }
    }

    private val groupEvidenceByExam: Map<QBankExamTrack, List<GroupEvidence>> by lazy(LazyThreadSafetyMode.PUBLICATION) {
        groupsByExam.mapValues { (exam, examGroups) -> examGroups.map { group ->
            val weights = LinkedHashMap<String, Int>()
            fun add(term: String, weight: Int) {
                val normalized = ExamQBankDistributionRepository.normalize(term)
                if (normalized.length >= 3) weights[normalized] = maxOf(weights[normalized] ?: 0, weight)
            }
            // Group/course labels outrank generic feeder or child-topic terms.
            add(group.id.replace('_', ' '), 110)
            add(group.name, 140)
            val feeder = ExamQBankDistributionRepository.normalize(group.feederSpecialty)
            if (feeder.isNotBlank() && !listOf("session specific", "institute", "verify current", "not applicable").any { feeder.contains(it) }) {
                add(group.feederSpecialty, 70)
            }
            group.courses.forEach { add(it, 130) }
            // The current INI-SS source cross-lists the combined MCh Head-Neck Surgery
            // and Oncology course in two neighbouring families. The official course title
            // explicitly includes Oncology, so use that full phrase as the family discriminator.
            if (group.id == "head_neck_oncology") add("head neck surgery oncology", 270)
            if (exam == QBankExamTrack.NEET_PG || exam == QBankExamTrack.INI_CET) {
                mbbsSubjectAliases[group.id].orEmpty().forEach { add(it, 54) }
            }
            group.topics.forEach { node ->
                add(node.topic, 42)
                add(node.subtopic, 52)
                node.keywords.forEach { add(it, 14) }
            }
            GroupEvidence(group, weights.entries.map { it.key to it.value }.sortedByDescending { it.second })
        } }
    }

    private data class GroupMatcherIndex(
        val entries: List<GroupEvidence>,
        val postings: Map<String, List<GroupEvidence>>,
        val maxPhraseWords: Int
    )

    private val groupMatcherByExam: Map<QBankExamTrack, GroupMatcherIndex> by lazy(LazyThreadSafetyMode.PUBLICATION) {
        groupEvidenceByExam.mapValues { (_, entries) ->
            val postings = LinkedHashMap<String, MutableList<GroupEvidence>>()
            entries.forEach { evidence ->
                evidence.terms.forEach { (phrase, _) ->
                    postings.getOrPut(phrase) { mutableListOf() }.add(evidence)
                }
            }
            val maxWords = entries.asSequence().flatMap { it.terms.asSequence() }
                .map { it.first.count { c -> c == ' ' } + 1 }.maxOrNull() ?: 1
            GroupMatcherIndex(entries, postings.mapValues { it.value.toList() }, maxWords)
        }
    }

    fun isCompatibleTrack(exam: QBankExamTrack, text: String): Boolean {
        val hay = ExamQBankDistributionRepository.normalize(text)
        val hasNeetPgMarker = phrase(hay, "neet pg") || phrase(hay, "neetpg")
        val hasIniCetMarker = phrase(hay, "ini cet") || phrase(hay, "inicet")
        val hasBothMbbsMarkers = hasNeetPgMarker && hasIniCetMarker
        val hasNeetSsMarker = phrase(hay, "neet ss") || phrase(hay, "neetss") || phrase(hay, "nbems")
        val hasIniSsMarker = phrase(hay, "ini ss") || phrase(hay, "iniss")
        return when (exam) {
            QBankExamTrack.NEET_PG -> (!hasIniCetMarker || hasBothMbbsMarkers) && !hasNeetSsMarker && !hasIniSsMarker
            QBankExamTrack.INI_CET -> (!hasNeetPgMarker || hasBothMbbsMarkers) && !hasNeetSsMarker && !hasIniSsMarker
            QBankExamTrack.NEET_SS -> !hasNeetPgMarker && !hasIniCetMarker && !hasIniSsMarker
            QBankExamTrack.INI_SS -> !hasNeetPgMarker && !hasIniCetMarker && !hasNeetSsMarker
        }
    }

    fun classify(
        exam: QBankExamTrack,
        text: String,
        limit: Int = 1,
        requireSubtopicEvidence: Boolean = false,
        groupId: String? = null
    ): List<ExamQBankMatch> {
        val hay = ExamQBankDistributionRepository.normalize(text)
        if (hay.length < 2) return emptyList()
        val ranked = topics.asSequence()
            .filter { it.exam == exam && (groupId == null || it.groupId == groupId) }
            .mapNotNull { node ->
                val topicHit = phrase(hay, ExamQBankDistributionRepository.normalize(node.topic))
                val subtopicHit = phrase(hay, ExamQBankDistributionRepository.normalize(node.subtopic))
                val keywordHits = node.keywords.map(ExamQBankDistributionRepository::normalize)
                    .filter { it.length >= 2 }.distinct().filter { phrase(hay, it) }
                val frequency = keywordNodeFrequencyByGroup[exam to node.groupId].orEmpty()
                val distinctiveKeywordHits = keywordHits.filter { keyword ->
                    val raw = node.keywords.firstOrNull { ExamQBankDistributionRepository.normalize(it) == keyword }.orEmpty()
                    val letters = raw.filter(Char::isLetter)
                    val shortClinicalAcronym = letters.length in 2..4 && letters.all(Char::isUpperCase)
                    (keyword.length >= 3 || shortClinicalAcronym) && frequency[keyword] == 1
                }
                val enoughKeywordEvidence = distinctiveKeywordHits.isNotEmpty() || keywordHits.size >= 2
                // A single keyword is accepted only when it uniquely identifies one child node
                // inside the selected specialty. Broad terms cannot fan out across subtopics.
                if (requireSubtopicEvidence && !subtopicHit && !enoughKeywordEvidence) return@mapNotNull null
                if (!topicHit && !subtopicHit && !enoughKeywordEvidence) return@mapNotNull null
                val genericKeywordHits = keywordHits.filterNot { it in distinctiveKeywordHits }
                val score = (if (subtopicHit) 140 else 0) +
                    (if (topicHit) 90 else 0) +
                    distinctiveKeywordHits.sumOf { 72 + it.split(' ').size.coerceAtMost(4) * 5 } +
                    genericKeywordHits.sumOf { 18 + it.split(' ').size.coerceAtMost(4) * 4 }
                ExamQBankMatch(node, score)
            }
            .sortedWith(compareByDescending<ExamQBankMatch> { it.score }.thenBy { it.topic.path })
            .distinctBy { Triple(it.topic.groupId, it.topic.topic, it.topic.subtopic) }
            .toList()
        val best = ranked.firstOrNull() ?: return emptyList()
        val competingGroup = ranked.firstOrNull { it.topic.groupId != best.topic.groupId }
        if (groupId == null && competingGroup != null && best.score - competingGroup.score < 24) return emptyList()
        return ranked.take(limit.coerceIn(1, 10))
    }

    private fun rankedGroups(exam: QBankExamTrack, hay: String): List<Pair<ExamQBankGroup, Int>> {
        val index = groupMatcherByExam[exam] ?: return emptyList()
        val phrases = phraseSet(hay, index.maxPhraseWords)
        val candidates = LinkedHashSet<GroupEvidence>()
        phrases.forEach { phrase -> index.postings[phrase]?.let(candidates::addAll) }
        return index.entries.asSequence().filter { it in candidates }.mapNotNull { evidence ->
            val score = evidence.terms.asSequence()
                .filter { (term, _) -> term in phrases }
                .take(5)
                .sumOf { it.second }
            if (score < 28) null else evidence.group to score
        }.sortedWith(compareByDescending<Pair<ExamQBankGroup, Int>> { it.second }.thenBy { it.first.name }).toList()
    }

    fun classifyGroup(exam: QBankExamTrack, text: String): ExamQBankGroupMatch? {
        val hay = ExamQBankDistributionRepository.normalize(text)
        if (hay.length < 3 || !isCompatibleTrack(exam, hay)) return null
        val hasNeetSsMarker = phrase(hay, "neet ss") || phrase(hay, "neetss") || phrase(hay, "nbems")
        val hasIniSsMarker = phrase(hay, "ini ss") || phrase(hay, "iniss")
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
        // The user-selected exam lane is the context for unmarked imports. Comparing the same
        // specialty against the other exam's catalog incorrectly rejects legitimate matches.
        if (adjustedScore < 28) return null
        return ExamQBankGroupMatch(first.first, adjustedScore, margin)
    }

    private fun phrase(hay: String, term: String): Boolean =
        ExamQBankDistributionRepository.containsPhrase(hay, term)
}
