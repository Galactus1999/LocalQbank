#!/usr/bin/env python3
"""Phase 2: flashcard dashboard aggregation, query-plan and scale benchmark contracts."""
from pathlib import Path
import sys
BASE=Path("app/src/main/java/com/localqbank/library")
TEST=Path("app/src/test/java/com/localqbank/library")
AT=Path("app/src/androidTest/java/com/localqbank/library")

def once(root, rel, old, new, label):
    p=root/rel; s=p.read_text(encoding="utf-8")
    if new in s: return
    n=s.count(old)
    if n!=1: raise SystemExit(f"FATAL Phase2 {label}: expected one anchor, found {n}")
    p.write_text(s.replace(old,new,1),encoding="utf-8")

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
          SUM(CASE WHEN due<=? AND suspended=0 THEN 1 ELSE 0 END),
          SUM(CASE WHEN due<=? AND suspended=0 AND (interval<=0 OR (lapses>0 AND interval<=1)) THEN 1 ELSE 0 END),
          SUM(CASE WHEN due<=? AND suspended=0 AND NOT (interval<=0 OR (lapses>0 AND interval<=1)) AND ease<2.2 THEN 1 ELSE 0 END),
          SUM(CASE WHEN due<=? AND suspended=0 AND NOT (interval<=0 OR (lapses>0 AND interval<=1)) AND ease>=2.2 AND ease<2.7 THEN 1 ELSE 0 END),
          SUM(CASE WHEN due<=? AND suspended=0 AND NOT (interval<=0 OR (lapses>0 AND interval<=1)) AND ease>=2.7 THEN 1 ELSE 0 END),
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
        SELECT COUNT(*),
          SUM(CASE WHEN reviewed_at>=? THEN 1 ELSE 0 END),
          SUM(CASE WHEN reviewed_at>=? AND old_interval>0 THEN 1 ELSE 0 END),
          SUM(CASE WHEN reviewed_at>=? AND old_interval=0 THEN 1 ELSE 0 END)
        FROM review_log
    """
}
'''
    if sql_path.exists():
        if sql_path.read_text(encoding="utf-8")!=sql:
            raise SystemExit("FATAL Phase2 SQL contract file already exists with different content")
    else:
        sql_path.parent.mkdir(parents=True,exist_ok=True)
        sql_path.write_text(sql,encoding="utf-8")

    once(root,BASE/"FlashcardDb.kt",
         "    data class DueStats(val due:Int,val learning:Int,val hard:Int,val good:Int,val easy:Int)\n",
         "    data class DueStats(val due:Int,val learning:Int,val hard:Int,val good:Int,val easy:Int)\n"
         "    data class DashboardSnapshot(\n"
         "        val decks: List<Deck>, val dueStats: DueStats, val reviewCount: Int,\n"
         "        val bookmarkCount: Int, val reviewedToday: Int, val totalReviews: Int,\n"
         "        val allCardCount: Int, val dailyNewLimit: Int, val dailyReviewLimit: Int,\n"
         "        val settings: Map<String, String>, val modeCounts: Map<String, Int>,\n"
         "        val deckDueStats: Map<Long, DueStats>\n"
         "    )\n","dashboard snapshot model")

    old_decks='    fun decks():List<Deck> = db.rawQuery("SELECT id,name,card_count,source_file FROM deck ORDER BY name COLLATE NOCASE",null).use{c->buildList{while(c.moveToNext()){val name=c.getString(1);val parts=name.split("::");add(Deck(c.getLong(0),name,c.getInt(2),c.getString(3),parts.size-1,parts.dropLast(1).joinToString("::").ifBlank{null}))}}}\n'
    snapshot='''    /** Dashboard read: one grouped card scan and one daily review-history aggregate. */
    fun dashboardSnapshot(): DashboardSnapshot {
        val now=System.currentTimeMillis()
        val start=java.util.Calendar.getInstance().apply {
            set(java.util.Calendar.HOUR_OF_DAY,0);set(java.util.Calendar.MINUTE,0)
            set(java.util.Calendar.SECOND,0);set(java.util.Calendar.MILLISECOND,0)
        }.timeInMillis
        val today=java.text.SimpleDateFormat("yyyy-MM-dd",java.util.Locale.US).format(java.util.Date())
        val settings=settingsSnapshot()
        fun settingInt(key:String,default:Int)=settings[key]?.toIntOrNull()?:default
        val decks=decks()
        val dueByDeck=LinkedHashMap<Long,DueStats>()
        val totals=LongArray(12)
        db.rawQuery(FlashcardDashboardSql.DECK_AGGREGATES,Array(5){now.toString()}).use{c->
            while(c.moveToNext()){
                val deckId=c.getLong(0)
                val v=LongArray(12){c.getLong(it+1)}
                dueByDeck[deckId]=DueStats(v[0].toInt(),v[1].toInt(),v[2].toInt(),v[3].toInt(),v[4].toInt())
                for(i in totals.indices)totals[i]+=v[i]
            }
        }
        var totalReviews=0;var reviewedToday=0;var dailyReviewCount=0;var dailyNewCount=0
        db.rawQuery(FlashcardDashboardSql.DAILY_LIMITS,arrayOf(start.toString(),start.toString(),start.toString())).use{c->
            if(c.moveToFirst()){totalReviews=c.getInt(0);reviewedToday=c.getInt(1);dailyReviewCount=c.getInt(2);dailyNewCount=c.getInt(3)}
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
        val due=totals[0].toInt()
        val modes=linkedMapOf(
            "due" to minOf(due,reviewLeft),"all" to totals[6].toInt(),
            "hard" to totals[7].toInt(),"again" to totals[8].toInt(),
            "unseen" to minOf(totals[9].toInt(),newLeft),"marked" to totals[10].toInt(),
            "bookmarked" to totals[11].toInt()
        )
        return DashboardSnapshot(decks,DueStats(due,totals[1].toInt(),totals[2].toInt(),totals[3].toInt(),totals[4].toInt()),
            minOf(due,reviewLeft),totals[5].toInt(),reviewedToday,totalReviews,totals[6].toInt(),
            settingInt("new_per_day",30),settingInt("max_reviews_per_day",200),settings,modes,dueByDeck)
    }

'''
    once(root,BASE/"FlashcardDb.kt",old_decks,snapshot+old_decks,"grouped dashboard aggregate")
    once(root,BASE/"FlashcardReviewRepository.kt","    fun decks(): List<FlashcardDb.Deck>\n",
         "    fun dashboardSnapshot(): FlashcardDb.DashboardSnapshot\n    fun decks(): List<FlashcardDb.Deck>\n","repository snapshot contract")
    once(root,BASE/"FlashcardReviewRepository.kt","    override fun decks() = db.decks()\n",
         "    override fun dashboardSnapshot() = db.dashboardSnapshot()\n    override fun decks() = db.decks()\n","repository snapshot implementation")

    old_state='''    private suspend fun readState(): FlashcardUiState {
        val decks = repository.decks()
        return FlashcardUiState(
            decks = decks,
            reviewCount = repository.reviewCount(),
            bookmarkCount = repository.bookmarkCount(),
            dueStats = repository.dueStatsAll(),
            reviewedToday = repository.reviewedToday(),
            totalReviews = repository.totalReviews(),
            allCardCount = repository.modeCount("all"),
            dailyNewLimit = repository.settingInt("new_per_day", 30),
            dailyReviewLimit = repository.settingInt("max_reviews_per_day", 200),
            settings = repository.settingsSnapshot(),
            modeCounts = listOf("due", "all", "unseen", "hard", "again", "bookmarked", "marked")
                .associateWith { mode -> repository.modeCount(mode) },
            deckDueStats = decks.associate { deck -> deck.id to repository.dueStats(deck.id) },
            loading = false,
            error = null
        )
    }
'''
    new_state='''    private suspend fun readState(): FlashcardUiState {
        val snapshot = repository.dashboardSnapshot()
        return FlashcardUiState(
            decks=snapshot.decks,reviewCount=snapshot.reviewCount,bookmarkCount=snapshot.bookmarkCount,
            dueStats=snapshot.dueStats,reviewedToday=snapshot.reviewedToday,totalReviews=snapshot.totalReviews,
            allCardCount=snapshot.allCardCount,dailyNewLimit=snapshot.dailyNewLimit,
            dailyReviewLimit=snapshot.dailyReviewLimit,settings=snapshot.settings,
            modeCounts=snapshot.modeCounts,deckDueStats=snapshot.deckDueStats,loading=false,error=null
        )
    }
'''
    once(root,BASE/"FlashcardViewModel.kt",old_state,new_state,"single snapshot ViewModel")

    test='''package com.localqbank.library
import java.io.File
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
class FlashcardPhase2PerformanceContractTest {
 private fun source(path:String):String { val root=File(System.getProperty("user.dir"));return listOf(File(root,"src/main/$path"),File(root,"app/src/main/$path")).firstOrNull{it.isFile}?.readText()?:error("Missing $path") }
 @Test fun dashboardUsesOneSnapshot(){val vm=source("java/com/localqbank/library/FlashcardViewModel.kt");val b=vm.substringAfter("private suspend fun readState(): FlashcardUiState {").substringBefore("\\n    }");assertTrue(b.contains("repository.dashboardSnapshot()"));assertFalse(b.contains("repository.modeCount("));assertFalse(b.contains("repository.dueStats("))}
 @Test fun aggregatesUseSharedProductionSql(){val sql=source("java/com/localqbank/library/FlashcardDashboardSql.kt");val db=source("java/com/localqbank/library/FlashcardDb.kt");assertTrue(sql.contains("FROM review_log"));assertTrue(sql.contains("old_interval>0"));assertTrue(sql.contains("old_interval=0"));assertTrue(sql.contains("FROM card GROUP BY deck_id"));assertTrue(db.contains("FlashcardDashboardSql.DAILY_LIMITS"));assertTrue(db.contains("FlashcardDashboardSql.DECK_AGGREGATES"))}
 @Test fun sessionIdNavigationRemains(){val db=source("java/com/localqbank/library/FlashcardDb.kt");val a=source("java/com/localqbank/library/FlashcardStudyActivity.kt");assertTrue(db.contains("fun modeCardIds("));assertTrue(db.contains("fun cardById("));assertTrue(a.contains("sessionCardIds:LongArray?"));assertTrue(a.contains("loadSessionSnapshot("));assertFalse(db.contains("modeCardAt("));assertFalse(a.contains("modeCardAt("))}
}
'''
    tp=root/TEST/"FlashcardPhase2PerformanceContractTest.kt";tp.parent.mkdir(parents=True,exist_ok=True);tp.write_text(test,encoding="utf-8")

    bench='''package com.localqbank.library
import android.database.sqlite.SQLiteDatabase
import android.os.SystemClock
import android.util.Log
import androidx.test.ext.junit.runners.AndroidJUnit4
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
@RunWith(AndroidJUnit4::class)
class FlashcardDashboardScaleBenchmarkTest {
 private fun plan(db:SQLiteDatabase,sql:String,args:Array<String>)=db.rawQuery("EXPLAIN QUERY PLAN $sql",args).use{c->buildString{while(c.moveToNext())append(c.getString(3)).append(" | ")}}
 private fun runQuery(db:SQLiteDatabase,sql:String,args:Array<String>):Long{val t=SystemClock.elapsedRealtimeNanos();db.rawQuery(sql,args).use{c->while(c.moveToNext()){for(i in 0 until c.columnCount)c.getLong(i)}};return (SystemClock.elapsedRealtimeNanos()-t)/1_000_000L}
 private fun median(v:List<Long>)=v.sorted()[v.size/2]
 @Test fun benchmarkDashboardAggregatesAt1k10k100k(){
  val db=SQLiteDatabase.create(null)
  try{
   db.execSQL("CREATE TABLE card(id INTEGER PRIMARY KEY,deck_id INTEGER,due INTEGER,interval INTEGER,lapses INTEGER,ease REAL,bookmarked INTEGER,suspended INTEGER,last_rating INTEGER,reps INTEGER,marked INTEGER)")
   db.execSQL("CREATE TABLE review_log(id INTEGER PRIMARY KEY,card_id INTEGER,reviewed_at INTEGER,old_interval INTEGER)")
   db.execSQL("CREATE INDEX idx_flash_reviewed_at ON review_log(reviewed_at)")
   db.execSQL("CREATE INDEX idx_flash_review_card_history ON review_log(card_id,id DESC)")
   val now=System.currentTimeMillis()
   val ci=db.compileStatement("INSERT INTO card VALUES(?,?,?,?,?,?,?,?,?,?,?)")
   val ri=db.compileStatement("INSERT INTO review_log VALUES(?,?,?,?)")
   for(size in listOf(1000,10000,100000)){
    db.beginTransaction()
    try{
     db.delete("card",null,null);db.delete("review_log",null,null)
     for(i in 1..size){
      ci.clearBindings();ci.bindLong(1,i.toLong());ci.bindLong(2,(i%10+1).toLong());ci.bindLong(3,now+(i%2)*86400000L);ci.bindLong(4,(i%20).toLong());ci.bindLong(5,(i%12).toLong());ci.bindDouble(6,1.3+(i%22)/10.0)
      ci.bindLong(7,if(i%7==0)1L else 0L);ci.bindLong(8,if(i%17==0)1L else 0L);ci.bindLong(9,(i%5).toLong());ci.bindLong(10,(i%10).toLong());ci.bindLong(11,if(i%11==0)1L else 0L);ci.executeInsert()
      ri.clearBindings();ri.bindLong(1,i.toLong());ri.bindLong(2,i.toLong());ri.bindLong(3,now-(i%4)*86400000L);ri.bindLong(4,(i%2).toLong());ri.executeInsert()
     }
     db.setTransactionSuccessful()
    }finally{db.endTransaction()}
    val da=Array(5){now.toString()};val ra=Array(3){(now-86400000L).toString()}
    val dp=plan(db,FlashcardDashboardSql.DECK_AGGREGATES,da);val rp=plan(db,FlashcardDashboardSql.DAILY_LIMITS,ra)
    val dt=(0..5).map{runQuery(db,FlashcardDashboardSql.DECK_AGGREGATES,da)}.drop(1)
    val rt=(0..5).map{runQuery(db,FlashcardDashboardSql.DAILY_LIMITS,ra)}.drop(1)
    Log.i("RovexFlashcardBench","cards="+size+" deckMedianMs="+median(dt)+" dailyMedianMs="+median(rt)+" deckPlan="+dp+" dailyPlan="+rp)
    assertTrue(dp.isNotBlank());assertTrue(rp.isNotBlank())
   }
   ci.close();ri.close()
  }finally{db.close()}
 }
}
'''
    bp=root/AT/"FlashcardDashboardScaleBenchmarkTest.kt";bp.parent.mkdir(parents=True,exist_ok=True);bp.write_text(bench,encoding="utf-8")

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
