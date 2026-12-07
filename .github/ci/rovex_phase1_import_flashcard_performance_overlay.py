#!/usr/bin/env python3
"""Narrow APKG write-throughput and fixed-header contract overlay for v8.3.714."""
import sys
import re
from pathlib import Path

root = Path(sys.argv[1]).resolve()

def replace_once(path: Path, old: str, new: str, label: str) -> None:
    content = path.read_text()
    count = content.count(old)
    if count != 1:
        raise SystemExit(f"{label} anchor mismatch: expected exactly one, found {count}")
    path.write_text(content.replace(old, new, 1))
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
# Persist the in-memory class/insert/close edits before replace_once() rereads
# the file to add settingOrNull. Without this write, replace_once() starts from
# the untouched on-disk source and silently discards all three preceding edits.
db_path.write_text(db)
replace_once(db_path, '''    fun setting(key:String, default:String):String = db.rawQuery("SELECT value FROM flash_settings WHERE key=?",arrayOf(key)).use{c->if(c.moveToFirst())c.getString(0) else {seedSetting(key,default);default}}
''', '''    fun setting(key:String, default:String):String = db.rawQuery("SELECT value FROM flash_settings WHERE key=?",arrayOf(key)).use{c->if(c.moveToFirst())c.getString(0) else {seedSetting(key,default);default}}
    fun settingOrNull(key:String):String? = db.rawQuery("SELECT value FROM flash_settings WHERE key=?",arrayOf(key)).use{c->if(c.moveToFirst())c.getString(0) else null}
''', "FlashcardDb nullable setting read")
db = db_path.read_text()

apkg_path = root / "app/src/main/java/com/localqbank/library/ApkgImporter.kt"
apkg = apkg_path.read_text()
replace_once(apkg_path, """internal fun isApkgResumeCheckpoint(phase: String, resumeCards: Int): Boolean {
    val normalized = phase.uppercase(java.util.Locale.US)
    return normalized in setOf("IMPORTING", "CHECKPOINT", "RESUMING", "FINALIZING") || resumeCards > 0
}

object ApkgImporter {""", """internal fun isApkgResumeCheckpoint(phase: String, resumeCards: Int): Boolean {
    val normalized = phase.uppercase(java.util.Locale.US)
    return normalized in setOf("IMPORTING", "CHECKPOINT", "RESUMING", "FINALIZING") || resumeCards > 0
}

/** Precompute the canonical manifest name for each ZIP member; avoids scanning every key per media reference. */
internal fun apkgOriginalNamesByZipKey(manifest: Map<String, String>): Map<String, String> {
    val names = LinkedHashMap<String, String>(manifest.size)
    manifest.forEach { (name, key) -> if (!names.containsKey(key)) names[key] = name }
    return names
}

/** Collision-resistant, traversal-safe output name: two directories may legally contain the same media basename. */
internal fun apkgMediaOutputName(zipKey: String, originalName: String): String {
    val leaf = originalName.replace('\\\\', '/').substringAfterLast('/')
        .replace("..", "_").replace(Regex("[\\\\u0000-\\\\u001f]"), "_")
        .ifBlank { "attachment" }.take(140)
    val digest = java.security.MessageDigest.getInstance("SHA-256")
        .digest(zipKey.toByteArray(StandardCharsets.UTF_8))
        .take(16).joinToString("") { byte -> "%02x".format(byte.toInt() and 0xff) }
    return "media_${digest}_$leaf"
}

internal fun isApkgSessionCurrent(activeSessionId: String?, expectedSessionId: String): Boolean =
    expectedSessionId.isNotBlank() && activeSessionId == expectedSessionId

/** URLDecoder treats a literal '+' as a space; media URL paths must preserve it. */
internal fun decodeApkgMediaReference(reference: String): String {
    if (!reference.contains('%')) return reference
    return runCatching {
        java.net.URLDecoder.decode(reference.replace("+", "%2B"), StandardCharsets.UTF_8.name())
    }.getOrDefault(reference)
}

internal fun isApkgCheckpointUsable(
    checkpointSessionId: String?,
    expectedSessionId: String,
    checkpointCardIndex: Int,
    fileCardIndex: Int
): Boolean = expectedSessionId.isNotBlank() &&
    checkpointSessionId == expectedSessionId && checkpointCardIndex >= fileCardIndex

object ApkgImporter {
    // All session changes, state-file writes and batch commits share this small process-local
    // fence. WorkManager executes this worker in the app process; no parallel database owner.
    private val SESSION_LOCK = Any()
    @Volatile private var activeSessionId: String? = null
""", "APKG media helper insertion")
replace_once(apkg_path, '''    private const val MAX_MEDIA_MANIFEST_BYTES = 16L * 1024L * 1024L
    private const val STATE_NAME = "flashcard_import_state.json"''', '''    private const val MAX_MEDIA_MANIFEST_BYTES = 16L * 1024L * 1024L
    // Compiled once, not twice per card.
    private val MEDIA_ATTRIBUTE_PATTERN = Pattern.compile("""(?i)(src|href|poster)\\s*=\\s*(["'])([^"']+)\\2""")
    private val MEDIA_CSS_URL_PATTERN = Pattern.compile("""(?i)url\\(\\s*(["']?)([^"')]+)\\1\\s*\\)""")
    private const val STATE_NAME = "flashcard_import_state.json"''', "APKG regex cache")
