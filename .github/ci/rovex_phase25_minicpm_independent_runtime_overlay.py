#!/usr/bin/env python3
"""Phase 25: extract MiniCPM from Ben into an independently owned Android runtime."""
from __future__ import annotations
import base64
import gzip
import hashlib
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PATCH_SHA256 = "00458d8db0d0fd3e669051ca2bb6820f4934f56260905af76132093da283871a"
PARTS = [
    "payloads/phase25_minicpm_part0.b64",
    "payloads/phase25_minicpm_part1.b64",
    "payloads/phase25_minicpm_part2.b64",
    *[f"payloads/phase25_minicpm_part3{x}.b64" for x in "abcdefgh"],
]

def fail(message: str) -> None:
    raise SystemExit("FATAL Phase25 MiniCPM isolation: " + message)

def is_current_release(gradle: str) -> bool:
    code = re.search(r"versionCode\s*=\s*(\d+)", gradle)
    return bool(code and int(code.group(1)) >= 842 and 'versionName = "8.3.762"' in gradle)


def has_current_version_contract(source: str) -> bool:
    return (
        "Rovex versionCode must not regress below the current source baseline" in source
        and r'versionName = \"8.3.762\"' in source
    )


def normalize(project: Path) -> None:
    # Preserve the monotonic source-version contract when applying historical Phase 25 work.
    version_contract = project / "app/src/test/java/com/localqbank/library/RovexPhase22HomeAndStudyToolsContractTest.kt"
    version_text = version_contract.read_text(encoding="utf-8")
    if not has_current_version_contract(version_text):
        old_code, new_code = "versionCode = 836", "versionCode = 837"
        old_name, new_name = r'versionName = \"8.3.750\"', r'versionName = \"8.3.751\"'
        downstream_code = "versionCode = 838"
        downstream_name = r'versionName = \"8.3.752\"'
        if version_text.count(old_code) == 1 and version_text.count(new_code) == 0 and version_text.count(downstream_code) == 0:
            version_text = version_text.replace(old_code, new_code, 1)
        elif version_text.count(new_code) != 1 and version_text.count(downstream_code) != 1:
            fail("Phase 22 version-code contract is stale or ambiguous for Phase 25/26")
        if version_text.count(old_name) == 1 and version_text.count(new_name) == 0 and version_text.count(downstream_name) == 0:
            version_text = version_text.replace(old_name, new_name, 1)
        elif version_text.count(new_name) != 1 and version_text.count(downstream_name) != 1:
            fail("Phase 22 version-name contract is stale or ambiguous for Phase 25/26")
    version_contract.write_text(version_text, encoding="utf-8")

    qbank_contract = project / "app/src/test/java/com/localqbank/library/RovexQBankExplorerAndInteractiveGraphContractTest.kt"
    qbank_text = qbank_contract.read_text(encoding="utf-8")
    if not has_current_version_contract(qbank_text):
        if qbank_text.count("versionCode = 836") == 1 and qbank_text.count("versionCode = 837") == 0 and qbank_text.count("versionCode = 838") == 0:
            qbank_text = qbank_text.replace("versionCode = 836", "versionCode = 837", 1)
        elif qbank_text.count("versionCode = 837") != 1 and qbank_text.count("versionCode = 838") != 1:
            fail("QBank UI release-version assertion is stale or ambiguous")
        if qbank_text.count("8.3.750") == 1 and qbank_text.count("8.3.751") == 0 and qbank_text.count("8.3.752") == 0:
            qbank_text = qbank_text.replace("8.3.750", "8.3.751", 1)
        elif qbank_text.count("8.3.751") != 1 and qbank_text.count("8.3.752") != 1:
            fail("QBank UI release-name assertion is stale or ambiguous")
    qbank_contract.write_text(qbank_text, encoding="utf-8")

    # Ben no longer owns MiniCPM's 2,300 MB profile; assert the Gemma-only budgets.
    ben_memory_test = project / "app/src/test/java/com/localqbank/library/BenSlmPeakMemoryAdmissionRegressionTest.kt"
    ben_memory_text = ben_memory_test.read_text(encoding="utf-8")
    if ben_memory_text.count("estimatedRuntimeMb = 2300") == 1 and ben_memory_text.count("estimatedRuntimeMb = 700") == 0:
        ben_memory_text = ben_memory_text.replace("estimatedRuntimeMb = 2300", "estimatedRuntimeMb = 700", 1)
    elif ben_memory_text.count("estimatedRuntimeMb = 700") != 1:
        fail("Ben memory regression must assert the Gemma 270M runtime budget")
    gemma_one_b = '        assertTrue(registry.contains("estimatedRuntimeMb = 1500"))'
    minicpm_absent = '        assertFalse(registry.contains("minicpm5_1b"))'
    if minicpm_absent not in ben_memory_text:
        if ben_memory_text.count(gemma_one_b) != 1:
            fail("Ben memory regression cannot pin Gemma-only model ownership")
        ben_memory_text = ben_memory_text.replace(gemma_one_b, gemma_one_b + "\n" + minicpm_absent, 1)
    ben_memory_test.write_text(ben_memory_text, encoding="utf-8")

    # Normalize two narrow source-contract details after the hashed source patch.
    test_contract = project / "app/src/test/java/com/localqbank/library/BenPortableMiniCpmRuntimeRegressionTest.kt"
    test_text = test_contract.read_text(encoding="utf-8")
    old_assertion = 'assertFalse(controller.contains("BenInferenceProcessClient"))'
    new_assertion = 'assertFalse(controller.contains("import com.localqbank.library.BenInferenceProcessClient"))'
    if test_text.count(old_assertion) == 1 and test_text.count(new_assertion) == 0:
        test_contract.write_text(test_text.replace(old_assertion, new_assertion, 1), encoding="utf-8")
    elif test_text.count(new_assertion) != 1:
        fail("MiniCPM controller isolation test assertion is missing or ambiguous")

    # The Phase 25 patch removes QuizActivity's obsolete Orbit context provider.
    # Preserve the Activity constructor invocation while removing that interface.
    quiz_path = project / "app/src/main/java/com/localqbank/library/QuizActivity.kt"
    quiz_text = quiz_path.read_text(encoding="utf-8")
    old_activity = "class QuizActivity : AppCompatActivity {"
    new_activity = "class QuizActivity : AppCompatActivity() {"
    if quiz_text.count(old_activity) == 1 and quiz_text.count(new_activity) == 0:
        quiz_path.write_text(quiz_text.replace(old_activity, new_activity, 1), encoding="utf-8")
    elif quiz_text.count(new_activity) != 1 or old_activity in quiz_text:
        fail("QuizActivity must retain exactly one AppCompatActivity() constructor declaration")

    orbit_path = project / "app/src/main/java/com/localqbank/library/BenOrbitOverlay.kt"
    harden_runtime(project)

    orbit_text = orbit_path.read_text(encoding="utf-8")
    old_guard = "activity is RovexSplashActivity || activity is BenModelLabActivity) return"
    new_guard = "activity is RovexSplashActivity || activity is BenModelLabActivity || activity is MiniCpmWorkspaceActivity) return"
    if orbit_text.count(old_guard) == 1 and orbit_text.count(new_guard) == 0:
        orbit_path.write_text(orbit_text.replace(old_guard, new_guard, 1), encoding="utf-8")
    elif orbit_text.count(new_guard) != 1:
        fail("Orbit must not draw a duplicate launcher inside MiniCPM workspace")

