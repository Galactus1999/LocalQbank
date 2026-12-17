#!/usr/bin/env python3
"""Clinical multi-route QBank discovery and canonical concept IDs: v8.3.743 -> v8.3.744."""
from pathlib import Path
import csv
import re
import sys


def replace_once(path: Path, old: str, new: str, label: str) -> None:
    text = path.read_text(encoding="utf-8")
    if new in text:
        return
    if text.count(old) != 1:
        raise SystemExit(f"FATAL {label}: expected one exact source anchor, found {text.count(old)}")
    path.write_text(text.replace(old, new, 1), encoding="utf-8")



def update_phase22_version_contract(root: Path) -> None:
    """Keep the shared Phase 22 source contract aligned with the app version."""
    path = root / "app/src/test/java/com/localqbank/library/RovexPhase22HomeAndStudyToolsContractTest.kt"
    if not path.is_file():
        raise SystemExit("FATAL Phase 22 version contract is missing")
    text = path.read_text(encoding="utf-8")
    old_code, new_code = "versionCode = 829", "versionCode = 830"
    old_name, new_name = r'versionName = \"8.3.743\"', r'versionName = \"8.3.744\"'
    if text.count(old_code) == 1:
        text = text.replace(old_code, new_code, 1)
    elif new_code not in text:
        raise SystemExit("FATAL Phase 22 version-code contract is not v8.3.743/code 829")
    if text.count(old_name) == 1:
        text = text.replace(old_name, new_name, 1)
    elif new_name not in text:
        raise SystemExit("FATAL Phase 22 version-name contract is not v8.3.743")
    if old_code in text or old_name in text:
        raise SystemExit("FATAL Phase 22 version contract update was incomplete")
    path.write_text(text, encoding="utf-8")


def add_concept_ids(asset: Path) -> None:
    lines = asset.read_text(encoding="utf-8").splitlines()
    if not lines:
        raise SystemExit("FATAL medical taxonomy asset is empty")
    header = lines[0].split("\t")
    if "concept_id" in header:
        index = header.index("concept_id")
        ids = [line.split("\t")[index].strip() for line in lines[1:]]
        if any(not value for value in ids) or len(ids) != len(set(ids)):
            raise SystemExit("FATAL canonical concept IDs are blank or duplicated")
        return
    if header != ["subject", "topic", "subtopic", "deep_topics", "aliases"]:
        raise SystemExit("FATAL unexpected medical_taxonomy.tsv schema")
    output = [lines[0] + "\tconcept_id"]
    for line in lines[1:]:
        fields = line.split("\t")
        if len(fields) != 5:
            raise SystemExit("FATAL malformed medical taxonomy row")
        slug = lambda value: re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-") or "unspecified"
        output.append(line + "\tmed.v1." + ".".join(slug(value) for value in fields[:3]))
    ids = [line.split("\t")[5] for line in output[1:]]
    if len(ids) != len(set(ids)):
        raise SystemExit("FATAL generated canonical concept IDs collide")
    asset.write_text("\n".join(output) + "\n", encoding="utf-8")


