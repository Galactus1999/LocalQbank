#!/usr/bin/env python3
"""Overlay contract and fail-closed regression checks for Phase 778."""
from __future__ import annotations
import importlib.util
import tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
OVERLAY = ROOT / ".github/ci/rovex_778_universal_qbank_hierarchy_overlay.py"
def load_overlay():
    spec = importlib.util.spec_from_file_location("phase778", OVERLAY)
    module = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(module)
    return module
def main() -> None:
    assert OVERLAY.is_file()
    overlay = load_overlay()
    with tempfile.TemporaryDirectory() as temp:
        project = Path(temp) / "project"
        parser = project / "app/src/main/java/com/localqbank/library/HtmlImportParser.kt"
        parser.parent.mkdir(parents=True)
        parser.write_text(
            "object HtmlImportParser {\n"
            "    fun walkStrictJson(value: Any, path: List<String>): List<ImportedTest> { OLD }\n"
            "    fun extractBalancedAny(s: String, start: Int): String? { TODO() }\n"
            "    fun dedupeImportedTests(input: List<ImportedTest>): List<ImportedTest> {\n"
            "        val key = \"\${t.title.trim().lowercase()}|\${t.questions.firstOrNull()?.text?.trim()?.lowercase()?.take(240) ?: \"\"}|\${t.questions.size}\"\n"
            "    }\n}\n",
            encoding="utf-8",
        )
        extractor = project / "app/src/main/java/com/localqbank/library/HtmlImportWebExtractor.kt"
        extractor.parent.mkdir(parents=True, exist_ok=True)
        extractor.write_text(overlay.WEB_OLD + "   if(qs.length)addTest(section,qs,'dom',doc);\n", encoding="utf-8")
        overlay.apply(project)
        first = parser.read_bytes()
        overlay.apply(project)
        assert parser.read_bytes() == first, "Phase 778 must be idempotent"
        source = parser.read_text(encoding="utf-8")
        assert "ROVEX_PHASE_778_UNIVERSAL_QBANK_HIERARCHY_V2" in source
        assert "p.dropLast(1)" in source
        assert "if (isQuestion(v)) return" in source
        assert "hierarchy" in source and "structural" in source and "nativeId" in source
        assert "contentFingerprint = digest.digest()" in source and "hasDirectQuestionArray" in source
        assert len(source.splitlines()) > 15, "native parser must retain physical Kotlin line boundaries"
        web = extractor.read_text(encoding="utf-8")
        assert "ROVEX_PHASE_778_WEB_FALLBACK_HIERARCHY_V2" in web
        assert "labels.slice(0,-1)" in web and "cleanPath" in web and "identity" in web
        assert "if(!qlike(x))walk(x,path,base,setId)" in web and "if(qlike(v))return" in web
        assert "addTest(section,qs,prefix||'',doc)" in web
        kt = project / "app/src/test/java/com/localqbank/library/UniversalQBankHierarchyRegressionTest.kt"
        assert kt.is_file()
        text = kt.read_text(encoding="utf-8")
        for case in ("nestedSubjectAndSetHierarchySurvivesAsPathAndOriginalSet",
                     "objectMapKeysBecomeHierarchyLabelsInsteadOfBeingDiscarded",
                     "flatQuestionArrayRemainsOneOriginalSetWithoutInventedParentPath",
                     "duplicateNamesInDifferentSubjectPathsAreNotCollapsed",
                     "samePathSetsWithSameFirstQuestionButDifferentLaterQuestionsRemainDistinct", "nestedQuestionObjectsDoNotCreateSyntheticSubTests", "explicitNativePathIsRetainedAndMixedSetIsNeverSplit"):
            assert case in text
        # Exercise the third source layout observed in the real CI source ZIP.
        legacy_project = Path(temp) / "legacy-project"
        legacy_parser = legacy_project / "app/src/main/java/com/localqbank/library/HtmlImportParser.kt"
        legacy_parser.parent.mkdir(parents=True)
        legacy_parser.write_text(
            "object HtmlImportParser {\n"
            "    fun walkStrictJson(value: Any, path: List<String>): List<ImportedTest> { OLD }\n"
            "    fun extractBalancedAny(s: String, start: Int): String? { TODO() }\n"
            "    fun dedupeImportedTests(input: List<ImportedTest>): List<ImportedTest> {\n"
            "        val key = t.title.trim().lowercase() + t.questions.size\n"
            "        if (seenTest.add(key)) result.add(t)\n"
            "    }\n}\n",
            encoding="utf-8",
        )
        legacy_extractor = legacy_project / "app/src/main/java/com/localqbank/library/HtmlImportWebExtractor.kt"
        legacy_extractor.parent.mkdir(parents=True, exist_ok=True)
        legacy_extractor.write_text(
            " let found=[],seenTests=new Set(),seenQuestions=new Set();\n"
            " function addTest(title,questions,path,base){\n"
            "   found.push({title:title,path:path||'',questions:questions});\n"
            " }\n"
            " function walk(v,path,base){ if(v==null)return; }\n"
            " function extractValue(v,path,base){try{walk(v,path,base)}catch(e){}}\n"
            " if(qs.length)addTest(section,qs,'dom',doc);\n",
            encoding="utf-8",
        )
        overlay.apply(legacy_project)
        legacy_web = legacy_extractor.read_text(encoding="utf-8")
        assert "ROVEX_PHASE_778_WEB_FALLBACK_HIERARCHY_V2" in legacy_web
        assert "addTest(section,qs,prefix||'',doc)" in legacy_web
        assert "\\n function extractValue" not in legacy_web, "legacy WebView splice must insert a real line break"
        legacy_parser_source = legacy_parser.read_text(encoding="utf-8")
        assert "val normalizedPath = t.path.orEmpty()" in legacy_parser_source
        assert "if (seenTest.add(key)) result.add(t)" in legacy_parser_source
        assert len(legacy_parser_source.splitlines()) > 15, "legacy dedupe fallback must not collapse Kotlin source into escaped one-line text"
        first_legacy = legacy_web
        overlay.apply(legacy_project)
        assert legacy_extractor.read_text(encoding="utf-8") == first_legacy, "Legacy WebView overlay must be idempotent"
    print("PASS: Phase 778 overlay patch, hierarchy-preservation contract and idempotence")
if __name__ == "__main__":
    main()
