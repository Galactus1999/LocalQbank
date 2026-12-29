#!/usr/bin/env python3
"""Phase 782: separate QBank taxonomy indexing from UI and enforce latest-wins loading."""
from pathlib import Path
import re
import shutil
import sys

PAYLOAD = ".github/ci/payloads/QBankDistributionIndexPipeline.kt"
BASE = Path("app/src/main/java/com/localqbank/library")


def replace_once(path: Path, old: str, new: str, label: str) -> None:
    source = path.read_text(encoding="utf-8")
    if new:
        if new in source:
            return
    elif old not in source:
        return
    count = source.count(old)
    if count != 1:
        raise SystemExit(f"{label}: expected exactly one anchor, found {count}")
    path.write_text(source.replace(old, new, 1), encoding="utf-8")


def replace_region(path: Path, start: str, end: str, replacement: str, label: str, required=(), applied_marker: str = "") -> None:
    source = path.read_text(encoding="utf-8")
    if start not in source:
        if applied_marker and applied_marker in source:
            return
        raise SystemExit(f"{label}: source start anchor missing without its applied marker")
    if source.count(start) != 1 or source.count(end) != 1:
        raise SystemExit(f"{label}: expected one bounded region; source changed")
    begin = source.index(start)
    finish = source.index(end, begin + len(start))
    if finish <= begin:
        raise SystemExit(f"{label}: invalid region")
    old = source[begin:finish]
    missing = [marker for marker in required if marker not in old]
    if missing:
        raise SystemExit(f"{label}: missing reviewed source markers {missing}")
    path.write_text(source[:begin] + replacement + source[finish:], encoding="utf-8")