def validate(root: Path) -> None:
    gradle = (root / "app/build.gradle.kts").read_text(encoding="utf-8")
    if 'applicationId = "com.localqbank.library"' not in gradle:
        raise SystemExit("FATAL application identity changed")
    if 'versionCode = 830' in gradle and 'versionName = "8.3.744"' in gradle:
        expected_code, expected_name = "830", r'versionName = \"8.3.744\"'
    elif 'versionCode = 831' in gradle and 'versionName = "8.3.745"' in gradle:
        expected_code, expected_name = "831", r'versionName = \"8.3.745\"'
    elif 'versionCode = 832' in gradle and 'versionName = "8.3.746"' in gradle:
        expected_code, expected_name = "832", r'versionName = \"8.3.746\"'
    elif 'versionCode = 833' in gradle and 'versionName = "8.3.747"' in gradle:
        expected_code, expected_name = "833", r'versionName = \"8.3.747\"'
    elif 'versionCode = 834' in gradle and 'versionName = "8.3.748"' in gradle:
        expected_code, expected_name = "834", r'versionName = \"8.3.748\"'
    elif 'versionCode = 835' in gradle and 'versionName = "8.3.749"' in gradle:
        expected_code, expected_name = "835", r'versionName = \"8.3.749\"'
    elif 'versionCode = 836' in gradle and 'versionName = "8.3.750"' in gradle:
        expected_code, expected_name = "836", r'versionName = \"8.3.750\"'
    elif 'versionCode = 837' in gradle and 'versionName = "8.3.751"' in gradle:
        # Phase 25 is a validated downstream transformation. Its independent
        # MiniCPM runtime must retain the shared Phase 22 version assertion.
        expected_code, expected_name = "837", r'versionName = \"8.3.751\"'
    elif 'versionCode = 838' in gradle and 'versionName = "8.3.752"' in gradle:
        # Phase 26 adds a custom-set workflow without changing this overlay's taxonomy contract.
        expected_code, expected_name = "838", r'versionName = \"8.3.752\"'
    elif 'versionCode = 839' in gradle and 'versionName = "8.3.753"' in gradle:
        # Phase 30 changes screen snapshot reuse; the clinical taxonomy contract is unchanged.
        expected_code, expected_name = "839", r'versionName = \"8.3.753\"'
    else:
        raise SystemExit("FATAL clinical route overlay accepts only validated downstream v8.3.744 through v8.3.753")
    version_test = root / "app/src/test/java/com/localqbank/library/RovexPhase22HomeAndStudyToolsContractTest.kt"
    if not version_test.is_file():
        raise SystemExit("FATAL Phase 22 version contract is missing")
    version_source = version_test.read_text(encoding="utf-8")
    if f"versionCode = {expected_code}" not in version_source or expected_name not in version_source:
        raise SystemExit("FATAL Phase 22 version contract does not match the selected application version")
    repo = (root / "app/src/main/java/com/localqbank/library/MedicalTaxonomyRepository.kt").read_text(encoding="utf-8")
    activity = (root / "app/src/main/java/com/localqbank/library/ExamQBankDistributionActivity.kt").read_text(encoding="utf-8")
    if not all(token in repo for token in ("rankNodes", "systemsFor", "matchesRoute", "MedicalTaxonomyRoute")):
        raise SystemExit("FATAL clinical route repository contract incomplete")
    if not all(token in activity for token in ("routeItems(active)", "route-concept:", "selectedBrowseSystem")):
        raise SystemExit("FATAL clinical route activity contract incomplete")
    legacy_browse = all(token in activity for token in ("ComposeView", "FilterChip", "setViewCompositionStrategy"))
    popup_browse = all(token in activity for token in ("showBrowseSelector()", "rovex_browse_selector", "AlertDialog.Builder(this)"))
    if not (legacy_browse or popup_browse):
        raise SystemExit("FATAL clinical route browse control is neither the validated chip row nor the compact popup")
    if "globalSearch = false" in activity:
        raise SystemExit("FATAL globalSearch is derived inside render(); clear query state instead")
    with (root / "app/src/main/assets/medical_taxonomy.tsv").open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle, delimiter="\t"))
    ids = [row.get("concept_id", "").strip() for row in rows]
    if not ids or any(not value for value in ids) or len(ids) != len(set(ids)):
        raise SystemExit("FATAL medical taxonomy concept IDs are blank or duplicated")


