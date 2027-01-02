#!/usr/bin/env python3
"""Phase 771: publish the first flashcard before syncing its large session snapshot."""
from pathlib import Path
import re
import sys

def is_downstream(text):
    match = re.search(r"versionCode\s*=\s*(\d+)", text)
    return bool(match and int(match.group(1)) >= 842 and 'versionName = "8.3.762"' in text)

BASE = Path("app/src/main/java/com/localqbank/library")
TEST = Path("app/src/test/java/com/localqbank/library")

def once(path: Path, old: str, new: str, label: str) -> None:
    s = path.read_text(encoding="utf-8")
    if new in s: return
    if s.count(old) != 1:
        raise SystemExit(f"FATAL Phase 771 {label}: expected one anchor, found {s.count(old)}")
    path.write_text(s.replace(old, new, 1), encoding="utf-8")

def patch(root: Path) -> None:
    root = root.resolve()
    gradle = root / "app/build.gradle.kts"
    g = gradle.read_text(encoding="utf-8")
    if 'versionCode = 844' in g and 'versionName = "8.3.758"' in g:
        g = g.replace("versionCode = 844", "versionCode = 845", 1).replace('versionName = "8.3.758"', 'versionName = "8.3.759"', 1)
        gradle.write_text(g, encoding="utf-8")
    elif not (('versionCode = 845' in g and 'versionName = "8.3.759"' in g) or is_downstream(g)):
        raise SystemExit("FATAL Phase 771 expected v8.3.758/code844")

    for name in ("RovexPhase22HomeAndStudyToolsContractTest.kt", "RovexQBankExplorerAndInteractiveGraphContractTest.kt"):
        p = root / TEST / name
        s = p.read_text(encoding="utf-8")
        version_contract = r"""val versionCode = Regex("versionCode\\s*=\\s*(\\d+)").find(gradle)?.groupValues?.get(1)?.toIntOrNull() ?: 0
        assertTrue("Rovex versionCode must not regress below the current source baseline", versionCode >= 842)"""
        if "versionCode must not regress below the current source baseline" in s:
            # Phase 766 selects versionName from the current CI run. Keep this
            # downstream assertion synchronized with the selected Gradle source.
            selected_name = re.search(r'(?m)^\\s*versionName\\s*=\\s*"([^"]+)"', g)
            if not selected_name:
                raise SystemExit("FATAL Phase 771 cannot read selected versionName")
            version_name_pattern = re.compile(r'(versionName\\s*=\\s*\\\\?")([0-9]+\\.[0-9]+\\.[0-9]+)(\\\\?")')
            s, replacements = version_name_pattern.subn(
                lambda match: match.group(1) + selected_name.group(1) + match.group(3), s
            )
            if "versionName" in s and replacements == 0 and r'versionName = \\"' in s:
                raise SystemExit(f"FATAL Phase 771 unrecognized versionName assertion format: {name}")
            p.write_text(s, encoding="utf-8")
        else:
            if "versionCode = 845" not in s:
                if s.count("versionCode = 844") != 1 or s.count("8.3.758") != 1:
                    raise SystemExit(f"FATAL Phase 771 stale version contract: {name}")
                s = s.replace("versionCode = 844", "versionCode = 845", 1).replace("8.3.758", "8.3.759", 1)
                p.write_text(s, encoding="utf-8")
            once(p, 'assertTrue(gradle.contains("versionCode = 845"))', version_contract, "monotonic CI version contract")

    activity = root / BASE / "FlashcardStudyActivity.kt"
    # The initial stable-ID list can contain up to two million IDs. The old code
    # serialized it and called FileDescriptor.sync() before it even fetched/rendered
    # the first card. That put optional crash-recovery persistence on the first-card
    # critical path. Queue one immutable snapshot write after the first card lookup.
    once(activity,
         '       if(fresh||(old==null&&rs))persistSnapshot(rm,scope,rl,ids)\n',
         '       // Session snapshot persistence is deferred until after the first card lookup.\n',
         "remove synchronous initial snapshot write")
    once(activity,
         '       if(rest.size!=ids.size)persistSnapshot(rm,scope,rl,rest.toLongArray())\n       runOnUiThread{\n',
         '''       if(fresh || (old==null && rs) || rest.size!=ids.size) {
        val snapshot = rest.toLongArray()
        try {
         cardIo.execute {
          if(token==cardLoadGeneration.get()) persistSnapshot(rm,scope,rl,snapshot)
         }
        } catch (error: Exception) {
         ProductionCrashReporter.recordNonFatal(error,"FLASHCARD_SESSION_SNAPSHOT_QUEUE")
        }
       }
       runOnUiThread{
''',
         "defer snapshot write until after first card lookup")

    test = root / TEST / "FlashcardFirstCardLatencyRegressionTest.kt"
    content = '''package com.localqbank.library
import java.io.File
import org.junit.Assert.assertTrue
import org.junit.Test
class FlashcardFirstCardLatencyRegressionTest {
    @Test fun firstCardLookupPrecedesQueuedSnapshotDurabilityWork() {
        val a = File("src/main/java/com/localqbank/library/FlashcardStudyActivity.kt").readText()
        val refresh = a.substringAfter("private fun refreshCardData()").substringBefore("private fun runCardDb(")
        val lookup = refresh.indexOf("worker.cardById")
        val queuedWrite = refresh.indexOf("cardIo.execute {")
        val publish = refresh.indexOf("runOnUiThread{")
        assertTrue("The card must be fetched before snapshot persistence is queued", lookup >= 0 && queuedWrite > lookup)
        assertTrue("The first-card UI publication must not wait for snapshot fsync", publish > queuedWrite)
        assertTrue(refresh.contains("persistSnapshot(rm,scope,rl,snapshot)"))
        assertTrue(refresh.contains("if(token==cardLoadGeneration.get())"))
        assertTrue(!refresh.contains("if(fresh||(old==null&&rs))persistSnapshot(rm,scope,rl,ids)"))
    }
}
'''
    if test.exists():
        if test.read_text(encoding="utf-8") != content:
            raise SystemExit("FATAL Phase 771 test collision")
    else:
        test.write_text(content, encoding="utf-8")
    print("PASS Phase 771: first card lookup/publication is no longer blocked by synchronous snapshot fsync.")

if __name__ == "__main__":
    if len(sys.argv) != 2: raise SystemExit("usage: phase771 <project-root>")
    patch(Path(sys.argv[1]))
