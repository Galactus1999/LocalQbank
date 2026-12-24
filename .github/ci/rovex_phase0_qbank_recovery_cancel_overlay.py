#!/usr/bin/env python3
"""Phase 0: make QBank recovery-worker cancellation cooperative and test teardown deterministic."""
from pathlib import Path
import sys

BASE = Path("app/src/main/java/com/localqbank/library")
AT = Path("app/src/androidTest/java/com/localqbank/library")
TEST = Path("app/src/test/java/com/localqbank/library")

def replace(root, rel, old, new, label):
    path = root / rel
    source = path.read_text(encoding="utf-8")
    old_count = source.count(old)
    new_count = source.count(new)
    # Some intentional insertions wrap the original anchor (for example, adding
    # a cancellation guard immediately before the old admission statements).
    # In that additive case the original occurs once inside the single patched
    # block. Accept that exact shape as already applied, but reject a second,
    # separate old block or any duplicate replacement.
    additive_reentry = old in new and old_count == 1 and new_count == 1
    if (old_count == 0 and new_count == 1) or additive_reentry:
        return
    if old_count != 1 or new_count != 0:
        raise SystemExit(
            f"FATAL Phase0 {label}: expected one original block or one exact patched block "
            f"(original={old_count}, patched={new_count})"
        )
    path.write_text(source.replace(old, new, 1), encoding="utf-8")

