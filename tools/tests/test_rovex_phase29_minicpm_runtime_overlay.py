#!/usr/bin/env python3
"""Phase 29 MiniCPM integrity, process-isolation and runtime contract gate."""
from __future__ import annotations
import base64, gzip, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
PAYLOAD = ROOT / ".github/ci/payloads/phase29_minicpm_runtime_overlay.py.gz.b64"
def main() -> None:
    source = gzip.decompress(base64.b64decode(PAYLOAD.read_text(encoding="ascii").strip())).decode("utf-8")
    wrapper = (ROOT / ".github/ci/rovex_phase29_minicpm_runtime_overlay.py").read_text(encoding="utf-8")
    assert "old_async" in wrapper and "new_async" in wrapper and "old_stream" in wrapper and "new_stream" in wrapper
    compile(source, str(PAYLOAD), "exec")
    for marker in ("MiniCpmModelIntegrity", "isRovexIsolatedInferenceProcess", "sendMessageStream", "CANCEL GENERATION", "analytics.json", "nativeOwnerGeneration"):
        assert marker in source, f"Phase 29 payload missing: {marker}"
    if len(sys.argv) > 1:
        project = Path(sys.argv[1]).resolve()
        base = project / "app/src/main/java/com/localqbank/library"
        store = (base / "MiniCpmModelStore.kt").read_text()
        service = (base / "MiniCpmInferenceService.kt").read_text()
        workspace = (base / "MiniCpmWorkspaceActivity.kt").read_text()
        analytics = (base / "MiniCpmAnalytics.kt").read_text()
        resilience = (base / "ResilienceManager.kt").read_text()
        policy = (base / "MiniCpmResourcePolicy.kt").read_text()
        controller = (base / "MiniCpmInferenceController.kt").read_text()
        conversation = (base / "MiniCpmConversationStore.kt").read_text()
        assert "MiniCpmModelIntegrity.verify(current.file, current.profile)" in store
        assert "fun verifyInstalled(forceHash: Boolean = false)" in store
        assert "if (verifiedFingerprint == key) return current" in store
        assert "verifyInstalled(forceHash = true)" in service and "sendMessageAsync(" in service
        assert "maxOutputToken = MiniCpmContextBudget.MAX_OUTPUT_TOKENS" in service and "maxOutputToken = selected.maxOutputTokens" not in service
        # The final generated source includes the subsequent Phase 29B 0.18.0 Flow migration.
        assert "sendMessageStream(" not in service
        assert "nativeOwnerGeneration" in service and "killProcess(android.os.Process.myPid())" in service
        assert "CANCEL GENERATION" in workspace and "MODEL PRESENT • SHA-256 VERIFICATION FAILED" in workspace
        assert "sendButton.isEnabled = false" in workspace and "event.reason.contains" in workspace
        assert "file.channel.lock()" in analytics and "minicpm_analytics" in analytics and "legacyPrefs.getLong" in analytics
        assert 'processName.endsWith(":minicpm_process")' in resilience
        assert 'replace(0.toChar().toString(), "")' in service
        assert "KEY_RESET_GENERATION" in controller and "circuitResetGeneration" in policy
        assert "lastResetGeneration" in service and "resetFailuresFromHost" in service
        assert "atomic.openRead()" in conversation
    print("PASS: Phase 29 MiniCPM integrity, process isolation, cancellation and streaming contracts")
if __name__ == "__main__": main()
