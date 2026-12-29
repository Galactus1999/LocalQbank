#!/usr/bin/env python3
"""v8.3.753: eliminate redundant QBank/Flashcard lifecycle reloads and reuse the taxonomy index."""
from pathlib import Path
import sys

root = Path(sys.argv[1]).resolve()
BASE = root / "app/src/main/java/com/localqbank/library"

def replace_once(path: Path, old: str, new: str, label: str) -> None:
    text = path.read_text(encoding="utf-8")
    if new in text:
        return
    count = text.count(old)
    if count != 1:
        raise SystemExit(f"{label}: expected exactly one old anchor, found {count}")
    path.write_text(text.replace(old, new, 1), encoding="utf-8")

def replace_first(path: Path, old: str, new: str, label: str) -> None:
    text = path.read_text(encoding="utf-8")
    if new in text:
        return
    if old not in text:
        raise SystemExit(f"{label}: old anchor missing")
    path.write_text(text.replace(old, new, 1), encoding="utf-8")

def replace_all(path: Path, old: str, new: str, expected: int, label: str) -> None:
    text = path.read_text(encoding="utf-8")
    count = text.count(old)
    if count == 0 and text.count(new) >= expected:
        return
    if count != expected:
        raise SystemExit(f"{label}: expected {expected} old anchors, found {count}")
    path.write_text(text.replace(old, new), encoding="utf-8")

def replace_region(path: Path, start: str, end: str, new: str, label: str) -> None:
    text = path.read_text(encoding="utf-8")
    if new in text:
        return
    if text.count(start) != 1 or text.count(end) != 1:
        raise SystemExit(f"{label}: method boundary mismatch")
    a = text.index(start)
    b = text.index(end, a)
    if b <= a:
        raise SystemExit(f"{label}: invalid method boundaries")
    path.write_text(text[:a] + new + text[b:], encoding="utf-8")

gradle = root / "app/build.gradle.kts"
g = gradle.read_text(encoding="utf-8")
if 'versionCode = 838' in g and 'versionName = "8.3.752"' in g:
    g = g.replace('versionCode = 838', 'versionCode = 839', 1)
    g = g.replace('versionName = "8.3.752"', 'versionName = "8.3.753"', 1)
    gradle.write_text(g, encoding="utf-8")
elif not ('versionCode = 839' in g and 'versionName = "8.3.753"' in g):
    raise SystemExit("Refusing unexpected version baseline; expected v8.3.752/838")

# Keep inherited source contracts synchronized with this release.
for contract_name in (
    "RovexPhase22HomeAndStudyToolsContractTest.kt",
    "RovexQBankExplorerAndInteractiveGraphContractTest.kt",
):
    contract = root / "app/src/test/java/com/localqbank/library" / contract_name
    replace_once(contract, 'versionCode = 838', 'versionCode = 839', f"{contract_name} version code")
    replace_once(contract, r'versionName = \"8.3.752\"', r'versionName = \"8.3.753\"', f"{contract_name} version name")

app_state = BASE / "AppState.kt"
replace_once(
    app_state,
    '    private val listeners = java.util.concurrent.CopyOnWriteArrayList<() -> Unit>()\n',
    '''    private val listeners = java.util.concurrent.CopyOnWriteArrayList<() -> Unit>()
    private data class ReasonListener(val reasons: Set<String>, val callback: () -> Unit)
    private val reasonListeners = java.util.concurrent.CopyOnWriteArrayList<ReasonListener>()
''',
    "AppState reason-listener storage"
)
replace_once(
    app_state,
    '    fun unregister(listener: () -> Unit) { listeners.remove(listener) }\n',
    '''    fun unregister(listener: () -> Unit) { listeners.remove(listener) }
    fun registerForReasons(reasons: Set<String>, listener: () -> Unit) {
        require(reasons.isNotEmpty()) { "At least one AppState reason is required" }
        reasonListeners.removeAll { it.callback === listener }
        reasonListeners.add(ReasonListener(reasons.toSet(), listener))
    }
    fun unregisterForReasons(listener: () -> Unit) {
        reasonListeners.removeAll { it.callback === listener }
    }
''',
    "AppState reason-filtered subscription API"
)
replace_once(
    app_state,
    '        val qbankMutation = reason in setOf("import_completed", "qbank_delete_requested", "qbank_delete_started", "qbank_deleted", "qbank_metadata_changed", "qbank_content_changed")\n',
    '        val qbankMutation = reason in setOf("import_completed", "qbank_delete_requested", "qbank_delete_started", "qbank_deleted", "qbank_metadata_changed", "qbank_content_changed", "qbank_legacy_tombstones_recovered", "backup_restored")\n',
    "include recovery and backup restore in structural invalidation"
)
replace_once(
    app_state,
    '        if (qbankMutation && AppManagers.isReady()) AppManagers.qbankLoading.invalidate()\n',
    '''        if (qbankMutation && AppManagers.isReady()) AppManagers.qbankLoading.invalidate()
        if (reason == "flashcard_changed" || reason == "backup_restored") FlashcardViewModel.invalidateDashboardCache()
        if (progressMutation && AppManagers.isReady()) AppManagers.qbankLoading.invalidateDashboardRows()
''',
    "QBank dashboard progress invalidation"
)
replace_once(
    app_state,
    '        listeners.forEach { listener -> runCatching { listener() } }\n',
    '''        listeners.forEach { listener -> runCatching { listener() } }
        reasonListeners.forEach { entry ->
            if (reason in entry.reasons) runCatching { entry.callback() }
        }
''',
    "dispatch filtered AppState listeners"
)