replace_once(apkg_path, """        private val reverse=HashMap<String,String>(minOf(manifest.size*2, 8192)).apply {
            manifest.forEach { (name,zipKey) -> put(name,zipKey); put(name.substringAfterLast('/'),zipKey) }
        }
        private var extracted=0""", """        private val reverse=HashMap<String,String>(minOf(manifest.size*2, 8192)).apply {
            manifest.forEach { (name,zipKey) -> put(name,zipKey); put(name.substringAfterLast('/'),zipKey) }
        }
        private val originalNameByKey = apkgOriginalNamesByZipKey(manifest)
        private var extracted=0""", "APKG O(1) manifest reverse lookup")
replace_once(apkg_path, '''        fun rewrite(html:String):String {
            if(html.isEmpty() || manifest.isEmpty()) return html
            val srcRx=Pattern.compile("""(?i)(src|href|poster)\\s*=\\s*([\\"'])([^\\"']+)\\2""")
            val m=srcRx.matcher(html); val sb=StringBuffer()
            while(m.find()) {
                val reference=m.group(3) ?: continue
                val replacement=resolveReference(reference)
                val whole=m.group() ?: continue
                val attr=m.group(1) ?: continue
                val quote=m.group(2) ?: continue
                if(replacement==null) m.appendReplacement(sb,java.util.regex.Matcher.quoteReplacement(whole))
                else m.appendReplacement(sb,java.util.regex.Matcher.quoteReplacement(attr+"="+quote+replacement+quote))
            }
            m.appendTail(sb)
            val css=Pattern.compile("""(?i)url\\(\\s*([\\"']?)([^\\"')]+)\\1\\s*\\)""")
            val c=css.matcher(sb.toString()); val out=StringBuffer()
            while(c.find()) {
                val reference=c.group(2) ?: continue
                val replacement=resolveReference(reference)
                val whole=c.group() ?: continue
                val quote=c.group(1) ?: ""
                if(replacement==null) c.appendReplacement(out,java.util.regex.Matcher.quoteReplacement(whole))
                else c.appendReplacement(out,java.util.regex.Matcher.quoteReplacement("url("+quote+replacement+quote+")"))
            }
            c.appendTail(out)
            return out.toString()
        }
''', '''        fun rewrite(html:String):String {
            if(html.isEmpty() || manifest.isEmpty()) return html
            val attributeMatcher = MEDIA_ATTRIBUTE_PATTERN.matcher(html)
            var rewritten = html
            if (attributeMatcher.find()) {
                val attributes = StringBuffer(html.length)
                do {
                    val reference = attributeMatcher.group(3) ?: continue
                    val replacement = resolveReference(reference)
                    val whole = attributeMatcher.group() ?: continue
                    val attr = attributeMatcher.group(1) ?: continue
                    val quote = attributeMatcher.group(2) ?: continue
                    attributeMatcher.appendReplacement(
                        attributes,
                        java.util.regex.Matcher.quoteReplacement(
                            if (replacement == null) whole else attr + "=" + quote + replacement + quote
                        )
                    )
                } while (attributeMatcher.find())
                attributeMatcher.appendTail(attributes)
                rewritten = attributes.toString()
            }
            if (!rewritten.contains("url(", ignoreCase = true)) return rewritten
            val cssMatcher = MEDIA_CSS_URL_PATTERN.matcher(rewritten)
            if (!cssMatcher.find()) return rewritten
            val css = StringBuffer(rewritten.length)
            do {
                val reference = cssMatcher.group(2) ?: continue
                val replacement = resolveReference(reference)
                val whole = cssMatcher.group() ?: continue
                val quote = cssMatcher.group(1) ?: ""
                cssMatcher.appendReplacement(
                    css,
                    java.util.regex.Matcher.quoteReplacement(
                        if (replacement == null) whole else "url(" + quote + replacement + quote + ")"
                    )
                )
            } while (cssMatcher.find())
            cssMatcher.appendTail(css)
            return css.toString()
        }
''', "APKG media rewrite hot path")
replace_once(apkg_path, '''        private fun resolveReference(raw:String):String? {
            val ref=android.text.Html.fromHtml(raw, android.text.Html.FROM_HTML_MODE_LEGACY).toString()
                .replace("\\\\/","/").trim()
            if(ref.isBlank() || ref.startsWith("http://",true) || ref.startsWith("https://",true) || ref.startsWith("data:",true) || ref.startsWith("file:",true) || ref.startsWith("content:",true) || ref.startsWith("mailto:",true) || ref.startsWith("#")) return null
            val decoded=runCatching{java.net.URLDecoder.decode(ref,Charsets.UTF_8.name())}.getOrDefault(ref)
            val key=reverse[decoded] ?: reverse[ref] ?: reverse[decoded.substringAfterLast('/')] ?: return null
            val originalName=decoded.substringAfterLast('/').let { leaf -> manifest.keys.firstOrNull { it==decoded || it.substringAfterLast('/')==leaf } ?: decoded }
            return resolved[key] ?: extract(key,originalName)?.also { resolved[key]=it }
        }
''', '''        private fun resolveReference(raw:String):String? {
            val htmlDecoded = if (raw.indexOf('&') >= 0) {
                android.text.Html.fromHtml(raw, android.text.Html.FROM_HTML_MODE_LEGACY).toString()
            } else raw
            val unescaped = if (htmlDecoded.contains("\\\\/")) htmlDecoded.replace("\\\\/", "/") else htmlDecoded
            val ref = unescaped.trim()
            if(ref.isBlank() || ref.startsWith("http://",true) || ref.startsWith("https://",true) || ref.startsWith("data:",true) || ref.startsWith("file:",true) || ref.startsWith("content:",true) || ref.startsWith("mailto:",true) || ref.startsWith("#")) return null
            val decoded=decodeApkgMediaReference(ref)
            val key=reverse[decoded] ?: reverse[ref] ?: reverse[decoded.substringAfterLast('/')] ?: return null
            val originalName=originalNameByKey[key] ?: decoded
            return resolved[key] ?: extract(key,originalName)?.also { resolved[key]=it }
        }
''', "APKG media reference lookup")
replace_once(apkg_path, '''            val safeName=name.substringAfterLast('/').replace("..","_").ifBlank { "media_$key" }
            val safe=File(dir,safeName)''', '''            val safeName=apkgMediaOutputName(key,name)
            val safe=File(dir,safeName)''', "APKG collision-safe media path")
