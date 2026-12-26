#!/usr/bin/env python3
"""Phase 778: preserve source-native hierarchy and test-set identity during QBank import."""
from __future__ import annotations
import sys
from pathlib import Path
MARKER = "ROVEX_PHASE_778_UNIVERSAL_QBANK_HIERARCHY_V2"
REGISTRY = r'''package com.localqbank.library

/** Content-first format sniffing. Extensions are hints, never the sole authority. */
internal object UniversalImportAdapterRegistry {
    enum class Format { HTML, JSON, ZIP, APKG, PDF, EPUB, XML, GIFT, UNKNOWN }
    data class Detection(val format: Format, val provider: String, val strategy: String, val confidence: Int)

    fun detect(fileName: String, prefix: String): Detection {
        val name = fileName.substringAfterLast('/').lowercase()
        val clean = prefix.removePrefix("\uFEFF").trimStart()
        val zipMagic = prefix.startsWith("PK\u0003\u0004") || prefix.startsWith("PK\u0005\u0006") || prefix.startsWith("PK\u0007\u0008")
        val format = when {
            prefix.startsWith("%PDF-") -> Format.PDF
            zipMagic && name.endsWith(".apkg") -> Format.APKG
            zipMagic && name.endsWith(".epub") -> Format.EPUB
            zipMagic -> Format.ZIP
            name.endsWith(".apkg") -> Format.APKG
            name.endsWith(".epub") -> Format.EPUB
            clean.startsWith("{") || clean.startsWith("[") -> Format.JSON
            clean.startsWith("<?xml", true) || Regex("^<(?:quiz|question|assessment|tests|qbank)\\b", RegexOption.IGNORE_CASE).containsMatchIn(clean) -> Format.XML
            name.endsWith(".gift") || clean.startsWith("$" + "CATEGORY:") || Regex("(?s)^\\s*::[^:]+::").containsMatchIn(clean) -> Format.GIFT
            clean.startsWith("<!doctype html", true) || clean.startsWith("<html", true) || clean.startsWith("<head", true) || clean.startsWith("<body", true) -> Format.HTML
            name.endsWith(".pdf") -> Format.PDF
            name.endsWith(".zip") -> Format.ZIP
            name.endsWith(".json") -> Format.JSON
            name.endsWith(".xml") -> Format.XML
            name.endsWith(".html") || name.endsWith(".htm") -> Format.HTML
            else -> Format.UNKNOWN
        }
        val sample = clean.take(512 * 1024).lowercase()
        val provider = when {
            containsAny(name, sample, "marrow") -> "Marrow"
            containsAny(name, sample, "doctutorials", "doc tutorials", "doctutorial") -> "DocTutorials"
            containsAny(name, sample, "prepladder", "prep ladder") -> "PrepLadder"
            containsAny(name, sample, "dams") -> "DAMS"
            containsAny(name, sample, "cerebellum") -> "Cerebellum"
            containsAny(name, sample, "dbmci", "dnb") -> "DBMCI"
            containsAny(name, sample, "egurukul", "e-gurukul") -> "eGurukul"
            else -> "Imported"
        }
        val strategy = when (format) {
            Format.HTML -> "static HTML/embedded-data adapter; sanitized DOM fallback"
            Format.JSON -> "standalone JSON structural adapter"
            Format.ZIP -> "bounded archive adapter required"
            Format.APKG -> "flashcard package; route to Flashcards, not QBank"
            Format.PDF -> "PDF text/OCR adapter required"
            Format.EPUB -> "EPUB spine/content adapter required"
            Format.XML -> "XML adapter required; preserve only explicit test boundaries"
            Format.GIFT -> "GIFT adapter required; do not infer test boundaries"
            Format.UNKNOWN -> "unsupported or unrecognized file signature"
        }
        return Detection(format, provider, strategy, if (provider != "Imported") 95 else if (format != Format.UNKNOWN) 90 else 20)
    }

    private fun containsAny(name: String, sample: String, vararg signatures: String): Boolean =
        signatures.any { name.contains(it) || sample.contains(it) }
}
'''
PARSER_JSON = """    /** Parse a standalone RFC 8259 JSON export without vendor-specific field names. */
    fun parseStandaloneJson(json: String, baseUri: String? = null): List<ImportedTest> {
        val payload = json.removePrefix("\\uFEFF").trim()
        require(payload.isNotEmpty()) { "The JSON document is empty" }
        val root = org.json.JSONTokener(payload).nextValue()
        require(root is org.json.JSONObject || root is org.json.JSONArray) { "The JSON root must be an object or array containing source-native test sets" }
        val parsed = dedupeImportedTests(walkStrictJson(root, emptyList()))
        val base = baseUri?.takeIf { it.isNotBlank() } ?: return parsed
        return parsed.map { test -> test.copy(questions = test.questions.map { resolveQuestionMedia(it, base) }) }
    }
"""
WALK = r'''    fun walkStrictJson(value: Any, path: List<String>): List<ImportedTest> {
        val out = mutableListOf<ImportedTest>()
        fun clean(v: String?) = v?.replace(Regex("\\s+"), " ")?.trim()?.takeIf { it.isNotBlank() } ?: "Imported Section"
        fun appendPath(target: MutableList<String>, raw: String) {
            raw.split(Regex("[/\\\\|›>]+")).map { it.replace(Regex("\\s+"), " ").trim() }
                .filter { it.isNotBlank() }.forEach { label ->
                    if (target.lastOrNull()?.equals(label, true) != true) target.add(label)
                }
        }
        fun isQuestion(o: org.json.JSONObject): Boolean {
            val stem = listOf("text", "question", "stem", "question_text", "questionText", "raw_text", "question_body", "questionBody", "question_html", "questionHtml", "stem_html", "que", "que_text", "question_title").any { o.has(it) && !o.isNull(it) }
            val data = listOf("options", "choices", "answers", "option_list", "optionList", "answer_options", "answerOptions", "option_data", "optionData", "answer", "ans", "correct_answer", "correctAnswer", "explanation", "solution", "expl").any { o.has(it) && !o.isNull(it) }
            return stem && data
        }
        val hierarchy = listOf("subject", "specialty", "speciality", "group", "course", "discipline", "module", "lesson", "section", "chapter", "category", "topic", "folder", "folder_name", "folderName")
        val paths = listOf("path", "category_path", "categoryPath", "folder_path", "folderPath", "hierarchy")
        val titles = listOf("title", "name", "test_title", "testTitle", "test_name", "testName", "paper_title", "paperTitle", "paper_name", "paperName")
        val structural = setOf("questions", "question", "items", "options", "choices", "answers", "tests", "test_list", "testlist", "papers", "results", "rows", "data", "payload", "records", "children", "sections", "subjects", "courses", "groups", "chapters", "topics", "lessons", "modules", "assessments", "quizzes", "exams")
        fun scalar(o: org.json.JSONObject, key: String): String? = when (val value = o.opt(key)) {
            is String -> value.trim().takeIf { it.isNotBlank() && it != "null" }
            is Number -> value.toString()
            else -> null
        }
        val setIdKeys = listOf("test_id", "testId", "assessment_id", "assessmentId", "paper_id", "paperId", "quiz_id", "quizId", "id", "_id")
        fun hasDirectQuestionArray(o: org.json.JSONObject): Boolean {
            val keys = o.keys()
            while (keys.hasNext()) {
                val value = o.opt(keys.next()) as? org.json.JSONArray ?: continue
                if ((0 until value.length()).any { value.optJSONObject(it)?.let(::isQuestion) == true }) return true
            }
            return false
        }
        fun walk(v: Any?, p: List<String>, inheritedSetId: String?) {
            when (v) {
                is org.json.JSONArray -> {
                    val questions = (0 until v.length()).mapNotNull { v.opt(it) as? org.json.JSONObject }.filter(::isQuestion)
                    if (questions.isNotEmpty()) {
                        val inherited = p.dropLast(1).joinToString(" / ")
                        val test = org.json.JSONObject().put("title", clean(p.lastOrNull()))
                            .put("questions", org.json.JSONArray().also { a -> questions.forEach { a.put(it) } })
                        if (inherited.isNotBlank()) test.put("path", inherited)
                        inheritedSetId?.takeIf { it.isNotBlank() }?.let { test.put("id", it) }
                        out.addAll(parseTests(org.json.JSONArray().put(test)))
                    }
                    for (i in 0 until v.length()) {
                        val item = v.opt(i)
                        if (item !is org.json.JSONObject || !isQuestion(item)) walk(item, p, inheritedSetId)
                    }
                }
                is org.json.JSONObject -> {
                    if (isQuestion(v)) return
                    val next = p.toMutableList()
                    val ownSetId = if (hasDirectQuestionArray(v)) setIdKeys.firstNotNullOfOrNull { scalar(v, it) } ?: inheritedSetId else inheritedSetId
                    paths.forEach { scalar(v, it)?.let { value -> appendPath(next, value) } }
                    hierarchy.forEach { scalar(v, it)?.let { value -> appendPath(next, value) } }
                    titles.firstNotNullOfOrNull { scalar(v, it) }?.let { appendPath(next, it) }
                    val keys = v.keys()
                    while (keys.hasNext()) {
                        val key = keys.next()
                        if (key.lowercase() in setOf("options", "choices", "answers", "option_list", "optionlist")) continue
                        val child = v.opt(key)
                        val k = key.lowercase()
                        val isLabelKey = (child is org.json.JSONObject || child is org.json.JSONArray) &&
                            k !in structural && !k.endsWith("_id") && k != "id" &&
                            k !in titles.map { it.lowercase() }.toSet() &&
                            k !in hierarchy.map { it.lowercase() }.toSet() &&
                            k !in paths.map { it.lowercase() }.toSet()
                        val childPath = if (isLabelKey) next.toMutableList().also { appendPath(it, key) } else next
                        walk(child, childPath, ownSetId)
                    }
                }
            }
        }
        walk(value, path, null)
        return out
    }
'''
KOTLIN_TEST = r'''package com.localqbank.library
import org.json.JSONArray
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
class UniversalQBankHierarchyRegressionTest {
    private fun q(id: String, stem: String = "Which statement is correct?") = JSONObject()
        .put("id", id).put("question", stem)
        .put("options", JSONArray().put("Option A").put("Option B"))
        .put("correct_answer", "A")
    @Test fun nestedSubjectAndSetHierarchySurvivesAsPathAndOriginalSet() {
        val input = JSONObject().put("title", "Offline Export").put("subjects", JSONArray().put(
            JSONObject().put("subject", "Medicine").put("sections", JSONArray().put(
                JSONObject().put("section", "Cardiology").put("tests", JSONArray().put(
                    JSONObject().put("id", "set-123").put("title", "Cardiology Test 1").put("questions", JSONArray().put(q("q1")).put(q("q2")))
                ))
            ))
        ))
        val tests = HtmlImportParser.walkStrictJson(input, listOf("Offline Export"))
        assertEquals(1, tests.size)
        assertEquals("Cardiology Test 1", tests.single().title)
        assertEquals("set-123", tests.single().originalId)
        assertEquals("Offline Export / Medicine / Cardiology", tests.single().path)
        assertEquals(2, tests.single().questions.size)
    }
    @Test fun objectMapKeysBecomeHierarchyLabelsInsteadOfBeingDiscarded() {
        val input = JSONObject().put("Offline Export", JSONObject().put("Cardiology", JSONObject().put(
            "Mock Test", JSONObject().put("questions", JSONArray().put(q("q1")))
        )))
        val tests = HtmlImportParser.walkStrictJson(input, listOf("Offline Export"))
        assertEquals(1, tests.size)
        assertEquals("Mock Test", tests.single().title)
        assertTrue(tests.single().path.orEmpty().contains("Cardiology"))
    }
    @Test fun flatQuestionArrayRemainsOneOriginalSetWithoutInventedParentPath() {
        val tests = HtmlImportParser.walkStrictJson(JSONArray().put(q("q1")).put(q("q2")), listOf("Original Test"))
        assertEquals(1, tests.size)
        assertEquals("Original Test", tests.single().title)
        assertTrue(tests.single().path.isNullOrBlank())
        assertEquals(2, tests.single().questions.size)
    }
    @Test fun duplicateNamesInDifferentSubjectPathsAreNotCollapsed() {
        val first = ImportedTest("a", "Mock Test", "Medicine / Cardiology", 0.0, 0, 0.0, listOf(
            ImportedQuestion("q1", "Same stem", null, "A", null, null, null, null,
                listOf(ImportedOption("A", "one", true), ImportedOption("B", "two", false)), emptyList(), emptyList())
        ))
        val second = first.copy(originalId = "b", path = "Surgery / General Surgery")
        val duplicate = first.copy(originalId = "a")
        val result = HtmlImportParser.dedupeImportedTests(listOf(first, second, duplicate))
        assertEquals(2, result.size)
    }
    @Test fun samePathSetsWithSameFirstQuestionButDifferentLaterQuestionsRemainDistinct() {
        val firstQuestion = ImportedQuestion("q1", "First stem", null, "A", null, null, null, null,
            listOf(ImportedOption("A", "one", true), ImportedOption("B", "two", false)), emptyList(), emptyList())
        val secondA = firstQuestion.copy(sourceId = "q2", text = "Second stem A")
        val secondB = firstQuestion.copy(sourceId = "q3", text = "Second stem B")
        val first = ImportedTest(null, "Mock Test", "Medicine / Cardiology", 0.0, 0, 0.0, listOf(firstQuestion, secondA))
        val second = first.copy(questions = listOf(firstQuestion, secondB))
        val duplicate = first.copy()
        val result = HtmlImportParser.dedupeImportedTests(listOf(first, second, duplicate))
        assertEquals(2, result.size)
    }

    @Test fun nestedQuestionObjectsDoNotCreateSyntheticSubTests() {
        val nested = q("nested", "A related but separately embedded question")
        val outer = q("outer").put("related_questions", JSONArray().put(nested))
        val tests = HtmlImportParser.walkStrictJson(
            JSONObject().put("title", "Original Test").put("questions", JSONArray().put(outer)),
            listOf("Original Test")
        )
        assertEquals(1, tests.size)
        assertEquals("Original Test", tests.single().title)
        assertEquals(1, tests.single().questions.size)
    }

    @Test fun explicitNativePathIsRetainedAndMixedSetIsNeverSplit() {
        val mixed = JSONObject().put("title", "Grand Test").put("path", "NEET PG / Mixed Tests")
            .put("questions", JSONArray().put(q("q1", "Cardiology question")).put(q("q2", "Anatomy question")))
        val tests = HtmlImportParser.parseTests(JSONArray().put(mixed))
        assertEquals(1, tests.size)
        assertEquals("NEET PG / Mixed Tests", tests.single().path)
        assertEquals(2, tests.single().questions.size)
    }
}
'''

