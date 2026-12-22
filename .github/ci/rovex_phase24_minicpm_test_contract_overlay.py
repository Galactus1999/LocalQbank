#!/usr/bin/env python3
"""Align MiniCPM/Ben regression contracts with the separated Phase 25 routing."""
from pathlib import Path
import sys

OLD = 'assertTrue(pipeline.contains("inference.generateStream(prompt, if (miniCpm) 128 else 256)"))'
PHASE23 = 'assertTrue(pipeline.contains("inference.generateStream(prompt, if (miniCpm) 128 else 256, generatorProfile.id)"))'
NEW = 'assertTrue(pipeline.contains("inference.generateStream(prompt, if (miniCpm) 128 else 256, modelId = generatorProfile.id)"))'

Q = chr(92) + '"'
OLD_READ_ONLY = "\n".join([
    f'        assertTrue(engine.contains("{Q}what should i study{Q}"))',
    f'        assertTrue(engine.contains("{Q}study plan{Q}"))',
])
NEW_READ_ONLY = "\n".join([
    '        val pipeline = source("BenGroundedNeuralPipeline.kt")',
    f'        assertTrue(pipeline.contains("{Q}what should i study{Q}"))',
    f'        assertTrue(pipeline.contains("{Q}study plan{Q}"))',
    '        assertTrue(engine.contains("val useNeural = !actionCommand && !localSearchCommand && selectedGenerator != null"))',
    '        assertTrue(engine.contains("neuralPipeline.run(command, chatHistory)"))',
    '        val actionRouting = engine.substringAfter("private fun isActionCommand").substringBefore("private fun trimCache")',
    f'        assertFalse(actionRouting.contains("{Q}what should i study{Q}"))',
    f'        assertFalse(actionRouting.contains("{Q}study plan{Q}"))',
])

def repair_phase25_read_only_routing(source: str) -> str:
    old_count = source.count(OLD_READ_ONLY)
    new_count = source.count(NEW_READ_ONLY)
    if old_count == 1 and new_count == 0:
        return source.replace(OLD_READ_ONLY, NEW_READ_ONLY, 1)
    if old_count == 0 and new_count == 1:
        return source
    raise SystemExit(
        "Ben read-only learner-insight contract mismatch: "
        f"old={old_count}, new={new_count}"
    )

def main(root: Path) -> None:
    target = root / "app/src/test/java/com/localqbank/library/BenMiniCpmPrimaryPathRegressionTest.kt"
    if not target.is_file():
        raise SystemExit(f"MiniCPM regression test not found: {target}")
    source = target.read_text(encoding="utf-8")
    if "BenRetainsItsOwnGeneratorAndFullGroundedContext" in source:
        source = repair_phase25_read_only_routing(source)
        required = "inference.generateStream(prompt, 256, modelId = generatorProfile.id)"
        if required not in source:
            raise SystemExit("Ben restoration regression contract is incomplete")
        target.write_text(source, encoding="utf-8")
        print("PASS: Phase 25 Ben Gemma-only route and read-only learner-insight contract verified")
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