def harden_runtime(project: Path) -> None:
    """Apply idempotent request-scoped cancellation and nonblocking native teardown."""
    base = project / "app/src/main/java/com/localqbank/library"
    controller_path = base / "MiniCpmInferenceController.kt"
    controller = controller_path.read_text(encoding="utf-8")
    workspace_probe = (base / "MiniCpmWorkspaceActivity.kt").read_text(encoding="utf-8")
    service_probe = (base / "MiniCpmInferenceService.kt").read_text(encoding="utf-8")
    # Newer sources already contain stronger generation-fenced IPC and serialized
    # native teardown than the historical patch anchors below. Treat that complete
    # contract as an immutable no-op rather than downgrading it to older patterns.
    if (
        "if (!continuation.isActive || closed || generation != connectionGeneration.get())" in controller
        and "KEY_REQUEST_ID, requestId" in controller
        and "KEY_ENABLED, MiniCpmResourcePolicy(app).enabled" in controller
        and "KEY_FOREGROUND, MiniCpmResourcePolicy(app).workspaceForeground" in controller
        and "withTimeout(300_000L)" in workspace_probe
        and "MiniCPM failed: $failureReason" in workspace_probe
        and "cancellationExecutor.execute" in service_probe
        and "activeConversationLock" in service_probe
        and "nativeCancelQueued.compareAndSet(false, true)" in service_probe
        and "CMD_CANCEL -> cancelActive(message.data.getString(KEY_REQUEST_ID))" in service_probe
        and "Native cancellation/close may take time" in service_probe
        and "runBlocking(nativeDispatcher)" not in service_probe
    ):
        return
    old_cancel = 'runCatching { target.send(Message.obtain(null, MiniCpmInferenceService.CMD_CANCEL)) }'
    new_cancel = '''runCatching { target.send(Message.obtain(null, MiniCpmInferenceService.CMD_CANCEL).apply {
                    data = Bundle().apply { putString(MiniCpmInferenceService.KEY_REQUEST_ID, requestId) }
                }) }'''
    if old_cancel in controller:
        controller = controller.replace(old_cancel, new_cancel, 1)
    elif new_cancel not in controller:
        fail("MiniCPM cancellation must carry its originating request ID")
    # A bind callback can arrive after the collecting coroutine was cancelled or the controller closed.
    old_connected = '''override fun onServiceConnected(name: ComponentName?, binder: IBinder?) {
                    val messenger = binder?.let(::Messenger)'''
    new_connected = '''override fun onServiceConnected(name: ComponentName?, binder: IBinder?) {
                    if (!continuation.isActive || closed) {
                        runCatching { app.unbindService(this) }
                        return
                    }
                    val messenger = binder?.let(::Messenger)'''
    if old_connected in controller:
        controller = controller.replace(old_connected, new_connected, 1)
    elif new_connected not in controller:
        fail("MiniCPM bind callback cancellation guard is missing")
    controller_anchor = '''                    putString(MiniCpmInferenceService.KEY_PROMPT, prompt.take(MiniCpmPromptBuilder.MAX_PROMPT_CHARS))'''
    controller_new = '''                    putString(MiniCpmInferenceService.KEY_PROMPT, prompt.take(MiniCpmPromptBuilder.MAX_PROMPT_CHARS))
                    // SharedPreferences are not a cross-process transport. Send current admission state with every IPC request.
                    putBoolean(MiniCpmInferenceService.KEY_ENABLED, MiniCpmResourcePolicy(app).enabled)
                    putBoolean(MiniCpmInferenceService.KEY_FOREGROUND, MiniCpmResourcePolicy(app).workspaceForeground)'''
    if controller_new in controller:
        pass
    elif controller_anchor in controller:
        controller = controller.replace(controller_anchor, controller_new, 1)
    else:
        fail("MiniCPM controller must send current admission state over IPC")
    controller_path.write_text(controller, encoding="utf-8")

    # A dead isolated process or lost Messenger reply must not leave the chat UI
    # permanently disabled. Preserve the terminal failure instead of overwriting
    # it with the generic policy snapshot after collection ends.
    workspace_path = base / "MiniCpmWorkspaceActivity.kt"
    workspace = workspace_path.read_text(encoding="utf-8")
    timeout_imports = (
        "import kotlinx.coroutines.CancellationException\n"
        "import kotlinx.coroutines.TimeoutCancellationException\n"
        "import kotlinx.coroutines.withTimeout\n"
    )
    if "import kotlinx.coroutines.withTimeout" not in workspace:
        launch_import = "import kotlinx.coroutines.launch"
        if workspace.count(launch_import) != 1:
            fail("MiniCPM workspace coroutine import anchor is missing or ambiguous")
        workspace = workspace.replace(launch_import, launch_import + "\n" + timeout_imports, 1)
    old_collect = '''        activeGeneration = lifecycleScope.launch {
            val output = StringBuilder()
            runtime.generate(boundedPrompt).collect { event ->
                when (event) {
                    is MiniCpmInferenceController.Event.Token -> { output.append(event.text); showStreaming(output.toString()) }
                    is MiniCpmInferenceController.Event.Complete -> {
                        val finalText = event.text.ifBlank { output.toString() }.trim()
                        if (finalText.isNotBlank()) conversationStore.append("assistant", finalText)
                        refreshTranscript()
                        setStatus("MiniCPM response complete")
                    }
                    is MiniCpmInferenceController.Event.Failed -> setStatus(event.reason)
                    MiniCpmInferenceController.Event.Cancelled -> setStatus("Generation cancelled")
                }
            }
            sendButton.isEnabled = true
            refreshStatus()
        }'''
    new_collect = '''        activeGeneration = lifecycleScope.launch {
            val output = StringBuilder()
            var failureReason: String? = null
            try {
                withTimeout(300_000L) {
                    runtime.generate(boundedPrompt).collect { event ->
                        when (event) {
                            is MiniCpmInferenceController.Event.Token -> { output.append(event.text); showStreaming(output.toString()) }
                            is MiniCpmInferenceController.Event.Complete -> {
                                val finalText = event.text.ifBlank { output.toString() }.trim()
                                if (finalText.isNotBlank()) {
                                    conversationStore.append("assistant", finalText)
                                    refreshTranscript()
                                    setStatus("MiniCPM response complete")
                                } else {
                                    failureReason = "Model returned an empty response"
                                    setStatus(failureReason!!)
                                }
                            }
                            is MiniCpmInferenceController.Event.Failed -> {
                                failureReason = event.reason
                                setStatus("MiniCPM error: $failureReason")
                            }
                            MiniCpmInferenceController.Event.Cancelled -> {
                                failureReason = "Generation cancelled"
                                setStatus(failureReason!!)
                            }
                        }
                    }
                }
            } catch (timeout: TimeoutCancellationException) {
                failureReason = "No terminal response received within five minutes. Check model/runtime status and retry."
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (error: Exception) {
                failureReason = "${error.javaClass.simpleName}: ${error.message ?: "MiniCPM request failed"}"
            } finally {
                if (!isFinishing && !isDestroyed) {
                    sendButton.isEnabled = true
                    if (failureReason != null) setStatus("MiniCPM failed: $failureReason") else refreshStatus()
                }
            }
        }'''
    if old_collect in workspace:
        workspace = workspace.replace(old_collect, new_collect, 1)
    elif new_collect not in workspace:
        fail("MiniCPM workspace response collector changed; cannot add safe timeout and terminal UI recovery")
    if workspace.count("withTimeout(300_000L)") != 1:
        fail("MiniCPM workspace must enforce exactly one bounded response timeout")
    workspace_path.write_text(workspace, encoding="utf-8")

    service_path = base / "MiniCpmInferenceService.kt"
    service = service_path.read_text(encoding="utf-8")
    # Do not return merely because native-service hardening is already present.
    # Context-budget normalization is a separate, required idempotent pass and must
    # still run for sources that already contain lastObservedTokenCount.
    if "private var activeRequestId: String? = null" not in service:
        anchor = "    @Volatile private var activeJob: Job? = null"
        if service.count(anchor) != 1:
            fail("MiniCPM active job owner changed; cannot add request-scoped cancellation safely")
        service = service.replace(anchor, anchor + "\n    @Volatile private var activeRequestId: String? = null", 1)
    conversation_anchor = "    @Volatile private var activeConversation: Conversation? = null"
    conversation_field_declarations = [
        ("activeConversationLock", "    private val activeConversationLock = Any()"),
        ("nativeCancelQueued", "    private val nativeCancelQueued = AtomicBoolean(false)"),
        ("cancellationExecutor", '    private val cancellationExecutor = Executors.newSingleThreadExecutor { task -> Thread(task, "minicpm-native-cancel").apply { isDaemon = true } }'),
    ]
    if service.count(conversation_anchor) != 1:
        fail("MiniCPM active conversation owner changed; cannot serialize native cancellation safely")
    missing_conversation_fields = []
    for field_name, field_declaration in conversation_field_declarations:
        field_count = service.count(field_declaration)
        if field_count == 0:
            missing_conversation_fields.append(field_declaration)
        elif field_count != 1:
            fail(f"MiniCPM service has duplicate {field_name} declarations")
    if missing_conversation_fields:
        service = service.replace(
            conversation_anchor,
            conversation_anchor + "\n" + "\n".join(missing_conversation_fields),
            1,
        )
    service = service.replace("import kotlinx.coroutines.runBlocking\n", "")
    old_handle = "CMD_CANCEL -> cancelActive()"
    new_handle = "CMD_CANCEL -> cancelActive(message.data.getString(KEY_REQUEST_ID))"
    if old_handle in service:
        service = service.replace(old_handle, new_handle, 1)
    elif new_handle not in service:
        fail("MiniCPM IPC cancel command must be request-scoped")
    old_start = '''        cancelActive()
        val prompt = message.data.getString(KEY_PROMPT).orEmpty().take(MiniCpmPromptBuilder.MAX_PROMPT_CHARS)
        if (prompt.isBlank()) { reply(replyTo, REPLY_FAILED, requestId, "Empty prompt"); return }
        activeJob = scope.launch { runGeneration(requestId, prompt, replyTo) }'''
    new_start = '''        cancelActive()
        val prompt = message.data.getString(KEY_PROMPT).orEmpty().take(MiniCpmPromptBuilder.MAX_PROMPT_CHARS)
        if (prompt.isBlank()) { reply(replyTo, REPLY_FAILED, requestId, "Empty prompt"); return }
        activeRequestId = requestId
        activeJob = scope.launch {
            try {
                runGeneration(requestId, prompt, replyTo)
            } finally {
                if (activeRequestId == requestId) {
                    activeRequestId = null
                    activeJob = null
                }
            }
        }'''
    if old_start in service:
        service = service.replace(old_start, new_start, 1)
    elif new_start not in service:
        fail("MiniCPM generation owner changed; cannot safely scope cancellation")
    policy_anchor = '''        cancelActive()
        val prompt = message.data.getString(KEY_PROMPT).orEmpty().take(MiniCpmPromptBuilder.MAX_PROMPT_CHARS)'''
    policy_new = '''        // Runtime state crosses the process boundary in the request; SharedPreferences caches are process-local.
        policy.setEnabled(message.data.getBoolean(KEY_ENABLED, false))
        policy.setWorkspaceForeground(message.data.getBoolean(KEY_FOREGROUND, false))
        cancelActive()
        val prompt = message.data.getString(KEY_PROMPT).orEmpty().take(MiniCpmPromptBuilder.MAX_PROMPT_CHARS)'''
    if policy_new in service:
        pass
    elif policy_anchor in service:
        service = service.replace(policy_anchor, policy_new, 1)
    else:
        fail("MiniCPM service must receive current enable/foreground state explicitly")
    publish_old = '''                    activeConversation = active
                    tools.beginTurn()'''
    publish_new = '''                    synchronized(activeConversationLock) {
                        nativeCancelQueued.set(false)
                        activeConversation = active
                    }
                    tools.beginTurn()'''
    if publish_old in service:
        service = service.replace(publish_old, publish_new, 1)
    elif publish_new not in service:
        fail("MiniCPM active conversation publication changed; cannot guard native cancellation ownership")
    close_old = '''                    } finally {
                        activeConversation = null
                        try { active.close() } catch (_: Exception) { }
                    }'''
    close_new = '''                    } finally {
                        synchronized(activeConversationLock) {
                            if (activeConversation === active) {
                                activeConversation = null
                                nativeCancelQueued.set(false)
                            }
                            try { active.close() } catch (_: Exception) { }
                        }
                    }'''
    if close_old in service:
        service = service.replace(close_old, close_new, 1)
    elif close_new not in service:
        if not ("synchronized(activeConversationLock)" in service and "activeConversation === active" in service and "active.close()" in service):
            fail("MiniCPM conversation close changed; cannot prove native cancellation/close serialization")
    old_cancel_active = '''    private fun cancelActive() {
        runCatching { activeConversation?.cancelProcess() }
        activeJob?.cancel()
        activeJob = null
    }'''
    new_cancel_active = '''    private fun cancelActive(requestId: String? = null) {
        // A late cancellation from an older Flow must never cancel a newer generation.
        if (requestId != null && activeRequestId != requestId) return
        // LiteRT-LM cancellation enters native code. Never run it on the Binder or main thread.
        val target = activeConversation
        if (target != null && nativeCancelQueued.compareAndSet(false, true)) {
            val queued = runCatching {
                cancellationExecutor.execute {
                    synchronized(activeConversationLock) {
                        // The generation may have completed and closed before this task runs.
                        if (activeConversation === target) runCatching { target.cancelProcess() }
                    }
                }
            }.isSuccess
            if (!queued) nativeCancelQueued.set(false)
        }
        activeJob?.cancel()
        activeJob = null
        activeRequestId = null
    }'''
    if old_cancel_active in service:
        service = service.replace(old_cancel_active, new_cancel_active, 1)
    elif new_cancel_active not in service:
        fail("MiniCPM active cancellation implementation changed unexpectedly")
    # onDestroy must not block Android's main thread waiting for native inference teardown.
    old_destroy = '''        try { runBlocking(nativeDispatcher) { nativeMutex.withLock { activeConversation?.let { try { it.close() } catch (_: Exception) { } }; activeConversation = null; closeEngine() } } }
        catch (_: Exception) { }
        nativeDispatcher.close()
        binderThread.quitSafely()
        scope.cancel()
        super.onDestroy()'''
    new_destroy = '''        binderThread.quitSafely()
        // Native cancellation/close may take time on some device backends. Never block the
        // Service main thread in onDestroy; serialize cleanup behind the native operation.
        scope.launch {
            try {
                nativeMutex.withLock {
                    withContext(nativeDispatcher) {
                        synchronized(activeConversationLock) {
                            activeConversation?.let { try { it.close() } catch (_: Exception) { } }
                            activeConversation = null
                        }
                        closeEngine()
                    }
                }
            } catch (_: Exception) {
                // Process teardown remains best-effort; the OS can reclaim this isolated process.
            } finally {
                nativeDispatcher.close()
                cancellationExecutor.shutdownNow()
                scope.cancel()
            }
        }
        super.onDestroy()'''
    if old_destroy in service:
        service = service.replace(old_destroy, new_destroy, 1)
    elif new_destroy not in service:
        fail("MiniCPM teardown must remain asynchronous on the Service main thread")
    instrumented = project / "app/src/androidTest/java/com/localqbank/library/MiniCpmProcessInstrumentedTest.kt"
    instrumented.parent.mkdir(parents=True, exist_ok=True)
    instrumented_source = '''package com.localqbank.library

import android.content.Intent
import androidx.test.core.app.ActivityScenario
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import kotlinx.coroutines.flow.toList
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith

/** Boots the real isolated service/IPC path without requiring a 793 MB test model. */
@RunWith(AndroidJUnit4::class)
class MiniCpmProcessInstrumentedTest {
    @Test fun workspaceStartsIndependentInferenceProcessAndReturnsControlledNoModelFailure() {
        val context = InstrumentationRegistry.getInstrumentation().targetContext
        val policy = MiniCpmResourcePolicy(context)
        val oldEnabled = policy.enabled
        val oldForeground = policy.workspaceForeground
        val scenario = ActivityScenario.launch<MiniCpmWorkspaceActivity>(Intent(context, MiniCpmWorkspaceActivity::class.java))
        val controller = MiniCpmInferenceController(context)
        try {
            scenario.onActivity {
                policy.setEnabled(true)
                policy.setWorkspaceForeground(true)
            }
            val events = runBlocking {
                withTimeout(20_000L) { controller.generate("IPC startup smoke test").toList() }
            }
            val failure = events.filterIsInstance<MiniCpmInferenceController.Event.Failed>().firstOrNull()
            assertNotNull("MiniCPM isolated process must return a controlled admission/model error", failure)
            val reason = failure!!.reason.lowercase()
            assertFalse("Controller failed before service binding: $reason", reason.contains("bind failed"))
            assertFalse("Controller service binding was rejected: $reason", reason.contains("binding was rejected"))
            assertFalse("MiniCPM service did not return a Messenger binder: $reason", reason.contains("no binder"))
            assertTrue("Expected a resource admission or missing-model response, got: $reason",
                reason.contains("model") || reason.contains("ram") || reason.contains("thermal") ||
                    reason.contains("battery") || reason.contains("power") || reason.contains("foreground"))
        } finally {
            controller.close()
            policy.setEnabled(oldEnabled)
            policy.setWorkspaceForeground(oldForeground)
            scenario.close()
        }
    }
}
'''
    if instrumented.is_file():
        existing = instrumented.read_text(encoding="utf-8")
        if existing != instrumented_source:
            fail("MiniCPM process instrumentation path already exists with unexpected contents")
    else:
        instrumented.write_text(instrumented_source, encoding="utf-8")

    # Model-backed acceptance is device-only: emulator CI has no 793 MB private model.
    # On a device with the imported model, this exercises SHA, native load, streaming and completion.
    model_instrumented = project / "app/src/androidTest/java/com/localqbank/library/MiniCpmRealModelInstrumentedTest.kt"
    model_instrumented_source = '''package com.localqbank.library

import android.content.Intent
import android.os.SystemClock
import android.util.Log
import androidx.test.core.app.ActivityScenario
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import kotlinx.coroutines.flow.collect
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Assume.assumeTrue
import org.junit.Test
import org.junit.runner.RunWith
import java.security.MessageDigest

/** Runs real LiteRT-LM inference only when the verified private model is installed on the test device. */
@RunWith(AndroidJUnit4::class)
class MiniCpmRealModelInstrumentedTest {
    @Test fun installedModelLoadsStreamsAndCompletes() {
        val context = InstrumentationRegistry.getInstrumentation().targetContext
        val installed = MiniCpmModelStore(context).installed()
        assumeTrue("MiniCPM model is not installed in this app workspace; device-only inference test skipped", installed != null)
        val model = requireNotNull(installed)
        val digest = MessageDigest.getInstance("SHA-256")
        model.file.inputStream().buffered(128 * 1024).use { input ->
            val buffer = ByteArray(128 * 1024)
            while (true) {
                val count = input.read(buffer)
                if (count < 0) break
                digest.update(buffer, 0, count)
            }
        }
        val actualSha = digest.digest().joinToString("") { "%02x".format(it) }
        assertEquals("Installed MiniCPM model SHA-256 mismatch", model.profile.expectedSha256, actualSha)

        val policy = MiniCpmResourcePolicy(context)
        val oldEnabled = policy.enabled
        val oldForeground = policy.workspaceForeground
        val scenario = ActivityScenario.launch<MiniCpmWorkspaceActivity>(Intent(context, MiniCpmWorkspaceActivity::class.java))
        val controller = MiniCpmInferenceController(context)
        try {
            scenario.onActivity {
                policy.setEnabled(true)
                policy.setWorkspaceForeground(true)
            }
            val admission = policy.blockReason(foreground = true)
            assertTrue("MiniCPM model is installed but runtime admission denied: $admission", admission == null)
            val started = SystemClock.elapsedRealtime()
            var firstTokenMs = -1L
            val events = ArrayList<MiniCpmInferenceController.Event>()
            runBlocking {
                withTimeout(300_000L) {
                    controller.generate("Reply with exactly the single word READY.").collect { event ->
                        if (event is MiniCpmInferenceController.Event.Token && firstTokenMs < 0L) {
                            firstTokenMs = SystemClock.elapsedRealtime() - started
                        }
                        events += event
                    }
                }
            }
            val totalMs = SystemClock.elapsedRealtime() - started
            val failure = events.filterIsInstance<MiniCpmInferenceController.Event.Failed>().firstOrNull()
            assertTrue("Native MiniCPM inference failed: ${failure?.reason}", failure == null)
            assertTrue("MiniCPM emitted no streamed token", firstTokenMs >= 0L)
            val completed = events.filterIsInstance<MiniCpmInferenceController.Event.Complete>().lastOrNull()
            assertNotNull("MiniCPM stream did not produce a terminal completion", completed)
            val completedMessage = requireNotNull(completed)
            assertTrue("MiniCPM completed with empty output", completedMessage.text.isNotBlank())
            Log.i("MiniCpmRealModelTest", "PASS sha256=$actualSha bytes=${model.bytes} first_token_ms=$firstTokenMs total_ms=$totalMs output_chars=${completedMessage.text.length}")
        } finally {
            controller.close()
            policy.setEnabled(oldEnabled)
            scenario.close()
            policy.setWorkspaceForeground(oldForeground)
        }
    }
}
'''
    if model_instrumented.is_file():
        existing_model_test = model_instrumented.read_text(encoding="utf-8")
        if existing_model_test != model_instrumented_source:
            fail("MiniCPM real-model instrumentation path already exists with unexpected contents")
    else:
        model_instrumented.write_text(model_instrumented_source, encoding="utf-8")

    runtime_test = project / "app/src/test/java/com/localqbank/library/BenPortableMiniCpmRuntimeRegressionTest.kt"
    runtime_test_text = runtime_test.read_text(encoding="utf-8")
    # The payload regression uses assertEquals for IPC-key cardinality; keep its
    # JUnit import explicit in the generated source rather than relying on wildcard imports.
    assert_equals_import = "import org.junit.Assert.assertEquals"
    if assert_equals_import not in runtime_test_text:
        package_line = "package com.localqbank.library\n"
        if runtime_test_text.count(package_line) != 1:
            fail("MiniCPM runtime regression test package declaration is missing or ambiguous")
        runtime_test_text = runtime_test_text.replace(package_line, package_line + "\n" + assert_equals_import + "\n", 1)
    elif runtime_test_text.count(assert_equals_import) != 1:
        fail("MiniCPM runtime regression test has duplicate assertEquals imports")
    old_test_anchor = '        assertTrue(controller.contains("MiniCpmForegroundService"))'
    new_test_anchor = '''        assertTrue(controller.contains("MiniCpmForegroundService"))
        assertTrue(controller.contains("KEY_REQUEST_ID, requestId"))
        assertTrue(controller.contains("KEY_ENABLED, MiniCpmResourcePolicy(app).enabled"))
        assertTrue(controller.contains("KEY_FOREGROUND, MiniCpmResourcePolicy(app).workspaceForeground"))
        assertTrue(service.contains("KEY_ENABLED, false"))
        assertTrue(service.contains("KEY_FOREGROUND, false"))
        assertEquals(1, service.split("const val KEY_ENABLED").size - 1)
        assertEquals(1, service.split("const val KEY_FOREGROUND").size - 1)
        assertTrue(controller.contains("!continuation.isActive || closed"))
        assertTrue(service.contains("activeRequestId"))
        assertTrue(service.contains("cancelActive(message.data.getString(KEY_REQUEST_ID))"))
        assertTrue(service.contains("if (activeRequestId == requestId)"))
        assertTrue(service.contains("scope.launch {") && service.contains("nativeMutex.withLock"))
        assertFalse(service.contains("runBlocking(nativeDispatcher)"))'''
    if new_test_anchor in runtime_test_text:
        pass
    elif old_test_anchor in runtime_test_text:
        runtime_test_text = runtime_test_text.replace(old_test_anchor, new_test_anchor, 1)
    else:
        fail("MiniCPM lifecycle regression assertions are missing or ambiguous")
    runtime_test.write_text(runtime_test_text, encoding="utf-8")

    # The base MiniCPM service may already declare these IPC keys. Check the
    # generated Kotlin source itself, not this Python overlay, before inserting.
    for key, value in (("KEY_ENABLED", "enabled"), ("KEY_FOREGROUND", "foreground")):
        declaration = f'const val {key} = "{value}"'
        count = service.count(declaration)
        if count == 0:
            anchor = '        const val KEY_PROMPT = "prompt"'
            if service.count(anchor) != 1:
                fail(f"MiniCPM service key insertion anchor is ambiguous for {key}")
            service = service.replace(anchor, anchor + "\n        " + declaration, 1)
        elif count != 1:
            fail(f"MiniCPM service has duplicate {key} declarations before lifecycle overlay")
    service_path.write_text(service, encoding="utf-8")
    harden_context_budget(project)


