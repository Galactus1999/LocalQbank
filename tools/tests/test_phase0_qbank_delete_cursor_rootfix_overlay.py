import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OVERLAY = ROOT / ".github/ci/phase0_qbank_delete_cursor_rootfix_overlay.py"

MANAGER = """package com.localqbank.library
class QBankSourceDeletionManager {
                if (!exists) {
                    val orphan = db.rawQuery(
                        "SELECT COUNT(*) FROM test WHERE source_id=?",
                        arrayOf(sourceId.toString())
                    ).use { c -> c.moveToFirst(); c.getLong(0) }
                    return@runCatching orphan == 0L
                }
                withWriteRetry("delete-progress") {
                        val globalResumeBelongsToSource = globalCursorBelongsToSource(
                            sourceId, progressMeta("last_resume_global").orEmpty()
                        )
                        val globalSolvedBelongsToSource = globalCursorBelongsToSource(
                            sourceId, progressMeta("last_solved_global").orEmpty()
                        )
                        QBankProgressMetaOwnership.deleteResumeKeysForSource(db, sourceId, sourceName)
                        if (globalResumeBelongsToSource) putProgressMeta("last_resume_global", "")
                        if (globalSolvedBelongsToSource) putProgressMeta("last_solved_global", "")
                }
                var questionBatches = 0
                withWriteRetry("delete-source-finalize") {
                    QBankProgressMetaOwnership.deleteResumeKeysForSource(db, sourceId, sourceName)
                }
    private fun progressMeta(key: String): String? = db.rawQuery(
}
"""
TESTS = """class QBankDeletionIsolationTest {
    @Test
    fun repeatedDeleteIsIdempotentAndCannotAffectAnotherSource() {
}
"""

PARTIAL_MANAGER = """package com.localqbank.library
class QBankSourceDeletionManager {
                if (!exists) {
                    val orphan = db.rawQuery(
                        "SELECT COUNT(*) FROM test WHERE source_id=?",
                        arrayOf(sourceId.toString())
                    ).use { c -> c.moveToFirst(); c.getLong(0) }
                    if (orphan != 0L) return@runCatching false

                    // Idempotent retry after the source row has already disappeared must still
                    // finish source-owned metadata cleanup. Global cursors carry a durable source
                    // ID, so ownership remains resolvable even after the test/source rows are gone.
                    withWriteRetry("delete-missing-source-progress") {
                        QBankWriteCoordinator.lock.lock()
                        var transactionStarted = false
                        try {
                            db.beginTransactionNonExclusive()
                            transactionStarted = true
                                clearGlobalCursorMetadataForSource(sourceId)
                            QBankProgressMetaOwnership.deleteResumeKeysForSource(db, sourceId, null)
                            db.setTransactionSuccessful()
                        } finally {
                            if (transactionStarted) db.endTransaction()
                            QBankWriteCoordinator.lock.unlock()
                        }
                    }
                    return@runCatching true
                }
                withWriteRetry("delete-progress") {
                        clearGlobalCursorMetadataForSource(sourceId)
                        QBankProgressMetaOwnership.deleteResumeKeysForSource(db, sourceId, sourceName)
                }
                var questionBatches = 0
                withWriteRetry("delete-source-finalize") {
                    QBankProgressMetaOwnership.deleteResumeKeysForSource(db, sourceId, sourceName)
                }
    private fun progressMeta(key: String): String? = db.rawQuery(
}
"""

