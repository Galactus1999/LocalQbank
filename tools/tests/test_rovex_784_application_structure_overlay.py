#!/usr/bin/env python3
"""Phase 784 source contract and idempotence tests."""
from pathlib import Path
import importlib.util
import tempfile

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location(
    "phase784", ROOT / ".github/ci/rovex_784_application_structure_overlay.py"
)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def main():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        base = root / "app/src/main/java/com/localqbank/library"
        base.mkdir(parents=True)
        (base / "ExamQBankDistributionActivity.kt").write_text(
            "private val indexBuilder by lazy { QBankDistributionIndexBuilder(applicationContext) }\n",
            encoding="utf-8")
        (base / "AppManagers.kt").write_text(
            "    lateinit var qbankLoading: QBankLoadingEngine\n        private set\n"
            "        qbankLoading = QBankLoadingEngine(app)\n"
            "    fun build():DashboardModel {\n", encoding="utf-8")
        (base / "ManagerContracts.kt").write_text(
            '        ManagerContract("RovexOnlineSyncCoordinator", listOf("committed quiz/flashcard events"), listOf("queued online study-event sync"),\n'
            '            listOf("online sync subscription only"), "ignore online failure; preserve local study state", "event callback only; network work remains queued/offline-safe"),\n',
            encoding="utf-8")
        (base / "QBankDistributionIndexPipeline.kt").write_text("""class QBankDistributionLoadCoordinator {
                runCatching { Process.setThreadPriority(Process.THREAD_PRIORITY_BACKGROUND) }
                    runCatching { onResult(result) }
                        .onFailure { Log.e("QBankDistribution", "Index result callback failed", it) }
                if (isCurrent(ownerId, requestId)) runCatching { onError(error) }
                    runCatching { onError(error) }
                        .onFailure { Log.e("QBankDistribution", "Index error callback failed", it) }
        rejected?.let { error -> runCatching { onError(error) } }
}
""", encoding="utf-8")
        (base / "QBankLoadingEngine.kt").write_text("""class QBankLoadingEngine {
    fun loadSectionMetadata(sourceId: Long, onLoaded: (SectionMetadata) -> Unit) {
}
""", encoding="utf-8")
        (base / "StudyCore.kt").write_text("""class StudyStateRepository {
    private val answerCommitLock = Any()
}
""", encoding="utf-8")
        (base / "RovexHomeRevolution.kt").write_text("""            val counts=runCatching { QBankDb(a.applicationContext).let { db -> try { db.bookmarkCounts() } finally { db.close() } } }
                .getOrDefault(emptyMap())
val db = QBankDb(a.applicationContext)
val stats = try { db.homeStudyStats(todayStart, weekStart, graphStart) } finally { db.close() }
val goals=MainRepository(a.applicationContext)
val daily=goals.dailyGoal();val weekly=goals.weeklyGoal();goals.close()
                val goals=runCatching { MainRepository(a.applicationContext).use { it.dailyGoal() to it.weeklyGoal() } }.getOrNull()
                    val ok=runCatching { MainRepository(a.applicationContext).use { it.setDailyGoal(dailyValue);it.setWeeklyGoal(weeklyValue) };true }.getOrDefault(false)
""", encoding="utf-8")
        (root / "tools").mkdir(exist_ok=True)
        (root / "tools/ruthless_audit.sh").write_text(
            'if "for(attempt in 0 until 3)" not in compact:\\n'
            """if grep -RIn --include='*.kt' 'runBlocking' "$ROOT/app/src/main"; then fail=1; fi""",
            encoding="utf-8")
        # The static audit intentionally allows only the dedicated native close barrier.
        (base / "BenLiteRtLmGenerator.kt").write_text(
            "runBlocking(nativeDispatcher)\\n", encoding="utf-8")
        (base / "BenInferenceProcessService.kt").write_text(
            "CoroutineScope(SupervisorJob() + Dispatchers.Default)\\n"
            "scope.launch { singleFlight.withLock { closeRuntimes() } }\\n", encoding="utf-8")
        (root / "tools/verify_performance_search_architecture.sh").write_text(
            'grep -q \'loadDashboardRows\' "$HOME" || fail "Home still owns a direct dashboard database load"\\n',
            encoding="utf-8")
        (root / "tools/verify_defect_regressions.sh").write_text(
            'grep -Fq \'beginProgressMetaTransaction(resumeTestId, nextPosition\' "$PROGRESS" || fail "Answer resume position checkpoint missing"\\n',
            encoding="utf-8")
        (base / "TestListActivity.kt").write_text("""                val summaries = try {
                    val db = QBankDb(applicationContext)
                    try { db.testProgressSummaries(sourceId) } finally { db.close() }
                } catch (error: Exception) {
                    android.util.Log.e("TestListActivity", "Progress summary load failed", error)
                    emptyMap()
                }
val reset = QBankDb(applicationContext).let { db -> try { db.resetTestProgress(test.id) } finally { db.close() } }
val update = QBankDb(applicationContext).let { workerDb -> try { workerDb.updateTestMetadata(test.id,name.text.toString(),series.text.toString()) } finally { workerDb.close() } }
if(ok){AppManagers.qbankLoading.invalidate(sourceId);Toast.makeText(this,"Subquestion bank updated"
""", encoding="utf-8")
        (base / "BenOrbitOverlay.kt").write_text("""import android.content.Intent
class BenOrbitOverlay {
    companion object {
        private const val OVERLAY_TAG = "rovex.orbit.overlay"
        fun attach(activity: Activity) {
            if (!activity.getSharedPreferences("rovex_orbit",0).getBoolean("enabled",true)) { detach(activity); return }
        }
    }
}
""", encoding="utf-8")
        (base / "MiniCpmWorkspaceActivity.kt").write_text("""isChecked=getSharedPreferences("rovex_orbit",MODE_PRIVATE).getBoolean("enabled",true)
setOnCheckedChangeListener{_,checked->getSharedPreferences("rovex_orbit",MODE_PRIVATE).edit().putBoolean("enabled",checked).apply()}
""", encoding="utf-8")
        (base / "BenQBankSftDatasetExporter.kt").write_text("""package com.localqbank.library
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.util.zip.ZipOutputStream
class BenQBankSftDatasetExporter {
 suspend fun export(destination: Uri): Result = withContext(Dispatchers.IO) {
        val train = File(app.cacheDir, "ben_qbank_train.jsonl")
        val validation = File(app.cacheDir, "ben_qbank_validation.jsonl")
        val manifest = File(app.cacheDir, "ben_qbank_manifest.json")
        val qbank = QBankDb(app)
                    while (true) {
                        val rows = qbank.aiIndexBatch(cursor, 48)
                        rows.forEach { row ->
                            processed++
                            val question = runCatching { qbank.questionById(row.id) }.getOrNull()
                    file.inputStream().buffered().use { it.copyTo(zip, 64 * 1024) }
                    while (true) {
                        val n = input.read(buffer)
            qbank.close()
            train.delete()
            validation.delete()
            manifest.delete()
 }
}
""", encoding="utf-8")
        module.patch(root)
        activity = (base / "ExamQBankDistributionActivity.kt").read_text()
        managers = (base / "AppManagers.kt").read_text()
        contracts = (base / "ManagerContracts.kt").read_text()
        exporter = (base / "BenQBankSftDatasetExporter.kt").read_text()
        qbank_loader = (base / "QBankLoadingEngine.kt").read_text()
        study_core = (base / "StudyCore.kt").read_text()
        test_list = (base / "TestListActivity.kt").read_text()
        orbit = (base / "BenOrbitOverlay.kt").read_text()
        mini_cpm = (base / "MiniCpmWorkspaceActivity.kt").read_text()
        home = (base / "RovexHomeRevolution.kt").read_text()
        ruthless = (root / "tools/ruthless_audit.sh").read_text()
        performance_audit = (root / "tools/verify_performance_search_architecture.sh").read_text()
        defect_audit = (root / "tools/verify_defect_regressions.sh").read_text()
        assert "AppManagers.qbankDistributionIndex" in activity
        assert "QBankDistributionIndexBuilder(applicationContext)" not in activity
        assert "lateinit var qbankDistributionIndex: QBankDistributionIndexBuilder" in managers
        assert "qbankDistributionIndex = QBankDistributionIndexBuilder(app)" in managers
        assert '"QBankDistributionLoadCoordinator"' in contracts
        assert '"QBankWriteCoordinator"' in contracts
        distribution_pipeline = (base / "QBankDistributionIndexPipeline.kt").read_text()
        for forbidden in (
            "runCatching { Process.setThreadPriority",
            "runCatching { onResult(result) }",
            "runCatching { onError(error) }",
            "rejected?.let { error -> runCatching",
        ):
            assert forbidden not in distribution_pipeline, f"catch-all callback wrapper remains: {forbidden}"
        assert "catch (callbackError: Exception)" in distribution_pipeline
        assert '"QBankDistributionIndexBuilder"' in contracts
        assert "currentCoroutineContext()" in exporter and "coroutineContext.ensureActive()" in exporter
        assert "UUID.randomUUID()" in exporter and "workDir.deleteRecursively()" in exporter
        assert "try { qbank.close() } finally { workDir.deleteRecursively() }" in exporter
        assert "catch (cancelled: CancellationException)" in exporter
        assert "runCatching { qbank.questionById(row.id) }" not in exporter
        assert "ben_qbank_train.jsonl" not in exporter
        assert "readSectionProgressSummaries(sourceId)" in test_list
        assert "AppManagers.studyState.resetTestProgress(test.id)" in test_list
        assert "AppManagers.qbankLoading.updateTestMetadata(sourceId" in test_list
        assert "QBankDb(" not in test_list
        assert "fun resetTestProgress(testId: String)" in study_core
        assert "fun readSectionProgressSummaries(sourceId: Long)" in qbank_loader
        assert "fun updateTestMetadata(sourceId: Long" in qbank_loader
        assert "fun isEnabled(context: Context)" in orbit and "fun setEnabled(context: Context" in orbit
        assert "BenOrbitOverlay.isEnabled(this)" in mini_cpm
        assert "BenOrbitOverlay.setEnabled(this,checked)" in mini_cpm
        assert 'getSharedPreferences("rovex_orbit"' not in mini_cpm
        assert "AppManagers.dashboard.homeProgressSnapshot(todayStart, weekStart, graphStart)" in home
        assert "QBankDb(" not in home and "MainRepository(" not in home
        assert "fun homeProgressSnapshot(todayStart: Long" in managers
        assert "fun bookmarkCounts(): Map<String, Int>" in managers
        assert "fun dailyWeeklyGoals(): Pair<Int, Int>" in managers
        assert "fun updateStudyGoals(dailyGoal: Int, weeklyGoal: Int)" in managers
        assert 'for(attemptin0until3)' in ruthless
        assert "RUNBLOCKING_ALLOWLIST=PASS" in ruthless
        assert "BenLiteRtLmGenerator.kt" in ruthless
        assert "AppManagers.dashboard.homeProgressSnapshot" in performance_audit
        assert '! grep -q \'QBankDb(\' "$HOME"' in performance_audit
        assert r"beginProgressMetaTransaction\(resumeTestId,[[:space:]]*nextPosition" in defect_audit
        before = {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}
        module.patch(root)
        after = {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}
        assert before == after, "Phase 784 overlay is not idempotent"
    print("PASS: Phase 784 ownership, cancellation, concurrent export isolation and idempotence.")


if __name__ == "__main__":
    main()
