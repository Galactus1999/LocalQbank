#!/usr/bin/env python3
"""Phase 782 structural contract and idempotence test."""
from pathlib import Path
import importlib.util
import tempfile

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location(
    "phase782", ROOT / ".github/ci/rovex_782_qbank_distribution_pipeline_overlay.py"
)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

ACTIVITY = '''package com.localqbank.library
import java.util.concurrent.ExecutorService
import java.util.concurrent.Executors
class ExamQBankDistributionActivity {
    private var isLoading = false
    private var buckets: List<Bucket> = emptyList()
    private val worker: ExecutorService = Executors.newSingleThreadExecutor { r -> Thread(r, "qbank-distribution-index") }
    private val density get() = resources.displayMetrics.density
    private fun dp(value: Int) = (value * density).toInt()
    private enum class Lens { ALL, AVAILABLE, UNSOLVED }
    private data class Bucket(val id: String)
    private data class BuiltIndex(val buckets: List<Bucket>)
    private data class MetadataKey(val testId: String)
    private data class CachedDistributionIndex(val metadata: List<MetadataKey>)
    companion object {
        private val distributionIndexLock = Any()
        private var cachedDistributionIndex: CachedDistributionIndex? = null
        private const val DISTRIBUTION_INDEX_TTL_MS = 300_000L
    }
    private data class DistributionItem(val key: String)
    override fun onDestroy() {
        AppState.unregisterForReasons(distributionInvalidationListener)
        loadGeneration++
        worker.shutdownNow()
        super.onDestroy()
    }
    override fun onResume() {
        val persisted: QBankExamTrack? = null
        if (persisted != null && persisted != track) {
            track = persisted
            resetIndex()
            loadRows()
        } else if (refreshAfterLibrary) {
            refreshAfterLibrary = false
            loadRows()
        }
    }
    private fun metadataKey(sourceRows: List<DashboardTestRow>): List<MetadataKey> =
        sourceRows.map { MetadataKey(it.testId) }
    private fun rebindIndex(index: BuiltIndex, latestRows: List<DashboardTestRow>): BuiltIndex = index
    private fun loadRows() {
        val generation = ++loadGeneration
        val activeTrack = track ?: QBankExamTrack.NEET_PG
        isLoading = true
        status.text = "Loading"
        AppManagers.qbankLoading.loadDashboardRows(onLoaded = { loaded ->
            runOnUiThread {
                if (isFinishing || isDestroyed || generation != loadGeneration) return@runOnUiThread
                rows = loaded
                resetIndex()
                worker.execute {
                    val indexResult = buildIndex(activeTrack, loaded)
                    runOnUiThread { buckets = indexResult.buckets }
                }
            }
        }, onError = { error -> })
    }
    private fun resetIndex() {}
    private fun hasSpecificTopicEvidence(match: MedicalTaxonomyMatch): Boolean = true
    private fun hasSpecificSubtopicEvidence(match: MedicalTaxonomyMatch): Boolean = true
    private fun buildIndex(active: QBankExamTrack, sourceRows: List<DashboardTestRow>): BuiltIndex = BuiltIndex(emptyList())
    private fun render() {
        val active = track ?: return
        val items = when {
            selectedGroup == null -> groupItems(active)
            selectedTopic != null -> subtopicItems(active)
            else -> topicItems(active)
        }
    }
    private fun groupItems(active: QBankExamTrack) = emptyList<DistributionItem>()
    private fun subtopicItems(active: QBankExamTrack) = emptyList<DistributionItem>()
    private fun topicItems(active: QBankExamTrack): List<DistributionItem> { return emptyList() }
    private fun importedPathFacetItems(bucket: Bucket) = bucket
}
'''

