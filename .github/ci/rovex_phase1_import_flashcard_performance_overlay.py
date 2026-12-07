#!/usr/bin/env python3
"""Narrow APKG write-throughput and fixed-header contract overlay for v8.3.714."""
import sys
from pathlib import Path

root = Path(sys.argv[1]).resolve()
gradle = root / "app/build.gradle.kts"
g = gradle.read_text()
if 'versionCode = 800' not in g or 'versionName = "8.3.714"' not in g:
    raise SystemExit("Refusing unexpected baseline; expected v8.3.714 / code 800")
g = g.replace('versionCode = 800', 'versionCode = 801', 1)
g = g.replace('versionName = "8.3.714"', 'versionName = "8.3.715"', 1)
gradle.write_text(g)

db_path = root / "app/src/main/java/com/localqbank/library/FlashcardDb.kt"
db = db_path.read_text()
old_class = '''class FlashcardDb(context: Context) {
    private val db: SQLiteDatabase = flashcardDatabaseProvider.get(context.applicationContext)
'''
new_class = '''class FlashcardDb(context: Context) {
    private val db: SQLiteDatabase = flashcardDatabaseProvider.get(context.applicationContext)
    // Reuse one statement wrapper on the APKG import hot path to avoid allocating a new
    // SQLiteStatement wrapper for every row. Android also caches prepared SQL per connection;
    // this is an allocation reduction, not a claim that execSQL recompiles native SQL each time.
    // SQLiteStatement is not thread-safe, and SQLite transactions are thread-local, so the
    // importer statement is explicitly confined to the worker thread that first uses it.
    private var importCardInsertStatement: android.database.sqlite.SQLiteStatement? = null
    private var importCardInsertThread: Thread? = null
'''
if new_class not in db:
    if db.count(old_class) != 1: raise SystemExit("FlashcardDb class anchor mismatch")
    db = db.replace(old_class, new_class, 1)

old_insert = '''    fun insertCard(deckId:Long,front:String,back:String,tags:String?,position:Int){
        db.execSQL("INSERT OR REPLACE INTO card(deck_id,front,back,tags,position,due) VALUES(?,?,?,?,?,?)",arrayOf<Any?>(deckId,front,back,tags ?: "",position,0L))
    }
'''
new_insert = '''    @Synchronized
    fun insertCard(deckId:Long,front:String,back:String,tags:String?,position:Int){
        val currentThread = Thread.currentThread()
        val ownerThread = importCardInsertThread
        if (ownerThread == null) importCardInsertThread = currentThread
        else check(ownerThread === currentThread) { "APKG card insert statement must stay on its owning import thread" }
        val statement = importCardInsertStatement
            ?: db.compileStatement("INSERT OR REPLACE INTO card(deck_id,front,back,tags,position,due) VALUES(?,?,?,?,?,?)")
                .also { importCardInsertStatement = it }
        try {
            statement.bindLong(1, deckId)
            statement.bindString(2, front)
            statement.bindString(3, back)
            statement.bindString(4, tags ?: "")
            statement.bindLong(5, position.toLong())
            statement.bindLong(6, 0L)
            statement.executeInsert()
        } finally {
            statement.clearBindings()
        }
    }
'''
if new_insert not in db:
    if db.count(old_insert) != 1: raise SystemExit("FlashcardDb insertCard anchor mismatch")
    db = db.replace(old_insert, new_insert, 1)

old_close = '    fun close(){ /* shared process-scoped database */ }'
new_close = '''    @Synchronized
    fun close(){
        // Keep the shared process-scoped SQLiteDatabase open; release only this
        // instance-owned prepared statement and its thread-confinement marker.
        importCardInsertStatement?.close()
        importCardInsertStatement = null
        importCardInsertThread = null
    }'''
if new_close not in db:
    if db.count(old_close) != 1: raise SystemExit("FlashcardDb close anchor mismatch")
    db = db.replace(old_close, new_close, 1)
db_path.write_text(db)

