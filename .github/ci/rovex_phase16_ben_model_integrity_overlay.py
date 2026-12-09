#!/usr/bin/env python3
"""Phase 16: exact MiniCPM5 artifact verification and compiler regression repair."""
from pathlib import Path
import sys
root = Path(sys.argv[1])
base = "app/src/main/java/com/localqbank/library/"
def patch(rel, old, new, label):
    path = root / rel
    source = path.read_text()
    n = source.count(old)
    if n != 1:
        raise SystemExit(f"{label}: expected exactly one match, found {n} in {rel}")
    path.write_text(source.replace(old, new, 1))

# Fix a real compile error found in CI logs: Error is not a subtype of Exception.
patch(base + "BenInferenceProcessService.kt",
"""        } catch (error: Exception) {
            if (error is Error) throw error
            if (control.cancelled.get() || error is CancellationException) sendTerminal(control, cancelled = true)
""",
"""        } catch (error: Exception) {
            if (control.cancelled.get() || error is CancellationException) sendTerminal(control, cancelled = true)
""", "Kotlin impossible type-check compile failure")

# The official MiniCPM5-1B INT4 LiteRT artifact is 792,619,648 bytes.
# Pin its SHA-256 from the byte-identical upstream mirror metadata; hash while copying,
# avoiding a second 793 MB read. This rejects wrong-model files renamed to the same extension.
patch(base + "BenNeuralModelRegistry.kt",
"""        val offline: Boolean = true,
        val thinkingEnabled: Boolean = false,
""",
"""        val offline: Boolean = true,
        val expectedSizeBytes: Long? = null,
        val expectedSha256: String? = null,
        val thinkingEnabled: Boolean = false,
""", "model profile integrity metadata")
patch(base + "BenNeuralModelRegistry.kt",
"""        estimatedModelMb = 840,
        // Provisional admission estimate, not a measured device RSS figure.
        // Includes weights, runtime arenas, activations and a modest 2K context.
        estimatedRuntimeMb = 2300,
        recommendedMaxSequenceLength = 2048,
""",
"""        estimatedModelMb = 840,
        expectedSizeBytes = 792_619_648L,
        expectedSha256 = "ee1b70697ef583c46d26df5772055946d4ca2a9a80b059149bb51f4ab9646863",
        // Provisional admission estimate; not a measured device RSS figure.
        estimatedRuntimeMb = 2300,
        // This LiteRT bundle is published with a 1,024-token KV-cache default.
        recommendedMaxSequenceLength = 1024,
""", "pin MiniCPM5 official bundle identity and context")

patch(base + "BenNeuralModelManager.kt",
"""import java.io.FileOutputStream
""",
"""import java.io.FileOutputStream
import java.security.MessageDigest
""", "SHA-256 import")
patch(base + "BenNeuralModelManager.kt",
"""        var total = 0L
        val maxBytes = (profile.estimatedModelMb + 64).toLong() * 1024L * 1024L
        return runCatching {
            resolver.openInputStream(uri)?.use { input ->
                FileOutputStream(temp).use { output ->
                    val buffer = ByteArray(64 * 1024)
                    while (true) {
                        val read = input.read(buffer)
                        if (read < 0) break
                        total += read
                        if (total > maxBytes) throw IllegalArgumentException("Model artifact exceeds safe size limit")
                        output.write(buffer, 0, read)
                    }
                    output.fd.sync()
                }
            } ?: return null
            if (total <= 0L) return null
""",
"""        var total = 0L
        val digest = MessageDigest.getInstance("SHA-256")
        val maxBytes = (profile.estimatedModelMb + 64).toLong() * 1024L * 1024L
        return runCatching {
            resolver.openInputStream(uri)?.use { input ->
                FileOutputStream(temp).use { output ->
                    val buffer = ByteArray(64 * 1024)
                    while (true) {
                        val read = input.read(buffer)
                        if (read < 0) break
                        total += read
                        if (total > maxBytes) throw IllegalArgumentException("Model artifact exceeds safe size limit")
                        digest.update(buffer, 0, read)
                        output.write(buffer, 0, read)
                    }
                    output.fd.sync()
                }
            } ?: return null
            if (total <= 0L) return null
            if (profile.expectedSizeBytes != null && total != profile.expectedSizeBytes)
                throw IllegalArgumentException("Unexpected model artifact size")
            val actualSha256 = digest.digest().joinToString("") { "%02x".format(it) }
            if (profile.expectedSha256 != null && !actualSha256.equals(profile.expectedSha256, ignoreCase = true))
                throw IllegalArgumentException("Model artifact SHA-256 mismatch")
""", "streaming model SHA-256 verification")
patch(base + "BenNeuralModelManager.kt",
"""                    input.read(header) == 8 && header.contentEquals(byteArrayOf(0x4c,0x49,0x54,0x45,0x52,0x54,0x4c,0x4d))
""",
"""                    input.read(header) == 8 &&
                        header.contentEquals(byteArrayOf(0x4c,0x49,0x54,0x45,0x52,0x54,0x4c,0x4d)) &&
                        (profile.expectedSizeBytes == null || file.length() == profile.expectedSizeBytes)
""", "LiteRT format and exact size validation")

print("PASS: Phase 16 compile repair and pinned model artifact integrity checks applied")
