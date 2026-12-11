#!/usr/bin/env python3
"""v8.3.746 stable flashcard session snapshots and additive review-history migration."""
from pathlib import Path
import sys
BASE=Path("app/src/main/java/com/localqbank/library");TEST=Path("app/src/test/java/com/localqbank/library");AT=Path("app/src/androidTest/java/com/localqbank/library")
def once(p,a,b,n):
 s=p.read_text()
 if b in s:return
 if s.count(a)!=1:raise SystemExit(f"FATAL {n}: expected one anchor, found {s.count(a)}")
 p.write_text(s.replace(a,b,1))
def region(p,a,b,c,n):
 s=p.read_text()
 if c.strip() and c.strip() in s:return
 if s.count(a)!=1 or s.count(b)!=1:raise SystemExit(f"FATAL {n}: missing/ambiguous boundary")
 x=s.index(a);y=s.index(b,x+len(a))
 if y<=x:raise SystemExit(f"FATAL {n}: invalid bounds")
 p.write_text(s[:x]+c+s[y:])
def validate(r):
 g=(r/"app/build.gradle.kts").read_text()
 if 'applicationId = "com.localqbank.library"' not in g or 'versionCode = 832' not in g or 'versionName = "8.3.746"' not in g:raise SystemExit("FATAL identity/version")
 d=(r/BASE/"FlashcardDb.kt").read_text()
 for x in ("DB_VERSION = 3","migrateFlashcardDatabase(db, oldVersion, newVersion)","idx_flash_reviewed_at","idx_flash_review_card_history","fun modeCardIds(","fun cardById(","fun review(cardId:Long,rating:Int):Boolean"):
  if x not in d:raise SystemExit("FATAL DB postcondition "+x)
 if "OFFSET" in d or "modeCardAt(" in d:raise SystemExit("FATAL OFFSET remains")
 a=(r/BASE/"FlashcardStudyActivity.kt").read_text()
 for x in ("sessionCardIds:LongArray?","loadSessionSnapshot(","saveSessionSnapshot(","worker.modeCardIds(","worker.cardById(","private fun completeSession()","shuffleRemainingCards("):
  if x not in a:raise SystemExit("FATAL reviewer postcondition "+x)
 if "modeCardAt(" in a:raise SystemExit("FATAL reviewer OFFSET remains")
 for p in (TEST/"FlashcardSessionSnapshotRegressionSourceTest.kt",AT/"FlashcardSessionSnapshotInstrumentedTest.kt"):
  if not (r/p).is_file():raise SystemExit("FATAL missing test "+str(p))