WEB_MARKER = "ROVEX_PHASE_778_WEB_FALLBACK_HIERARCHY_V2"
WEB_OLD = r''' let found=[],seenTests=new Set(),seenQuestions=new Set();
 function addTest(title,questions,path,base){
   let cleanTitle=(title||'Imported Section').trim().replace(/\s+/g,' ').slice(0,150)||'Imported Section';
   let qs=[];
   questions.forEach(q0=>{let q=normQ(q0,base);if(!q.text.trim()||q.options.length<2)return;let key=q.id?('id:'+cleanTitle+'|'+String(q.id)):('txt:'+cleanTitle+'|'+q.text.trim().toLowerCase().slice(0,500));if(seenQuestions.has(key))return;seenQuestions.add(key);qs.push(q)});
   if(!qs.length)return;
   let key=cleanTitle+'|'+qs.map(x=>x.id||x.text).join('|').slice(0,400);if(seenTests.has(key))return;seenTests.add(key);found.push({title:cleanTitle,path:path||'',questions:qs});
 }
 function walk(v,path,base,setId){
   if(v==null)return;
   if(Array.isArray(v)){let qs=v.filter(qlike);if(qs.length)addTest(path.filter(Boolean).slice(-1)[0]||'Imported Section',qs,'',base);v.forEach(x=>walk(x,path,base));return}
   if(typeof v==='object'){
     let title=v.title??v.name??v.subject??v.lesson??v.section??v.chapter??null;let next=title?[...path,String(title)]:path;
     Object.keys(v).forEach(k=>{if(!['options','choices','answers','option_list','optionList'].includes(k))walk(v[k],next,base)})
   }
 }
'''
WEB_NEW = r''' // ROVEX_PHASE_778_WEB_FALLBACK_HIERARCHY_V2
 let found=[],seenTests=new Set(),seenQuestions=new Set();
 function addTest(title,questions,path,base,nativeId){
   let cleanTitle=(title||'Imported Section').trim().replace(/\s+/g,' ').slice(0,150)||'Imported Section';
   let cleanPath=(path||'').trim().replace(/\s+/g,' ');
   let identity=cleanTitle+'|'+cleanPath.toLowerCase().replace(/\s*\/\s*/g,'/');
   let qs=[];
   questions.forEach(q0=>{let q=normQ(q0,base);if(!q.text.trim()||q.options.length<2)return;let key=q.id?('id:'+identity+'|'+String(q.id)):('txt:'+identity+'|'+q.text.trim().toLowerCase().slice(0,500));if(seenQuestions.has(key))return;seenQuestions.add(key);qs.push(q)});
   if(!qs.length)return;
   let h1=2166136261>>>0,h2=2246822519>>>0;
   function feed(v){let x=String(v==null?'':v);for(let i=0;i<x.length;i++){let c=x.charCodeAt(i);h1=Math.imul(h1^c,16777619)>>>0;h2=Math.imul(h2^c,3266489917)>>>0}}
   qs.forEach(q=>{feed(q.id);feed(q.text);feed(q.correct_answer);feed(q.explanation);(q.options||[]).forEach(o=>{feed(o.label);feed(o.text);feed(o.correct)});(q.question_images||[]).forEach(feed);(q.explanation_images||[]).forEach(feed)});
   let fingerprint=h1.toString(16)+h2.toString(16);
   let key=identity+'|'+(nativeId?'id:'+String(nativeId):'sha:'+fingerprint);
   if(seenTests.has(key))return;seenTests.add(key);let result={title:cleanTitle,path:cleanPath,questions:qs};if(nativeId!=null&&String(nativeId).trim())result.id=String(nativeId);found.push(result);
 }
 let hierarchyKeys=['subject','specialty','speciality','group','course','discipline','module','lesson','section','chapter','category','topic','folder','folder_name','folderName'];
 let pathKeys=['path','category_path','categoryPath','folder_path','folderPath','hierarchy'];
 let titleKeys=['title','name','test_title','testTitle','test_name','testName','paper_title','paperTitle','paper_name','paperName'];
 let structuralKeys=new Set(['questions','question','items','options','choices','answers','tests','test_list','testlist','papers','results','rows','data','payload','records','children','sections','subjects','courses','groups','chapters','topics','lessons','modules','assessments','quizzes','exams']);
 function appendPath(target,value){String(value).split(/[\/\\|›>]+/).map(x=>x.trim()).filter(Boolean).forEach(x=>{if(target[target.length-1]?.toLowerCase()!==x.toLowerCase())target.push(x)})}
 function walk(v,path,base,setId){
   if(v==null)return;
   if(Array.isArray(v)){
     let qs=v.filter(qlike);
     if(qs.length){let labels=path.filter(Boolean);let title=labels[labels.length-1]||'Imported Section';let inherited=labels.slice(0,-1).join(' / ');addTest(title,qs,inherited,base,setId)}
     v.forEach(x=>{if(!qlike(x))walk(x,path,base,setId)});return;
   }
   if(typeof v==='object'){
     if(qlike(v))return;
     let next=path.slice();
     pathKeys.forEach(k=>{if(typeof v[k]==='string')appendPath(next,v[k])});
     hierarchyKeys.forEach(k=>{if(typeof v[k]==='string')appendPath(next,v[k])});
     let directQuestionArray=Object.keys(v).some(k=>Array.isArray(v[k])&&v[k].some(qlike));
     let nativeSetId=directQuestionArray?(v.test_id??v.testId??v.assessment_id??v.assessmentId??v.paper_id??v.paperId??v.quiz_id??v.quizId??v.id??v._id??setId):setId;
     let title=titleKeys.map(k=>v[k]).find(x=>typeof x==='string'&&x.trim());
     if(title)appendPath(next,title);
     Object.keys(v).forEach(k=>{
       if(['options','choices','answers','option_list','optionList'].includes(k))return;
       let child=v[k],key=k.toLowerCase();
       let isLabel=(child&&typeof child==='object')&&!structuralKeys.has(key)&&!key.endsWith('_id')&&key!=='id'&&
         !titleKeys.map(x=>x.toLowerCase()).includes(key)&&!hierarchyKeys.map(x=>x.toLowerCase()).includes(key)&&!pathKeys.map(x=>x.toLowerCase()).includes(key);
       let childPath=isLabel?next.concat([k]):next;
       walk(child,childPath,base,nativeSetId);
     });
   }
 }
'''

