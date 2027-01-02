#!/usr/bin/env python3
"""Repair the stale app-version assertions in the selected v8.3.761 source archive."""
from pathlib import Path
import os
import re
import sys

BASE_CODE = 2911
BASE_NAME = "8.3.761"
TARGET_CODE = int(os.environ.get("GITHUB_RUN_NUMBER", "2912"))
TARGET_NAME = "8.3.762"
PACKAGE = 'applicationId = "com.localqbank.library"'
TEST_PATHS = (
    "app/src/test/java/com/localqbank/library/RovexPhase22HomeAndStudyToolsContractTest.kt",
    "app/src/test/java/com/localqbank/library/RovexQBankExplorerAndInteractiveGraphContractTest.kt",
)
OLD_ASSERTION = r'versionName = \"8.3.760\"'
NEW_ASSERTION = r'versionName = \"8.3.762\"'


def fail(message: str) -> None:
    raise SystemExit("FATAL v8.3.762 source contract overlay: " + message)


def read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except OSError as error:
        fail(f"cannot read {path}: {error}")


def validate(root: Path) -> None:
    gradle = read(root / "app/build.gradle.kts")
    if PACKAGE not in gradle:
        fail("applicationId changed")
    code = re.search(r"versionCode\s*=\s*(\d+)", gradle)
    name = re.search(r'versionName\s*=\s*"([^"]+)"', gradle)
    if not code or not name or int(code.group(1)) != TARGET_CODE or name.group(1) != TARGET_NAME:
        fail("Gradle version is not the expected v8.3.762/code 2912 pair")
    for relative in TEST_PATHS:
        source = read(root / relative)
        if NEW_ASSERTION not in source:
            fail(f"{relative} does not assert the selected versionName")
        if OLD_ASSERTION in source:
            fail(f"{relative} retains the stale v8.3.760 assertion")
        minimum = re.search(r"versionCode\s*>=\s*(\d+)", source)
        if not minimum or TARGET_CODE < int(minimum.group(1)):
            fail(f"{relative} has a missing or incompatible minimum versionCode contract")


def patch(root: Path) -> None:
    gradle_path = root / "app/build.gradle.kts"
    gradle = read(gradle_path)
    if PACKAGE not in gradle:
        fail("applicationId changed")
    current_code = re.search(r"versionCode\s*=\s*(\d+)", gradle)
    current_name = re.search(r'versionName\s*=\s*"([^"]+)"', gradle)
    if not current_code or not current_name:
        fail("Gradle version is missing")
    pair = (int(current_code.group(1)), current_name.group(1))
    if pair == (TARGET_CODE, TARGET_NAME):
        validate(root)
        print(f"PASS: v8.3.762 source contract overlay already applied for workflow run {TARGET_CODE}")
        return
    if pair == (BASE_CODE, BASE_NAME):
        for relative in TEST_PATHS:
            path = root / relative
            source = read(path)
            if source.count(OLD_ASSERTION) != 1:
                fail(f"{relative} expected exactly one stale v8.3.760 assertion, found {source.count(OLD_ASSERTION)}")
            path.write_text(source.replace(OLD_ASSERTION, NEW_ASSERTION, 1), encoding="utf-8")
        gradle = gradle.replace("versionCode = 2911", f"versionCode = {TARGET_CODE}", 1)
        gradle = gradle.replace('versionName = "8.3.761"', 'versionName = "8.3.762"', 1)
    elif pair[1] == TARGET_NAME and 842 <= pair[0] < TARGET_CODE:
        gradle = gradle.replace(f"versionCode = {pair[0]}", f"versionCode = {TARGET_CODE}", 1)
    else:
        fail(f"unexpected source baseline {pair}; expected v8.3.761/2911 or v8.3.762 with a lower workflow run number")
    if f"versionCode = {TARGET_CODE}" not in gradle or 'versionName = "8.3.762"' not in gradle:
        fail("workflow-specific version update did not produce the expected pair")
    gradle_path.write_text(gradle, encoding="utf-8")
    validate(root)
    print("PASS: v8.3.762 version and both executable source contracts updated")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        fail("usage: rovex_762_source_contract_overlay.py <project-root>")
    patch(Path(sys.argv[1]))
