#!/usr/bin/env python3
"""v8.3.745: make QBank catalogue cache complete and every load terminal."""
from pathlib import Path
import sys

BASE = Path("app/src/main/java/com/localqbank/library")

def replace_once(path, old, new, label):
    source = path.read_text(encoding="utf-8")
    if new in source: return
    if source.count(old) != 1: raise SystemExit(f"FATAL {label}: expected one anchor, found {source.count(old)}")
    path.write_text(source.replace(old, new, 1), encoding="utf-8")

def replace_region(path, start, end, replacement, label):
    source = path.read_text(encoding="utf-8")
    if replacement.strip() in source: return
    if source.count(start) != 1 or source.count(end) != 1:
        raise SystemExit(f"FATAL {label}: region boundary missing or ambiguous")
    a, b = source.index(start), source.index(end, source.index(start))
    if b <= a: raise SystemExit(f"FATAL {label}: invalid region")
    path.write_text(source[:a] + replacement + source[b:], encoding="utf-8")

def update_version_contract(root):
    path = root / "app/src/test/java/com/localqbank/library/RovexPhase22HomeAndStudyToolsContractTest.kt"
    text = path.read_text(encoding="utf-8")
    for old, new in (("versionCode = 830", "versionCode = 831"),
                     (r'versionName = \"8.3.744\"', r'versionName = \"8.3.745\"')):
        if text.count(old) == 1: text = text.replace(old, new, 1)
        elif new not in text: raise SystemExit(f"FATAL Phase 22 version contract missing {old}")
    path.write_text(text, encoding="utf-8")

def validate(root):
    gradle = (root / "app/build.gradle.kts").read_text(encoding="utf-8")
    if 'versionCode = 831' not in gradle or 'versionName = "8.3.745"' not in gradle:
        raise SystemExit("FATAL v8.3.745 version contract invalid")
    engine = (root / BASE / "QBankLoadingEngine.kt").read_text(encoding="utf-8")
    for token in ("SourceCatalogCache", "sourceCatalogCache = null", "AtomicBoolean(false)",
                  "if (!published) { attempt(true)", "if (!isCurrentEpoch(epoch)) { attempt(true)",
                  "QBank source catalogue database read failed", "onError: (Exception) -> Unit"):
        if token not in engine: raise SystemExit(f"FATAL QBank catalogue postcondition missing: {token}")
    explorer_test = (root / "app/src/test/java/com/localqbank/library/RovexQBankExplorerAndInteractiveGraphContractTest.kt").read_text(encoding="utf-8")
    if 'versionCode = 831' not in explorer_test or r'versionName = \"8.3.745\"' not in explorer_test:
        raise SystemExit("FATAL generated QBank Explorer version contract is stale")
    activity = (root / BASE / "MainQBankLibraryActivity.kt").read_text(encoding="utf-8")
    if "QBANK_SOURCE_CATALOG_LOAD" not in activity or "Your data has not been deleted" not in activity:
        raise SystemExit("FATAL QBank catalogue failure UI/latch contract missing")

