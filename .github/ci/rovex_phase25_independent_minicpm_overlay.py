#!/usr/bin/env python3
"""Phase 25: independent MiniCPM runtime and one-destination Orbit overlay."""
from __future__ import annotations
import base64
import gzip
import hashlib
import subprocess
import sys
from pathlib import Path

PAYLOAD_PARTS = [Path(__file__).with_name(f"rovex_phase25_independent_minicpm.patch.part{i}") for i in range(1, 5)]
EXPECTED_PATCH_SHA256 = "485f2bfd371952d945e2e0a5f31727b998419e179a8c3e98955739d28782d61f"


def require(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(f"FATAL: Phase 25 MiniCPM overlay: {message}")


def contract(project: Path) -> bool:
    base = project / "app/src/main/java/com/localqbank/library"
    manifest = (project / "app/src/main/AndroidManifest.xml").read_text(encoding="utf-8")
    registry = (base / "BenNeuralModelRegistry.kt").read_text(encoding="utf-8")
    lab = (base / "BenModelLabActivity.kt").read_text(encoding="utf-8")
    orbit_path = base / "MiniCpmOrbitOverlay.kt"
    orbit = orbit_path.read_text(encoding="utf-8") if orbit_path.is_file() else ""
    app = (base / "ResilienceManager.kt").read_text(encoding="utf-8")
    store = (base / "MiniCpmModelStore.kt").read_text(encoding="utf-8") if (base / "MiniCpmModelStore.kt").is_file() else ""
    policy = (base / "MiniCpmRuntimePolicy.kt").read_text(encoding="utf-8") if (base / "MiniCpmRuntimePolicy.kt").is_file() else ""
    engine = (base / "MiniCpmLiteRtEngine.kt").read_text(encoding="utf-8") if (base / "MiniCpmLiteRtEngine.kt").is_file() else ""
    activity = (base / "MiniCpmActivity.kt").read_text(encoding="utf-8") if (base / "MiniCpmActivity.kt").is_file() else ""
    manager = (base / "BenNeuralModelManager.kt").read_text(encoding="utf-8")
    mini_branch = app.split("if (isMiniCpmProcess())", 1)[1].split("if (isBenInferenceProcess())", 1)[0] if "if (isMiniCpmProcess())" in app and "if (isBenInferenceProcess())" in app else app
    primary = project / "app/src/test/java/com/localqbank/library/BenMiniCpmPrimaryPathRegressionTest.kt"
    portable = project / "app/src/test/java/com/localqbank/library/BenPortableMiniCpmRuntimeRegressionTest.kt"
    tests = primary.is_file() and portable.is_file() and \
        "orbitHasOnlyTheIndependentMiniCpmDestinationAndBenModelLabRemainsSeparate" in primary.read_text(encoding="utf-8") and \
        "processDeathRecoveryRemovesOnlyPartialImportAndKeepsValidatedModel" in portable.read_text(encoding="utf-8")
    checks = [
        "android:name=\".MiniCpmActivity\" android:process=\":minicpm_process\"" in manifest,
        manifest.count(".MiniCpmActivity") == 1,
        "minicpm" not in registry.lower(),
        "MiniCPM" not in lab,
        'fun isMiniCpmProcess(): Boolean = currentProcessName().endsWith(":minicpm_process")' in app,
        "if (isMiniCpmProcess())" in app and "if (isBenInferenceProcess())" in app,
        "MiniCPM is a fully separate private process" in app,
        "RovexApplicationContextHolder" not in mini_branch and "AppManagers" not in mini_branch,
        "MiniCpmOrbitOverlay.attach(activity)" in app and "MiniCpmOrbitOverlay.detach(a)" in app,
        "EXPECTED_BYTES = 792_619_648L" in store and "ee1b70697ef583c46d26df5772055946d4ca2a9a80b059149bb51f4ab9646863" in store,
        "RovexAtomicFile.replace(partial, model)" in store and "recoverInterruptedImport" in store,
        "minicpm_runtime_v1" in policy and "fun emergencyStop()" in policy,
        "Executors.newSingleThreadExecutor" in engine and "Backend.CPU()" in engine and "BenToolRegistry" not in engine,
        "withTimeout(INFERENCE_TIMEOUT_MS)" in engine and "cancelProcess()" in engine,
        "class MiniCpmActivity" in activity and "withContext(Dispatchers.IO)" in activity,
        "OPEN MINICPM" in orbit and "MiniCpmActivity::class.java" in orbit,
        orbit.count("startActivity(") == 1 and "RenActivity::class.java" not in orbit,
        all(x not in orbit for x in ("ASK BEN", "EXPLAIN", "FIND QBANK", "CATEGORIES", "STUDY INSIGHTS", "QUIZ ME", "setOnLongClickListener")),
        "legacyMiniCpm = File(modelDir, \"minicpm5_1b_w4.litertlm\")" in manager,
        "if (child != legacyMiniCpm) child.deleteRecursively()" in manager,
        tests,
    ]
    return all(checks)


def apply_process_isolation_patch(project: Path) -> None:
    base = project / "app/src/main/java/com/localqbank/library"
    app_path = base / "ResilienceManager.kt"
    app = app_path.read_text(encoding="utf-8")
    old_methods = """    private fun isNeuralWorkerProcess(): Boolean {
        val name = if (android.os.Build.VERSION.SDK_INT >= 28) {
            android.app.Application.getProcessName()
        } else {
            runCatching { java.io.File("/proc/${android.os.Process.myPid()}/cmdline").readText().trim() }.getOrDefault("")
        }
        return name.endsWith(":inference_process") || name.endsWith(":minicpm_process")
    }
"""
    new_methods = """    private fun currentProcessName(): String = if (android.os.Build.VERSION.SDK_INT >= 28) {
        android.app.Application.getProcessName()
    } else {
        runCatching { java.io.File("/proc/${android.os.Process.myPid()}/cmdline").readText().trim() }.getOrDefault("")
    }

    private fun isBenInferenceProcess(): Boolean = currentProcessName().endsWith(":inference_process")
    private fun isMiniCpmProcess(): Boolean = currentProcessName().endsWith(":minicpm_process")
    private fun isNeuralWorkerProcess(): Boolean = isBenInferenceProcess() || isMiniCpmProcess()
"""
    old_startup = """        if (isNeuralWorkerProcess()) {
            ProductionCrashReporter.initialize(this)
            // Read-only LiteRT tool callbacks may query the shared QBank SQLite database. The
            // process-scoped search/trace/error helpers require only an application Context;
            // setting this holder does not initialize AppManagers or any UI/business engine.
            RovexApplicationContextHolder.context = applicationContext
            return
        }
"""
    new_startup = """        if (isMiniCpmProcess()) {
            // MiniCPM is a fully separate private process: no Ben IPC client, main-process manager graph,
            // Rovex application-context bridge, QBank database or study-data service is created.
            ProductionCrashReporter.initialize(this)
            return
        }
        if (isBenInferenceProcess()) {
            ProductionCrashReporter.initialize(this)
            // Ben's bounded read-only LiteRT tools use this process-scoped application Context.
            // This branch is never entered by the independent MiniCPM worker.
            RovexApplicationContextHolder.context = applicationContext
            return
        }
"""
    if "private fun isMiniCpmProcess()" in app and "if (isMiniCpmProcess())" in app:
        pass
    else:
        require(old_methods in app and old_startup in app, "MiniCPM/Ben process split anchors are not exact")
        app = app.replace(old_methods, new_methods, 1).replace(old_startup, new_startup, 1)
        app_path.write_text(app, encoding="utf-8")
    test_path = project / "app/src/test/java/com/localqbank/library/BenPortableMiniCpmRuntimeRegressionTest.kt"
    test = test_path.read_text(encoding="utf-8")
    old_test = '        assertTrue(app.contains("name.endsWith(\\":minicpm_process\\")"))'
    new_test = r'''        assertTrue(app.contains("currentProcessName().endsWith(\":minicpm_process\")"))
        val miniProcessBranch = app.substringAfter("if (isMiniCpmProcess())").substringBefore("if (isBenInferenceProcess())")
        assertFalse(miniProcessBranch.contains("RovexApplicationContextHolder"))
        assertFalse(miniProcessBranch.contains("AppManagers"))'''
    if old_test in test:
        test = test.replace(old_test, new_test, 1)
        test_path.write_text(test, encoding="utf-8")
    require("currentProcessName().endsWith" in test and "miniProcessBranch.contains" in test,
            "MiniCPM process-isolation regression assertions are missing")


def main() -> None:
    require(len(sys.argv) == 2, "usage: overlay.py <extracted-project-root>")
    project = Path(sys.argv[1]).resolve()
    require((project / "app/build.gradle.kts").is_file(), "Android app module not found")
    gradle = (project / "app/build.gradle.kts").read_text(encoding="utf-8")
    require('applicationId = "com.localqbank.library"' in gradle, "unexpected application identity")
    if contract(project):
        print("PASS: Phase 25 already fully applied; verified no-op")
        return
    base = project / "app/src/main/java/com/localqbank/library"
    if all((base / name).is_file() for name in ("MiniCpmActivity.kt", "MiniCpmModelStore.kt", "MiniCpmRuntimePolicy.kt", "MiniCpmLiteRtEngine.kt", "MiniCpmOrbitOverlay.kt")):
        app_state = (base / "ResilienceManager.kt").read_text(encoding="utf-8")
        manifest_state = (project / "app/src/main/AndroidManifest.xml").read_text(encoding="utf-8")
        if "if (isNeuralWorkerProcess())" in app_state and ":minicpm_process" in manifest_state:
            apply_process_isolation_patch(project)
            require(contract(project), "recovery of interrupted Phase 25 process split failed")
            print("PASS: Phase 25 process-isolation completion recovered idempotently")
            return
    base = project / "app/src/main/java/com/localqbank/library"
    # Fail closed on partial or conflicting prior attempts; don't patch over mixed ownership.
    partial_markers = [
        (base / "MiniCpmActivity.kt").exists(),
        (base / "MiniCpmModelStore.kt").exists(),
        (base / "MiniCpmRuntimePolicy.kt").exists(),
        (base / "MiniCpmLiteRtEngine.kt").exists(),
        (base / "MiniCpmOrbitOverlay.kt").exists(),
        'android:process=":minicpm_process"' in (project / "app/src/main/AndroidManifest.xml").read_text(encoding="utf-8"),
    ]
    require(not any(partial_markers), "partial Phase 25 source state detected; refusing to reapply a non-transactional patch")
    require(all(part.is_file() for part in PAYLOAD_PARTS), "one or more compressed patch payload parts are missing")
    encoded = "".join(part.read_text(encoding="ascii").strip() for part in PAYLOAD_PARTS)
    compressed = base64.b64decode(encoded, validate=True)
    patch = gzip.decompress(compressed)
    require(hashlib.sha256(patch).hexdigest() == EXPECTED_PATCH_SHA256, "decompressed patch SHA-256 mismatch")
    patch_path = project / ".phase25-independent-minicpm.patch"
    try:
        patch_path.write_bytes(patch)
        subprocess.run(["git", "apply", "--check", "--whitespace=nowarn", str(patch_path)], cwd=project, check=True)
        subprocess.run(["git", "apply", "--whitespace=nowarn", str(patch_path)], cwd=project, check=True)
    finally:
        patch_path.unlink(missing_ok=True)
    apply_process_isolation_patch(project)
    require(contract(project), "post-application source contract failed")
    print("PASS: Phase 25 independent MiniCPM ownership, isolated runtime, Gemma-only Ben and single Orbit destination")


if __name__ == "__main__":
    main()
