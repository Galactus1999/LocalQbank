#!/usr/bin/env python3
"""Repair idempotent QBank deletion retries after the source row has been removed."""
from pathlib import Path
import sys

EARLY_OLD = """                if (!exists) {
                    val orphan = db.rawQuery(
                        "SELECT COUNT(*) FROM test WHERE source_id=?",
                        arrayOf(sourceId.toString())
                    ).use { c -> c.moveToFirst(); c.getLong(0) }
                    return@runCatching orphan == 0L
                }
"""
EARLY_NEW = """                if (!exists) {
                    val orphan = db.rawQuery(
                        "SELECT COUNT(*) FROM test WHERE source_id=?",
                        arrayOf(sourceId.toString())
                    ).use { c -> c.moveToFirst(); c.getLong(0) }
                    if (orphan != 0L) return@runCatching false

                    // The source/test rows may already be gone while old cursor metadata
                    // survived an interrupted or pre-fix deletion. Finish only source-owned
                    // metadata cleanup; the encoded source ID is the fallback owner.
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
                            try {
                                if (transactionStarted) db.endTransaction()
                            } finally {
                                QBankWriteCoordinator.lock.unlock()
                            }
                        }
                    }
                    return@runCatching true
                }
"""
OLD_GLOBAL = """                        val globalResumeBelongsToSource = globalCursorBelongsToSource(
                            sourceId, progressMeta("last_resume_global").orEmpty()
                        )
                        val globalSolvedBelongsToSource = globalCursorBelongsToSource(
                            sourceId, progressMeta("last_solved_global").orEmpty()
                        )
"""
NEW_GLOBAL = """                        clearGlobalCursorMetadataForSource(sourceId)
"""
OLD_CLEAR = """                        QBankProgressMetaOwnership.deleteResumeKeysForSource(db, sourceId, sourceName)
                        if (globalResumeBelongsToSource) putProgressMeta("last_resume_global", "")
                        if (globalSolvedBelongsToSource) putProgressMeta("last_solved_global", "")
"""
NEW_CLEAR = """                        QBankProgressMetaOwnership.deleteResumeKeysForSource(db, sourceId, sourceName)
"""
HELPER_MARKER = """    private fun progressMeta(key: String): String? = db.rawQuery(
"""
HELPER = """    private fun clearGlobalCursorMetadataForSource(sourceId: Long) {
        if (globalCursorBelongsToSource(sourceId, progressMeta("last_resume_global").orEmpty())) {
            putProgressMeta("last_resume_global", "")
        }
        if (globalCursorBelongsToSource(sourceId, progressMeta("last_solved_global").orEmpty())) {
            putProgressMeta("last_solved_global", "")
        }
    }

"""
TEST_MARKER = """    @Test
    fun repeatedDeleteIsIdempotentAndCannotAffectAnotherSource() {
"""
TEST_METHOD = """    @Test
    fun repeatedDeleteAfterSourceRowGoneStillClearsOnlyItsExplicitGlobalCursors() {
        assertTrue(db.deleteSource(1L, repairSearchIndex = false))

        // Simulate metadata surviving an interrupted/older deletion after source and test
        // rows have disappeared. The four-field cursor retains its explicit source owner.
        db.putProgressMeta("last_resume_global", "delete-test|0|1|3000")
        db.putProgressMeta("last_solved_global", "delete-test|0|1|3000")
        db.putProgressMeta("source:1:resume", "delete-test|0")

        assertTrue(db.deleteSource(1L, repairSearchIndex = false))
        assertEquals("", db.getProgressMeta("last_resume_global"))
        assertEquals("", db.getProgressMeta("last_solved_global"))
        assertNull(db.getProgressMeta("source:1:resume"))

        // A live test->source relation outranks an inconsistent encoded source ID.
        db.putProgressMeta("last_resume_global", "keep-test|0|1|4000")
        db.putProgressMeta("last_solved_global", "keep-test|0|1|4000")
        assertTrue(db.deleteSource(1L, repairSearchIndex = false))
        assertEquals("keep-test|0|1|4000", db.getProgressMeta("last_resume_global"))
        assertEquals("keep-test|0|1|4000", db.getProgressMeta("last_solved_global"))
        assertNotNull(db.sourceById(2L))
    }

"""