DEDUPE = r'''            // Prefer source-native identity, scoped by hierarchy; retain a full-set fallback.
            val normalizedPath = t.path.orEmpty().trim().lowercase().replace(Regex("\\s*/\\s*"), "/")
            val nativeId = t.originalId.orEmpty().trim().lowercase()
            val digest = java.security.MessageDigest.getInstance("SHA-256")
            fun update(value: String?) {
                digest.update((value ?: "").toByteArray(Charsets.UTF_8))
                digest.update(0.toByte())
            }
            t.questions.forEach { q ->
                update(q.sourceId); update(q.text); update(q.rawText); update(q.correctAnswer)
                update(q.explanation); update(q.bot); update(q.video); update(q.audio)
                q.options.forEach { option -> update(option.label); update(option.text); update(option.correct.toString()) }
                q.questionImages.forEach(::update); q.explanationImages.forEach(::update)
            }
            val contentFingerprint = digest.digest().joinToString("") { (it.toInt() and 0xff).toString(16).padStart(2, '0') }
            val key = if (nativeId.isNotBlank()) normalizedPath + "|id:" + nativeId else
                normalizedPath + "|" + t.title.trim().lowercase() + "|" + contentFingerprint
'''
def replace_region(source: str, start: str, end: str, replacement: str) -> str:
    a = source.find(start)
    b = source.find(end, a + len(start)) if a >= 0 else -1
    if a < 0 or b < 0:
        raise RuntimeError("HtmlImportParser.walkStrictJson anchors not found; source drift requires review")
    return source[:a] + replacement + source[b:]

