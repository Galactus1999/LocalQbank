#!/usr/bin/env python3
"""Phase 29B source-contract and idempotence gate."""
from __future__ import annotations
import hashlib, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / ".github/ci/rovex_phase29b_minicpm_final_overlay.py"
def digest_tree(project: Path) -> str:
    h = hashlib.sha256()
    for path in sorted(p for p in project.rglob("*") if p.is_file() and "/build/" not in str(p) and "/.gradle/" not in str(p)):
        h.update(str(path.relative_to(project)).encode())
        h.update(hashlib.sha256(path.read_bytes()).digest())
    return h.hexdigest()
def main() -> None:
    source = SCRIPT.read_text(encoding="utf-8")
    compile(source, str(SCRIPT), "exec")
    for marker in ("verifyInstalled(forceHash = true)", "legacyPrefs.getLong", "sendButton.isEnabled = false", "event.reason.contains", "0.toChar().toString()", "KEY_RESET_GENERATION", "atomic.openRead()", "sendMessageAsync", "maxOutputToken = MiniCpmContextBudget.MAX_OUTPUT_TOKENS", "assertFalse(service.contains", "assertFalse(source.contains"):
        assert marker in source, f"Phase 29B overlay missing: {marker}"
    if len(sys.argv) > 1:
        project = Path(sys.argv[1]).resolve()
        base = project / "app/src/main/java/com/localqbank/library"
        store = (base / "MiniCpmModelStore.kt").read_text()
        service = (base / "MiniCpmInferenceService.kt").read_text()
        workspace = (base / "MiniCpmWorkspaceActivity.kt").read_text()
        analytics = (base / "MiniCpmAnalytics.kt").read_text()
        policy = (base / "MiniCpmResourcePolicy.kt").read_text()
        controller = (base / "MiniCpmInferenceController.kt").read_text()
        conversation = (base / "MiniCpmConversationStore.kt").read_text()
        unit = (project / "app/src/test/java/com/localqbank/library/MiniCpmPhase29RuntimeTest.kt").read_text()
        assert "fun verifyInstalled(forceHash: Boolean = false)" in store
        assert "if (verifiedFingerprint == key) return current" in store
        assert "modelStore.verifyInstalled(forceHash = true)" in service
        assert "sendMessageAsync" in service and "maxOutputToken = MiniCpmContextBudget.MAX_OUTPUT_TOKENS" in service and "maxOutputToken = selected.maxOutputTokens" not in service and "sendMessageStream" not in service
        assert service.count("maxOutputToken = MiniCpmContextBudget.MAX_OUTPUT_TOKENS") == 1
        assert "sendButton.isEnabled = false" in workspace and "event.reason.contains" in workspace
        assert "minicpm_analytics" in analytics and 'legacyPrefs.getLong("requests"' in analytics
        assert 'replace(0.toChar().toString(), "")' in service
        assert "lastResetGeneration" in service and "resetFailuresFromHost" in service
        assert "KEY_RESET_GENERATION" in controller and "circuitResetGeneration" in policy
        assert "atomic.openRead()" in conversation
        assert 'assertTrue(service.contains("sendMessageAsync("))' in unit
        assert 'assertFalse(service.contains("sendMessageStream("))' in unit
        assert 'assertTrue(source.contains("legacyPrefs.getLong(\\"requests\\""))' in unit
        assert 'assertTrue(source.contains("atomic.startWrite()"))' in unit
        assert 'assertFalse(source.contains("legacyPrefs.edit()"))' in unit
        before = digest_tree(project)
        for _ in range(2):
            result = subprocess.run([sys.executable, str(SCRIPT), str(project)], capture_output=True, text=True)
            assert result.returncode == 0, result.stdout + result.stderr
        assert digest_tree(project) == before, "Phase 29B overlay is not idempotent"
    print("PASS: Phase 29B MiniCPM finalization and idempotence")
if __name__ == "__main__": main()
