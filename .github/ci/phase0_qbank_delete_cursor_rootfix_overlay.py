#!/usr/bin/env python3
"""Repair source-deletion retries so explicit global cursors are cleared after source-row removal."""
from pathlib import Path
import re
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
BARE_CLEAR = """                        QBankProgressMetaOwnership.deleteResumeKeysForSource(db, sourceId, sourceName)
"""
NEW_CLEAR = """                        clearGlobalCursorMetadataForSource(sourceId)
                        QBankProgressMetaOwnership.deleteResumeKeysForSource(db, sourceId, sourceName)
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

        // Simulate durable metadata surviving an interrupted/older deletion after the
        // source and test rows have already disappeared. The encoded source ID is authoritative.
        db.putProgressMeta("last_resume_global", "delete-test|0|1|3000")
        db.putProgressMeta("last_solved_global", "delete-test|0|1|3000")
        db.putProgressMeta("source:1:resume", "delete-test|0")

        assertTrue(db.deleteSource(1L, repairSearchIndex = false))
        assertEquals("", db.getProgressMeta("last_resume_global"))
        assertEquals("", db.getProgressMeta("last_solved_global"))
        assertNull(db.getProgressMeta("source:1:resume"))

        // A retry for source 1 must not erase the other source's global study position.
        db.putProgressMeta("last_resume_global", "keep-test|0|2|4000")
        db.putProgressMeta("last_solved_global", "keep-test|0|2|4000")
        assertTrue(db.deleteSource(1L, repairSearchIndex = false))
        assertEquals("keep-test|0|2|4000", db.getProgressMeta("last_resume_global"))
        assertEquals("keep-test|0|2|4000", db.getProgressMeta("last_solved_global"))
    }

"""
def rep(text, old, new, label):
    old_count, new_count = text.count(old), text.count(new)
    if old_count == 1 and new_count == 0:
        return text.replace(old, new, 1)
    if old_count == 0 and new_count == 1:
        return text
    raise SystemExit(f"{label}: expected exactly one old or new anchor; old={old_count}, new={new_count}")

def ensure_missing_source_cleanup(source):
    """Accept only a fully repaired missing-source branch, regardless of indentation.

    The selected archive can contain a partially applied earlier overlay. Do not
    compare a large Kotlin block byte-for-byte when the semantic transaction is
    already present; validate the unique branch and its complete transaction.
    """
    old_count = source.count(EARLY_OLD)
    new_count = source.count(EARLY_NEW)
    if old_count == 1 and new_count == 0:
        return source.replace(EARLY_OLD, EARLY_NEW, 1)
    if old_count == 0 and new_count == 1:
        return source

    if old_count != 0 or new_count != 0:
        raise SystemExit(
            "missing-source retry cleanup: ambiguous legacy/transformed anchors; "
            f"old={old_count}, new={new_count}"
        )

    starts = list(re.finditer(r"(?m)^[ \t]*if \(!exists\) \{[ \t]*$", source))
    if len(starts) != 1:
        raise SystemExit(
            "missing-source retry cleanup: expected one recognizable already-repaired "
            f"missing-source branch; found={len(starts)}"
        )
    start = starts[0].start()
    tail = source[start:]
    branch_indent = re.match(r"[ \t]*", tail).group(0)
    return_indent = branch_indent + "    "
    ending_pattern = (
        r"(?m)^" + re.escape(return_indent)
        + r"return@runCatching true[ \t]*\n^"
        + re.escape(branch_indent) + r"\}"
    )
    endings = list(re.finditer(ending_pattern, tail))
    if len(endings) != 1:
        raise SystemExit(
            "missing-source retry cleanup: expected one terminal success boundary; "
            f"found={len(endings)}"
        )
    block = tail[:endings[0].end()]
    required = (
        "if (orphan != 0L) return@runCatching false",
        'withWriteRetry("delete-missing-source-progress")',
        "QBankWriteCoordinator.lock.lock()",
        "db.beginTransactionNonExclusive()",
        "clearGlobalCursorMetadataForSource(sourceId)",
        "QBankProgressMetaOwnership.deleteResumeKeysForSource(db, sourceId, null)",
        "db.setTransactionSuccessful()",
        "if (transactionStarted) db.endTransaction()",
        "QBankWriteCoordinator.lock.unlock()",
        "return@runCatching true",
    )
    missing = [item for item in required if item not in block]
    if missing:
        raise SystemExit(
            "missing-source retry cleanup: indentation-independent branch is incomplete; "
            + "; ".join(missing)
        )
    return source


