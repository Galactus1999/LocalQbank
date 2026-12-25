#!/usr/bin/env python3
"""Phase 778: preserve source-native hierarchy and test-set identity during QBank import."""
from __future__ import annotations
import sys
from pathlib import Path
MARKER = "ROVEX_PHASE_778_UNIVERSAL_QBANK_HIERARCHY_V1"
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
        fun scalar(o: org.json.JSONObject, key: String): String? = (o.opt(key) as? String)?.trim()?.takeIf { it.isNotBlank() && it != "null" }
        fun walk(v: Any?, p: List<String>) {
            when (v) {
                is org.json.JSONArray -> {
                    val questions = (0 until v.length()).mapNotNull { v.opt(it) as? org.json.JSONObject }.filter(::isQuestion)
                    if (questions.isNotEmpty()) {
                        val inherited = p.drop(1).dropLast(1).joinToString(" / ")
                        val test = org.json.JSONObject().put("title", clean(p.lastOrNull()))
                            .put("questions", org.json.JSONArray().also { a -> questions.forEach(a::put) })
                        if (inherited.isNotBlank()) test.put("path", inherited)
                        out.addAll(parseTests(org.json.JSONArray().put(test)))
                    }
                    for (i in 0 until v.length()) walk(v.opt(i), p)
                }
                is org.json.JSONObject -> {
                    val next = p.toMutableList()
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
                        walk(child, childPath)
                    }
                }
            }
        }
        walk(value, path)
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
                    JSONObject().put("title", "Cardiology Test 1").put("questions", JSONArray().put(q("q1")).put(q("q2")))
                ))
            ))
        ))
        val tests = HtmlImportParser.walkStrictJson(input, listOf("Offline Export"))
        assertEquals(1, tests.size)
        assertEquals("Cardiology Test 1", tests.single().title)
        assertEquals("Medicine / Cardiology", tests.single().path)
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
DEDUPE = r'''            // Prefer source-native identity, scoped by hierarchy; retain a structural fallback.
            val normalizedPath = t.path.orEmpty().trim().lowercase().replace(Regex("\\s*/\\s*"), "/")
            val nativeId = t.originalId.orEmpty().trim().lowercase()
            val key = if (nativeId.isNotBlank()) normalizedPath + "|id:" + nativeId else
                normalizedPath + "|" + t.title.trim().lowercase() + "|" + (t.questions.firstOrNull()?.text?.trim()?.lowercase()?.take(240) ?: "") + "|" + t.questions.size
'''
def replace_region(source: str, start: str, end: str, replacement: str) -> str:
    a = source.find(start)
    b = source.find(end, a + len(start)) if a >= 0 else -1
    if a < 0 or b < 0:
        raise RuntimeError("HtmlImportParser.walkStrictJson anchors not found; source drift requires review")
    return source[:a] + replacement + source[b:]

def apply(project: Path) -> None:
    parser = project / "app/src/main/java/com/localqbank/library/HtmlImportParser.kt"
    if not parser.is_file():
        raise RuntimeError("Phase 778 requires HtmlImportParser.kt")
    source = parser.read_text(encoding="utf-8")
    if MARKER not in source:
        source = replace_region(source,
            "    fun walkStrictJson(value: Any, path: List<String>): List<ImportedTest> {",
            "    fun extractBalancedAny(s: String, start: Int): String? {", WALK)
        anchor = "    fun dedupeImportedTests(input: List<ImportedTest>): List<ImportedTest> {"
        if source.count(anchor) != 1:
            raise RuntimeError("Phase 778 dedupe function anchor is not unique")
        source = source.replace(anchor, f"    // {MARKER}\n" + anchor, 1)
    if "val nativeId = t.originalId.orEmpty()" not in source:
        lines = source.splitlines()
        matches = [i for i, line in enumerate(lines) if line.lstrip().startswith("val key = ") and "t.title.trim().lowercase()" in line and "t.questions.size" in line]
        if len(matches) != 1:
            raise RuntimeError(f"Phase 778 dedupe anchor changed; expected one line, found {len(matches)}")
        indent = lines[matches[0]][:len(lines[matches[0]]) - len(lines[matches[0]].lstrip())]
        lines[matches[0]:matches[0] + 1] = [indent + line.lstrip() for line in DEDUPE.rstrip("\n").splitlines()]
        source = "\n".join(lines) + "\n"
    parser.write_text(source, encoding="utf-8")
    test_dir = project / "app/src/test/java/com/localqbank/library"
    test_dir.mkdir(parents=True, exist_ok=True)
    (test_dir / "UniversalQBankHierarchyRegressionTest.kt").write_text(KOTLIN_TEST, encoding="utf-8")
    if MARKER not in parser.read_text(encoding="utf-8"):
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
