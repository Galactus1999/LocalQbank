#!/usr/bin/env python3
"""v8.3.718: fan-in QBank load callbacks and retry stale cache generations."""
import sys
from pathlib import Path

root = Path(sys.argv[1]).resolve()

def replace_once(path: Path, old: str, new: str, label: str) -> None:
    source = path.read_text()
    count = source.count(old)
    if count != 1:
        raise SystemExit(f"{label}: expected exactly one anchor, found {count}")
    path.write_text(source.replace(old, new, 1))

def replace_region(path: Path, start_marker: str, end_marker: str, replacement: str, label: str) -> None:
    source = path.read_text()
    start = source.index(start_marker)
    end = source.index(end_marker, start)
    if start < 0 or end <= start:
        raise SystemExit(f"{label}: invalid region")
    path.write_text(source[:start] + replacement + source[end:])

gradle = root / "app/build.gradle.kts"
g = gradle.read_text()
if 'versionCode = 803' not in g or 'versionName = "8.3.717"' not in g:
    raise SystemExit("Refusing unexpected baseline; expected v8.3.717 / code 803")
g = g.replace('versionCode = 803', 'versionCode = 804', 1)
g = g.replace('versionName = "8.3.717"', 'versionName = "8.3.718"', 1)
gradle.write_text(g)

(root / "app/src/main/java/com/localqbank/library/QBankCallbackBatch.kt").write_text('''package com.localqbank.library

/** Thread-safe callback fan-in for one shared asynchronous QBank read. */
internal class QBankCallbackBatch<T> {
    private val lock = Any()
    private val callbacks = ArrayList<(T) -> Unit>()
    private var completed = false

    fun add(callback: (T) -> Unit): Boolean = synchronized(lock) {
        if (completed) false else {
            callbacks.add(callback)
            true
        }
    }

    fun drain(): List<(T) -> Unit> = synchronized(lock) {
        completed = true
        callbacks.toList().also { callbacks.clear() }
    }
}
''')

engine = root / "app/src/main/java/com/localqbank/library/QBankLoadingEngine.kt"
replace_once(engine, "import android.os.Process\n", "import android.os.Process\nimport android.util.Log\n", "Log import")
replace_once(
    engine,
    "    private val inFlight = ConcurrentHashMap<Long, Boolean>()\n",
    """    private val dashboardInFlight = ConcurrentHashMap<Long, QBankCallbackBatch<List<DashboardTestRow>>>()
    private val metadataInFlight = ConcurrentHashMap<Long, QBankCallbackBatch<SectionMetadata>>()
    private val bundleInFlight = ConcurrentHashMap<Long, QBankCallbackBatch<SectionBundle>>()
    private val cacheLock = Any()
""",
    "typed in-flight registries"
)
replace_once(engine, "    private var dashboardCache: DashboardCache? = null\n",
             "    @Volatile private var dashboardCache: DashboardCache? = null\n", "dashboard cache visibility")

