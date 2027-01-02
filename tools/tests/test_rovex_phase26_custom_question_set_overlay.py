#!/usr/bin/env python3
"""Fail-closed Phase 26 source and architecture contract checks."""
from __future__ import annotations
import base64,gzip,hashlib,re,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
SHA="38c4c87a499a0bdeb1f9feb34129ddcdb5a517dcd009046fd2d0c9dec1d59c4d"
RUNTIME_SHA="15011d47202f548cb8dc78dfcc80465b619280f23a10cd26c9bfc06ca76fc2f4"
def check(ok,msg):
    if not ok: raise SystemExit("FAIL Phase26: "+msg)
def main():
    check(len(sys.argv)==2,"usage: Phase26 test <project-root>")
    p=Path(sys.argv[1]).resolve(); base=p/"app/src/main/java/com/localqbank/library"
    read=lambda n:(base/n).read_text(encoding="utf-8")
    src=read("MiniCpmCustomQuestionSet.kt"); ui=read("MiniCpmCustomQuestionSetActivity.kt")
    controller=read("MiniCpmInferenceController.kt")
    library=read("MainQBankLibraryActivity.kt"); writer=read("QBankImportWriter.kt")
    manifest=(p/"app/src/main/AndroidManifest.xml").read_text(encoding="utf-8")
    gradle=(p/"app/build.gradle.kts").read_text(encoding="utf-8")
    check("runtime.generate(prompt)" in ui and "MiniCpmInferenceController" in ui,"must use independent MiniCPM controller")
    check("pendingRequests" in controller and "failPendingRequests" in controller,"Binder death must terminate outstanding request flows")
    check("onBindingDied" in controller and "onNullBinding" in controller and "connectionGeneration" in controller and "withTimeout(15_000L)" in controller,"stale/null binding recovery, generation fencing and bounded bind timeout are required")
    check("MiniCPM inference process disconnected" in controller and "MiniCpmPendingRequest" in controller,"process-death failures must be explicit and exactly-once")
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
    current_code = re.search(r"versionCode\\s*=\\s*(\\d+)", gradle)
    current_release = bool(current_code and int(current_code.group(1)) >= 842 and 'versionName = "8.3.762"' in gradle)
    phase26_version = "versionCode = 838" in gradle and 'versionName = "8.3.752"' in gradle
    phase30_downstream = "versionCode = 839" in gradle and 'versionName = "8.3.753"' in gradle
    check(phase26_version or phase30_downstream or current_release,
          "version must be Phase 26, validated Phase 30 downstream, or the current monotonic release")
    expected_code = "838" if phase26_version else ("839" if phase30_downstream else None)
    expected_name = r'versionName = \\"8.3.762\\"'
    for contract_name, label in (
        ("RovexPhase22HomeAndStudyToolsContractTest.kt", "Phase22"),
        ("RovexQBankExplorerAndInteractiveGraphContractTest.kt", "QBank"),
    ):
        contract = (p/"app/src/test/java/com/localqbank/library"/contract_name).read_text(encoding="utf-8")
        if current_release:
            check("Rovex versionCode must not regress below the current source baseline" in contract and expected_name in contract,
                  label+" monotonic version contract stale")
        else:
            check(f"versionCode = {expected_code}" in contract, label+" version contract stale")
    check("generatedSetCommitsAsIndependentSourceAndPreservesImportedSource" in (p/"app/src/androidTest/java/com/localqbank/library/MiniCpmCustomQuestionSetPersistenceInstrumentedTest.kt").read_text(encoding="utf-8"),"persistence instrumentation missing")
    check("?: error(" in (p/"app/src/androidTest/java/com/localqbank/library/MiniCpmCustomQuestionSetPersistenceInstrumentedTest.kt").read_text(encoding="utf-8"),"instrumentation assertion typing regression")
    check("rejectsWrongOptionCountAndMultipleCorrectAnswers" in (p/"app/src/test/java/com/localqbank/library/MiniCpmCustomQuestionSetParserTest.kt").read_text(encoding="utf-8"),"parser negative tests missing")
    check("emitsTokensThenExactlyOneTerminalEventAndDropsLateCallbacks" in (p/"app/src/test/java/com/localqbank/library/MiniCpmPendingRequestTest.kt").read_text(encoding="utf-8"),"exactly-once pending-request lifecycle tests missing")
    check("NonCancellable + Dispatchers.IO" in ui and "invalidatePreview" in ui,"save commit and stale-preview lifecycle protections missing")
    for name,expected in [("phase26_custom_question_set.patch.b64",SHA),("phase26_runtime_fix.patch.b64",RUNTIME_SHA),("phase26_pending_request_test_type_fix.patch.b64","f65b5507c24b7bad12730073cda85686bc64abbade7f7a4552bd2ed660cefd95")]:
        encoded=(ROOT/".github/ci/payloads"/name).read_text(encoding="ascii").strip()
        patch=gzip.decompress(base64.b64decode(encoded,validate=True))
        check(hashlib.sha256(patch).hexdigest()==expected,"patch hash mismatch: "+name)
    print("PASS: Phase 26 custom question-set validation, persistence, MiniCPM IPC recovery and routing contracts")
if __name__=="__main__": main()
