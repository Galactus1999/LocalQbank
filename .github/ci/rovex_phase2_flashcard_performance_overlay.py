#!/usr/bin/env python3
"""Phase 2: optimize the existing flashcard dashboard snapshot and benchmark its SQL."""
from pathlib import Path
import sys
BASE=Path("app/src/main/java/com/localqbank/library")
TEST=Path("app/src/test/java/com/localqbank/library")
AT=Path("app/src/androidTest/java/com/localqbank/library")

def region(root, rel, start, end, replacement, label):
    p=root/rel
    s=p.read_text(encoding="utf-8")
    if replacement.strip() in s:
        return
    if s.count(start)!=1 or s.count(end)!=1:
        raise SystemExit(f"FATAL Phase2 {label}: ambiguous/missing region")
    a=s.index(start); b=s.index(end,a+len(start))
    if b<=a: raise SystemExit(f"FATAL Phase2 {label}: invalid bounds")
    p.write_text(s[:a]+replacement+s[b:],encoding="utf-8")

def patch(root):
    root=root.resolve()
    gradle=(root/"app/build.gradle.kts").read_text(encoding="utf-8")
    if 'applicationId = "com.localqbank.library"' not in gradle:
        raise SystemExit("FATAL Phase2 unexpected applicationId")

    sql_path=root/BASE/"FlashcardDashboardSql.kt"
    sql='''package com.localqbank.library

/** Shared SQL used by production dashboard aggregation and its Android SQLite benchmark. */
internal object FlashcardDashboardSql {
    const val DECK_AGGREGATES = """
        SELECT deck_id,
          SUM(CASE WHEN due<=? THEN 1 ELSE 0 END),
          SUM(CASE WHEN due<=? AND suspended=0 THEN 1 ELSE 0 END),
          SUM(CASE WHEN due<=? AND (interval<=0 OR (lapses>0 AND interval<=1)) THEN 1 ELSE 0 END),
          SUM(CASE WHEN due<=? AND NOT (interval<=0 OR (lapses>0 AND interval<=1)) AND ease<2.2 THEN 1 ELSE 0 END),
          SUM(CASE WHEN due<=? AND NOT (interval<=0 OR (lapses>0 AND interval<=1)) AND ease>=2.2 AND ease<2.7 THEN 1 ELSE 0 END),
          SUM(CASE WHEN due<=? AND NOT (interval<=0 OR (lapses>0 AND interval<=1)) AND ease>=2.7 THEN 1 ELSE 0 END),
          SUM(CASE WHEN bookmarked=1 THEN 1 ELSE 0 END),
          SUM(CASE WHEN suspended=0 THEN 1 ELSE 0 END),
          SUM(CASE WHEN last_rating=2 AND suspended=0 THEN 1 ELSE 0 END),
          SUM(CASE WHEN last_rating=1 AND suspended=0 THEN 1 ELSE 0 END),
          SUM(CASE WHEN reps=0 AND suspended=0 THEN 1 ELSE 0 END),
          SUM(CASE WHEN marked=1 AND suspended=0 THEN 1 ELSE 0 END),
          SUM(CASE WHEN bookmarked=1 AND suspended=0 THEN 1 ELSE 0 END)
        FROM card GROUP BY deck_id
    """
    const val DAILY_LIMITS = """
        SELECT (SELECT COUNT(*) FROM review_log),
          COUNT(*),
          SUM(CASE WHEN old_interval>0 THEN 1 ELSE 0 END),
          SUM(CASE WHEN old_interval=0 THEN 1 ELSE 0 END)
        FROM review_log WHERE reviewed_at>=? AND reviewed_at<?
    """
}
'''
    if sql_path.exists():
        if sql_path.read_text(encoding="utf-8")!=sql:
            raise SystemExit("FATAL Phase2 shared SQL file differs from expected content")
    else:
        sql_path.parent.mkdir(parents=True,exist_ok=True)
        sql_path.write_text(sql,encoding="utf-8")

    snapshot='''    /** Dashboard read: one grouped card scan and one indexed daily review-history aggregate. */
    fun dashboardSnapshot(): DashboardSnapshot {
        val now=System.currentTimeMillis()
        val start=java.util.Calendar.getInstance().apply {
            set(java.util.Calendar.HOUR_OF_DAY,0);set(java.util.Calendar.MINUTE,0)
            set(java.util.Calendar.SECOND,0);set(java.util.Calendar.MILLISECOND,0)
        }.timeInMillis
        val nextDayStart=java.util.Calendar.getInstance().apply {
            timeInMillis=start
            add(java.util.Calendar.DAY_OF_YEAR,1)
        }.timeInMillis
        val today=java.text.SimpleDateFormat("yyyy-MM-dd",java.util.Locale.US).format(java.util.Date())
        val settings=settingsSnapshot()
        fun settingInt(key:String,default:Int)=settings[key]?.toIntOrNull()?:default
        val decks=decks()
        val dueByDeck=LinkedHashMap<Long,DueStats>()
        val totals=LongArray(13)
        db.rawQuery(FlashcardDashboardSql.DECK_AGGREGATES,Array(6){now.toString()}).use{c->
            while(c.moveToNext()){
                val deckId=c.getLong(0)
                val v=LongArray(13){c.getLong(it+1)}
                dueByDeck[deckId]=DueStats(v[0].toInt(),v[2].toInt(),v[3].toInt(),v[4].toInt(),v[5].toInt())
                for(i in totals.indices)totals[i]+=v[i]
            }
        }
        var totalReviews=0;var reviewedToday=0;var dailyReviewCount=0;var dailyNewCount=0
        db.rawQuery(FlashcardDashboardSql.DAILY_LIMITS,arrayOf(start.toString(),nextDayStart.toString())).use{c->
            if(c.moveToFirst()){
                totalReviews=c.getInt(0);reviewedToday=c.getInt(1)
                dailyReviewCount=c.getInt(2);dailyNewCount=c.getInt(3)
            }
        }
        val overridesActive=settings["today_override_date"]==today
        fun effectiveLimit(normalKey:String,todayKey:String,default:Int):Int{
            val normal=settingInt(normalKey,default).coerceAtLeast(0)
            if(!overridesActive)return normal
            val override=settingInt(todayKey,0)
            return if(override>0)override else normal
        }
        val totalLeft=(effectiveLimit("max_cards_per_day","today_total_limit",300)-reviewedToday).coerceAtLeast(0)
        val reviewLeft=minOf((effectiveLimit("max_reviews_per_day","today_review_limit",200)-dailyReviewCount).coerceAtLeast(0),totalLeft)
        val newLeft=minOf((effectiveLimit("new_per_day","today_new_limit",30)-dailyNewCount).coerceAtLeast(0),totalLeft)
        val activeDue=totals[1].toInt()
        val modes=linkedMapOf(
            "due" to minOf(activeDue,reviewLeft),"all" to totals[7].toInt(),
            "hard" to totals[8].toInt(),"again" to totals[9].toInt(),
            "unseen" to minOf(totals[10].toInt(),newLeft),"marked" to totals[11].toInt(),
            "bookmarked" to totals[12].toInt()
        )
        return DashboardSnapshot(
            decks,DueStats(totals[0].toInt(),totals[2].toInt(),totals[3].toInt(),totals[4].toInt(),totals[5].toInt()),
            activeDue,totals[6].toInt(),reviewedToday,totalReviews,totals[7].toInt(),
            settingInt("new_per_day",30),settingInt("max_reviews_per_day",200),settings,modes,dueByDeck
        )
    }

'''
    region(root,BASE/"FlashcardDb.kt","    fun dashboardSnapshot(): DashboardSnapshot {",
           "\n    fun decks():List<Deck>",snapshot,"single-pass dashboard snapshot")

    test='''package com.localqbank.library
import java.io.File
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
class FlashcardPhase2PerformanceContractTest {
 private fun source(path:String):String { val root=File(System.getProperty("user.dir"));return listOf(File(root,"src/main/$path"),File(root,"app/src/main/$path")).firstOrNull{it.isFile}?.readText()?:error("Missing $path") }
 @Test fun viewModelConsumesOnlyTheDashboardSnapshot(){val vm=source("java/com/localqbank/library/FlashcardViewModel.kt");val b=vm.substringAfter("private suspend fun readState(): FlashcardUiState {").substringBefore("\\n    }");assertTrue(b.contains("repository.dashboardSnapshot()"));assertFalse(b.contains("repository.modeCount("));assertFalse(b.contains("repository.dueStats("))}
 @Test fun dashboardUsesSingleGroupedCardScanAndIndexedDailyWindow(){val db=source("java/com/localqbank/library/FlashcardDb.kt");val sql=source("java/com/localqbank/library/FlashcardDashboardSql.kt");val body=db.substringAfter("fun dashboardSnapshot(): DashboardSnapshot {").substringBefore("fun decks():List<Deck>");assertTrue(body.contains("FlashcardDashboardSql.DECK_AGGREGATES"));assertTrue(body.contains("FlashcardDashboardSql.DAILY_LIMITS"));assertFalse(body.contains("cardCounts"));assertTrue(sql.contains("FROM card GROUP BY deck_id"));assertTrue(sql.contains("WHERE reviewed_at>=? AND reviewed_at<?"));assertTrue(sql.contains("(SELECT COUNT(*) FROM review_log)"))}
 @Test fun sessionIdNavigationRemains(){val db=source("java/com/localqbank/library/FlashcardDb.kt");val a=source("java/com/localqbank/library/FlashcardStudyActivity.kt");assertTrue(db.contains("fun modeCardIds("));assertTrue(db.contains("fun cardById("));assertTrue(a.contains("sessionCardIds:LongArray?"));assertTrue(a.contains("loadSessionSnapshot("));assertFalse(db.contains("modeCardAt("));assertFalse(a.contains("modeCardAt("))}
}
'''
    tp=root/TEST/"FlashcardPhase2PerformanceContractTest.kt"
    tp.parent.mkdir(parents=True,exist_ok=True)
    tp.write_text(test,encoding="utf-8")

    # Phase 2 moves the aggregate SQL out of FlashcardDb.kt into the dedicated
    # FlashcardDashboardSql owner. Rewrite Phase 7's generated source contract so
    # it validates the new ownership boundary instead of searching the old file.
    legacy_test = r'''package com.localqbank.library
import java.io.File
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
class FlashcardDashboardSnapshotRegressionTest {
    private fun source(path: String): String {
        val root = File(System.getProperty("user.dir"))
        val candidates = listOf(File(root, "src/main/$path"), File(root, "app/src/main/$path"))
        return candidates.firstOrNull { it.isFile }?.readText() ?: error("Missing $path")
    }
    @Test fun viewModelUsesOneRepositorySnapshotInsteadOfPerDeckQueries() {
        val vm = source("java/com/localqbank/library/FlashcardViewModel.kt")
        assertTrue(vm.contains("repository.dashboardSnapshot()"))
        assertFalse(vm.contains("repository.modeCount("))
        assertFalse(vm.contains("repository.dueStats("))
    }
    @Test fun repositoryAndDatabaseExposeGroupedDashboardSnapshot() {
        val repo = source("java/com/localqbank/library/FlashcardReviewRepository.kt")
        val db = source("java/com/localqbank/library/FlashcardDb.kt")
        val sql = source("java/com/localqbank/library/FlashcardDashboardSql.kt")
        assertTrue(repo.contains("override fun dashboardSnapshot() = db.dashboardSnapshot()"))
        assertTrue(db.contains("FlashcardDashboardSql.DECK_AGGREGATES"))
        assertTrue(db.contains("FlashcardDashboardSql.DAILY_LIMITS"))
        assertTrue(sql.contains("FROM card GROUP BY deck_id"))
        assertTrue(sql.contains("SUM(CASE WHEN last_rating=2 AND suspended=0"))
        assertTrue(sql.contains("WHERE reviewed_at>=?"))
        assertTrue(sql.contains("SUM(CASE WHEN old_interval>0 THEN 1 ELSE 0 END)"))
        assertTrue(sql.contains("SUM(CASE WHEN old_interval=0 THEN 1 ELSE 0 END)"))
    }
}
'''
    legacy_path = root/TEST/"FlashcardDashboardSnapshotRegressionTest.kt"
    if not legacy_path.is_file():
        raise SystemExit("FATAL Phase2 expected Phase7 snapshot regression contract is missing")
    previous = legacy_path.read_text(encoding="utf-8")
    if "class FlashcardDashboardSnapshotRegressionTest" not in previous:
        raise SystemExit("FATAL Phase2 unexpected Phase7 snapshot regression test")
    if previous != legacy_test:
        legacy_path.write_text(legacy_test, encoding="utf-8")

    bench='''package com.localqbank.library
import android.database.sqlite.SQLiteDatabase
import android.os.SystemClock
import android.util.Log
import androidx.test.ext.junit.runners.AndroidJUnit4
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
@RunWith(AndroidJUnit4::class)
class FlashcardDashboardScaleBenchmarkTest {
 private fun plan(db:SQLiteDatabase,sql:String,args:Array<String>)=db.rawQuery("EXPLAIN QUERY PLAN $sql",args).use{c->buildString{while(c.moveToNext())append(c.getString(3)).append(" | ")}}
 private fun runQuery(db:SQLiteDatabase,sql:String,args:Array<String>):Long{val t=SystemClock.elapsedRealtimeNanos();db.rawQuery(sql,args).use{c->while(c.moveToNext()){for(i in 0 until c.columnCount)c.getLong(i)}};return (SystemClock.elapsedRealtimeNanos()-t)/1_000L}
 private fun checksum(db:SQLiteDatabase,sql:String,args:Array<String>):Long{var h=1125899906842597L;db.rawQuery(sql,args).use{c->while(c.moveToNext()){for(i in 0 until c.columnCount){h=31*h+(if(c.isNull(i))Long.MIN_VALUE else c.getLong(i))}}};return h}
 private fun median(v:List<Long>)=v.sorted()[v.size/2]
 @Test fun benchmarkDashboardAggregatesAt1k10k100k(){
  val db=SQLiteDatabase.create(null)
  try{
   db.execSQL("CREATE TABLE card(id INTEGER PRIMARY KEY,deck_id INTEGER,position INTEGER,due INTEGER,interval INTEGER,lapses INTEGER,ease REAL,bookmarked INTEGER,suspended INTEGER,last_rating INTEGER,reps INTEGER,marked INTEGER)")
   db.execSQL("CREATE TABLE review_log(id INTEGER PRIMARY KEY,card_id INTEGER,reviewed_at INTEGER,old_interval INTEGER)")
   val now=System.currentTimeMillis()
   // Compute the local-day boundary before inserting the future-dated fixture below.
   // Calendar arithmetic preserves 23/25-hour DST days; a fixed millisecond day does not.
   val dayStart=java.util.Calendar.getInstance().apply {
    set(java.util.Calendar.HOUR_OF_DAY,0);set(java.util.Calendar.MINUTE,0)
    set(java.util.Calendar.SECOND,0);set(java.util.Calendar.MILLISECOND,0)
   }.timeInMillis
   val nextDayStart=java.util.Calendar.getInstance().apply {
    timeInMillis=dayStart;add(java.util.Calendar.DAY_OF_YEAR,1)
   }.timeInMillis
   val ci=db.compileStatement("INSERT INTO card VALUES(?,?,?,?,?,?,?,?,?,?,?,?)")
   val ri=db.compileStatement("INSERT INTO review_log VALUES(?,?,?,?)")
   for(size in listOf(1000,10000,100000)){
    // Start each size with the unindexed schema. Capture the actual baseline plan and
    // timings before considering candidate indexes; never infer index value from a
    // post-index-only plan.
    db.execSQL("DROP INDEX IF EXISTS idx_flash_deck")
    db.execSQL("DROP INDEX IF EXISTS idx_flash_reviewed_at")
    db.beginTransaction()
    try{
     db.delete("card",null,null);db.delete("review_log",null,null)
     for(i in 1..size){
      ci.clearBindings();ci.bindLong(1,i.toLong());ci.bindLong(2,(i%10+1).toLong());ci.bindLong(3,i.toLong())
      ci.bindLong(4,now+(i%2)*86400000L);ci.bindLong(5,(i%20).toLong());ci.bindLong(6,(i%12).toLong())
      ci.bindDouble(7,1.3+(i%22)/10.0);ci.bindLong(8,if(i%7==0)1L else 0L);ci.bindLong(9,if(i%17==0)1L else 0L)
      ci.bindLong(10,(i%5).toLong());ci.bindLong(11,(i%10).toLong());ci.bindLong(12,if(i%11==0)1L else 0L);ci.executeInsert()
      ri.clearBindings();ri.bindLong(1,i.toLong());ri.bindLong(2,i.toLong());ri.bindLong(3,now-(i%4)*86400000L);ri.bindLong(4,(i%2).toLong());ri.executeInsert()
     }
     // A future-dated review must never consume today's quota, even after clock or sync anomalies.
     ri.clearBindings();ri.bindLong(1,(size+1).toLong());ri.bindLong(2,1L);ri.bindLong(3,nextDayStart+12345L);ri.bindLong(4,1L);ri.executeInsert()
     db.setTransactionSuccessful()
    }finally{db.endTransaction()}
    val da=Array(6){now.toString()}
    val ra=arrayOf(dayStart.toString(),nextDayStart.toString())
    val baselineDeckPlan=plan(db,FlashcardDashboardSql.DECK_AGGREGATES,da)
    val baselineDailyPlan=plan(db,FlashcardDashboardSql.DAILY_LIMITS,ra)
    val baselineDeckChecksum=checksum(db,FlashcardDashboardSql.DECK_AGGREGATES,da)
    val baselineDailyChecksum=checksum(db,FlashcardDashboardSql.DAILY_LIMITS,ra)
    db.rawQuery(FlashcardDashboardSql.DAILY_LIMITS,ra).use{c->
     assertTrue(c.moveToFirst())
     assertEquals((size/4).toLong(),c.getLong(1)) // excludes the future-dated fixture
    }
    val baselineDeckMs=median((0..5).map{runQuery(db,FlashcardDashboardSql.DECK_AGGREGATES,da)}.drop(1))
    val baselineDailyMs=median((0..5).map{runQuery(db,FlashcardDashboardSql.DAILY_LIMITS,ra)}.drop(1))
    assertTrue(baselineDeckPlan.isNotBlank());assertTrue(baselineDailyPlan.isNotBlank())
    // Candidate indexes are test-only and are created only after baseline evidence.
    // These are the only candidates justified by the SQL shape: GROUP BY deck_id and
    // the reviewed_at range. CASE aggregates do not justify separate due/bookmark indexes.
    db.execSQL("CREATE INDEX idx_flash_deck ON card(deck_id)")
    db.execSQL("CREATE INDEX idx_flash_reviewed_at ON review_log(reviewed_at)")
    val candidateDeckPlan=plan(db,FlashcardDashboardSql.DECK_AGGREGATES,da)
    val candidateDailyPlan=plan(db,FlashcardDashboardSql.DAILY_LIMITS,ra)
    assertTrue(candidateDeckPlan.isNotBlank());assertTrue(candidateDailyPlan.isNotBlank())
    assertEquals(baselineDeckChecksum,checksum(db,FlashcardDashboardSql.DECK_AGGREGATES,da))
    assertEquals(baselineDailyChecksum,checksum(db,FlashcardDashboardSql.DAILY_LIMITS,ra))
    val candidateDeckMs=median((0..5).map{runQuery(db,FlashcardDashboardSql.DECK_AGGREGATES,da)}.drop(1))
    val candidateDailyMs=median((0..5).map{runQuery(db,FlashcardDashboardSql.DAILY_LIMITS,ra)}.drop(1))
    Log.i("RovexFlashcardBench","cards="+size+
      " baselineDeckMedianUs="+baselineDeckMs+" candidateDeckMedianUs="+candidateDeckMs+
      " baselineDailyMedianUs="+baselineDailyMs+" candidateDailyMedianUs="+candidateDailyMs+
      " baselineDeckPlan="+baselineDeckPlan+" candidateDeckPlan="+candidateDeckPlan+
      " baselineDailyPlan="+baselineDailyPlan+" candidateDailyPlan="+candidateDailyPlan)
   }
   ci.close();ri.close()
  }finally{db.close()}
 }
}
'''
    if bench.index("val nextDayStart=") > bench.index("ri.bindLong(3,nextDayStart+12345L)"):
        raise SystemExit("FATAL Phase2 benchmark boundary must be initialized before future fixture insertion")
    bp=root/AT/"FlashcardDashboardScaleBenchmarkTest.kt"
    bp.parent.mkdir(parents=True,exist_ok=True)
    bp.write_text(bench,encoding="utf-8")

    db=(root/BASE/"FlashcardDb.kt").read_text()
    vm=(root/BASE/"FlashcardViewModel.kt").read_text()
    act=(root/BASE/"FlashcardStudyActivity.kt").read_text()
    if "FlashcardDashboardSql.DAILY_LIMITS" not in db or "FlashcardDashboardSql.DECK_AGGREGATES" not in db: raise SystemExit("FATAL Phase2 SQL wiring")
    if "repository.dashboardSnapshot()" not in vm: raise SystemExit("FATAL Phase2 ViewModel wiring")
    if "sessionCardIds:LongArray?" not in act or "loadSessionSnapshot(" not in act: raise SystemExit("FATAL Phase2 session identity")
    if "modeCardAt(" in db or "modeCardAt(" in act: raise SystemExit("FATAL Phase2 OFFSET navigation regression")
    print("PASS: Phase 2 flashcard performance overlay")

if __name__=="__main__":
 if len(sys.argv)!=2: raise SystemExit("usage: overlay.py PROJECT_DIR")
 patch(Path(sys.argv[1]))