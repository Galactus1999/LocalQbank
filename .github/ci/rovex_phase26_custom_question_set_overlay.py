#!/usr/bin/env python3
"""Phase 26: add MiniCPM-backed custom question sets using the existing QBank schema."""
from __future__ import annotations
import base64, gzip, hashlib, subprocess, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
SHA="38c4c87a499a0bdeb1f9feb34129ddcdb5a517dcd009046fd2d0c9dec1d59c4d"
def fail(message): raise SystemExit("FATAL Phase26 custom question sets: "+message)
def main():
    if len(sys.argv)!=2: fail("usage: phase26 overlay <project-root>")
    project=Path(sys.argv[1]).resolve()
    src=project/"app/src/main/java/com/localqbank/library/MiniCpmCustomQuestionSet.kt"
    act=project/"app/src/main/java/com/localqbank/library/MiniCpmCustomQuestionSetActivity.kt"
    gradle=project/"app/build.gradle.kts"
    if src.is_file() and act.is_file():
        t=gradle.read_text(encoding="utf-8")
        if "versionCode = 838" in t and 'versionName = "8.3.752"' in t:
            print("PASS: Phase 26 custom question-set overlay already applied"); return
        fail("partial Phase 26 state detected; refusing to reapply or conceal drift")
    if src.exists() or act.exists(): fail("partial Phase 26 source files detected")
    encoded=(ROOT/".github/ci/payloads/phase26_custom_question_set.patch.b64").read_text(encoding="ascii").strip()
    try: patch=gzip.decompress(base64.b64decode(encoded,validate=True))
    except Exception as e: fail("patch payload decode failed: "+str(e))
    if hashlib.sha256(patch).hexdigest()!=SHA: fail("patch SHA-256 mismatch")
    result=subprocess.run(["patch","-p1","--batch","--forward"],cwd=project,input=patch,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    if result.returncode: fail("source patch did not apply cleanly:\n"+result.stdout.decode("utf-8","replace"))
    if not src.is_file() or not act.is_file(): fail("patch omitted required source files")
    print("PASS: Phase 26 custom question-set source patch applied")
if __name__=="__main__": main()
