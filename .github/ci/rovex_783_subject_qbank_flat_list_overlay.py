#!/usr/bin/env python3
"""Phase 783: show every subject-assigned QBank without topic gating."""
from pathlib import Path
import re
import sys

BASE = Path("app/src/main/java/com/localqbank/library")

RENDER = r'''    private fun render() {
        val active = track ?: return
        if (indexedTrack != active || indexedRows !== rows) { if (!isLoading) loadRows(); return }
        status.text = active.label + "  •  " + rows.size + " imported tests  •  Search and filter across your library"
        refreshSelectorLabels()
        val globalSearch = query.isNotBlank() && selectedTests == null
        val items = when {
            globalSearch -> globalSearchItems(active)
            selectedTests != null -> testItems(selectedTests!!)
            selectedGroup != null -> {
                val bucket = buckets.firstOrNull { it.id == selectedGroup }
                testItems(bucket?.rows.orEmpty(), bucket)
            }
            browseRoute != MedicalTaxonomyRoute.ALL -> routeItems(active)
            else -> groupItems(active)
        }
        val filtered = items.filter { item ->
            val matchesQuery = globalSearch || query.isBlank() || item.title.contains(query, true) || item.subtitle.contains(query, true)
            val matchesLens = item.kind != 0 || when (lens) { Lens.ALL -> true; Lens.AVAILABLE -> item.count > 0; Lens.UNSOLVED -> item.unsolved > 0 }
            matchesQuery && matchesLens
        }
        adapter.submitList(filtered) { if (!isFinishing && !isDestroyed) list.scrollToPosition(0) }
    }

'''
TEST_ITEMS = r'''    private fun testItems(
        matches: List<DashboardTestRow>,
        subjectBucket: QBankDistributionBucket? = null
    ): List<DistributionItem> = buildList {
        val isSubjectList = subjectBucket != null
        add(DistributionItem("back-tests",
            if (isSubjectList) "← All subjects / groups" else "← Back to distribution",
            if (isSubjectList) "Return to the exam overview" else "Return to the selected pathway",
            0) {
            selectedTests = null
            selectedSubtopic = null
            selectedTopic = null
            if (isSubjectList) selectedGroup = null
            render()
        })
        val heading = subjectBucket?.let { "All QBanks in ${it.name}" }
            ?: if (selectedGroup != null) "Selected QBanks" else "Available QBanks"
        add(DistributionItem("tests-heading", heading, "${matches.size} QBanks", 1))
        matches.sortedBy { it.name.lowercase() }.forEach { row ->
            add(DistributionItem("test:${row.testId}", row.name,
                "${row.source} • ${row.total} questions • ${row.solved} solved",
                0, row.total.coerceAtLeast(0), (row.total - row.solved).coerceAtLeast(0)) {
                startActivity(Intent(this@ExamQBankDistributionActivity, QuizActivity::class.java)
                    .putExtra("testId", row.testId)
                    .putExtra("title", row.name)
                    .putExtra("position", row.position.coerceAtLeast(0)))
            })
        }
        if (matches.isEmpty()) add(DistributionItem("empty",
            if (isSubjectList) "No QBanks assigned to this subject yet" else "No QBanks in this selection",
            "Check Mixed / not confidently classified or All eligible imported QBanks for material without a reliable subject match.",
            2))
    }

'''

def replace_region(path: Path, start: str, end: str, replacement: str, label: str) -> None:
    source = path.read_text(encoding="utf-8")
    if replacement in source:
        return
    if source.count(start) != 1 or source.count(end) != 1:
        raise SystemExit(f"{label}: expected exactly one start/end anchor")
    begin = source.index(start)
    finish = source.index(end, begin + len(start))
    if finish <= begin:
        raise SystemExit(f"{label}: invalid replacement range")
    path.write_text(source[:begin] + replacement + source[finish:], encoding="utf-8")

def replace_once(path: Path, old: str, new: str, label: str) -> None:
    source = path.read_text(encoding="utf-8")
    if new in source:
        return
    if source.count(old) != 1:
        raise SystemExit(f"{label}: expected exactly one anchor, found {source.count(old)}")
    path.write_text(source.replace(old, new, 1), encoding="utf-8")