apkg = apkg_path.read_text()
replace_once(apkg_path, '''    private val MEDIA_CSS_URL_PATTERN = Pattern.compile("""(?i)url\\(\\s*(["']?)([^"')]+)\\1\\s*\\)""")
    private const val STATE_NAME = "flashcard_import_state.json"''', '''    private val MEDIA_CSS_URL_PATTERN = Pattern.compile("""(?i)url\\(\\s*(["']?)([^"')]+)\\1\\s*\\)""")
    // Template patterns are immutable and shared across all imported cards.
    private val CONDITIONAL_TEMPLATE_PATTERN = Pattern.compile("\\\\{\\\\{([#^])([^}]+)\\\\}\\\\}(.*?)\\\\{\\\\{/\\\\2\\\\}\\\\}", Pattern.DOTALL)
    private val CLOZE_TEMPLATE_PATTERN = Regex("\\\\{\\\\{cloze:([^}]+)\\\\}\\\\}")
    private val FIELD_TEMPLATE_PATTERN = Regex("\\\\{\\\\{(?:text:)?([^}:]+)\\\\}\\\\}")
    private val UNKNOWN_TEMPLATE_PATTERN = Regex("\\\\{\\\\{[^}]+\\\\}\\\\}")
    private val CLOZE_VALUE_PATTERN = Regex("\\\\{\\\\{c(\\\\d+)::(.*?)(?:::(.*?))?\\\\}\\\\}")
    private const val STATE_NAME = "flashcard_import_state.json"''', "APKG template regex cache")
