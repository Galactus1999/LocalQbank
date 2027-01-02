#!/usr/bin/env python3
"""Phase 786: repair Activity startup coroutine ownership using lifecycleScope."""
from pathlib import Path
import sys

BASE = Path("app/src/main/java/com/localqbank/library")
ACTIVITIES = (
    "BenPdfImportActivity.kt", "CollectionActivity.kt", "GoogleSearchActivity.kt",
    "MiniCpmCustomQuestionSetActivity.kt", "MiniCpmWorkspaceActivity.kt",
    "QuizActivity.kt", "RovexOnlineActivity.kt", "SearchActivity.kt", "VisualLabActivity.kt",
)

def add_import(source: str, statement: str) -> str:
    if statement in source.splitlines():
        return source
    lines = source.splitlines(keepends=True)
    index = next((i for i, line in enumerate(lines) if line.startswith("package ")), None)
    if index is None:
        raise SystemExit(f"Cannot add {statement}: Kotlin package declaration missing")
    lines.insert(index + 1, "\n" + statement + "\n")
    return "".join(lines)

def patch(root: Path) -> None:
    for filename in ACTIVITIES:
        path = root / BASE / filename
        if not path.is_file():
            raise SystemExit(f"Phase 786 required Activity missing: {path}")
        source = path.read_text(encoding="utf-8")
        if "startupScope" not in source:
            if "lifecycleScope.launch {" not in source:
                raise SystemExit(f"Phase 786 {filename}: neither known defect nor repaired lifecycleScope state is present")
            source = add_import(source, "import androidx.lifecycle.lifecycleScope")
            source = add_import(source, "import kotlinx.coroutines.launch")
            path.write_text(source, encoding="utf-8")
            continue
        if source.count("startupScope.launch {") != 1:
            raise SystemExit(f"Phase 786 {filename}: expected exactly one startupScope.launch anchor")
        if source.count("startupScope.cancel()") != 1:
            raise SystemExit(f"Phase 786 {filename}: expected exactly one startupScope.cancel anchor")
        source = source.replace("startupScope.launch {", "lifecycleScope.launch {", 1)
        source = source.replace("startupScope.cancel()", "", 1)
        if "startupScope" in source:
            raise SystemExit(f"Phase 786 {filename}: unresolved startupScope reference remains")
        source = add_import(source, "import androidx.lifecycle.lifecycleScope")
        source = add_import(source, "import kotlinx.coroutines.launch")
        path.write_text(source, encoding="utf-8")

    flashcard = root / BASE / "FlashcardStudyActivity.kt"
    if not flashcard.is_file():
        raise SystemExit("Phase 786 FlashcardStudyActivity.kt is missing")
    source = flashcard.read_text(encoding="utf-8")
    statement = "import android.content.Context"
    if source.splitlines().count(statement) > 1:
        kept = False
        result = []
        for line in source.splitlines(keepends=True):
            if line.rstrip("\r\n") == statement:
                if kept:
                    continue
                kept = True
            result.append(line)
        source = "".join(result)
    if source.splitlines().count(statement) != 1:
        raise SystemExit("Phase 786 could not normalize FlashcardStudyActivity Context import")
    flashcard.write_text(source, encoding="utf-8")

    offenders = []
    for path in (root / BASE).glob("*.kt"):
        text = path.read_text(encoding="utf-8")
        if "startupScope" in text and "private val startupScope" not in text and "internal val startupScope" not in text:
            offenders.append(path.name)
    if offenders:
        raise SystemExit("Phase 786 unresolved startupScope references remain: " + ", ".join(sorted(offenders)))
    print("PASS: Phase 786 lifecycle-scoped startup readiness, duplicate Context import repair, and whole-project scope audit")

if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: rovex_786_activity_lifecycle_scope_overlay.py PROJECT_DIR")
    patch(Path(sys.argv[1]).resolve())
