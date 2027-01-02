#!/usr/bin/env python3
"""Phase 770: restore SRS rating controls after a successful card publication.

Palette ownership remains with the mainline Phase 765 overlay. This phase is
intentionally palette-neutral and only repairs the rating-control lifecycle.
"""
from pathlib import Path
import re
import sys

def is_downstream(text):
    match = re.search(r"versionCode\s*=\s*(\d+)", text)
    return bool(match and int(match.group(1)) >= 842 and 'versionName = "8.3.762"' in text)

BASE = Path("app/src/main/java/com/localqbank/library")
TEST = Path("app/src/test/java/com/localqbank/library")

def once(path: Path, old: str, new: str, label: str) -> None:
    source = path.read_text(encoding="utf-8")
    if new in source:
        return
    if source.count(old) != 1:
        raise SystemExit(f"FATAL Phase 770 {label}: expected one anchor, found {source.count(old)}")
    path.write_text(source.replace(old, new, 1), encoding="utf-8")

def patch(root: Path) -> None:
    root = root.resolve()
    gradle = root / "app/build.gradle.kts"
    g = gradle.read_text(encoding="utf-8")
    if 'versionCode = 843' in g and 'versionName = "8.3.757"' in g:
        g = g.replace("versionCode = 843", "versionCode = 844", 1).replace('versionName = "8.3.757"', 'versionName = "8.3.758"', 1)
        gradle.write_text(g, encoding="utf-8")
    elif not (('versionCode = 844' in g and 'versionName = "8.3.758"' in g) or is_downstream(g)):
        raise SystemExit("FATAL Phase 770 expected v8.3.757/code843")

    for name in ("RovexPhase22HomeAndStudyToolsContractTest.kt", "RovexQBankExplorerAndInteractiveGraphContractTest.kt"):
        p = root / TEST / name
        s = p.read_text(encoding="utf-8")
        if "versionCode must not regress below the current source baseline" in s:
            if r'versionName = \\"8.3.762\\"' not in s:
                raise SystemExit(f"FATAL Phase 770 selected-version contract mismatch: {name}")
        elif "versionCode = 844" not in s:
            if s.count("versionCode = 843") != 1 or s.count("8.3.757") != 1:
                raise SystemExit(f"FATAL Phase 770 stale version contract: {name}")
            p.write_text(s.replace("versionCode = 843", "versionCode = 844", 1).replace("8.3.757", "8.3.758", 1), encoding="utf-8")

    activity = root / BASE / "FlashcardStudyActivity.kt"
    once(activity,
         "        bookmark.isEnabled=true;mark.isEnabled=true\n        updateModeLabel();savePosition()}",
         "        bookmark.isEnabled=true;mark.isEnabled=true\n        setRatingControlsEnabled(true)\n        updateModeLabel();savePosition()}",
         "re-enable SRS controls after successful card publication")

    regression = root / TEST / "RovexPhase770FlashcardRatingRecoveryRegressionTest.kt"
    test = """package com.localqbank.library
import java.io.File
import org.junit.Assert.assertTrue
import org.junit.Test
class RovexPhase770FlashcardRatingRecoveryRegressionTest {
    @Test fun ratingControlsAreRestoredAfterTheNextCardIsPublished() {
        val a = File("src/main/java/com/localqbank/library/FlashcardStudyActivity.kt").readText()
        assertTrue(a.contains("setRatingControlsEnabled(false)"))
        val publish = a.substringAfter("bookmark.isEnabled=true;mark.isEnabled=true")
            .substringBefore("updateModeLabel();savePosition()}")
        assertTrue(publish.contains("setRatingControlsEnabled(true)"))
        assertTrue(a.contains("if (ratingInFlight || cardActionInFlight) return"))
    }
}
"""
    if regression.exists():
        if regression.read_text(encoding="utf-8") != test:
            raise SystemExit("FATAL Phase 770 regression test collision")
    else:
        regression.write_text(test, encoding="utf-8")

    print("PASS Phase 770: SRS rating controls recover after each successful review; Pixel palette remains owned by Phase 765.")

if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: phase770 <project-root>")
    patch(Path(sys.argv[1]))