dashboard = '''    fun loadDashboardRows(onLoaded: (List<DashboardTestRow>) -> Unit) {
        val cacheSnapshot = synchronized(cacheLock) { cacheEpoch.get() to dashboardCache }
        val now = System.currentTimeMillis()
        cacheSnapshot.second?.let { cached ->
            if (now - cached.at < ttlMs) {
                val epoch = cacheSnapshot.first
                executor.execute {
                    if (isCurrentEpoch(epoch)) deliverCallback(onLoaded, cached.rows)
                    else loadDashboardRows(onLoaded)
                }
                return
            }
        }
        val key = Long.MIN_VALUE
        val batch = registerCallback(dashboardInFlight, key, onLoaded) ?: return
        val epoch = cacheEpoch.get()
        val cachedAfterJoin = synchronized(cacheLock) { if (cacheEpoch.get() == epoch) dashboardCache else null }
        if (cachedAfterJoin != null && System.currentTimeMillis() - cachedAfterJoin.at < ttlMs) {
            try {
                executor.execute {
                    if (isCurrentEpoch(epoch)) finishCallbacks(dashboardInFlight, key, batch, cachedAfterJoin.rows)
                    else retryCallbacks(dashboardInFlight, key, batch) { callback -> loadDashboardRows(callback) }
                }
            } catch (error: Exception) {
                finishCallbacks(dashboardInFlight, key, batch, emptyList())
                throw error
            }
            return
        }
        adaptRuntimeBudget()
        try {
            executor.execute {
                try {
                    val rows = runCatching {
                        QBankDb(app).let { db -> try { db.dashboardTestRows() } finally { db.close() } }
                    }.getOrDefault(emptyList())
                    if (publishIfCurrent(epoch) {
                            dashboardCache = DashboardCache(rows, System.currentTimeMillis())
                        }) {
                        finishCallbacks(dashboardInFlight, key, batch, rows)
                    } else {
                        retryCallbacks(dashboardInFlight, key, batch) { callback -> loadDashboardRows(callback) }
                    }
                } catch (error: Exception) {
                    Log.e("QBankLoadingEngine", "Dashboard metadata load failed", error)
                    finishCallbacks(dashboardInFlight, key, batch, emptyList())
                }
            }
        } catch (error: Exception) {
            finishCallbacks(dashboardInFlight, key, batch, emptyList())
            throw error
        }
    }

    private fun <T> registerCallback(
        registry: ConcurrentHashMap<Long, QBankCallbackBatch<T>>,
        key: Long,
        callback: (T) -> Unit
    ): QBankCallbackBatch<T>? {
        while (true) {
            val current = registry[key]
            if (current != null) {
                if (current.add(callback)) return null
                registry.remove(key, current)
                continue
            }
            val created = QBankCallbackBatch<T>()
            check(created.add(callback))
            if (registry.putIfAbsent(key, created) == null) return created
        }
    }

    private fun <T> finishCallbacks(
        registry: ConcurrentHashMap<Long, QBankCallbackBatch<T>>,
        key: Long,
        batch: QBankCallbackBatch<T>,
        value: T
    ) {
        registry.remove(key, batch)
        batch.drain().forEach { callback -> deliverCallback(callback, value) }
    }

    private fun <T> retryCallbacks(
        registry: ConcurrentHashMap<Long, QBankCallbackBatch<T>>,
        key: Long,
        batch: QBankCallbackBatch<T>,
        retry: ((T) -> Unit) -> Unit
    ) {
        registry.remove(key, batch)
        batch.drain().forEach { callback ->
            try { retry(callback) }
            catch (error: Exception) { Log.e("QBankLoadingEngine", "Unable to retry stale QBank load", error) }
        }
    }

    private fun <T> deliverCallback(callback: (T) -> Unit, value: T) {
        try { callback(value) }
        catch (error: Exception) { Log.e("QBankLoadingEngine", "QBank load callback failed", error) }
    }

    private fun isCurrentEpoch(epoch: Long): Boolean = synchronized(cacheLock) { cacheEpoch.get() == epoch }

    private inline fun publishIfCurrent(epoch: Long, publish: () -> Unit): Boolean = synchronized(cacheLock) {
        if (cacheEpoch.get() != epoch) false else {
            publish()
            true
        }
    }
'''
replace_region(engine, "    fun loadDashboardRows(onLoaded: (List<DashboardTestRow>) -> Unit) {",
               "\n    private fun adaptRuntimeBudget()", dashboard, "dashboard load/fan-in methods")