def helper_call_count(text):
    return len(re.findall(r"\bclearGlobalCursorMetadataForSource\s*\(\s*sourceId\s*\)", text))


def rep_in_scope(text, start_marker, end_marker, old, new, label):
    """Replace only the source-present progress transaction; preserve finalization cleanup."""
    start_count, end_count = text.count(start_marker), text.count(end_marker)
    if start_count != 1 or end_count != 1:
        raise SystemExit(
            f"{label}: expected unique scope boundaries; start={start_count}, end={end_count}"
        )
    start = text.index(start_marker)
    end = text.index(end_marker, start + len(start_marker))
    if end <= start:
        raise SystemExit(f"{label}: invalid scope boundary ordering")
    scope = text[start:end]
    old_count, new_count, bare_count = scope.count(old), scope.count(new), scope.count(BARE_CLEAR)
    helper_count = helper_call_count(scope)
    if old_count == 1 and helper_count == 0:
        scope = scope.replace(old, new, 1)
    elif old_count == 1 and helper_count == 1:
        # The helper call may already be present with different indentation than the
        # legacy global declaration anchor. Keep it and remove only the obsolete booleans.
        scope = scope.replace(old, BARE_CLEAR, 1)
    elif old_count == 0 and new_count == 1 and helper_count == 1:
        pass
    elif old_count == 0 and bare_count == 1 and helper_count == 1:
        pass
    elif old_count == 0 and bare_count == 1 and helper_count == 0:
        scope = scope.replace(BARE_CLEAR, new, 1)
    else:
        raise SystemExit(
            f"{label}: ambiguous source-present cleanup; old={old_count}, "
            f"complete={new_count}, bare={bare_count}, helper_calls={helper_count}"
        )
    return text[:start] + scope + text[end:]


def main(root):
    root = Path(root)
    manager = root / "app/src/main/java/com/localqbank/library/QBankSourceDeletionManager.kt"
    test = root / "app/src/androidTest/java/com/localqbank/library/QBankDeletionIsolationTest.kt"
    if not manager.is_file() or not test.is_file():
        raise SystemExit("QBank deletion manager or isolation instrumented test is missing")
    source = manager.read_text(encoding="utf-8")
    source = ensure_missing_source_cleanup(source)
    # Do not gate on file-wide counts here. After the missing-source branch is
    # transformed, exactly one helper call is a valid intermediate state while the
    # source-present delete-progress scope still contains its legacy declaration.
    # rep_in_scope below owns that transition and validates only the correct scope.
    source = rep_in_scope(
        source,
        'withWriteRetry("delete-progress") {',
        "var questionBatches = 0",
        OLD_CLEAR,
        NEW_CLEAR,
        "source-present global cursor cleanup",
    )
    if HELPER.strip() not in source:
        if source.count(HELPER_MARKER) != 1:
            raise SystemExit(f"global cursor cleanup helper: expected one insertion marker, found {source.count(HELPER_MARKER)}")
        source = source.replace(HELPER_MARKER, HELPER + HELPER_MARKER, 1)
    if helper_call_count(source) != 2:
        raise SystemExit(
            "global cursor cleanup: expected exactly one missing-source and one source-present call; "
            f"found={helper_call_count(source)}"
        )
    manager.write_text(source, encoding="utf-8")

    tests = test.read_text(encoding="utf-8")
    if TEST_METHOD.strip() not in tests:
        if tests.count(TEST_MARKER) != 1:
            raise SystemExit(
                "missing-source retry regression test: expected one insertion marker, "
                f"found {tests.count(TEST_MARKER)}"
            )
        tests = tests.replace(TEST_MARKER, TEST_METHOD + TEST_MARKER, 1)
    test.write_text(tests, encoding="utf-8")
    print("PASS: missing-source deletion retries clean only explicitly owned global cursors")

if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: qbank-delete-cursor-rootfix-overlay.py <extracted-project-root>")
    main(sys.argv[1])
