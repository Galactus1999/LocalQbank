#!/usr/bin/env python3
"""Apply the QBank explorer, accessible interactive graph and true Home footer CTA."""
from pathlib import Path
import sys
import zipfile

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
    if not patch_file.is_file():
        raise SystemExit("ROVEX_753_PATCH_ARCHIVE_MISSING")
    with zipfile.ZipFile(patch_file) as archive:
        bad = archive.testzip()
        if bad:
            raise SystemExit(f"ROVEX_753_PATCH_ARCHIVE_CORRUPT:{bad}")
        archive.extractall(root)

    activity_path = root / ACTIVITY
    activity = activity_path.read_text(encoding="utf-8")
    activity = once(activity, "taxonomy.classify(metadata, 8).map { it.node }",
                    "taxonomy.classify(metadata, 20).map { it.node }", "PG_TOPIC_COVERAGE")
    old = """val matches = catalog.classify(active, metadata, 10)
                topicMatches[row.testId] = matches.filter { it.topic.groupId == group.id }.map { it.topic.topic }.toSet()
                val matchedNodes = matches.filter { it.topic.groupId == group.id }
                subtopicTopics[row.testId] = matchedNodes.associate { it.topic.subtopic to it.topic.topic }"""
    new = """val matches = catalog.classify(active, metadata, 64)
                val subtopicMatches = catalog.classify(active, metadata, 64, requireSubtopicEvidence = true)
                topicMatches[row.testId] = matches.filter { it.topic.groupId == group.id }.map { it.topic.topic }.toSet()
                val matchedNodes = subtopicMatches.filter { it.topic.groupId == group.id }
                subtopicTopics[row.testId] = matchedNodes.associate { it.topic.subtopic to it.topic.topic }"""
    activity = once(activity, old, new, "SS_MULTI_TOPIC_EVIDENCE")
    activity = once(activity, "old.click === new.click",
                    "true /* stable item content; callbacks are keyed by navigation identity */", "DIFF_CALLBACK_STABILITY")
    activity = once(activity, 'DistributionItem("back", "← All ',
                    'DistributionItem("back:${bucket.id}", "← All ', "BACK_GROUP_KEY")
    activity = once(activity, 'DistributionItem("back-topic", "← ',
                    'DistributionItem("back-topic:${bucket.id}:${selectedTopic}", "← ', "BACK_TOPIC_KEY")
    activity = once(activity, 'DistributionItem("back-tests", "← Back to distribution"',
                    'DistributionItem("back-tests:${selectedGroup}:${selectedTopic}:${selectedSubtopic}", "← Back to distribution"', "BACK_TESTS_KEY")
    activity_path.write_text(activity, encoding="utf-8")

    catalog_path = root / CATALOG
    catalog = catalog_path.read_text(encoding="utf-8")
    catalog = once(catalog, "ranked.take(limit.coerceIn(1, 10))",
                    "ranked.take(limit.coerceIn(1, 64))", "CLASSIFIER_RESULT_CAP")
    catalog_path.write_text(catalog, encoding="utf-8")

    graph_path = root / GRAPH
    graph = graph_path.read_text(encoding="utf-8")
    graph = once(graph,
        "                invalidate(); performClick(); return true",
        """                plotted.getOrNull(selectedIndex)?.let { point ->
                    contentDescription = "${timeFormat.format(Date(point.at))}. ${String.format(Locale.getDefault(), "%.1f", point.accuracy)} percent accuracy. ${point.solved} questions answered. Last answer ${if (point.correct) "correct" else "incorrect"}."
                }
                invalidate(); performClick(); return true""",
        "GRAPH_ACCESSIBILITY_SELECTION")
    graph_path.write_text(graph, encoding="utf-8")

    home_path = root / HOME
    home = home_path.read_text(encoding="utf-8")
    home = once(home,
        "        // ROVEX_751_CONTINUE_QBANK_BELOW_TODAY_GRAPH: primary resume action follows the graph.\n        progress.addView(continueButton,LinearLayout.LayoutParams(-1,d(52,a)).apply{topMargin=d(8,a)})\n",
        "", "REMOVE_IN_CARD_CTA")
    anchor = '        content.addView(withMotionSurface(progress,a,"today-progress",18f),LinearLayout.LayoutParams(-1,-2).apply{bottomMargin=d(7,a)})\n'
    home = once(home, anchor, anchor +
        "        // ROVEX_753_CONTINUE_QBANK_OUTSIDE_TODAY_CARD: resume is a sibling action below the graph panel.\n" +
        "        content.addView(continueButton,LinearLayout.LayoutParams(-1,d(52,a)).apply{topMargin=d(0,a);bottomMargin=d(9,a)})\n",
        "PLACE_SIBLING_CTA")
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
    marker = '''                check(actionLocation[1] >= graphLocation[1] + graph.height) {'''
    replacement = '''                check(action.parent !== graph.parent) {
                    "Continue QBank must be outside the Today graph card, not a child of its panel"
                }
                check(actionLocation[1] >= graphLocation[1] + graph.height) {'''
    test = once(test, marker, replacement, "CTA_PARENT_ASSERTION")
    test_path.write_text(test, encoding="utf-8")
    print("PASS: QBank explorer, evidence-bounded topic indexing, interactive accuracy graph and external Continue QBank footer applied; version 8.3.743 / code 829")

if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: rovex_753_qbank_graph_overlay.py PROJECT_DIR")
    patch(Path(sys.argv[1]).resolve())