def patch(r):
 r=r.resolve();g=r/"app/build.gradle.kts";s=g.read_text()
 if 'versionCode = 832' in s and 'versionName = "8.3.746"' in s:validate(r);print("PASS overlay already applied");return
 if 'versionCode = 831' not in s or 'versionName = "8.3.745"' not in s:raise SystemExit("FATAL expected v8.3.745 / code831")
 g.write_text(s.replace("versionCode = 831","versionCode = 832",1).replace('versionName = "8.3.745"','versionName = "8.3.746"',1))
 for n in ("RovexPhase22HomeAndStudyToolsContractTest.kt","RovexQBankExplorerAndInteractiveGraphContractTest.kt"):
  p=r/TEST/n;s=p.read_text()
  if s.count("versionCode = 831")!=1 or s.count("8.3.745")!=1:raise SystemExit("FATAL stale contract "+n)
  p.write_text(s.replace("versionCode = 831","versionCode = 832",1).replace("8.3.745","8.3.746",1))
 dp=r/BASE/"FlashcardDb.kt"
 mig='''private fun createFlashcardReviewIndexes(db: SQLiteDatabase) {
 db.execSQL("CREATE INDEX IF NOT EXISTS idx_flash_reviewed_at ON review_log(reviewed_at)")
 db.execSQL("CREATE INDEX IF NOT EXISTS idx_flash_review_card_history ON review_log(card_id,id DESC)")
}
internal fun migrateFlashcardDatabase(db: SQLiteDatabase, oldVersion: Int, newVersion: Int) {
 if(oldVersion<2&&newVersion>=2)createFlashcardSchema(db)
 if(oldVersion<3&&newVersion>=3)createFlashcardReviewIndexes(db)
}
'''
 once(dp,"private object FlashcardDatabaseProvider {",mig+"private object FlashcardDatabaseProvider {","history migration")
 once(dp,"private const val DB_VERSION = 2","private const val DB_VERSION = 3","DB version")
 once(dp,"        override fun onCreate(db: SQLiteDatabase) = createFlashcardSchema(db)\n        override fun onUpgrade(db: SQLiteDatabase, oldVersion: Int, newVersion: Int) = createFlashcardSchema(db)\n",
 "        override fun onCreate(db: SQLiteDatabase) { createFlashcardSchema(db); createFlashcardReviewIndexes(db) }\n        override fun onUpgrade(db: SQLiteDatabase, oldVersion: Int, newVersion: Int) { migrateFlashcardDatabase(db, oldVersion, newVersion) }\n","migration wiring")
 region(dp,'    fun cardAt(deckId:Long,pos:Int):Card?','    /** Count is always the actual SQLite cardinality;','''    fun cardAt(deckId:Long,pos:Int):Card?=readCard("SELECT id,deck_id,front,back,tags,position,bookmarked,due,interval,ease,reps,lapses,suspended,marked,last_rating FROM card WHERE deck_id=? AND position=? AND suspended=0",arrayOf(deckId.toString(),pos.toString()))
    fun modeCardIds(mode:String,deckId:Long=0L,limit:Int=Int.MAX_VALUE):LongArray {
     if(limit<=0)return LongArray(0);val m=if(mode=="deck")"all" else mode;val allowed=modeCount(m,deckId).coerceAtMost(limit);if(allowed<=0)return LongArray(0)
     val cond=when(m){"due"->"due<=? AND suspended=0";"hard"->"last_rating=2 AND suspended=0";"again"->"last_rating=1 AND suspended=0";"unseen"->"reps=0 AND suspended=0";"marked"->"marked=1 AND suspended=0";"bookmarked"->"bookmarked=1 AND suspended=0";else->"suspended=0"}
     val base=if(m=="due")arrayOf(System.currentTimeMillis().toString())else emptyArray();val scope=if(deckId>0L)" AND deck_id=?" else ""
     val args=(if(deckId>0L)base+deckId.toString()else base)+allowed.toString();val order=if(deckId>0L)"position,id"else"due,id"
     return db.rawQuery("SELECT id FROM card WHERE $cond$scope ORDER BY $order LIMIT ?",args).use{c->var ids=LongArray(allowed.coerceAtMost(4096));var n=0;while(c.moveToNext()){if(n==ids.size)ids=ids.copyOf(minOf(allowed,maxOf(1,ids.size*2)));ids[n++]=c.getLong(0)};ids.copyOf(n)}
    }
    fun cardById(id:Long):Card?=readCard("SELECT id,deck_id,front,back,tags,position,bookmarked,due,interval,ease,reps,lapses,suspended,marked,last_rating FROM card WHERE id=? AND suspended=0",arrayOf(id.toString()))

''',"replace OFFSET card readers")
 region(dp,'    fun modeCardAt(', '    fun setMarked(', '', 'retire mode OFFSET reader')

 review='''    fun review(cardId:Long,rating:Int):Boolean {
     if(rating !in 1..4)return false
     db.beginTransaction()
     try {
      val row:LongArray=db.rawQuery("SELECT interval,ease,reps,lapses,due,last_reviewed,last_rating FROM card WHERE id=?",arrayOf(cardId.toString())).use{c->if(c.moveToFirst())LongArray(7).also{it[0]=c.getLong(0);it[1]=c.getDouble(1).toBits();it[2]=c.getLong(2);it[3]=c.getLong(3);it[4]=c.getLong(4);it[5]=c.getLong(5);it[6]=c.getLong(6)}else null}?:return false
      var interval=row[0].toInt().coerceAtLeast(0);var ease=Double.fromBits(row[1]).coerceIn(1.3,3.5);var reps=row[2].toInt().coerceAtLeast(0);var lapses=row[3].toInt().coerceAtLeast(0)
      val initial=settingInt("initial_interval_days",1).coerceIn(1,3650);val easy=settingDouble("easy_multiplier",1.30).coerceIn(1.01,5.0);val hard=settingDouble("hard_multiplier",1.20).coerceIn(1.01,5.0);val leech=settingInt("leech_threshold",8).coerceIn(1,100)
      when(rating){1->{interval=0;lapses++;reps=0;ease=(ease-0.20).coerceAtLeast(1.3)};2->{interval=if(interval<=0)initial else maxOf(1,(interval*hard).roundToInt());ease=(ease-0.15).coerceAtLeast(1.3);reps++};3->{interval=when{interval<=0->initial;interval<initial->initial;else->maxOf(2,(interval*ease).roundToInt())};reps++};4->{interval=when{interval<=0->maxOf(initial,(initial*easy).roundToInt());interval<initial->initial;else->maxOf(3,(interval*ease*easy).roundToInt())};ease=(ease+0.15).coerceAtMost(3.5);reps++}}
      val day=86400000L;val delay=when(rating){1->settingInt("learning_again_min",10).coerceIn(1,1440)*60000L;2->if(row[0]<=0)day else interval*day;3->if(row[0]<=1)initial*day else interval*day;else->if(row[0]<=1)interval*day else interval*day}
      val now=System.currentTimeMillis()
      db.execSQL("UPDATE card SET prev_due=?,prev_interval=?,prev_ease=?,prev_reps=?,prev_lapses=?,prev_last_reviewed=?,prev_rating=?,interval=?,ease=?,reps=?,lapses=?,due=?,last_reviewed=?,last_rating=?,suspended=? WHERE id=?",arrayOf<Any?>(row[4],row[0],Double.fromBits(row[1]),row[2],row[3],row[5],row[6],interval,ease,reps,lapses,now+delay,now,rating,if(lapses>=leech)1 else 0,cardId))
      db.execSQL("INSERT INTO review_log(card_id,reviewed_at,rating,old_interval,new_interval) VALUES(?,?,?,?,?)",arrayOf<Any?>(cardId,now,rating,row[0],interval));db.setTransactionSuccessful()
     }finally{db.endTransaction()}
     AppState.changed();return true
    }

'''
 region(dp,'    fun review(cardId:Long,rating:Int){','    fun undoLast(cardId:Long):Boolean {',review,"atomic review")
 ap=r/BASE/"FlashcardStudyActivity.kt"
 once(ap,"    private var count = 0\n","    private var count = 0\n    private var sessionCardIds:LongArray?=null\n    private var sessionFinished=false\n","session state")
 key='    private fun key(s:String)="'+chr(36)+'{s}_'+chr(36)+'{deckId}_'+chr(36)+'{mode}"\n'
 helpers='''    private fun snapshotFile(m:String,d:Long)=java.io.File(filesDir,"flashcard-session-$d-$m.bin")
    private fun loadSessionSnapshot(m:String,d:Long,l:Int):LongArray? {
     val f=snapshotFile(m,d);if(!f.isFile)return null
     return try{java.io.DataInputStream(java.io.BufferedInputStream(java.io.FileInputStream(f))).use{x->require(x.readInt()==0x52565853&&x.readInt()==1&&x.readLong()==d&&x.readUTF()==m&&x.readInt()==l);val n=x.readInt();require(n in 0..2000000);val ids=LongArray(n){x.readLong().also{v->require(v>0L)}};require(x.read()==-1);ids}}catch(_:Exception){f.delete();null}
    }
    private fun saveSessionSnapshot(m:String,d:Long,l:Int,ids:LongArray){
     require(ids.size<=2000000);val f=snapshotFile(m,d);val tmp=java.io.File(filesDir,f.name+".tmp")
     java.io.FileOutputStream(tmp).use{fos->java.io.DataOutputStream(java.io.BufferedOutputStream(fos)).use{x->x.writeInt(0x52565853);x.writeInt(1);x.writeLong(d);x.writeUTF(m);x.writeInt(l);x.writeInt(ids.size);ids.forEach{x.writeLong(it)};x.flush();fos.fd.sync()}}
     try{java.nio.file.Files.move(tmp.toPath(),f.toPath(),java.nio.file.StandardCopyOption.REPLACE_EXISTING,java.nio.file.StandardCopyOption.ATOMIC_MOVE)}catch(_:java.nio.file.AtomicMoveNotSupportedException){java.nio.file.Files.move(tmp.toPath(),f.toPath(),java.nio.file.StandardCopyOption.REPLACE_EXISTING)}
    }
    private fun persistSnapshot(m:String,d:Long,l:Int,ids:LongArray){try{saveSessionSnapshot(m,d,l,ids)}catch(e:Exception){android.util.Log.w("FlashcardStudyActivity","Snapshot persistence failed; keeping in-memory session",e)}}
    private fun deleteSnapshot(m:String,d:Long){runCatching{snapshotFile(m,d).delete();java.io.File(filesDir,"flashcard-session-$d-$m.bin.tmp").delete()}}
    private fun shuffleRemainingCards(start:Int){if(!shuffle)return;val ids=sessionCardIds?:return;if(start !in ids.indices)return;val target=(start until ids.size).random();if(target==start)return;val next=ids.copyOf();val v=next[start];next[start]=next[target];next[target]=v;sessionCardIds=next;val m=mode;val d=if(mode=="deck")deckId else 0L;val l=sessionLimit;cardIo.execute{persistSnapshot(m,d,l,next)}}
'''
 once(ap,key,key+helpers,"snapshot persistence")
 refresh='''    private fun refreshCardData() {
     if(destroyed||isFinishing||isDestroyed)return
     if(!cardLoadInFlight.compareAndSet(false,true))return
     val rp=position;val rm=mode;val rd=deckId;val rl=sessionLimit;val rs=shuffle;val old=sessionCardIds?.copyOf();val token=cardLoadGeneration.incrementAndGet()
     cardIo.execute{
      try{
       val worker=acquireWorkerDb()?:return@execute;val scope=if(rm=="deck")rd else 0L;val qm=if(rm=="deck")"all" else rm
       val stored=if(old==null)loadSessionSnapshot(rm,scope,rl)else null;val fresh=old==null&&stored==null
       val raw=old?:stored?:worker.modeCardIds(qm,scope,rl.takeIf{it>0}?:Int.MAX_VALUE)
       val ids=if(old==null&&rs&&raw.size>1){val a=raw.copyOf();val start=if(fresh)0 else rp.coerceIn(0,a.lastIndex);val target=(start until a.size).random();val v=a[start];a[start]=a[target];a[target]=v;a}else raw
       if(token!=cardLoadGeneration.get()||rm!=mode||rd!=deckId||rl!=sessionLimit)return@execute
       if(fresh||(old==null&&rs))persistSnapshot(rm,scope,rl,ids)
       val rest=ids.toMutableList();var pos=(if(fresh)0 else rp).coerceIn(0,rest.size);var card:FlashcardDb.Card?=null
       while(pos<rest.size&&card==null){card=worker.cardById(rest[pos]);if(card==null)rest.removeAt(pos)}
       if(rest.size!=ids.size)persistSnapshot(rm,scope,rl,rest.toLongArray())
       runOnUiThread{
        if(isFinishing||isDestroyed||destroyed)return@runOnUiThread
        if(token!=cardLoadGeneration.get()||rm!=mode||rd!=deckId||rl!=sessionLimit){refreshCardData();return@runOnUiThread}
        if(rp!=position){refreshCardData();return@runOnUiThread}
        if(fresh){studied=0;elapsedSeconds=0L;startedAt=System.currentTimeMillis();lastRatedCardId=0L;showingBack=false;sessionFinished=false}
        sessionCardIds=rest.toLongArray();count=rest.size;position=pos;currentCardCache=card
        if(fresh)savePosition()
        if(card==null&&position>=count&&studied>0){completeSession();return@runOnUiThread}
        show()
       }
      }catch(t:Exception){runOnUiThread{if(!isFinishing&&!isDestroyed){ProductionCrashReporter.recordNonFatal(t,"FLASHCARD_CARD_LOAD");RovexUndoSnackbar.show(window.decorView,"Could not load this flashcard.")}}}
      finally{cardLoadInFlight.set(false);if(!destroyed&&(token!=cardLoadGeneration.get()||rp!=position||rm!=mode||rd!=deckId||rl!=sessionLimit))runOnUiThread{if(!isFinishing&&!isDestroyed&&!destroyed)refreshCardData()}}
     }
    }

'''
 region(ap,'    private fun refreshCardData() {','    private fun runCardDb(',refresh,"stable ID loading")
 rate='''    private fun rateAndNext(rating:Int){
     if(ratingInFlight)return;val c=currentCard()?:return;ratingInFlight=true
     cardIo.execute{try{val worker=acquireWorkerDb()?:return@execute;val persisted=worker.review(c.id,rating)
      runOnUiThread{if(isFinishing||isDestroyed)return@runOnUiThread
       if(!persisted){position++;currentCardCache=null;showingBack=false;ratingInFlight=false;refreshCardData();return@runOnUiThread}
       lastRatedCardId=c.id;studied++;elapsedSeconds=(System.currentTimeMillis()-startedAt)/1000L;position++
       if(position<count)shuffleRemainingCards(position)
       savePosition();StudyEventSpine.publishAsync(StudyEventSpine.Event("flashcard_reviewed",source="flashcards",metadata=mapOf("rating" to rating.toString(),"deckId" to deckId.toString())))
       showingBack=false;ratingInFlight=false
       if((sessionLimit>0&&studied>=sessionLimit)||position>=count){completeSession();return@runOnUiThread}
       refreshCardData()
      }
     }catch(t:Exception){runOnUiThread{if(!isFinishing&&!isDestroyed){ratingInFlight=false;ProductionCrashReporter.recordNonFatal(t,"FLASHCARD_RATING_SAVE");RovexUndoSnackbar.show(window.decorView,"Could not save rating. Please try again.","RETRY"){rateAndNext(rating)}}}}
     }
    }

'''
 region(ap,'    private fun rateAndNext(rating:Int){','    private fun nextCard()',rate,"rating progression")
 once(ap,'    private fun nextCard(){if(count<=0){finishSession();return};position=if(shuffle&&count>1){var n=(0 until count).random();if(n==position)n=(n+1)%count;n}else(position+1)%count;showingBack=false;savePosition();refreshCardData()}\n',
 '    private fun nextCard(){if(count<=0){completeSession();return};position=if(position+1<count)position+1 else 0;shuffleRemainingCards(position);showingBack=false;savePosition();refreshCardData()}\n',"next card")
 once(ap,'    private fun finishSession(){AlertDialog.Builder(this).setTitle("Session complete")',
 '    private fun completeSession(){if(sessionFinished)return;sessionFinished=true;deleteSnapshot(mode,if(mode=="deck")deckId else 0L);finishSession()}\n    private fun finishSession(){AlertDialog.Builder(this).setTitle("Session complete")',"completion")
 once(ap,'setPositiveButton("Again"){_,_->position=0;studied=0;showingBack=false;currentCardCache=null;count=0;show();refreshCardData()}',
 'setPositiveButton("Again"){_,_->sessionFinished=false;position=0;studied=0;showingBack=false;currentCardCache=null;count=0;sessionCardIds?.copyOf()?.let{ids->val m=mode;val d=if(mode=="deck")deckId else 0L;val l=sessionLimit;cardIo.execute{persistSnapshot(m,d,l,ids)}};show();refreshCardData()}',"Again")
 dollar=chr(36)
 old='MenuItemSpec("Shuffle: '+dollar+'{if(shuffle)"ON"else"OFF"}","Randomise the next card while keeping your session safe"){shuffle=!shuffle;show()},'
 new='MenuItemSpec("Shuffle: "+(if(shuffle)"ON" else "OFF"),"Randomise only unvisited cards"){shuffle=!shuffle;cardLoadGeneration.incrementAndGet();if(shuffle){if(sessionCardIds!=null)shuffleRemainingCards(position+1)else refreshCardData()};show()},'
 once(ap,old,new,"shuffle")
 once(ap,'{mode=values[i];position=0;studied=0;showingBack=false;currentCardCache=null;count=0;show();refreshCardData()}',
 '{mode=values[i];cardLoadGeneration.incrementAndGet();sessionCardIds=null;sessionFinished=false;position=0;studied=0;showingBack=false;currentCardCache=null;count=0;val m=mode;val d=if(mode=="deck")deckId else 0L;cardIo.execute{deleteSnapshot(m,d)};show();refreshCardData()}',"mode reset")
 once(ap,'        sessionLimit=limit.coerceAtLeast(1)\n','        cardLoadGeneration.incrementAndGet()\n        sessionLimit=limit.coerceAtLeast(1)\n        sessionCardIds=null;sessionFinished=false\n        val m=mode;val d=if(mode=="deck")deckId else 0L;cardIo.execute{deleteSnapshot(m,d)}\n',"limit reset")
 once(ap,'{sessionLimit=vals[i];position=0;studied=0;showingBack=false;currentCardCache=null;count=0;show();refreshCardData()}',
 '{cardLoadGeneration.incrementAndGet();sessionLimit=vals[i];sessionCardIds=null;sessionFinished=false;position=0;studied=0;showingBack=false;currentCardCache=null;count=0;val m=mode;val d=if(mode=="deck")deckId else 0L;cardIo.execute{deleteSnapshot(m,d)};show();refreshCardData()}',"size reset")
 st=r/TEST/"FlashcardSessionSnapshotRegressionSourceTest.kt";st.parent.mkdir(parents=True,exist_ok=True)
 st.write_text('''package com.localqbank.library
import org.junit.Assert.*
import org.junit.Test
import java.io.File
class FlashcardSessionSnapshotRegressionSourceTest{
 private fun src(n:String)=File("src/main/java/com/localqbank/library/$n").readText()
 @Test fun noOffsetAndStableIds(){val d=src("FlashcardDb.kt");val a=src("FlashcardStudyActivity.kt");assertFalse(d.contains("OFFSET"));assertTrue(d.contains("fun modeCardIds("));assertTrue(a.contains("worker.modeCardIds("));assertTrue(a.contains("loadSessionSnapshot("))}
 @Test fun finalCardCompletes(){val a=src("FlashcardStudyActivity.kt").substringAfter("private fun rateAndNext(rating:Int){").substringBefore("private fun nextCard()");assertTrue(a.contains("position++"));assertTrue(a.contains("position>=count"));assertTrue(a.contains("completeSession()"))}
 @Test fun historyIndexesAreVersioned(){val d=src("FlashcardDb.kt");assertTrue(d.contains("DB_VERSION = 3"));assertTrue(d.contains("idx_flash_reviewed_at"));assertTrue(d.contains("idx_flash_review_card_history"))}
}
''')
 at=r/AT/"FlashcardSessionSnapshotInstrumentedTest.kt";at.parent.mkdir(parents=True,exist_ok=True)
 at.write_text('''package com.localqbank.library
import android.database.sqlite.SQLiteDatabase
import androidx.test.ext.junit.runners.AndroidJUnit4
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith
import java.util.concurrent.CountDownLatch
import java.util.concurrent.ConcurrentLinkedQueue
@RunWith(AndroidJUnit4::class)
class FlashcardSessionSnapshotInstrumentedTest{
 @Test fun v2MigrationAddsIndexesAndPreservesHistory(){
  val db=SQLiteDatabase.create(null)
  try{db.execSQL("CREATE TABLE review_log(id INTEGER PRIMARY KEY,card_id INTEGER NOT NULL,reviewed_at INTEGER NOT NULL,rating INTEGER NOT NULL,old_interval INTEGER NOT NULL,new_interval INTEGER NOT NULL)");db.execSQL("INSERT INTO review_log VALUES(7,11,1700000000000,3,1,2)");migrateFlashcardDatabase(db,2,3)
   db.rawQuery("SELECT id,card_id FROM review_log",null).use{c->assertTrue(c.moveToFirst());assertEquals(7L,c.getLong(0));assertEquals(11L,c.getLong(1))}
   for(n in listOf("idx_flash_reviewed_at","idx_flash_review_card_history"))assertTrue(db.rawQuery("PRAGMA index_list(review_log)",null).use{c->var f=false;while(c.moveToNext())if(c.getString(c.getColumnIndexOrThrow("name"))==n)f=true;f})
  }finally{db.close()}
 }
 @Test fun dueSnapshotSurvivesFirstCardLeavingDueQueue(){
  val ctx=androidx.test.core.app.ApplicationProvider.getApplicationContext<android.content.Context>();val db=FlashcardDb(ctx);val oldR=db.setting("max_reviews_per_day","200");val oldT=db.setting("max_cards_per_day","300");var deck=0L
  try{db.setSetting("max_reviews_per_day","1000000");db.setSetting("max_cards_per_day","1000000");deck=db.upsertDeck("__snap_"+System.nanoTime(),"instrumented",3);repeat(3){db.insertCard(deck,"f$it","b$it",null,it)};val ids=db.modeCardIds("due",deck,10);assertEquals(3,ids.size);assertTrue(db.review(ids[0],3));assertNotNull(db.cardById(ids[1]));assertNotNull(db.cardById(ids[2]));assertEquals(2,db.modeCardIds("due",deck,10).size)}
  finally{if(deck>0)db.deleteDeck(deck);db.setSetting("max_reviews_per_day",oldR);db.setSetting("max_cards_per_day",oldT);db.close()}
 }
 @Test fun concurrentReviewAndDeleteIsAtomic(){
  val ctx=androidx.test.core.app.ApplicationProvider.getApplicationContext<android.content.Context>();val db=FlashcardDb(ctx);val deck=db.upsertDeck("__race_"+System.nanoTime(),"instrumented",1);db.insertCard(deck,"f","b",null,0);val id=db.modeCardIds("all",deck,2).single()
  val gate=CountDownLatch(1);val errors=ConcurrentLinkedQueue<Throwable>();val a=Thread{try{gate.await();db.review(id,3)}catch(t:Throwable){errors.add(t)}};val b=Thread{try{gate.await();db.deleteDeck(deck)}catch(t:Throwable){errors.add(t)}}
  try{a.start();b.start();gate.countDown();a.join(10000);b.join(10000);assertFalse(a.isAlive);assertFalse(b.isAlive);assertTrue(errors.toString(),errors.isEmpty());assertNull(db.cardById(id))}
  finally{if(a.isAlive)a.interrupt();if(b.isAlive)b.interrupt();db.deleteDeck(deck);db.close()}
 }
}
''')
 validate(r);print("PASS v8.3.746 flashcard session overlay")
if __name__=="__main__":
 if len(sys.argv)!=2:raise SystemExit("usage: overlay.py PROJECT_DIR")
 patch(Path(sys.argv[1]))
