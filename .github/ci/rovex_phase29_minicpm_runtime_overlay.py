#!/usr/bin/env python3
from pathlib import Path
import base64, gzip, sys
root = Path(__file__).resolve().parents[2]
payload = root / ".github/ci/payloads/phase29_minicpm_runtime_overlay.py.gz.b64"
source = gzip.decompress(base64.b64decode(payload.read_text(encoding="ascii").strip()))
decoded = source.decode("utf-8")
# Phase 25 owns the 96-token cap at both the conversation and per-message layers.
# Phase 29 changes the LiteRT-LM call to the streaming API; carry the same policy
# constant through its embedded source anchor and replacement instead of restoring
# the pre-Phase-25 profile-selected output budget.
old_async = "active.sendMessageAsync(Contents.of(Content.Text(prompt)), maxOutputToken = selected.maxOutputTokens).collect { result ->"
new_async = "active.sendMessageAsync(Contents.of(Content.Text(prompt)), maxOutputToken = MiniCpmContextBudget.MAX_OUTPUT_TOKENS).collect { result ->"
old_stream = "active.sendMessageStream(Contents.of(Content.Text(prompt)), maxOutputToken = selected.maxOutputTokens).collect { result ->"
new_stream = "active.sendMessageStream(Contents.of(Content.Text(prompt)), maxOutputToken = MiniCpmContextBudget.MAX_OUTPUT_TOKENS).collect { result ->"
if decoded.count(old_async) != 1 or decoded.count(old_stream) != 1:
    raise SystemExit("Phase 29 streaming adapter anchors are missing or ambiguous")
decoded = decoded.replace(old_async, new_async, 1).replace(old_stream, new_stream, 1)
exec(compile(decoded, str(payload), "exec"), {"__name__": "__main__", "__file__": str(payload)})
