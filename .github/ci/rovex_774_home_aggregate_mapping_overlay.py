#!/usr/bin/env python3
"""Phase 774: correct independent Home dashboard aggregate column mapping."""
from pathlib import Path
import sys

def once(path: Path, old: str, new: str, label: str) -> None:
    source = path.read_text(encoding="utf-8")
    if new in source:
        return
    count = source.count(old)
    if count != 1:
        raise SystemExit(f"FATAL Phase 774 {label}: expected one anchor, found {count}")
    path.write_text(source.replace(old, new, 1), encoding="utf-8")

def patch(root: Path) -> None:
    base = root.resolve() / "app/src/main/java/com/localqbank/library"
    store = base / "QBankStudyStateStore.kt"
    old_sql = """            "SELECT COALESCE(SUM(CASE WHEN p.last_attempted>=? AND p.status IS NOT NULL AND p.status<>'' THEN 1 ELSE 0 END),0), COALESCE(SUM(CASE WHEN p.last_attempted>=? AND p.status='correct' THEN 1 ELSE 0 END),0), COALESCE(SUM(CASE WHEN p.last_attempted>=? AND p.status='wrong' THEN 1 ELSE 0 END),0), COALESCE(SUM(CASE WHEN p.last_attempted>=? AND p.status IS NOT NULL AND p.status<>'' THEN 1 ELSE 0 END),0), COALESCE(SUM(CASE WHEN p.bookmark IS NOT NULL AND p.bookmark<>'' THEN 1 ELSE 0 END),0) FROM progress_v2 p JOIN test t ON t.id=p.test_id JOIN source s ON s.id=t.source_id AND s.deleting=0",
            arrayOf(todayStart.toString(), todayStart.toString(), todayStart.toString(), weekStart.toString())
        ).use { c -> c.moveToFirst(); intArrayOf(c.getInt(0), c.getInt(0), c.getInt(1), c.getInt(2), c.getInt(3)) }
"""
    new_sql = """            "SELECT COALESCE(SUM(CASE WHEN p.last_attempted>=? AND p.status IS NOT NULL AND p.status<>'' THEN 1 ELSE 0 END),0), COALESCE(SUM(CASE WHEN p.status IS NOT NULL AND p.status<>'' THEN 1 ELSE 0 END),0), COALESCE(SUM(CASE WHEN p.last_attempted>=? AND p.status='correct' THEN 1 ELSE 0 END),0), COALESCE(SUM(CASE WHEN p.last_attempted>=? AND p.status='wrong' THEN 1 ELSE 0 END),0), COALESCE(SUM(CASE WHEN p.last_attempted>=? AND p.status IS NOT NULL AND p.status<>'' THEN 1 ELSE 0 END),0), COALESCE(SUM(CASE WHEN p.bookmark IS NOT NULL AND p.bookmark<>'' THEN 1 ELSE 0 END),0) FROM progress_v2 p JOIN test t ON t.id=p.test_id JOIN source s ON s.id=t.source_id AND s.deleting=0",
            arrayOf(todayStart.toString(), todayStart.toString(), todayStart.toString(), weekStart.toString())
        ).use { c -> c.moveToFirst(); IntArray(6) { c.getInt(it) } }
"""
    once(store, old_sql, new_sql, "Home aggregate SQL mapping")
    once(store,
         "return QBankDb.HomeStudyStats(todayRows, aggregate[0], aggregate[0], aggregate[1], aggregate[2], aggregate[3], aggregate[4], dayRows)",
         "return QBankDb.HomeStudyStats(todayRows, aggregate[0], aggregate[1], aggregate[2], aggregate[3], aggregate[4], aggregate[5], dayRows)",
         "Home aggregate result field mapping")

    test = root.resolve() / "app/src/androidTest/java/com/localqbank/library/QBankDbSearchRegressionTest.kt"
    old_test = """    fun homeStatsUseSparseProgressAndIgnoreDeletedSources() {
        db.execSQL("INSERT INTO progress_v2(stable_key,test_id,status,bookmark,last_attempted) VALUES('reg-test:0:q1','reg-test','correct','important',1000000000)")
        val stats = qbankDb.homeStudyStats(0L, 0L, 0L)
        assertEquals(1, stats.today)
        assertEquals(1, stats.correct)
        assertEquals(1, stats.bookmarks)

        db.execSQL("UPDATE source SET deleting=1 WHERE id=1")
        val hidden = qbankDb.homeStudyStats(0L, 0L, 0L)
        assertEquals(0, hidden.today)
        assertEquals(0, hidden.bookmarks)
    }"""
    new_test = """    fun homeStatsMapTodayWeekAndBookmarksIndependentlyAndIgnoreDeletedSources() {
        db.execSQL("INSERT INTO progress_v2(stable_key,test_id,status,bookmark,last_attempted) VALUES('reg-test:0:q1','reg-test','correct','important',1000000000)")
        db.execSQL("INSERT INTO progress_v2(stable_key,test_id,status,bookmark,last_attempted) VALUES('reg-test:0:q2','reg-test','wrong','',1500000000)")
        val stats = qbankDb.homeStudyStats(1_200_000_000L, 900_000_000L, 900_000_000L)
        assertEquals(1, stats.today)
        assertEquals(2, stats.attempted)
        assertEquals(0, stats.correct)
        assertEquals(1, stats.wrong)
        assertEquals(2, stats.week)
        assertEquals(1, stats.bookmarks)

        db.execSQL("UPDATE source SET deleting=1 WHERE id=1")
        val hidden = qbankDb.homeStudyStats(1_200_000_000L, 900_000_000L, 900_000_000L)
        assertEquals(0, hidden.today)
        assertEquals(0, hidden.attempted)
        assertEquals(0, hidden.week)
        assertEquals(0, hidden.bookmarks)
    }"""
    once(test, old_test, new_test, "Home aggregate integration regression test")
    print("PASS Phase 774: independent today/attempted/correct/wrong/week/bookmark aggregates and tombstone filtering.")

if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: phase774 <project-root>")
    patch(Path(sys.argv[1]))