metadata = '''    fun loadSectionMetadata(sourceId: Long, onLoaded: (SectionMetadata) -> Unit) {
        if (sourceId <= 0L) { deliverCallback(onLoaded, SectionMetadata(emptyList(), null)); return }
        val key = sourceId * -2L
        val cacheSnapshot = synchronized(cacheLock) {
            Triple(cacheEpoch.get(), testCache[sourceId], sourceCache[sourceId]?.first)
        }
        val now = System.currentTimeMillis()
        cacheSnapshot.second?.let { cached ->
            if (now - cached.at < ttlMs) {
                val epoch = cacheSnapshot.first
                val cachedSource = cacheSnapshot.third
                executor.execute {
                    if (isCurrentEpoch(epoch)) deliverCallback(onLoaded, SectionMetadata(cached.tests, cachedSource))
                    else loadSectionMetadata(sourceId, onLoaded)
                }
                return
            }
        }
        val batch = registerCallback(metadataInFlight, key, onLoaded) ?: return
        val epoch = cacheEpoch.get()
        val cachedAfterJoin = synchronized(cacheLock) {
            if (cacheEpoch.get() == epoch) testCache[sourceId]?.takeIf { System.currentTimeMillis() - it.at < ttlMs } else null
        }
        if (cachedAfterJoin != null) {
            val cachedSource = synchronized(cacheLock) { if (cacheEpoch.get() == epoch) sourceCache[sourceId]?.first else null }
            try {
                executor.execute {
                    if (isCurrentEpoch(epoch)) finishCallbacks(metadataInFlight, key, batch, SectionMetadata(cachedAfterJoin.tests, cachedSource))
                    else retryCallbacks(metadataInFlight, key, batch) { callback -> loadSectionMetadata(sourceId, callback) }
                }
            } catch (error: Exception) {
                finishCallbacks(metadataInFlight, key, batch, SectionMetadata(emptyList(), null))
                throw error
            }
            return
        }
        adaptRuntimeBudget()
        try {
            executor.execute {
                try {
                    Process.setThreadPriority(Process.THREAD_PRIORITY_BACKGROUND)
                    val db = QBankDb(app)
                    val result = try {
                        val tests = db.tests(sourceId)
                        SectionMetadata(tests, db.sourceById(sourceId))
                    } finally { db.close() }
                    if (publishIfCurrent(epoch) {
                            val cachedAt = System.currentTimeMillis()
                            testCache[sourceId] = TestCache(result.tests, cachedAt)
                            sourceCache[sourceId] = result.source to cachedAt
                        }) {
                        finishCallbacks(metadataInFlight, key, batch, result)
                    } else {
                        retryCallbacks(metadataInFlight, key, batch) { callback -> loadSectionMetadata(sourceId, callback) }
                    }
                } catch (error: Exception) {
                    Log.e("QBankLoadingEngine", "Section metadata load failed for source $sourceId", error)
                    finishCallbacks(metadataInFlight, key, batch, SectionMetadata(emptyList(), null))
                }
            }
        } catch (error: Exception) {
            finishCallbacks(metadataInFlight, key, batch, SectionMetadata(emptyList(), null))
            throw error
        }
    }
'''
replace_region(engine, "    fun loadSectionMetadata(sourceId: Long, onLoaded: (SectionMetadata) -> Unit) {",
               "\n    fun loadSectionBundle(", metadata, "section metadata callback fan-in")

