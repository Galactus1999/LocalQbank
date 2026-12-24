#!/usr/bin/env python3
"""Contract tests for the Phase 0 QBank recovery cancellation overlay."""
from pathlib import Path
import tempfile
import unittest
import importlib.util

SCRIPT = Path(__file__).resolve().parents[2] / ".github/ci/rovex_phase0_qbank_recovery_cancel_overlay.py"
spec = importlib.util.spec_from_file_location("phase0_recovery_overlay", SCRIPT)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

class Phase0RecoveryCancellationOverlayTest(unittest.TestCase):
    def test_patch_is_idempotent_and_enforces_cancellation_contract(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "app/build.gradle.kts").parent.mkdir(parents=True)
            (root / "app/build.gradle.kts").write_text('''plugins { id("com.android.application") }
android { defaultConfig { applicationId = "com.localqbank.library" } }
''')
            for rel, content in {
                "app/src/main/java/com/localqbank/library/QBankDeletionRecoveryWorker.kt": '''package com.localqbank.library
import kotlinx.coroutines.CancellationException
class QBankDeletionRecoveryWorker {
suspend fun doWork() {
            if (ResilienceManager.isAppForeground()) return@withContext Result.retry()
            Process.setThreadPriority(Process.THREAD_PRIORITY_LOWEST)
                while (true) {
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
            val currentGeneration = applicationContext
                .getSharedPreferences(PREFS, Context.MODE_PRIVATE)
}
}''',
                "app/src/main/java/com/localqbank/library/QBankSourceDeletionManager.kt": '''class QBankSourceDeletionManager {
                if (paused) return@runCatching false

                val remainingAfterBudget = if (questionBatches >= maxQuestionBatches.coerceAtLeast(1)) {
''',
                "app/src/androidTest/java/com/localqbank/library/QBankDeletionIsolationTest.kt": '''class QBankDeletionIsolationTest {
    private fun cancelRecoveryWork() {
        val context = ApplicationProvider.getApplicationContext<Context>()
        runCatching { WorkManager.getInstance(context).cancelUniqueWork(QBANK_RECOVERY_WORK).result.get() }
        context.getSharedPreferences("qbank_recovery_state", Context.MODE_PRIVATE).edit().clear().commit()
    }
}'''
            }.items():
                p = root / rel
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(content)
            module.patch(root)
            snapshot = {
                p.relative_to(root): p.read_bytes()
                for p in root.rglob("*")
                if p.is_file()
            }
            module.patch(root)
            repeated_snapshot = {
                p.relative_to(root): p.read_bytes()
                for p in root.rglob("*")
                if p.is_file()
            }
            self.assertEqual(snapshot, repeated_snapshot, "second overlay application must be byte-for-byte inert")
            worker = (root / "app/src/main/java/com/localqbank/library/QBankDeletionRecoveryWorker.kt").read_text()
            self.assertGreaterEqual(worker.count("if (isStopped) throw CancellationException"), 3)
            self.assertIn("shouldPause = { isStopped || ResilienceManager.isAppForeground() }", worker)

if __name__ == "__main__":
    unittest.main()
