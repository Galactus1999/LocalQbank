#!/usr/bin/env python3
"""Phase 785: hard resource bounds for APKG archive staging and nested decompression."""
from pathlib import Path
import sys

BASE = Path("app/src/main/java/com/localqbank/library")

def replace_once(path: Path, old: str, new: str, label: str) -> None:
    text = path.read_text(encoding="utf-8")
    if new in text:
        return
    count = text.count(old)
    if count != 1:
        raise SystemExit(f"{label}: expected one anchor in {path}, found {count}")
    path.write_text(text.replace(old, new, 1), encoding="utf-8")

def patch(root: Path) -> None:
    file = root / BASE / "ApkgImporter.kt"
    imp = "import com.github.luben.zstd.ZstdInputStream\n"
    policy = imp + """
/** Finite resource ceilings for untrusted APKG archives and nested Zstandard streams. */
internal object ApkgImportSafetyPolicy {
    const val MAX_ARCHIVE_BYTES = 8L * 1024L * 1024L * 1024L
    const val MAX_COLLECTION_DATABASE_BYTES = 4L * 1024L * 1024L * 1024L
    const val MAX_MEDIA_FILE_BYTES = 1L * 1024L * 1024L * 1024L
    const val MAX_TOTAL_EXTRACTED_MEDIA_BYTES = 8L * 1024L * 1024L * 1024L
    const val MIN_FREE_SPACE_RESERVE_BYTES = 128L * 1024L * 1024L

    @Throws(java.io.IOException::class)
    fun copyBounded(input: java.io.InputStream, output: java.io.OutputStream, limit: Long,
                    checkCancelled: (() -> Unit)? = null): Long {
        require(limit >= 0L) { "Negative APKG output limit" }
        val buffer = ByteArray(256 * 1024)
        var copied = 0L
        while (true) {
            checkCancelled?.invoke()
            val count = input.read(buffer)
            if (count < 0) break
            if (count == 0) continue
            if (count.toLong() > limit - copied) {
                throw java.io.IOException("APKG decompressed data exceeds configured safety limit: " + limit)
            }
            output.write(buffer, 0, count)
            copied += count.toLong()
        }
        return copied
    }
}
"""
    replace_once(file, imp, policy, "add bounded stream policy")
    replace_once(file,
        "        context.contentResolver.openInputStream(uri).use { input ->\n",
        "        try {\n            context.contentResolver.openInputStream(uri).use { input ->\n",
        "clean partial APKG archive on staging failure")
    replace_once(file,
        "        }\n        checkCancelled(control)\n        check(temp.renameTo(work))",
        "        }\n            checkCancelled(control)\n        } catch (error: Exception) {\n            temp.delete()\n            throw error\n        }\n        check(temp.renameTo(work))",
        "remove partial APKG on cancellation or copy failure")
    replace_once(file,
        "        if (declaredSize > 0L) checkFreeSpaceForApkg(context, declaredSize)\n",
        """        require(declaredSize <= 0L || declaredSize <= ApkgImportSafetyPolicy.MAX_ARCHIVE_BYTES) {
            "APKG archive exceeds the configured import safety limit."
        }
        if (declaredSize > 0L) checkFreeSpaceForApkg(context, declaredSize)
""", "cap declared archive size")
    replace_once(file,
        "                    out.write(buf, 0, r)\n                    n += r\n",
        """                    if (r.toLong() > ApkgImportSafetyPolicy.MAX_ARCHIVE_BYTES - n) {
                        throw java.io.IOException("APKG archive exceeds the configured import safety limit.")
                    }
                    out.write(buf, 0, r)
                    n += r.toLong()
""", "cap actual staged archive size")
    replace_once(file,
        "                    input.use { decoded -> FileOutputStream(dbFile).use{out->decoded.copyTo(out,1024*1024)} }\n",
        """                    input.use { decoded ->
                        FileOutputStream(dbFile).use { out ->
                            ApkgImportSafetyPolicy.copyBounded(decoded, out,
                                ApkgImportSafetyPolicy.MAX_COLLECTION_DATABASE_BYTES,
                                checkCancelled = { checkCancelled(control) })
                        }
                    }
""", "cap decompressed collection database")
    replace_once(file, "        private var extracted=0\n",
        "        private var extracted=0\n        private var totalExtractedBytes=0L\n",
        "track cumulative extracted media")
    replace_once(file,
        "                        input.use { decoded -> FileOutputStream(safe).use { output -> decoded.copyTo(output,512*1024) } }\n",
        """                        val remaining = ApkgImportSafetyPolicy.MAX_TOTAL_EXTRACTED_MEDIA_BYTES - totalExtractedBytes
                        require(remaining > 0L) { "APKG media extraction reached the cumulative safety limit." }
                        val limit = minOf(ApkgImportSafetyPolicy.MAX_MEDIA_FILE_BYTES, remaining)
                        input.use { decoded ->
                            FileOutputStream(safe).use { output ->
                                val copied = ApkgImportSafetyPolicy.copyBounded(decoded, output, limit,
                                    checkCancelled = { ApkgImporter.checkCancelled(control) })
                                totalExtractedBytes += copied
                            }
                        }
""", "cap individual and cumulative media extraction")
    replace_once(file,
        """        val mediaBytes = zip?.entries()?.asSequence()
            ?.filter { entry -> !entry.isDirectory && isMediaEntry(entry.name) }
            ?.sumOf { entry -> entry.size.takeIf { it >= 0L } ?: 0L }
            ?: 0L
""",
        """        val mediaBytes = zip?.entries()?.asSequence()
            ?.filter { entry -> !entry.isDirectory && isMediaEntry(entry.name) }
            ?.fold(0L) { total, entry ->
                val size = entry.size.takeIf { it > 0L } ?: 0L
                if (Long.MAX_VALUE - total < size) Long.MAX_VALUE else total + size
            }
            ?: 0L
""", "make media size estimate overflow-safe")
    replace_once(file,
        "        val required = bytes + mediaBytes + 64L * 1024L * 1024L\n",
        """        val required = listOf(bytes, mediaBytes, ApkgImportSafetyPolicy.MIN_FREE_SPACE_RESERVE_BYTES)
            .fold(0L) { total, value ->
                if (Long.MAX_VALUE - total < value) Long.MAX_VALUE else total + value
            }
""", "make free-space requirement overflow-safe")

    test = root / "app/src/test/java/com/localqbank/library/ApkgImportSafetyPolicyTest.kt"
    test.parent.mkdir(parents=True, exist_ok=True)
    test.write_text("""package com.localqbank.library

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.ByteArrayInputStream
import java.io.ByteArrayOutputStream
import java.io.IOException

class ApkgImportSafetyPolicyTest {
    @Test fun exactLimitIsAccepted() {
        val output = ByteArrayOutputStream()
        val copied = ApkgImportSafetyPolicy.copyBounded(ByteArrayInputStream(byteArrayOf(1, 2, 3)), output, 3)
        assertEquals(3L, copied)
        assertTrue(output.toByteArray().contentEquals(byteArrayOf(1, 2, 3)))
    }

    @Test fun zeroLimitAcceptsOnlyEmptyStream() {
        assertEquals(0L, ApkgImportSafetyPolicy.copyBounded(ByteArrayInputStream(byteArrayOf()), ByteArrayOutputStream(), 0))
        var rejected = false
        try { ApkgImportSafetyPolicy.copyBounded(ByteArrayInputStream(byteArrayOf(1)), ByteArrayOutputStream(), 0) }
        catch (_: IOException) { rejected = true }
        assertTrue("non-empty stream must be rejected at zero limit", rejected)
    }

    @Test fun oversizedStreamIsRejectedAtTheFirstOverflowingChunk() {
        val output = ByteArrayOutputStream()
        var rejected = false
        try { ApkgImportSafetyPolicy.copyBounded(ByteArrayInputStream(ByteArray(300 * 1024)), output, 256L * 1024L) }
        catch (_: IOException) { rejected = true }
        assertTrue("oversized stream must fail", rejected)
        assertEquals(256 * 1024, output.size())
    }

    @Test fun cancellationIsCheckedBeforeReading() {
        var rejected = false
        try {
            ApkgImportSafetyPolicy.copyBounded(ByteArrayInputStream(byteArrayOf(1)), ByteArrayOutputStream(), 10,
                checkCancelled = { throw IOException("cancelled") })
        } catch (_: IOException) { rejected = true }
        assertTrue("cancelled copy must stop", rejected)
    }
}
""", encoding="utf-8")

def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("usage: rovex_785_apkg_import_safety_overlay.py <project-root>")
    patch(Path(sys.argv[1]).resolve())
    print("PASS: Phase 785 bounded APKG staging and decompression")

if __name__ == "__main__":
    main()