def replace_once(text, old, new, label):
    old_count, new_count = text.count(old), text.count(new)
    if old_count == 1 and new_count == 0:
        return text.replace(old, new, 1)
    if old_count == 0 and new_count == 1:
        return text
    raise SystemExit(f"{label}: expected exactly one old or new anchor; old={old_count}, new={new_count}")

def replace_in_scope(text, start_marker, end_marker, old, new, label, allow_overlap=False):
    if text.count(start_marker) != 1 or text.count(end_marker) != 1:
        raise SystemExit(f"{label}: ambiguous scope boundaries")
    start = text.index(start_marker)
    end = text.index(end_marker, start + len(start_marker))
    if end <= start:
        raise SystemExit(f"{label}: invalid scope ordering")
    scope = text[start:end]
    if allow_overlap:
        old_count, new_count = scope.count(old), scope.count(new)
        # NEW_CLEAR is intentionally a prefix of OLD_CLEAR, so the valid
        # pre-transform state has exactly one of each. Any extra occurrence
        # is ambiguous and must fail closed rather than silently retain a
        # duplicate source-owned cleanup call.
        if old_count == 1 and new_count == 1:
            scope = scope.replace(old, new, 1)
        elif old_count == 0 and new_count == 1:
            pass
        else:
            raise SystemExit(f"{label}: expected one old or already-transformed scoped block; old={old_count}, new={new_count}")
    else:
        scope = replace_once(scope, old, new, label)
    return text[:start] + scope + text[end:]

def main(root):
    root = Path(root)
    manager = root / "app/src/main/java/com/localqbank/library/QBankSourceDeletionManager.kt"
    test = root / "app/src/androidTest/java/com/localqbank/library/QBankDeletionIsolationTest.kt"
    if not manager.is_file() or not test.is_file():
        raise SystemExit("QBank deletion manager or isolation instrumentation test is missing")

    source = manager.read_text(encoding="utf-8")
    source = replace_once(source, EARLY_OLD, EARLY_NEW, "missing-source retry cleanup")
    source = replace_in_scope(
        source,
        'withWriteRetry("delete-progress") {',
        "var questionBatches = 0",
        OLD_GLOBAL,
        NEW_GLOBAL,
        "source-present cursor cleanup",
    )
    # The finalization transaction has its own independent sourceName cleanup.
    # Scope this transformation to delete-progress; file-wide counts are ambiguous.
    source = replace_in_scope(
        source,
        'withWriteRetry("delete-progress") {',
        "var questionBatches = 0",
        OLD_CLEAR,
        NEW_CLEAR,
        "source-present metadata cleanup",
        allow_overlap=True,
    )

    if HELPER.strip() not in source:
        if source.count(HELPER_MARKER) != 1:
            raise SystemExit("global cursor helper insertion point is missing or ambiguous")
        source = source.replace(HELPER_MARKER, HELPER + HELPER_MARKER, 1)
    if source.count("private fun clearGlobalCursorMetadataForSource(sourceId: Long)") != 1:
        raise SystemExit("global cursor helper must exist exactly once")
    if source.count("clearGlobalCursorMetadataForSource(sourceId)") != 2:
        raise SystemExit("expected exactly two lifecycle calls: missing-source retry and source-present progress")
    manager.write_text(source, encoding="utf-8")

    tests = test.read_text(encoding="utf-8")
    if TEST_METHOD.strip() not in tests:
        if tests.count(TEST_MARKER) != 1:
            raise SystemExit("missing-source cursor regression insertion point is missing or ambiguous")
        tests = tests.replace(TEST_MARKER, TEST_METHOD + TEST_MARKER, 1)
    if tests.count("fun repeatedDeleteAfterSourceRowGoneStillClearsOnlyItsExplicitGlobalCursors()") != 1:
        raise SystemExit("missing-source cursor regression test must exist exactly once")
    test.write_text(tests, encoding="utf-8")
    print("PASS: missing-source deletion retries clean only explicitly owned global cursors")

if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: phase0_qbank_missing_source_cursor_overlay.py <project-root>")
    main(sys.argv[1])
