#!/usr/bin/env python3
"""Phase 29 source-contract and idempotence gate."""
from __future__ import annotations
import base64, gzip, hashlib, subprocess, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
PAYLOAD = ROOT / ".github/ci/payloads/phase29_minicpm_runtime_overlay.py.gz.b64"
def digest_tree(project: Path) -> str:
    h = hashlib.sha256()
    for path in sorted(p for p in project.rglob("*") if p.is_file() and "/build/" not in str(p) and "/.gradle/" not in str(p)):
        h.update(str(path.relative_to(project)).encode())
        h.update(hashlib.sha256(path.read_bytes()).digest())
    return h.hexdigest()
def main() -> None:
    source = gzip.decompress(base64.b64decode(PAYLOAD.read_text(encoding="ascii").strip())).decode("utf-8")
    compile(source, str(PAYLOAD), "exec")
    for marker in ("MiniCpmModelIntegrity", "verifyInstalled(forceHash = true)", "isRovexIsolatedInferenceProcess", "sendMessageStream", "CANCEL GENERATION", "analytics.json", "nativeOwnerGeneration"):
        assert marker in source, f"overlay missing required behavior: {marker}"
    if len(sys.argv) > 1:
        project = Path(sys.argv[1]).resolve()
        base = project / "app/src/main/java/com/localqbank/library"
        store = (base / "MiniCpmModelStore.kt").read_text()
        service = (base / "MiniCpmInferenceService.kt").read_text()
        workspace = (base / "MiniCpmWorkspaceActivity.kt").read_text()
        analytics = (base / "MiniCpmAnalytics.kt").read_text()
        resilience = (base / "ResilienceManager.kt").read_text()
        assert "MiniCpmModelIntegrity.verify(current.file, current.profile)" in store
        assert "if (verifiedFingerprint == key) return current" in store
        assert "verifyInstalled(forceHash = true)" in service and "sendMessageStream(" in service
        assert "nativeOwnerGeneration" in service and "killProcess(android.os.Process.myPid())" in service
        assert "CANCEL GENERATION" in workspace and "MODEL PRESENT • SHA-256 VERIFICATION FAILED" in workspace
        assert "sendButton.isEnabled = false" in workspace and "contains(\\\"SHA-256\\\", ignoreCase = true)" in workspace
        assert "file.channel.lock()" in analytics and "minicpm_analytics" in analytics and "legacyPrefs.getLong" in analytics
        assert 'processName.endsWith(":minicpm_process")' in resilience
        before = digest_tree(project)
        with tempfile.NamedTemporaryFile("w", suffix=".py", encoding="utf-8", delete=False) as handle:
            handle.write(source); overlay_path = Path(handle.name)
        try:
            for _ in range(2):
                result = subprocess.run([sys.executable, str(overlay_path), str(project)], capture_output=True, text=True)
                assert result.returncode == 0, result.stdout + result.stderr
            assert digest_tree(project) == before, "Phase 29 overlay is not idempotent"
        finally:
            overlay_path.unlink(missing_ok=True)
    print("PASS: Phase 29 MiniCPM integrity, process isolation, cancellation, telemetry and idempotence contracts")
if __name__ == "__main__": main()