class Phase0QBankDeleteCursorOverlayTest(unittest.TestCase):
    def test_overlay_repairs_retry_path_and_is_idempotent(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manager = root / "app/src/main/java/com/localqbank/library/QBankSourceDeletionManager.kt"
            test = root / "app/src/androidTest/java/com/localqbank/library/QBankDeletionIsolationTest.kt"
            manager.parent.mkdir(parents=True)
            test.parent.mkdir(parents=True)
            manager.write_text(MANAGER, encoding="utf-8")
            test.write_text(TESTS, encoding="utf-8")
            result = subprocess.run([sys.executable, str(OVERLAY), str(root)], check=False, capture_output=True, text=True)
            self.assertEqual(0, result.returncode, msg=result.stdout + result.stderr)
            first_manager = manager.read_text(encoding="utf-8")
            first_test = test.read_text(encoding="utf-8")
            self.assertIn('delete-missing-source-progress', first_manager)
            self.assertIn('clearGlobalCursorMetadataForSource(sourceId)', first_manager)
            self.assertIn('globalCursorBelongsToSource(sourceId, progressMeta("last_resume_global")', first_manager)
            self.assertIn('repeatedDeleteAfterSourceRowGoneStillClearsOnlyItsExplicitGlobalCursors', first_test)
            self.assertEqual(2, first_manager.count("clearGlobalCursorMetadataForSource(sourceId)"))
            # The source-present transaction is transformed, while the independent finalizer
            # retains its own source-name metadata cleanup. This catches the old global-count bug.
            self.assertEqual(2, first_manager.count("deleteResumeKeysForSource(db, sourceId, sourceName)"))
            self.assertEqual(1, first_manager.count('withWriteRetry("delete-source-finalize")'))
            self.assertEqual(1, first_test.count("fun repeatedDeleteAfterSourceRowGoneStillClearsOnlyItsExplicitGlobalCursors"))
            self.assertIn("deleteResumeKeysForSource(db, sourceId, null)", first_manager)
            result = subprocess.run([sys.executable, str(OVERLAY), str(root)], check=False, capture_output=True, text=True)
            self.assertEqual(0, result.returncode, msg=result.stdout + result.stderr)
            self.assertEqual(first_manager, manager.read_text(encoding="utf-8"))
            self.assertEqual(first_test, test.read_text(encoding="utf-8"))

    def test_overlay_repairs_partially_transformed_selected_archive(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manager = root / "app/src/main/java/com/localqbank/library/QBankSourceDeletionManager.kt"
            test = root / "app/src/androidTest/java/com/localqbank/library/QBankDeletionIsolationTest.kt"
            manager.parent.mkdir(parents=True)
            test.parent.mkdir(parents=True)
            manager.write_text(PARTIAL_MANAGER, encoding="utf-8")
            test.write_text(TESTS, encoding="utf-8")
            result = subprocess.run([sys.executable, str(OVERLAY), str(root)], check=False, capture_output=True, text=True)
            self.assertEqual(0, result.returncode, msg=result.stdout + result.stderr)
            transformed = manager.read_text(encoding="utf-8")
            progress = transformed.split('withWriteRetry("delete-progress") {', 1)[1].split("var questionBatches = 0", 1)[0]
            self.assertIn("clearGlobalCursorMetadataForSource(sourceId)", progress)
            self.assertIn("deleteResumeKeysForSource(db, sourceId, sourceName)", progress)
            self.assertEqual(2, transformed.count("clearGlobalCursorMetadataForSource(sourceId)"))
            self.assertEqual(2, transformed.count("deleteResumeKeysForSource(db, sourceId, sourceName)"))
            self.assertEqual(1, transformed.count('withWriteRetry("delete-source-finalize")'))
            result = subprocess.run([sys.executable, str(OVERLAY), str(root)], check=False, capture_output=True, text=True)
            self.assertEqual(0, result.returncode, msg=result.stdout + result.stderr)
            self.assertEqual(transformed, manager.read_text(encoding="utf-8"))


    def test_overlay_repairs_indentation_drift_without_rewriting_valid_transaction(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manager = root / "app/src/main/java/com/localqbank/library/QBankSourceDeletionManager.kt"
            test = root / "app/src/androidTest/java/com/localqbank/library/QBankDeletionIsolationTest.kt"
            manager.parent.mkdir(parents=True)
            test.parent.mkdir(parents=True)
            # This selected-archive state has the correct transaction and helper calls,
            # but one call is indented differently from the overlay's canonical template.
            manager.write_text(PARTIAL_MANAGER, encoding="utf-8")
            test.write_text(TESTS, encoding="utf-8")
            result = subprocess.run([sys.executable, str(OVERLAY), str(root)], check=False, capture_output=True, text=True)
            self.assertEqual(0, result.returncode, msg=result.stdout + result.stderr)
            transformed = manager.read_text(encoding="utf-8")
            self.assertEqual(2, len(__import__("re").findall(
                r"\bclearGlobalCursorMetadataForSource\s*\(\s*sourceId\s*\)", transformed
            )))
            self.assertEqual(1, transformed.count('withWriteRetry("delete-missing-source-progress")'))
            self.assertEqual(1, transformed.count('withWriteRetry("delete-source-finalize")'))
            result = subprocess.run([sys.executable, str(OVERLAY), str(root)], check=False, capture_output=True, text=True)
            self.assertEqual(0, result.returncode, msg=result.stdout + result.stderr)
            self.assertEqual(transformed, manager.read_text(encoding="utf-8"))

if __name__ == "__main__":
    unittest.main()
