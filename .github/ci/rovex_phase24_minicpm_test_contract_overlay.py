#!/usr/bin/env python3
"""Align the MiniCPM primary-path assertion with Phase 23/24 pinned-model call forms."""
from pathlib import Path
import sys

OLD = 'assertTrue(pipeline.contains("inference.generateStream(prompt, if (miniCpm) 128 else 256)"))'
PHASE23 = 'assertTrue(pipeline.contains("inference.generateStream(prompt, if (miniCpm) 128 else 256, generatorProfile.id)"))'
NEW = 'assertTrue(pipeline.contains("inference.generateStream(prompt, if (miniCpm) 128 else 256, modelId = generatorProfile.id)"))'

def main(root: Path) -> None:
    target = root / "app/src/test/java/com/localqbank/library/BenMiniCpmPrimaryPathRegressionTest.kt"
    if not target.is_file():
        raise SystemExit(f"MiniCPM regression test not found: {target}")
    source = target.read_text(encoding="utf-8")
    # Phase 25 restores Ben to its Gemma-only pathway; the old MiniCPM-primary
    # assertion is intentionally absent and must not be reintroduced.
    if "BenRetainsItsOwnGeneratorAndFullGroundedContext" in source:
        required = "inference.generateStream(prompt, 256, modelId = generatorProfile.id)"
        if required not in source:
            raise SystemExit("Ben restoration regression contract is incomplete")
        print("Phase 25 Ben restoration contract verified; MiniCPM is no longer a Ben primary-path assertion")
        return
    counts = (source.count(OLD), source.count(PHASE23), source.count(NEW))
    if counts in ((1, 0, 0), (0, 1, 0)):
        source = source.replace(OLD if counts[0] else PHASE23, NEW, 1)
        target.write_text(source, encoding="utf-8")
        print("Phase 24 MiniCPM regression contract aligned")
        return
    if counts == (0, 0, 1):
        print("Phase 24 MiniCPM regression contract already aligned")
        return
    raise SystemExit(
        f"MiniCPM regression contract anchor mismatch: old={counts[0]}, "
        f"phase23={counts[1]}, new={counts[2]}"
    )

if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: rovex_phase24_minicpm_test_contract_overlay.py <project-root>")
    main(Path(sys.argv[1]))
