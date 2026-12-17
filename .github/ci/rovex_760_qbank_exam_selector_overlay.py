#!/usr/bin/env python3
"""Compact QBank selectors and improve conservative MBBS metadata routing."""
from pathlib import Path
import sys
JAVA = Path("app/src/main/java/com/localqbank/library")
def rep(p, old, new, label):
    t=p.read_text(encoding="utf-8"); n=t.count(old)
    if n==0:
        if new in t:return
        raise SystemExit("FATAL v8.3.748 anchor missing: "+label)
    if n!=1: raise SystemExit("FATAL v8.3.748 ambiguous anchor: "+label)
    p.write_text(t.replace(old,new,1),encoding="utf-8")
def replace_between(path, start, end, new, label):
    text = path.read_text(encoding="utf-8")
    if new.strip() in text: return
    if text.count(start) != 1 or text.count(end) != 1:
        raise SystemExit("FATAL v8.3.748 structural anchor mismatch: " + label)
    i = text.index(start)
    j = text.index(end, i)
    if j <= i: raise SystemExit("FATAL v8.3.748 structural anchor order: " + label)
    path.write_text(text[:i] + new + text[j:], encoding="utf-8")

def patch(root):
    gp=root/"app/build.gradle.kts"; g=gp.read_text(encoding="utf-8")
    if 'versionCode = 836' in g and 'versionName = "8.3.750"' in g: print("PASS: v8.3.750 downstream source preserved"); return
    if 'versionCode = 835' in g and 'versionName = "8.3.749"' in g: print("PASS: v8.3.749 downstream source preserved"); return
    if 'versionCode = 834' in g and 'versionName = "8.3.748"' in g: print("PASS already applied"); return
    if 'versionCode = 833' not in g or 'versionName = "8.3.747"' not in g: raise SystemExit("FATAL v8.3.748 baseline mismatch")
    if 'applicationId = "com.localqbank.library"' not in g: raise SystemExit("FATAL app identity changed")
    p=root/JAVA/"ExamQBankDistributionActivity.kt"
    imports=["import androidx.compose.foundation.horizontalScroll\n","import androidx.compose.foundation.layout.Arrangement\n","import androidx.compose.foundation.layout.Row\n","import androidx.compose.foundation.layout.padding\n","import androidx.compose.foundation.rememberScrollState\n","import androidx.compose.material3.FilterChip\n","import androidx.compose.material3.FilterChipDefaults\n","import androidx.compose.material3.MaterialTheme\n","import androidx.compose.material3.Text\n","import androidx.compose.runtime.getValue\n","import androidx.compose.runtime.mutableStateOf\n","import androidx.compose.runtime.setValue\n","import androidx.compose.ui.Alignment\n","import androidx.compose.ui.Modifier\n","import androidx.compose.ui.graphics.Color\n","import androidx.compose.ui.platform.ComposeView\n","import androidx.compose.ui.platform.ViewCompositionStrategy\n","import androidx.compose.ui.unit.dp\n","import androidx.compose.ui.unit.sp\n"]
    t=p.read_text(encoding="utf-8")
    for line in imports:t=t.replace(line,"",1)
    p.write_text(t,encoding="utf-8")
    rep(p,"import android.content.Intent\n","import android.app.AlertDialog\nimport android.content.Intent\n","AlertDialog import")
    rep(p,"    private var browseRoute by mutableStateOf(MedicalTaxonomyRoute.ALL)\n","    private var browseRoute = MedicalTaxonomyRoute.ALL\n","Compose delegate")
    rep(p,"    private var selectedBrowseSystem: String? = null\n","    private var selectedBrowseSystem: String? = null\n    private lateinit var examSelector: TextView\n    private lateinit var questionFilterSelector: TextView\n    private lateinit var browseSelector: TextView\n","selector fields")
    rep(p,'''        val tabs = LinearLayout(this).apply { gravity = Gravity.CENTER; orientation = LinearLayout.HORIZONTAL }
        QBankExamTrack.values().forEach { option ->
            tabs.addView(action(option.label, selected = track == option) {
                if (track != option) {
                    track = option; QBankExamTrackStore.select(this, option); resetPath(); loadRows()
                    updateTabs(tabs)
                }
            }, LinearLayout.LayoutParams(0, dp(42), 1f).apply { marginEnd = dp(5) })
        }
        root.addView(tabs)
''','''        // Compact popups replace four always-visible exam tabs.
        val selectors = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
        examSelector = action("Exam: " + (track?.label ?: "NEET-PG") + "  ▾") { showExamSelector() }.apply { tag = "rovex_exam_selector" }
        questionFilterSelector = action("Questions: All  ▾") { showQuestionFilter() }.apply { tag = "rovex_question_filter_selector" }
        selectors.addView(examSelector, LinearLayout.LayoutParams(0, dp(42), 1.15f).apply { marginEnd = dp(6) })
        selectors.addView(questionFilterSelector, LinearLayout.LayoutParams(0, dp(42), 1f))
        root.addView(selectors)
''',"exam tabs")
    replace_between(p, "        val lenses = HorizontalScrollView(this)", "        list = RecyclerView(this).apply {",
        '''        browseSelector = action("Browse: Subjects  ▾") { showBrowseSelector() }.apply { tag = "rovex_browse_selector" }
        root.addView(browseSelector, LinearLayout.LayoutParams(-1, dp(40)).apply { topMargin = dp(6); bottomMargin = dp(3) })

''', "question and browse rows")
    
    rep(p,'''    private fun updateTabs(tabs: LinearLayout) {
        for (i in 0 until tabs.childCount) {
            val trackAtIndex = QBankExamTrack.values()[i]
            val old = tabs.getChildAt(i) as? TextView ?: continue
            old.setTextColor(if (trackAtIndex == track) ThemeManager.accent(this) else ThemeManager.text(this))
            old.background = if (trackAtIndex == track) RovexVisualSurfaceStyle.selection(this, 15f) else RovexVisualSurfaceStyle.interactiveGlass(this, 15f, false)
        }
    }

    private fun updateLenses(row: LinearLayout) {
        for (i in 0 until row.childCount) {
            val value = Lens.values()[i]
            val view = row.getChildAt(i) as? TextView ?: continue
            view.setTextColor(if (value == lens) ThemeManager.accent(this) else ThemeManager.text(this))
            view.background = if (value == lens) RovexVisualSurfaceStyle.selection(this, 15f) else RovexVisualSurfaceStyle.interactiveGlass(this, 15f, false)
        }
    }
''','''    private fun refreshSelectorLabels() {
        if (::examSelector.isInitialized) examSelector.text = "Exam: " + (track?.label ?: "NEET-PG") + "  ▾"
        if (::questionFilterSelector.isInitialized) {
            val label = when (lens) { Lens.ALL -> "All"; Lens.AVAILABLE -> "Has questions"; Lens.UNSOLVED -> "Unsolved" }
            questionFilterSelector.text = "Questions: " + label + "  ▾"
        }
        if (::browseSelector.isInitialized) browseSelector.text = "Browse: " + browseRoute.label + "  ▾"
    }
    private fun showExamSelector() {
        val options = QBankExamTrack.values()
        AlertDialog.Builder(this).setTitle("Choose exam")
            .setSingleChoiceItems(options.map { it.label }.toTypedArray(), options.indexOf(track).coerceAtLeast(0)) { dialog, which ->
                val next = options[which]; dialog.dismiss()
                if (track != next) { track = next; QBankExamTrackStore.select(this, next); resetPath(); refreshSelectorLabels(); loadRows() }
            }.setNegativeButton("Cancel", null).show()
    }
    private fun showQuestionFilter() {
        val options = arrayOf("All questions", "Has questions", "Unsolved")
        AlertDialog.Builder(this).setTitle("Show question sets")
            .setSingleChoiceItems(options, lens.ordinal) { dialog, which ->
                lens = Lens.values()[which]; dialog.dismiss(); refreshSelectorLabels(); render()
            }.setNegativeButton("Cancel", null).show()
    }
    private fun showBrowseSelector() {
        val options = MedicalTaxonomyRoute.values()
        AlertDialog.Builder(this).setTitle("Browse QBank by")
            .setSingleChoiceItems(options.map { it.label }.toTypedArray(), options.indexOf(browseRoute).coerceAtLeast(0)) { dialog, which ->
                browseRoute = options[which]; selectedBrowseSystem = null; query = ""; search.setText("")
                selectedGroup = null; selectedTopic = null; selectedSubtopic = null; selectedTests = null
                dialog.dismiss(); refreshSelectorLabels(); render()
            }.setNegativeButton("Cancel", null).show()
    }
''',"popup handlers")
    rep(p,'''        status = TextView(this).apply { textSize = 12f; setTextColor(ThemeManager.muted(this@ExamQBankDistributionActivity)); setPadding(dp(2), dp(2), dp(2), dp(7)) }
''','''        status = TextView(this).apply { tag = "rovex_qbank_exam_status"; textSize = 12f; setTextColor(ThemeManager.muted(this@ExamQBankDistributionActivity)); setPadding(dp(2), dp(2), dp(2), dp(7)) }
''',"status tag")
    old='''                val subject = taxonomy.classify(metadata, 1).firstOrNull()?.node?.subject ?: return@mapNotNull null
                val nodes = taxonomy.classify(metadata, 12).map { it.node }.filter { it.subject == subject }
'''
    new='''                // Imported packs split useful specialty evidence across title and path.
                // Keep explicit exam-marker exclusion, then use bounded per-segment alias search.
                val metadataSegments = buildList {
                    add(row.name); add(row.source)
                    row.path.split(pathSeparator).map(String::trim).filter { it.length >= 3 }.forEach(::add)
                }.distinct()
                val ranked = (taxonomy.classify(metadata, 12) +
                    metadataSegments.flatMap { segment -> taxonomy.search(segment, 6) })
                    .distinctBy { it.node.conceptId }
                    .sortedWith(compareByDescending<MedicalTaxonomyMatch> { it.score }.thenBy { it.node.path })
                val subject = ranked.firstOrNull()?.node?.subject ?: return@mapNotNull null
                val nodes = ranked.map { it.node }.filter { it.subject == subject }
'''
    rep(p,old,new,"segmented MBBS classification")
    # Expose stable distribution identity to UI automation and accessibility tests.
    rep(p, "            holder.title.text = item.title; holder.subtitle.text = item.subtitle\n",
        "            holder.root.tag = item.key\n            holder.title.text = item.title; holder.subtitle.text = item.subtitle\n", "stable distribution item identity")
    old_status = '        status.text = "' + chr(36) + '{active.label}  •  ' + chr(36) + '{rows.size} imported tests  •  Search and filter across your library"\n'
    new_status = '        status.text = active.label + "  •  " + rows.size + " imported tests  •  Search and filter across your library"\n        refreshSelectorLabels()\n'
    rep(p,old_status,new_status,"selector status refresh")
    # Keep every exam-compatible imported test reachable even when conservative
    # taxonomy matching cannot assign a specialty. This is a direct access route,
    # not a forced classification or a duplicate data owner.
    old_group = '''        add(DistributionItem("heading", when (active) { QBankExamTrack.NEET_PG, QBankExamTrack.INI_CET -> "Explore subjects"; QBankExamTrack.NEET_SS -> "Explore NEET-SS groups"; QBankExamTrack.INI_SS -> "Explore INI-SS course families" }, "Choose a pathway or search across the entire exam map", 1))
        buckets.forEach { bucket ->
'''
    new_group = '''        add(DistributionItem("heading", when (active) { QBankExamTrack.NEET_PG, QBankExamTrack.INI_CET -> "Explore subjects"; QBankExamTrack.NEET_SS -> "Explore NEET-SS groups"; QBankExamTrack.INI_SS -> "Explore INI-SS course families" }, "Choose a pathway or search across the entire exam map", 1))
        if (active == QBankExamTrack.NEET_PG || active == QBankExamTrack.INI_CET) {
            val catalog = ExamQBankDistributionRepository.get(applicationContext)
            val eligible = rows.filter { row -> catalog.isCompatibleTrack(active, row.source + " " + row.path + " " + row.name) }
            val total = eligible.sumOf { it.total.coerceAtLeast(0) }
            val solved = eligible.sumOf { it.solved.coerceAtLeast(0) }
            add(DistributionItem("all-compatible-imports:" + active.name, "All eligible imported questions",
                eligible.size.toString() + " tests • " + solved + "/" + total + " solved • includes unclassified tests; explicit other-exam markers are excluded",
                0, total, (total - solved).coerceAtLeast(0)) {
                queryRunnable?.let { queryHandler.removeCallbacks(it) }; queryRunnable = null
                pendingQuery = ""; query = ""; if (search.text.isNotEmpty()) search.setText("")
                selectedTests = eligible; selectedGroup = null; selectedTopic = null; selectedSubtopic = null
                selectedBrowseSystem = null; browseRoute = MedicalTaxonomyRoute.ALL; render()
            })
        }
        buckets.forEach { bucket ->
'''
    rep(p, old_group, new_group, "all eligible MBBS imported tests entry")

    g=g.replace('versionCode = 833','versionCode = 834',1).replace('versionName = "8.3.747"','versionName = "8.3.748"',1)
    gp.write_text(g,encoding="utf-8")
    for name in ("RovexPhase22HomeAndStudyToolsContractTest.kt","RovexQBankExplorerAndInteractiveGraphContractTest.kt"):
        f=root/"app/src/test/java/com/localqbank/library"/name
        t=f.read_text(encoding="utf-8").replace("versionCode = 833","versionCode = 834")
        escaped_old = 'versionName = ' + chr(92) + '"8.3.747' + chr(92) + '"'
        escaped_new = 'versionName = ' + chr(92) + '"8.3.748' + chr(92) + '"'
        t=t.replace(escaped_old, escaped_new)
        f.write_text(t,encoding="utf-8")
    device_path=root/"app/src/androidTest/java/com/localqbank/library/RovexQBankExplorerInstrumentedTest.kt"
    device=device_path.read_text(encoding="utf-8")
    marker="    @Test fun explorerLoadsSearchesAndScrollsWithoutNestedVerticalScrollOwners() {"
    addition='''    @Test fun neetPgAndIniCetSelectorsBothOpenSubjectAndTopicPathways() {
        val instrumentation = InstrumentationRegistry.getInstrumentation()
        val context = instrumentation.targetContext
        val preferences = context.getSharedPreferences("qbank_exam_distribution", Context.MODE_PRIVATE)
        val oldTrack = preferences.getString("active_track", null)
        val oldProfile = currentBenExamProfile(context)
        try {
            listOf(QBankExamTrack.NEET_PG, QBankExamTrack.INI_CET).forEach { selected ->
                QBankExamTrackStore.select(context, selected)
                ActivityScenario.launch(ExamQBankDistributionActivity::class.java).use { scenario ->
                    awaitAdapterContent(scenario)
                    scenario.onActivity { activity ->
                        val status = activity.window.decorView.findViewWithTag<android.widget.TextView>("rovex_qbank_exam_status")
                        val exam = activity.window.decorView.findViewWithTag<android.widget.TextView>("rovex_exam_selector")
                        val filter = activity.window.decorView.findViewWithTag<android.widget.TextView>("rovex_question_filter_selector")
                        val browse = activity.window.decorView.findViewWithTag<android.widget.TextView>("rovex_browse_selector")
                        val list = activity.window.decorView.findViewWithTag<RecyclerView>("rovex_qbank_explorer_list")
                        assertTrue("selected exam status", status?.text?.contains(selected.label) == true)
                        assertTrue("exam popup reachable", exam != null)
                        assertTrue("question popup reachable", filter != null)
                        assertTrue("browse popup reachable", browse != null)
                        assertTrue("subject pathways visible", (list?.adapter?.itemCount ?: 0) >= 20)
                    }
                    var groupOpened = false
                    var adapterCount = 0
                    scenario.onActivity { activity ->
                        adapterCount = activity.window.decorView.findViewWithTag<RecyclerView>("rovex_qbank_explorer_list")!!.adapter!!.itemCount
                    }
                    for (position in 0 until adapterCount) {
                        scenario.onActivity { activity ->
                            activity.window.decorView.findViewWithTag<RecyclerView>("rovex_qbank_explorer_list")!!.scrollToPosition(position)
                        }
                        instrumentation.waitForIdleSync()
                        scenario.onActivity { activity ->
                            val list = activity.window.decorView.findViewWithTag<RecyclerView>("rovex_qbank_explorer_list")!!
                            val holder = list.findViewHolderForAdapterPosition(position)
                            if (holder?.itemView?.tag?.toString()?.startsWith("group:") == true) {
                                holder.itemView.performClick()
                                groupOpened = true
                            }
                        }
                        if (groupOpened) break
                    }
                    assertTrue("real specialty group pathway for " + selected.label, groupOpened)
                    instrumentation.waitForIdleSync()
                    scenario.onActivity { activity ->
                        val list = activity.window.decorView.findViewWithTag<RecyclerView>("rovex_qbank_explorer_list")!!
                        assertTrue("topic pathway for " + selected.label, list.adapter!!.itemCount > 3)
                    }
                }
            }
        } finally {
            setBenExamProfile(context, oldProfile)
            preferences.edit().let { editor ->
                if (oldTrack == null) editor.remove("active_track") else editor.putString("active_track", oldTrack)
                editor.apply()
            }
        }
    }

'''
    if "neetPgAndIniCetSelectorsBothOpenSubjectAndTopicPathways" not in device:
        if marker not in device: raise SystemExit("FATAL QBank instrumentation insertion point missing")
        device_path.write_text(device.replace(marker,addition+marker,1),encoding="utf-8")
    cp=root/"app/src/test/java/com/localqbank/library/RovexQBankExplorerAndInteractiveGraphContractTest.kt"
    c=cp.read_text(encoding="utf-8")
    marker="    @Test fun graphBoundsSortedSequenceBeforeTakingLastEvents() {"
    regression='''    @Test fun examAndQuestionNavigationUsesCompactPopupSelectors() {
        val activity = source("ExamQBankDistributionActivity.kt")
        assertTrue(activity.contains("showExamSelector()"))
        assertTrue(activity.contains("showQuestionFilter()"))
        assertTrue(activity.contains("showBrowseSelector()"))
        assertTrue(activity.contains("rovex_exam_selector"))
        assertTrue(activity.contains("rovex_question_filter_selector"))
        assertTrue(activity.contains("rovex_browse_selector"))
        assertFalse(activity.contains("FilterChip("))
        assertFalse(activity.contains("val tabs = LinearLayout(this)"))
        assertTrue(activity.contains("QBankExamTrackStore.select(this, next)"))
    }
    @Test fun mbbsImportedMetadataUsesBoundedSegmentedAliasEvidence() {
        val activity = source("ExamQBankDistributionActivity.kt")
        assertTrue(activity.contains("metadataSegments"))
        assertTrue(activity.contains("taxonomy.search(segment, 6)"))
        assertTrue(activity.contains("catalog.isCompatibleTrack(active, metadata)"))
        assertTrue(activity.contains("ranked.firstOrNull()?.node?.subject"))
        assertTrue(activity.contains("All eligible imported questions"))
        assertTrue(activity.contains("catalog.isCompatibleTrack(active, row.source"))
        assertTrue(activity.contains("includes unclassified tests; explicit other-exam markers are excluded"))
        assertTrue(activity.contains("Mixed / not confidently classified"))
    }

'''
    if "examAndQuestionNavigationUsesCompactPopupSelectors" not in c:
        if marker not in c: raise SystemExit("FATAL QBank contract insertion point missing")
        c=c.replace(marker,regression+marker,1)
    c=c.replace("versionCode = 833","versionCode = 834")
    escaped_old = 'versionName = ' + chr(92) + '"8.3.747' + chr(92) + '"'
    escaped_new = 'versionName = ' + chr(92) + '"8.3.748' + chr(92) + '"'
    c=c.replace(escaped_old, escaped_new)
    cp.write_text(c,encoding="utf-8")
    # The v8.3.748 screen intentionally replaces the old Compose chip rail with
    # native View selectors. Update the older generated-source contracts to test
    # the new UI and preserve the shared typography owner across both renderers.
    explorer_contract = cp.read_text(encoding="utf-8")
    stale_explorer = """        assertTrue(activity.contains("ComposeView"))
        assertTrue(activity.contains("FilterChip"))
        assertTrue(activity.contains("setViewCompositionStrategy"))
        assertFalse(activity.contains("globalSearch = false"))
        assertTrue(activity.contains("ComposeView"))
        assertTrue(activity.contains("FilterChip"))
        assertTrue(activity.contains("setViewCompositionStrategy"))
"""
    current_explorer = """        assertTrue(activity.contains("showExamSelector()"))
        assertTrue(activity.contains("showQuestionFilter()"))
        assertTrue(activity.contains("showBrowseSelector()"))
        assertTrue(activity.contains("rovex_exam_selector"))
        assertTrue(activity.contains("rovex_question_filter_selector"))
        assertTrue(activity.contains("rovex_browse_selector"))
        assertFalse(activity.contains("ComposeView"))
        assertFalse(activity.contains("FilterChip("))
        assertFalse(activity.contains("globalSearch = false"))
"""
    if stale_explorer in explorer_contract:
        explorer_contract = explorer_contract.replace(stale_explorer, current_explorer, 1)
    elif current_explorer not in explorer_contract:
        raise SystemExit("FATAL stale QBank Compose-only source contract changed unexpectedly")
    cp.write_text(explorer_contract, encoding="utf-8")

    pixel_test = root / "app/src/test/java/com/localqbank/library/RovexPixelDynamicThemeTypographyRegressionSourceTest.kt"
    pixel_source = pixel_test.read_text(encoding="utf-8")
    old_pixel_contract = """    @Test fun composeSurfacesShareThePixelTypeface() {
        assertTrue(source("ui/ai/BenAiComposeSurface.kt").contains("RovexVisualTypography.composeFontFamily(context)"))
        assertTrue(source("ExamQBankDistributionActivity.kt").contains("RovexVisualTypography.composeFontFamily(this@ExamQBankDistributionActivity)"))
    }
"""
    new_pixel_contract = """    @Test fun composeAndNativeViewSurfacesShareThePixelTypefaceOwner() {
        assertTrue(source("ui/ai/BenAiComposeSurface.kt").contains("RovexVisualTypography.composeFontFamily(context)"))
        val activity = source("ExamQBankDistributionActivity.kt")
        val engine = source("RovexThemeEngine.kt")
        val lifecycle = source("ResilienceManager.kt")
        assertTrue(activity.contains("RovexThemeTransition.prepareEntry"))
        assertTrue(engine.contains("RovexVisualTypography.applyPixelTypeface(view, activity, weight)"))
        assertTrue(lifecycle.contains("RovexThemeEngine.applyTypographyOnly(activity)"))
    }
"""
    if old_pixel_contract in pixel_source:
        pixel_source = pixel_source.replace(old_pixel_contract, new_pixel_contract, 1)
    elif new_pixel_contract not in pixel_source:
        raise SystemExit("FATAL stale Compose-only Pixel typography contract changed unexpectedly")
    pixel_test.write_text(pixel_source, encoding="utf-8")

    print("PASS: v8.3.748 QBank selectors and MBBS routing applied")
if __name__=="__main__":
    if len(sys.argv)!=2: raise SystemExit("usage: rovex_760_qbank_exam_selector_overlay.py PROJECT_ROOT")
    patch(Path(sys.argv[1]).resolve())
