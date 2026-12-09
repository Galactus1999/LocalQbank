#!/usr/bin/env python3
"""Phase 17: tighten native cleanup and model-file identity checks."""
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

gen = base + "BenLiteRtLmGenerator.kt"
patch(gen, "import kotlinx.coroutines.channels.ProducerScope\n", "", "remove unused channel scope import")
dollar = chr(36)
old_telemetry = 'BenNeuralTelemetry.error("Ben SLM (\\' + dollar + '{selected.name}): \\' + dollar + '{error.javaClass.simpleName}")'
new_telemetry = 'BenNeuralTelemetry.error("Ben SLM (" + selected.name + "): " + error.javaClass.simpleName)'
patch(gen, old_telemetry, new_telemetry, "correct Kotlin telemetry interpolation")
generator_path = root / gen
generator_source = generator_path.read_text()
cancel_call = "runCatching { active.cancelProcess() }"
if generator_source.count(cancel_call) != 2:
    raise SystemExit("Expected the two active cancellation hooks before cleanup hardening")
generator_path.write_text(generator_source.replace(cancel_call, "cancelQuietly(active)"))
patch(gen, "runCatching { conversation?.cancelProcess() }", "conversation?.let { cancelQuietly(it) }", "narrow cancellation cleanup")
patch(gen, "runCatching { oldConversation?.close() }", "closeQuietly(oldConversation)", "narrow conversation close")
patch(gen, "runCatching { oldEngine?.close() }", "closeQuietly(oldEngine)", "narrow engine close")
patch(gen,
"""    override fun close() {
        if (!closed.compareAndSet(false, true)) return
        runCatching { runBlocking(nativeDispatcher) { mutex.withLock { closeLocked() } } }
        nativeDispatcher.close()
    }

    companion object {
""",
"""    private fun cancelQuietly(value: Conversation) {
        try { value.cancelProcess() } catch (_: Exception) { }
    }

    private fun closeQuietly(value: AutoCloseable?) {
        if (value == null) return
        try { value.close() } catch (_: Exception) { }
    }

    override fun close() {
        if (!closed.compareAndSet(false, true)) return
        try {
            runBlocking(nativeDispatcher) { mutex.withLock { closeLocked() } }
        } catch (_: Exception) {
            // Cleanup errors are reported by LiteRT telemetry; do not swallow Errors/OOM.
        } finally {
            nativeDispatcher.close()
        }
    }

    companion object {
""", "narrow native cleanup failure handling")

patch(base + "BenNeuralModelManager.kt",
"""        if (!file.isFile || file.length() <= 0L) return null
""",
"""        if (!file.isFile || file.length() <= 0L) return null
        if (profile.expectedSizeBytes != null && file.length() != profile.expectedSizeBytes) return null
""", "reject truncated or replaced pinned model file")
patch(base + "BenModelLabActivity.kt", "IMPORT MINICPM5-1B • ~840 MB", "IMPORT MINICPM5-1B • 793 MB", "correct official artifact download size")
# The direct Activity-owned runtime was never called by production code; Model Lab already
# uses the isolated IPC service. Remove this second Engine owner to enforce one native owner.
direct_session = root / (base + "BenLiteRtLmDirectSession.kt")
if direct_session.exists():
    direct_session.unlink()

print("PASS: Phase 17 cleanup, installed-model identity and UI size audit applied")
