#!/usr/bin/env python3
"""Narrow, version-pinned repair for malformed Phase 21 source-contract assertions."""
from pathlib import Path
import sys

project = Path(sys.argv[1]).resolve()
target = project / "app/src/test/java/com/localqbank/library/RovexPhase21AdaptiveUiContractTest.kt"
if not target.is_file():
    raise SystemExit(f"FATAL: expected Phase 21 contract test missing: {target}")
text = target.read_text(encoding="utf-8")
replacements = {
    'ben.contains("--rv-bg:$bg")': 'ben.contains("--rv-bg:${\'$\'}bg")',
    'ben.contains("--rv-outline:$outline")': 'ben.contains("--rv-outline:${\'$\'}outline")',
    'assertFalse(ren.contains("${\'$\'}{if(dark)"#"))': 'assertFalse(ren.contains("val bg=if(dark)"))',
}
for old, new in replacements.items():
    if old not in text:
        if new in text:
            continue
        raise SystemExit(f"FATAL: expected malformed assertion not found: {old}")
    text = text.replace(old, new, 1)
target.write_text(text, encoding="utf-8")
print("PASS: repaired three malformed Phase 21 source-contract assertions; production sources unchanged.")
