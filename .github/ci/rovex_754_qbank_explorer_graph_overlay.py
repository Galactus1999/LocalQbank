#!/usr/bin/env python3
"""QBank explorer virtualization and interactive Today graph: v8.3.741 -> v8.3.743."""
from base64 import b64decode
from io import BytesIO
import lzma
import tarfile
from pathlib import Path
import sys
import shutil

BASE = Path("app/src/main/java/com/localqbank/library")
BUNDLE_DIR = Path(__file__).resolve().parent
BUNDLE_PARTS = [
    BUNDLE_DIR / "rovex_754_sources.part01",
    BUNDLE_DIR / "rovex_754_sources.part02",
    BUNDLE_DIR / "rovex_754_sources.part03",
    BUNDLE_DIR / "rovex_754_sources.part04a",
    BUNDLE_DIR / "rovex_754_sources.part04b",
    BUNDLE_DIR / "rovex_754_sources.part05",
]
DESTINATIONS = {
    "ExamQBankDistributionActivity.kt": BASE / "ExamQBankDistributionActivity.kt",
    "TodayProgressGraphView.kt": BASE / "TodayProgressGraphView.kt",
    "RovexQBankExplorerAndInteractiveGraphContractTest.kt": Path("app/src/test/java/com/localqbank/library/RovexQBankExplorerAndInteractiveGraphContractTest.kt"),
    "RovexTodayProgressGraphInstrumentedTest.kt": Path("app/src/androidTest/java/com/localqbank/library/RovexTodayProgressGraphInstrumentedTest.kt"),
}

def patch_home_graph_geometry_contract(root: Path) -> None:
    """Keep the emulator contract aligned with the intentional 142dp interactive graph."""
    test_path = root / "app/src/androidTest/java/com/localqbank/library/RovexHomeCompactGeometryRegressionTest.kt"
    if not test_path.is_file():
        raise SystemExit("FATAL Home graph geometry instrumentation contract is missing")
    test = test_path.read_text(encoding="utf-8")
    old = """                check(graph.measuredHeight / activity.resources.displayMetrics.density <= 80f) {
                    "Home progress graph exceeded compact height budget"
                }"""
    new = """                val graphHeightDp = graph.measuredHeight / activity.resources.displayMetrics.density
                check(graphHeightDp in 138f..146f) {
                    "Home progress graph must honor its 142dp interactive chart design; measured=" +
                        String.format("%.1f", graphHeightDp) + "dp"
                }"""
    if old in test:
        if test.count(old) != 1:
            raise SystemExit("FATAL ambiguous stale 80dp Home graph assertion")
        test = test.replace(old, new, 1)
        test_path.write_text(test, encoding="utf-8")
    elif new not in test:
        raise SystemExit("FATAL Home graph geometry contract changed; refusing a blind test rewrite")


