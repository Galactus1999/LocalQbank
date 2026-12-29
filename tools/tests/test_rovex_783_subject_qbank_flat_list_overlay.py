#!/usr/bin/env python3
"""Phase 783 patch contract and idempotence test."""
from pathlib import Path
import importlib.util
import tempfile
import difflib

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location(
    "phase783", ROOT / ".github/ci/rovex_783_subject_qbank_flat_list_overlay.py"
)
MODULE = importlib.util.module_from_spec(SPEC)
MODULE.__dict__["__file__"] = str(ROOT / ".github/ci/rovex_783_subject_qbank_flat_list_overlay.py")
SPEC.loader.exec_module(MODULE)

FIXTURE = '''package com.localqbank.library
class ExamQBankDistributionActivity {
    private fun render() {
        val items = when {
            globalSearch -> globalSearchItems(active)
            selectedTests != null -> testItems(selectedTests!!)
            selectedGroup == null -> groupItems(active)
            selectedTopic != null -> subtopicItems(active)
            else -> topicItems(active)
        }
    }

    private data class BrowseConcept(val id: String)

    private fun groupItems(active: QBankExamTrack): List<DistributionItem> = buildList {
        buckets.forEach { bucket ->
            add(DistributionItem("group", bucket.name, "${bucket.topics.size} topic areas  •  ${bucket.rows.size} tests • $solved/$total solved", 0))
        }
    }

    /** Cross-cutting search is a second navigation lens over the same catalog. */
    private fun globalSearchItems(active: QBankExamTrack): List<DistributionItem> = emptyList()

    private fun testItems(matches: List<DashboardTestRow>): List<DistributionItem> = buildList {
        add(DistributionItem("back-tests", "← Back", "Return", 0))
        matches.forEach { row -> add(DistributionItem(row.testId, row.name, "", 0)) }
    }

    private inner class DistributionAdapter()
}
'''

def main():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        activity = root / "app/src/main/java/com/localqbank/library/ExamQBankDistributionActivity.kt"
        activity.parent.mkdir(parents=True)
        activity.write_text(FIXTURE, encoding="utf-8")
        instrumented = root / "app/src/androidTest/java/com/localqbank/library/RovexQBankExplorerInstrumentedTest.kt"
        instrumented.parent.mkdir(parents=True)
        instrumented.write_text('assertTrue("topic pathway for " + selected.label, list.adapter!!.itemCount > 3)', encoding="utf-8")
        MODULE.patch(root)
        before = {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}
        MODULE.patch(root)
        after = {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}
        if before != after:
            for changed in sorted(set(before) | set(after)):
                if before.get(changed) != after.get(changed):
                    print("IDEMPOTENCE DIFF:", changed)
                    print("".join(difflib.unified_diff(
                        before.get(changed, b"").decode("utf-8").splitlines(True),
                        after.get(changed, b"").decode("utf-8").splitlines(True),
                        fromfile="first-application", tofile="second-application"
                    )))
            raise AssertionError("Phase 783 is not idempotent")
        result = activity.read_text(encoding="utf-8")
        assert "testItems(bucket?.rows.orEmpty(), bucket)" in result
        assert "bucket.topics.forEach" not in result
        assert "All QBanks in" in result
        instrumented_result = instrumented.read_text(encoding="utf-8")
        assert "subject should open directly to its QBank list" in instrumented_result
        assert "topic pathway for" not in instrumented_result
        assert (root / "app/src/test/java/com/localqbank/library/QBankSubjectFlatListRegressionTest.kt").is_file()
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        activity = root / "app/src/main/java/com/localqbank/library/ExamQBankDistributionActivity.kt"
        activity.parent.mkdir(parents=True)
        alternate = FIXTURE.replace(
            "${bucket.topics.size} topic areas  •  ${bucket.rows.size} tests • $solved/$total solved",
            "${bucket.rows.size} tests • $solved/$total solved"
        )
        activity.write_text(alternate, encoding="utf-8")
        instrumented = root / "app/src/androidTest/java/com/localqbank/library/RovexQBankExplorerInstrumentedTest.kt"
        instrumented.parent.mkdir(parents=True)
        instrumented.write_text('assertTrue("topic pathway for " + selected.label, list.adapter!!.itemCount > 3)', encoding="utf-8")
        MODULE.patch(root)
        result = activity.read_text(encoding="utf-8")
        assert "topic areas" not in result
        assert '"${bucket.rows.size} QBanks • $solved/$total solved"' in result
    print("PASS: Phase 783 subject QBank list contract and idempotence.")

if __name__ == "__main__":
    main()