loading = BASE / "QBankLoadingEngine.kt"
replace_once(
    loading,
    '    private val cacheEpoch = AtomicLong(0L)\n    private val ttlMs = 30_000L\n',
    '''    private val cacheEpoch = AtomicLong(0L)
    private val sourceCatalogGeneration = AtomicLong(0L)
    private val ttlMs = 30_000L
    // Dashboard rows are metadata/progress aggregates only; use a longer bounded cache
    // and invalidate it explicitly on progress or structural mutations.
    private val dashboardTtlMs = 120_000L

    /** Changes only when imported source/test structure or metadata is mutated. */
    fun sourceCatalogGeneration(): Long = sourceCatalogGeneration.get()

    /** Refresh progress-bearing dashboard rows without discarding reusable source/test metadata. */
    fun invalidateDashboardRows() = synchronized(cacheLock) {
        cacheEpoch.incrementAndGet()
        dashboardCache = null
    }
''',
    "QBank catalogue generation and progress-only invalidation"
)
replace_once(
    loading,
    '    fun invalidate(sourceId: Long? = null) = synchronized(cacheLock) {\n        cacheEpoch.incrementAndGet()\n',
    '    fun invalidate(sourceId: Long? = null) = synchronized(cacheLock) {\n        sourceCatalogGeneration.incrementAndGet()\n        cacheEpoch.incrementAndGet()\n',
    "QBank structural generation increment"
)

replace_first(
    loading,
    '            if (now - cached.at < ttlMs) {\n',
    '            if (now - cached.at < dashboardTtlMs) {\n',
    "extend bounded dashboard-row cache lifetime",
)
replace_once(
    loading,
    '        if (cachedAfterJoin != null && System.currentTimeMillis() - cachedAfterJoin.at < ttlMs) {\n',
    '        if (cachedAfterJoin != null && System.currentTimeMillis() - cachedAfterJoin.at < dashboardTtlMs) {\n',
    "extend coalesced dashboard-row cache lifetime"
)

# Remove the white specular hairline painted directly by the Home Continue QBank drawable.
home_visuals = BASE / "RovexClinicalDayHomeVisuals.kt"
replace_once(
    home_visuals,
    """        highlightPaint.color=Color.argb(92,255,255,255)
        highlightRect.set(rect.left+density,rect.top+density,rect.right-density,rect.top+rect.height()*.24f)
        canvas.drawRoundRect(highlightRect,radius*.72f,radius*.72f,highlightPaint)
""",
    """        // No white specular hairline on the Continue QBank CTA; retain its chromatic glass fill and rim.
""",
    "remove Continue QBank white hairline"
)
ren = BASE / "RenActivity.kt"
replace_once(
    ren,
    '''        val baseLeft=root.paddingLeft; val baseTop=root.paddingTop
        val baseRight=root.paddingRight; val baseBottom=root.paddingBottom
        ViewCompat.setOnApplyWindowInsetsListener(root){_,insets->
            val ime=insets.getInsets(WindowInsetsCompat.Type.ime()).bottom
            val bars=insets.getInsets(WindowInsetsCompat.Type.systemBars()).bottom
            root.setPadding(baseLeft,baseTop,baseRight,baseBottom+maxOf(ime,bars))
            insets
        }
''',
    '''        // SystemUi/AdaptiveLayoutManager is the sole insets owner for this screen.
        // Do not install a second listener: SystemUi.immersive posts its listener after setContentView.
''',
    "centralize Frankenstein IME inset ownership in AdaptiveLayoutManager"
)