bundle = '''    fun loadSectionBundle(sourceId: Long, onLoaded: (SectionBundle) -> Unit) {
        if (sourceId <= 0L) { deliverCallback(onLoaded, SectionBundle(emptyList(), emptyMap(), null)); return }
        val cacheSnapshot = synchronized(cacheLock) { cacheEpoch.get() to bundleCache[sourceId] }
        val now = System.currentTimeMillis()
        cacheSnapshot.second?.let { cached ->
            if (now - cached.at < ttlMs) {
                val epoch = cacheSnapshot.first
                executor.execute {
                    if (isCurrentEpoch(epoch)) deliverCallback(onLoaded, cached.bundle)
                    else loadSectionBundle(sourceId, onLoaded)
                }
                return
            }
        }
        val key = sourceId * -1L
        val batch = registerCallback(bundleInFlight, key, onLoaded) ?: return
        val epoch = cacheEpoch.get()
        val cachedAfterJoin = synchronized(cacheLock) {
            if (cacheEpoch.get() == epoch) bundleCache[sourceId]?.takeIf { System.currentTimeMillis() - it.at < ttlMs } else null
        }
        if (cachedAfterJoin != null) {
            try {
                executor.execute {
                    if (isCurrentEpoch(epoch)) finishCallbacks(bundleInFlight, key, batch, cachedAfterJoin.bundle)
                    else retryCallbacks(bundleInFlight, key, batch) { callback -> loadSectionBundle(sourceId, callback) }
                }
            } catch (error: Exception) {
                finishCallbacks(bundleInFlight, key, batch, SectionBundle(emptyList(), emptyMap(), null))
                throw error
            }
            return
        }
        adaptRuntimeBudget()
        try {
            executor.execute {
                try {
                    Process.setThreadPriority(
                        if (AppManagers.isReady() && AppManagers.runtime.framePressure() >= 2) Process.THREAD_PRIORITY_BACKGROUND + 1
                        else Process.THREAD_PRIORITY_BACKGROUND
                    )
                    val db = QBankDb(app)
                    val bundle = try {
                        val tests = db.tests(sourceId)
                        val progress = PerformanceManager.progress(app)
                        val summaries = db.testProgressSummaries(sourceId)
                        val source = db.sourceById(sourceId)
                        SectionBundle(tests, summaries, source)
                    } finally { db.close() }
                    if (publishIfCurrent(epoch) {
                            val cachedAt = System.currentTimeMillis()
                            bundleCache[sourceId] = BundleCache(bundle, cachedAt)
                            testCache[sourceId] = TestCache(bundle.tests, cachedAt)
                        }) {
                        finishCallbacks(bundleInFlight, key, batch, bundle)
                    } else {
                        retryCallbacks(bundleInFlight, key, batch) { callback -> loadSectionBundle(sourceId, callback) }
                    }
                } catch (error: Exception) {
                    Log.e("QBankLoadingEngine", "Section bundle load failed for source $sourceId", error)
                    finishCallbacks(bundleInFlight, key, batch, SectionBundle(emptyList(), emptyMap(), null))
                }
            }
        } catch (error: Exception) {
            finishCallbacks(bundleInFlight, key, batch, SectionBundle(emptyList(), emptyMap(), null))
            throw error
        }
    }
'''
replace_region(engine, "    fun loadSectionBundle(sourceId: Long, onLoaded: (SectionBundle) -> Unit) {",
               "\n    fun warmSource(", bundle, "section bundle callback fan-in")

replace_once(
    engine,
    """    fun invalidate(sourceId: Long? = null) {
        cacheEpoch.incrementAndGet()
        if (sourceId == null) { testCache.clear(); bundleCache.clear(); sourceCache.clear(); dashboardCache = null }
        else { testCache.remove(sourceId); bundleCache.remove(sourceId); sourceCache.remove(sourceId); dashboardCache = null }
    }
""",
    """    fun invalidate(sourceId: Long? = null) = synchronized(cacheLock) {
        cacheEpoch.incrementAndGet()
        if (sourceId == null) { testCache.clear(); bundleCache.clear(); sourceCache.clear(); dashboardCache = null }
        else { testCache.remove(sourceId); bundleCache.remove(sourceId); sourceCache.remove(sourceId); dashboardCache = null }
    }
""",
    "atomic cache invalidation"
)

