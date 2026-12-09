#!/usr/bin/env python3
"""Phase 18: migrate test fixtures off Kotlin 2.3+ error-level createTempDir API."""
from pathlib import Path
import sys

root = Path(sys.argv[1])
rel = Path("app/src/test/java/com/localqbank/library/FlashcardImageUriPolicyTest.kt")
path = root / rel
if not path.is_file():
    raise SystemExit(f"Phase 18: expected test source missing: {rel}")

source = path.read_text()
old_import = "import java.io.File\n"
if source.count(old_import) != 1:
    raise SystemExit("Phase 18: expected exactly one java.io.File import")
source = source.replace(old_import, old_import + "import java.nio.file.Files\n", 1)

replacements = {
    'createTempDir(prefix = "flashcard-media-")': 'Files.createTempDirectory("flashcard-media-").toFile()',
    'createTempDir(prefix = "flashcard-parent-")': 'Files.createTempDirectory("flashcard-parent-").toFile()',
}
for old, new in replacements.items():
    count = source.count(old)
    expected = 2 if "media" in old else 1
    if count != expected:
        raise SystemExit(f"Phase 18: expected {expected} occurrences of {old!r}, found {count}")
    source = source.replace(old, new)

if "createTempDir(" in source:
    raise SystemExit("Phase 18: deprecated createTempDir call remains")
path.write_text(source)
print("PASS: Phase 18 secure JDK temp-directory API migration applied (3 fixtures)")