adaptive = BASE / "AdaptiveLayoutManager.kt"
replace_once(
    adaptive,
    '                protectDisplayCutout:Boolean = true,\n                onMetrics:(Metrics)->Unit = {}) {\n',
    '                protectDisplayCutout:Boolean = true,\n                includeImeInset:Boolean = false,\n                onMetrics:(Metrics)->Unit = {}) {\n',
    "add opt-in IME inset support to the authoritative adaptive layout owner"
)
replace_once(
    adaptive,
    '            val bottom = bars.bottom + dp(v,bottomExtraDp)\n',
    '            val imeBottom = if (includeImeInset) insets.getInsets(WindowInsetsCompat.Type.ime()).bottom else 0\n            val bottom = max(bars.bottom, imeBottom) + dp(v,bottomExtraDp)\n',
    "include IME only when explicitly requested by a screen"
)
system_ui = BASE / "SystemUi.kt"
replace_once(
    system_ui,
    '                    keepStatusBarVisible=false, protectDisplayCutout=false\n',
    '                    keepStatusBarVisible=false, protectDisplayCutout=false,\n                    includeImeInset = activity is RenActivity\n',
    "route Frankenstein IME insets through SystemUi and AdaptiveLayoutManager"
)
replace_once(
    ren,
    'import androidx.core.view.ViewCompat\nimport androidx.core.view.WindowInsetsCompat\n',
    '// Insets are owned by SystemUi/AdaptiveLayoutManager.\n',
    "remove competing RenActivity insets imports"
)
replace_once(
    ren,
    '        val bottomChrome = LinearLayout(this).apply {\n            orientation = LinearLayout.VERTICAL\n',
    '        val bottomChrome = LinearLayout(this).apply {\n            tag = "frankenstein_bottom_chrome"\n            orientation = LinearLayout.VERTICAL\n',
    "tag the IME-aware Frankenstein composer for visibility regression"
)
replace_once(
    ren,
    '        val input=EditText(this).apply {\n            hint="Ask Dr. Frankenstein…"; textSize=15f\n',
    '        val input=EditText(this).apply {\n            tag = "frankenstein_prompt_editor"\n            hint="Ask Dr. Frankenstein…"; textSize=15f\n',
    "tag the Frankenstein prompt editor for IME regression"
)