def replace_topic_summary(path: Path) -> None:
    source = path.read_text(encoding="utf-8")
    start = source.find("    private fun groupItems(")
    end = source.find("    /** Cross-cutting search", start)
    if start < 0 or end < 0:
        raise SystemExit("remove taxonomy coverage from subject summaries: groupItems region missing")
    block = source[start:end]
    if '"${bucket.rows.size} QBanks • $solved/$total solved"' in block:
        return
    pattern = r'[^"\n]*(?:\$\{bucket\.topics\.size\}|\$\{bucket\.rows\.size\})[^"\n]*\$solved/\$total solved"'
    replacement = '"${bucket.rows.size} QBanks • $solved/$total solved"'
    updated, count = re.subn(pattern, replacement, block, count=1)
    if count == 0:
        if "topic areas" in block:
            raise SystemExit("remove taxonomy coverage from subject summaries: summary format was not recognized")
        return
    path.write_text(source[:start] + updated + source[end:], encoding="utf-8")

def patch(root: Path) -> None:
    activity = root / BASE / "ExamQBankDistributionActivity.kt"
    if not activity.is_file():
        raise SystemExit(f"Phase 783: missing Activity source: {activity}")
    replace_region(activity, "    private fun render() {", "    private data class BrowseConcept(", RENDER,
                   "flatten subject selection")
    replace_topic_summary(activity)
    replace_region(activity, "    private fun testItems(matches: List<DashboardTestRow>): List<DistributionItem> = buildList {",
                   "    private inner class DistributionAdapter(", TEST_ITEMS,
                   "render every QBank directly inside a subject")

    instrumented = root / "app/src/androidTest/java/com/localqbank/library/RovexQBankExplorerInstrumentedTest.kt"
    replace_once(instrumented,
        'assertTrue("topic pathway for " + selected.label, list.adapter!!.itemCount > 3)',
        '''assertTrue("subject should open directly to its QBank list for " + selected.label, list.adapter!!.itemCount >= 3)
                        val heading = list.findViewHolderForAdapterPosition(1)
                        assertTrue("subject QBank list heading", heading?.itemView?.tag == "tests-heading")''',
        "update subject drill-down instrumentation contract")

    test = root / "app/src/test/java/com/localqbank/library/QBankSubjectFlatListRegressionTest.kt"
    test.parent.mkdir(parents=True, exist_ok=True)
    content = r'''package com.localqbank.library

import java.io.File
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class QBankSubjectFlatListRegressionTest {
    private fun activity() = File("src/main/java/com/localqbank/library/ExamQBankDistributionActivity.kt").readText()

    @Test fun openingASubjectShowsItsCompleteQBankListWithoutTopicOrSubtopicFiltering() {
        val source = activity()
        val render = source.substringAfter("private fun render() {").substringBefore("private data class BrowseConcept")
        assertTrue(render.contains("selectedGroup != null"))
        assertTrue(render.contains("testItems(bucket?.rows.orEmpty(), bucket)"))
        assertFalse(render.contains("selectedTopic != null -> subtopicItems(active)"))
        val tests = source.substringAfter("private fun testItems(").substringBefore("private inner class DistributionAdapter")
        assertTrue(tests.contains("matches.sortedBy"))
        assertTrue(tests.contains("subjectBucket?.let"))
        assertTrue(tests.contains("All QBanks in"))
        assertFalse(tests.contains("rowsByTopic"))
        assertFalse(tests.contains("rowsBySubtopic"))
        val instrumented = File("src/androidTest/java/com/localqbank/library/RovexQBankExplorerInstrumentedTest.kt").readText()
        assertTrue(instrumented.contains("subject should open directly to its QBank list"))
        assertTrue(instrumented.contains("tests-heading"))
    }

    @Test fun subjectSummariesShowQBankCountsRatherThanTaxonomyCoverage() {
        val source = activity()
        val groups = source.substringAfter("private fun groupItems(").substringBefore("/** Cross-cutting search")
        assertTrue(groups.contains("bucket.rows.size"))
        assertTrue(groups.contains("QBanks"))
        assertFalse(groups.contains("topic areas"))
    }

    @Test fun ambiguousAndUnmatchedQBanksRemainReachableWithoutFalseSubjectAssignment() {
        val source = activity()
        val groups = source.substringAfter("private fun groupItems(").substringBefore("/** Cross-cutting search")
        assertTrue(groups.contains("All eligible imported QBanks"))
        assertTrue(groups.contains("Mixed / not confidently classified"))
    }
}
'''
    if test.exists() and test.read_text(encoding="utf-8") != content:
        raise SystemExit("Phase 783: regression test exists with unexpected content")
    if not test.exists():
        test.write_text(content, encoding="utf-8")
    print("PASS: Phase 783 direct subject-to-QBank list and regression contract applied.")

if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: rovex_783_subject_qbank_flat_list_overlay.py PROJECT_DIR")
    patch(Path(sys.argv[1]).resolve())
