#!/usr/bin/env python3
"""Phase 785 APKG safety overlay contract and idempotence tests."""
from pathlib import Path
import importlib.util
import tempfile

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("phase785", ROOT / ".github/ci/rovex_785_apkg_import_safety_overlay.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

def main():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        base = root / "app/src/main/java/com/localqbank/library"
        base.mkdir(parents=True)
        target = base / "ApkgImporter.kt"
        target.write_text("""import com.github.luben.zstd.ZstdInputStream
object ApkgImporter {
    fun importFile() {
        if (declaredSize > 0L) checkFreeSpaceForApkg(context, declaredSize)
        context.contentResolver.openInputStream(uri).use { input ->
            FileOutputStream(temp).use { out ->
                    out.write(buf, 0, r)
                    n += r
            }
        }
        checkCancelled(control)
        check(temp.renameTo(work))
                    input.use { decoded -> FileOutputStream(dbFile).use{out->decoded.copyTo(out,1024*1024)} }
    }
    private class MediaResolver {
        private var extracted=0
        fun extract() {
                        input.use { decoded -> FileOutputStream(safe).use { output -> decoded.copyTo(output,512*1024) } }
        }
    }
    private fun checkFreeSpaceForApkg(context:Context,bytes:Long,zip:ZipFile?=null) {
        val mediaBytes = zip?.entries()?.asSequence()
            ?.filter { entry -> !entry.isDirectory && isMediaEntry(entry.name) }
            ?.sumOf { entry -> entry.size.takeIf { it >= 0L } ?: 0L }
            ?: 0L
        val required = bytes + mediaBytes + 64L * 1024L * 1024L
    }
}
""", encoding="utf-8")
        module.patch(root)
        result = target.read_text(encoding="utf-8")
        for marker in ("MAX_ARCHIVE_BYTES", "MAX_COLLECTION_DATABASE_BYTES", "MAX_MEDIA_FILE_BYTES",
                       "MAX_TOTAL_EXTRACTED_MEDIA_BYTES", "copyBounded", "temp.delete()", "Long.MAX_VALUE - total < size",
                       "Long.MAX_VALUE - total < value"):
            assert marker in result, marker
        kotlin_test = root / "app/src/test/java/com/localqbank/library/ApkgImportSafetyPolicyTest.kt"
        assert kotlin_test.is_file()
        assert "oversizedStreamIsRejectedAtTheFirstOverflowingChunk" in kotlin_test.read_text()
        before = {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}
        module.patch(root)
        after = {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}
        assert before == after, "Phase 785 overlay is not idempotent"
    print("PASS: Phase 785 bounds, overflow-safe estimates, JVM tests and idempotence")

if __name__ == "__main__":
    main()
