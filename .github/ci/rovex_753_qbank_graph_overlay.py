#!/usr/bin/env python3
"""Apply the QBank explorer, accessible interactive graph and true Home footer CTA."""
from pathlib import Path
import sys
import zipfile
import base64
import io
import shutil

PATCH = Path(".github/ci/assets/rovex_753_qbank_graph_patch.zip")
ACTIVITY = Path("app/src/main/java/com/localqbank/library/ExamQBankDistributionActivity.kt")
GRAPH = Path("app/src/main/java/com/localqbank/library/TodayProgressGraphView.kt")
HOME = Path("app/src/main/java/com/localqbank/library/RovexHomeRevolution.kt")
CATALOG = Path("app/src/main/java/com/localqbank/library/ExamQBankDistributionRepository.kt")
GRADLE = Path("app/build.gradle.kts")
PHASE = Path("app/src/test/java/com/localqbank/library/RovexPhase22HomeAndStudyToolsContractTest.kt")
INSTRUMENTED = Path("app/src/androidTest/java/com/localqbank/library/RovexHomeCompactGeometryRegressionTest.kt")

def once(source, old, new, label):
    n = source.count(old)
    if n == 0 and new in source:
        return source
    if n != 1:
        raise SystemExit(f"ROVEX_753_{label}_ANCHOR_COUNT_{n}")
    return source.replace(old, new, 1)

