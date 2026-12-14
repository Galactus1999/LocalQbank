#!/usr/bin/env python3
"""Align the MiniCPM primary-path regression assertion with Phase 24's pinned model ID."""
from pathlib import Path
import sys

OLD = 'assertTrue(pipeline.contains("inference.generateStream(prompt, if (miniCpm) 128 else 256)"))'
NEW = 'assertTrue(pipeline.contains("inference.generateStream(prompt, if (miniCpm) 128 else 256, modelId = generatorProfile.id)"))'

def main(root: Path) -> None:
    target = root / "app/src/test/java/com/localqbank/library/BenMiniCpmPrimaryPathRegressionTest.kt"
    if not target.is_file():
        raise SystemExit(f"MiniCPM regression test not found: {target}")
    source = target.read_text(encoding="utf-8")
    old_count, new_count = source.count(OLD), source.count(NEW)
    if old_count == 1 and new_count == 0:
        target.write_text(source.replace(OLD, NEW, 1), encoding="utf-8")
        print("Phase 24 MiniCPM regression contract aligned")
        return
    if old_count == 0 and new_count == 1:
        print("Phase 24 MiniCPM regression contract already aligned")
        return
    raise SystemExit(f"MiniCPM regression contract anchor mismatch: old={old_count}, new={new_count}")

if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: rovex_phase24_minicpm_test_contract_overlay.py <project-root>")
    main(Path(sys.argv[1]))