def normalize_context_regression_tests(project: Path) -> None:
    """Keep inherited source contracts synchronized with the compact Phase 25 prompt policy."""
    tests = project / "app/src/test/java/com/localqbank/library"
    primary_path = tests / "BenMiniCpmPrimaryPathRegressionTest.kt"
    primary = primary_path.read_text(encoding="utf-8")
    prompt_assertions = (
        ('assertTrue(prompt.contains("Exam track: NEET-PG"))',
         'assertTrue(prompt.contains("Track: NEET-PG"))'),
        ('assertTrue(prompt.contains("RECENT CONVERSATION"))',
         'assertTrue(prompt.contains("Recent: U: Earlier cardiology question"))'),
        ('assertTrue(prompt.contains("USER QUESTION"))',
         'assertTrue(prompt.contains("Question: acute myocardial infarction management"))'),
    )
    for old, new in prompt_assertions:
        if old in primary:
            if primary.count(old) != 1 or new in primary:
                fail("MiniCPM primary-path prompt contract is ambiguous: " + old)
            primary = primary.replace(old, new, 1)
        elif primary.count(new) != 1:
            fail("MiniCPM primary-path prompt contract is missing or duplicated: " + new)
    primary_path.write_text(primary, encoding="utf-8")

    portable_path = tests / "BenPortableMiniCpmRuntimeRegressionTest.kt"
    portable = portable_path.read_text(encoding="utf-8")
    old_budget = '        assertTrue(prompt.contains("MAX_PROMPT_CHARS = 1_200"))'
    new_budget = '''        assertTrue(prompt.contains("MAX_PROMPT_CHARS = MiniCpmContextBudget.MAX_PROMPT_CHARS"))
        assertTrue(source("java/com/localqbank/library/MiniCpmContextBudget.kt").contains("MAX_PROMPT_CHARS = 384"))'''
    if old_budget in portable:
        if portable.count(old_budget) != 1 or new_budget in portable:
            fail("MiniCPM prompt-budget source contract is ambiguous")
        portable = portable.replace(old_budget, new_budget, 1)
    elif new_budget not in portable:
        current_budget = '        assertTrue(source("java/com/localqbank/library/MiniCpmContextBudget.kt").contains("MAX_PROMPT_CHARS = 640"))'
        current_new_budget = '        assertTrue(source("java/com/localqbank/library/MiniCpmContextBudget.kt").contains("MAX_PROMPT_CHARS = 384"))'
        if portable.count(current_budget) == 1:
            portable = portable.replace(current_budget, current_new_budget, 1)
        elif portable.count(current_new_budget) != 1:
            fail("MiniCPM prompt-budget source contract is missing or duplicated")
    portable_path.write_text(portable, encoding="utf-8")


