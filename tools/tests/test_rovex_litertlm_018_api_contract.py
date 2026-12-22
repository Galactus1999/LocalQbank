#!/usr/bin/env python3
"""Pin MiniCPM's streaming call to the actual LiteRT-LM 0.18.0 API."""
from __future__ import annotations
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
def main() -> None:
    overlay = (ROOT / ".github/ci/rovex_phase29b_minicpm_final_overlay.py").read_text(encoding="utf-8")
    assert "sendMessageAsync" in overlay and "sendMessageStream" in overlay
    assert "maxOutputToken = MiniCpmContextBudget.MAX_OUTPUT_TOKENS" in overlay
    if len(sys.argv) > 1:
        project = Path(sys.argv[1]).resolve()
        service = (project / "app/src/main/java/com/localqbank/library/MiniCpmInferenceService.kt").read_text(encoding="utf-8")
        assert "active.sendMessageAsync(Contents.of(Content.Text(prompt)))" in service
        assert "maxOutputToken = MiniCpmContextBudget.MAX_OUTPUT_TOKENS" in service
        assert service.count("maxOutputToken = MiniCpmContextBudget.MAX_OUTPUT_TOKENS") == 1
        assert "val chunk = result.toString()" in service
        assert "sendMessageStream" not in service
    print("PASS: MiniCPM uses LiteRT-LM 0.18.0 Flow streaming and ConversationConfig output cap")
if __name__ == "__main__": main()
