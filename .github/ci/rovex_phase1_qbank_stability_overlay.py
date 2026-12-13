#!/usr/bin/env python3
"""Phase 1 QBank cache-domain and batched-read repair for the v8.3.735 CI source chain."""
from pathlib import Path
import sys
B=Path('app/src/main/java/com/localqbank/library')

def rep(root, rel, old, new, label, count=1, postcondition_count=None):
 p=root/rel; s=p.read_text(encoding='utf-8')
 n=s.count(old)
 if n == 0:
  expected = count if postcondition_count is None else postcondition_count
  actual = s.count(new)
  if actual == expected: return
  raise SystemExit(f'FATAL Phase1 {label}: expected {count} old or {expected} new, found old={n} new={actual}')
 if n != count: raise SystemExit(f'FATAL Phase1 {label}: expected {count}, found {n}')
 p.write_text(s.replace(old,new,count),encoding='utf-8')

def patch(root):
 root=root.resolve()
 g=(root/'app/build.gradle.kts').read_text(encoding='utf-8')
 if 'applicationId = "com.localqbank.library"' not in g: raise SystemExit('FATAL Phase1 unexpected applicationId')
 rep(root,B/'AppState.kt','''        if (reason == "import_completed" || reason == "qbank_delete_requested" || reason == "qbank_delete_started" || reason == "qbank_deleted") {
            if (AppManagers.isReady()) AppManagers.qbankLoading.invalidate()
        }
        PerformanceManager.invalidate()
        if (AppManagers.isReady()) AppManagers.analytics.invalidate()
''','''        val qbankMutation = reason in setOf("import_completed", "qbank_delete_requested", "qbank_delete_started", "qbank_deleted", "qbank_metadata_changed", "qbank_content_changed")
        val progressMutation = reason == "progress_changed"
        val isolatedMutation = reason == "flashcard_changed" || reason == "notes_changed"
        if (qbankMutation && AppManagers.isReady()) AppManagers.qbankLoading.invalidate()
        when {
            isolatedMutation -> Unit
            progressMutation -> PerformanceManager.invalidateProgress()
            else -> PerformanceManager.invalidate()
        }
        if (AppManagers.isReady() && !isolatedMutation) AppManagers.analytics.invalidate()
''','domain invalidation')
 rep(root,B/'ProgressStore.kt','''    private fun changed(cloud:Boolean=true){
        PerformanceManager.invalidateProgress()
        AppState.changed()
        BackupManager(appContext).onProgressChanged(cloud)
    }
''','''    private fun changed(cloud:Boolean=true){
        AppState.changed("progress_changed")
        BackupManager(appContext).onProgressChanged(cloud)
    }
''','progress invalidation')
 rep(root,B/'QBankDb.kt','''            db.execSQL("UPDATE source SET display_name=?,series_number=? WHERE id=?", arrayOf<Any?>(name, seriesNumber.trim().take(80), sourceId))
            AppState.changed()
            true
''','''            db.execSQL("UPDATE source SET display_name=?,series_number=? WHERE id=?", arrayOf<Any?>(name, seriesNumber.trim().take(80), sourceId))
            AppState.changed("qbank_metadata_changed")
            true
''','source metadata reason',postcondition_count=2)
 rep(root,B/'QBankDb.kt','''            searchIndexCoordinator.markDirty()
            AppState.changed()
            true
''','''            searchIndexCoordinator.markDirty()
            AppState.changed("qbank_metadata_changed")
            true
''','test metadata reason',postcondition_count=2)
 rep(root,B/'QBankDb.kt','if (reset) AppState.changed()','if (reset) AppState.changed("progress_changed")','test reset reason',postcondition_count=2)
 rep(root,B/'QBankDb.kt','''        if (reset) {
            PerformanceManager.invalidateProgress()
            AppState.changed()
        }
''','''        if (reset) AppState.changed("progress_changed")
''','source reset reason',postcondition_count=2)
 rep(root,B/'QBankDb.kt','private val notesRepository by lazy { QBankNotesRepository({ db }) { AppState.changed() } }','private val notesRepository by lazy { QBankNotesRepository({ db }) { AppState.changed("notes_changed") } }','note reason')
 rep(root,B/'MainRepository.kt','''            BackupManager(app).onProgressChanged(true)
            PerformanceManager.invalidateProgress()
            AppState.changed()
''','''            BackupManager(app).onProgressChanged(true)
''','duplicate progress invalidation')
 rep(root,B/'FlashcardDb.kt','AppState.changed()','AppState.changed("flashcard_changed")','flashcard reason',12)
 rep(root,B/'QBankLoadingEngine.kt','''                        val tests = db.tests(sourceId)
                        val progress = PerformanceManager.progress(app)
                        val summaries = db.testProgressSummaries(sourceId)
''','''                        val tests = db.tests(sourceId)
                        val summaries = db.testProgressSummaries(sourceId)
''','unused progress scan')
 p=root/B/'StudyToolsActivity.kt'; s=p.read_text(encoding='utf-8')
 if 'PerformanceManager.refs(' in s:
  if s.count('PerformanceManager.refs(')!=5: raise SystemExit('FATAL Phase1 StudyTools refs call count changed')
  p.write_text(s.replace('PerformanceManager.refs(','PerformanceManager.lightRefs('),encoding='utf-8')
 rep(root,'app/src/main/java/com/localqbank/library/data/quiz/QuizDataSources.kt','val refs = PerformanceManager.refs(app)','val refs = PerformanceManager.lightRefs(app)','quiz metadata projection')
 q=root/B/'QBankQuestionRepository.kt'; s=q.read_text(encoding='utf-8')
 start='    fun questions(testId: String): List<Question> = db.rawQuery('
 end='\n    fun allStableKeys(): List<String>'
 if 'fun questions(testId: String): List<Question> {' not in s:
  if s.count(start)!=1 or s.count(end)!=1: raise SystemExit('FATAL Phase1 bulk question region changed')
  a=s.index(start); b=s.index(end,a)
  body='''    fun questions(testId: String): List<Question> {
        data class Row(val id:Long,val pos:Int,val sourceId:String?,val text:String,val raw:String?,val answer:String?,val explanation:String?,val bot:String?,val video:String?,val audio:String?)
        val rows=db.rawQuery("SELECT q.id,q.position,q.source_question_id,COALESCE(q.text,''),q.raw_text,q.correct_answer,q.explanation,q.bot,q.video,q.audio FROM question q JOIN test t ON t.id=q.test_id JOIN source s ON s.id=t.source_id WHERE q.test_id=? AND s.deleting=0 ORDER BY q.position,q.id",arrayOf(testId)).use { c ->
            buildList { while(c.moveToNext()) add(Row(c.getLong(0),c.getInt(1),c.getString(2),c.getString(3).orEmpty(),c.getString(4),c.getString(5),c.getString(6),c.getString(7),c.getString(8),c.getString(9))) }
        }
        if(rows.isEmpty()) return emptyList()
        val opts=HashMap<Long,MutableList<Option>>(rows.size); val qImages=HashMap<Long,MutableList<String>>(); val eImages=HashMap<Long,MutableList<String>>()
        rows.map{it.id}.chunked(400).forEach { ids ->
            val marks=ids.joinToString(","){"?"}; val args=ids.map(Long::toString).toTypedArray()
            db.rawQuery("SELECT question_id,label,text,is_correct FROM option_item WHERE question_id IN ($marks) ORDER BY question_id,position",args).use { c -> while(c.moveToNext()) opts.getOrPut(c.getLong(0)){ArrayList()}.add(Option(c.getString(1).orEmpty(),c.getString(2).orEmpty(),c.getInt(3)!=0)) }
            db.rawQuery("SELECT question_id,kind,uri FROM question_image WHERE question_id IN ($marks) AND kind IN ('question','explanation') ORDER BY question_id,kind,position",args).use { c -> while(c.moveToNext()) { val id=c.getLong(0); when(c.getString(1)){"question"->qImages.getOrPut(id){ArrayList()}.add(c.getString(2));"explanation"->eImages.getOrPut(id){ArrayList()}.add(c.getString(2))} } }
        }
        return rows.map { r -> Question(r.id,stableKey(testId,r.pos,r.sourceId),r.pos,r.sourceId,r.text,r.raw,r.answer,r.explanation,r.bot,r.video,r.audio,opts[r.id].orEmpty(),qImages[r.id].orEmpty(),eImages[r.id].orEmpty()) }
    }
'''
  q.write_text(s[:a]+body+s[b:],encoding='utf-8')
 t=root/'app/src/test/java/com/localqbank/library/QBankPhase1StabilityRegressionTest.kt'; t.parent.mkdir(parents=True,exist_ok=True)
 t.write_text('''package com.localqbank.library
import org.junit.Assert.*
import org.junit.Test
import java.io.File
class QBankPhase1StabilityRegressionTest {
 private fun src(n:String)=File("src/main/java/com/localqbank/library/$n").readText()
 @Test fun mutationDomainsAreSeparated(){val a=src("AppState.kt");val p=src("ProgressStore.kt");val f=src("FlashcardDb.kt");assertTrue(a.contains("PerformanceManager.invalidateProgress()"));assertTrue(a.contains("isolatedMutation -> Unit"));assertTrue(p.contains("AppState.changed(\\\"progress_changed\\\")"));assertFalse(p.contains("PerformanceManager.invalidateProgress()"));assertEquals(12,f.split("AppState.changed(\\\"flashcard_changed\\\")").size-1);assertFalse(f.contains("AppState.changed()"))}
 @Test fun metadataAndProgressMutationsUseCorrectReason(){val q=src("QBankDb.kt");assertEquals(2,q.split("AppState.changed(\\\"qbank_metadata_changed\\\")").size-1);assertEquals(2,q.split("AppState.changed(\\\"progress_changed\\\")").size-1);assertTrue(q.contains("AppState.changed(\\\"notes_changed\\\")"))}
 @Test fun sectionLoadDoesNotBuildGlobalProgress(){val s=src("QBankLoadingEngine.kt").substringAfter("fun loadSectionBundle(").substringBefore("fun warmSource(");assertFalse(s.contains("PerformanceManager.progress(app)"));assertTrue(s.contains("db.testProgressSummaries(sourceId)"))}
 @Test fun metadataPoolsUseLightRefs(){assertFalse(src("StudyToolsActivity.kt").contains("PerformanceManager.refs("));assertTrue(src("StudyToolsActivity.kt").contains("PerformanceManager.lightRefs("));val q=File("src/main/java/com/localqbank/library/data/quiz/QuizDataSources.kt").readText();assertTrue(q.contains("PerformanceManager.lightRefs(app)"));assertFalse(q.contains("PerformanceManager.refs(app)"))}
 @Test fun bulkQuestionReadIsBatched(){val s=src("QBankQuestionRepository.kt").substringAfter("fun questions(testId: String): List<Question>").substringBefore("fun allStableKeys()");assertTrue(s.contains("chunked(400)"));assertTrue(s.contains("option_item WHERE question_id IN"));assertTrue(s.contains("question_image WHERE question_id IN"));assertFalse(s.contains("images(id,"))}
 @Test fun catalogueRetriesStaleGeneration(){val s=src("QBankLoadingEngine.kt");assertTrue(s.contains("if (!published) { attempt(true); return@execute }"));assertTrue(s.contains("sourceCache.clear()"))}
}
''',encoding='utf-8')
 a=(root/B/'AppState.kt').read_text(); load=(root/B/'QBankLoadingEngine.kt').read_text(); qsrc=q.read_text()
 qdb=(root/B/'QBankDb.kt').read_text(); fdb=(root/B/'FlashcardDb.kt').read_text()
 if 'isolatedMutation -> Unit' not in a or '"qbank_metadata_changed"' not in a: raise SystemExit('FATAL Phase1 AppState contract')
 if qdb.count('AppState.changed("qbank_metadata_changed")') != 2: raise SystemExit('FATAL Phase1 both QBank metadata paths must be isolated')
 if qdb.count('AppState.changed("progress_changed")') != 2: raise SystemExit('FATAL Phase1 both QBank reset paths must use progress invalidation')
 if qdb.count('AppState.changed("notes_changed")') != 1: raise SystemExit('FATAL Phase1 notes mutation reason')
 if fdb.count('AppState.changed("flashcard_changed")') != 12: raise SystemExit('FATAL Phase1 flashcard mutation call count')
 if 'PerformanceManager.progress(app)' in load.split('fun loadSectionBundle(',1)[1].split('fun warmSource(',1)[0]: raise SystemExit('FATAL Phase1 section progress scan remains')
 if 'chunked(400)' not in qsrc: raise SystemExit('FATAL Phase1 bulk query not batched')
 print('PASS: Phase 1 QBank stability overlay')

if __name__=='__main__':
 if len(sys.argv)!=2: raise SystemExit('usage: overlay.py PROJECT_DIR')
 patch(Path(sys.argv[1]))