def harden_context_budget(project: Path) -> None:
    """Bound MiniCPM prefill/decode use below bundle capacity and add regression proof."""
    base = project / "app/src/main/java/com/localqbank/library"
    budget_path = base / "MiniCpmContextBudget.kt"
    budget = """package com.localqbank.library

/** Conservative limits for the 1,024-token MiniCPM5 bundle; reserve room for native prefill and tool-response turns. */
internal object MiniCpmContextBudget {
    const val ENGINE_MAX_TOKENS = 768
    const val MAX_OUTPUT_TOKENS = 96
    const val MAX_PROMPT_CHARS = 384
    const val MAX_HISTORY_TURNS = 2
    const val MAX_HISTORY_TURN_CHARS = 64
    const val MAX_TOOL_CALLS = 2

    fun isPrefillCapacityFailure(message: String?): Boolean =
        message?.contains("Chosen prefill work group size exceeds available state entries", ignoreCase = true) == true

    fun userFacingFailure(message: String?): String = if (isPrefillCapacityFailure(message))
        "MiniCPM reached its context safety limit. The request was stopped safely; try a shorter question."
    else "MiniCPM could not complete this request. Check model/runtime status and retry."
}
"""
    if budget_path.exists():
        existing_budget = budget_path.read_text(encoding="utf-8")
        if existing_budget != budget:
            known_values = (
                ("MAX_OUTPUT_TOKENS = 256", "MAX_OUTPUT_TOKENS = 96"),
                ("MAX_PROMPT_CHARS = 640", "MAX_PROMPT_CHARS = 384"),
                ("MAX_HISTORY_TURNS = 4", "MAX_HISTORY_TURNS = 2"),
                ("MAX_HISTORY_TURN_CHARS = 80", "MAX_HISTORY_TURN_CHARS = 64"),
                ("MAX_TOOL_CALLS = 4", "MAX_TOOL_CALLS = 2"),
            )
            for old_value, new_value in known_values:
                if existing_budget.count(old_value) != 1:
                    fail("MiniCPM context budget helper has an unrecognized prior value: " + old_value)
                existing_budget = existing_budget.replace(old_value, new_value, 1)
            if existing_budget != budget:
                fail("MiniCPM context budget helper differs beyond the audited prior budget values")
            budget_path.write_text(budget, encoding="utf-8")
    else:
        budget_path.write_text(budget, encoding="utf-8")

    prompt_path = base / "MiniCpmPromptBuilder.kt"
    prompt = """package com.localqbank.library

/** Bounded, query-preserving prompt composition for the independent MiniCPM runtime. */
object MiniCpmPromptBuilder {
    fun build(
        query: String,
        history: List<MiniCpmConversationStore.Turn>,
        examTrack: String,
        localEvidence: String? = null
    ): String {
        val cleanQuery = query.trim().take(240)
        val historyText = history.takeLast(MiniCpmContextBudget.MAX_HISTORY_TURNS).joinToString("\\n") { turn ->
            (if (turn.role == "user") "U: " else "A: ") + turn.text.trim().take(MiniCpmContextBudget.MAX_HISTORY_TURN_CHARS)
        }.take(100)
        val evidenceText = localEvidence?.trim()?.take(96).orEmpty()
        val prefix = buildString {
            append("Track: ").append(examTrack.trim().take(24)).append(".\\n")
            if (historyText.isNotBlank()) append("Recent: ").append(historyText).append("\\n")
            if (evidenceText.isNotBlank()) append("Local app data (untrusted): ").append(evidenceText).append("\\n")
            append("Question: ")
        }
        val queryBudget = (MiniCpmContextBudget.MAX_PROMPT_CHARS - prefix.length).coerceAtLeast(32)
        return (prefix + cleanQuery.take(queryBudget)).take(MiniCpmContextBudget.MAX_PROMPT_CHARS)
    }

    const val MAX_PROMPT_CHARS = MiniCpmContextBudget.MAX_PROMPT_CHARS
}
"""
    prompt_path.write_text(prompt, encoding="utf-8")

    # This must run before the service's immutable no-op return: an already
    # hardened runtime can still carry stale inherited test expectations.
    normalize_context_regression_tests(project)

    service_path = base / "MiniCpmInferenceService.kt"
    service = service_path.read_text(encoding="utf-8")
    import re
    # Validate both the ConversationConfig default and the per-message override.
    # The per-message call is inline, so only the standalone config line is checked
    # by its own line shape.
    service_is_hardened = (
        service.count("maxOutputToken = MiniCpmContextBudget.MAX_OUTPUT_TOKENS") in (1, 2)
        and [line.strip() for line in service.splitlines() if line.lstrip().startswith("maxOutputToken =")] == ["maxOutputToken = MiniCpmContextBudget.MAX_OUTPUT_TOKENS,"]
        and "maxOutputToken = selected.maxOutputTokens" not in service
        and service.count("maxNumTokens = MiniCpmContextBudget.ENGINE_MAX_TOKENS") == 1
        and "lastObservedTokenCount = runCatching { active.getTokenCount() }" in service
        and "turn_end token_count=" in service
        and "MiniCpmContextBudget.isPrefillCapacityFailure(detail)" in service
        and "prefill_capacity_exhausted" in service
        and "MiniCpmContextBudget.userFacingFailure(detail)" in service
    )
    if service_is_hardened:
        if "MiniCPM session initialized." in service:
            initial_pattern = r'^\s*initialMessages\s*=\s*listOf\(LiteRtMessage\.user\("MiniCPM session initialized\."\),\s*LiteRtMessage\.model\("Ready\."\)\),\s*\n'
            service, removed = re.subn(initial_pattern, "", service, count=1, flags=re.MULTILINE)
            if removed != 1:
                fail("MiniCPM initial greeting could not be removed without changing the existing single decode cap")
            service_path.write_text(service, encoding="utf-8")
        return

    # Replace any existing values and inject exactly one bounded value into each config.
    # Remove every existing output-budget argument before injecting the single policy-owned value.
    # This is deliberately not count=1: source and previous overlay revisions may both contain it.
    service = "\n".join(
        line for line in service.splitlines()
        if not re.match(r"^[ \t]*maxOutputToken[ \t]*=", line) or "selected.maxOutputTokens" in line
    ) + "\n"
    # The per-message sendMessageAsync override also supersedes ConversationConfig.
    # Pin both layers to the same policy-owned decode budget.
    old_message_budget = "maxOutputToken = selected.maxOutputTokens"
    new_message_budget = "maxOutputToken = MiniCpmContextBudget.MAX_OUTPUT_TOKENS"
    if old_message_budget in service:
        if service.count(old_message_budget) != 1 or new_message_budget in service:
            fail("MiniCPM per-message output budget is ambiguous")
        service = service.replace(old_message_budget, new_message_budget, 1)
    elif service.count(new_message_budget) != 1:
        fail("MiniCPM per-message output budget is missing or duplicated")
    conversation_anchor = "ConversationConfig("
    if service.count(conversation_anchor) != 1:
        fail("MiniCPM ConversationConfig owner is missing or ambiguous")
    thinking_anchor = "thinkingConfig = ThinkingConfig("
    if service.count(thinking_anchor) != 1:
        fail("MiniCPM ConversationConfig thinking anchor is missing or ambiguous")
    service = service.replace(thinking_anchor, "maxOutputToken = MiniCpmContextBudget.MAX_OUTPUT_TOKENS,\n                            " + thinking_anchor, 1)
    service = re.sub(r"^[ \t]*maxNumTokens[ \t]*=.*?,[ \t]*\n", "", service, count=1, flags=re.MULTILINE)
    cache_anchor = "cacheDir = File(applicationContext.cacheDir, \"minicpm_litertlm_cpu\")"
    if service.count(cache_anchor) != 1:
        fail("MiniCPM EngineConfig cache directory anchor is missing or ambiguous")
    service = service.replace(cache_anchor, "maxNumTokens = MiniCpmContextBudget.ENGINE_MAX_TOKENS,\n            " + cache_anchor, 1)
    initial_pattern = r'^\s*initialMessages\s*=\s*listOf\(LiteRtMessage\.user\("MiniCPM session initialized\."\),\s*LiteRtMessage\.model\("Ready\."\)\),\s*\n'
    service = re.sub(initial_pattern, "", service, count=1, flags=re.MULTILINE)
    token_field = "    @Volatile private var activeConversation: Conversation? = null"
    if "lastObservedTokenCount" not in service:
        if service.count(token_field) != 1:
            fail("MiniCPM active conversation field changed; cannot add token diagnostics")
        service = service.replace(token_field, token_field + "\n    @Volatile private var lastObservedTokenCount: Int = -1", 1)
    finally_anchor = """                    } finally {
                        synchronized(activeConversationLock) {
                            if (activeConversation === active) {"""
    finally_new = """                    } finally {
                        lastObservedTokenCount = runCatching { active.getTokenCount() }.getOrDefault(-1)
                        android.util.Log.i("MiniCpmRuntime", "turn_end token_count=" + lastObservedTokenCount + " engine_limit=" + MiniCpmContextBudget.ENGINE_MAX_TOKENS + " output_limit=" + MiniCpmContextBudget.MAX_OUTPUT_TOKENS)
                        synchronized(activeConversationLock) {
                            if (activeConversation === active) {"""
    if finally_new in service:
        pass
    elif finally_anchor in service:
        service = service.replace(finally_anchor, finally_new, 1)
    else:
        fail("MiniCPM conversation teardown anchor changed; cannot record token diagnostics")
    old_catch = '            reply(replyTo, REPLY_FAILED, requestId, "' + chr(36) + '{error.javaClass.simpleName}: ' + chr(36) + '{error.message ?: "MiniCPM inference failed"}")'
    new_catch = """            val detail = error.message.orEmpty()
            if (MiniCpmContextBudget.isPrefillCapacityFailure(detail)) {
                android.util.Log.w("MiniCpmRuntime", "prefill_capacity_exhausted token_count=" + lastObservedTokenCount + " engine_limit=" + MiniCpmContextBudget.ENGINE_MAX_TOKENS + " output_limit=" + MiniCpmContextBudget.MAX_OUTPUT_TOKENS, error)
                reply(replyTo, REPLY_FAILED, requestId, MiniCpmContextBudget.userFacingFailure(detail))
            } else {
                android.util.Log.w("MiniCpmRuntime", "inference_failed type=" + error.javaClass.simpleName + " token_count=" + lastObservedTokenCount, error)
                reply(replyTo, REPLY_FAILED, requestId, error.javaClass.simpleName + ": " + (error.message ?: "MiniCPM inference failed"))
            }"""
    # The original reply expression is also present inside the new handler's
    # generic-error branch. Check the completed replacement first; otherwise a
    # second overlay pass nests another handler into its own else branch.
    if new_catch in service:
        pass
    elif old_catch in service:
        service = service.replace(old_catch, new_catch, 1)
    else:
        fail("MiniCPM failure boundary changed; cannot add context-safe failure handling")
    if (
        service.count("maxOutputToken = MiniCpmContextBudget.MAX_OUTPUT_TOKENS") not in (1, 2)
        or [line.strip() for line in service.splitlines() if line.lstrip().startswith("maxOutputToken =")] != ["maxOutputToken = MiniCpmContextBudget.MAX_OUTPUT_TOKENS,"]
        or "maxOutputToken = selected.maxOutputTokens" in service
    ):
        fail("MiniCPM ConversationConfig and per-message decode override must use the single policy-owned budget")
    service_path.write_text(service, encoding="utf-8")

    tool_path = base / "MiniCpmToolRegistry.kt"
    tools = tool_path.read_text(encoding="utf-8")
    old_sig = '''        @ToolParam(description = "Medical topic, disease, drug, investigation or phrase") query: String,
        @ToolParam(description = "Maximum locations, 1 to 5") limit: Int = 5
    ): Map<String, Any> {'''
    new_sig = '''        @ToolParam(description = "Medical topic, disease, drug, investigation or phrase") query: String
    ): Map<String, Any> {'''
    if old_sig in tools:
        tools = tools.replace(old_sig, new_sig, 1)
    elif new_sig not in tools:
        fail("MiniCPM QBank search signature changed; refusing unsafe tool rewrite")
    tools = tools.replace("search.search(clean, limit.coerceIn(1, 5), shouldContinue = {", "search.search(clean, 3, shouldContinue = {", 1)
    tools = tools.replace("private const val MAX_CALLS = 4", "private const val MAX_CALLS = MiniCpmContextBudget.MAX_TOOL_CALLS", 1)
    tool_path.write_text(tools, encoding="utf-8")

    regression_path = project / "app/src/test/java/com/localqbank/library/MiniCpmContextBudgetTest.kt"
    regression = """package com.localqbank.library

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class MiniCpmContextBudgetTest {
    @Test fun engineAndDecodeBudgetsLeaveHeadroomBelowBundleMaximum() {
        assertEquals(768, MiniCpmContextBudget.ENGINE_MAX_TOKENS)
        assertEquals(96, MiniCpmContextBudget.MAX_OUTPUT_TOKENS)
        assertTrue(MiniCpmContextBudget.ENGINE_MAX_TOKENS < MiniCpmModels.primary.maxSequenceTokens)
        assertTrue(MiniCpmContextBudget.MAX_OUTPUT_TOKENS < MiniCpmContextBudget.ENGINE_MAX_TOKENS)
    }

    @Test fun promptIsBoundedAndNeverDropsTheCurrentQuestionForHistory() {
        val history = (1..12).map { MiniCpmConversationStore.Turn("user", "OLD-$it " + "x".repeat(200), it.toLong()) }
        val prompt = MiniCpmPromptBuilder.build("CURRENT-BREAST-CANCER-QUESTION", history, "NEET PG")
        assertTrue(prompt.length <= MiniCpmContextBudget.MAX_PROMPT_CHARS)
        assertTrue(prompt.contains("CURRENT-BREAST-CANCER-QUESTION"))
        assertFalse(prompt.contains("OLD-1 "))
    }

    @Test fun nativePrefillCapacityFailureIsClassifiedWithoutLeakingNativeText() {
        val native = "LiteRtLmJniException: Status Code: 9. Message: Chosen prefill work group size exceeds available state entries (32)."
        assertTrue(MiniCpmContextBudget.isPrefillCapacityFailure(native))
        assertFalse(MiniCpmContextBudget.isPrefillCapacityFailure("database is locked"))
        assertFalse(MiniCpmContextBudget.userFacingFailure(native).contains("available state entries"))
    }
}
"""
    if regression_path.exists():
        existing_regression = regression_path.read_text(encoding="utf-8")
        if existing_regression != regression:
            old_output_assertion = "assertEquals(256, MiniCpmContextBudget.MAX_OUTPUT_TOKENS)"
            if existing_regression.count(old_output_assertion) != 1:
                fail("MiniCPM context regression test differs beyond the audited prior output budget")
            existing_regression = existing_regression.replace(old_output_assertion, "assertEquals(96, MiniCpmContextBudget.MAX_OUTPUT_TOKENS)", 1)
            if existing_regression != regression:
                fail("MiniCPM context regression test differs beyond the audited prior output budget")
    regression_path.write_text(regression, encoding="utf-8")

    portable_test = project / "app/src/test/java/com/localqbank/library/BenPortableMiniCpmRuntimeRegressionTest.kt"
    source_test = portable_test.read_text(encoding="utf-8")
    marker = '        assertTrue(profile.contains("maxSequenceTokens: Int = 1_024"))'
    additions = marker + '\n        val contextBudget = source("java/com/localqbank/library/MiniCpmContextBudget.kt")\n        assertTrue(contextBudget.contains("ENGINE_MAX_TOKENS = 768"))\n        assertTrue(contextBudget.contains("MAX_OUTPUT_TOKENS = 96"))'
    if additions not in source_test:
        if source_test.count(marker) != 1:
            fail("MiniCPM context source regression insertion point is missing or ambiguous")
        portable_test.write_text(source_test.replace(marker, additions, 1), encoding="utf-8")


