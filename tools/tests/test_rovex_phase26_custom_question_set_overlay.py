#!/usr/bin/env python3
"""Fail-closed Phase 26 source and architecture contract checks."""
from __future__ import annotations
import base64,gzip,hashlib,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
SHA="38c4c87a499a0bdeb1f9feb34129ddcdb5a517dcd009046fd2d0c9dec1d59c4d"
def check(ok,msg):
    if not ok: raise SystemExit("FAIL Phase26: "+msg)
def main():
    check(len(sys.argv)==2,"usage: Phase26 test <project-root>")
    p=Path(sys.argv[1]).resolve(); base=p/"app/src/main/java/com/localqbank/library"
    read=lambda n:(base/n).read_text(encoding="utf-8")
    src=read("MiniCpmCustomQuestionSet.kt"); ui=read("MiniCpmCustomQuestionSetActivity.kt")
    library=read("MainQBankLibraryActivity.kt"); writer=read("QBankImportWriter.kt")
    manifest=(p/"app/src/main/AndroidManifest.xml").read_text(encoding="utf-8")
    gradle=(p/"app/build.gradle.kts").read_text(encoding="utf-8")
    check("runtime.generate(prompt)" in ui and "MiniCpmInferenceController" in ui,"must use independent MiniCPM controller")
    check("for (index in 0 until count)" in ui and "buildQuestionPrompt" in ui,"generate one question per bounded 256-token inference")
    check("withTimeout(180_000L)" in ui and "No partial set was saved" in ui,"timeout and no-partial-save behavior missing")
    check("sourceOptions.length() == 4" in src and "correctCount == 1" in src,"strict four-option single-answer validation missing")
    check("Duplicate answer options" in src and "Duplicate question stems" in src,"duplicate checks missing")
    check("expectedCount in 1..10" in src and "questions.size == expectedCount" in src,"bounded complete set validation missing")
    check("rvx-uri-custom-$id" in src and 'provider = "Custom • MiniCPM"' in src,"independent source identity missing")
    check("db.importBundle(" in src and "QBankDb(context.applicationContext)" in src,"must use authoritative QBank writer")
    check("CREATE TABLE" not in src and "SQLiteOpenHelper" not in src,"parallel question database prohibited")
    check("TestListActivity::class.java" in ui and 'putExtra("sourceId", saved.sourceId)' in ui,"must open through existing quiz navigation")
    check("＋ CREATE CUSTOM QUESTION SET" in library and "MiniCpmCustomQuestionSetActivity" in library,"QBank library entry missing")
    check('android:name=".MiniCpmCustomQuestionSetActivity"' in manifest and 'android:exported="false"' in manifest,"Activity registration missing or exported")
    check("val batchLimit = if (totalQuestions <= 500) totalQuestions else 250" in writer,"writer transaction bound changed")
    check("versionCode = 838" in gradle and 'versionName = "8.3.752"' in gradle,"version did not advance")
    check("versionCode = 838" in (p/"app/src/test/java/com/localqbank/library/RovexPhase22HomeAndStudyToolsContractTest.kt").read_text(),"Phase22 version contract stale")
    check("versionCode = 838" in (p/"app/src/test/java/com/localqbank/library/RovexQBankExplorerAndInteractiveGraphContractTest.kt").read_text(),"QBank version contract stale")
    check("generatedSetCommitsAsIndependentSourceAndPreservesImportedSource" in (p/"app/src/androidTest/java/com/localqbank/library/MiniCpmCustomQuestionSetPersistenceInstrumentedTest.kt").read_text(),"persistence instrumentation missing")
    check("rejectsWrongOptionCountAndMultipleCorrectAnswers" in (p/"app/src/test/java/com/localqbank/library/MiniCpmCustomQuestionSetParserTest.kt").read_text(),"parser negative tests missing")
    payload=(ROOT/".github/ci/payloads/phase26_custom_question_set.patch.b64").read_text().strip()
    patch=gzip.decompress(base64.b64decode(payload,validate=True))
    check(hashlib.sha256(patch).hexdigest()==SHA,"patch hash mismatch")
    print("PASS: Phase 26 custom question-set validation, persistence, routing and version contracts")
if __name__=="__main__": main()