# Phase 6 originally asserted IME handling in RenActivity. Inset ownership now belongs to
# AdaptiveLayoutManager, and SystemUi opts in only for RenActivity.
ime_test = root / "app/src/test/java/com/localqbank/library/RovexFrankensteinImeAndQBankDensityRegressionTest.kt"
replace_once(
    ime_test,
    '        assertTrue(ren.contains("WindowInsetsCompat.Type.ime()"))\n',
    '        assertTrue(source("java/com/localqbank/library/AdaptiveLayoutManager.kt").contains("WindowInsetsCompat.Type.ime()"))\n        assertTrue(source("java/com/localqbank/library/SystemUi.kt").contains("includeImeInset = activity is RenActivity"))\n',
    "replace obsolete IME double-padding regression contract"
)
quiz = BASE / "QuizActivity.kt"
replace_once(
    quiz,
    '''                val requestedTitle = extraText("title") ?: "QBank"
                val requestedTestId = extraText("testId") ?: ""
                val sessionIdsRaw = extraText("sessionIds")
                val requestedCollectionMode = intent.getBooleanExtra("collectionMode", false) || !sessionIdsRaw.isNullOrBlank()
                val exactQuestionId = extraLong("questionId").let { if (it > 0L) it else -1L }
                val requestedPosition = extraInt("position", -1).let { requested ->
                    if (requested >= 0) requested else b?.getInt("rovex.quiz.position", -1) ?: -1
                }
''',
    '''                val requestedTitle = extraText("title") ?: "QBank"
                val requestedTestId = extraText("testId") ?: ""
                val sessionIdsRaw = extraText("sessionIds")
                val requestedCollectionMode = intent.getBooleanExtra("collectionMode", false) || !sessionIdsRaw.isNullOrBlank()
                // A theme recreation must restore the live cursor, not the original launch extras.
                val restoredSameTest = b?.getString("rovex.quiz.testId") == requestedTestId
                val restoredQuestionId = if (restoredSameTest) b?.getLong("rovex.quiz.questionId", -1L) ?: -1L else -1L
                val exactQuestionId = (restoredQuestionId.takeIf { it > 0L } ?: extraLong("questionId"))
                    .let { if (it > 0L) it else -1L }
                val requestedPosition = if (restoredSameTest) {
                    b?.getInt("rovex.quiz.position", -1) ?: -1
                } else extraInt("position", -1)
''',
    "restore saved same-test cursor before stale Intent extras"
)
replace_once(
    quiz,
    '                val resumeLaunch = intent.getBooleanExtra("resumeLaunch", false)\n',
    '                val resumeLaunch = intent.getBooleanExtra("resumeLaunch", false) && !restoredSameTest\n',
    "do not reapply stale resumeLaunch on same-test recreation"
)
replace_once(
    quiz,
    '            outState.putString("rovex.quiz.stableKey", quizViewModel.state.currentQuestion?.stableKey)\n            outState.putInt("rovex.quiz.questionCount", quizViewModel.state.questionCount)\n',
    '            outState.putString("rovex.quiz.stableKey", quizViewModel.state.currentQuestion?.stableKey)\n            outState.putLong("rovex.quiz.questionId", quizViewModel.state.currentQuestion?.id ?: -1L)\n            outState.putInt("rovex.quiz.questionCount", quizViewModel.state.questionCount)\n',
    "persist exact visible question identity"
)
replace_once(
    home_visuals,
    '    private val highlightPaint=Paint(Paint.ANTI_ALIAS_FLAG).apply { style=Paint.Style.STROKE; strokeWidth=density }\n',
    "    // Continue QBank uses only the chromatic rim; no white highlight paint.\n",
    "remove unused white highlight paint"
)
replace_once(
    home_visuals,
    '    private val highlightRect=RectF()\n',
    "    // No separate white highlight geometry is retained.\n",
    "remove unused white highlight geometry"
)
replace_once(
    home_visuals,
    '        sweepPaint.alpha=alpha; rimPaint.alpha=alpha; highlightPaint.alpha=alpha; base.setAlpha(alpha)\n',
    '        sweepPaint.alpha=alpha; rimPaint.alpha=alpha; base.setAlpha(alpha)\n',
    "remove unused highlight alpha"
)
replace_once(
    home_visuals,
    '        sweepPaint.colorFilter=filter; rimPaint.colorFilter=filter; highlightPaint.colorFilter=filter; base.setColorFilter(filter)\n',
    '        sweepPaint.colorFilter=filter; rimPaint.colorFilter=filter; base.setColorFilter(filter)\n',
    "remove unused highlight color filter"
)
main_library = BASE / "MainQBankLibraryActivity.kt"
replace_once(
    main_library,
    '    private var libraryOrderCache: List<Long>? = null\n',
    '''    private var libraryOrderCache: List<Long>? = null
    private var loadedSourceCatalogGeneration = Long.MIN_VALUE
    private var loadedAtElapsedRealtime = 0L
''',
    "imported-library snapshot identity"
)
replace_once(
    main_library,
    '        if (::list.isInitialized && hasResumedOnce && !sourceLoadInFlight) load(forceRefresh = false)\n',
    '''        if (::list.isInitialized && hasResumedOnce && !sourceLoadInFlight) {
            val generation = AppManagers.qbankLoading.sourceCatalogGeneration()
            val expired = loadedAtElapsedRealtime == 0L ||
                android.os.SystemClock.elapsedRealtime() - loadedAtElapsedRealtime >= 120_000L
            if (generation != loadedSourceCatalogGeneration || expired) load(forceRefresh = false)
        }
''',
    "avoid unchanged imported-library reload on resume"
)
replace_once(
    main_library,
    '            onLoaded = { ordered ->\n                runOnUiThread {\n',
    '            onLoaded = { ordered ->\n                val catalogGenerationAtLoad = AppManagers.qbankLoading.sourceCatalogGeneration()\n                runOnUiThread {\n',
    "capture catalogue generation before main-thread handoff"
)
replace_once(
    main_library,
    '                    libraryOrderCache = ordered.map { it.id }\n                    renderSources(ordered)\n',
    '''                    libraryOrderCache = ordered.map { it.id }
                    loadedSourceCatalogGeneration = catalogGenerationAtLoad
                    loadedAtElapsedRealtime = android.os.SystemClock.elapsedRealtime()
                    renderSources(ordered)
''',
    "record imported-library snapshot generation"
)

