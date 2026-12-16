#!/usr/bin/env python3
"""Phase 25: independent MiniCPM runtime and one-destination Orbit overlay."""
from __future__ import annotations
import base64
import gzip
import hashlib
import subprocess
import sys
from pathlib import Path

PAYLOAD_PARTS = [Path(__file__).with_name(f"rovex_phase25_independent_minicpm.patch.part{i}") for i in range(1, 6)]
EXPECTED_PATCH_SHA256 = "92ece855bd92c94c7a7567fec78514979fef1187e2c40296c8ec22c78aaa6a6d"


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
    require(contract(project), "post-application source contract failed")
    print("PASS: Phase 25 independent MiniCPM ownership, isolated runtime, Gemma-only Ben and single Orbit destination")


if __name__ == "__main__":
    main()
