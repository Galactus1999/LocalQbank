#!/usr/bin/env python3
"""Set the Rovex CI APK versionCode to the monotonic GitHub Actions run number."""
from __future__ import annotations
import re, sys
from pathlib import Path

CONTRACT_FILES = (
    "app/src/test/java/com/localqbank/library/RovexQBankExplorerAndInteractiveGraphContractTest.kt",
    "app/src/test/java/com/localqbank/library/RovexPhase22HomeAndStudyToolsContractTest.kt",
)
OLD_ASSERT = 'assertTrue(gradle.contains("versionCode = 842"))'
NEW_ASSERT = '''val versionCode = Regex("versionCode\\\\s*=\\\\s*(\\\\d+)").find(gradle)?.groupValues?.get(1)?.toIntOrNull() ?: 0
        assertTrue("Rovex versionCode must not regress below the current source baseline", versionCode >= 842)'''

def patch_version(project: Path, run_number: int) -> tuple[int, int]:
    if not 1 <= run_number <= 2_147_483_647:
        raise ValueError(f"GitHub Actions run number is outside Android versionCode range: {run_number}")
    gradle = project / "app" / "build.gradle.kts"
    if not gradle.is_file():
        raise FileNotFoundError(f"Rovex application Gradle file not found: {gradle}")
    text = gradle.read_text(encoding="utf-8")
    if 'applicationId = "com.localqbank.library"' not in text:
        raise ValueError("Refusing to rewrite versionCode for a non-Rovex application")
    matches = list(re.finditer(r"(?s)(defaultConfig\s*\{.*?\bversionCode\s*=\s*)(\d+)", text))
    if len(matches) != 1:
        raise ValueError(f"Expected exactly one defaultConfig versionCode, found {len(matches)}")
    match = matches[0]
    source_code = int(match.group(2))
    if source_code > run_number:
        raise ValueError(
            f"Source versionCode {source_code} exceeds GitHub Actions run number {run_number}; "
            "refusing to create a downgrade."
        )
    patched = text[:match.start(2)] + str(run_number) + text[match.end(2):]
    if patched != text:
        gradle.write_text(patched, encoding="utf-8")
    verify = re.findall(r"(?s)defaultConfig\s*\{.*?\bversionCode\s*=\s*(\d+)", gradle.read_text(encoding="utf-8"))
    if verify != [str(run_number)]:
        raise RuntimeError(f"Post-write versionCode verification failed: {verify}")
    for relative in CONTRACT_FILES:
        path = project / relative
        if not path.is_file():
            continue
        test = path.read_text(encoding="utf-8")
        if OLD_ASSERT in test:
            test = test.replace(OLD_ASSERT, NEW_ASSERT, 1)
            path.write_text(test, encoding="utf-8")
        elif "versionCode must not regress below the current source baseline" not in test:
            raise ValueError(f"Unrecognized version contract; refusing to bypass it: {relative}")
    return source_code, run_number

if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("usage: set_ci_version.py <project-root> <github-run-number>")
    before, after = patch_version(Path(sys.argv[1]), int(sys.argv[2]))
    print(f"PASS: Rovex CI versionCode source={before}, candidate={after}")
