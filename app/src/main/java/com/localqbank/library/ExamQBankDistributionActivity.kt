package com.localqbank.library

import android.app.Activity
import android.app.AlertDialog
import android.content.Intent
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.os.Bundle
import android.view.Gravity
import android.view.View
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import java.util.Locale

/**
 * Exam-scoped QBank distribution. It is a read-only projection over imported test metadata;
 * ROVEX_M19_SUBJECT_RUNTIME_DISTRIBUTOR_V1: this unified exam-scoped classifier owns
 * MBBS subject/topic/subtopic routing; legacy CI overlays must not replace this implementation.
 * imported questions and progress remain owned by QBankDb and their existing repositories.
 */
/**
 * Subject-only imported QBanks remain visible in their unique MBBS lane.
 * This deliberately returns a subject only; topic/subtopic placement still requires
 * the canonical taxonomy classifier to find specific child-level evidence.
 */
internal fun resolveSubjectOnlyMbbsSubject(subjects: List<String>, metadata: String): String? {
    fun normalize(value: String) = value.lowercase(Locale.ROOT)
        .replace(Regex("[^a-z0-9]+"), " ")
        .replace(Regex("\\s+"), " ")
        .trim()
    val hay = " ${normalize(metadata)} "
    val ranked = subjects.mapNotNull { subject ->
        val aliases = buildList {
            add(subject)
            when {
                subject.contains("forensic", true) -> addAll(listOf("FMT", "forensic medicine"))
                subject.contains("community", true) -> addAll(listOf("PSM", "preventive and social medicine", "public health"))
                subject.contains("medicine", true) && !subject.contains("forensic", true) -> addAll(listOf("general medicine", "internal medicine"))
                subject.contains("paediatric", true) || subject.contains("pediatric", true) -> addAll(listOf("paediatrics", "pediatrics", "child health"))
                subject.contains("dermat", true) -> addAll(listOf("DVL", "skin and venereal disease"))
                subject.contains("psychiat", true) -> add("mental health")
                subject.contains("orthop", true) -> addAll(listOf("orthopaedics", "orthopedics", "ortho"))
                subject.equals("ENT", true) -> addAll(listOf("otorhinolaryngology", "ear nose throat"))
                subject.contains("ophthalm", true) -> add("eye")
                subject.contains("obstetric", true) || subject.contains("gynaec", true) || subject.contains("gynecol", true) ->
                    addAll(listOf("obgyn", "ob gyn", "obstetrics", "gynaecology", "gynecology"))
                subject.contains("anaest", true) || subject.contains("anest", true) ->
                    addAll(listOf("anaesthesia", "anesthesia", "anaesthesiology", "anesthesiology"))
                subject.contains("radiodiagn", true) || subject.equals("radiology", true) ->
                    addAll(listOf("radiodiagnosis", "radio diagnosis", "radiology", "diagnostic imaging"))
                subject.contains("microbio", true) -> addAll(listOf("bacteriology", "virology", "parasitology"))
                subject.contains("pathology", true) -> add("histopathology")
                subject.contains("surgery", true) -> add("general surgery")
            }
        }.map(::normalize).filter { it.length >= 3 }.distinct()
        val score = aliases.filter { alias -> hay.contains(" $alias ") }.maxOfOrNull { it.length }
        score?.let { subject to it }
    }.sortedWith(compareByDescending<Pair<String, Int>> { it.second }.thenBy { it.first })
    val winner = ranked.firstOrNull() ?: return null
    if (ranked.getOrNull(1)?.second == winner.second) return null
    return winner.first
}

