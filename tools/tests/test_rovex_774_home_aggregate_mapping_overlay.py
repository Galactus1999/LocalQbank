#!/usr/bin/env python3
"""Phase 774 fixture and idempotence test."""
from pathlib import Path
import importlib.util
import tempfile

SCRIPT = Path(__file__).resolve().parents[2] / ".github/ci/rovex_774_home_aggregate_mapping_overlay.py"
spec = importlib.util.spec_from_file_location("phase774", SCRIPT)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

def put(root, rel, content):
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")

def main():
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        put(root, "app/src/main/java/com/localqbank/library/QBankStudyStateStore.kt", """            "SELECT COALESCE(SUM(CASE WHEN p.last_attempted>=? AND p.status IS NOT NULL AND p.status<>'' THEN 1 ELSE 0 END),0), COALESCE(SUM(CASE WHEN p.last_attempted>=? AND p.status='correct' THEN 1 ELSE 0 END),0), COALESCE(SUM(CASE WHEN p.last_attempted>=? AND p.status='wrong' THEN 1 ELSE 0 END),0), COALESCE(SUM(CASE WHEN p.last_attempted>=? AND p.status IS NOT NULL AND p.status<>'' THEN 1 ELSE 0 END),0), COALESCE(SUM(CASE WHEN p.bookmark IS NOT NULL AND p.bookmark<>'' THEN 1 ELSE 0 END),0) FROM progress_v2 p JOIN test t ON t.id=p.test_id JOIN source s ON s.id=t.source_id AND s.deleting=0",
            arrayOf(todayStart.toString(), todayStart.toString(), todayStart.toString(), weekStart.toString())
        ).use { c -> c.moveToFirst(); intArrayOf(c.getInt(0), c.getInt(0), c.getInt(1), c.getInt(2), c.getInt(3)) }
return QBankDb.HomeStudyStats(todayRows, aggregate[0], aggregate[0], aggregate[1], aggregate[2], aggregate[3], aggregate[4], dayRows)""")
        put(root, "app/src/androidTest/java/com/localqbank/library/QBankDbSearchRegressionTest.kt", """    fun homeStatsUseSparseProgressAndIgnoreDeletedSources() {
        db.execSQL("INSERT INTO progress_v2(stable_key,test_id,status,bookmark,last_attempted) VALUES('reg-test:0:q1','reg-test','correct','important',1000000000)")
        val stats = qbankDb.homeStudyStats(0L, 0L, 0L)
        assertEquals(1, stats.today)
        assertEquals(1, stats.correct)
        assertEquals(1, stats.bookmarks)

        db.execSQL("UPDATE source SET deleting=1 WHERE id=1")
        val hidden = qbankDb.homeStudyStats(0L, 0L, 0L)
        assertEquals(0, hidden.today)
        assertEquals(0, hidden.bookmarks)
    }""")
        module.patch(root)
        first = {str(p.relative_to(root)):p.read_bytes() for p in root.rglob("*") if p.is_file()}
        module.patch(root)
        second = {str(p.relative_to(root)):p.read_bytes() for p in root.rglob("*") if p.is_file()}
        assert first == second, "Phase 774 must be idempotent"
        store = (root/"app/src/main/java/com/localqbank/library/QBankStudyStateStore.kt").read_text()
        assert "IntArray(6)" in store and "aggregate[5]" in store
        test = (root/"app/src/androidTest/java/com/localqbank/library/QBankDbSearchRegressionTest.kt").read_text()
        assert "stats.attempted" in test and "stats.bookmarks" in test
    print("PASS Phase 774 fixture and idempotence")

if __name__ == "__main__":
    main()
