#!/usr/bin/env python3
"""Fixture and idempotence test for Phase 771."""
from pathlib import Path
import importlib.util
import tempfile

SCRIPT = Path(__file__).resolve().parents[2] / ".github/ci/rovex_771_flashcard_first_card_latency_overlay.py"
spec = importlib.util.spec_from_file_location("phase771", SCRIPT)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

def put(root, path, text):
    p = root / path
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")

def main():
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        put(root, "app/build.gradle.kts", 'versionCode = 844\nversionName = "8.3.758"\n')
        put(root, "app/src/main/java/com/localqbank/library/FlashcardStudyActivity.kt",
             '''private fun refreshCardData() {
       if(fresh||(old==null&&rs))persistSnapshot(rm,scope,rl,ids)
       val rest=ids.toMutableList()
       while(pos<rest.size&&card==null){card=worker.cardById(rest[pos]);if(card==null)rest.removeAt(pos)}
       if(rest.size!=ids.size)persistSnapshot(rm,scope,rl,rest.toLongArray())
       runOnUiThread{
       }
    }
    private fun runCardDb(block: () -> Unit) {}
''')
        for n in ("RovexPhase22HomeAndStudyToolsContractTest.kt","RovexQBankExplorerAndInteractiveGraphContractTest.kt"):
            put(root, "app/src/test/java/com/localqbank/library/"+n, 'assertTrue(gradle.contains("versionCode = 844"))\nassertTrue(gradle.contains("versionName = \\"8.3.758\\""))\n')
        module.patch(root)
        first = {str(p.relative_to(root)): p.read_bytes() for p in root.rglob("*") if p.is_file()}
        module.patch(root)
        second = {str(p.relative_to(root)): p.read_bytes() for p in root.rglob("*") if p.is_file()}
        assert first == second, "Phase 771 must be idempotent"
        src = (root/"app/src/main/java/com/localqbank/library/FlashcardStudyActivity.kt").read_text()
        assert src.index("worker.cardById") < src.index("cardIo.execute {") < src.index("runOnUiThread{")
        assert "versionCode = 845" in (root/"app/build.gradle.kts").read_text()
        for n in ("RovexPhase22HomeAndStudyToolsContractTest.kt","RovexQBankExplorerAndInteractiveGraphContractTest.kt"):
            contract = (root/"app/src/test/java/com/localqbank/library"/n).read_text()
            assert "versionCode must not regress below the current source baseline" in contract
            assert "8.3.759" in contract
    print("PASS Phase 771 fixture and idempotence")

if __name__ == "__main__":
    main()