exam = BASE / "ExamQBankDistributionActivity.kt"
replace_once(
    exam,
    '''    private data class BuiltIndex(
        val buckets: List<Bucket>,
        val rowsByTopic: Map<Pair<String, String>, List<DashboardTestRow>>,
        val rowsBySubtopic: Map<Triple<String, String, String>, List<DashboardTestRow>>,
        val importedPathFacets: Map<String, List<Pair<String, List<DashboardTestRow>>>>
    )
''',
    '''    private data class BuiltIndex(
        val buckets: List<Bucket>,
        val rowsByTopic: Map<Pair<String, String>, List<DashboardTestRow>>,
        val rowsBySubtopic: Map<Triple<String, String, String>, List<DashboardTestRow>>,
        val importedPathFacets: Map<String, List<Pair<String, List<DashboardTestRow>>>>
    )
    private data class MetadataKey(val testId: String, val name: String, val path: String, val source: String)
    private data class CachedDistributionIndex(
        val track: QBankExamTrack,
        val metadata: List<MetadataKey>,
        val index: BuiltIndex,
        val createdAt: Long
    )
    companion object {
        private val distributionIndexLock = Any()
        // Exactly one bounded process cache; no question HTML or question rows are retained.
        private var cachedDistributionIndex: CachedDistributionIndex? = null
        private const val DISTRIBUTION_INDEX_TTL_MS = 300_000L
    }
''',
    "bounded exam distribution index cache"
)
replace_once(
    exam,
    '    private fun loadRows() {\n',
    '''    private fun metadataKey(sourceRows: List<DashboardTestRow>): List<MetadataKey> =
        sourceRows.map { MetadataKey(it.testId, it.name, it.path, it.source) }

    private fun rebindIndex(index: BuiltIndex, latestRows: List<DashboardTestRow>): BuiltIndex {
        val currentById = latestRows.associateBy { it.testId }
        fun current(rows: List<DashboardTestRow>): List<DashboardTestRow> =
            rows.mapNotNull { currentById[it.testId] }
        return BuiltIndex(
            buckets = index.buckets.map { bucket -> bucket.copy(rows = current(bucket.rows)) },
            rowsByTopic = index.rowsByTopic.mapValues { current(it.value) },
            rowsBySubtopic = index.rowsBySubtopic.mapValues { current(it.value) },
            importedPathFacets = index.importedPathFacets.mapValues { (_, facets) ->
                facets.map { (label, facetRows) -> label to current(facetRows) }
            }
        )
    }

    private fun loadRows() {
''',
    "metadata key and index rebinding helpers"
)
old_method = '''    private fun loadRows() {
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
'''
new_method = '''    private fun loadRows() {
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
                        // Metadata-key construction and all O(N) rebinding stay off the UI thread.
                        val key = metadataKey(loaded)
                        val cached = synchronized(distributionIndexLock) {
                            cachedDistributionIndex?.takeIf {
                                it.track == activeTrack && it.metadata == key &&
                                    System.currentTimeMillis() - it.createdAt < DISTRIBUTION_INDEX_TTL_MS
                            }
                        }
                        if (cached != null) {
                            rebindIndex(cached.index, loaded).also { rebound ->
                                synchronized(distributionIndexLock) {
                                    if (cachedDistributionIndex === cached) {
                                        cachedDistributionIndex = cached.copy(index = rebound, createdAt = System.currentTimeMillis())
                                    }
                                }
                            }
                        } else buildIndex(activeTrack, loaded).also { built ->
                            synchronized(distributionIndexLock) {
                                cachedDistributionIndex = CachedDistributionIndex(activeTrack, key, built, System.currentTimeMillis())
                            }
                        }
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
'''
replace_region(exam, old_method, '    private fun resetIndex()', new_method, "exam QBank index cache integration")

backup = BASE / "BackupManager.kt"
backup_text = backup.read_text(encoding="utf-8")
if 'AppState.changed("backup_restored")' not in backup_text:
    if backup_text.count("AppState.changed()") != 2:
        raise SystemExit("Backup restore notification anchors changed; expected exactly two")
    backup.write_text(backup_text.replace("AppState.changed()", 'AppState.changed("backup_restored")'), encoding="utf-8")

vm = BASE / "FlashcardViewModel.kt"
replace_once(
    vm,
    '    private var refreshJob: Job? = null\n',
    '''    private var refreshJob: Job? = null

    private data class CachedDashboard(val state: FlashcardUiState, val storedAtNanos: Long)
    companion object {
        private val dashboardCacheLock = Any()
        @Volatile private var dashboardCache: CachedDashboard? = null
        private const val DASHBOARD_CACHE_TTL_NANOS = 120_000_000_000L

        fun invalidateDashboardCache() = synchronized(dashboardCacheLock) { dashboardCache = null }
    }

    private fun cachedDashboardState(): FlashcardUiState? = synchronized(dashboardCacheLock) {
        val cached = dashboardCache ?: return@synchronized null
        if (System.nanoTime() - cached.storedAtNanos < DASHBOARD_CACHE_TTL_NANOS) cached.state
        else { dashboardCache = null; null }
    }

    private fun publishState(state: FlashcardUiState) {
        synchronized(dashboardCacheLock) { dashboardCache = CachedDashboard(state, System.nanoTime()) }
        _uiState.value = state
    }
''',
    "process-wide bounded Flashcard dashboard snapshot cache"
)
replace_once(
    vm,
    '    private fun setLoading() {\n        _uiState.update { it.copy(loading = true, error = null) }\n    }\n',
    '''    private fun setLoading() {
        invalidateDashboardCache()
        _uiState.update { it.copy(loading = true, error = null) }
    }
''',
    "invalidate Flashcard snapshot before mutations or stale reads"
)
replace_once(
    vm,
    '    fun refresh() {\n        val request = refreshGeneration.incrementAndGet()\n',
    '''    fun refresh() {
        val cached = cachedDashboardState()
        if (cached != null) {
            refreshGeneration.incrementAndGet()
            refreshJob?.cancel()
            _uiState.value = cached
            return
        }
        val request = refreshGeneration.incrementAndGet()
''',
    "serve fresh process snapshot without SQLite scan"
)
replace_once(
    vm,
    '                    _uiState.value = state\n',
    '                    publishState(state)\n',
    "publish refreshed snapshot into process cache"
)
replace_all(vm, '                _uiState.value = state\n', '                publishState(state)\n', 6, "publish successful Flashcard mutations into process cache")

