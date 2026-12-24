import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OVERLAY = ROOT / ".github/ci/phase0_qbank_missing_source_cursor_overlay.py"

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

class Phase0QBankMissingSourceCursorOverlayTest(unittest.TestCase):
    def test_instrumentation_repeats_the_entire_deletion_isolation_class(self):
        runner = (ROOT / ".github/ci/adaptive-instrumentation.sh").read_text(encoding="utf-8")
        self.assertIn("-e class 'com.localqbank.library.QBankDeletionIsolationTest'", runner)
        self.assertNotIn(
            "-e class 'com.localqbank.library.QBankDeletionIsolationTest#",
            runner,
        )
        self.assertIn(
            "INSTRUMENTATION_STATUS: test=repeatedDeleteAfterSourceRowGoneStillClearsOnlyItsExplicitGlobalCursors",
            runner,
        )

    def test_overlay_repairs_retry_path_and_is_idempotent(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manager = root / "app/src/main/java/com/localqbank/library/QBankSourceDeletionManager.kt"
            test = root / "app/src/androidTest/java/com/localqbank/library/QBankDeletionIsolationTest.kt"
            manager.parent.mkdir(parents=True)
            test.parent.mkdir(parents=True)
            manager.write_text(MANAGER, encoding="utf-8")
            test.write_text(TESTS, encoding="utf-8")
            first = subprocess.run([sys.executable, str(OVERLAY), str(root)], capture_output=True, text=True)
            self.assertEqual(0, first.returncode, first.stdout + first.stderr)
            first_manager = manager.read_text(encoding="utf-8")
            first_tests = test.read_text(encoding="utf-8")
            self.assertIn('delete-missing-source-progress', first_manager)
            self.assertIn('clearGlobalCursorMetadataForSource(sourceId)', first_manager)
            self.assertIn('QBankProgressMetaOwnership.deleteResumeKeysForSource(db, sourceId, null)', first_manager)
            self.assertIn('repeatedDeleteAfterSourceRowGoneStillClearsOnlyItsExplicitGlobalCursors', first_tests)
            self.assertEqual(2, first_manager.count('clearGlobalCursorMetadataForSource(sourceId)'))
            # The independent finalization cleanup remains present and unchanged.
            self.assertEqual(1, first_manager.count('withWriteRetry("delete-source-finalize")'))
            self.assertEqual(2, first_manager.count('deleteResumeKeysForSource(db, sourceId, sourceName)'))
            second = subprocess.run([sys.executable, str(OVERLAY), str(root)], capture_output=True, text=True)
            self.assertEqual(0, second.returncode, second.stdout + second.stderr)
            self.assertEqual(first_manager, manager.read_text(encoding="utf-8"))
            self.assertEqual(first_tests, test.read_text(encoding="utf-8"))

    def test_overlay_fails_closed_when_source_present_cleanup_is_duplicated(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manager = root / "app/src/main/java/com/localqbank/library/QBankSourceDeletionManager.kt"
            test = root / "app/src/androidTest/java/com/localqbank/library/QBankDeletionIsolationTest.kt"
            manager.parent.mkdir(parents=True)
            test.parent.mkdir(parents=True)
            duplicated = MANAGER.replace(
                '                        if (globalSolvedBelongsToSource) putProgressMeta("last_solved_global", "")\\n',
                '                        if (globalSolvedBelongsToSource) putProgressMeta("last_solved_global", "")\\n'
                '                        QBankProgressMetaOwnership.deleteResumeKeysForSource(db, sourceId, sourceName)\\n',
            )
            manager.write_text(duplicated, encoding="utf-8")
            test.write_text(TESTS, encoding="utf-8")
            result = subprocess.run([sys.executable, str(OVERLAY), str(root)], capture_output=True, text=True)
            self.assertNotEqual(0, result.returncode)
            self.assertIn("expected one old or already-transformed scoped block", result.stderr)

    def test_overlay_fails_closed_when_progress_scope_is_ambiguous(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manager = root / "app/src/main/java/com/localqbank/library/QBankSourceDeletionManager.kt"
            test = root / "app/src/androidTest/java/com/localqbank/library/QBankDeletionIsolationTest.kt"
            manager.parent.mkdir(parents=True)
            test.parent.mkdir(parents=True)
            manager.write_text(MANAGER.replace('var questionBatches = 0', 'var questionBatches = 0\nvar questionBatches = 0'), encoding="utf-8")
            test.write_text(TESTS, encoding="utf-8")
            result = subprocess.run([sys.executable, str(OVERLAY), str(root)], capture_output=True, text=True)
            self.assertNotEqual(0, result.returncode)
            self.assertIn("ambiguous scope boundaries", result.stderr)

if __name__ == "__main__":
    unittest.main()