def patch(root: Path) -> None:
    payload = Path(__file__).resolve().parent / "payloads/QBankDistributionIndexPipeline.kt"
    if not payload.is_file():
        payload = root / PAYLOAD
    if not payload.is_file():
        raise SystemExit(f"Missing Phase 782 payload: {payload}")
    activity = root / BASE / "ExamQBankDistributionActivity.kt"
    target = root / BASE / "QBankDistributionIndexPipeline.kt"
    expected = payload.read_text(encoding="utf-8")
    if target.exists():
        if target.read_text(encoding="utf-8") != expected:
            raise SystemExit("Phase 782: pipeline file exists with unexpected content")
    else:
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(payload, target)

    source = activity.read_text(encoding="utf-8")
    if "private data class Bucket(" not in source and "QBankDistributionBucket" not in source:
        raise SystemExit("Phase 782: distribution Activity does not match the reviewed explorer baseline")

    replace_once(activity,
        "import java.util.concurrent.ExecutorService\nimport java.util.concurrent.Executors\n",
        "",
        "remove Activity-owned executor imports")

    replace_once(activity,
        "    private var isLoading = false\n",
        "    private var isLoading = false\n    private var distributionRequestId = 0L\n    private var screenStarted = false\n    private val distributionOwnerId = QBankDistributionLoadCoordinator.newOwnerId()\n    private val indexBuilder by lazy { QBankDistributionIndexBuilder(applicationContext) }\n",
        "attach process-level distribution pipeline")

    replace_once(activity,
        "    private var buckets: List<Bucket> = emptyList()\n",
        "    private var buckets: List<QBankDistributionBucket> = emptyList()\n",
        "use immutable pipeline bucket type")

    replace_region(activity,
        "    private val worker: ExecutorService = Executors.newSingleThreadExecutor",
        "    private data class DistributionItem(",
        """    private val density get() = resources.displayMetrics.density
    private fun dp(value: Int) = (value * density).toInt()
    private enum class Lens { ALL, AVAILABLE, UNSOLVED }
""",
        "replace Activity-local worker and single-entry process cache",
        ("cachedDistributionIndex", "DISTRIBUTION_INDEX_TTL_MS", "data class CachedDistributionIndex"),
        applied_marker="private val distributionOwnerId = QBankDistributionLoadCoordinator.newOwnerId()"
    )

    replace_once(activity,
        "        worker.shutdownNow()\n",
        "        QBankDistributionLoadCoordinator.cancel(distributionOwnerId, distributionRequestId)\n",
        "cancel only this Activity's latest index request")

    replace_once(activity,
        "    override fun onResume() {\n",
        """    override fun onStart() {
        super.onStart()
        screenStarted = true
    }

    override fun onStop() {
        screenStarted = false
        if (isLoading) {
            refreshAfterLibrary = true
            QBankDistributionLoadCoordinator.cancel(distributionOwnerId, distributionRequestId)
            distributionRequestId = 0L
            isLoading = false
        }
        super.onStop()
    }

    override fun onResume() {
""",
        "bind pipeline work to visible Activity lifecycle")

    new_methods = """    private fun loadRows() {
        val generation = ++loadGeneration
        val activeTrack = track ?: QBankExamTrack.NEET_PG
        QBankDistributionLoadCoordinator.cancel(distributionOwnerId, distributionRequestId)
        distributionRequestId = 0L
        isLoading = true
        status.text = "Loading your exam workspace…"
        AppManagers.qbankLoading.loadDashboardRows(onLoaded = { loaded ->
            runOnUiThread {
                if (isFinishing || isDestroyed || generation != loadGeneration) return@runOnUiThread
                if (!screenStarted) { refreshAfterLibrary = true; isLoading = false; return@runOnUiThread }
                rows = loaded
                resetIndex()
                adapter.submitList(emptyList())
                distributionRequestId = QBankDistributionLoadCoordinator.submit(
                    ownerId = distributionOwnerId,
                    cacheKey = { ensureActive -> activeTrack to indexBuilder.metadataKey(loaded, ensureActive) },
                    ttlMs = 300_000L,
                    rebind = { cached, ensureActive -> indexBuilder.rebind(cached, loaded, ensureActive) },
                    build = { ensureActive ->
                        indexBuilder.build(activeTrack, loaded, ensureActive)
                    },
                    onResult = { indexResult ->
                        runOnUiThread {
                            if (isFinishing || isDestroyed || generation != loadGeneration) return@runOnUiThread
                            if (!screenStarted) { refreshAfterLibrary = true; return@runOnUiThread }
                            isLoading = false
                            selectedTests = selectedTests?.mapNotNull { indexResult.rowsById[it.testId] }
                            buckets = indexResult.buckets
                            rowsByTopic = indexResult.rowsByTopic
                            rowsBySubtopic = indexResult.rowsBySubtopic
                            importedPathFacets = indexResult.importedPathFacets
                            indexedTrack = track
                            indexedRows = rows
                            render()
                        }
                    },
                    onError = { error ->
                        runOnUiThread {
                            if (isFinishing || isDestroyed || generation != loadGeneration) return@runOnUiThread
                            if (!screenStarted) { refreshAfterLibrary = true; return@runOnUiThread }
                            isLoading = false
                            ProductionCrashReporter.recordNonFatal(error, "QBANK_DISTRIBUTION_INDEX")
                            status.text = "QBank index could not be prepared. Your imported QBanks remain unchanged."
                            adapter.submitList(listOf(DistributionItem(
                                "index-error", "Unable to build this view",
                                "Retry loading the distribution, or use Imported QBanks to access your tests.",
                                2, click = { loadRows() }
                            )))
                        }
                    }
                )
            }
        }, onError = { error ->
            runOnUiThread {
                if (isFinishing || isDestroyed || generation != loadGeneration) return@runOnUiThread
                isLoading = false
                ProductionCrashReporter.recordNonFatal(error, "QBANK_DASHBOARD_LOAD")
                status.text = "Could not load your QBank data. Your imported QBanks remain unchanged."
                adapter.submitList(listOf(DistributionItem(
                    "load-error", "QBank data unavailable",
                    "Tap to retry loading your imported question banks.", 2, click = { loadRows() }
                )))
            }
        })
    }

    private fun resetIndex() {
        indexedTrack = null
        indexedRows = null
        buckets = emptyList()
        rowsByTopic = emptyMap()
        rowsBySubtopic = emptyMap()
        importedPathFacets = emptyMap()
    }

"""
    replace_region(activity,
        "    private fun metadataKey(sourceRows: List<DashboardTestRow>): List<MetadataKey> =",
        "    private fun render() {",
        new_methods,
        "move classification and row rebinding out of Activity",
        ("private fun rebindIndex", "private fun buildIndex", "private fun hasSpecificTopicEvidence", "private fun hasSpecificSubtopicEvidence"),
        applied_marker="QBankDistributionLoadCoordinator.submit("
    )

    activity_source = activity.read_text(encoding="utf-8")
    activity_source, renamed = re.subn(r"\bBucket\b", "QBankDistributionBucket", activity_source)
    if renamed:
        activity.write_text(activity_source, encoding="utf-8")

    # MBBS subjects are the primary browse unit: do not make a topic match a
    # prerequisite for listing a sub-QBank. Topic routes remain available separately.
    replace_once(activity,
        """            selectedGroup == null -> groupItems(active)
            selectedTopic != null -> subtopicItems(active)
            else -> topicItems(active)""",
        """            selectedGroup == null -> groupItems(active)
            active in listOf(QBankExamTrack.NEET_PG, QBankExamTrack.INI_CET) && selectedTopic == null -> subjectItems(active)
            selectedTopic != null -> subtopicItems(active)
            else -> topicItems(active)""",
        "route MBBS subject selection directly to all subject sub-QBanks")
    replace_once(activity,
        "    private fun topicItems(active: QBankExamTrack): List<DistributionItem> {",
        """    /**
     * MBBS subject browsing is intentionally subject-first. Every imported test set
     * assigned to the selected subject is listed directly; topic/subtopic inference
     * is optional navigation and must never gate access to a sub-QBank.
     */
    private fun subjectItems(active: QBankExamTrack): List<DistributionItem> {
        val bucket = buckets.firstOrNull { it.id == selectedGroup } ?: return emptyList()
        return buildList {
            add(DistributionItem("back-subjects", "← All subjects", "Return to the ${active.label} subject list", 0) {
                selectedGroup = null
                selectedTopic = null
                selectedSubtopic = null
                selectedTests = null
                render()
            })
            add(DistributionItem(
                "subject-subqbanks-heading:${bucket.id}",
                "Sub-QBanks in ${bucket.name}",
                "${bucket.rows.distinctBy { it.testId }.size} imported test sets • no topic classification required",
                1
            ))
            bucket.rows.distinctBy { it.testId }
                .sortedBy { it.name.lowercase(Locale.ROOT) }
                .forEach { row ->
                    add(DistributionItem(
                        "subject-subqbank:${bucket.id}:${row.testId}",
                        row.name,
                        "${row.source} • ${row.total} questions • ${row.solved} solved",
                        0,
                        row.total.coerceAtLeast(0),
                        (row.total - row.solved).coerceAtLeast(0)
                    ) {
                        startActivity(Intent(this@ExamQBankDistributionActivity, QuizActivity::class.java)
                            .putExtra("testId", row.testId)
                            .putExtra("title", row.name)
                            .putExtra("position", row.position.coerceAtLeast(0)))
                    })
                }
            if (bucket.rows.isEmpty()) {
                add(DistributionItem(
                    "subject-subqbanks-empty:${bucket.id}",
                    "No imported sub-QBanks classified under this subject",
                    "Other-exam and unclassified sets remain available through the all-imported route and Imported QBanks.",
                    2
                ))
            }
        }
    }

    private fun topicItems(active: QBankExamTrack): List<DistributionItem> {""",
        "add flat subject-owned sub-QBank list")
    instrumented = root / "app/src/androidTest/java/com/localqbank/library/RovexQBankExplorerInstrumentedTest.kt"
    replace_once(instrumented,
        "@Test fun neetPgAndIniCetSelectorsBothOpenSubjectAndTopicPathways()",
        "@Test fun neetPgAndIniCetSelectorsBothOpenSubjectAndFlatSubQBankLists()",
        "rename MBBS subject navigation runtime regression")
    replace_once(instrumented,
        """                    scenario.onActivity { activity ->
                        val list = activity.window.decorView.findViewWithTag<RecyclerView>("rovex_qbank_explorer_list")!!
                        assertTrue("topic pathway for " + selected.label, list.adapter!!.itemCount > 3)
                    }""",
        """                    scenario.onActivity { activity ->
                        val list = activity.window.decorView.findViewWithTag<RecyclerView>("rovex_qbank_explorer_list")!!
                        assertTrue("subject list contains back and heading rows", list.adapter!!.itemCount >= 3)
                        list.scrollToPosition(1)
                    }
                    instrumentation.waitForIdleSync()
                    scenario.onActivity { activity ->
                        val list = activity.window.decorView.findViewWithTag<RecyclerView>("rovex_qbank_explorer_list")!!
                        val headerTag = list.findViewHolderForAdapterPosition(1)?.itemView?.tag?.toString()
                        assertTrue("opening an MBBS subject shows its flat sub-QBank list for " + selected.label,
                            headerTag?.startsWith("subject-subqbanks-heading:") == true)
                    }""",
        "assert subject opens flat sub-QBank list rather than topic rail")
    explorer_contract = root / "app/src/test/java/com/localqbank/library/RovexQBankExplorerAndInteractiveGraphContractTest.kt"
    replace_once(explorer_contract,
        """        assertTrue(activity.contains("worker.execute"))
        assertTrue(activity.contains("indexedRows !== rows"))""",
        """        val pipeline = source("QBankDistributionIndexPipeline.kt")
        assertTrue(activity.contains("QBankDistributionLoadCoordinator.submit("))
        assertTrue(activity.contains("QBankDistributionLoadCoordinator.cancel(distributionOwnerId, distributionRequestId)"))
        assertTrue(pipeline.contains("class QBankDistributionIndexBuilder"))
        assertTrue(pipeline.contains("cache[key]"))""",
        "update explorer loading contract for process-level pipeline")
    replace_once(explorer_contract,
        """        val activity = source("ExamQBankDistributionActivity.kt")
        val taxonomy = source("MedicalTaxonomyRepository.kt")
        assertTrue(activity.contains("taxonomy.classify(metadata, 20)"))
        assertTrue(activity.contains("taxonomy.search(segment, 12)"))
        assertTrue(taxonomy.contains("listOf(node.topic, node.subtopic) + node.deepTopics + node.aliases"))
        assertTrue(activity.contains("catalog.isCompatibleTrack(active, metadata)"))
        assertTrue(activity.contains("hasSpecificTopicEvidence"))
        assertTrue(activity.contains("hasSpecificSubtopicEvidence"))
        assertTrue(activity.contains("subjectScores"))
        assertTrue(activity.contains("winner.value - runnerUp.value < 18"))
        assertFalse(activity.contains("ranked.firstOrNull()?.node?.subject"))""",
        """        val activity = source("ExamQBankDistributionActivity.kt")
        val pipeline = source("QBankDistributionIndexPipeline.kt")
        val taxonomy = source("MedicalTaxonomyRepository.kt")
        assertTrue(pipeline.contains("taxonomy.classify(metadata, 20)"))
        assertTrue(pipeline.contains("taxonomy.search(segment, 12)"))
        assertTrue(taxonomy.contains("listOf(node.topic, node.subtopic) + node.deepTopics + node.aliases"))
        assertTrue(pipeline.contains("catalog.isCompatibleTrack(active, metadata)"))
        assertTrue(pipeline.contains("hasSpecificTopicEvidence"))
        assertTrue(pipeline.contains("hasSpecificSubtopicEvidence"))
        assertTrue(pipeline.contains("subjectScores"))
        assertTrue(pipeline.contains("winner.value - runnerUp.value < 18"))
        assertFalse(pipeline.contains("ranked.firstOrNull()?.node?.subject"))""",
        "move MBBS classifier contracts to extracted builder")
    replace_once(explorer_contract,
        """        val activity = source("ExamQBankDistributionActivity.kt")
        assertTrue(activity.contains("variants.maxBy { it.score }"))
        assertTrue(activity.contains("hasSpecificTopicEvidence"))
        assertTrue(activity.contains("hasSpecificSubtopicEvidence"))""",
        """        val activity = source("ExamQBankDistributionActivity.kt")
        val pipeline = source("QBankDistributionIndexPipeline.kt")
        assertTrue(pipeline.contains("variants.maxBy { it.score }"))
        assertTrue(pipeline.contains("hasSpecificTopicEvidence"))
        assertTrue(pipeline.contains("hasSpecificSubtopicEvidence"))""",
        "move evidence contracts to extracted builder")

    replace_once(explorer_contract,
        """        assertTrue(activity.contains("Mixed packs remain available in the unclassified/imported route"))""",
        """        assertTrue(activity.contains("if (unmatched.isNotEmpty())"))
        assertTrue(activity.contains("Mixed / not confidently classified"))""",
        "align mixed-pack contract with current unclassified route")

    test_payload = Path(__file__).resolve().parent / "payloads/QBankDistributionLoadCoordinatorTest.kt"
    if not test_payload.is_file():
        test_payload = root / ".github/ci/payloads/QBankDistributionLoadCoordinatorTest.kt"
    test_target = root / "app/src/test/java/com/localqbank/library/QBankDistributionLoadCoordinatorTest.kt"
    if not test_payload.is_file():
        raise SystemExit(f"Missing Phase 782 behavioral test payload: {test_payload}")
    test_target.parent.mkdir(parents=True, exist_ok=True)
    test_content = test_payload.read_text(encoding="utf-8")
    if test_target.exists() and test_target.read_text(encoding="utf-8") != test_content:
        raise SystemExit("Phase 782: coordinator test exists with unexpected content")
    if not test_target.exists():
        shutil.copyfile(test_payload, test_target)

    print("PASS: Phase 782 separated index builder, process coordinator, latest-wins cancellation and bounded four-entry LRU cache applied.")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: rovex_782_qbank_distribution_pipeline_overlay.py PROJECT_DIR")
    patch(Path(sys.argv[1]).resolve())