def patch(root: Path):
    patch_file = root / PATCH
    parts = sorted(PATCH.parent.glob("rovex_753_qbank_graph_patch.part*"))
    if parts:
        encoded = "".join(part.read_text(encoding="ascii").strip() for part in parts)
        raw = base64.b64decode(encoded, validate=True)
        archive_source = io.BytesIO(raw)
    elif patch_file.is_file():
        archive_source = patch_file
    else:
        raise SystemExit("ROVEX_753_PATCH_ARCHIVE_MISSING")
    with zipfile.ZipFile(archive_source) as archive:
        bad = archive.testzip()
        if bad:
            raise SystemExit(f"ROVEX_753_PATCH_ARCHIVE_CORRUPT:{bad}")
        archive.extractall(root)

    activity_path = root / ACTIVITY
    activity = activity_path.read_text(encoding="utf-8")
    activity = once(activity, "taxonomy.classify(metadata, 8).map { it.node }",
                    "taxonomy.classify(metadata, 20).map { it.node }", "PG_TOPIC_COVERAGE")
    activity = once(activity,
        "val subtopicTopics = LinkedHashMap<String, Map<String, String>>()",
        "val subtopicTopics = LinkedHashMap<String, Set<Pair<String, String>>>()",
        "SUBTOPIC_MULTI_PARENT_TYPE")
    old = """val matches = catalog.classify(active, metadata, 10)
                topicMatches[row.testId] = matches.filter { it.topic.groupId == group.id }.map { it.topic.topic }.toSet()
                val matchedNodes = matches.filter { it.topic.groupId == group.id }
                subtopicTopics[row.testId] = matchedNodes.associate { it.topic.subtopic to it.topic.topic }"""
    new = """val matches = catalog.classify(active, metadata, 64)
                val subtopicMatches = catalog.classify(active, metadata, 64, requireSubtopicEvidence = true)
                topicMatches[row.testId] = matches.filter { it.topic.groupId == group.id }.map { it.topic.topic }.toSet()
                val matchedNodes = subtopicMatches.filter { it.topic.groupId == group.id }
                subtopicTopics[row.testId] = matchedNodes.map { it.topic.subtopic to it.topic.topic }.toSet()"""
    activity = once(activity, old, new, "SS_MULTI_TOPIC_EVIDENCE")
    activity = once(activity, "old.click === new.click",
                    "true /* callbacks are resolved from the current ListAdapter item */", "DIFF_CALLBACK_STABILITY")
    activity = once(activity, "holder.root.setOnClickListener { onClick(item) }",
                    "holder.root.setOnClickListener { val p = holder.bindingAdapterPosition; if (p != RecyclerView.NO_POSITION) onClick(getItem(p)) }",
                    "CURRENT_ADAPTER_POSITION")
    activity = once(activity, 'DistributionItem("back", "← All ',
                    'DistributionItem("back:${bucket.id}", "← All ', "BACK_GROUP_KEY")
    activity = once(activity, 'DistributionItem("back-topic", "← ',
                    'DistributionItem("back-topic:${bucket.id}:${selectedTopic}", "← ', "BACK_TOPIC_KEY")
    activity = once(activity, 'DistributionItem("back-tests", "← Back to distribution"',
                    'DistributionItem("back-tests:${selectedGroup}:${selectedTopic}:${selectedSubtopic}", "← Back to distribution"', "BACK_TESTS_KEY")
    # Search and list identity must stay stable under fast typing/filter changes.
    activity = once(activity, "private var query = \"\"",
                    "private var query = \"\"\n    private var pendingQuery = \"\"\n    private val searchHandler = Handler(Looper.getMainLooper())\n    private var searchRunnable: Runnable? = null",
                    "SEARCH_DEBOUNCE_STATE")
    activity = once(activity, "import android.os.Bundle",
                    "import android.os.Bundle\nimport android.os.Handler\nimport android.os.Looper\nimport android.os.Process",
                    "SEARCH_DEBOUNCE_IMPORTS")
    activity = once(activity, 'Thread(r, "qbank-distribution-index").apply { isDaemon = true }',
                    'Thread({ Process.setThreadPriority(Process.THREAD_PRIORITY_BACKGROUND); r.run() }, "qbank-distribution-index").apply { isDaemon = true }',
                    "BACKGROUND_PRIORITY")
    activity = once(activity,
        "override fun onTextChanged(s: CharSequence?, start: Int, before: Int, count: Int) { query = s?.toString().orEmpty().trim(); render() }",
        "override fun onTextChanged(s: CharSequence?, start: Int, before: Int, count: Int) { pendingQuery = s?.toString().orEmpty().trim(); searchRunnable?.let { searchHandler.removeCallbacks(it) }; val task = Runnable { query = pendingQuery; render() }; searchRunnable = task; searchHandler.postDelayed(task, 180L) }",
        "SEARCH_DEBOUNCE")
    activity = once(activity, "loadGeneration++\n        worker.shutdownNow()",
                    "loadGeneration++\n        searchRunnable?.let { searchHandler.removeCallbacks(it) }\n        searchHandler.removeCallbacksAndMessages(null)\n        worker.shutdownNow()",
                    "SEARCH_LIFECYCLE")
    activity = once(activity, 'hint = "Search subjects, topics, subtopics or tests"',
                    'tag = "rovex_qbank_explorer_search"; hint = "Find a disease, procedure, topic or QBank test"',
                    "SEARCH_TAG")
    activity = once(activity, "list = RecyclerView(this).apply {",
                    "list = RecyclerView(this).apply {\n            tag = \"rovex_qbank_explorer_list\"",
                    "LIST_TAG")
    activity = once(activity,
        "val filtered = items.filter { item ->",
        "val filtered = items.filter { item ->",
        "SEARCH_RESULT_CAP_ANCHOR")
    activity = once(activity,
        "        adapter.submitList(filtered)",
        "        adapter.submitList(filtered.take(120))",
        "SEARCH_RESULT_CAP")
    activity_path.write_text(activity, encoding="utf-8")

    catalog_path = root / CATALOG
    catalog = catalog_path.read_text(encoding="utf-8")
    catalog = once(catalog, "ranked.take(limit.coerceIn(1, 10))",
                    "ranked.take(limit.coerceIn(1, 64))", "CLASSIFIER_RESULT_CAP")
    catalog_path.write_text(catalog, encoding="utf-8")

    graph_path = root / GRAPH
    graph = graph_path.read_text(encoding="utf-8")
    graph = once(graph, "import android.view.View",
                 "import android.view.View\nimport android.view.accessibility.AccessibilityEvent",
                 "GRAPH_ACCESSIBILITY_IMPORT")
    graph = once(graph, "invalidate(); performClick(); return true",
                 "invalidate(); performClick(); sendAccessibilityEvent(AccessibilityEvent.TYPE_VIEW_SELECTED); return true",
                 "GRAPH_SELECTION_EVENT")
    graph = once(graph, "val left = dp(39f); val right = max(left + 1f, width - dp(12f))",
                 "val left = dp(43f); val right = max(left + 1f, width - dp(12f))", "GRAPH_AXIS_LEFT")
    graph = once(graph, "val top = dp(18f); val bottom = max(top + 1f, height - dp(34f))",
                 "val top = dp(27f); val bottom = max(top + 1f, height - dp(46f))", "GRAPH_AXIS_BOTTOM")
    graph = once(graph, "height - dp(8f)", "height - dp(19f)", "GRAPH_TIME_TICKS")
    axis_anchor = '        canvas.drawText(timeFormat.format(Date(end)), right, height - dp(19f), text)\n'
    axis_labels = axis_anchor + '''        text.textSize = dp(8f); text.color = ThemeManager.muted(context); text.textAlign = Paint.Align.RIGHT
        canvas.drawText("TIME", right, height - dp(5f), text)
        canvas.save(); canvas.rotate(-90f, dp(9f), (top + bottom) / 2f)
        text.textAlign = Paint.Align.CENTER
        canvas.drawText("ACCURACY", dp(9f), (top + bottom) / 2f, text); canvas.restore()
'''
    graph = once(graph, axis_anchor, axis_labels, "GRAPH_AXIS_TITLES")
    graph = once(graph, ".takeLast(240)", ".takeLast(120)", "GRAPH_BOUNDED_POINTS")
    graph = once(graph,
        "val ratio = if (total == 1 || points.last().at == firstAt) index.toFloat() / (total - 1).coerceAtLeast(1) else ((point.at - firstAt) / span).coerceIn(0f, 1f)",
        "val ratio = if (total == 1) 0.5f else if (points.last().at == firstAt) index.toFloat() / (total - 1).coerceAtLeast(1) else ((point.at - firstAt) / span).coerceIn(0f, 1f)",
        "GRAPH_SINGLE_POINT_CENTER")
    if not all(token in graph for token in ("override fun onTouchEvent", "drawTooltip", 'drawText("TIME"', 'drawText("ACCURACY"', 'intArrayOf(100, 50, 0)', "drawLightCurtain", "AccessibilityEvent.TYPE_VIEW_SELECTED")):
        raise SystemExit("ROVEX_753_GRAPH_INTERACTION_AXES_OR_LIGHT_CURTAIN_MISSING")
    graph_path.write_text(graph, encoding="utf-8")

    # The source patch is intentionally a projection over the existing data owner.
    activity = once(activity, "val topicRows = selectedTopic?.let { rowsByTopic[bucket.id to it] }.orEmpty()",
                    "val topicRows = selectedTopic?.let { rowsByTopic[bucket.id to it] }.orEmpty()", "TOPIC_LIST_ANCHOR")
    home_path = root / HOME
    home = home_path.read_text(encoding="utf-8")
    home = once(home,
        '        progress.addView(progressGraph,LinearLayout.LayoutParams(-1,d(80,a)).apply{topMargin=d(7,a)})\n',
        '        progress.addView(progressGraph,LinearLayout.LayoutParams(-1,d(142,a)).apply{topMargin=d(7,a)})\n',
        "GRAPH_HEIGHT")
    home = once(home,
        "        // ROVEX_751_CONTINUE_QBANK_BELOW_TODAY_GRAPH: primary resume action follows the graph.\n        progress.addView(continueButton,LinearLayout.LayoutParams(-1,d(52,a)).apply{topMargin=d(8,a)})\n",
        "", "REMOVE_IN_CARD_CTA")
    anchor = '        content.addView(withMotionSurface(progress,a,"today-progress",18f),LinearLayout.LayoutParams(-1,-2).apply{bottomMargin=d(7,a)})\n'
    if "ROVEX_753_CONTINUE_QBANK_OUTSIDE_TODAY_CARD" not in home:
        home = once(home, anchor, anchor +
            "        // ROVEX_753_CONTINUE_QBANK_OUTSIDE_TODAY_CARD: resume is a sibling action below the graph panel.\n" +
            "        content.addView(continueButton,LinearLayout.LayoutParams(-1,d(52,a)).apply{topMargin=d(0,a);bottomMargin=d(9,a)})\n",
            "PLACE_SIBLING_CTA")
    elif home.count("content.addView(continueButton") != 1:
        raise SystemExit("ROVEX_753_EXTERNAL_CTA_DUPLICATED")
    home_path.write_text(home, encoding="utf-8")

    gradle_path = root / GRADLE
    gradle = gradle_path.read_text(encoding="utf-8")
    gradle = once(gradle, "versionCode = 827", "versionCode = 829", "VERSION_CODE")
    gradle = once(gradle, 'versionName = "8.3.741"', 'versionName = "8.3.743"', "VERSION_NAME")
    gradle_path.write_text(gradle, encoding="utf-8")

    phase_path = root / PHASE
    phase = phase_path.read_text(encoding="utf-8")
    phase = once(phase, "versionCode = 827", "versionCode = 829", "PHASE_VERSION_CODE")
    phase = once(phase, 'versionName = \\"8.3.741\\"', 'versionName = \\"8.3.743\\"', "PHASE_VERSION_NAME")
    phase_path.write_text(phase, encoding="utf-8")

    test_path = root / INSTRUMENTED
    test = test_path.read_text(encoding="utf-8")
    test = once(test, "graph.measuredHeight / activity.resources.displayMetrics.density <= 80f",
                "graph.measuredHeight / activity.resources.displayMetrics.density <= 142f", "GRAPH_HEIGHT_BUDGET")
    marker = '''                check(actionLocation[1] >= graphLocation[1] + graph.height) {'''
    replacement = '''                check(action.parent !== graph.parent) {
                    "Continue QBank must be outside the Today graph card, not a child of its panel"
                }
                check(actionLocation[1] >= graphLocation[1] + graph.height) {'''
    if "action.parent !== graph.parent" not in test:
        test = once(test, marker, replacement, "CTA_PARENT_ASSERTION")
    test_path.write_text(test, encoding="utf-8")
    if "holder.bindingAdapterPosition" not in activity or "Set<Pair<String, String>>" not in activity:
        raise SystemExit("ROVEX_753_QBANK_VIRTUALIZATION_OR_MULTI_PARENT_INDEX_MISSING")
    if not all(token in activity for token in ("globalSearchItems", "take(120 - size)", "Other tests in this pathway", "Mixed / not confidently classified")):
        raise SystemExit("ROVEX_753_QBANK_SEARCH_OR_RECOVERY_LANE_MISSING")
    if not all(token in home for token in ("ROVEX_753_CONTINUE_QBANK_OUTSIDE_TODAY_CARD", "d(142,a)", "content.addView(continueButton)")) or "progress.addView(continueButton" in home:
        raise SystemExit("ROVEX_753_HOME_CTA_PLACEMENT_FAILED")
    if not (root / "app/src/test/java/com/localqbank/library/RovexQBankExplorerAndInteractiveGraphContractTest.kt").is_file():
        raise SystemExit("ROVEX_753_QBANK_JVM_CONTRACT_MISSING")
    if not (root / "app/src/androidTest/java/com/localqbank/library/RovexTodayProgressGraphInstrumentedTest.kt").is_file():
        raise SystemExit("ROVEX_753_GRAPH_INSTRUMENTATION_MISSING")
    if not (root / "app/src/androidTest/java/com/localqbank/library/RovexQBankExplorerInstrumentedTest.kt").is_file():
        raise SystemExit("ROVEX_753_QBANK_INSTRUMENTATION_MISSING")
    print("PASS: QBank Explorer, multi-topic evidence index, background search, virtualized scrolling, accessible Aurora graph and external Continue QBank; v8.3.743/code 829")

if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: rovex_753_qbank_graph_overlay.py PROJECT_DIR")
    patch(Path(sys.argv[1]).resolve())
