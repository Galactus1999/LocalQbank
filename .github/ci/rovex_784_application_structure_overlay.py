#!/usr/bin/env python3
"""Phase 784: centralize QBank index ownership and make local SFT export cancellable/concurrency-safe."""
from pathlib import Path
import sys

BASE = Path("app/src/main/java/com/localqbank/library")

def replace_once(path: Path, old: str, new: str, label: str) -> None:
    source = path.read_text(encoding="utf-8")
    if new in source:
        return
    count = source.count(old)
    if count != 1:
        raise SystemExit(f"{label} in {path}: expected exactly one anchor, found {count}")
    path.write_text(source.replace(old, new, 1), encoding="utf-8")

def patch(root: Path) -> None:
    activity = root / BASE / "ExamQBankDistributionActivity.kt"
    managers = root / BASE / "AppManagers.kt"
    contracts = root / BASE / "ManagerContracts.kt"
    exporter = root / BASE / "BenQBankSftDatasetExporter.kt"

    replace_once(activity,
        "private val indexBuilder by lazy { QBankDistributionIndexBuilder(applicationContext) }",
        "private val indexBuilder by lazy { AppManagers.qbankDistributionIndex }",
        "route index-builder ownership through AppManagers")

    replace_once(managers,
        "    lateinit var qbankLoading: QBankLoadingEngine\n        private set\n",
        "    lateinit var qbankLoading: QBankLoadingEngine\n        private set\n    internal lateinit var qbankDistributionIndex: QBankDistributionIndexBuilder\n        private set\n",
        "register authoritative QBank index builder")
    replace_once(managers,
        "        qbankLoading = QBankLoadingEngine(app)\n",
        "        qbankLoading = QBankLoadingEngine(app)\n        qbankDistributionIndex = QBankDistributionIndexBuilder(app)\n",
        "initialize QBank index builder with application managers")

    replace_once(contracts,
        '        ManagerContract("RovexOnlineSyncCoordinator", listOf("committed quiz/flashcard events"), listOf("queued online study-event sync"),\n            listOf("online sync subscription only"), "ignore online failure; preserve local study state", "event callback only; network work remains queued/offline-safe"),\n',
        '        ManagerContract("RovexOnlineSyncCoordinator", listOf("committed quiz/flashcard events"), listOf("queued online study-event sync"),\n            listOf("online sync subscription only"), "ignore online failure; preserve local study state", "event callback only; network work remains queued/offline-safe"),\n        ManagerContract("QBankWriteCoordinator", listOf("QBank content/progress/search-index writes"), listOf("serialized access to bounded SQLite write transactions"), listOf("one process-local ReentrantLock; no business data ownership"), "lock is always released in finally; do not hold across non-DB I/O", "worker thread only; lock scope limited to short database transactions"),\n        ManagerContract("QBankDistributionIndexBuilder", listOf("exam track", "imported QBank metadata"), listOf("immutable subject/topic projection"), emptyList(), "fail closed; Imported QBanks remain accessible", "background executor only; metadata/progress projection; no question bodies or writes"),\n        ManagerContract("QBankDistributionLoadCoordinator", listOf("owner/request IDs", "metadata cache key"), listOf("latest distribution index"), listOf("bounded four-entry process cache and per-owner request state"), "cancel superseded work; stale results never publish", "single bounded background worker; callbacks are dispatched to the UI thread"),\n',
        "document QBank distribution ownership and failure policy")

    # Keep persistence access behind the existing QBank loading and study-state owners.
    qbank_loader = root / BASE / "QBankLoadingEngine.kt"
    study_core = root / BASE / "StudyCore.kt"
    test_list = root / BASE / "TestListActivity.kt"
    replace_once(qbank_loader,
        "    fun loadSectionMetadata(sourceId: Long, onLoaded: (SectionMetadata) -> Unit) {",
        """    /** Worker-thread QBank progress summary read; callers must not invoke this on the UI thread. */
    fun readSectionProgressSummaries(sourceId: Long): Map<String, ProgressSummary> {
        require(sourceId > 0L) { "Invalid QBank source id" }
        val db = QBankDb(app)
        return try { db.testProgressSummaries(sourceId) } finally { db.close() }
    }

    /** Worker-thread metadata update through the canonical QBank cache owner. */
    fun updateTestMetadata(sourceId: Long, testId: String, title: String, seriesNumber: String): Boolean {
        require(sourceId > 0L) { "Invalid QBank source id" }
        val db = QBankDb(app)
        val updated = try { db.updateTestMetadata(testId, title, seriesNumber) } finally { db.close() }
        if (updated) invalidate(sourceId)
        return updated
    }

    fun loadSectionMetadata(sourceId: Long, onLoaded: (SectionMetadata) -> Unit) {""",
        "centralize QBank test metadata and progress reads")
    replace_once(study_core,
        "    private val answerCommitLock = Any()",
        """    /** Reset exactly one sub-QBank through the canonical study-state facade. */
    fun resetTestProgress(testId: String): Boolean {
        return try {
            val db = QBankDb(app)
            try { db.resetTestProgress(testId) } finally { db.close() }
        } catch (error: Exception) {
            ProductionCrashReporter.recordNonFatal(error, "STUDY_TEST_PROGRESS_RESET")
            false
        }
    }

    private val answerCommitLock = Any()""",
        "route sub-QBank progress reset through StudyStateRepository")
    test_list_source = test_list.read_text(encoding="utf-8")
    if "AppManagers.qbankLoading.readSectionProgressSummaries(sourceId)" not in test_list_source:
        replace_once(test_list,
            """                val summaries = try {
                    val db = QBankDb(applicationContext)
                    try { db.testProgressSummaries(sourceId) } finally { db.close() }
                } catch (error: Exception) {
                    android.util.Log.e("TestListActivity", "Progress summary load failed", error)
                    emptyMap()
                }""",
            """                val summaries = try {
                    AppManagers.qbankLoading.readSectionProgressSummaries(sourceId)
                } catch (error: Exception) {
                    android.util.Log.e("TestListActivity", "Progress summary load failed", error)
                    emptyMap()
                }""",
            "remove direct Activity database summary read")
    if "AppManagers.studyState.resetTestProgress(test.id)" not in test_list_source:
        replace_once(test_list,
            "QBankDb(applicationContext).let { db -> try { db.resetTestProgress(test.id) } finally { db.close() } }",
            "AppManagers.studyState.resetTestProgress(test.id)",
            "remove direct Activity database reset")
    if "AppManagers.qbankLoading.updateTestMetadata(sourceId, test.id" not in test_list_source:
        replace_once(test_list,
            "QBankDb(applicationContext).let { workerDb -> try { workerDb.updateTestMetadata(test.id,name.text.toString(),series.text.toString()) } finally { workerDb.close() } }",
            "AppManagers.qbankLoading.updateTestMetadata(sourceId, test.id, name.text.toString(), series.text.toString())",
            "remove direct Activity database metadata write")
    if 'if(ok){AppManagers.qbankLoading.invalidate(sourceId);Toast.makeText(this,"Subquestion bank updated"' in test_list_source:
        replace_once(test_list,
            'if(ok){AppManagers.qbankLoading.invalidate(sourceId);Toast.makeText(this,"Subquestion bank updated"',
            'if(ok){Toast.makeText(this,"Subquestion bank updated"',
            "avoid duplicate QBank cache invalidation")
    elif 'if(ok){Toast.makeText(this,"Subquestion bank updated"' not in test_list_source:
        raise RuntimeError("Phase 784 TestListActivity metadata success path is neither old nor already centralized")

    orbit = root / BASE / "BenOrbitOverlay.kt"
    mini_cpm = root / BASE / "MiniCpmWorkspaceActivity.kt"
    orbit_source = orbit.read_text(encoding="utf-8")
    mini_cpm_source = mini_cpm.read_text(encoding="utf-8")
    if "fun isEnabled(context: Context): Boolean" not in orbit_source or "fun setEnabled(context: Context, enabled: Boolean)" not in orbit_source:
        replace_once(orbit,
            """import android.content.Intent
""",
            """import android.content.Context
import android.content.Intent
""",
            "import Orbit preference context")
        replace_once(orbit,
            '''        private const val OVERLAY_TAG = "rovex.orbit.overlay"
        fun attach(activity: Activity) {
            if (!activity.getSharedPreferences("rovex_orbit",0).getBoolean("enabled",true)) { detach(activity); return }''',
            '''        private const val OVERLAY_TAG = "rovex.orbit.overlay"
        fun isEnabled(context: Context): Boolean =
            context.getSharedPreferences("rovex_orbit", Context.MODE_PRIVATE).getBoolean("enabled", true)

        fun setEnabled(context: Context, enabled: Boolean) {
            context.getSharedPreferences("rovex_orbit", Context.MODE_PRIVATE)
                .edit().putBoolean("enabled", enabled).apply()
        }

        fun attach(activity: Activity) {
            if (!isEnabled(activity)) { detach(activity); return }''',
            "centralize Orbit preference ownership")
    else:
        legacy_orbit_gate = """            if (!activity.getSharedPreferences("rovex_orbit",0).getBoolean("enabled",true)) { detach(activity); return }
"""
        if legacy_orbit_gate in orbit_source:
            orbit.write_text(orbit_source.replace(legacy_orbit_gate, "", 1), encoding="utf-8")
            orbit_source = orbit.read_text(encoding="utf-8")
        if "if (!isEnabled(activity)) { detach(activity); return }" not in orbit_source:
            raise RuntimeError("Orbit preference owner exists but attach does not consult it")
    if "BenOrbitOverlay.isEnabled(this@MiniCpmWorkspaceActivity)" not in mini_cpm_source:
        replace_once(mini_cpm,
            'isChecked=getSharedPreferences("rovex_orbit",MODE_PRIVATE).getBoolean("enabled",true)',
            "isChecked=BenOrbitOverlay.isEnabled(this@MiniCpmWorkspaceActivity)",
            "read Orbit setting through its owner")
    if "BenOrbitOverlay.setEnabled(this@MiniCpmWorkspaceActivity,checked)" not in mini_cpm_source:
        replace_once(mini_cpm,
            'setOnCheckedChangeListener{_,checked->getSharedPreferences("rovex_orbit",MODE_PRIVATE).edit().putBoolean("enabled",checked).apply()}',
            "setOnCheckedChangeListener{_,checked->BenOrbitOverlay.setEnabled(this@MiniCpmWorkspaceActivity,checked)}",
            "write Orbit setting through its owner")

    # Home progress is a dashboard projection; keep SQLite/repository access in DashboardManager.
    replace_once(managers,
        "    fun build():DashboardModel {",
        """    fun bookmarkCounts(): Map<String, Int> {
        val db = QBankDb(context.applicationContext)
        return try { db.bookmarkCounts() } finally { db.close() }
    }

    fun dailyWeeklyGoals(): Pair<Int, Int> =
        MainRepository(context.applicationContext).use { it.dailyGoal() to it.weeklyGoal() }

    fun updateStudyGoals(dailyGoal: Int, weeklyGoal: Int): Boolean =
        MainRepository(context.applicationContext).use {
            it.setDailyGoal(dailyGoal)
            it.setWeeklyGoal(weeklyGoal)
            true
        }

    data class HomeProgressSnapshot(
        val stats: QBankDb.HomeStudyStats,
        val dailyGoal: Int,
        val weeklyGoal: Int
    )

    fun homeProgressSnapshot(todayStart: Long, weekStart: Long, graphStart: Long): HomeProgressSnapshot {
        val app = context.applicationContext
        val db = QBankDb(app)
        val stats = try { db.homeStudyStats(todayStart, weekStart, graphStart) } finally { db.close() }
        val goalValues = dailyWeeklyGoals()
        return HomeProgressSnapshot(stats, goalValues.first, goalValues.second)
    }

    fun build():DashboardModel {""",
        "add Home progress, bookmark and goal operations to DashboardManager")
    home = root / BASE / "RovexHomeRevolution.kt"
    replace_once(home,
        "            val counts=runCatching { QBankDb(a.applicationContext).let { db -> try { db.bookmarkCounts() } finally { db.close() } } }\n                .getOrDefault(emptyMap())",
        "            val counts=runCatching { AppManagers.dashboard.bookmarkCounts() }.getOrDefault(emptyMap())",
        "route Home bookmark and goal persistence through DashboardManager")
    replace_once(home,
        "                val goals=runCatching { MainRepository(a.applicationContext).use { it.dailyGoal() to it.weeklyGoal() } }.getOrNull()",
        "                val goals=runCatching { AppManagers.dashboard.dailyWeeklyGoals() }.getOrNull()",
        "route Home bookmark and goal persistence through DashboardManager")
    replace_once(home,
        "                    val ok=runCatching { MainRepository(a.applicationContext).use { it.setDailyGoal(dailyValue);it.setWeeklyGoal(weeklyValue) };true }.getOrDefault(false)",
        "                    val ok=runCatching { AppManagers.dashboard.updateStudyGoals(dailyValue,weeklyValue) }.getOrDefault(false)",
        "route Home bookmark and goal persistence through DashboardManager")
    home_source = home.read_text(encoding="utf-8")
    home_replacement = """                val home = AppManagers.dashboard.homeProgressSnapshot(todayStart, weekStart, graphStart)
                val stats = home.stats
                val daily = home.dailyGoal
                val weekly = home.weeklyGoal"""
    if "AppManagers.dashboard.homeProgressSnapshot(todayStart, weekStart, graphStart)" not in home_source:
        import re
        pattern = re.compile(
            r"(?m)^[ \t]*val db = QBankDb\(a\.applicationContext\)\s*\n"
            r"[ \t]*val stats = try \{ db\.homeStudyStats\(todayStart,\s*weekStart,\s*graphStart\) \} finally \{ db\.close\(\) \}\s*\n"
            r"[ \t]*val goals=MainRepository\(a\.applicationContext\)\s*\n"
            r"[ \t]*val daily=goals\.dailyGoal\(\);val weekly=goals\.weeklyGoal\(\);goals\.close\(\)"
        )
        match = pattern.search(home_source)
        if match:
            home.write_text(home_source[:match.start()] + home_replacement + home_source[match.end():], encoding="utf-8")
        elif "QBankDb(" in home_source or "homeStudyStats(" in home_source:
            raise SystemExit(f"Home progress DB path in {home} no longer matches a reviewed shape; refusing blind replacement")

    # Repair false-negative static gates: normalize source whitespace before asserting Kotlin calls.
    ruthless = root / "tools/ruthless_audit.sh"
    replace_once(ruthless,
        'if "for(attempt in 0 until 3)" not in compact:',
        'if "for(attemptin0until3)" not in compact:',
        "make bounded retry audit whitespace-consistent")
    replace_once(ruthless,
        "if grep -RIn --include='*.kt' 'runBlocking' \"$ROOT/app/src/main\"; then fail=1; fi",
        """while IFS= read -r match; do
  if [[ "$match" == *"/BenLiteRtLmGenerator.kt:"* && ( "$match" == *"import kotlinx.coroutines.runBlocking"* || "$match" == *"runBlocking(nativeDispatcher)"* ) ]]; then
    echo "RUNBLOCKING_ALLOWLIST=PASS (native cleanup is serialized on its dedicated worker)"
  else
    echo "UNSAFE_RUNBLOCKING: $match"
    fail=1
  fi
done < <(grep -RIn --include='*.kt' 'runBlocking' "$ROOT/app/src/main" || true)
native_generator="$ROOT/app/src/main/java/com/localqbank/library/BenLiteRtLmGenerator.kt"
if [[ "$(grep -c 'runBlocking(' "$native_generator")" -ne 1 ]]; then
  echo "UNSAFE_NATIVE_CLOSE_COUNT: expected exactly one dedicated native close barrier"
  fail=1
fi
native_service="$ROOT/app/src/main/java/com/localqbank/library/BenInferenceProcessService.kt"
if ! grep -Fq 'CoroutineScope(SupervisorJob() + Dispatchers.Default)' "$native_service" ||
   ! grep -Fq 'scope.launch { singleFlight.withLock { closeRuntimes() } }' "$native_service"; then
  echo "UNSAFE_NATIVE_CLOSE_CONTEXT: expected worker-confined close call"
  fail=1
fi""",
        "allow only the verified worker-confined native runtime close barrier")
    performance_audit = root / "tools/verify_performance_search_architecture.sh"
    replace_once(performance_audit,
        "grep -q 'loadDashboardRows' \"$HOME\" || fail \"Home still owns a direct dashboard database load\"",
        """grep -q 'AppManagers.dashboard.homeProgressSnapshot' "$HOME" || fail "Home bypasses the canonical DashboardManager"
! grep -q 'QBankDb(' "$HOME" || fail "Home still owns a direct dashboard database load"
grep -q 'fun homeProgressSnapshot' "$ROOT/app/src/main/java/com/localqbank/library/AppManagers.kt" || fail "DashboardManager Home progress projection missing" """,
        "verify Home delegates its distinct progress projection to DashboardManager")
    qbank_contention_audit = root / "tools/verify_phase1_qbank_contention.sh"
    replace_once(qbank_contention_audit,
        "grep -Fq 'loadLibrarySources(forceRefresh = forceRefresh)' \"$LIB\" || fail 'QBank library still uses old callback path'",
        "grep -Eq 'loadLibrarySources\\([[:space:]]*forceRefresh[[:space:]]*=[[:space:]]*forceRefresh' \"$LIB\" || fail 'QBank library still uses old callback path'",
        "make QBank catalog callback audit insensitive to valid multiline formatting")

    defect_audit = root / "tools/verify_defect_regressions.sh"
    replace_once(defect_audit,
        "grep -Fq 'beginProgressMetaTransaction(resumeTestId, nextPosition' \"$PROGRESS\" || fail \"Answer resume position checkpoint missing\"",
        "grep -Eq 'beginProgressMetaTransaction\\(resumeTestId,[[:space:]]*nextPosition' \"$PROGRESS\" || fail \"Answer resume position checkpoint missing\"",
        "make resume checkpoint audit whitespace-tolerant")

    replace_once(exporter,
        "import kotlinx.coroutines.Dispatchers\nimport kotlinx.coroutines.withContext\n",
        "import kotlinx.coroutines.CancellationException\nimport kotlinx.coroutines.Dispatchers\nimport kotlinx.coroutines.currentCoroutineContext\nimport kotlinx.coroutines.ensureActive\nimport kotlinx.coroutines.withContext\n",
        "import cooperative cancellation primitives")
    replace_once(exporter,
        "import java.util.zip.ZipOutputStream\n",
        "import java.util.UUID\nimport java.util.zip.ZipOutputStream\n",
        "import unique export workspace IDs")
    replace_once(exporter,
        """        val train = File(app.cacheDir, "ben_qbank_train.jsonl")
        val validation = File(app.cacheDir, "ben_qbank_validation.jsonl")
        val manifest = File(app.cacheDir, "ben_qbank_manifest.json")
        val qbank = QBankDb(app)
""",
        """        val coroutineContext = currentCoroutineContext()
        coroutineContext.ensureActive()
        // Each export owns an isolated workspace; simultaneous exports cannot overwrite or
        // delete one another's intermediate JSONL files.
        val workDir = File(app.cacheDir, "ben_qbank_sft_${UUID.randomUUID()}")
        if (!workDir.mkdirs()) throw IllegalStateException("Cannot create private SFT export workspace")
        val train = File(workDir, "train.jsonl")
        val validation = File(workDir, "validation.jsonl")
        val manifest = File(workDir, "manifest.json")
        val qbank = try { QBankDb(app) } catch (error: Exception) {
            workDir.deleteRecursively()
            throw error
        }
""",
        "isolate concurrent SFT export workspaces")
    replace_once(exporter,
        "                    while (true) {\n                        val rows = qbank.aiIndexBatch(cursor, 48)",
        "                    while (true) {\n                        coroutineContext.ensureActive()\n                        val rows = qbank.aiIndexBatch(cursor, 48)",
        "check cancellation between bounded QBank batches")
    replace_once(exporter,
        "                        rows.forEach { row ->\n                            processed++\n                            val question = runCatching { qbank.questionById(row.id) }.getOrNull()",
        """                        rows.forEach { row ->
                            coroutineContext.ensureActive()
                            processed++
                            val question = try {
                                qbank.questionById(row.id)
                            } catch (cancelled: CancellationException) {
                                throw cancelled
                            } catch (_: Exception) {
                                null
                            }""",
        "preserve cancellation and isolate per-question read failures")
    replace_once(exporter,
        "                    file.inputStream().buffered().use { it.copyTo(zip, 64 * 1024) }",
        """                    file.inputStream().buffered().use { input ->
                        val buffer = ByteArray(64 * 1024)
                        while (true) {
                            coroutineContext.ensureActive()
                            val count = input.read(buffer)
                            if (count < 0) break
                            zip.write(buffer, 0, count)
                        }
                    }""",
        "make ZIP copying cancellation-aware")
    replace_once(exporter,
        "                    while (true) {\n                        val n = input.read(buffer)",
        "                    while (true) {\n                        coroutineContext.ensureActive()\n                        val n = input.read(buffer)",
        "make destination digest cancellation-aware")
    replace_once(exporter,
        """            qbank.close()
            train.delete()
            validation.delete()
            manifest.delete()""",
        """            try { qbank.close() } finally { workDir.deleteRecursively() }""",
        "guarantee export workspace cleanup even if DB close fails")

    defect_audit = root / "tools/verify_defect_regressions.sh"
    if defect_audit.is_file():
        audit_source = defect_audit.read_text(encoding="utf-8")
        old_search_lifecycle = (
            'grep -Fq \'override fun onDestroy(){executor.close();super.onDestroy()}\' "$SEARCH" || fail "Search executor is not lifecycle-closed on destroy"'
            "\\n"
        )
        new_search_lifecycle = (
            'grep -Eq \'override fun onDestroy\\\\(\\\\)\\\\{[^}]*executor\\\\.close\\\\(\\\\)[^}]*super\\\\.onDestroy\\\\(\\\\)\' "$SEARCH" || fail "Search executor is not lifecycle-closed on destroy"'
            "\\n"
        )
        if old_search_lifecycle in audit_source:
            defect_audit.write_text(audit_source.replace(old_search_lifecycle, new_search_lifecycle, 1), encoding="utf-8")
        elif new_search_lifecycle not in audit_source:
            raise RuntimeError("Search executor lifecycle audit is neither the old exact guard nor the generalized onDestroy contract")

    print("PASS: Phase 784 centralizes index ownership, registers coordinator contracts, and hardens SFT export cancellation/concurrency.")

if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: rovex_784_application_structure_overlay.py PROJECT_DIR")
    patch(Path(sys.argv[1]).resolve())