flash_activity = BASE / "FlashcardActivity.kt"
replace_once(
    flash_activity,
    '    private var pendingDeckScrollY=0\n    private val stateListener:()->Unit={if(!isFinishing && !isDestroyed) flashcardViewModel.refresh()}\n',
    '''    private var pendingDeckScrollY=0
    private val pendingFlashcardRefresh = java.util.concurrent.atomic.AtomicBoolean(false)
    private val stateListener:()->Unit={
        if(!isFinishing && !isDestroyed) {
            if (lifecycle.currentState.isAtLeast(Lifecycle.State.STARTED)) flashcardViewModel.refresh()
            else pendingFlashcardRefresh.set(true)
        }
    }
''',
    "defer Flashcard refresh while screen is stopped"
)
replace_once(
    flash_activity,
    '            AppState.register(stateListener)\n',
    '            AppState.registerForReasons(setOf("flashcard_changed", "backup_restored"), stateListener)\n',
    "subscribe Flashcards only to flashcard mutations"
)
old_resume = '''    override fun onResume(){super.onResume();val theme=ThemeManager.get(this);if(appliedThemeKey!=null&&appliedThemeKey!=theme&&!isFinishing&&!isDestroyed){pendingDeckScrollY=if(::deckScrollView.isInitialized)deckScrollView.scrollY else pendingDeckScrollY;appliedThemeKey=theme;deckFilterButtons.clear();val root=build();setContentView(root);AliveMotion.installTree(root);RovexBottomNavigation.install(this,RovexBottomNavigation.Destination.FLASHCARDS.index,null);TransitionCoordinator.install(this);render(latestState);deckScrollView.post{deckScrollView.scrollTo(0,pendingDeckScrollY)}};flashcardViewModel.refresh()}\n'''
new_resume = '''    override fun onResume(){
        super.onResume()
        val theme=ThemeManager.get(this)
        if(appliedThemeKey!=null&&appliedThemeKey!=theme&&!isFinishing&&!isDestroyed){
            pendingDeckScrollY=if(::deckScrollView.isInitialized)deckScrollView.scrollY else pendingDeckScrollY
            appliedThemeKey=theme;deckFilterButtons.clear()
            val root=build();setContentView(root);AliveMotion.installTree(root)
            RovexBottomNavigation.install(this,RovexBottomNavigation.Destination.FLASHCARDS.index,null)
            TransitionCoordinator.install(this);render(latestState)
            deckScrollView.post{deckScrollView.scrollTo(0,pendingDeckScrollY)}
        }
        if (pendingFlashcardRefresh.compareAndSet(true, false)) flashcardViewModel.refresh()
    }
'''
replace_once(flash_activity, old_resume, new_resume, "remove unconditional Flashcard onResume snapshot")
replace_once(
    flash_activity,
    '    override fun onDestroy(){AppState.unregister(stateListener);super.onDestroy()}\n',
    '    override fun onDestroy(){AppState.unregisterForReasons(stateListener);super.onDestroy()}\n',
    "unregister reason-filtered Flashcard listener"
)