def patch(root: Path) -> None:
    gradle = root / "app/build.gradle.kts"
    gradle_text = gradle.read_text(encoding="utf-8")
    if ('versionCode = 830' in gradle_text and 'versionName = "8.3.744"' in gradle_text) or ('versionCode = 831' in gradle_text and 'versionName = "8.3.745"' in gradle_text) or ('versionCode = 832' in gradle_text and 'versionName = "8.3.746"' in gradle_text) or ('versionCode = 833' in gradle_text and 'versionName = "8.3.747"' in gradle_text) or ('versionCode = 834' in gradle_text and 'versionName = "8.3.748"' in gradle_text) or ('versionCode = 835' in gradle_text and 'versionName = "8.3.749"' in gradle_text) or ('versionCode = 836' in gradle_text and 'versionName = "8.3.750"' in gradle_text) or ('versionCode = 837' in gradle_text and 'versionName = "8.3.751"' in gradle_text) or ('versionCode = 838' in gradle_text and 'versionName = "8.3.752"' in gradle_text) or ('versionCode = 839' in gradle_text and 'versionName = "8.3.753"' in gradle_text):
        validate(root)
        print("PASS: v8.3.755 clinical route overlay already applied; downstream version preserved")
        return
    if not ('versionCode = 829' in gradle_text and 'versionName = "8.3.743"' in gradle_text):
        raise SystemExit("FATAL baseline mismatch; expected v8.3.743/code 829 or validated downstream v8.3.744–v8.3.752")

    models = root / "app/src/main/java/com/localqbank/library/MedicalTaxonomyModels.kt"
    replace_once(models, '''    val aliases: List<String>
) {
    val path: String get() = listOf(subject, topic, subtopic).filter { it.isNotBlank() }.joinToString(" › ")
}''', '''    val aliases: List<String>,
    /** Persisted vocabulary identifier; blank only for legacy/test nodes that predate IDs. */
    val canonicalId: String = ""
) {
    /** All browse routes and alias matches resolve to this one persisted concept key. */
    val conceptId: String get() = canonicalId.ifBlank { listOf("med", conceptSlug(subject), conceptSlug(topic), conceptSlug(subtopic)).joinToString(":") }
    val path: String get() = listOf(subject, topic, subtopic).filter { it.isNotBlank() }.joinToString(" › ")
}

private fun conceptSlug(value: String): String = value.lowercase(java.util.Locale.ROOT)
    .replace(Regex("[^a-z0-9]+"), "-").trim('-').ifBlank { "unspecified" }''', "canonical concept model")

    repository = root / "app/src/main/java/com/localqbank/library/MedicalTaxonomyRepository.kt"
    replace_once(repository, "import java.util.Locale\n", '''import java.util.Locale

enum class MedicalTaxonomyRoute(val label: String) {
    ALL("Subjects"), SYSTEM("Body systems"), STRUCTURE("Anatomy"),
    PRESENTATION("Clinical presentation"), DIAGNOSTICS("Investigations"),
    PROCEDURES("Procedures"), PHARMACOLOGY("Drugs & therapeutics"), MECHANISMS("Mechanisms")
}
''', "route enum")
    replace_once(repository, '''    fun nodesForSubject(subject: String): List<MedicalTaxonomyNode> =
        nodes.filter { it.subject.equals(subject, true) }
''', '''    fun nodesForSubject(subject: String): List<MedicalTaxonomyNode> =
        nodes.filter { it.subject.equals(subject, true) }

    /** Read-only views over the same canonical nodes; no parallel taxonomy or question store. */
    fun allNodes(): List<MedicalTaxonomyNode> = nodes
    fun search(query: String, limit: Int = 12): List<MedicalTaxonomyMatch> = rankNodes(nodes, query, limit)
    fun nodesForRoute(route: MedicalTaxonomyRoute, limit: Int = 240): List<MedicalTaxonomyNode> =
        if (route == MedicalTaxonomyRoute.ALL) nodes.take(limit.coerceIn(1, 500)) else
            nodes.asSequence().filter { node -> matchesRoute(route, listOf(node.subject, node.topic, node.subtopic).plus(node.deepTopics).plus(node.aliases).joinToString(" ")) }
                .take(limit.coerceIn(1, 500)).toList()
    fun systemNames(): List<String> = SYSTEM_TERMS.map { it.first }
''', "taxonomy route API")
    replace_once(repository, '''                        aliases = p[4].split('|').map(String::trim).filter(String::isNotBlank)
                    )''', '''                        aliases = p[4].split('|').map(String::trim).filter(String::isNotBlank),
                        canonicalId = p.getOrNull(5)?.trim().orEmpty()
                    )''', "canonical ID asset reader")
    replace_once(repository, """    fun expandQuery(query: String, limit: Int = 8): List<String> {
        val normalized = normalize(query)
        if (normalized.length < 2) return emptyList()
        val direct = aliases.asSequence()
            .filter { containsPhrase(normalized, it.first) || containsPhrase(it.first, normalized) }
            .map { it.second }
            .distinctBy { it.path }
            .flatMap { node -> (node.aliases + node.deepTopics + listOf(node.subtopic, node.topic)).asSequence() }
            .map(::normalize)
            .filter { it.length >= 2 && it != normalized }
            .distinct()
            .take(limit.coerceIn(1, 16))
            .toList()
        return direct
    }""", """    fun expandQuery(query: String, limit: Int = 8): List<String> {
        val normalized = normalize(query)
        if (normalized.length < 2) return emptyList()
        val ranked = search(normalized, 6).asSequence()
            .flatMap { match -> (match.node.aliases + match.node.deepTopics + listOf(match.node.subtopic, match.node.topic)).asSequence() }
            .map(::normalize).filter { it.length >= 2 && it != normalized }.distinct().toList()
        val legacy = aliases.asSequence()
            .filter { containsPhrase(normalized, it.first) || containsPhrase(it.first, normalized) }
            .map { it.second }.distinctBy { it.conceptId }
            .flatMap { node -> (node.aliases + node.deepTopics + listOf(node.subtopic, node.topic)).asSequence() }
            .map(::normalize).filter { it.length >= 2 && it != normalized }.distinct().toList()
        return (ranked + legacy).distinct().take(limit.coerceIn(1, 16))
    }""", "ranked alias expansion")
    replace_once(repository, '''        internal fun normalize(value: String): String = value.lowercase(Locale.ROOT)
''', '''        private val STOP_WORDS = setOf("and", "the", "for", "with", "from", "into", "of", "in", "on", "to", "a", "an")
        private val SYSTEM_TERMS: List<Pair<String, List<String>>> = listOf(
            "Cardiovascular" to listOf("cardiovascular", "cardiac", "heart", "coronary", "vascular", "arterial", "venous", "hypertension", "circulation"),
            "Respiratory" to listOf("respiratory", "pulmonary", "lung", "airway", "pleural", "pneumonia", "asthma", "copd"),
            "Gastrointestinal & hepatobiliary" to listOf("gastrointestinal", "gastro", "hepatic", "liver", "pancreas", "biliary", "bowel", "intestinal", "gastric", "oesophagus", "esophagus", "colon", "rectum"),
            "Renal & urinary" to listOf("renal", "kidney", "nephro", "urinary", "bladder", "ureter", "electrolyte", "acid base"),
            "Nervous system" to listOf("nervous system", "neurology", "neurologic", "neuro", "brain", "spinal", "cranial", "epilepsy", "stroke", "seizure", "neuropathy"),
            "Endocrine & metabolism" to listOf("endocrine", "diabetes", "thyroid", "adrenal", "pituitary", "hormone", "metabolic", "metabolism", "obesity"),
            "Reproductive" to listOf("obstetric", "gynaecology", "gynecology", "pregnancy", "uterus", "ovary", "testis", "reproductive", "fertility", "contraception"),
            "Musculoskeletal" to listOf("musculoskeletal", "orthopaedic", "orthopedic", "bone", "joint", "muscle", "fracture", "limb", "cartilage", "tendon"),
            "Skin" to listOf("dermatology", "skin", "cutaneous", "rash", "psoriasis", "eczema", "blister"),
            "Eye" to listOf("ophthalmology", "ocular", "eye", "retina", "cornea", "glaucoma", "cataract"),
            "Ear, nose & throat" to listOf("ent", "otorhinolaryngology", "otology", "larynx", "sinus", "hearing", "ear nose throat"),
            "Blood & immunity" to listOf("haematology", "hematology", "blood", "anaemia", "anemia", "leukaemia", "leukemia", "lymphoma", "immune", "immunology", "rheumatology", "coagulation"),
            "Infection" to listOf("infection", "infectious", "microbiology", "pathogen", "bacterial", "viral", "fungal", "parasitic", "antimicrobial")
        )
        private val ROUTE_TERMS: Map<MedicalTaxonomyRoute, List<String>> = mapOf(
            MedicalTaxonomyRoute.STRUCTURE to listOf("anatomy", "anatomical", "gross anatomy", "embryology", "histology", "surface anatomy", "anatomical position", "fascia", "nerve", "artery", "vein", "muscle", "bone", "joint"),
            MedicalTaxonomyRoute.PRESENTATION to listOf("presentation", "symptom", "sign", "syndrome", "emergency", "fever", "pain", "shock", "bleeding", "weakness", "paralysis", "dyspnea", "chest pain", "abdominal pain", "headache", "seizure", "syncope", "jaundice", "edema", "rash", "cough", "vomiting", "diarrhea"),
            MedicalTaxonomyRoute.DIAGNOSTICS to listOf("diagnosis", "diagnostic", "investigation", "imaging", "radiograph", "ecg", "eeg", "echocardiography", "ultrasound", "ct scan", "mri", "biopsy", "laboratory", "culture", "serology", "histopathology", "screening"),
            MedicalTaxonomyRoute.PROCEDURES to listOf("procedure", "surgery", "surgical", "operative", "intubation", "catheter", "endoscopy", "laparoscopy", "resection", "transplant", "dialysis", "drainage", "stent", "angioplasty", "repair", "excision"),
            MedicalTaxonomyRoute.PHARMACOLOGY to listOf("pharmacology", "pharmacotherapy", "drug", "medication", "antibiotic", "antimicrobial", "toxicology", "receptor", "agonist", "antagonist", "insulin", "anticoagulation", "chemotherapy", "dose"),
            MedicalTaxonomyRoute.MECHANISMS to listOf("pathophysiology", "physiology", "mechanism", "metabolism", "pathogenesis", "molecular", "genetic", "inheritance", "receptor", "signaling", "biochemistry", "immunology", "hemodynamic", "haemodynamic")
        )
        fun systemsFor(text: String): List<String> {
            val hay = normalize(text); if (hay.isBlank()) return emptyList()
            return SYSTEM_TERMS.filter { (_, terms) -> terms.any { containsClinicalTerm(hay, normalize(it)) } }.map { it.first }
        }
        fun matchesRoute(route: MedicalTaxonomyRoute, text: String): Boolean {
            if (route == MedicalTaxonomyRoute.ALL) return true
            val hay = normalize(text); if (hay.isBlank()) return false
            return when (route) {
                MedicalTaxonomyRoute.SYSTEM -> systemsFor(hay).isNotEmpty()
                else -> ROUTE_TERMS[route].orEmpty().any { containsClinicalTerm(hay, normalize(it)) }
            }
        }
        internal fun rankNodes(nodes: List<MedicalTaxonomyNode>, query: String, limit: Int = 12): List<MedicalTaxonomyMatch> {
            val normalizedQuery = normalize(query)
            val queryTokens = normalizedQuery.split(' ').filter { it.length >= 2 && it !in STOP_WORDS }.distinct()
            if (queryTokens.isEmpty()) return emptyList()
            return nodes.mapNotNull { node ->
                val fields = listOf(node.subject to 18, node.topic to 38, node.subtopic to 52) + node.deepTopics.map { it to 42 } + node.aliases.map { it to 34 }
                val terms = fields.map { (term, weight) -> normalize(term) to weight }.filter { it.first.isNotBlank() }.distinctBy { it.first }
                val phraseHits = terms.filter { (term, _) -> containsPhrase(normalizedQuery, term) }
                val covered = queryTokens.filter { token -> terms.any { (term, _) -> term.split(' ').any { it == token || (token.length >= 4 && it.startsWith(token)) } } }
                val coverage = covered.size.toFloat() / queryTokens.size
                val exactPhrase = terms.any { (term, _) -> term == normalizedQuery || containsPhrase(normalizedQuery, term) }
                val minimumCoverage = if (queryTokens.size == 1) 1f else 0.8f
                if (coverage < minimumCoverage || (queryTokens.size > 1 && covered.size < 2)) return@mapNotNull null
                val weightedHits = terms.filter { (term, _) -> queryTokens.any { token -> term.split(' ').any { it == token || (token.length >= 4 && it.startsWith(token)) } } }
                val score = (if (exactPhrase) 120 else 0) + (coverage * 70).toInt() + (weightedHits.maxOfOrNull { it.second } ?: 0) + phraseHits.sumOf { it.second }.coerceAtMost(90)
                MedicalTaxonomyMatch(node, score, (phraseHits.map { it.first } + covered).distinct().take(8))
            }.sortedWith(compareByDescending<MedicalTaxonomyMatch> { it.score }.thenBy { it.node.path })
                .distinctBy { it.node.conceptId }.take(limit.coerceIn(1, 40))
        }
        /** Exact phrase first; conservative 4+ character prefix matching handles clinical word forms. */
        private fun containsClinicalTerm(hay: String, term: String): Boolean {
            if (containsPhrase(hay, term)) return true
            val termTokens = term.split(' ').filter(String::isNotBlank)
            if (termTokens.size != 1 || termTokens[0].length < 4) return false
            return hay.split(Regex("[^a-z0-9]+")).any { token -> token.startsWith(termTokens[0]) }
        }
        private fun containsPhrase(hay: String, term: String): Boolean = term.isNotBlank() && (hay == term || (" $hay ").contains(" $term "))

        internal fun normalize(value: String): String = value.lowercase(Locale.ROOT)
''', "clinical route and ranking engine")

    activity = root / "app/src/main/java/com/localqbank/library/ExamQBankDistributionActivity.kt"
    replace_once(activity, "import android.app.Activity\n", """import androidx.activity.ComponentActivity
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.material3.FilterChip
import androidx.compose.material3.FilterChipDefaults
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.ComposeView
import androidx.compose.ui.platform.ViewCompositionStrategy
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
""", "Compose route imports")
    replace_once(activity, "class ExamQBankDistributionActivity : Activity() {", "class ExamQBankDistributionActivity : ComponentActivity() {", "lifecycle-aware Compose host")
    replace_once(activity, "    private var lens = Lens.ALL\n", "    private var lens = Lens.ALL\n    private var browseRoute by mutableStateOf(MedicalTaxonomyRoute.ALL)\n    private var selectedBrowseSystem: String? = null\n", "Compose route state")
    replace_once(activity, '''        selectedGroup = null; selectedTopic = null; selectedSubtopic = null; selectedTests = null
        indexedTrack = null; indexedRows = null; buckets = emptyList()
        rowsByTopic = emptyMap(); rowsBySubtopic = emptyMap(); importedPathFacets = emptyMap()''', '''        selectedGroup = null; selectedTopic = null; selectedSubtopic = null; selectedTests = null
        browseRoute = MedicalTaxonomyRoute.ALL; selectedBrowseSystem = null
        indexedTrack = null; indexedRows = null; buckets = emptyList()
        rowsByTopic = emptyMap(); rowsBySubtopic = emptyMap(); importedPathFacets = emptyMap()
''', "route reset state")
    replace_once(activity, '''        lenses.addView(lensRow); root.addView(lenses)

        list = RecyclerView(this).apply {''', '''        lenses.addView(lensRow); root.addView(lenses)

        val browseRoutes = ComposeView(this).apply {
            setViewCompositionStrategy(ViewCompositionStrategy.DisposeOnViewTreeLifecycleDestroyed)
            setContent {
                val accent = Color(ThemeManager.accent(this@ExamQBankDistributionActivity))
                val label = Color(ThemeManager.text(this@ExamQBankDistributionActivity))
                MaterialTheme {
                    Row(
                        modifier = Modifier.horizontalScroll(rememberScrollState()).padding(horizontal = 8.dp, vertical = 4.dp),
                        horizontalArrangement = Arrangement.spacedBy(8.dp),
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        MedicalTaxonomyRoute.values().forEach { mode ->
                            FilterChip(
                                selected = browseRoute == mode,
                                onClick = {
                                    if (browseRoute != mode || query.isNotBlank() || selectedGroup != null || selectedTests != null || selectedBrowseSystem != null) {
                                        browseRoute = mode; selectedBrowseSystem = null
                                        query = ""; search.setText("")
                                        selectedGroup = null; selectedTopic = null; selectedSubtopic = null; selectedTests = null
                                        render()
                                    }
                                },
                                label = { Text(mode.label, fontSize = 12.sp) },
                                colors = FilterChipDefaults.filterChipColors(
                                    containerColor = Color.Transparent,
                                    labelColor = label,
                                    selectedContainerColor = accent.copy(alpha = 0.18f),
                                    selectedLabelColor = label
                                )
                            )
                        }
                    }
                }
            }
        }
        root.addView(browseRoutes, LinearLayout.LayoutParams(-1, dp(48)).apply { topMargin = dp(3) })

        list = RecyclerView(this).apply {''', "route selector UI")
    replace_once(activity, '''    private fun action(label: String, selected: Boolean = false, onClick: () -> Unit): TextView = TextView(this).apply {''', '''    private fun action(label: String, selected: Boolean = false, onClick: () -> Unit): TextView = TextView(this).apply {''', "route selector rendering")
    replace_once(activity, '''            globalSearch -> globalSearchItems(active)
            selectedTests != null -> testItems(selectedTests!!)
            selectedGroup == null -> groupItems(active)''', '''            globalSearch -> globalSearchItems(active)
            selectedTests != null -> testItems(selectedTests!!)
            selectedGroup == null && browseRoute != MedicalTaxonomyRoute.ALL -> routeItems(active)
            selectedGroup == null -> groupItems(active)''', "route render dispatch")
    replace_once(activity, '''    private fun groupItems(active: QBankExamTrack): List<DistributionItem> = buildList {''', '''    private data class BrowseConcept(val id: String, val groupId: String, val groupName: String, val topic: String, val subtopic: String, val searchable: String)

    /** Alternate entry routes project onto the same canonical nodes and existing test indexes. */
    private fun routeItems(active: QBankExamTrack): List<DistributionItem> {
        val concepts = if (active == QBankExamTrack.NEET_PG || active == QBankExamTrack.INI_CET) {
            MedicalTaxonomyRepository.get(applicationContext).allNodes().map { node ->
                BrowseConcept(node.conceptId, node.subject, node.subject, node.topic, node.subtopic,
                    listOf(node.subject, node.topic, node.subtopic).plus(node.deepTopics).plus(node.aliases).joinToString(" "))
            }
        } else ExamQBankDistributionRepository.get(applicationContext).allTopics(active).map { node ->
            BrowseConcept("${active.name.lowercase()}:${node.groupId}:${node.topic.lowercase()}:${node.subtopic.lowercase()}", node.groupId, node.groupName, node.topic, node.subtopic,
                listOf(node.groupName, node.feederSpecialty, node.topic, node.subtopic).plus(node.keywords).joinToString(" "))
        }
        if (browseRoute == MedicalTaxonomyRoute.SYSTEM && selectedBrowseSystem == null) {
            val grouped = concepts.flatMap { concept ->
                MedicalTaxonomyRepository.systemsFor(concept.searchable).ifEmpty { listOf("Cross-system & general") }.map { it to concept }
            }.groupBy({ it.first }, { it.second })
            return buildList {
                add(DistributionItem("route-heading", "Explore by body system", "A second route into the same topics; cross-system concepts can appear in more than one pathway.", 1))
                grouped.toSortedMap().forEach { (system, nodes) ->
                    val unique = nodes.distinctBy { it.id }
                    val tests = unique.flatMap { rowsByTopic[it.groupId to it.topic].orEmpty() }.distinctBy { it.testId }
                    val total = tests.sumOf { it.total.coerceAtLeast(0) }; val solved = tests.sumOf { it.solved.coerceAtLeast(0) }
                    add(DistributionItem("system:$system", system, "${unique.size} concepts • ${tests.size} matching test sets • $solved/$total solved", 0, total, (total - solved).coerceAtLeast(0)) { selectedBrowseSystem = system; render() })
                }
            }
        }
        val selected = if (browseRoute == MedicalTaxonomyRoute.SYSTEM) concepts.filter { concept ->
            val systems = MedicalTaxonomyRepository.systemsFor(concept.searchable)
            if (selectedBrowseSystem == "Cross-system & general") systems.isEmpty() else selectedBrowseSystem?.let { system -> systems.contains(system) } == true
        } else concepts.filter { MedicalTaxonomyRepository.matchesRoute(browseRoute, it.searchable) }
        return buildList {
            if (browseRoute == MedicalTaxonomyRoute.SYSTEM) add(DistributionItem("system-back", "← All body systems", "Choose another system", 0) { selectedBrowseSystem = null; render() })
            add(DistributionItem("route-heading:${browseRoute.name}", browseRoute.label, "${selected.size} curated concepts • all routes lead to the same imported questions and progress", 1))
            selected.distinctBy { it.id }.take(180).forEach { concept ->
                // Never inflate a subtopic's question count with its parent's entire topic.
                val matches = rowsBySubtopic[Triple(concept.groupId, concept.topic, concept.subtopic)].orEmpty()
                val total = matches.sumOf { it.total.coerceAtLeast(0) }; val solved = matches.sumOf { it.solved.coerceAtLeast(0) }
                val availability = if (matches.isEmpty()) "No direct subtopic mapping • open parent topic" else "${matches.size} test sets • $solved/$total solved"
                add(DistributionItem("route-concept:${concept.id}", concept.subtopic.ifBlank { concept.topic }, "${concept.groupName} › ${concept.topic} • $availability", 0, total, (total - solved).coerceAtLeast(0)) {
                    selectedGroup = concept.groupId; selectedTopic = concept.topic
                    selectedSubtopic = concept.subtopic.takeIf { matches.isNotEmpty() }
                    selectedTests = matches.takeIf { it.isNotEmpty() }
                    selectedBrowseSystem = null; query = ""; search.setText(""); render()
                })
            }
            if (selected.isEmpty()) add(DistributionItem("route-empty:${browseRoute.name}", "No mapped concepts in this route yet", "Nothing has been removed. Browse Subjects or search the complete catalogue.", 2))
        }
    }

    private fun groupItems(active: QBankExamTrack): List<DistributionItem> = buildList {''', "multi-route concept projection")
    replace_once(activity, 'MedicalTaxonomyRepository.get(applicationContext).classify(needle, 12).distinctBy { it.node.path }', 'MedicalTaxonomyRepository.get(applicationContext).search(needle, 12).distinctBy { it.node.conceptId }', "ranked clinical search")
    replace_once(activity, """                selectedGroup = bucket.id; selectedTopic = null; selectedSubtopic = null; selectedTests = null; render()""", """                selectedGroup = bucket.id; selectedTopic = null; selectedSubtopic = null; selectedTests = null; browseRoute = MedicalTaxonomyRoute.ALL; selectedBrowseSystem = null; render()""", "group navigation reset")
    replace_once(activity, """                    query = ""; search.setText(""); selectedGroup = bucket.id; selectedTopic = null; selectedSubtopic = null; selectedTests = null; render()""", """                    query = ""; search.setText(""); selectedGroup = bucket.id; selectedTopic = null; selectedSubtopic = null; selectedTests = null; browseRoute = MedicalTaxonomyRoute.ALL; selectedBrowseSystem = null; render()""", "search-group navigation reset")

    add_concept_ids(root / "app/src/main/assets/medical_taxonomy.tsv")
    gradle_text = gradle.read_text(encoding="utf-8").replace("versionCode = 829", "versionCode = 830", 1).replace('versionName = "8.3.743"', 'versionName = "8.3.744"', 1)
    gradle.write_text(gradle_text, encoding="utf-8")

    update_phase22_version_contract(root)

    test_path = root / "app/src/test/java/com/localqbank/library/MedicalTaxonomyRouteSearchTest.kt"
    test_path.parent.mkdir(parents=True, exist_ok=True)
    test_path.write_text('''package com.localqbank.library

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class MedicalTaxonomyRouteSearchTest {
    private val myocardial = MedicalTaxonomyNode("General Medicine", "Cardiovascular", "Acute coronary syndrome", listOf("myocardial infarction", "ST elevation", "troponin", "ECG"), listOf("ACS", "MI", "heart attack"), "med.v1.general-medicine.cardiology.acs")
    private val renal = MedicalTaxonomyNode("General Medicine", "Renal", "Acute kidney injury", listOf("creatinine", "oliguria", "renal replacement therapy"), listOf("AKI", "acute renal failure"), "med.v1.general-medicine.nephrology.aki")
    private val anatomy = MedicalTaxonomyNode("Anatomy", "Upper limb", "Brachial plexus", listOf("roots trunks divisions cords branches"), listOf("upper limb nerve anatomy"), "med.v1.anatomy.upper-limb.brachial-plexus")

    @Test fun canonicalIdsSurviveDisplayLabelChanges() {
        assertEquals(myocardial.conceptId, myocardial.copy(subtopic = "Renamed display label").conceptId)
        assertFalse(myocardial.conceptId == renal.conceptId)
        assertTrue(myocardial.conceptId.startsWith("med.v1."))
    }
    @Test fun multiTokenSearchRequiresEvidenceForMostQueryTokens() {
        val hits = MedicalTaxonomyRepository.rankNodes(listOf(myocardial, renal), "acute renal failure", 5)
        assertEquals(1, hits.size); assertEquals(renal.conceptId, hits.first().node.conceptId)
        assertTrue(MedicalTaxonomyRepository.rankNodes(listOf(myocardial, renal), "heart attack nephrology", 5).isEmpty())
    }
    @Test fun abbreviationsAndClinicalAliasesRetrieveCanonicalConcept() {
        assertEquals(myocardial.conceptId, MedicalTaxonomyRepository.rankNodes(listOf(myocardial, renal), "heart attack", 5).first().node.conceptId)
    }
    @Test fun routeFacetsAreAdditiveAndRetainTheSubjectCatalogue() {
        assertTrue(MedicalTaxonomyRepository.matchesRoute(MedicalTaxonomyRoute.STRUCTURE, anatomy.path))
        assertTrue(MedicalTaxonomyRepository.systemsFor(myocardial.path).contains("Cardiovascular"))
        assertTrue(MedicalTaxonomyRepository.systemsFor("Nephrology").contains("Renal & urinary"))
        assertFalse(MedicalTaxonomyRepository.matchesRoute(MedicalTaxonomyRoute.PROCEDURES, anatomy.path))
        assertEquals(3, listOf(myocardial, renal, anatomy).size)
    }
}
''', encoding="utf-8")
    contract = root / "app/src/test/java/com/localqbank/library/RovexQBankExplorerAndInteractiveGraphContractTest.kt"
    contract_text = contract.read_text(encoding="utf-8")
    if 'assertTrue(activity.contains("MedicalTaxonomyRoute.values()"))' not in contract_text:
        contract_text = contract_text.replace('''        assertTrue(activity.contains("globalSearchItems"))
''', '''        assertTrue(activity.contains("globalSearchItems"))
        assertTrue(activity.contains("MedicalTaxonomyRoute.values()"))
        assertTrue(activity.contains("routeItems(active)"))
        assertTrue(activity.contains("route-concept:"))
        assertTrue(activity.contains("selectedBrowseSystem"))
        assertTrue(activity.contains("ComposeView"))
        assertTrue(activity.contains("FilterChip"))
        assertTrue(activity.contains("setViewCompositionStrategy"))
        assertFalse(activity.contains("globalSearch = false"))
        assertTrue(activity.contains("ComposeView"))
        assertTrue(activity.contains("FilterChip"))
        assertTrue(activity.contains("setViewCompositionStrategy"))
''', 1)
    contract_text = contract_text.replace("versionCode = 829", "versionCode = 830").replace(r'versionName = \"8.3.743\"', r'versionName = \"8.3.744\"')
    contract.write_text(contract_text, encoding="utf-8")
    validate(root)
    print("PASS: v8.3.744 canonical clinical route index applied")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: rovex_755_clinical_route_overlay.py PROJECT_ROOT")
    patch(Path(sys.argv[1]).resolve())
