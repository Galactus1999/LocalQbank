#!/usr/bin/env python3
"""Phase 26: add MiniCPM custom sets and harden request lifecycle over the existing QBank schema."""
from __future__ import annotations
import base64, gzip, hashlib, re, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
PATCHES = [
    (".github/ci/payloads/phase26_custom_question_set.patch.b64", "38c4c87a499a0bdeb1f9feb34129ddcdb5a517dcd009046fd2d0c9dec1d59c4d"),
    (".github/ci/payloads/phase26_runtime_fix.patch.b64", "15011d47202f548cb8dc78dfcc80465b619280f23a10cd26c9bfc06ca76fc2f4"),
    (".github/ci/payloads/phase26_pending_request_test_type_fix.patch.b64", "f65b5507c24b7bad12730073cda85686bc64abbade7f7a4552bd2ed660cefd95"),
]
def fail(message):
    raise SystemExit("FATAL Phase26 custom question sets: " + message)
def main():
    if len(sys.argv) != 2:
        fail("usage: Phase26 overlay <project-root>")
    project = Path(sys.argv[1]).resolve()
    if not project.is_dir():
        fail("project root does not exist")
    base = project / "app/src/main/java/com/localqbank/library"
    source = base / "MiniCpmCustomQuestionSet.kt"
    activity = base / "MiniCpmCustomQuestionSetActivity.kt"
    controller = base / "MiniCpmInferenceController.kt"
    pending_test = project / "app/src/test/java/com/localqbank/library/MiniCpmPendingRequestTest.kt"
    gradle = project / "app/build.gradle.kts"
    if source.is_file() and activity.is_file():
        gradle_text = gradle.read_text(encoding="utf-8")
        controller_text = controller.read_text(encoding="utf-8") if controller.is_file() else ""
        current_code = re.search(r"versionCode\\s*=\\s*(\\d+)", gradle_text)
        current_release = bool(current_code and int(current_code.group(1)) >= 842 and 'versionName = "8.3.762"' in gradle_text)
        if ((("versionCode = 838" in gradle_text and 'versionName = "8.3.752"' in gradle_text) or current_release)
                and "failPendingRequests" in controller_text and pending_test.is_file()):
            print("PASS: Phase 26 custom-set and MiniCPM IPC overlays already applied for selected source version")
            return
        fail("partial Phase 26 state detected; refusing to reapply or conceal drift")
    if source.exists() or activity.exists():
        fail("partial Phase 26 source files detected")
    for payload_path, expected_sha in PATCHES:
        encoded = (ROOT / payload_path).read_text(encoding="ascii").strip()
        try:
            patch = gzip.decompress(base64.b64decode(encoded, validate=True))
        except Exception as error:
            fail("patch payload decode failed: " + str(error))
        if hashlib.sha256(patch).hexdigest() != expected_sha:
            fail("patch SHA-256 mismatch: " + payload_path)
        result = subprocess.run(["patch", "-p1", "--batch", "--forward"], cwd=project, input=patch,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        if result.returncode:
            fail("source patch did not apply cleanly (" + payload_path + "):\n" + result.stdout.decode("utf-8", "replace"))
    if not source.is_file() or not activity.is_file() or not controller.is_file() or not pending_test.is_file():
        fail("Phase 26 patch set omitted required source or test files")
    print("PASS: Phase 26 custom question-set and MiniCPM IPC recovery patches applied")
if __name__ == "__main__":
    main()