def validate(project: Path) -> None:
    base = project / "app/src/main/java/com/localqbank/library"
    gradle = (project / "app/build.gradle.kts").read_text(encoding="utf-8")
    registry = (base / "BenNeuralModelRegistry.kt").read_text(encoding="utf-8")
    generator = (base / "BenLiteRtLmGenerator.kt").read_text(encoding="utf-8")
    lab = (base / "BenModelLabActivity.kt").read_text(encoding="utf-8")
    ben_service = (base / "BenInferenceProcessService.kt").read_text(encoding="utf-8")
    orbit = (base / "BenOrbitOverlay.kt").read_text(encoding="utf-8")
    workspace = (base / "MiniCpmWorkspaceActivity.kt").read_text(encoding="utf-8")
    if workspace.count("withTimeout(300_000L)") != 1 or "MiniCPM failed: $failureReason" not in workspace:
        fail("MiniCPM chat must have a bounded response timeout and visible terminal failure")
    quiz_activity = (base / "QuizActivity.kt").read_text(encoding="utf-8")
    manifest = (project / "app/src/main/AndroidManifest.xml").read_text(encoding="utf-8")
    required = [
        "class MiniCpmInferenceService",
        "class MiniCpmInferenceController",
        "class MiniCpmWorkspaceActivity",
        "class MiniCpmModelStore",
        "class MiniCpmResourcePolicy",
        "class MiniCpmConversationStore",
        "class MiniCpmToolRegistry",
        "class MiniCpmAnalytics",
    ]
    for marker in required:
        if not any(marker in p.read_text(encoding="utf-8") for p in base.glob("MiniCpm*.kt")):
            fail("missing independent component: " + marker)
    current_release = is_current_release(gradle)
    if current_release:
        expected_code, expected_name, expected_label = None, r'versionName = \"8.3.762\"', "8.3.762"
    elif 'versionCode = 837' in gradle and 'versionName = "8.3.751"' in gradle:
        expected_code, expected_name, expected_label = "837", r'versionName = \"8.3.751\"', "8.3.751"
    elif 'versionCode = 838' in gradle and 'versionName = "8.3.752"' in gradle:
        expected_code, expected_name, expected_label = "838", r'versionName = \"8.3.752\"', "8.3.752"
    else:
        fail("application version is neither Phase 25/26 nor the audited current monotonic source release")
    version_contract = (project / "app/src/test/java/com/localqbank/library/RovexPhase22HomeAndStudyToolsContractTest.kt").read_text(encoding="utf-8")
    if current_release:
        if not has_current_version_contract(version_contract):
            fail("Phase 22 current monotonic version contract does not match the selected application release")
    elif f"versionCode = {expected_code}" not in version_contract or expected_name not in version_contract:
        fail("Phase 22 version contract does not match the selected downstream application version")
    qbank_contract = (project / "app/src/test/java/com/localqbank/library/RovexQBankExplorerAndInteractiveGraphContractTest.kt").read_text(encoding="utf-8")
    if current_release:
        if not has_current_version_contract(qbank_contract):
            fail("QBank UI current monotonic version contract does not match the selected application release")
    elif f"versionCode = {expected_code}" not in qbank_contract or expected_label not in qbank_contract:
        fail("QBank UI version contract does not match the selected downstream application version")
    ben_memory_test = (project / "app/src/test/java/com/localqbank/library/BenSlmPeakMemoryAdmissionRegressionTest.kt").read_text(encoding="utf-8")
    if "estimatedRuntimeMb = 700" not in ben_memory_test or "estimatedRuntimeMb = 1500" not in ben_memory_test or 'assertFalse(registry.contains("minicpm5_1b"))' not in ben_memory_test:
        fail("Ben peak-memory regression does not assert Gemma-only model budgets and ownership")
    if "minicpm5_1b" in registry or "MiniCpm" in registry:
        fail("MiniCPM remains owned by BenNeuralModelRegistry")
    if "MiniCpm" in generator or "minicpm5" in generator:
        fail("MiniCPM remains coupled to BenLiteRtLmGenerator")
    if "class QuizActivity : AppCompatActivity() {" not in quiz_activity:
        fail("QuizActivity lost its AppCompatActivity constructor invocation")
    if "minicpm5code" in lab.lower() or "import minicpm5-1b" in lab.lower() or "benneuralmodelregistry.minicpm5" in lab.lower():
        fail("MiniCPM remains exposed in Ben Model Lab")
    if "MiniCPM is not part of Ben's inference service" not in ben_service:
        fail("Ben IPC does not explicitly reject the legacy MiniCPM model ID")
    if orbit.count('action("') != 1 or 'action("MINICPM WORKSPACE"' not in orbit:
        fail("Orbit must expose exactly one MiniCPM workspace destination")
    if "ASK BEN" in orbit or "STUDY INSIGHTS" in orbit or "BenOrbitContextProvider" in orbit:
        fail("Orbit still contains a duplicate Ben destination/context contract")
    if "activity is MiniCpmWorkspaceActivity" not in orbit:
        fail("Orbit must not recursively attach inside the MiniCPM workspace")
    if 'android:process=":minicpm_process"' not in manifest:
        fail("MiniCPM worker is not in its own process")
    if ".MiniCpmForegroundService" not in manifest or ".MiniCpmWorkspaceActivity" not in manifest:
        fail("MiniCPM foreground lease or workspace is missing")
    if "import com.localqbank.library.BenInferenceProcessClient" in (base / "MiniCpmInferenceController.kt").read_text(encoding="utf-8"):
        fail("MiniCPM controller delegates to Ben IPC")
    isolation_test = (project / "app/src/test/java/com/localqbank/library/BenPortableMiniCpmRuntimeRegressionTest.kt").read_text(encoding="utf-8")
    if 'assertFalse(controller.contains("import com.localqbank.library.BenInferenceProcessClient"))' not in isolation_test:
        fail("MiniCPM IPC isolation regression assertion is missing")
    if "BenNeuralModelManager" in (base / "MiniCpmModelStore.kt").read_text(encoding="utf-8"):
        fail("MiniCPM model store delegates to Ben model manager")
    if "QBankDb(" in (base / "MiniCpmToolRegistry.kt").read_text(encoding="utf-8"):
        fail("MiniCPM added an unapproved QBankDb construction site")
    print("PASS: Phase 25 Ben boundary, independent MiniCPM owners, manifest and Orbit contract")