def patch(root):
    root = root.resolve()
    gradle = root / "app/build.gradle.kts"
    g = gradle.read_text(encoding="utf-8")
    if 'versionCode = 831' in g and 'versionName = "8.3.745"' in g:
        explorer_test = root / "app/src/test/java/com/localqbank/library/RovexQBankExplorerAndInteractiveGraphContractTest.kt"
        replace_once(explorer_test, 'assertTrue(gradle.contains("versionCode = 830"))',
                     'assertTrue(gradle.contains("versionCode = 831"))', "QBank Explorer version-code contract")
        replace_once(explorer_test, 'assertTrue(gradle.contains("versionName = \\"8.3.744\\""))',
                     'assertTrue(gradle.contains("versionName = \\"8.3.745\\""))', "QBank Explorer version-name contract")
        validate(root)
        print("PASS: v8.3.745 QBank catalogue overlay already applied")
        return
    if 'versionCode = 830' not in g or 'versionName = "8.3.744"' not in g:
        raise SystemExit("FATAL baseline mismatch; expected v8.3.744/code 830")
    gradle.write_text(g.replace("versionCode = 830", "versionCode = 831", 1)
                       .replace('versionName = "8.3.744"', 'versionName = "8.3.745"', 1), encoding="utf-8")
    update_version_contract(root)
    explorer_test = root / "app/src/test/java/com/localqbank/library/RovexQBankExplorerAndInteractiveGraphContractTest.kt"
    replace_once(explorer_test, 'assertTrue(gradle.contains("versionCode = 830"))',
                 'assertTrue(gradle.contains("versionCode = 831"))', "QBank Explorer version-code contract")
    replace_once(explorer_test, 'assertTrue(gradle.contains("versionName = \\"8.3.744\\""))',
                 'assertTrue(gradle.contains("versionName = \\"8.3.745\\""))', "QBank Explorer version-name contract")

    engine = root / BASE / "QBankLoadingEngine.kt"
    replace_once(engine, "import java.util.concurrent.atomic.AtomicLong\n",
                 "import java.util.concurrent.atomic.AtomicLong\nimport java.util.concurrent.atomic.AtomicBoolean\n",
                 "atomic callback terminal import")
    replacement = r'''    /** Fast Home-library source path; uses only a complete catalogue snapshot. */
    fun loadSources(
        forceRefresh: Boolean = false,
        onError: (Exception) -> Unit = { Log.e("QBankLoadingEngine", "Source catalogue load failed", it) },
        onLoaded: (List<Source>) -> Unit
    ) = loadSourceCatalog(forceRefresh, false, onLoaded, onError)

    /** Dedicated QBank catalogue path. A stale generation is retried, never silently dropped. */
    fun loadLibrarySources(
        forceRefresh: Boolean = false,
        onError: (Exception) -> Unit = { Log.e("QBankLoadingEngine", "Library catalogue load failed", it) },
        onLoaded: (List<Source>) -> Unit
    ) = loadSourceCatalog(forceRefresh, true, onLoaded, onError)

    private fun loadSourceCatalog(
        forceRefresh: Boolean,
        applyLibraryOrder: Boolean,
        onLoaded: (List<Source>) -> Unit,
        onError: (Exception) -> Unit
    ) {
        val terminal = AtomicBoolean(false)
        fun succeed(sources: List<Source>) {
            if (terminal.compareAndSet(false, true)) try { onLoaded(sources) }
            catch (error: Exception) { Log.e("QBankLoadingEngine", "Source catalogue callback failed", error) }
        }
        fun fail(error: Exception) {
            if (terminal.compareAndSet(false, true)) try { onError(error) }
            catch (callbackError: Exception) { Log.e("QBankLoadingEngine", "Source catalogue error callback failed", callbackError) }
        }
        fun order(sources: List<Source>): List<Source> {
            if (!applyLibraryOrder) return sources
            return try {
                android.os.Trace.beginSection("Rovex.qbank-library-order-read")
                try {
                    RovexPerformanceTrace.scoped("qbank-library-order-read") {
                        val stored = MainRepository(app).use { it.qbankLibraryOrder() }
                        val rank = stored.withIndex().associate { it.value to it.index }
                        sources.sortedWith(compareBy<Source> { rank[it.id] ?: Int.MAX_VALUE }.thenByDescending { it.id })
                    }
                } finally { android.os.Trace.endSection() }
            } catch (error: Exception) {
                Log.w("QBankLoadingEngine", "Unable to read saved QBank order; using stable source order", error)
                sources.sortedByDescending { it.id }
            }
        }
        fun attempt(refresh: Boolean) {
            if (terminal.get()) return
            val epoch = cacheEpoch.get()
            val cached = synchronized(cacheLock) {
                sourceCatalogCache?.takeIf { System.currentTimeMillis() - it.at < ttlMs }?.sources
            }
            if (!refresh && cached != null) {
                try {
                    sourceExecutor.execute {
                        if (!isCurrentEpoch(epoch)) { attempt(true); return@execute }
                        val ordered = order(cached)
                        if (isCurrentEpoch(epoch)) succeed(ordered) else attempt(true)
                    }
                } catch (error: Exception) { fail(error) }
                return
            }
            try {
                sourceExecutor.execute {
                    Process.setThreadPriority(Process.THREAD_PRIORITY_DEFAULT)
                    try {
                        android.os.Trace.beginSection("Rovex.qbank-library-source-read")
                        val sources = try {
                            RovexPerformanceTrace.scoped("qbank-library-source-read") {
                                QBankDb(app).let { db -> try { db.sources() } finally { db.close() } }
                            }
                        } finally { android.os.Trace.endSection() }
                        val published = synchronized(cacheLock) {
                            if (cacheEpoch.get() != epoch) false else {
                                val now = System.currentTimeMillis()
                                sourceCatalogCache = SourceCatalogCache(sources, now)
                                sourceCache.clear()
                                sources.forEach { sourceCache[it.id] = it to now }
                                true
                            }
                        }
                        if (!published) { attempt(true); return@execute }
                        val ordered = order(sources)
                        if (isCurrentEpoch(epoch)) succeed(ordered) else attempt(true)
                    } catch (error: Exception) {
                        if (!isCurrentEpoch(epoch)) attempt(true)
                        else {
                            Log.e("QBankLoadingEngine", "QBank source catalogue database read failed", error)
                            fail(error)
                        }
                    }
                }
            } catch (error: Exception) { fail(error) }
        }
        attempt(forceRefresh)
    }

'''
    replace_region(engine, "    /** Fast Home-library source path.", "    /**\n     * Foreground-only resume lookup.", replacement,
                   "source catalogue loading functions")
    replace_once(engine, "    private val sourceCache = ConcurrentHashMap<Long, Pair<Source?, Long>>()\n",
                 "    private val sourceCache = ConcurrentHashMap<Long, Pair<Source?, Long>>()\n"
                 "    private data class SourceCatalogCache(val sources: List<Source>, val at: Long)\n"
                 "    @Volatile private var sourceCatalogCache: SourceCatalogCache? = null\n",
                 "complete source catalogue snapshot")
    replace_once(engine,
        "        if (sourceId == null) { testCache.clear(); bundleCache.clear(); sourceCache.clear(); dashboardCache = null }\n"
        "        else { testCache.remove(sourceId); bundleCache.remove(sourceId); sourceCache.remove(sourceId); dashboardCache = null }\n",
        "        sourceCatalogCache = null // every source mutation invalidates the complete catalogue snapshot\n"
        "        if (sourceId == null) { testCache.clear(); bundleCache.clear(); sourceCache.clear(); dashboardCache = null }\n"
        "        else { testCache.remove(sourceId); bundleCache.remove(sourceId); sourceCache.remove(sourceId); dashboardCache = null }\n",
        "complete catalogue invalidation")

    activity = root / BASE / "MainQBankLibraryActivity.kt"
    load_method = r'''    private fun load(forceRefresh: Boolean = false) {
        if (!::list.isInitialized || sourceLoadInFlight) return
        sourceLoadInFlight = true
        list.removeAllViews()
        list.addView(TextView(this).apply {
            text = "Loading imported QBanks…"; textSize = 14f; gravity = Gravity.CENTER
            setTextColor(ThemeManager.muted(this@MainQBankLibraryActivity)); setPadding(0, d(24), 0, d(24))
        })
        AppManagers.qbankLoading.loadLibrarySources(
            forceRefresh = forceRefresh,
            onLoaded = { ordered ->
                runOnUiThread {
                    sourceLoadInFlight = false
                    if (isFinishing || isDestroyed) return@runOnUiThread
                    libraryOrderCache = ordered.map { it.id }
                    renderSources(ordered)
                }
            },
            onError = { error ->
                runOnUiThread {
                    sourceLoadInFlight = false
                    if (isFinishing || isDestroyed) return@runOnUiThread
                    ProductionCrashReporter.recordNonFatal(error, "QBANK_SOURCE_CATALOG_LOAD")
                    list.removeAllViews()
                    list.addView(TextView(this).apply {
                        text = "Unable to load imported QBanks. Your data has not been deleted. Tap to retry."
                        textSize = 14f; gravity = Gravity.CENTER; setPadding(d(18), d(24), d(18), d(24))
                        setTextColor(ThemeManager.text(this@MainQBankLibraryActivity))
                        setOnClickListener { load(forceRefresh = true) }
                    }, LinearLayout.LayoutParams(-1, d(104)))
                }
            }
        )
    }

'''
    replace_region(activity, "    private fun load(forceRefresh: Boolean = false) {", "    private fun persistOrder(",
                   load_method, "QBank library load terminal/error UI")
    validate(root)
    print("PASS: v8.3.745 complete QBank catalogue snapshot, stale-generation retry, explicit DB failure and retry UI")

if __name__ == "__main__":
    if len(sys.argv) != 2: raise SystemExit("usage: rovex_757_qbank_catalog_terminal_overlay.py PROJECT_DIR")
    patch(Path(sys.argv[1]))