apkg_path = root / "app/src/main/java/com/localqbank/library/ApkgImporter.kt"
apkg = apkg_path.read_text()
old_policy = '''                    fun currentBatchLimit(): Int = runCatching { if (AppManagers.isReady()) AppManagers.battery.recommendedImportBatchSize() else DEFAULT_BATCH_SIZE }.getOrDefault(DEFAULT_BATCH_SIZE).coerceIn(40, 240)
                    val modelCache=HashMap<Long,JSONObject>(); val fieldNameCache=HashMap<Long,List<String>>(); val templateCache=HashMap<Pair<Long,Int>,JSONObject>()
                    fun beginBatch(){ if(!transactionOpen){flash.beginImport();transactionOpen=true;batch=0} }
                    fun commitBatch(){
                        if(transactionOpen){
                            checkActiveSession(state,sessionId)
                            flash.finishImport(true,false)
                            transactionOpen=false
                            writeState(state,sessionId,saved.optString("uri",""),sourceName,cursorIndex,totalCards,skipped,imported,"CHECKPOINT")
                        }
                    }
'''
new_policy = '''                    fun currentBatchLimit(): Int = runCatching { if (AppManagers.isReady()) AppManagers.battery.recommendedImportBatchSize() else DEFAULT_BATCH_SIZE }.getOrDefault(DEFAULT_BATCH_SIZE).coerceIn(40, 240)
                    // Retain adaptive resource policy but sample it once per committed batch,
                    // not twice for every card in the importer hot loop.
                    var batchLimit = currentBatchLimit()
                    val modelCache=HashMap<Long,JSONObject>(); val fieldNameCache=HashMap<Long,List<String>>(); val templateCache=HashMap<Pair<Long,Int>,JSONObject>()
                    fun beginBatch(){ if(!transactionOpen){flash.beginImport();transactionOpen=true;batch=0} }
                    fun commitBatch(){
                        if(transactionOpen){
                            checkActiveSession(state,sessionId)
                            flash.finishImport(true,false)
                            transactionOpen=false
                            writeState(state,sessionId,saved.optString("uri",""),sourceName,cursorIndex,totalCards,skipped,imported,"CHECKPOINT")
                            batchLimit = currentBatchLimit()
                        }
                    }
'''
if new_policy not in apkg:
    if apkg.count(old_policy) != 1: raise SystemExit("ApkgImporter batch-policy anchor mismatch")
    apkg = apkg.replace(old_policy, new_policy, 1)
if "if (batch >= currentBatchLimit()) commitBatch()" in apkg:
    apkg = apkg.replace("if (batch >= currentBatchLimit()) commitBatch()", "if (batch >= batchLimit) commitBatch()", 1)
if "if(batch>=currentBatchLimit()){" in apkg:
    apkg = apkg.replace("if(batch>=currentBatchLimit()){", "if(batch>=batchLimit){", 1)
if "currentBatchLimit())" in apkg:
    raise SystemExit("Per-card adaptive batch policy lookup remains")
const_deck_switch_anchor = "if(did!=currentDid){\\n                                    commitBatch(); currentDid=did; currentPosition=0"
if apkg.count(const_deck_switch_anchor) != 1:
    raise SystemExit("APKG deck-switch anchor mismatch: " + str(apkg.count(const_deck_switch_anchor)))
apkg = apkg.replace(
    const_deck_switch_anchor,
    "if(did!=currentDid){\\n                                    // Persist the completed deck before switching the active deck.\\n                                    // Otherwise a deck shorter than the adaptive batch size retains a stale count.\\n                                    if (currentDid != Long.MIN_VALUE) {\\n                                        flash.setDeckCount(currentDeckId,currentPosition)\\n                                    }\\n                                    commitBatch(); currentDid=did; currentPosition=0",
    1
)
apkg_path.write_text(apkg)

# Guard the requested UI behavior: header/actions/filters remain outside the
# only main deck-list ScrollView. Other ScrollViews belong to dialogs.
ui = (root / "app/src/main/java/com/localqbank/library/FlashcardActivity.kt").read_text()
anchors = [
    "root.addView(board,LinearLayout.LayoutParams(-1,-2)",
    "root.addView(srsSummary)",
    "root.addView(sectionHeader)",
    "root.addView(deckFilterRow)",
    "scroll.addView(list)",
    "root.addView(scroll,LinearLayout.LayoutParams(-1,0,1f))",
]
missing = [x for x in anchors if x not in ui]
if missing: raise SystemExit("Fixed Flashcard header/deck-only scroll contract missing: " + repr(missing))
main_scroll = ui.find("root.addView(scroll,LinearLayout.LayoutParams(-1,0,1f))")
if main_scroll < 0 or ui.find("root.addView(deckFilterRow)") > main_scroll:
    raise SystemExit("Deck list ScrollView must follow the fixed header and filters")