replace_once(apkg_path, '''    private fun renderTemplate(template:String,fields:Map<String,String>,front:String?,cloze:Int):String {
        var s=template
        val cond=Pattern.compile("\\\\{\\\\{([#^])([^}]+)\\\\}\\\\}(.*?)\\\\{\\\\{/\\\\2\\\\}\\\\}",Pattern.DOTALL).matcher(s)
        val sb=StringBuffer()
        while(cond.find()){
            val value=fields[cond.group(2).orEmpty().trim()].orEmpty()
            val keep=if(cond.group(1)=="#") value.isNotBlank() else value.isBlank()
            cond.appendReplacement(sb,java.util.regex.Matcher.quoteReplacement(if(keep) cond.group(3) else ""))
        }
        cond.appendTail(sb); s=sb.toString()
        s=s.replace("{{FrontSide}}",front ?: "")
        s=Regex("\\\\{\\\\{cloze:([^}]+)\\\\}\\\\}").replace(s){m->clozeField(fields[m.groupValues[1].trim()].orEmpty(),cloze,front!=null)}
        s=Regex("\\\\{\\\\{(?:text:)?([^}:]+)\\\\}\\\\}").replace(s){m->fields[m.groupValues[1].trim()].orEmpty()}
        return s.replace(Regex("\\\\{\\\\{[^}]+\\\\}\\\\}"),"")
    }
''', '''    private fun renderTemplate(template:String,fields:Map<String,String>,front:String?,cloze:Int):String {
        var s=template
        if (s.contains("{{#") || s.contains("{{^")) {
            val cond=CONDITIONAL_TEMPLATE_PATTERN.matcher(s)
            if (cond.find()) {
                val sb=StringBuffer(s.length)
                do {
                    val value=fields[cond.group(2).orEmpty().trim()].orEmpty()
                    val keep=if(cond.group(1)=="#") value.isNotBlank() else value.isBlank()
                    cond.appendReplacement(sb,java.util.regex.Matcher.quoteReplacement(if(keep) cond.group(3) else ""))
                } while (cond.find())
                cond.appendTail(sb); s=sb.toString()
            }
        }
        if (s.contains("{{FrontSide}}")) s=s.replace("{{FrontSide}}",front ?: "")
        if (s.contains("{{cloze:")) {
            s=CLOZE_TEMPLATE_PATTERN.replace(s){m->clozeField(fields[m.groupValues[1].trim()].orEmpty(),cloze,front!=null)}
        }
        if (s.contains("{{")) {
            s=FIELD_TEMPLATE_PATTERN.replace(s){m->fields[m.groupValues[1].trim()].orEmpty()}
            s=UNKNOWN_TEMPLATE_PATTERN.replace(s,"")
        }
        return s
    }
''', "APKG template rendering hot path")
replace_once(apkg_path, '''    private fun clozeField(value:String,n:Int,reveal:Boolean):String {
        val re=Regex("\\\\{\\\\{c(\\\\d+)::(.*?)(?:::(.*?))?\\\\}\\\\}")
        return re.replace(value){m->
''', '''    private fun clozeField(value:String,n:Int,reveal:Boolean):String {
        return CLOZE_VALUE_PATTERN.replace(value){m->
''', "APKG cloze pattern reuse")
replace_once(apkg_path, '''                                    if(did!=currentDid){
                                        currentDid=did
''', '''                                    if(did!=currentDid){
                                        synchronized(SESSION_LOCK) {
                                            checkActiveSession(state,sessionId)
                                            currentDid=did
''', "APKG resume deck-boundary session check")
replace_once(apkg_path, '''                                        currentPosition=flash.cardCount(currentDeckId)
                                        deckCount++
                                    }
''', '''                                            currentPosition=flash.cardCount(currentDeckId)
                                            deckCount++
                                        }
                                    }
''', "APKG resume deck metadata fenced")
replace_once(apkg_path, '''                                checkCancelled(control)
                                checkActiveSession(state,sessionId)
                                val did=c.getLong(1); val ord=c.getInt(2)
''', '''                                checkCancelled(control)
                                // Keep the cheap in-memory session fence per card; avoid disk I/O/JSON parsing here.
                                if (!isApkgSessionCurrent(activeSessionId,sessionId)) throw ImportCancelled()
                                val did=c.getLong(1); val ord=c.getInt(2)
''', "replace per-card checkpoint file read with memory fence")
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
                        if(transactionOpen) synchronized(SESSION_LOCK) {
                            checkActiveSession(state,sessionId)
                            flash.setSetting("apkg_import_checkpoint", JSONObject()
                                .put("sessionId",sessionId)
                                .put("cardIndex",cursorIndex)
                                .put("totalCards",totalCards)
                                .put("skipped",skipped)
                                .put("imported",imported)
                                .toString())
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
const_deck_switch_anchor = '''if(did!=currentDid){
                                    commitBatch(); currentDid=did; currentPosition=0'''
if apkg.count(const_deck_switch_anchor) != 1:
    raise SystemExit("APKG deck-switch anchor mismatch: " + str(apkg.count(const_deck_switch_anchor)))
apkg = apkg.replace(
    const_deck_switch_anchor,
    '''if(did!=currentDid){
                                    // The prior deck count belongs to its open transaction.
                                    if (transactionOpen && currentDid != Long.MIN_VALUE) {
                                        flash.setDeckCount(currentDeckId,currentPosition)
                                    }
                                    commitBatch()
                                    synchronized(SESSION_LOCK) {
                                        checkActiveSession(state,sessionId)
                                        currentDid=did; currentPosition=0''',
    1
)
apkg_path.write_text(apkg)
replace_once(apkg_path, '''                    writeState(state,sessionId,saved.optString("uri",""),saved.optString("sourceName",apkg.name),resumeCards,totalCards,saved.optInt("skipped",0),saved.optInt("imported",0),"VALIDATED")''', '''                    checkCancelled(control)
                    checkActiveSession(state,sessionId)
                    writeState(state,sessionId,saved.optString("uri",""),saved.optString("sourceName",apkg.name),resumeCards,totalCards,saved.optInt("skipped",0),saved.optInt("imported",0),"VALIDATED")''', "APKG validated-state session fence")
replace_once(apkg_path, '''                        flash.setDeckCount(currentDeckId,currentPosition)
                        commitBatch()''', '''                        synchronized(SESSION_LOCK) {
                            checkActiveSession(state,sessionId)
                            flash.setDeckCount(currentDeckId,currentPosition)
                            commitBatch()
                        }''', "APKG final deck-count session fence")

replace_once(apkg_path, '''                    val flash=FlashcardDb(context)
                    val sourceName=saved.optString("sourceName",apkg.name)
''', '''                    val flash=FlashcardDb(context)
                    // Commit the recovery cursor in the same SQLite transaction as its cards.
                    // It wins over a lagging JSON mirror if the process dies after DB commit.
                    val databaseCheckpoint = runCatching {
                        JSONObject(flash.settingOrNull("apkg_import_checkpoint").orEmpty())
                    }.getOrNull()
                    val databaseCardIndex = databaseCheckpoint?.optInt("cardIndex",0) ?: 0
                    val useDatabaseCheckpoint = isApkgCheckpointUsable(
                        databaseCheckpoint?.optString("sessionId"), sessionId, databaseCardIndex, resumeCards
                    )
                    val effectiveResumeCards = if (useDatabaseCheckpoint) databaseCardIndex else resumeCards
                    val effectiveSkipped = if (useDatabaseCheckpoint) databaseCheckpoint?.optInt("skipped",0) ?: 0 else saved.optInt("skipped",0)
                    val effectiveImported = if (useDatabaseCheckpoint) databaseCheckpoint?.optInt("imported",0) ?: 0 else saved.optInt("imported",0)
                    val sourceName=saved.optString("sourceName",apkg.name)
''', "APKG flashcard DB owner")
replace_once(apkg_path, '''                    val isResume=isApkgResumeCheckpoint(savedPhase,resumeCards)
''', '''                    val isResume=isApkgResumeCheckpoint(savedPhase,effectiveResumeCards)
''', "APKG resume policy uses committed checkpoint")
replace_once(apkg_path, '''                    val safeResumeCards=resumeCards.coerceAtMost(totalCards)
                    var deckCount=0; var skipped=saved.optInt("skipped",0).coerceAtLeast(0); var imported=saved.optInt("imported",0).coerceAtLeast(0); var cursorIndex=0
''', '''                    val safeResumeCards=effectiveResumeCards.coerceAtMost(totalCards)
                    var deckCount=0; var skipped=effectiveSkipped.coerceAtLeast(0); var imported=effectiveImported.coerceAtLeast(0); var cursorIndex=0
''', "APKG resume cursor and counters use committed checkpoint")

apkg = apkg_path.read_text()
importing_lines = [line for line in apkg.splitlines() if "writeState(" in line and '"IMPORTING"' in line]
if len(importing_lines) != 1:
    raise SystemExit("APKG IMPORTING state write mismatch: " + str(len(importing_lines)))
importing_line = importing_lines[0]
indent = importing_line[:len(importing_line) - len(importing_line.lstrip())]
importing_replacement = indent + 'writeState(state,sessionId,saved.optString("uri",""),sourceName,effectiveResumeCards,totalCards,skipped,imported,"IMPORTING")'
apkg_path.write_text(apkg.replace(importing_line, importing_replacement, 1))

replace_once(apkg_path, '''                                    deckCount++
                                }
                                if (batch >= batchLimit) commitBatch()''', '''                                    deckCount++
                                    }
                                }
                                if (batch >= batchLimit) commitBatch()''', "APKG main deck metadata lock close")

replace_once(apkg_path, '''        state.delete(); work.delete(); temp.delete()
''', '''        synchronized(SESSION_LOCK) {
            activeSessionId = sessionId
            state.delete(); work.delete(); temp.delete()
        }
''', "APKG fresh-session activation")
replace_once(apkg_path, '''        val saved=runCatching{JSONObject(state.readText())}.getOrDefault(JSONObject())
        val sessionId=saved.optString("sessionId").ifBlank { sessionIdOverride ?: UUID.randomUUID().toString() }
        if(saved.optString("sessionId").isBlank()) writeState(state,sessionId,saved.optString("uri"),saved.optString("sourceName",work.name),saved.optInt("cardIndex",0),saved.optInt("totalCards",0),saved.optInt("skipped",0),saved.optInt("imported",0),"RESUMING")
        return runImport(context,work,state,progress,control,sessionId)
''', '''        val saved=runCatching{JSONObject(state.readText())}.getOrDefault(JSONObject())
        val previousSessionId=saved.optString("sessionId")
        val sessionId=previousSessionId.ifBlank { sessionIdOverride ?: UUID.randomUUID().toString() }
        synchronized(SESSION_LOCK) {
            val current=runCatching{JSONObject(state.readText())}.getOrDefault(JSONObject())
            check(current.optString("sessionId") == previousSessionId) { "Flashcard import session changed before resume." }
            activeSessionId = sessionId
            if(previousSessionId.isBlank()) writeState(state,sessionId,saved.optString("uri"),saved.optString("sourceName",work.name),saved.optInt("cardIndex",0),saved.optInt("totalCards",0),saved.optInt("skipped",0),saved.optInt("imported",0),"RESUMING")
        }
        return runImport(context,work,state,progress,control,sessionId)
''', "APKG resume session activation")
# Re-read the latest on-disk importer before the discard rewrite. Earlier deck-switch
# and checkpoint edits are written by replace_once(); using the older in-memory
# snapshot here silently reverted those changes (including a required Kotlin brace).
apkg = apkg_path.read_text()
discard_start = apkg.find("fun discardPending(")
discard_end = apkg.find("\n    private fun runImport", discard_start)
if discard_start < 0 or discard_end < 0:
    raise SystemExit("APKG discardPending function boundary mismatch")
line_start = apkg.rfind("\n", 0, discard_start) + 1
discard_replacement = '''    fun discardPending(context:Context){
        val state=stateFile(context)
        val sourceName=synchronized(SESSION_LOCK) {
            val saved=runCatching{JSONObject(state.readText())}.getOrDefault(JSONObject())
            activeSessionId = null
            state.delete(); apkgFile(context).delete(); File(importDir(context),APKG_NAME+".partial").delete()
            saved.optString("sourceName").trim()
        }
        if(sourceName.isNotBlank()) {
            val flash=FlashcardDb(context)
            try {
                flash.deleteSource(sourceName)
                flash.setSetting("apkg_import_checkpoint","")
            } finally { flash.close() }
        }
    }'''
apkg = apkg[:line_start] + discard_replacement + apkg[discard_end:]
apkg_path.write_text(apkg)
# Guard the actual generated Kotlin structure after all earlier transformations.
apkg = apkg_path.read_text()
main_switch = apkg.find("if(did!=currentDid){", apkg.find("while(c.moveToNext())") + 1)
batch_gate = apkg.find("if (batch >= batchLimit) commitBatch()", main_switch)
if main_switch < 0 or batch_gate < 0:
    raise SystemExit("APKG main deck-switch structure missing")
switch_block = apkg[main_switch:batch_gate]
if not re.search(r"deckCount\+\+\s*}\s*}\s*$", switch_block):
    raise SystemExit("APKG main deck-switch lost synchronized/if closing braces")

replace_once(apkg_path, '''    private fun isActiveSession(file:File,sessionId:String):Boolean = runCatching { JSONObject(file.readText()).optString("sessionId") == sessionId }.getOrDefault(false)
    private fun checkActiveSession(file:File,sessionId:String){
        if(!isActiveSession(file,sessionId)) throw ImportCancelled()
    }
''', '''    private fun isActiveSession(file:File,sessionId:String):Boolean = synchronized(SESSION_LOCK) {
        isApkgSessionCurrent(activeSessionId,sessionId) &&
            runCatching { JSONObject(file.readText()).optString("sessionId") == sessionId }.getOrDefault(false)
    }
    private fun checkActiveSession(file:File,sessionId:String) = synchronized(SESSION_LOCK) {
        if(!isApkgSessionCurrent(activeSessionId,sessionId) ||
            !runCatching { JSONObject(file.readText()).optString("sessionId") == sessionId }.getOrDefault(false)) {
            throw ImportCancelled()
        }
    }
''', "APKG session ownership checks")
replace_once(apkg_path, '''    private fun writeState(file:File,sessionId:String,uri:String,sourceName:String,cardIndex:Int,totalCards:Int,skipped:Int,imported:Int=0,phase:String="CHECKPOINT"){
        val json = JSONObject().put("sessionId",sessionId).put("uri",uri).put("sourceName",sourceName)
            .put("cardIndex",cardIndex).put("totalCards",totalCards)
            .put("skipped",skipped).put("imported",imported).put("phase",phase)
            .put("updatedAt",System.currentTimeMillis()).toString()
        val temp = File(file.parentFile, file.name + ".partial")
        try {
            FileOutputStream(temp).use { out ->
                out.write(json.toByteArray(Charsets.UTF_8))
                out.fd.sync()
            }
            RovexAtomicFile.replace(temp, file)
        } finally {
            if (temp.exists()) temp.delete()
        }
    }
''', '''    private fun writeState(file:File,sessionId:String,uri:String,sourceName:String,cardIndex:Int,totalCards:Int,skipped:Int,imported:Int=0,phase:String="CHECKPOINT") = synchronized(SESSION_LOCK) {
        check(isApkgSessionCurrent(activeSessionId,sessionId)) { "Flashcard import session is no longer active." }
        val json = JSONObject().put("sessionId",sessionId).put("uri",uri).put("sourceName",sourceName)
            .put("cardIndex",cardIndex).put("totalCards",totalCards)
            .put("skipped",skipped).put("imported",imported).put("phase",phase)
            .put("updatedAt",System.currentTimeMillis()).toString()
        val temp = File(file.parentFile, file.name + ".partial")
        try {
            FileOutputStream(temp).use { out ->
                out.write(json.toByteArray(Charsets.UTF_8))
                out.fd.sync()
            }
            RovexAtomicFile.replace(temp, file)
        } finally {
            if (temp.exists()) temp.delete()
        }
    }
''', "APKG state writes fenced atomically")
replace_once(apkg_path, '''                    if(!isResume) flash.deleteSource(sourceName)
''', '''                    if(!isResume) synchronized(SESSION_LOCK) {
                        checkActiveSession(state,sessionId)
                        flash.deleteSource(sourceName)
                    }
''', "APKG source replacement fenced")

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

worker_path = root / "app/src/main/java/com/localqbank/library/ApkgImportWorker.kt"
replace_once(worker_path, "import android.os.Build\n", "import android.os.Build\nimport android.os.SystemClock\n", "APKG worker monotonic clock")
replace_once(worker_path, """/**
 * Process-death-safe owner for long-running APKG imports.
""", """/** Rate-limits WorkManager database and foreground-notification writes during large imports. */
internal class ApkgProgressThrottle(private val minimumIntervalMillis: Long = 750L) {
    private var lastPublishedAt = Long.MIN_VALUE

    @Synchronized
    fun shouldPublish(nowMillis: Long): Boolean {
        if (lastPublishedAt == Long.MIN_VALUE || nowMillis - lastPublishedAt >= minimumIntervalMillis) {
            lastPublishedAt = nowMillis
            return true
        }
        return false
    }
}

/**
 * Process-death-safe owner for long-running APKG imports.
""", "APKG progress throttle helper")
replace_once(worker_path, """class ApkgImportWorker(appContext: Context, params: WorkerParameters) : CoroutineWorker(appContext, params) {
""", """class ApkgImportWorker(appContext: Context, params: WorkerParameters) : CoroutineWorker(appContext, params) {
    private val progressThrottle = ApkgProgressThrottle()
""", "APKG progress throttle owner")
replace_once(worker_path, """    private fun publishProgress(message: String) {
        val percent = when {
""", """    private fun publishProgress(message: String) {
        // Persisting WorkManager progress and updating a foreground notification on every
        // 25-card callback adds a second database write stream to the import hot path.
        if (!progressThrottle.shouldPublish(SystemClock.elapsedRealtime())) return
        val percent = when {
""", "APKG progress write throttle")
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
        assertTrue("Completed deck count must be written before the previous batch commits", persist >= 0 && commit > persist)
    }

    @Test
    fun checkpointFileIsNotReadForEveryImportedCard() {
        val importer = source("ApkgImporter.kt")
        assertTrue(importer.contains("synchronized(SESSION_LOCK)"))
        assertTrue(importer.contains("if (!isApkgSessionCurrent(activeSessionId,sessionId)) throw ImportCancelled()"))
        assertTrue(importer.contains("checkActiveSession(state,sessionId)"))
        assertTrue(!importer.contains("checkCancelled(control)\\n                                checkActiveSession(state,sessionId)"))
    }

    @Test
    fun longValidationPhasesCannotOverwriteANewerImportSession() {
        val importer = source("ApkgImporter.kt")
        val validatedState = importer.indexOf("\\\"VALIDATED\\\"")
        val validatedWrite = importer.lastIndexOf("writeState(", validatedState)
        val validatedFence = importer.lastIndexOf("checkActiveSession(state,sessionId)", validatedWrite)
        assertTrue(validatedState >= 0 && validatedWrite >= 0 && validatedFence >= 0 && validatedFence < validatedWrite)
        val importingMarker = importer.indexOf("sourceName,effectiveResumeCards,totalCards,skipped,imported,\\\"IMPORTING\\\")")
        val importingWrite = importer.lastIndexOf("writeState(", importingMarker)
        assertTrue(importingMarker > validatedWrite && importingWrite > validatedWrite)
        val stateWriter = importer.substring(importer.indexOf("private fun writeState"))
        assertTrue(stateWriter.contains("synchronized(SESSION_LOCK)"))
        assertTrue(stateWriter.contains("check(isApkgSessionCurrent(activeSessionId,sessionId))"))
    }

    @Test
    fun templateRegexesAreReusedAcrossCards() {
        val importer = source("ApkgImporter.kt")
        val start = importer.indexOf("private fun renderTemplate")
        val end = importer.indexOf("private fun clozeField", start)
        assertTrue(start >= 0 && end > start)
        val render = importer.substring(start, end)
        assertTrue(!render.contains("Pattern.compile("))
        assertTrue(!render.contains("Regex("))
        val clozeEnd = importer.indexOf("/** Build the same small model", end)
        assertTrue(clozeEnd > end)
        assertTrue(!importer.substring(end, clozeEnd).contains("Regex("))
        assertTrue(importer.contains("CONDITIONAL_TEMPLATE_PATTERN"))
        assertTrue(importer.contains("CLOZE_VALUE_PATTERN"))
    }

    @Test
    fun discardFencesWorkerAndRemovesPartialDeckRows() {
        val importer = source("ApkgImporter.kt")
        val start = importer.indexOf("fun discardPending(")
        val end = importer.indexOf("private fun runImport", start)
        assertTrue(start >= 0 && end > start)
        val discard = importer.substring(start, end)
        assertTrue(discard.contains("activeSessionId = null"))
        assertTrue(discard.contains("flash.deleteSource(sourceName)"))
        assertTrue(discard.contains("flash.setSetting(\\\"apkg_import_checkpoint\\\",\\\"\\\")"))
    }

    @Test
    fun databaseCheckpointWinsOnlyForItsOwnSessionAndNeverMovesBackwards() {
        assertTrue(isApkgCheckpointUsable("session-a", "session-a", 400, 200))
        assertTrue(!isApkgCheckpointUsable("session-b", "session-a", 400, 200))
        assertTrue(!isApkgCheckpointUsable("session-a", "session-a", 100, 200))
        assertTrue(!isApkgCheckpointUsable(null, "session-a", 400, 200))
    }

    @Test
    fun supersededSessionCannotWriteOrCommit() {
        assertTrue(isApkgSessionCurrent("new-session", "new-session"))
        assertTrue(!isApkgSessionCurrent("new-session", "old-session"))
        assertTrue(!isApkgSessionCurrent(null, "old-session"))
        assertTrue(!isApkgSessionCurrent("", ""))
        val importer = source("ApkgImporter.kt")
        assertTrue(importer.contains("private val SESSION_LOCK = Any()"))
        assertTrue(importer.contains("activeSessionId = sessionId"))
        assertTrue(importer.contains("check(isApkgSessionCurrent(activeSessionId,sessionId))"))
        assertTrue(importer.contains("if(transactionOpen) synchronized(SESSION_LOCK)"))
        assertTrue(importer.contains("activeSessionId = null"))
    }

    @Test
    fun mediaReferenceDecoderPreservesLiteralPlusAndDecodesEscapes() {
        assertTrue(decodeApkgMediaReference("images/a+b.png") == "images/a+b.png")
        assertTrue(decodeApkgMediaReference("images/a%20b.png") == "images/a b.png")
        assertTrue(decodeApkgMediaReference("images/a%2Bb.png") == "images/a+b.png")
    }

    @Test
    fun workManagerProgressWritesAreRateLimited() {
        val throttle = ApkgProgressThrottle(750L)
        assertTrue(throttle.shouldPublish(1_000L))
        assertTrue(!throttle.shouldPublish(1_200L))
        assertTrue(throttle.shouldPublish(1_750L))
    }

    @Test
    fun mediaWithSameBasenameCannotOverwriteEachOther() {
        val first = apkgMediaOutputName("17", "images/front.png")
        val second = apkgMediaOutputName("29", "other/front.png")
        assertTrue(first != second)
        assertTrue(!first.contains("..") && !second.contains(".."))
    }

    @Test
    fun mediaManifestReverseLookupIsPrecomputedByZipMember() {
        val names = apkgOriginalNamesByZipKey(linkedMapOf(
            "images/front.png" to "17",
            "images/back.png" to "29"
        ))
        assertTrue(names["17"] == "images/front.png")
        assertTrue(names["29"] == "images/back.png")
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
- Cache media regex Patterns, skip CSS rewriting when no CSS URL exists, avoid unnecessary HTML/URL decoding for plain paths, and replace a per-reference O(media-manifest-size) name scan with a precomputed ZIP-key map.
- Give extracted media files ZIP-key-derived unique names so two different folders containing the same basename cannot overwrite each other's media.
- Adaptive batch sizing is preserved but sampled once per committed batch rather than twice per card.
- Existing Flashcard screen structure already keeps the title, action board, SRS summary, deck header and filters fixed; only the deck list is in the main ScrollView. This contract is explicitly guarded.
- Preserved APKG batching, checkpoints, resume, cancellation, rollback, source replacement, card insert semantics and SRS behavior. No schema or architecture redesign.

Verification: overlay/source-contract checks execute during CI preparation. Android compile, unit/instrumented tests, release build, emulator smoke and physical-device before/after import timing remain pending. No speedup percentage is claimed without a benchmark.
""")

assert "statement.executeInsert()" in db and "statement.clearBindings()" in db
assert "importCardInsertThread: Thread? = null" in db
assert "ownerThread === currentThread" in db
apkg = apkg_path.read_text()
db = db_path.read_text()
assert "importCardInsertStatement?.close()" in db
assert "flash.setDeckCount(currentDeckId,currentPosition)" in apkg
assert "MEDIA_ATTRIBUTE_PATTERN" in apkg and "MEDIA_CSS_URL_PATTERN" in apkg
assert "originalNameByKey[key]" in apkg
assert "apkgMediaOutputName(key,name)" in apkg
assert "decodeApkgMediaReference(ref)" in apkg
assert "CONDITIONAL_TEMPLATE_PATTERN" in apkg and "CLOZE_VALUE_PATTERN" in apkg
assert "checkCancelled(control)\n                                checkActiveSession(state,sessionId)" not in apkg
assert "synchronized(SESSION_LOCK)" in apkg
assert "if (!isApkgSessionCurrent(activeSessionId,sessionId)) throw ImportCancelled()" in apkg
assert "checkActiveSession(state,sessionId)" in apkg and '"VALIDATED"' in apkg and '"IMPORTING"' in apkg
assert "private val SESSION_LOCK = Any()" in apkg
assert "isApkgSessionCurrent(activeSessionId,sessionId)" in apkg
assert "if(transactionOpen) synchronized(SESSION_LOCK)" in apkg
assert "flash.setSetting(\"apkg_import_checkpoint\"" in apkg
assert "effectiveResumeCards" in apkg
assert "activeSessionId = null" in apkg
assert "flash.deleteSource(sourceName)" in apkg
assert 'flash.setSetting("apkg_import_checkpoint","")' in apkg
worker = worker_path.read_text()
assert "ApkgProgressThrottle" in worker
assert "SystemClock.elapsedRealtime()" in worker
assert "var batchLimit = currentBatchLimit()" in apkg and "batchLimit = currentBatchLimit()" in apkg
assert "if(batch>=batchLimit){" in apkg
print("PASS: v8.3.715 import and Flashcard UI source contracts.")