def main():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        activity = root / "app/src/main/java/com/localqbank/library/ExamQBankDistributionActivity.kt"
        activity.parent.mkdir(parents=True)
        activity.write_text(ACTIVITY, encoding="utf-8")
        payload_dir = root / ".github/ci/payloads"
        payload_dir.mkdir(parents=True)
        (payload_dir / "QBankDistributionIndexPipeline.kt").write_text(
            (ROOT / ".github/ci/payloads/QBankDistributionIndexPipeline.kt").read_text(encoding="utf-8"),
            encoding="utf-8"
        )
        contract = root / "app/src/test/java/com/localqbank/library/RovexQBankExplorerAndInteractiveGraphContractTest.kt"
        contract.parent.mkdir(parents=True, exist_ok=True)
        contract.write_text('''package com.localqbank.library
class RovexQBankExplorerAndInteractiveGraphContractTest {
    @Test fun explorerProvidesSearchAndAvailabilityLensesWithoutHidingUnclassifiedTests() {
        val activity = source("ExamQBankDistributionActivity.kt")
        assertTrue(activity.contains("worker.execute"))
        assertTrue(activity.contains("indexedRows !== rows"))
    }
    @Test fun mbbsImportedMetadataUsesSpecificTopicEvidence() {
        val activity = source("ExamQBankDistributionActivity.kt")
        val taxonomy = source("MedicalTaxonomyRepository.kt")
        assertTrue(activity.contains("taxonomy.classify(metadata, 20)"))
        assertTrue(activity.contains("taxonomy.search(segment, 12)"))
        assertTrue(taxonomy.contains("listOf(node.topic, node.subtopic) + node.deepTopics + node.aliases"))
        assertTrue(activity.contains("catalog.isCompatibleTrack(active, metadata)"))
        assertTrue(activity.contains("hasSpecificTopicEvidence"))
        assertTrue(activity.contains("hasSpecificSubtopicEvidence"))
        assertTrue(activity.contains("subjectScores"))
        assertTrue(activity.contains("winner.value - runnerUp.value < 18"))
        assertFalse(activity.contains("ranked.firstOrNull()?.node?.subject"))
    }
    @Test fun mbbsBroadSubjectLabelsDoNotFabricateChildTopicAssignments() {
        val activity = source("ExamQBankDistributionActivity.kt")
        assertTrue(activity.contains("variants.maxBy { it.score }"))
        assertTrue(activity.contains("hasSpecificTopicEvidence"))
        assertTrue(activity.contains("hasSpecificSubtopicEvidence"))
        assertTrue(activity.contains("Mixed packs remain available in the unclassified/imported route"))
    }
}
''', encoding="utf-8")
        instrumented = root / "app/src/androidTest/java/com/localqbank/library/RovexQBankExplorerInstrumentedTest.kt"
        instrumented.parent.mkdir(parents=True, exist_ok=True)
        instrumented.write_text('''package com.localqbank.library
class RovexQBankExplorerInstrumentedTest {
    @Test fun neetPgAndIniCetSelectorsBothOpenSubjectAndTopicPathways() {
                    scenario.onActivity { activity ->
                        val list = activity.window.decorView.findViewWithTag<RecyclerView>("rovex_qbank_explorer_list")!!
                        assertTrue("topic pathway for " + selected.label, list.adapter!!.itemCount > 3)
                    }
    }
}
''', encoding="utf-8")
        test_payload = payload_dir / "QBankDistributionLoadCoordinatorTest.kt"
        test_payload.write_text(
            (ROOT / ".github/ci/payloads/QBankDistributionLoadCoordinatorTest.kt").read_text(encoding="utf-8"),
            encoding="utf-8"
        )
        module.patch(root)
        result = activity.read_text(encoding="utf-8")
        pipeline = (activity.parent / "QBankDistributionIndexPipeline.kt").read_text(encoding="utf-8")
        assert "QBankDistributionLoadCoordinator.submit(" in result
        assert "ownerId = distributionOwnerId" in result
        assert "QBankDistributionLoadCoordinator.cancel(distributionOwnerId, distributionRequestId)" in result
        assert "override fun onStart()" in result
        assert "override fun onStop()" in result
        assert "if (!screenStarted)" in result
        assert "indexBuilder.build(activeTrack, loaded, ensureActive)" in result
        assert "adapter.submitList(emptyList())" in result
        assert "indexResult.rowsById" in result
        assert "rows.associateBy" not in result
        assert "Executors.newSingleThreadExecutor" not in result
        assert "import java.util.concurrent.ExecutorService" not in result
        assert "import java.util.concurrent.Executors" not in result
        assert "cachedDistributionIndex" not in result
        assert "private fun buildIndex(" not in result
        assert "private fun rebindIndex(" not in result
        assert "private fun importedPathFacetItems(bucket: QBankDistributionBucket)" in result
        assert "private val density get() = resources.displayMetrics.density" in result
        assert "private enum class Lens { ALL, AVAILABLE, UNSOLVED }" in result
        assert "private fun dp(value: Int)" in result
        contract_result = contract.read_text(encoding="utf-8")
        assert "QBankDistributionLoadCoordinator.submit(" in contract_result
        assert "QBankDistributionIndexBuilder" in contract_result
        assert "pipeline.contains(\"taxonomy.classify(metadata, 20)\")" in contract_result
        assert "pipeline.contains(\"variants.maxBy { it.score }\")" in contract_result
        assert "if (unmatched.isNotEmpty())" in contract_result
        assert "Mixed / not confidently classified" in contract_result
        assert "Mixed packs remain available" not in contract_result
        assert "worker.execute" not in contract_result
        assert result.count("private data class DistributionItem(") == 1
        assert result.count("private enum class Lens") == 1
        assert "LinkedBlockingQueue<Runnable>(8)" in pipeline
        assert "while (cache.size > 4)" in pipeline
        assert "runCatching { Process.setThreadPriority" not in pipeline
        assert "runCatching { onResult(result) }" not in pipeline
        assert "runCatching { onError(error) }" not in pipeline
        assert "rejected?.let { error -> runCatching" not in pipeline
        assert "catch (callbackError: Exception)" in pipeline
        assert "catch (error: Exception)" in pipeline
        assert "latestByOwner.remove(ownerId)?.task?.cancel(true)" in pipeline
        assert "fun ensureActive(ownerId: Long, requestId: Long)" in pipeline
        assert "sourceRows.mapNotNull { row ->\n                ensureActive()" in pipeline
        assert "active in listOf(QBankExamTrack.NEET_PG, QBankExamTrack.INI_CET) && selectedTopic == null -> subjectItems(active)" in result
        assert "private fun subjectItems(active: QBankExamTrack)" in result
        assert "Sub-QBanks in ${bucket.name}" in result
        assert "bucket.rows.distinctBy { it.testId }" in result
        assert "subject-subqbank:${bucket.id}:${row.testId}" in result
        assert "← All subjects" in result
        instrumented_result = instrumented.read_text(encoding="utf-8")
        assert "neetPgAndIniCetSelectorsBothOpenSubjectAndFlatSubQBankLists" in instrumented_result
        assert 'headerTag?.startsWith("subject-subqbanks-heading:") == true' in instrumented_result
        assert "topic pathway for" not in instrumented_result
        test_target = root / "app/src/test/java/com/localqbank/library/QBankDistributionLoadCoordinatorTest.kt"
        assert test_target.is_file()
        before = {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}
        module.patch(root)
        after = {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}
        assert before == after, "Phase 782 is not idempotent"
    print("PASS: Phase 782 structural contract, cancellation/cache invariants and idempotence.")

if __name__ == "__main__":
    main()