def patch(root: Path) -> None:
    gradle = root / "app/build.gradle.kts"
    source = gradle.read_text(encoding="utf-8")
    patch_home_graph_geometry_contract(root)
    if 'versionCode = 829' in source and 'versionName = "8.3.743"' in source:
        activity = (root / DESTINATIONS["ExamQBankDistributionActivity.kt"]).read_text(encoding="utf-8")
        graph = (root / DESTINATIONS["TodayProgressGraphView.kt"]).read_text(encoding="utf-8")
        home = (root / BASE / "RovexHomeRevolution.kt").read_text(encoding="utf-8")
        qbank_test = BUNDLE_DIR / "RovexQBankExplorerInstrumentedTest.kt"
        if "RecyclerView" in activity and "Has questions" in activity and "globalSearchItems" in activity and "setSingleLine(true)" in activity and "singleLine = true" not in activity and "ROVEX_754_MAIN_THREAD_QBANK_CALLBACK" in activity and "Process.THREAD_PRIORITY_BACKGROUND" in activity and "onTouchEvent" in graph and "intArrayOf(100, 50, 0)" in graph and "if (total == 1) 0.5f else" in graph and "ROVEX_754_CONTINUE_QBANK_OUTSIDE_TODAY_PANEL" in home and (root / DESTINATIONS["RovexQBankExplorerAndInteractiveGraphContractTest.kt"]).is_file() and (root / DESTINATIONS["RovexTodayProgressGraphInstrumentedTest.kt"]).is_file() and (root / "app/src/androidTest/java/com/localqbank/library/RovexQBankExplorerInstrumentedTest.kt").is_file():
            print("PASS: v8.3.743 QBank explorer and interactive graph already applied")
            return
        raise SystemExit("FATAL partial v8.3.743 transformation")

    baseline_741 = 'versionCode = 827' in source and 'versionName = "8.3.741"' in source
    baseline_742 = 'versionCode = 828' in source and 'versionName = "8.3.742"' in source
    if not (baseline_741 or baseline_742):
        raise SystemExit("FATAL baseline mismatch; expected v8.3.741/code 827 or v8.3.742/code 828")
    if 'implementation("androidx.recyclerview:recyclerview:1.4.0")' not in source:
        raise SystemExit("FATAL RecyclerView dependency missing; refusing to add a parallel dependency")
    missing_parts = [part.name for part in BUNDLE_PARTS if not part.is_file()]
    if missing_parts:
        raise SystemExit(f"FATAL missing reviewed source bundle parts: {', '.join(missing_parts)}")
    encoded_bundle = "".join(part.read_text(encoding="ascii").strip() for part in BUNDLE_PARTS)

    with tarfile.open(fileobj=BytesIO(lzma.decompress(b64decode(encoded_bundle))), mode="r:") as archive:
        members = {member.name: member for member in archive.getmembers() if member.isfile()}
        for filename, destination in DESTINATIONS.items():
            member = members.get(filename)
            if member is None:
                raise SystemExit(f"FATAL source bundle missing {filename}")
            stream = archive.extractfile(member)
            if stream is None:
                raise SystemExit(f"FATAL source bundle member unreadable: {filename}")
            target = root / destination
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(stream.read())

    # Android TextView exposes setSingleLine(); there is no Kotlin singleLine property.
    activity_path = root / DESTINATIONS["ExamQBankDistributionActivity.kt"]
    activity = activity_path.read_text(encoding="utf-8")
    old_single = "textSize = 14f; singleLine = true"
    new_single = "textSize = 14f; setSingleLine(true)"
    if old_single in activity:
        if activity.count(old_single) != 1:
            raise SystemExit("FATAL ambiguous EditText single-line anchor")
        activity = activity.replace(old_single, new_single, 1)
        activity_path.write_text(activity, encoding="utf-8")
    elif new_single not in activity or "singleLine = true" in activity:
        raise SystemExit("FATAL EditText single-line contract changed")

    # QBankLoadingEngine delivers callbacks from its executor. Marshal the complete
    # callback before reading Activity state, mutating the index, or touching views.
    load_start = activity.index("    private fun loadRows() {")
    load_end = activity.index("    private fun resetIndex()", load_start)
    load_method = activity[load_start:load_end]
    if "ROVEX_754_MAIN_THREAD_QBANK_CALLBACK" not in load_method:
        new_method = """    private fun loadRows() {
        val generation = ++loadGeneration
        val activeTrack = track ?: QBankExamTrack.NEET_PG
        isLoading = true
        status.text = "Loading your exam workspace…"
        AppManagers.qbankLoading.loadDashboardRows { loaded ->
            // ROVEX_754_MAIN_THREAD_QBANK_CALLBACK: QBankLoadingEngine invokes this on its worker executor.
            runOnUiThread {
                if (isFinishing || isDestroyed || generation != loadGeneration) return@runOnUiThread
                rows = loaded
                resetIndex()
                worker.execute {
                    val indexResult = try {
                        buildIndex(activeTrack, loaded)
                    } catch (error: Exception) {
                        Log.e("ExamQBankDistribution", "Unable to prepare exam distribution index", error)
                        null
                    }
                    runOnUiThread {
                        if (isFinishing || isDestroyed || generation != loadGeneration) return@runOnUiThread
                        isLoading = false
                        val index = indexResult
                        if (index == null) {
                            status.text = "QBank index could not be prepared. Your imported QBanks remain unchanged."
                            adapter.submitList(listOf(DistributionItem("index-error", "Unable to build this view", "Reopen QBank to try again, or use Imported QBanks to access your tests.", 2)))
                            return@runOnUiThread
                        }
                        buckets = index.buckets
                        rowsByTopic = index.rowsByTopic
                        rowsBySubtopic = index.rowsBySubtopic
                        importedPathFacets = index.importedPathFacets
                        indexedTrack = track; indexedRows = rows
                        render()
                    }
                }
            }
        }
    }

"""
        activity = activity[:load_start] + new_method + activity[load_end:]
    activity = activity.replace("import android.os.Bundle", "import android.os.Bundle\nimport android.os.Process", 1) if "import android.os.Process" not in activity else activity
    old_worker = 'private val worker: ExecutorService = Executors.newSingleThreadExecutor { r -> Thread(r, "qbank-distribution-index").apply { isDaemon = true } }'
    new_worker = 'private val worker: ExecutorService = Executors.newSingleThreadExecutor { r -> Thread({ Process.setThreadPriority(Process.THREAD_PRIORITY_BACKGROUND); r.run() }, "qbank-distribution-index").apply { isDaemon = true } }'
    if old_worker in activity:
        activity = activity.replace(old_worker, new_worker, 1)
    elif new_worker not in activity:
        raise SystemExit("FATAL QBank background executor contract changed")
    activity = activity.replace('search = EditText(this).apply {\n            hint =', 'search = EditText(this).apply {\n            tag = "rovex_qbank_explorer_search"\n            hint =', 1)
    activity = activity.replace('list = RecyclerView(this).apply {', 'list = RecyclerView(this).apply {\n            tag = "rovex_qbank_explorer_list"', 1)
    activity_path.write_text(activity, encoding="utf-8")

    # Kotlin Sequence has no takeLast extension. Materialize the already-sorted,
    # filtered answer events before applying the 240-event retention bound.
    graph_path = root / DESTINATIONS["TodayProgressGraphView.kt"]
    graph = graph_path.read_text(encoding="utf-8")
    old_retention = 'records.asSequence().filter { it.first > 0L }.sortedBy { it.first }.takeLast(240).map { Point(it.first, it.second) }.toList()'
    new_retention = 'records.asSequence().filter { it.first > 0L }.sortedBy { it.first }.toList().takeLast(240).map { Point(it.first, it.second) }'
    if old_retention in graph:
        if graph.count(old_retention) != 1:
            raise SystemExit("FATAL ambiguous Today graph event-retention anchor")
        graph = graph.replace(old_retention, new_retention, 1)
        graph_path.write_text(graph, encoding="utf-8")
    elif new_retention not in graph:
        raise SystemExit("FATAL Today graph event-retention contract changed")

    old_ratio = "val ratio = if (total == 1 || lastAt == firstAt) index.toFloat() / (total - 1).coerceAtLeast(1) else ((point.at - firstAt).toFloat() / span).coerceIn(0f, 1f)"
    new_ratio = "val ratio = if (total == 1) 0.5f else if (lastAt == firstAt) index.toFloat() / (total - 1).coerceAtLeast(1) else ((point.at - firstAt).toFloat() / span).coerceIn(0f, 1f)"
    if old_ratio in graph:
        if graph.count(old_ratio) != 1:
            raise SystemExit("FATAL ambiguous single-answer graph geometry anchor")
        graph = graph.replace(old_ratio, new_ratio, 1)
    elif new_ratio not in graph:
        raise SystemExit("FATAL single-answer graph centering contract changed")
    graph_path.write_text(graph, encoding="utf-8")


    # Replace historical graph source assertions with contracts for the new renderer.
    visual_path = root / "app/src/test/java/com/localqbank/library/RovexHomeVisualRepairContractTest.kt"
    if visual_path.is_file():
        visual = visual_path.read_text(encoding="utf-8")
        if "todayGraphUsesAccessibleTimeAccuracyAxesAndLightCurtain" not in visual:
            start = visual.index("    @Test fun compactGraphUsesBoundedVerticesAndAnimatedHighlight() {")
            end = visual.index("    @Test fun qAndAHeaderMovesToolsIntoOverflowAndTruncatesTitle() {", start)
            replacement = """    @Test fun compactGraphUsesCachedGeometryAndAnimatedHighlight() {
        val graph=source("TodayProgressGraphView.kt")
        assertTrue(graph.contains("ensureGeometry(left, top, right, bottom)"))
        assertTrue(graph.contains("geometryPoints === points"))
        assertTrue(graph.contains("ensureShaders(top, bottom, accent, secondary)"))
        assertTrue(graph.contains("pathMeasure.setPath(curve, false)"))
        assertTrue(graph.contains("shimmerAnimator?.cancel()"))
        assertTrue(graph.contains("AnimationPolicy.enabled(context)"))
        val history=source("Last28StudyDaysGraphView.kt")
        assertTrue(history.contains("listOf(0, days.size/2, days.lastIndex)"))
        assertTrue(history.contains("PathMeasure(path,false)"))
        assertFalse(history.contains("DOT = DAILY ACCURACY"))
    }

    @Test fun todayGraphUsesAccessibleTimeAccuracyAxesAndLightCurtain() {
        val graph=source("TodayProgressGraphView.kt")
        assertTrue(graph.contains("drawText(\\\"TIME\\\""))
        assertTrue(graph.contains("drawText(\\\"ACCURACY\\\""))
        assertTrue(graph.contains("intArrayOf(100, 50, 0)"))
        assertTrue(graph.contains("SimpleDateFormat(\\\"HH:mm\\\""))
        assertTrue(graph.contains("override fun onTouchEvent"))
        assertTrue(graph.contains("drawTooltip"))
        assertTrue(graph.contains("AccessibilityEvent.TYPE_VIEW_SELECTED"))
        assertTrue(graph.contains("drawLightCurtain"))
        assertTrue(graph.contains("if (total == 1) 0.5f else"))
        assertTrue(graph.contains("setTodayProgress(records"))
    }

"""
            visual = visual[:start] + replacement + visual[end:]
            visual_path.write_text(visual, encoding="utf-8")

    # Copy the QBank screen runtime test into the extracted app source.
    qbank_test_asset = BUNDLE_DIR / "RovexQBankExplorerInstrumentedTest.kt"
    if not qbank_test_asset.is_file():
        raise SystemExit("FATAL missing QBank Explorer instrumentation test asset")
    qbank_test_target = root / "app/src/androidTest/java/com/localqbank/library/RovexQBankExplorerInstrumentedTest.kt"
    qbank_test_target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(qbank_test_asset, qbank_test_target)

    contract_path = root / DESTINATIONS["RovexQBankExplorerAndInteractiveGraphContractTest.kt"]
    contract = contract_path.read_text(encoding="utf-8")
    regression = '''    @Test fun graphBoundsSortedSequenceBeforeTakingLastEvents() {
        val graph = source("TodayProgressGraphView.kt")
        assertTrue(graph.contains("sortedBy { it.first }.toList().takeLast(240)"))
        assertFalse(graph.contains("sortedBy { it.first }.takeLast(240)"))
    }

'''
    marker = '    @Test fun graphHasRealTimeAndAccuracyAxesAndTouchInspection() {'
    if "graphBoundsSortedSequenceBeforeTakingLastEvents" not in contract:
        if marker not in contract:
            raise SystemExit("FATAL graph retention regression-test insertion point missing")
        contract = contract.replace(marker, regression + marker, 1)
        contract_path.write_text(contract, encoding="utf-8")

    source = source.replace('versionCode = 827', 'versionCode = 829', 1) if 'versionCode = 827' in source else source.replace('versionCode = 828', 'versionCode = 829', 1)
    source = source.replace('versionName = "8.3.741"', 'versionName = "8.3.743"', 1) if 'versionName = "8.3.741"' in source else source.replace('versionName = "8.3.742"', 'versionName = "8.3.743"', 1)
    gradle.write_text(source, encoding="utf-8")

    # Surgical Home edit: preserve all theme/lifecycle work from parallel PRs.
    home_path = root / BASE / "RovexHomeRevolution.kt"
    home = home_path.read_text(encoding="utf-8")
    marker = "ROVEX_754_CONTINUE_QBANK_OUTSIDE_TODAY_PANEL"
    if marker not in home:
        lines = home.splitlines()
        graph_lines = [i for i, line in enumerate(lines) if "progress.addView(progressGraph,LinearLayout.LayoutParams(-1,d(80,a))" in line]
        continue_lines = [i for i, line in enumerate(lines) if "progress.addView(continueButton,LinearLayout.LayoutParams" in line]
        old_comments = [i for i, line in enumerate(lines) if "ROVEX_751_CONTINUE_QBANK_BELOW_TODAY_GRAPH" in line]
        panel_lines = [i for i, line in enumerate(lines) if "content.addView(withMotionSurface(progress,a,\"today-progress\",18f)" in line]
        if len(graph_lines) != 1 or len(continue_lines) != 1 or len(old_comments) != 1 or len(panel_lines) != 1:
            raise SystemExit("FATAL Home graph/Continue QBank structure changed; refusing a broad rewrite")
        graph_index, panel_index = graph_lines[0], panel_lines[0]
        lines[graph_index] = lines[graph_index].replace("d(80,a)", "d(142,a)")
        remove_indices = sorted([continue_lines[0], old_comments[0]], reverse=True)
        for remove_index in remove_indices:
            lines.pop(remove_index)
        panel_index -= sum(1 for remove_index in remove_indices if remove_index < panel_index)
        lines.insert(panel_index + 1, "        // ROVEX_754_CONTINUE_QBANK_OUTSIDE_TODAY_PANEL: resume action is a sibling immediately below the graph card.")
        lines.insert(panel_index + 2, "        content.addView(continueButton,LinearLayout.LayoutParams(-1,d(52,a)).apply{topMargin=d(2,a);bottomMargin=d(9,a)})")
        home_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    elif "progress.addView(continueButton" in home or "d(80,a)" in home:
        raise SystemExit("FATAL partial Home Continue QBank transformation")

    contract = root / "app/src/test/java/com/localqbank/library/RovexPhase22HomeAndStudyToolsContractTest.kt"
    if contract.is_file():
        text = contract.read_text(encoding="utf-8")
        text = text.replace("versionCode = 827", "versionCode = 829").replace("versionCode = 828", "versionCode = 829")
        text = text.replace(r'versionName = \"8.3.741\"', r'versionName = \"8.3.743\"')
        text = text.replace(r'versionName = \"8.3.742\"', r'versionName = \"8.3.743\"')
        contract.write_text(text, encoding="utf-8")

    gradle_now = gradle.read_text(encoding="utf-8")
    activity = (root / DESTINATIONS["ExamQBankDistributionActivity.kt"]).read_text(encoding="utf-8")
    graph = (root / DESTINATIONS["TodayProgressGraphView.kt"]).read_text(encoding="utf-8")
    checks = [
        'versionCode = 829' in gradle_now,
        'versionName = "8.3.743"' in gradle_now,
        'applicationId = "com.localqbank.library"' in gradle_now,
        "RecyclerView" in activity and "globalSearchItems" in activity,
        "onTouchEvent" in graph and "intArrayOf(100, 50, 0)" in graph,
        "ROVEX_754_CONTINUE_QBANK_OUTSIDE_TODAY_PANEL" in (root / BASE / "RovexHomeRevolution.kt").read_text(encoding="utf-8"),
        (root / DESTINATIONS["RovexQBankExplorerAndInteractiveGraphContractTest.kt"]).is_file(),
        (root / DESTINATIONS["RovexTodayProgressGraphInstrumentedTest.kt"]).is_file(),
        (root / "app/src/androidTest/java/com/localqbank/library/RovexQBankExplorerInstrumentedTest.kt").is_file(),
        "ROVEX_754_MAIN_THREAD_QBANK_CALLBACK" in activity,
        "Process.THREAD_PRIORITY_BACKGROUND" in activity,
        "if (total == 1) 0.5f else" in graph,
    ]
    if not all(checks):
        raise SystemExit("FATAL v8.3.743 postcondition failed")
    print("PASS: v8.3.743 QBank explorer virtualization and interactive Today graph")

if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: rovex_754_qbank_explorer_graph_overlay.py PROJECT_DIR")
    patch(Path(sys.argv[1]).resolve())
