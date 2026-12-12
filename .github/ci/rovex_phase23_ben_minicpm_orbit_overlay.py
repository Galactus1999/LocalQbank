#!/usr/bin/env python3
"""Apply the audited Phase 23 Ben MiniCPM5/orbit diff to the selected v8.3.735 source after the 742–761 overlay stack."""
from __future__ import annotations
import base64
import gzip
import hashlib
import subprocess
import sys
import tempfile
from pathlib import Path

PAYLOAD = Path(__file__).with_name("rovex_phase23_ben_minicpm_orbit.patch.gz.b64")
EXPECTED_PATCH_SHA256 = "285170943af5fdeebac9b7fde898537df94f08cff3b3b566dc0b000ee5d76f51"

def require(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(f"FATAL: Phase 23 Ben overlay: {message}")

def main() -> None:
    require(len(sys.argv) == 2, "usage: overlay.py <extracted-project-root>")
    project = Path(sys.argv[1]).resolve()
    require((project / "app/build.gradle.kts").is_file(), "Android app module not found")
    require(PAYLOAD.is_file(), "compressed audited patch payload is missing")
    compressed = base64.b64decode(PAYLOAD.read_text(encoding="ascii").strip(), validate=True)
    patch_bytes = gzip.decompress(compressed)
    require(hashlib.sha256(patch_bytes).hexdigest() == EXPECTED_PATCH_SHA256, "decompressed patch SHA-256 mismatch")
    with tempfile.NamedTemporaryFile(prefix="rovex-phase23-", suffix=".patch", delete=False) as handle:
        handle.write(patch_bytes)
        patch_path = Path(handle.name)
    try:
        subprocess.run(["git", "apply", "--check", "--whitespace=nowarn", str(patch_path)], cwd=project, check=True)
        subprocess.run(["git", "apply", "--whitespace=nowarn", str(patch_path)], cwd=project, check=True)
    finally:
        patch_path.unlink(missing_ok=True)

    gradle = (project / "app/build.gradle.kts").read_text(encoding="utf-8")
    experience = (project / "app/src/main/java/com/localqbank/library/ExperiencePerformanceManager.kt").read_text(encoding="utf-8")
    pipeline = (project / "app/src/main/java/com/localqbank/library/BenGroundedNeuralPipeline.kt").read_text(encoding="utf-8")
    generator = (project / "app/src/main/java/com/localqbank/library/BenLiteRtLmGenerator.kt").read_text(encoding="utf-8")
    tools_path = project / "app/src/main/java/com/localqbank/library/BenToolRegistry.kt"
    tools = tools_path.read_text(encoding="utf-8")
    # Keep local-QBank tool callbacks bounded even when the lexical search fans out to aliases.
    tools = tools.replace("Four read-only calls maximum", "Two read-only calls maximum")
    old_search = "val hits = searchService.search(clean, limit.coerceIn(1, 2)).hits"
    new_search = """val searchStarted = android.os.SystemClock.elapsedRealtime()
        val hits = searchService.search(
            clean,
            limit.coerceIn(1, 2),
            shouldContinue = { android.os.SystemClock.elapsedRealtime() - searchStarted < 450L }
        ).hits"""
    if old_search in tools:
        tools = tools.replace(old_search, new_search, 1)
    tools_path.write_text(tools, encoding="utf-8")
    orbit = (project / "app/src/main/java/com/localqbank/library/BenOrbitOverlay.kt").read_text(encoding="utf-8")
    classifier = (project / "app/src/main/java/com/localqbank/library/QBankCategoryClassifier.kt").read_text(encoding="utf-8")
    require('applicationId = "com.localqbank.library"' in gradle, "applicationId changed")
    require('versionCode = 835' in gradle and 'versionName = "8.3.749"' in gradle, "release version did not advance to 8.3.749 / 835")
    require("BenNeuralModelRegistry.installedGenerative(app)" in experience, "MiniCPM5-first model admission missing")
    require("embeddingInstalled && generatorInstalled" not in experience, "legacy dual-model admission gate remains")
    require("val semanticRemote = if (embeddingWarm) inference.rerankSuspend" in pipeline, "optional warm-only rerank path missing")
    require("tools = listOf(tool(toolRegistry))" in generator, "LiteRT read-only tool registration missing")
    require("closeConversationLocked()" in generator, "per-turn conversation cleanup missing")
    require("MAX_TOOL_CALLS = 2" in tools, "per-turn read-only tool budget missing")
    require("shouldContinue = {" in tools, "bounded local-QBank alias search missing")
    require("class BenToolRegistry(private val context: Context) : ToolSet" in tools, "LiteRT ToolSet adapter missing")
    require("fun facets(" in classifier, "question-level QBank facets missing")
    require('contentDescription = "Open Ben floating orbit assistant"' in orbit, "accessible floating orbit missing")
    app_source = (project / "app/src/main/java/com/localqbank/library/ResilienceManager.kt").read_text(encoding="utf-8")
    require("BenOrbitOverlay.attach(activity)" in app_source, "application lifecycle hook missing")
    require("RovexApplicationContextHolder.context = applicationContext" in app_source, "isolated-process QBank tool context missing")
    require("Allow Ben's offline local SLM" in (project / "app/src/main/java/com/localqbank/library/BenModelLabActivity.kt").read_text(encoding="utf-8"), "explicit local-SLM enable control missing")
    require((project / "app/src/test/java/com/localqbank/library/BenMiniCpmPrimaryPathRegressionTest.kt").is_file(), "Phase 23 regression tests missing")
    print("PASS: Phase 23 — MiniCPM5 primary admission, optional embedding rerank, bounded read-only tools, QBank facets and Ben Orbit applied")

if __name__ == "__main__":
    main()
