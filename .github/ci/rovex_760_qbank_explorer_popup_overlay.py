#!/usr/bin/env python3
"""v8.3.748: compact QBank explorer controls and reliable MBBS-track access."""
from pathlib import Path
import sys
BASE = Path("app/src/main/java/com/localqbank/library")
ACTIVITY = BASE / "ExamQBankDistributionActivity.kt"

def once(source, old, new, label):
    if new in source: return source
    if source.count(old) != 1: raise SystemExit(f"FATAL {label}: expected one anchor, found {source.count(old)}")
    return source.replace(old, new, 1)

def region(source, start, end, replacement, label):
    if source.count(start) != 1 or source.count(end) != 1:
        raise SystemExit(f"FATAL {label}: missing or ambiguous region boundary")
    a = source.index(start); b = source.index(end, a + len(start))
    if b <= a: raise SystemExit(f"FATAL {label}: invalid region")
    return source[:a] + replacement + source[b:]

def patch(root):
    root = root.resolve()
    gradle = root / "app/build.gradle.kts"
    g = gradle.read_text(encoding="utf-8")
    if 'applicationId = "com.localqbank.library"' not in g: raise SystemExit("FATAL application identity changed")
    if 'versionCode = 834' in g and 'versionName = "8.3.748"' in g:
        a = (root / ACTIVITY).read_text(encoding="utf-8")
        if "showExplorerMenu" not in a or "All eligible imported questions" not in a:
            raise SystemExit("FATAL partial v8.3.748 overlay")
        print("PASS: v8.3.748 QBank explorer overlay already applied"); return
    if 'versionCode = 833' not in g or 'versionName = "8.3.747"' not in g:
        raise SystemExit("FATAL expected v8.3.747/code 833 baseline")
    gradle.write_text(g.replace("versionCode = 833", "versionCode = 834", 1).replace('versionName = "8.3.747"', 'versionName = "8.3.748"', 1), encoding="utf-8")

    path = root / ACTIVITY
    source = path.read_text(encoding="utf-8")
    if "showExplorerMenu" in source: raise SystemExit("FATAL menu exists without v8.3.748 version marker")
    source = once(source, "import androidx.activity.ComponentActivity\n", "import androidx.activity.ComponentActivity\nimport android.widget.PopupMenu\n", "PopupMenu import")
    for line in (
        "import androidx.compose.foundation.horizontalScroll\n","import androidx.compose.foundation.layout.Arrangement\n",
        "import androidx.compose.foundation.layout.Row\n","import androidx.compose.foundation.layout.padding\n",
        "import androidx.compose.foundation.rememberScrollState\n","import androidx.compose.material3.FilterChip\n",
        "import androidx.compose.material3.FilterChipDefaults\n","import androidx.compose.material3.MaterialTheme\n",
        "import androidx.compose.material3.Text\n","import androidx.compose.runtime.getValue\n",
        "import androidx.compose.runtime.mutableStateOf\n","import androidx.compose.runtime.setValue\n",
        "import androidx.compose.ui.Alignment\n","import androidx.compose.ui.graphics.Color\n",
        "import androidx.compose.ui.platform.ComposeView\n","import androidx.compose.ui.platform.ViewCompositionStrategy\n",
        "import androidx.compose.ui.unit.sp\n","import android.widget.HorizontalScrollView\n"):
        source = source.replace(line, "", 1)
    source = once(source, "    private lateinit var adapter: DistributionAdapter\n",
                  "    private lateinit var adapter: DistributionAdapter\n    private lateinit var optionsButton: TextView\n", "options field")
    source = once(source, "    private var browseRoute by mutableStateOf(MedicalTaxonomyRoute.ALL)\n",
                  "    private var browseRoute = MedicalTaxonomyRoute.ALL\n", "plain browse state")
    source = region(source, "        val tabs = LinearLayout(this).apply", "        root.addView(tabs)\n",
"""        // Exam and question controls share one popup so the first screen stays focused.
        optionsButton = action("Exam & questions ▾", selected = true) { }
        optionsButton.tag = "rovex_qbank_explorer_options"
        optionsButton.text = explorerOptionsLabel()
        optionsButton.setOnClickListener { showExplorerMenu(optionsButton) }
        root.addView(optionsButton, LinearLayout.LayoutParams(-1, dp(40)).apply { topMargin = dp(3); bottomMargin = dp(3) })

""", "inline exam tabs")
    source = region(source, "        val lenses = HorizontalScrollView(this)", "        lenses.addView(lensRow); root.addView(lenses)\n", "", "inline question filters")
    source = region(source, "        val browseRoutes = ComposeView(this).apply",
                    "        root.addView(browseRoutes, LinearLayout.LayoutParams(-1, dp(48)).apply { topMargin = dp(3) })\n",
                    "", "inline browse chips")
    source = region(source, "    private fun updateTabs(tabs: LinearLayout) {",
                    "    private fun action(label: String, selected: Boolean = false, onClick: () -> Unit): TextView",
"""    private fun explorerOptionsLabel(): String {
        val filter = when (lens) { Lens.ALL -> "All questions"; Lens.AVAILABLE -> "Has questions"; Lens.UNSOLVED -> "Unsolved" }
        return "Exam & questions · " + filter + " ▾"
    }

    private fun refreshExplorerOptionsLabel() {
        if (::optionsButton.isInitialized) optionsButton.text = explorerOptionsLabel()
    }

    private fun clearExplorerSearch() {
        queryRunnable?.let { queryHandler.removeCallbacks(it) }
        queryRunnable = null; pendingQuery = ""; query = ""
        if (::search.isInitialized && search.text.isNotEmpty()) search.setText("")
    }

    private fun showExplorerMenu(anchor: View) {
        val popup = PopupMenu(this, anchor)
        val exams = popup.menu.addSubMenu("Exam")
        QBankExamTrack.values().forEachIndexed { index, option ->
            exams.add(1, 100 + index, index, option.label).apply { isCheckable = true; isChecked = option == track }
        }
        val questions = popup.menu.addSubMenu("Questions")
        listOf("All questions", "Has questions", "Unsolved").forEachIndexed { index, label ->
            questions.add(2, 200 + index, index, label).apply { isCheckable = true; isChecked = index == lens.ordinal }
        }
        val browse = popup.menu.addSubMenu("Browse")
        MedicalTaxonomyRoute.values().forEachIndexed { index, route ->
            browse.add(3, 300 + index, index, route.label).apply { isCheckable = true; isChecked = route == browseRoute }
        }
        popup.menu.add(0, 400, 99, "Open imported QBanks")
        popup.setOnMenuItemClickListener { item ->
            when (item.itemId) {
                in 100..103 -> {
                    val selected = QBankExamTrack.values()[item.itemId - 100]
                    if (selected != track) {
                        track = selected; QBankExamTrackStore.select(this, selected)
                        resetPath(); clearExplorerSearch(); loadRows()
                    }
                    refreshExplorerOptionsLabel(); true
                }
                in 200..202 -> {
                    lens = Lens.values()[item.itemId - 200]
                    refreshExplorerOptionsLabel(); render(); true
                }
                in 300..(300 + MedicalTaxonomyRoute.values().lastIndex) -> {
                    browseRoute = MedicalTaxonomyRoute.values()[item.itemId - 300]
                    selectedBrowseSystem = null
                    selectedGroup = null; selectedTopic = null; selectedSubtopic = null; selectedTests = null
                    clearExplorerSearch(); refreshExplorerOptionsLabel(); render(); true
                }
                400 -> {
                    refreshAfterLibrary = true
                    startActivity(Intent(this, MainQBankLibraryActivity::class.java).putExtra("showImported", true))
                    true
                }
                else -> false
            }
        }
        popup.show()
    }

""", "legacy inline selector update methods")
    anchor = """        add(DistributionItem("heading", when (active) { QBankExamTrack.NEET_PG, QBankExamTrack.INI_CET -> "Explore subjects"; QBankExamTrack.NEET_SS -> "Explore NEET-SS groups"; QBankExamTrack.INI_SS -> "Explore INI-SS course families" }, "Choose a pathway or search across the entire exam map", 1))
        buckets.forEach { bucket ->"""
    replacement = """        add(DistributionItem("heading", when (active) { QBankExamTrack.NEET_PG, QBankExamTrack.INI_CET -> "Explore subjects"; QBankExamTrack.NEET_SS -> "Explore NEET-SS groups"; QBankExamTrack.INI_SS -> "Explore INI-SS course families" }, "Choose a pathway or search across the entire exam map", 1))
        if (active == QBankExamTrack.NEET_PG || active == QBankExamTrack.INI_CET) {
            val catalog = ExamQBankDistributionRepository.get(applicationContext)
            val eligible = rows.filter { row -> catalog.isCompatibleTrack(active, row.source + " " + row.path + " " + row.name) }
            val total = eligible.sumOf { it.total.coerceAtLeast(0) }
            val solved = eligible.sumOf { it.solved.coerceAtLeast(0) }
            add(DistributionItem("all-compatible-imports:" + active.name, "All eligible imported questions",
                eligible.size.toString() + " tests • " + solved + "/" + total + " solved • includes unclassified tests; explicit other-exam markers are excluded",
                0, total, (total - solved).coerceAtLeast(0)) {
                selectedTests = eligible; selectedGroup = null; selectedTopic = null; selectedSubtopic = null; render()
            })
        }
        buckets.forEach { bucket ->"""
    source = once(source, anchor, replacement, "MBBS all-imported questions entry")
    source = once(source, "            track = persisted\n            resetPath()\n            loadRows()",
                  "            track = persisted\n            resetPath()\n            clearExplorerSearch()\n            refreshExplorerOptionsLabel()\n            loadRows()", "Settings track refresh")
    path.write_text(source, encoding="utf-8")

    # The earlier device test exercised NEET-PG only. Exercise the parallel INI-CET
    # path as well, including its compact selector and independent clinical search.
    instrumented = root / "app/src/androidTest/java/com/localqbank/library/RovexQBankExplorerInstrumentedTest.kt"
    device_test = instrumented.read_text(encoding="utf-8")
    if "iniCetTrackLoadsCurriculumAndSearchesIndependently" not in device_test:
        device_test = once(device_test, "import android.widget.EditText\n",
                           "import android.widget.EditText\nimport android.widget.TextView\n",
                           "INI-CET instrumented TextView import")
        method = """
    @Test fun iniCetTrackLoadsCurriculumAndSearchesIndependently() {
        val context = InstrumentationRegistry.getInstrumentation().targetContext
        val preferences = context.getSharedPreferences("qbank_exam_distribution", Context.MODE_PRIVATE)
        val previousTrack = preferences.getString("active_track", null)
        val previousProfile = currentBenExamProfile(context)
        QBankExamTrackStore.select(context, QBankExamTrack.INI_CET)
        try {
            ActivityScenario.launch(ExamQBankDistributionActivity::class.java).use { scenario ->
                val loaded = awaitAdapterContent(scenario)
                assertTrue("INI-CET curriculum must publish its own subject index", loaded > 0)
                scenario.onActivity { activity ->
                    val options = activity.window.decorView.findViewWithTag<TextView>("rovex_qbank_explorer_options")
                    assertNotNull("Exam and question controls must remain reachable", options)
                    assertTrue(options!!.text.contains("Exam & questions"))
                }
                val searchCount = awaitAdapterContent(scenario, "cardiology")
                assertTrue("INI-CET clinical search must return curriculum matches", searchCount > 0)
            }
        } finally {
            setBenExamProfile(context, previousProfile)
            preferences.edit().let { editor ->
                if (previousTrack == null) editor.remove("active_track") else editor.putString("active_track", previousTrack)
                editor.apply()
            }
        }
    }

"""
        end = device_test.rfind("\n}")
        if end < 0: raise SystemExit("FATAL INI-CET instrumentation class boundary missing")
        device_test = device_test[:end] + method + device_test[end:]
        instrumented.write_text(device_test, encoding="utf-8")

    for relative in ("app/src/test/java/com/localqbank/library/RovexPhase22HomeAndStudyToolsContractTest.kt",
                     "app/src/test/java/com/localqbank/library/RovexQBankExplorerAndInteractiveGraphContractTest.kt"):
        contract = root / relative; text = contract.read_text(encoding="utf-8")
        if "versionCode = 833" in text:
            text = text.replace("versionCode = 833", "versionCode = 834")
            text = text.replace('versionName = "8.3.747"', 'versionName = "8.3.748"')
            text = text.replace('versionName = \"8.3.747\"', 'versionName = \"8.3.748\"')
        elif "versionCode = 834" not in text or not ('versionName = "8.3.748"' in text or 'versionName = \"8.3.748\"' in text):
            raise SystemExit(f"FATAL {relative}: version contract missing")
        contract.write_text(text, encoding="utf-8")
    contract = root / "app/src/test/java/com/localqbank/library/RovexQBankExplorerAndInteractiveGraphContractTest.kt"
    text = contract.read_text(encoding="utf-8")
    text = text.replace('''        assertTrue(activity.contains("Has questions"))
        assertTrue(activity.contains("Unsolved"))''',
                        '''        assertTrue(activity.contains("showExplorerMenu"))
        assertTrue(activity.contains("Exam & questions"))
        assertTrue(activity.contains("All eligible imported questions"))
        assertTrue(activity.contains("PopupMenu"))
        assertTrue(activity.contains("Has questions"))
        assertTrue(activity.contains("Unsolved"))''')
    for line in ('        assertTrue(activity.contains("ComposeView"))\n',
                 '        assertTrue(activity.contains("FilterChip"))\n',
                 '        assertTrue(activity.contains("setViewCompositionStrategy"))\n'):
        text = text.replace(line, "")
    contract.write_text(text, encoding="utf-8")
    if 'versionCode = 834' not in gradle.read_text(encoding="utf-8"): raise SystemExit("FATAL v8.3.748 version postcondition")
    activity = path.read_text(encoding="utf-8")
    for token in ("showExplorerMenu", "All eligible imported questions", "rovex_qbank_explorer_options", "PopupMenu"):
        if token not in activity: raise SystemExit(f"FATAL QBank explorer postcondition missing: {token}")
    instrumented = root / "app/src/androidTest/java/com/localqbank/library/RovexQBankExplorerInstrumentedTest.kt"
    if "iniCetTrackLoadsCurriculumAndSearchesIndependently" not in instrumented.read_text(encoding="utf-8"):
        raise SystemExit("FATAL INI-CET instrumentation postcondition missing")
    if any(token in activity for token in ("val tabs = LinearLayout(this)", "val lenses = HorizontalScrollView(this)", "val browseRoutes = ComposeView(this)")):
        raise SystemExit("FATAL legacy crowded selector remains")
    print("PASS: v8.3.748 compact popup controls and MBBS imported-question access")

if __name__ == "__main__":
    if len(sys.argv) != 2: raise SystemExit("usage: rovex_760_qbank_explorer_popup_overlay.py PROJECT_DIR")
    patch(Path(sys.argv[1]))