if ui.find("scroll.addView(list)") > main_scroll:
    raise SystemExit("Main Flashcard ScrollView must contain the deck list")

test_path = root / "app/src/test/java/com/localqbank/library/FlashcardImportDataIntegrityContractTest.kt"
test_path.parent.mkdir(parents=True, exist_ok=True)
test_path.write_text("""package com.localqbank.library

import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.File

class FlashcardImportDataIntegrityContractTest {
    private fun source(name: String): String =
        File("src/main/java/com/localqbank/library/$name").readText()

    @Test
    fun completedDeckCountIsPersistedBeforeActiveDeckChanges() {
        val importer = source("ApkgImporter.kt")
        val loop = importer.indexOf("while(c.moveToNext())")
        val resumeSwitch = importer.indexOf("if(did!=currentDid){", loop + 1)
        val switch = importer.indexOf("if(did!=currentDid){", resumeSwitch + 1)
        val switchEnd = importer.indexOf("currentDid=did", switch)
        assertTrue("APKG deck-switch branch must exist", loop >= 0 && switch > loop && switchEnd > switch)
        val switchBody = importer.substring(switch, switchEnd)
        val persist = switchBody.indexOf("flash.setDeckCount(currentDeckId,currentPosition)")
        val commit = switchBody.indexOf("commitBatch()")
        assertTrue("The completed deck count must be written before the previous batch commits", persist >= 0 && commit > persist)
    }

    @Test
    fun cachedInsertStatementIsConfinedAndReleased() {
        val db = source("FlashcardDb.kt")
        assertTrue(db.contains("private var importCardInsertThread: Thread? = null"))
        assertTrue(db.contains("@Synchronized\\n    fun insertCard("))
        assertTrue(db.contains("ownerThread === currentThread"))
        assertTrue(db.contains("importCardInsertStatement?.close()"))
        assertTrue(db.contains("importCardInsertThread = null"))
    }
}
""")

(root / "IMPORT_FLASHCARD_PERFORMANCE_v8.3.715.md").write_text("""# Import and Flashcard UI performance repair — v8.3.715

Base: v8.3.714 / versionCode 800. New version: v8.3.715 / versionCode 801.

- APKG card inserts reuse one SQLiteStatement wrapper per importer instance to reduce per-row wrapper allocation. Android already caches prepared SQL per connection, so no native SQL recompilation reduction is claimed.
- The statement is synchronized, confined to the single import worker thread (SQLiteStatement is not thread-safe; SQLite transaction state is thread-local), and closed in finally; the process-scoped SQLiteDatabase remains open.
- Persist the completed deck's card_count before switching to the next deck, fixing a data-integrity bug for decks shorter than the adaptive batch size.
- Adaptive batch sizing is preserved but sampled once per committed batch rather than twice per card.
- Existing Flashcard screen structure already keeps the title, action board, SRS summary, deck header and filters fixed; only the deck list is in the main ScrollView. This contract is explicitly guarded.
- Preserved APKG batching, checkpoints, resume, cancellation, rollback, source replacement, card insert semantics and SRS behavior. No schema or architecture redesign.

Verification: overlay/source-contract checks execute during CI preparation. Android compile, unit/instrumented tests, release build, emulator smoke and physical-device before/after import timing remain pending. No speedup percentage is claimed without a benchmark.
""")

assert "statement.executeInsert()" in db and "statement.clearBindings()" in db
assert "importCardInsertThread: Thread? = null" in db
assert "ownerThread === currentThread" in db
assert "importCardInsertStatement?.close()" in db
assert "flash.setDeckCount(currentDeckId,currentPosition)" in apkg
assert "var batchLimit = currentBatchLimit()" in apkg and "batchLimit = currentBatchLimit()" in apkg
assert "if(batch>=batchLimit){" in apkg
print("PASS: v8.3.715 import and Flashcard UI source contracts.")