def patch(root):
    root = root.resolve()
    gradle = (root / "app/build.gradle.kts").read_text(encoding="utf-8")
    if 'applicationId = "com.localqbank.library"' not in gradle:
        raise SystemExit("FATAL Phase0 unexpected applicationId")

    replace(root, BASE / "QBankDeletionRecoveryWorker.kt",
'''            if (ResilienceManager.isAppForeground()) return@withContext Result.retry()
            Process.setThreadPriority(Process.THREAD_PRIORITY_LOWEST)
''',
'''            if (isStopped) throw CancellationException("QBank recovery stopped before admission")
            if (ResilienceManager.isAppForeground()) return@withContext Result.retry()
            Process.setThreadPriority(Process.THREAD_PRIORITY_LOWEST)
''', "worker admission cancellation")

    replace(root, BASE / "QBankDeletionRecoveryWorker.kt",
'''                while (true) {
                    val ids = db.pendingDeletingSourceIds()
                    if (ids.isEmpty()) break
                    ids.forEach { id ->
                        if (ResilienceManager.isAppForeground()) { failed = true; return@forEach }
                        val ok = runCatching {
                            db.deleteSource(
                                id,
                                repairSearchIndex = false,
                                maxQuestionBatches = 8,
                                shouldPause = { ResilienceManager.isAppForeground() }
                            )
                        }.getOrDefault(false)
                        if (!ok) failed = true
                    }
                    if (failed) break
                }
''',
'''                while (true) {
                    if (isStopped) throw CancellationException("QBank recovery stopped between source batches")
                    val ids = db.pendingDeletingSourceIds()
                    if (ids.isEmpty()) break
                    ids.forEach { id ->
                        if (isStopped) throw CancellationException("QBank recovery stopped before source cleanup")
                        if (ResilienceManager.isAppForeground()) { failed = true; return@forEach }
                        val ok = runCatching {
                            db.deleteSource(
                                id,
                                repairSearchIndex = false,
                                maxQuestionBatches = 8,
                                shouldPause = { isStopped || ResilienceManager.isAppForeground() }
                            )
                        }.getOrDefault(false)
                        if (isStopped) throw CancellationException("QBank recovery stopped after source cleanup boundary")
                        if (!ok) failed = true
                    }
                    if (failed) break
                }
''', "worker batch cancellation")

    replace(root, BASE / "QBankDeletionRecoveryWorker.kt",
'''            val currentGeneration = applicationContext
                .getSharedPreferences(PREFS, Context.MODE_PRIVATE)
''',
'''            if (isStopped) throw CancellationException("QBank recovery stopped before completion")
            val currentGeneration = applicationContext
                .getSharedPreferences(PREFS, Context.MODE_PRIVATE)
''', "worker completion cancellation")

    replace(root, BASE / "QBankSourceDeletionManager.kt",
'''                if (paused) return@runCatching false

                val remainingAfterBudget = if (questionBatches >= maxQuestionBatches.coerceAtLeast(1)) {
''',
'''                if (paused || shouldPause?.invoke() == true) return@runCatching false

                val remainingAfterBudget = if (questionBatches >= maxQuestionBatches.coerceAtLeast(1)) {
''', "finalize cancellation boundary")

    replace(root, AT / "QBankDeletionIsolationTest.kt",
'''    private fun cancelRecoveryWork() {
        val context = ApplicationProvider.getApplicationContext<Context>()
        runCatching { WorkManager.getInstance(context).cancelUniqueWork(QBANK_RECOVERY_WORK).result.get() }
        context.getSharedPreferences("qbank_recovery_state", Context.MODE_PRIVATE).edit().clear().commit()
    }
''',
'''    private fun cancelRecoveryWork() {
        val context = ApplicationProvider.getApplicationContext<Context>()
        val workManager = WorkManager.getInstance(context)
        workManager.cancelUniqueWork(QBANK_RECOVERY_WORK).result.get(10, java.util.concurrent.TimeUnit.SECONDS)
        val work = workManager.getWorkInfosForUniqueWork(QBANK_RECOVERY_WORK)
            .get(10, java.util.concurrent.TimeUnit.SECONDS)
        check(work.all { it.state.isFinished }) { "QBank recovery work remained active during test database reset" }
        // A cancelled worker may be unwinding a bounded SQLite batch. Synchronize with the
        // shared write coordinator before replacing the provider-owned test database.
        QBankWriteCoordinator.lock.lock()
        try { /* wait for any active QBank write transaction to leave its critical section */ }
        finally { QBankWriteCoordinator.lock.unlock() }
        check(context.getSharedPreferences("qbank_recovery_state", Context.MODE_PRIVATE)
            .edit().clear().commit()) { "Unable to reset QBank recovery test state" }
    }
''', "test worker teardown barrier")

    test = '''package com.localqbank.library
import java.io.File
import org.junit.Assert.assertTrue
import org.junit.Test

class QBankDeletionRecoveryCancellationContractTest {
    private fun source(name: String): String =
        File("src/main/java/com/localqbank/library/$name").readText()

    @Test fun recoveryWorkerChecksCancellationAtEveryDurableBoundary() {
        val worker = source("QBankDeletionRecoveryWorker.kt")
        assertTrue(worker.contains("if (isStopped) throw CancellationException"))
        assertTrue(worker.contains("shouldPause = { isStopped || ResilienceManager.isAppForeground() }"))
    }

    @Test fun deletionManagerChecksPauseBeforeFinalSourceRemoval() {
        val manager = source("QBankSourceDeletionManager.kt")
        assertTrue(manager.contains("if (paused || shouldPause?.invoke() == true) return@runCatching false"))
    }

    @Test fun instrumentationTeardownWaitsForRecoveryCancellationAndWriteQuiescence() {
        val test = File("src/androidTest/java/com/localqbank/library/QBankDeletionIsolationTest.kt").readText()
        assertTrue(test.contains("getWorkInfosForUniqueWork(QBANK_RECOVERY_WORK)"))
        assertTrue(test.contains("QBankWriteCoordinator.lock.lock()"))
        assertTrue(test.contains("it.state.isFinished"))
    }
}
'''
    test_path = root / TEST / "QBankDeletionRecoveryCancellationContractTest.kt"
    test_path.parent.mkdir(parents=True, exist_ok=True)
    existing = test_path.read_text(encoding="utf-8") if test_path.exists() else None
    if existing is not None and existing != test:
        raise SystemExit("FATAL Phase0 cancellation contract test differs from expected content")
    if existing is None:
        test_path.write_text(test, encoding="utf-8")

    worker = (root / BASE / "QBankDeletionRecoveryWorker.kt").read_text(encoding="utf-8")
    manager = (root / BASE / "QBankSourceDeletionManager.kt").read_text(encoding="utf-8")
    teardown = (root / AT / "QBankDeletionIsolationTest.kt").read_text(encoding="utf-8")
    if worker.count("if (isStopped) throw CancellationException") < 3:
        raise SystemExit("FATAL Phase0 worker cancellation guards missing")
    if "shouldPause = { isStopped || ResilienceManager.isAppForeground() }" not in worker:
        raise SystemExit("FATAL Phase0 worker pause callback is not cancellation-aware")
    if "if (paused || shouldPause?.invoke() == true)" not in manager:
        raise SystemExit("FATAL Phase0 deletion finalization pause guard missing")
    if "getWorkInfosForUniqueWork(QBANK_RECOVERY_WORK)" not in teardown:
        raise SystemExit("FATAL Phase0 test teardown does not await WorkManager cancellation")
    print("PASS: Phase 0 QBank recovery cancellation overlay")

if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: overlay.py PROJECT_DIR")
    patch(Path(sys.argv[1]))
