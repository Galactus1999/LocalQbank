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

/**
 * Exam-scoped QBank distribution. It is a read-only projection over imported test metadata;
 * imported questions and progress remain owned by QBankDb and their existing repositories.
 */
class ExamQBankDistributionActivity : Activity() {
    private lateinit var content: LinearLayout
    private lateinit var status: TextView
    private var track: QBankExamTrack? = null
    private var rows: List<DashboardTestRow> = emptyList()
    private var selectedGroup: String? = null
    private var selectedTopic: String? = null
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
            tabs.addView(action(option.label) {
                if (track != option) {
                    track = option
                    QBankExamTrackStore.select(this, option)
                    selectedGroup = null
                    selectedTopic = null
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

    private fun action(label: String, onClick: () -> Unit): TextView = TextView(this).apply {
        text = label
        textSize = 11.5f
        typeface = Typeface.DEFAULT_BOLD
        gravity = Gravity.CENTER
        setTextColor(ThemeManager.text(this@ExamQBankDistributionActivity))
        background = RovexVisualSurfaceStyle.interactiveGlass(this@ExamQBankDistributionActivity, 15f, false)
        isClickable = true
        isFocusable = true
        setOnClickListener { onClick() }
    }

    private fun chooseTrack(initial: Boolean) {
        val options = arrayOf("NEET-PG", "NEET-SS", "INI-SS")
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
        if (active == QBankExamTrack.NEET_PG) {
            val taxonomy = MedicalTaxonomyRepository.get(applicationContext)
            return taxonomy.subjects().map { subject ->
                val nodes = taxonomy.nodesForSubject(subject)
                val matched = rows.filter { row ->
                    taxonomy.classify(listOf(row.source, row.path, row.name).joinToString(" "), 1)
                        .firstOrNull()?.node?.subject?.equals(subject, true) == true
                }
                Bucket(subject, subject, "MBBS broad specialty", emptyList(), nodes.map { it.topic }.distinct(), matched)
            }
        }
        val catalog = ExamQBankDistributionRepository.get(applicationContext)
        return catalog.groups(active).map { group ->
            val matched = rows.filter { row ->
                catalog.classify(active, listOf(row.source, row.path, row.name).joinToString(" "), 1)
                    .firstOrNull()?.topic?.groupId == group.id
            }
            Bucket(group.id, group.name, "Feeder: ${group.feederSpecialty}", group.courses, group.topics.map { it.topic }.distinct(), matched)
        }
    }

    private fun render() {
        val active = track ?: return
        content.removeAllViews()
        selectedTopic = selectedTopic?.takeIf { topic ->
            buckets(active).any { it.id == selectedGroup && it.topicLabels.contains(topic) }
        }
        val available = buckets(active)
        status.text = when (active) {
            QBankExamTrack.NEET_PG -> "NEET-PG • 19 broad MBBS subjects • imported question sets mapped by metadata"
            QBankExamTrack.NEET_SS -> "NEET-SS • 15 NBEMS question-paper groups • 2026 structure"
            QBankExamTrack.INI_SS -> "INI-SS • specialty/course-oriented preparation • institute prospectus structure"
        }
        if (selectedGroup == null) {
            addHeading(if (active == QBankExamTrack.NEET_PG) "MBBS subjects" else "Question-paper groups")
            available.forEach { bucket ->
                addCard(bucket.name, "${bucket.subtitle} • ${bucket.topicLabels.size} topic areas • ${bucket.matchingRows.size} matched tests") {
                    selectedGroup = bucket.id
                    selectedTopic = null
                    render()
                }
            }
            if (active != QBankExamTrack.NEET_PG) {
                val note = if (active == QBankExamTrack.NEET_SS)
                    "NBEMS defines 13 groups by PG-exit-level feeder-specialty curriculum; Critical Care Medicine and Medical Oncology use their own specialty topics."
                else "INI-SS has a course-specific syllabus and institute-specific prospectus. This lane is a specialty study map, not a claim that INI-SS uses NEET-SS groups."
                addNote(note)
            }
            return
        }
        val bucket = available.firstOrNull { it.id == selectedGroup } ?: run { selectedGroup = null; render(); return }
        addCard("← All ${if (active == QBankExamTrack.NEET_PG) "subjects" else "groups"}", "Back to distribution") {
            selectedGroup = null; selectedTopic = null; render()
        }
        addHeading(bucket.name)
        addNote(bucket.subtitle)
        if (bucket.courseLabels.isNotEmpty()) {
            addHeading(if (active == QBankExamTrack.NEET_SS) "Super-specialty courses covered" else "Courses / specialties")
            addNote(bucket.courseLabels.joinToString(" • "))
        }
        addCard("All topics", "${bucket.matchingRows.size} matching imported tests") {
            selectedTopic = null
            showTests(bucket.matchingRows)
        }
        bucket.topicLabels.forEach { topic ->
            val topicRows = bucket.matchingRows.filter { row ->
                val text = listOf(row.source, row.path, row.name).joinToString(" ")
                if (active == QBankExamTrack.NEET_PG) {
                    MedicalTaxonomyRepository.get(applicationContext).classify(text, 5).any { it.node.subject == bucket.id && it.node.topic == topic }
                } else {
                    ExamQBankDistributionRepository.get(applicationContext).classify(active, text, 5)
                        .any { it.topic.groupId == bucket.id && it.topic.topic == topic }
                }
            }
            addCard(topic, "${topicRows.size} matching tests") {
                selectedTopic = topic
                showTests(topicRows)
            }
        }
        if (bucket.matchingRows.isEmpty()) addNote("No imported tests are currently classified into this group. Import a QBank with subject/topic names in its file or section metadata; unclassified material remains available under Imported QBanks.")
    }

    private fun showTests(matches: List<DashboardTestRow>) {
        content.removeAllViews()
        addCard("← Back to topics", "Return to the selected distribution") { render() }
        addHeading(selectedTopic ?: "All tests in group")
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