test_path = root / "app/src/test/java/com/localqbank/library/LoadingReuseRegressionSourceTest.kt"
test_path.parent.mkdir(parents=True, exist_ok=True)
test_path.write_text('''package com.localqbank.library

import java.io.File
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class LoadingReuseRegressionSourceTest {
    private fun source(name: String): String =
        File("src/main/java/com/localqbank/library/$name").readText()

    @Test fun flashcardsDoNotRescanOnEveryResumeOrUnrelatedAppStateEvent() {
        val activity = source("FlashcardActivity.kt")
        val appState = source("AppState.kt")
        assertTrue(activity.contains("registerForReasons"))
        assertTrue(activity.contains("flashcard_changed"))
        assertTrue(activity.contains("backup_restored"))
        assertFalse(activity.contains("AppState.register(stateListener)"))
        val resume = activity.substringAfter("override fun onResume(){").substringBefore("private fun build():View")
        val gatedRefresh = "if (pendingFlashcardRefresh.compareAndSet(true, false)) flashcardViewModel.refresh()"
        assertTrue(resume.contains(gatedRefresh))
        assertFalse(resume.replace(gatedRefresh, "").contains("flashcardViewModel.refresh()"))
        assertTrue(appState.contains("if (reason in entry.reasons)"))
    }

    @Test fun importedQBankLibraryRetainsUnchangedCatalogAcrossResume() {
        val activity = source("MainQBankLibraryActivity.kt")
        assertTrue(activity.contains("sourceCatalogGeneration()"))
        assertTrue(activity.contains("generation != loadedSourceCatalogGeneration || expired"))
    }

    @Test fun examDistributionUsesProcessIndexAndRebindsFreshProgressRows() {
        val activity = source("ExamQBankDistributionActivity.kt")
        val pipeline = source("QBankDistributionIndexPipeline.kt")
        assertTrue(activity.contains("QBankDistributionLoadCoordinator.submit("))
        assertTrue(activity.contains("QBankDistributionLoadCoordinator.cancel(distributionOwnerId, distributionRequestId)"))
        assertTrue(activity.contains("indexResult.rowsById[it.testId]"))
        assertTrue(pipeline.contains("cache[key]"))
        assertTrue(pipeline.contains("rebind(cached as T, checkActive)"))
        assertTrue(pipeline.contains("rowsById = currentById"))
    }

    @Test fun continueQBankGlassDoesNotPaintTheWhiteSpecularHairline() {
        val visuals = source("RovexClinicalDayHomeVisuals.kt")
        assertFalse(visuals.contains("canvas.drawRoundRect(highlightRect,radius*.72f,radius*.72f,highlightPaint)"))
        assertTrue(visuals.contains("class RovexFlowingGlassDrawable"))
        assertTrue(visuals.contains("canvas.drawRoundRect(rect,radius,radius,rimPaint)"))
    }
    @Test fun progressChangesInvalidateDashboardRowsWithoutDiscardingSourceCatalog() {
        val appState = source("AppState.kt")
        val engine = source("QBankLoadingEngine.kt")
        assertTrue(appState.contains("invalidateDashboardRows()"))
        assertTrue(appState.contains("backup_restored"))
        assertTrue(engine.contains("fun invalidateDashboardRows()"))
        assertTrue(engine.contains("sourceCatalogGeneration.incrementAndGet()"))
    }
}
''', encoding="utf-8")

theme_test = root / "app/src/test/java/com/localqbank/library/RovexThemeAndImeContinuityRegressionTest.kt"
ime_android_test = root / "app/src/androidTest/java/com/localqbank/library/RovexFrankensteinImeVisibilityInstrumentedTest.kt"
ime_android_test.parent.mkdir(parents=True, exist_ok=True)
ime_android_test.write_text('''package com.localqbank.library

import android.graphics.Rect
import android.view.View
import android.view.ViewGroup
import android.view.inputmethod.InputMethodManager
import android.widget.EditText
import androidx.core.view.ViewCompat
import androidx.core.view.WindowInsetsCompat
import androidx.test.core.app.ActivityScenario
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class RovexFrankensteinImeVisibilityInstrumentedTest {
    @Test fun composerAndEditorRemainAboveTheKeyboardWhenTyping() {
        val instrumentation = InstrumentationRegistry.getInstrumentation()
        val context = instrumentation.targetContext
        ActivityScenario.launch<RenActivity>(android.content.Intent(context, RenActivity::class.java)).use { scenario ->
            scenario.onActivity { activity ->
                val decor = activity.window.decorView as ViewGroup
                val editor = decor.findViewWithTag<EditText>("frankenstein_prompt_editor")
                    ?: error("Frankenstein prompt editor missing")
                editor.requestFocus()
                editor.setShowSoftInputOnFocus(true)
                val imm = activity.getSystemService(InputMethodManager::class.java)
                imm.showSoftInput(editor, InputMethodManager.SHOW_FORCED)
            }
            instrumentation.waitForIdleSync()
            scenario.onActivity { activity ->
                val decor = activity.window.decorView as ViewGroup
                val composer = decor.findViewWithTag<View>("frankenstein_bottom_chrome")
                    ?: error("Frankenstein interactive composer panel missing")
                val editor = decor.findViewWithTag<EditText>("frankenstein_prompt_editor")
                    ?: error("Frankenstein prompt editor missing")
                check(composer.isShown && composer.height > 0) { "Composer panel is hidden after IME opens" }
                check(editor.isShown && editor.hasFocus()) { "Prompt editor lost visibility or focus" }
                val insets = ViewCompat.getRootWindowInsets(decor)
                check(insets?.isVisible(WindowInsetsCompat.Type.ime()) == true) { "IME did not become visible" }
                val visible = Rect()
                check(editor.getGlobalVisibleRect(visible)) { "Prompt editor has no visible screen area" }
                val windowFrame = Rect()
                decor.getWindowVisibleDisplayFrame(windowFrame)
                check(visible.bottom <= windowFrame.bottom) {
                    "Prompt editor is obscured by the keyboard: editorBottom=${visible.bottom}, visibleBottom=${windowFrame.bottom}"
                }
            }
        }
    }
}
''', encoding="utf-8")
# Keep the loader retry contract formatting-independent: production intentionally uses compact Kotlin spacing.
retry_contract = root / "app/src/test/java/com/localqbank/library/QuizQuestionLoaderRetryContractTest.kt"
retry_contract_text = retry_contract.read_text(encoding="utf-8")
old_retry_assertion = '        assertTrue(source.contains("Thread.currentThread().isInterrupted || token != loadToken"))'
new_retry_assertion = '        assertTrue(Regex("""Thread\.currentThread\(\)\.isInterrupted\s*\|\|\s*token\s*!=\s*loadToken""").containsMatchIn(source))'
if new_retry_assertion not in retry_contract_text:
    if retry_contract_text.count(old_retry_assertion) != 1:
        raise SystemExit("QuizQuestionLoader retry contract: expected exactly one formatting-sensitive assertion")
    retry_contract_text = retry_contract_text.replace(old_retry_assertion, new_retry_assertion, 1)
    retry_contract.write_text(retry_contract_text, encoding="utf-8")

