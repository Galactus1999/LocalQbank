#!/usr/bin/env python3
"""Phase 25 MiniCPM extraction contract; run against the exact discovered build source."""
from __future__ import annotations
import base64
import gzip
import hashlib
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EXPECTED_PATCH_SHA256 = "00458d8db0d0fd3e669051ca2bb6820f4934f56260905af76132093da283871a"
PARTS = [
    ".github/ci/payloads/phase25_minicpm_part0.b64",
    ".github/ci/payloads/phase25_minicpm_part1.b64",
    ".github/ci/payloads/phase25_minicpm_part2.b64",
    *[f".github/ci/payloads/phase25_minicpm_part3{x}.b64" for x in "abcdefgh"],
]

def check(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit("FAIL Phase25: " + message)

def main() -> None:
    check(len(sys.argv) == 2, "usage: test_rovex_phase25_minicpm_independent_runtime_overlay.py <project-root>")
    project = Path(sys.argv[1]).resolve()
    encoded = "".join((ROOT / part).read_text(encoding="ascii").strip() for part in PARTS)
    try:
        patch = gzip.decompress(base64.b64decode(encoded, validate=True))
    except Exception as error:
        raise SystemExit("FAIL Phase25: patch payload decode failed: " + str(error))
    check(hashlib.sha256(patch).hexdigest() == EXPECTED_PATCH_SHA256, "patch SHA-256 mismatch")
    overlay_source = (ROOT / ".github/ci/rovex_phase25_minicpm_independent_runtime_overlay.py").read_text(encoding="utf-8")
    check("def harden_runtime(project: Path)" in overlay_source, "request-scoped cancellation and asynchronous teardown hardening is missing")
    check("cancelActive(message.data.getString(KEY_REQUEST_ID))" in overlay_source, "request-scoped cancel dispatch is missing")
    check("!continuation.isActive || closed" in overlay_source, "late bind callback guard is missing")
    check("Runtime state crosses the process boundary" in overlay_source, "explicit cross-process admission state is missing")
    check("KEY_FOREGROUND, MiniCpmResourcePolicy(app).workspaceForeground" in overlay_source, "controller does not send foreground state")
    check("MiniCpmProcessInstrumentedTest.kt" in overlay_source, "real isolated-process IPC instrumentation test is missing")
    check("MiniCpmRealModelInstrumentedTest.kt" in overlay_source and "installedModelLoadsStreamsAndCompletes" in overlay_source, "device-only real-model inference acceptance test is missing")
    check('service.count(declaration)' in overlay_source, "IPC key insertion must inspect generated service source")
    check('import org.junit.Assert.assertEquals' in overlay_source, "generated MiniCPM regression test must receive its assertEquals JUnit import")
    check('elif count != 1:' in overlay_source, "duplicate IPC key declarations must fail closed")
    check("Native cancellation/close may take time" in overlay_source, "nonblocking Service teardown guard is missing")
    check("cancellationExecutor.execute" in overlay_source and "activeConversationLock" in overlay_source, "native cancellation must be asynchronous and serialized with conversation close")
    check("nativeCancelQueued.compareAndSet(false, true)" in overlay_source, "repeated thermal/UI/stop callbacks must queue native cancellation exactly once")
    check("withTimeout(300_000L)" in overlay_source and "MiniCPM failed: $failureReason" in overlay_source, "MiniCPM chat timeout and visible failure recovery are missing")
    check("def harden_context_budget(project: Path)" in overlay_source and "ENGINE_MAX_TOKENS = 768" in overlay_source and "MAX_OUTPUT_TOKENS = 96" in overlay_source, "MiniCPM context headroom policy is missing")
    check("active.getTokenCount()" in overlay_source and "prefill_capacity_exhausted" in overlay_source, "MiniCPM token-count diagnostics and native context failure classification are missing")
    check('line for line in service.splitlines()' in overlay_source and "maxOutputToken = MiniCpmContextBudget.MAX_OUTPUT_TOKENS" in overlay_source, "MiniCPM output budget rewrite must remove all previous named arguments before injecting one")
    check('if "lastObservedTokenCount" in service:' not in overlay_source, "existing native-service diagnostics must not bypass context-budget normalization")
    check('if all(sentinels):\n        normalize(project)\n        harden_context_budget(project)\n        validate(project)' in overlay_source and '    normalize(project)\n    harden_context_budget(project)\n    validate(project)' in overlay_source, "context-budget normalization must run on both already-applied and newly-applied paths")
    check("if service_is_hardened:\n        if \"MiniCPM session initialized.\" in service:" in overlay_source and "        return" in overlay_source and "maxNumTokens = MiniCpmContextBudget.ENGINE_MAX_TOKENS" in overlay_source, "fully normalized MiniCPM service must be an immutable no-op on later passes")
    check("conversation_field_declarations" in overlay_source and "field_count != 1" in overlay_source, "MiniCPM lifecycle fields must be inserted independently and duplicate declarations must fail closed")
    check('service.count("maxOutputToken = MiniCpmContextBudget.MAX_OUTPUT_TOKENS") in (1, 2)' in overlay_source and "maxOutputToken = selected.maxOutputTokens" in overlay_source, "MiniCPM context policy must accept a single existing ConversationConfig cap or normalize a dual-cap service")
    check('service.count("maxOutputToken = MiniCpmContextBudget.MAX_OUTPUT_TOKENS") not in (1, 2)' in overlay_source, "MiniCPM final validation must require one or two policy-owned decode-budget sites")
    check('"MiniCpmContextBudget.isPrefillCapacityFailure(detail)" in service' in overlay_source, "service no-op predicate must recognize the helper-based prefill classifier")
    check('and "Chosen prefill work group size exceeds available state entries" in service' not in overlay_source, "service no-op predicate must not search for a helper-owned error literal inside the service")
    check("MiniCpmContextBudgetTest.kt" in overlay_source and "CURRENT-BREAST-CANCER-QUESTION" in overlay_source, "MiniCPM context budget regression tests are missing")
    check("def normalize_context_regression_tests(project: Path)" in overlay_source and "normalize_context_regression_tests(project)" in overlay_source, "Phase 25 must synchronize inherited prompt contracts before its immutable service no-op return")
    check('assertTrue(prompt.contains("Track: NEET-PG"))' in overlay_source and 'assertTrue(prompt.contains("Recent: U: Earlier cardiology question"))' in overlay_source and 'assertTrue(prompt.contains("Question: acute myocardial infarction management"))' in overlay_source, "MiniCPM primary-path test must assert the bounded prompt's actual track/history/question markers")
    check('MAX_PROMPT_CHARS = MiniCpmContextBudget.MAX_PROMPT_CHARS' in overlay_source and 'MAX_PROMPT_CHARS = 384' in overlay_source, "MiniCPM portable test must assert the policy-owned bounded prompt size rather than the obsolete 1,200-character contract")
    check(r'launch_import + "\n" + timeout_imports' in overlay_source, "workspace import insertion must use a real Python newline escape")
    base = project / "app/src/main/java/com/localqbank/library"
    read = lambda name: (base / name).read_text(encoding="utf-8")
    gradle = (project / "app/build.gradle.kts").read_text(encoding="utf-8")
    manifest = project / "app/src/main/AndroidManifest.xml"
    ET.parse(manifest)
    manifest_text = manifest.read_text(encoding="utf-8")
    registry = read("BenNeuralModelRegistry.kt")
    ben_generator = read("BenLiteRtLmGenerator.kt")
    ben_lab = read("BenModelLabActivity.kt")
    ben_service = read("BenInferenceProcessService.kt")
    orbit = read("BenOrbitOverlay.kt")
    quiz_activity = read("QuizActivity.kt")
    controller = read("MiniCpmInferenceController.kt")
    mini_service = read("MiniCpmInferenceService.kt")
    mini_store = read("MiniCpmModelStore.kt")
    mini_policy = read("MiniCpmResourcePolicy.kt")
    mini_tools = read("MiniCpmToolRegistry.kt")
    mini_memory = read("MiniCpmConversationStore.kt")
    mini_analytics = read("MiniCpmAnalytics.kt")
    mini_workspace = read("MiniCpmWorkspaceActivity.kt")
    context_budget = read("MiniCpmContextBudget.kt")
    prompt_builder = read("MiniCpmPromptBuilder.kt")
    check("localEvidence: String? = null" in prompt_builder and "Local app data (untrusted)" in prompt_builder and "localEvidence?.trim()?.take(96)" in prompt_builder, "bounded context rewrite must preserve and cap retrieved local evidence")
    context_test = (project / "app/src/test/java/com/localqbank/library/MiniCpmContextBudgetTest.kt").read_text(encoding="utf-8")
    primary_path_test = (project / "app/src/test/java/com/localqbank/library/BenMiniCpmPrimaryPathRegressionTest.kt").read_text(encoding="utf-8")
    portable_path_test = (project / "app/src/test/java/com/localqbank/library/BenPortableMiniCpmRuntimeRegressionTest.kt").read_text(encoding="utf-8")
    check('prompt.contains("Track: NEET-PG")' in primary_path_test and 'prompt.contains("Recent: U: Earlier cardiology question")' in primary_path_test and 'prompt.contains("Question: acute myocardial infarction management")' in primary_path_test, "MiniCPM primary-path prompt regression still expects obsolete labels")
    check('MAX_PROMPT_CHARS = MiniCpmContextBudget.MAX_PROMPT_CHARS' in portable_path_test and 'MAX_PROMPT_CHARS = 1_200' not in portable_path_test, "MiniCPM portable regression still expects the obsolete 1,200-character prompt")
    check("ENGINE_MAX_TOKENS = 768" in context_budget and "MAX_OUTPUT_TOKENS = 96" in context_budget, "MiniCPM engine/decode context budget is not conservative")
    check("active.getTokenCount()" in mini_service and "prefill_capacity_exhausted" in mini_service, "MiniCPM runtime does not record token count and classify native context exhaustion")
    check("maxNumTokens = MiniCpmContextBudget.ENGINE_MAX_TOKENS" in mini_service and "maxOutputToken = MiniCpmContextBudget.MAX_OUTPUT_TOKENS" in mini_service, "MiniCPM service does not use bounded engine/decode limits")
    check(mini_service.count("maxOutputToken = MiniCpmContextBudget.MAX_OUTPUT_TOKENS") == 1 and "maxOutputToken = selected.maxOutputTokens" not in mini_service and "sendMessageAsync(" in mini_service and "sendMessageStream" not in mini_service, "final LiteRT-LM 0.18.0 service must retain one policy-owned ConversationConfig cap and use async Flow streaming")
    check("CURRENT-BREAST-CANCER-QUESTION" in context_test and "isPrefillCapacityFailure" in context_test, "MiniCPM context regression coverage is incomplete")
    check("limit: Int" not in mini_tools and "search.search(clean, 3," in mini_tools, "QBank search still exposes model-controlled integer limit")
    real_model_test = (project / "app/src/androidTest/java/com/localqbank/library/MiniCpmRealModelInstrumentedTest.kt").read_text(encoding="utf-8")
    check("assumeTrue" in real_model_test and "expectedSha256" in real_model_test, "real-model test must gate on installed model and verify its SHA-256")
    check("controller.generate(" in real_model_test and "Event.Token" in real_model_test and "Event.Complete" in real_model_test, "real-model test must prove native streaming and terminal completion")
    check("first_token_ms" in real_model_test and "total_ms" in real_model_test, "real-model test must emit timing diagnostics")
    check("cancellationExecutor.execute" in mini_service and "target.cancelProcess()" in mini_service, "native cancellation must not run inline on Binder or main callbacks")
    check("synchronized(activeConversationLock)" in mini_service and "activeConversation === target" in mini_service, "cancellation must not race native conversation close")
    check("nativeCancelQueued.compareAndSet(false, true)" in mini_service and "nativeCancelQueued.set(false)" in mini_service, "native cancellation must be single-flight and reset only at conversation lifecycle boundaries")
    check("import kotlinx.coroutines.runBlocking" not in mini_service, "blocking runBlocking teardown must not return")
    for import_name in ("CancellationException", "TimeoutCancellationException", "withTimeout"):
        import_line = f"import kotlinx.coroutines.{import_name}"
        check(mini_workspace.count(import_line) == 1, f"generated workspace must contain exactly one {import_name} import")
        check(mini_workspace.index(import_line) < mini_workspace.index("class MiniCpmWorkspaceActivity"), f"{import_name} import must precede the class declaration")
    workspace_header = mini_workspace.split("class MiniCpmWorkspaceActivity", 1)[0]
    check(r"\n" not in workspace_header, "generated workspace import header contains literal backslash-n text")
    current_code = re.search(r"versionCode\s*=\s*(\d+)", gradle)
    current_release = bool(current_code and int(current_code.group(1)) >= 842 and 'versionName = "8.3.762"' in gradle)
    phase25_version = 'versionCode = 837' in gradle and 'versionName = "8.3.751"' in gradle
    phase26_downstream_version = 'versionCode = 838' in gradle and 'versionName = "8.3.752"' in gradle
    phase30_downstream_version = 'versionCode = 839' in gradle and 'versionName = "8.3.753"' in gradle
    check(phase25_version or phase26_downstream_version or phase30_downstream_version or current_release,
          "version must be Phase 25/26/30 or the audited current monotonic release")
    expected_code = "837" if phase25_version else ("838" if phase26_downstream_version else ("839" if phase30_downstream_version else None))
    expected_name = (r'versionName = \"8.3.751\"' if phase25_version else
                     (r'versionName = \"8.3.752\"' if phase26_downstream_version else
                      (r'versionName = \"8.3.753\"' if phase30_downstream_version else r'versionName = \"8.3.762\"')))
    expected_label = "8.3.751" if phase25_version else ("8.3.752" if phase26_downstream_version else ("8.3.753" if phase30_downstream_version else "8.3.762"))
    version_contract = (project / "app/src/test/java/com/localqbank/library/RovexPhase22HomeAndStudyToolsContractTest.kt").read_text(encoding="utf-8")
    qbank_contract = (project / "app/src/test/java/com/localqbank/library/RovexQBankExplorerAndInteractiveGraphContractTest.kt").read_text(encoding="utf-8")
    if current_release:
        check("Rovex versionCode must not regress below the current source baseline" in version_contract and expected_name in version_contract,
              "Phase 22 monotonic version contract not synchronized")
        check("Rovex versionCode must not regress below the current source baseline" in qbank_contract and expected_name in qbank_contract,
              "QBank UI monotonic version contract not synchronized")
    else:
        check(f"versionCode = {expected_code}" in version_contract and expected_name in version_contract, "Phase 22 version contract not synchronized")
        check(f"versionCode = {expected_code}" in qbank_contract and expected_label in qbank_contract, "QBank UI version contract not synchronized")
    ben_memory_test = (project / "app/src/test/java/com/localqbank/library/BenSlmPeakMemoryAdmissionRegressionTest.kt").read_text(encoding="utf-8")
    check("estimatedRuntimeMb = 700" in ben_memory_test and "estimatedRuntimeMb = 1500" in ben_memory_test and 'assertFalse(registry.contains("minicpm5_1b"))' in ben_memory_test, "Ben memory test must assert Gemma-only budgets and ownership")
    check("minicpm5_1b" not in registry and "MiniCpm" not in registry, "Ben registry still owns MiniCPM")
    check("MiniCpm" not in ben_generator and "minicpm5" not in ben_generator, "Ben generator still references MiniCPM")
    check("class QuizActivity : AppCompatActivity() {" in quiz_activity, "QuizActivity superclass constructor invocation was lost")
    check("minicpm5code" not in ben_lab.lower() and "import minicpm5-1b" not in ben_lab.lower() and "benneuralmodelregistry.minicpm5" not in ben_lab.lower(), "Ben Model Lab still exposes MiniCPM model operations")
    check("MiniCPM is not part of Ben's inference service" in ben_service, "Ben IPC missing explicit MiniCPM rejection")
    check('android:process=":minicpm_process"' in manifest_text, "independent process missing")
    check(".MiniCpmForegroundService" in manifest_text and ".MiniCpmWorkspaceActivity" in manifest_text, "MiniCPM components missing from manifest")
    check('android:foregroundServiceType="specialUse"' in manifest_text, "MiniCPM FGS type missing")
    check(orbit.count('action("') == 1 and 'action("MINICPM WORKSPACE"' in orbit, "Orbit must have exactly one MiniCPM destination")
    check("ASK BEN" not in orbit and "STUDY INSIGHTS" not in orbit and "BenOrbitContextProvider" not in orbit, "duplicate Ben Orbit contract remains")
    check("activity is MiniCpmWorkspaceActivity" in orbit, "Orbit recursively attaches inside its own workspace")
    check("import com.localqbank.library.BenInferenceProcessClient" not in controller, "MiniCPM IPC imports Ben client")
    check("BenNeuralModelManager" not in mini_store, "MiniCPM store delegates to Ben model manager")
    check('File(app.filesDir, "minicpm/models")' in mini_store, "MiniCPM model directory is not independent")
    check("migrateLegacyIfNeeded" in mini_store and "legacyModelFile.delete()" in mini_store, "verified legacy model migration missing")
    check("estimatedPeakRuntimeMb + MIN_FREE_HEADROOM_MB" in mini_policy and "MIN_FREE_HEADROOM_MB = 512" in mini_policy, "RAM headroom gate missing")
    check("workspaceForeground" in mini_policy and "THERMAL_SEVERE" in mini_policy and "powerSave" in mini_policy and "batteryPercent" in mini_policy, "resource admission dimensions missing")
    check("Backend.CPU()" in mini_service and "MiniCpmToolRegistry(applicationContext)" in mini_service, "MiniCPM native runtime/tool registry missing")
    check("BenToolRegistry" not in mini_tools and "QBankDb(" not in mini_tools, "MiniCPM tools violate ownership or QBank DB construction boundary")
    check("minicpm/conversation.json" in mini_memory and "AtomicFile" in mini_memory, "independent conversation persistence missing")
    check(\
        "analytics.json" in mini_analytics and "analytics.lock" in mini_analytics and\
        "AtomicFile" in mini_analytics and "file.channel.lock()" in mini_analytics and\
        "legacyPrefs.getLong" in mini_analytics and "never prompts or answers" in mini_analytics,\
        "cross-process AtomicFile analytics, legacy counter migration and prompt/answer privacy boundary missing"\
    )
    check("BenOrbitContextProvider" not in read("QuizActivity.kt") and "BenOrbitContextProvider" not in read("ExamQBankDistributionActivity.kt"), "orphaned Ben Orbit context providers remain")
    print("PASS: Phase 25 payload integrity, Ben/Gemma isolation, MiniCPM ownership, Orbit and manifest contracts")

if __name__ == "__main__":
    main()