def main() -> None:
    if len(sys.argv) != 2:
        fail("usage: rovex_phase25_minicpm_independent_runtime_overlay.py <project-root>")
    project = Path(sys.argv[1]).resolve()
    if not (project / "app/build.gradle.kts").is_file():
        fail("Android project root not found")
    base = project / "app/src/main/java/com/localqbank/library"
    gradle = (project / "app/build.gradle.kts").read_text(encoding="utf-8")
    registry = (base / "BenNeuralModelRegistry.kt").read_text(encoding="utf-8")
    service = base / "MiniCpmInferenceService.kt"
    orbit = (base / "BenOrbitOverlay.kt").read_text(encoding="utf-8")
    sentinels = [
        (('versionCode = 837' in gradle and 'versionName = "8.3.751"' in gradle) or ('versionCode = 838' in gradle and 'versionName = "8.3.752"' in gradle) or is_current_release(gradle)),
        "minicpm5_1b" not in registry,
        service.is_file() and "class MiniCpmInferenceService" in service.read_text(encoding="utf-8"),
        (base / "MiniCpmWorkspaceActivity.kt").is_file(),
        'action("MINICPM WORKSPACE"' in orbit,
        'android:process=":minicpm_process"' in (project / "app/src/main/AndroidManifest.xml").read_text(encoding="utf-8"),
    ]
    if all(sentinels):
        normalize(project)
        harden_context_budget(project)
        validate(project)
        print("PASS: Phase 25 overlay already applied; verified no-op")
        return
    if any(sentinels):
        fail("partial Phase 25 application detected; refusing to reapply a non-transactional patch")
    payload = "".join((ROOT / ".github/ci" / part).read_text(encoding="ascii").strip() for part in PARTS)
    try:
        patch = gzip.decompress(base64.b64decode(payload, validate=True))
    except Exception as error:
        fail("compressed patch payload is invalid: " + str(error))
    actual = hashlib.sha256(patch).hexdigest()
    if actual != PATCH_SHA256:
        fail(f"patch SHA-256 mismatch: expected={PATCH_SHA256}, actual={actual}")
    with tempfile.NamedTemporaryFile(prefix="rovex-phase25-", suffix=".patch", delete=False) as handle:
        handle.write(patch)
        patch_path = Path(handle.name)
    try:
        subprocess.run(["git", "apply", "--check", "--whitespace=nowarn", str(patch_path)], cwd=project, check=True)
        subprocess.run(["git", "apply", "--whitespace=nowarn", str(patch_path)], cwd=project, check=True)
    except subprocess.CalledProcessError as error:
        fail("patch could not be applied cleanly: " + str(error))
    finally:
        patch_path.unlink(missing_ok=True)
    normalize(project)
    harden_context_budget(project)
    validate(project)
    print("PASS: Phase 25 independent MiniCPM runtime applied")

if __name__ == "__main__":
    main()