theme_test.write_text('''package com.localqbank.library

import java.io.File
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class RovexThemeAndImeContinuityRegressionTest {
    private fun source(name: String): String =
        File("src/main/java/com/localqbank/library/$name").readText()

    @Test fun frankensteinComposerUsesTheCentralImeInsetOwner() {
        val ren = source("RenActivity.kt")
        val systemUi = source("SystemUi.kt")
        val adaptive = source("AdaptiveLayoutManager.kt")
        assertTrue(ren.contains("SOFT_INPUT_ADJUST_RESIZE"))
        assertFalse(ren.contains("ViewCompat.setOnApplyWindowInsetsListener(root)"))
        assertTrue(systemUi.contains("includeImeInset = activity is RenActivity"))
        assertTrue(adaptive.contains("includeImeInset:Boolean = false"))
        assertTrue(adaptive.contains("WindowInsetsCompat.Type.ime()"))
        assertTrue(adaptive.contains("max(bars.bottom, imeBottom)"))
    }

    @Test fun themeRecreationRestoresCurrentQuestionInsteadOfStaleIntentCursor() {
        val quiz = source("QuizActivity.kt")
        assertTrue(quiz.contains("val restoredSameTest = b?.getString(\\"rovex.quiz.testId\\") == requestedTestId"))
        assertTrue(quiz.contains("val restoredQuestionId = if (restoredSameTest)"))
        assertTrue(quiz.contains("if (restoredSameTest) {\\n                    b?.getInt(\\"rovex.quiz.position\\", -1) ?: -1"))
        assertTrue(quiz.contains("getBooleanExtra(\\"resumeLaunch\\", false) && !restoredSameTest"))
        assertTrue(quiz.contains("outState.putLong(\\"rovex.quiz.questionId\\", quizViewModel.state.currentQuestion?.id ?: -1L)"))
        assertTrue(quiz.contains("preferResolutionPosition = exactQuestionId > 0L || resumeLaunch"))
    }
}
''', encoding="utf-8")
assert 'versionCode = 839' in gradle.read_text(encoding="utf-8")
assert 'versionName = "8.3.753"' in gradle.read_text(encoding="utf-8")
for contract_name in ("RovexPhase22HomeAndStudyToolsContractTest.kt", "RovexQBankExplorerAndInteractiveGraphContractTest.kt"):
    contract_text = (root / "app/src/test/java/com/localqbank/library" / contract_name).read_text(encoding="utf-8")
    assert 'versionCode = 839' in contract_text and r'versionName = \"8.3.753\"' in contract_text
assert 'registerForReasons(setOf("flashcard_changed", "backup_restored"), stateListener)' in flash_activity.read_text(encoding="utf-8")
assert 'flashcardViewModel.refresh()}' not in flash_activity.read_text(encoding="utf-8").split('override fun onResume(){',1)[1].split('private fun build():View',1)[0]
assert 'rebindIndex(cached.index, loaded)' in exam.read_text(encoding="utf-8")
print("PASS: v8.3.753 QBank/Flashcard lifecycle loading reuse overlay applied.")