def apply(project: Path) -> None:
    parser = project / "app/src/main/java/com/localqbank/library/HtmlImportParser.kt"
    extractor = project / "app/src/main/java/com/localqbank/library/HtmlImportWebExtractor.kt"
    if not parser.is_file() or not extractor.is_file():
        raise RuntimeError("Phase 778 requires both native and WebView QBank import extractors")
    source = parser.read_text(encoding="utf-8")
    web_source = extractor.read_text(encoding="utf-8")
    registry = project / "app/src/main/java/com/localqbank/library/UniversalImportAdapterRegistry.kt"
    registry.write_text(REGISTRY, encoding="utf-8")
    if WEB_MARKER not in web_source:
        v1_marker = "// ROVEX_PHASE_778_WEB_FALLBACK_HIERARCHY_V1"
        if v1_marker in web_source:
            start = web_source.index(v1_marker)
            end = web_source.index(" function extractValue(", start)
            web_source = web_source[:start] + WEB_NEW + "\n" + web_source[end:]
        elif WEB_OLD in web_source:
            web_source = web_source.replace(WEB_OLD, WEB_NEW, 1)
        else:
            # The packaged source may contain the pre-V1 extractor: retain its
            # surrounding script and replace only the bounded traversal region.
            legacy_start = " let found=[],seenTests=new Set(),seenQuestions=new Set();"
            legacy_end = " function extractValue(v,path,base){"
            start = web_source.find(legacy_start)
            end = web_source.find(legacy_end, start + len(legacy_start)) if start >= 0 else -1
            if start < 0 or end < 0 or web_source.find(legacy_start, start + 1) >= 0:
                raise RuntimeError("Phase 778 WebView hierarchy anchor changed; refusing a broad patch")
            web_source = web_source[:start] + WEB_NEW + "\\n" + web_source[end:]
    # Preserve the enclosing iframe/srcdoc prefix in the legacy DOM fallback.
    legacy_dom_call = "if(qs.length)addTest(section,qs,'dom',doc);"
    if legacy_dom_call in web_source:
        web_source = web_source.replace(legacy_dom_call, "if(qs.length)addTest(section,qs,prefix||'',doc);", 1)
    extractor.write_text(web_source, encoding="utf-8")
    if MARKER not in source:
        source = replace_region(source,
            "    fun walkStrictJson(value: Any, path: List<String>): List<ImportedTest> {",
            "    fun extractBalancedAny(s: String, start: Int): String? {", WALK)
        anchor = "    fun dedupeImportedTests(input: List<ImportedTest>): List<ImportedTest> {"
        if source.count(anchor) != 1:
            raise RuntimeError("Phase 778 dedupe function anchor is not unique")
        source = source.replace(anchor, f"    // {MARKER}\n" + anchor, 1)
    if "fun parseStandaloneJson(json: String" not in source:
        json_anchor = "    fun walkStrictJson(value: Any, path: List<String>): List<ImportedTest> {"
        if json_anchor not in source:
            raise RuntimeError("standalone JSON parser insertion anchor changed")
        source = source.replace(json_anchor, PARSER_JSON + json_anchor, 1)
    if "val contentFingerprint = digest.digest()" not in source:
        start = source.find("            val normalizedPath =")
        end_marker = "            if (seenTest.add(key)) result.add(t)"
        end = source.find(end_marker, start)
        if start < 0 or end < 0:
            lines = source.splitlines()
            matches = [i for i, line in enumerate(lines) if line.lstrip().startswith("val key = ") and "t.title.trim().lowercase()" in line and "t.questions.size" in line]
            if len(matches) != 1:
                raise RuntimeError("Phase 778 full-set fingerprint anchor changed; parser dedupe structure requires manual review")
            indent = lines[matches[0]][:len(lines[matches[0]]) - len(lines[matches[0]].lstrip())]
            lines[matches[0]:matches[0] + 1] = [indent + line.lstrip() for line in DEDUPE.rstrip("\\n").splitlines()]
            source = "\\n".join(lines) + "\\n"
        else:
            source = source[:start] + DEDUPE + "\n" + end_marker + source[end + len(end_marker):]
    activity = project / "app/src/main/java/com/localqbank/library/HtmlImportActivity.kt"
    if activity.is_file():
        activity_source = activity.read_text(encoding="utf-8")
        activity_source = activity_source.replace('type = "text/html"', 'type = "*/*"')
        dispatch_anchor = '                setImportProgress(6, "Source hint: ${detection.provider} • ${detection.strategy}")\n\n                // Marrow/offline combined exports'
        dispatch = """                setImportProgress(6, "Source hint: ${detection.provider} • ${detection.strategy}")

                // Content-first dispatch prevents binary documents being decoded as HTML.
                when (detection.format) {
                    UniversalImportAdapterRegistry.Format.JSON -> {
                        if (actualSize > LARGE_FILE_LIMIT) throw IllegalArgumentException("Standalone JSON exceeds the safe 40 MB structural-parser limit.")
                        val tests = HtmlImportParser.parseStandaloneJson(readSmall(sourceUri, LARGE_FILE_LIMIT), uri.toString())
                        val questions = tests.sumOf { it.questions.size }
                        if (questions <= 0) throw IllegalArgumentException("No source-native QBank test sets with usable questions were found in this JSON.")
                        val count = commitBundle(importIdentity(uri), displayName(uri), detection.provider, tests)
                        runOnUiThread { if (!isFinishing && !isDestroyed) { setImportProgress(100, "Imported $count questions in ${tests.size} original set(s)"); index++ } }
                        return@enqueue
                    }
                    UniversalImportAdapterRegistry.Format.HTML -> Unit
                    UniversalImportAdapterRegistry.Format.APKG -> throw IllegalArgumentException("Anki .apkg is a flashcard package. Import it from Flashcards → Import .apkg.")
                    UniversalImportAdapterRegistry.Format.ZIP -> throw IllegalArgumentException("ZIP archives require a bounded archive adapter; this file was not parsed as HTML.")
                    UniversalImportAdapterRegistry.Format.PDF -> throw IllegalArgumentException("PDF requires a dedicated text/OCR adapter; no QBank database changes were made.")
                    UniversalImportAdapterRegistry.Format.EPUB -> throw IllegalArgumentException("EPUB requires a spine-aware document adapter; it is not treated as HTML.")
                    UniversalImportAdapterRegistry.Format.XML -> throw IllegalArgumentException("XML requires an adapter that preserves explicit source test-set boundaries; no synthetic test was created.")
                    UniversalImportAdapterRegistry.Format.GIFT -> throw IllegalArgumentException("GIFT requires a boundary-aware adapter; no synthetic test was created.")
                    UniversalImportAdapterRegistry.Format.UNKNOWN -> throw IllegalArgumentException("Unsupported or unrecognized file format. Select an HTML or JSON QBank export.")
                }

                // Marrow/offline combined exports"""
        if dispatch_anchor in activity_source:
            activity_source = activity_source.replace(dispatch_anchor, dispatch, 1)
        elif "Content-first dispatch prevents binary documents" not in activity_source:
            raise RuntimeError("activity format-dispatch anchor changed")
        activity.write_text(activity_source, encoding="utf-8")
    parser.write_text(source, encoding="utf-8")
    test_dir = project / "app/src/test/java/com/localqbank/library"
    test_dir.mkdir(parents=True, exist_ok=True)
    (test_dir / "UniversalQBankHierarchyRegressionTest.kt").write_text(KOTLIN_TEST, encoding="utf-8")
    if MARKER not in parser.read_text(encoding="utf-8") or WEB_MARKER not in extractor.read_text(encoding="utf-8"):
        raise RuntimeError("Phase 778 marker missing after patch")

def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("usage: rovex_778_universal_qbank_hierarchy_overlay.py PROJECT_DIR")
    project = Path(sys.argv[1]).resolve()
    if not project.is_dir():
        raise SystemExit(f"project directory does not exist: {project}")
    apply(project)
    print(f"PASS: Phase 778 universal QBank hierarchy preservation applied to {project}")
if __name__ == "__main__":
    main()