class ExamQBankDistributionActivity : Activity() {
    private lateinit var content: LinearLayout
    private lateinit var status: TextView
    private var track: QBankExamTrack? = null
    private var rows: List<DashboardTestRow> = emptyList()
    private var selectedGroup: String? = null
    private var selectedTopic: String? = null
    private var selectedSubtopic: String? = null
    private var bucketCacheTrack: QBankExamTrack? = null
    private var bucketCacheRows: List<DashboardTestRow>? = null
    private var bucketCache: List<Bucket>? = null
    private fun dp(v: Int) = (v * resources.displayMetrics.density).toInt()

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        AppManagers.initialize(applicationContext)
        SystemUi.immersive(this)
        buildShell()
        RovexThemeTransition.prepareEntry(window.decorView.findViewById<View>(android.R.id.content))
        RovexBottomNavigation.install(this, RovexBottomNavigation.Destination.QBANK.index, savedInstanceState)
        track = QBankExamTrackStore.selected(this)
        if (track == null) chooseTrack(initial = true) else loadRows()
    }

    override fun onResume() {
        super.onResume()
        if (isFinishing || isDestroyed) return
        // Settings can change the Ben exam profile while this activity is stopped.
        // Re-read the shared exam lane so returning from Settings cannot show stale content.
        val persisted = QBankExamTrackStore.selected(this)
        if (persisted != null && persisted != track) {
            track = persisted
            selectedGroup = null
            selectedTopic = null
            selectedSubtopic = null
            bucketCacheTrack = null
            bucketCacheRows = null
            bucketCache = null
            loadRows()
            return
        }
        if (track != null && rows.isNotEmpty()) render()
    }

    override fun onSaveInstanceState(outState: Bundle) {
        RovexBottomNavigation.saveInstanceState(outState, RovexBottomNavigation.Destination.QBANK.index)
        super.onSaveInstanceState(outState)
    }

    private fun buildShell() {
        val root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(14), dp(10), dp(14), dp(8))
            background = ThemeManager.backgroundDrawable(this@ExamQBankDistributionActivity)
        }
        val header = LinearLayout(this).apply { gravity = Gravity.CENTER_VERTICAL }
        header.addView(TextView(this).apply {
            text = "QBank distribution"
            textSize = 23f
            typeface = Typeface.DEFAULT_BOLD
            setTextColor(ThemeManager.text(this@ExamQBankDistributionActivity))
        }, LinearLayout.LayoutParams(0, dp(48), 1f))
        header.addView(action("IMPORTED QBANKS") {
            startActivity(Intent(this, MainQBankLibraryActivity::class.java).putExtra("showImported", true))
        }, LinearLayout.LayoutParams(dp(132), dp(42)))
        root.addView(header)
        status = TextView(this).apply {
            textSize = 12f
            setTextColor(ThemeManager.muted(this@ExamQBankDistributionActivity))
            setPadding(dp(2), dp(4), dp(2), dp(8))
        }
        root.addView(status)
        val tabs = LinearLayout(this).apply { gravity = Gravity.CENTER; orientation = LinearLayout.HORIZONTAL }
        QBankExamTrack.values().forEach { option ->
            tabs.addView(action(option.label, selected = track == option) {
                if (track != option) {
                    track = option
                    QBankExamTrackStore.select(this, option)
                    selectedGroup = null
                    selectedTopic = null
                    selectedSubtopic = null
                    bucketCacheTrack = null
                    bucketCacheRows = null
                    bucketCache = null
                    render()
                }
            }, LinearLayout.LayoutParams(0, dp(42), 1f).apply { marginEnd = dp(5) })
        }
        root.addView(tabs)
        val scroll = ScrollView(this).apply { isFillViewport = true; overScrollMode = View.OVER_SCROLL_NEVER }
        content = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setPadding(0, dp(10), 0, dp(16)) }
        scroll.addView(content)
        root.addView(scroll, LinearLayout.LayoutParams(-1, 0, 1f))
        setContentView(root)
    }

    private fun action(label: String, selected: Boolean = false, onClick: () -> Unit): TextView = TextView(this).apply {
        text = label
        textSize = 11.5f
        typeface = Typeface.DEFAULT_BOLD
        gravity = Gravity.CENTER
        setTextColor(if (selected) ThemeManager.accent(this@ExamQBankDistributionActivity) else ThemeManager.text(this@ExamQBankDistributionActivity))
        background = if (selected) RovexVisualSurfaceStyle.selection(this@ExamQBankDistributionActivity, 15f)
            else RovexVisualSurfaceStyle.interactiveGlass(this@ExamQBankDistributionActivity, 15f, false)
        isClickable = true
        isFocusable = true
        setOnClickListener { onClick() }
    }

    private fun chooseTrack(initial: Boolean) {
        val options = QBankExamTrack.values().map { it.label }.toTypedArray()
        AlertDialog.Builder(this)
            .setTitle("Choose your QBank exam")
            .setMessage("The QBank menu will stay in the selected exam until you switch here.")
            .setItems(options) { _, which ->
                track = QBankExamTrack.values()[which]
                QBankExamTrackStore.select(this, track!!)
                selectedGroup = null
                selectedTopic = null
                loadRows()
            }
            .setOnCancelListener { if (initial) finish() }
            .show()
    }

    private fun loadRows() {
        status.text = "Loading subject and topic distribution…"
        AppManagers.qbankLoading.loadDashboardRows { loaded ->
            runOnUiThread {
                if (isFinishing || isDestroyed) return@runOnUiThread
                rows = loaded
                bucketCacheTrack = null
                bucketCacheRows = null
                bucketCache = null
                render()
            }
        }
    }

    private data class Bucket(
        val id: String,
        val name: String,
        val subtitle: String,
        val courseLabels: List<String>,
        val topicLabels: List<String>,
        val matchingRows: List<DashboardTestRow>
    )

    private fun buckets(active: QBankExamTrack): List<Bucket> {
        if (bucketCacheTrack == active && bucketCacheRows === rows) return bucketCache.orEmpty()
        val computed = if (active == QBankExamTrack.NEET_PG || active == QBankExamTrack.INI_CET) {
            // Preserve the previously working canonical MBBS distributor. The 19-subject
            // MedicalTaxonomyRepository owns subject/topic classification; the newer
            // exam catalogue is supplementary and must not replace its proven aliases/ranker.
            val taxonomy = MedicalTaxonomyRepository.get(applicationContext)
            val catalog = ExamQBankDistributionRepository.get(applicationContext)
            check(catalog.hasRequiredGroups(active)) {
                "${active.label} supplementary topic catalogue failed its integrity check"
            }
            check(taxonomy.hasValidCurriculum()) {
                "The canonical 19-subject MBBS curriculum catalogue is incomplete or corrupted"
            }
            val classified = rows.mapNotNull { row ->
                val metadata = listOf(row.source, row.path, row.name).joinToString(" ")
                if (!catalog.isCompatibleTrack(active, metadata)) return@mapNotNull null
                val subject = taxonomy.classify(metadata, 1).firstOrNull()?.node?.subject
                    ?: resolveSubjectOnlyMbbsSubject(taxonomy.subjects(), metadata)
                subject?.let { it to row }
            }.groupBy({ it.first }, { it.second })
            taxonomy.subjects().map { subject ->
                val nodes = taxonomy.nodesForSubject(subject)
                val subtitle = if (active == QBankExamTrack.INI_CET)
                    "INI-CET • integrated MBBS curriculum"
                else "NEET-PG • MBBS broad specialty"
                Bucket(subject, subject, subtitle, emptyList(), nodes.map { it.topic }.distinct(), classified[subject].orEmpty())
            }
        } else {
            val catalog = ExamQBankDistributionRepository.get(applicationContext)
            val classified = rows.mapNotNull { row ->
                val metadata = listOf(row.source, row.path, row.name).joinToString(" ")
                val groupId = catalog.classifyGroup(active, metadata)?.group?.id
                groupId?.let { it to row }
            }.groupBy({ it.first }, { it.second })
            catalog.groups(active).map { group ->
                val subtitle = if (active == QBankExamTrack.INI_SS) group.courses.joinToString(" • ")
                    else "Feeder: ${group.feederSpecialty}"
                Bucket(group.id, group.name, subtitle, group.courses, group.topics.map { it.topic }.distinct(), classified[group.id].orEmpty())
            }
        }
        bucketCacheTrack = active
        bucketCacheRows = rows
        bucketCache = computed
        return computed
    }

    private fun render() {
        val active = track ?: return
        content.removeAllViews()
        selectedTopic = selectedTopic?.takeIf { topic ->
            buckets(active).any { it.id == selectedGroup && it.topicLabels.contains(topic) }
        }
        val available = buckets(active)
        status.text = when (active) {
            QBankExamTrack.NEET_PG -> "NEET-PG • 19 MBBS subjects • curriculum-indexed imported QBanks"
            QBankExamTrack.INI_CET -> "INI-CET • 19 integrated MBBS subjects • curriculum-indexed imported QBanks"
            QBankExamTrack.NEET_SS -> "NEET-SS • 15 NBEMS question-paper groups • 2026 structure"
            QBankExamTrack.INI_SS -> "INI-SS • DM/MCh course-oriented preparation • session-specific eligibility"
        }
        if (selectedGroup == null) {
            addHeading(if (active == QBankExamTrack.NEET_PG || active == QBankExamTrack.INI_CET) "MBBS subjects" else if (active == QBankExamTrack.NEET_SS) "NBEMS question-paper groups" else "DM / MCh specialty courses")
            available.forEach { bucket ->
                val totalQuestions = bucket.matchingRows.sumOf { it.total.coerceAtLeast(0) }
                val solvedQuestions = bucket.matchingRows.sumOf { it.solved.coerceAtLeast(0) }
                addCard(bucket.name, "${bucket.subtitle} • ${bucket.topicLabels.size} topic areas • ${bucket.matchingRows.size} tests • $solvedQuestions/$totalQuestions solved") {
                    selectedGroup = bucket.id
                    selectedTopic = null
                    selectedSubtopic = null
                    render()
                }
            }
            if (active == QBankExamTrack.NEET_PG || active == QBankExamTrack.INI_CET) {
                addNote("The 19-subject map is a curriculum-indexed study organizer, not an official subject-wise weightage table. It follows MBBS subject/competency structure; test placement is evidence-based and ambiguous mixed QBanks remain in Imported QBanks.")
            } else if (active == QBankExamTrack.NEET_SS || active == QBankExamTrack.INI_SS) {
                val note = if (active == QBankExamTrack.NEET_SS)
                    "NBEMS defines 15 question-paper groups. Topic/subtopic labels are a curriculum-derived study index, not an official chapter-wise syllabus or weightage. Test matching is metadata-based; ambiguous mixed QBanks stay in Imported QBanks."
                else "INI-SS is course-oriented, not the NEET-SS 15-group structure. Course availability and feeder eligibility vary by institute/session; verify the current Part-B prospectus. Topic labels are a study index, not official chapter-wise weightage."
                addNote(note)
            }
            return
        }
        val bucket = available.firstOrNull { it.id == selectedGroup } ?: run { selectedGroup = null; render(); return }
        addCard("← Back to ${if (active == QBankExamTrack.NEET_PG || active == QBankExamTrack.INI_CET) "subjects" else "groups"}", "Back to distribution") {
            selectedGroup = null; selectedTopic = null; selectedSubtopic = null; render()
        }
        addHeading(bucket.name)
        addNote(bucket.subtitle)
        if (bucket.courseLabels.isNotEmpty()) {
            addHeading(if (active == QBankExamTrack.NEET_SS) "Super-specialty courses covered" else "Courses / specialties")
            addNote(bucket.courseLabels.joinToString(" • "))
        }
        if ((active == QBankExamTrack.NEET_SS || active == QBankExamTrack.INI_SS) && selectedTopic != null) {
            addCard("← Back to group topics", "Return to the topic list") {
                selectedTopic = null
                selectedSubtopic = null
                render()
            }
            addHeading(selectedTopic!!)
            val catalog = ExamQBankDistributionRepository.get(applicationContext)
            val subtopicLabels = catalog.allTopics(active)
                .filter { it.groupId == bucket.id && it.topic == selectedTopic }
                .map { it.subtopic }.distinct()
            val rowsBySubtopic = bucket.matchingRows.associate { row ->
                val metadata = listOf(row.source, row.path, row.name).joinToString(" ")
                val matched = catalog.classify(
                    active, metadata, 10, requireSubtopicEvidence = true, groupId = bucket.id
                ).filter { it.topic.topic == selectedTopic }.map { it.topic.subtopic }.toSet()
                row.testId to matched
            }
            subtopicLabels.forEach { subtopic ->
                val subRows = bucket.matchingRows.filter { subtopic in rowsBySubtopic[it.testId].orEmpty() }
                val total = subRows.sumOf { it.total.coerceAtLeast(0) }
                val solved = subRows.sumOf { it.solved.coerceAtLeast(0) }
                addCard(subtopic, "${subRows.size} tests • $solved/$total solved") {
                    selectedSubtopic = subtopic
                    showTests(subRows)
                }
            }
            addNote("Subtopic assignments require specific metadata evidence. Broad or mixed tests remain available under Imported QBanks.")
            return
        }
        val groupTotal = bucket.matchingRows.sumOf { it.total.coerceAtLeast(0) }
        val groupSolved = bucket.matchingRows.sumOf { it.solved.coerceAtLeast(0) }
        addCard("All topics", "${bucket.matchingRows.size} tests • $groupSolved/$groupTotal solved") {
            selectedTopic = null
            showTests(bucket.matchingRows)
        }
        val topicMatches = bucket.matchingRows.associate { row ->
            val text = listOf(row.source, row.path, row.name).joinToString(" ")
            val matchedTopics = if (active == QBankExamTrack.NEET_PG || active == QBankExamTrack.INI_CET) {
                MedicalTaxonomyRepository.get(applicationContext).classify(text, 5)
                    .filter { it.node.subject == bucket.id }.map { it.node.topic }.toSet()
            } else {
                ExamQBankDistributionRepository.get(applicationContext)
                    .classify(active, text, 5, groupId = bucket.id)
                    .map { it.topic.topic }.toSet()
            }
            row.testId to matchedTopics
        }
        bucket.topicLabels.forEach { topic ->
            val topicRows = bucket.matchingRows.filter { topic in topicMatches[it.testId].orEmpty() }
            val topicTotal = topicRows.sumOf { it.total.coerceAtLeast(0) }
            val topicSolved = topicRows.sumOf { it.solved.coerceAtLeast(0) }
            addCard(topic, "${topicRows.size} tests • $topicSolved/$topicTotal solved") {
                selectedTopic = topic
                selectedSubtopic = null
                if (active == QBankExamTrack.NEET_PG || active == QBankExamTrack.INI_CET) showTests(topicRows) else render()
            }
        }
        if (bucket.matchingRows.isEmpty()) addNote("No imported tests are currently classified into this group. Import a QBank with specialty/topic names in its file or section metadata; unclassified material remains available under Imported QBanks. Counts reflect conservative test-level metadata matching, not question-level tagging.")
    }

    private fun showTests(matches: List<DashboardTestRow>) {
        content.removeAllViews()
        addCard("← Back to topics", "Return to the selected distribution") { selectedSubtopic = null; render() }
        addHeading(selectedSubtopic ?: selectedTopic ?: "All tests in group")
        if (matches.isEmpty()) {
            addNote("No matching imported tests found. The topic distribution is available, but this installation does not yet contain a matching imported question set.")
            return
        }
        matches.sortedBy { it.name.lowercase() }.forEach { row ->
            addCard(row.name, "${row.source} • ${row.total} questions • ${row.solved} solved") {
                startActivity(Intent(this, QuizActivity::class.java)
                    .putExtra("testId", row.testId)
                    .putExtra("title", row.name)
                    .putExtra("position", row.position.coerceAtLeast(0)))
            }
        }
    }

    private fun addHeading(text: String) {
        content.addView(TextView(this).apply {
            this.text = text
            textSize = 17f
            typeface = Typeface.DEFAULT_BOLD
            setTextColor(ThemeManager.text(this@ExamQBankDistributionActivity))
            setPadding(dp(2), dp(12), dp(2), dp(8))
        })
    }

    private fun addNote(text: String) {
        content.addView(TextView(this).apply {
            this.text = text
            textSize = 12f
            setTextColor(ThemeManager.muted(this@ExamQBankDistributionActivity))
            setPadding(dp(4), dp(6), dp(4), dp(10))
        })
    }

    private fun addCard(title: String, subtitle: String, onClick: () -> Unit) {
        val card = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(14), dp(12), dp(14), dp(12))
            background = RovexVisualSurfaceStyle.interactiveGlass(this@ExamQBankDistributionActivity, 18f, false)
            isClickable = true
            isFocusable = true
            setOnClickListener { onClick() }
        }
        card.addView(TextView(this).apply {
            text = title
            textSize = 15f
            typeface = Typeface.DEFAULT_BOLD
            setTextColor(ThemeManager.text(this@ExamQBankDistributionActivity))
        })
        card.addView(TextView(this).apply {
            text = subtitle
            textSize = 12f
            setTextColor(ThemeManager.muted(this@ExamQBankDistributionActivity))
            setPadding(0, dp(5), 0, 0)
        })
        content.addView(card, LinearLayout.LayoutParams(-1, -2).apply { bottomMargin = dp(8) })
    }
}
