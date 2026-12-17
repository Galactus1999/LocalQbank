#!/usr/bin/env python3
"""Phase 29B: finish MiniCPM model admission, telemetry migration and UI recovery."""
from __future__ import annotations
import sys
from pathlib import Path

def patch(path: Path, old: str, new: str, label: str) -> None:
    text = path.read_text(encoding="utf-8")
    if new in text:
        return
    if text.count(old) != 1:
        detail = ""
        if label == "process-local model hash cache":
            start = text.find("fun verifyInstalled")
            detail = "\\nVerifier source:\\n" + (text[start:start + 1800] if start >= 0 else "method not found")
        raise SystemExit(f"Phase 29B: expected one {label} anchor in {path}, found {text.count(old)}" + detail)
    path.write_text(text.replace(old, new, 1), encoding="utf-8")

def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("usage: phase29b_overlay.py <generated-project-root>")
    root = Path(sys.argv[1]).resolve()
    base = root / "app/src/main/java/com/localqbank/library"
    store = base / "MiniCpmModelStore.kt"
    service = base / "MiniCpmInferenceService.kt"
    workspace = base / "MiniCpmWorkspaceActivity.kt"
    analytics = base / "MiniCpmAnalytics.kt"
    policy = base / "MiniCpmResourcePolicy.kt"
    controller = base / "MiniCpmInferenceController.kt"
    conversation = base / "MiniCpmConversationStore.kt"
    instrumented = root / "app/src/androidTest/java/com/localqbank/library/MiniCpmRealModelInstrumentedTest.kt"
    unit = root / "app/src/test/java/com/localqbank/library/MiniCpmPhase29RuntimeTest.kt"

    patch(store,
'''    fun verifyInstalled(): Installed? {
''',
'''    fun verifyInstalled(forceHash: Boolean = false): Installed? {
''', "force-hash verifier signature")
    patch(store,
'''        if (!forceHash && (verifiedFingerprint == key || (
                integrityPrefs.getString(KEY_FINGERPRINT, null) == key &&
                    integrityPrefs.getString(KEY_SHA256, null).equals(current.profile.expectedSha256, ignoreCase = true)
            ))) {
            verifiedFingerprint = key
            return current
        }
''',
'''        if (verifiedFingerprint == key) return current
        if (!forceHash && integrityPrefs.getString(KEY_FINGERPRINT, null) == key &&
            integrityPrefs.getString(KEY_SHA256, null).equals(current.profile.expectedSha256, ignoreCase = true)) {
            verifiedFingerprint = key
            return current
        }
''', "process-local model hash cache")
    patch(store,
'''            val committed = verifyInstalled() ?: error("Migrated MiniCPM model failed post-commit SHA-256 validation")
''',
'''            val committed = verifyInstalled(forceHash = true) ?: error("Migrated MiniCPM model failed post-commit SHA-256 validation")
''', "post-migration independent hash")
    patch(service,
'''            val installed = withContext(Dispatchers.IO) { modelStore.verifyInstalled() }
''',
'''            val installed = withContext(Dispatchers.IO) { modelStore.verifyInstalled(forceHash = true) }
''', "isolated-process full model verification")
    if instrumented.is_file:
        text = instrumented.read_text(encoding="utf-8")
        text2 = text.replace("store.verifyInstalled()", "store.verifyInstalled(forceHash = true)")
        if text2 != text:
            instrumented.write_text(text2, encoding="utf-8")

    patch(analytics,
'''/** Cross-process, privacy-minimal MiniCPM telemetry; counts/latency only, never prompts or answers. */
class MiniCpmAnalytics(context: Context) {
    private val directory = File(context.applicationContext.filesDir, "minicpm")
''',
'''/** Cross-process, privacy-minimal MiniCPM telemetry. Migrates legacy minicpm_analytics counts; never prompts or answers. */
class MiniCpmAnalytics(context: Context) {
    private val appContext = context.applicationContext
    private val legacyPrefs = appContext.getSharedPreferences("minicpm_analytics", Context.MODE_PRIVATE)
    private val directory = File(appContext.filesDir, "minicpm")
''', "legacy analytics namespace and migration source")
    if "legacyPrefs.getLong(KEY_REQUESTS" not in analytics.read_text(encoding="utf-8"):
        patch(analytics,
'''    private fun readUnlocked(): JSONObject = runCatching {
        if (!base.isFile) JSONObject() else atomic.openRead().bufferedReader(Charsets.UTF_8).use { JSONObject(it.readText()) }
    }.getOrElse { JSONObject() }
''',
'''    private fun readUnlocked(): JSONObject = runCatching {
        if (base.isFile) {
            atomic.openRead().bufferedReader(Charsets.UTF_8).use { JSONObject(it.readText()) }
        } else {
            // First successful write migrates the legacy counters into the cross-process AtomicFile.
            JSONObject().apply {
                put(KEY_REQUESTS, legacyPrefs.getLong("requests", 0L))
                put(KEY_SUCCESSES, legacyPrefs.getLong("successes", 0L))
                put(KEY_FAILURES, legacyPrefs.getLong("failures", 0L))
                put(KEY_OUTPUT_CHARS, legacyPrefs.getLong("output_characters", 0L))
                put(KEY_TOTAL_LATENCY, legacyPrefs.getLong("total_latency_ms", 0L))
                put(KEY_LAST_LATENCY, legacyPrefs.getLong("last_latency_ms", 0L))
            }
        }
    }.getOrElse { JSONObject() }
''', "legacy analytics counter migration")

    patch(workspace,
'''            setStatus("Validating and importing MiniCPM model…")
            activeGeneration?.cancelAndJoin()
            controller?.close(); controller = null
            val result = withContext(Dispatchers.IO) { runCatching { modelStore.importModel(uri) } }
''',
'''            setStatus("Validating and importing MiniCPM model…")
            modelVerified = false
            modelCheckComplete = false
            sendButton.isEnabled = false
            activeGeneration?.cancelAndJoin()
            controller?.close(); controller = null
            val result = withContext(Dispatchers.IO) { runCatching { modelStore.importModel(uri) } }
            modelVerified = result.isSuccess || withContext(Dispatchers.IO) { runCatching { modelStore.verifyInstalled() }.getOrNull() != null }
            modelCheckComplete = true
            sendButton.isEnabled = true
''', "import admission lock")
    patch(workspace,
'''                            is MiniCpmInferenceController.Event.Failed -> {
                                failureReason = event.reason
''',
'''                            is MiniCpmInferenceController.Event.Failed -> {
                                failureReason = event.reason
                                if (event.reason.contains("SHA-256", ignoreCase = true)) modelVerified = false
''', "workspace model integrity failure state")
    patch(service,
'''else runCatching { File("/proc/${android.os.Process.myPid()}/cmdline").readText().trim() }.getOrDefault("")''',
'''else runCatching { File("/proc/${android.os.Process.myPid()}/cmdline").readText().replace(0.toChar().toString(), "").trim() }.getOrDefault("")''',
        "legacy Android process-name NUL normalization")
    # Phase 25 already owns the single ConversationConfig output cap. Do not
    # inject a second named argument; Phase 29B removes the unsupported
    # per-message override when migrating to the pinned 0.18.0 Flow API.
    patch(service,
'''                        active.sendMessageStream(Contents.of(Content.Text(prompt)), maxOutputToken = MiniCpmContextBudget.MAX_OUTPUT_TOKENS).collect { result ->
                            result.contents.contents.filterIsInstance<Content.Text>().forEach { part ->
                                output.append(part.text)
                                reply(replyTo, REPLY_TOKEN, requestId, part.text)
                            }
                        }
''',
'''                        active.sendMessageAsync(Contents.of(Content.Text(prompt))).collect { result ->
                            val chunk = result.toString()
                            if (chunk.isNotEmpty()) {
                                output.append(chunk)
                                reply(replyTo, REPLY_TOKEN, requestId, chunk)
                            }
                        }
''', "LiteRT-LM 0.18.0 async Flow streaming API")
    service_text = service.read_text(encoding="utf-8")
    if service_text.count("maxOutputToken = MiniCpmContextBudget.MAX_OUTPUT_TOKENS") != 1 or "maxOutputToken = selected.maxOutputTokens" in service_text:
        raise SystemExit("Phase 29B: expected exactly one Phase 25 ConversationConfig decode cap after removing the per-message override")
    patch(policy,
'''    fun forceStop() { prefs.edit().putBoolean("enabled", false).putBoolean("workspace_foreground", false).putInt("consecutive_failures", 0).commit() }''',
'''    val circuitResetGeneration: Long get() = prefs.getLong("circuit_reset_generation", 0L)
    fun forceStop() { prefs.edit().putBoolean("enabled", false).putBoolean("workspace_foreground", false).putInt("consecutive_failures", 0).putLong("circuit_reset_generation", circuitResetGeneration + 1L).commit() }
    fun resetFailuresFromHost() { prefs.edit().putInt("consecutive_failures", 0).apply() }''', "explicit circuit-reset generation")
    patch(controller,
'''                    putBoolean(MiniCpmInferenceService.KEY_FOREGROUND, MiniCpmResourcePolicy(app).workspaceForeground)
''',
'''                    putBoolean(MiniCpmInferenceService.KEY_FOREGROUND, MiniCpmResourcePolicy(app).workspaceForeground)
                    putLong(MiniCpmInferenceService.KEY_RESET_GENERATION, MiniCpmResourcePolicy(app).circuitResetGeneration)
''', "reset generation IPC argument")
    patch(service,
'''    private val nativeCancelQueued = AtomicBoolean(false)
''',
'''    private val nativeCancelQueued = AtomicBoolean(false)
    @Volatile private var lastResetGeneration = 0L
''', "service reset generation fence")
    patch(service,
'''        policy.setEnabled(message.data.getBoolean(KEY_ENABLED, false))
        policy.setWorkspaceForeground(message.data.getBoolean(KEY_FOREGROUND, false))
''',
'''        val resetGeneration = message.data.getLong(KEY_RESET_GENERATION, 0L)
        if (resetGeneration != lastResetGeneration) {
            policy.resetFailuresFromHost()
            lastResetGeneration = resetGeneration
        }
        policy.setEnabled(message.data.getBoolean(KEY_ENABLED, false))
        policy.setWorkspaceForeground(message.data.getBoolean(KEY_FOREGROUND, false))
''', "service-side explicit circuit reset")
    patch(service,
'''        const val KEY_FOREGROUND = "foreground"
''',
'''        const val KEY_FOREGROUND = "foreground"
        const val KEY_RESET_GENERATION = "reset_generation"
''', "reset generation IPC key")
    patch(conversation,
'''        if (!base.isFile) emptyList() else JSONArray(base.readText()).let { array ->
''',
'''        if (!base.isFile) emptyList() else atomic.openRead().bufferedReader(Charsets.UTF_8).use { JSONArray(it.readText()) }.let { array ->
''', "AtomicFile crash-safe conversation restore")

    if unit.is_file:
        text = unit.read_text(encoding="utf-8")
        if 'assertTrue(store.contains("if (verifiedFingerprint == key) return current"))' not in text:
            marker = '''        assertTrue(store.contains("fun verifyInstalled(forceHash: Boolean = false)"))
'''
            if marker not in text:
                text = text.replace('''        assertTrue(store.contains("MiniCpmModelIntegrity.verify(current.file, current.profile)"))
''', '''        assertTrue(store.contains("MiniCpmModelIntegrity.verify(current.file, current.profile)"))
        assertTrue(store.contains("fun verifyInstalled(forceHash: Boolean = false)"))
        assertTrue(store.contains("if (verifiedFingerprint == key) return current"))
''', 1)
            else:
                text = text.replace(marker, marker + '''        assertTrue(store.contains("if (verifiedFingerprint == key) return current"))
''', 1)
        lines = [line for line in text.splitlines() if 'assertTrue(workspace.contains("contains("SHA-256"' not in line]
        text = "\n".join(lines) + "\n"
        if 'assertTrue(workspace.contains("sendButton.isEnabled = false"))' not in text:
            text = text.replace('''        assertTrue(workspace.contains("CANCEL GENERATION"))
''', '''        assertTrue(workspace.contains("CANCEL GENERATION"))
        assertTrue(workspace.contains("sendButton.isEnabled = false"))
''', 1)
        if 'assertTrue(workspace.contains("event.reason.contains"))' not in text:
            text = text.replace('''        assertTrue(workspace.contains("CANCEL GENERATION"))
''', '''        assertTrue(workspace.contains("CANCEL GENERATION"))
        assertTrue(workspace.contains("event.reason.contains"))
''', 1)

        # Keep generated tests aligned with the pinned LiteRT-LM 0.18.0 API.
        old_stream = 'assertTrue(service.contains("sendMessageStream("))'
        new_stream = 'assertTrue(service.contains("sendMessageAsync("))\n        assertFalse(service.contains("sendMessageStream("))'
        if old_stream in text:
            text = text.replace(old_stream, new_stream, 1)
        if 'assertFalse(service.contains("sendMessageStream("))' not in text:
            raise SystemExit("Phase 29B: runtime test is missing the LiteRT-LM 0.18.0 streaming contract")
        # SharedPreferences is read-only legacy migration input, never the ongoing
        # cross-process persistence owner; writes remain AtomicFile + OS file lock.
        old_analytics = 'assertFalse(source.contains("getSharedPreferences"))'
        new_analytics = '''assertTrue(source.contains("legacyPrefs.getLong(\\\"requests\\\""))
        assertTrue(source.contains("atomic.startWrite()"))
        assertFalse(source.contains("legacyPrefs.edit()"))'''
        if old_analytics in text:
            text = text.replace(old_analytics, new_analytics, 1)
        if 'assertFalse(source.contains("legacyPrefs.edit()"))' not in text:
            raise SystemExit("Phase 29B: analytics test is missing the legacy-read/AtomicFile-write contract")
        unit.write_text(text, encoding="utf-8")

    print("PASS: Phase 29B MiniCPM integrity cache, analytics migration, import gate and recovery overlay")

if __name__ == "__main__":
    main()