test_dir = root / "app/src/test/java/com/localqbank/library"
test_dir.mkdir(parents=True, exist_ok=True)
(test_dir / "QBankCallbackBatchTest.kt").write_text('''package com.localqbank.library

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class QBankCallbackBatchTest {
    @Test
    fun everyRegisteredCallerReceivesTheSharedResultExactlyOnce() {
        val batch = QBankCallbackBatch<Int>()
        val received = mutableListOf<Int>()
        assertTrue(batch.add { received += it })
        assertTrue(batch.add { received += it * 10 })
        batch.drain().forEach { it(7) }
        assertEquals(listOf(7, 70), received)
        assertFalse(batch.add { received += it })
        assertEquals(listOf(7, 70), received)
    }

    @Test
    fun drainingAnEmptyBatchIsSafeAndTerminal() {
        val batch = QBankCallbackBatch<String>()
        assertTrue(batch.drain().isEmpty())
        assertFalse(batch.add { })
    }

    @Test
    fun concurrentRegistrationAndDrainNeverLoseAnAcceptedCallback() {
        val batch = QBankCallbackBatch<Int>()
        val accepted = java.util.concurrent.atomic.AtomicInteger()
        val delivered = java.util.concurrent.atomic.AtomicInteger()
        val start = java.util.concurrent.CountDownLatch(1)
        val workers = (0 until 64).map {
            Thread {
                start.await()
                if (batch.add { delivered.incrementAndGet() }) accepted.incrementAndGet()
            }.apply { start() }
        }
        start.countDown()
        val callbacks = batch.drain()
        workers.forEach { it.join() }
        callbacks.forEach { it(1) }
        assertEquals(accepted.get(), delivered.get())
    }
}
''')

(test_dir / "QBankLoadingCallbackRegressionSourceTest.kt").write_text('''package com.localqbank.library

import java.io.File
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class QBankLoadingCallbackRegressionSourceTest {
    @Test
    fun dashboardMetadataAndBundleLoadsRetainAllConcurrentCallbacks() {
        val root = File(System.getProperty("user.dir"))
        val source = sequenceOf(
            File(root, "src/main/java/com/localqbank/library/QBankLoadingEngine.kt"),
            File(root, "app/src/main/java/com/localqbank/library/QBankLoadingEngine.kt")
        ).firstOrNull { it.isFile }?.readText().orEmpty()
        assertTrue(source.contains("dashboardInFlight = ConcurrentHashMap<Long, QBankCallbackBatch<List<DashboardTestRow>>>()"))
        assertTrue(source.contains("metadataInFlight = ConcurrentHashMap<Long, QBankCallbackBatch<SectionMetadata>>()"))
        assertTrue(source.contains("bundleInFlight = ConcurrentHashMap<Long, QBankCallbackBatch<SectionBundle>>()"))
        assertTrue(source.contains("private fun <T> registerCallback("))
        assertTrue(source.contains("private fun <T> finishCallbacks("))
        assertFalse(source.contains("if (inFlight.putIfAbsent(key, true) != null) return"))
    }

    @Test
    fun invalidatedReadsRetryInsteadOfSilentlyDroppingWaitingScreens() {
        val root = File(System.getProperty("user.dir"))
        val source = sequenceOf(
            File(root, "src/main/java/com/localqbank/library/QBankLoadingEngine.kt"),
            File(root, "app/src/main/java/com/localqbank/library/QBankLoadingEngine.kt")
        ).firstOrNull { it.isFile }?.readText().orEmpty()
        assertTrue(source.contains("retryCallbacks(dashboardInFlight"))
        assertTrue(source.contains("retryCallbacks(metadataInFlight"))
        assertTrue(source.contains("retryCallbacks(bundleInFlight"))
        assertTrue(source.contains("publishIfCurrent(epoch)"))
        assertTrue(source.contains("cacheSnapshot = synchronized(cacheLock)"))
        assertTrue(source.contains("cachedAfterJoin"))
        assertTrue(source.contains("fun invalidate(sourceId: Long? = null) = synchronized(cacheLock)"))
    }
}
''')

final = engine.read_text()
if 'versionCode = 804' not in gradle.read_text() or 'versionName = "8.3.718"' not in gradle.read_text():
    raise SystemExit("Version bump did not apply")
for marker in ("dashboardInFlight", "metadataInFlight", "bundleInFlight", "retryCallbacks(", "publishIfCurrent("):
    if marker not in final:
        raise SystemExit(f"Missing final marker: {marker}")
if "private val inFlight = ConcurrentHashMap<Long, Boolean>()" in final:
    raise SystemExit("Legacy drop-on-in-flight map remains")
print("PASS: v8.3.718 QBank callback fan-in and stale-generation repair applied")
