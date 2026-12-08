#!/usr/bin/env python3
"""Phase 15: harden MiniCPM5 selection, native-thread ownership and reasoning defaults."""
from pathlib import Path
import sys
root = Path(sys.argv[1])
base = "app/src/main/java/com/localqbank/library/"
def patch(rel, old, new, label):
    path = root / rel
    source = path.read_text()
    count = source.count(old)
    if count != 1:
        raise SystemExit(f"{label}: expected exactly one match, found {count} in {rel}")
    path.write_text(source.replace(old, new, 1))
def replace_file(rel, content):
    (root / rel).write_text(content)

patch(base + "BenNeuralModelRegistry.kt",
"""        val offline: Boolean = true,
        val thinkingEnabled: Boolean = false,
        val thinkingTokenBudget: Int = 0
""",
"""        val offline: Boolean = true,
        val thinkingEnabled: Boolean = false,
        val thinkingTokenBudget: Int = 0,
        val topK: Int = 20,
        val topP: Double = 0.9,
        val temperature: Double = 0.2
""", "centralized model sampling policy")
patch(base + "BenNeuralModelRegistry.kt",
"""        estimatedModelMb = 840,
        estimatedRuntimeMb = 2300,
        recommendedMaxSequenceLength = 1024,
        thinkingEnabled = true,
        thinkingTokenBudget = 128
""",
"""        estimatedModelMb = 840,
        // Provisional admission estimate, not a measured device RSS figure.
        // Includes weights, runtime arenas, activations and a modest 2K context.
        estimatedRuntimeMb = 2300,
        recommendedMaxSequenceLength = 2048,
        thinkingEnabled = false,
        thinkingTokenBudget = 0,
        topK = 40,
        topP = 0.95,
        temperature = 1.0
""", "MiniCPM5 safe direct-answer defaults")
patch(base + "BenNeuralModelRegistry.kt",
"""    /** Select the strongest installed model that passes the complete RAM/thermal gate. */
    fun selectGenerative(context: android.content.Context): ModelProfile {
        val app = context.applicationContext
        val models = BenNeuralModelManager(app)
        val governor = BenAiResourceGovernor(app)
        val policy = BenAiRuntimePolicy(app)
        val candidates = listOf(minicpm5_1b, gemma3_1b_int4, gemma3_270m)
        return candidates.firstOrNull { profile ->
            models.installed(profile) != null &&
                governor.mayRun(policy, profile.estimatedModelMb, profile.estimatedRuntimeMb, foreground = true)
        } ?: gemma3_270m
    }
""",
"""    /** Returns only an installed model that currently passes all admission gates. */
    fun selectGenerative(context: android.content.Context): ModelProfile? {
        val app = context.applicationContext
        val models = BenNeuralModelManager(app)
        val governor = BenAiResourceGovernor(app)
        val policy = BenAiRuntimePolicy(app)
        val candidates = listOf(minicpm5_1b, gemma3_1b_int4, gemma3_270m)
        return candidates.firstOrNull { profile ->
            models.installed(profile) != null &&
                governor.mayRun(policy, profile.estimatedModelMb, profile.estimatedRuntimeMb, foreground = true)
        }
    }
""", "strict installed-and-admitted model selection")

generator = r'''package com.localqbank.library

import android.content.Context
import com.google.ai.edge.litertlm.Backend
import com.google.ai.edge.litertlm.Content
import com.google.ai.edge.litertlm.Contents
import com.google.ai.edge.litertlm.Conversation
import com.google.ai.edge.litertlm.ConversationConfig
import com.google.ai.edge.litertlm.Engine
import com.google.ai.edge.litertlm.EngineConfig
import com.google.ai.edge.litertlm.SamplerConfig
import com.google.ai.edge.litertlm.ThinkingConfig
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.asCoroutineDispatcher
import kotlinx.coroutines.channels.ProducerScope
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.channelFlow
import kotlinx.coroutines.flow.collect
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.withContext
import kotlinx.coroutines.runBlocking
import java.io.File
import java.util.concurrent.Executors
import java.util.concurrent.atomic.AtomicBoolean

/**
 * Single-owner LiteRT-LM adapter for Ben.
 * The dedicated executor owns Engine and Conversation lifecycle and native operations.
 * Ben's isolated inference service remains the process/transport owner.
 */
class BenLiteRtLmGenerator(context: Context) : AutoCloseable {
    private val app = context.applicationContext
    private val models = BenNeuralModelManager(app)
    private val mutex = Mutex()
    private val nativeExecutor = Executors.newSingleThreadExecutor { task ->
        Thread(task, "ben-litert-native").apply { isDaemon = true }
    }
    private val nativeDispatcher = nativeExecutor.asCoroutineDispatcher()
    private val closed = AtomicBoolean(false)
    private var engine: Engine? = null
    private var conversation: Conversation? = null
    private var activeModelPath: String? = null
    private var lastUsedAtMs: Long = 0L

    data class Result(val text: String, val elapsedMs: Long, val modelMb: Int)

    suspend fun generate(prompt: String, maxOutputTokens: Int = 192): Result? = withContext(Dispatchers.IO) {
        val selected = BenNeuralModelRegistry.selectGenerative(app) ?: return@withContext null
        val started = System.nanoTime()
        val chunks = mutableListOf<String>()
        generateStream(prompt, maxOutputTokens).collect { chunks += it }
        val text = chunks.joinToString("").trim()
        text.takeIf { it.isNotBlank() }?.let {
            Result(it.take(8_000), (System.nanoTime() - started) / 1_000_000L, selected.estimatedModelMb)
        }
    }

    fun generateStream(
        prompt: String,
        maxOutputTokens: Int = 192,
        onCancel: () -> Boolean = { false },
        onNativeCancelReady: (((() -> Unit)) -> Unit)? = null,
    ): Flow<String> = channelFlow {
        val clean = prompt.trim().take(6_000)
        if (clean.isBlank()) return@channelFlow
        if (closed.get()) throw IllegalStateException("Ben LiteRT runtime is closed")
        val selected = BenNeuralModelRegistry.selectGenerative(app)
        if (selected == null) {
            BenNeuralTelemetry.blocked("No installed Ben language model passes resource admission")
            return@channelFlow
        }
        val installed = models.installed(selected)
        if (installed == null) {
            BenNeuralTelemetry.blocked("Selected Ben language model is no longer installed")
            return@channelFlow
        }
        val governor = BenAiResourceGovernor(app)
        val policy = BenAiRuntimePolicy(app)
        if (!governor.mayRun(policy, selected.estimatedModelMb, selected.estimatedRuntimeMb, foreground = true)) {
            BenNeuralTelemetry.blocked("Ben generation blocked by resource admission")
            return@channelFlow
        }
        val powerSave = governor.snapshot(foreground = true).powerSave
        val outputLimit = (if (powerSave) minOf(maxOutputTokens, 96) else maxOutputTokens).coerceIn(32, 256)
        mutex.withLock {
            withContext(nativeDispatcher) {
                val now = System.currentTimeMillis()
                try {
                    if (engine == null || conversation == null ||
                        activeModelPath != installed.file.absolutePath ||
                        now - lastUsedAtMs > SESSION_IDLE_TIMEOUT_MS
                    ) initialize(installed.file, selected)
                    val active = conversation ?: throw IllegalStateException("LiteRT conversation unavailable")
                    onNativeCancelReady?.invoke { runCatching { active.cancelProcess() } }
                    active.sendMessageAsync(
                        Contents.of(Content.Text(clean)),
                        maxOutputToken = outputLimit,
                    ).collect { message ->
                        if (onCancel()) {
                            runCatching { active.cancelProcess() }
                            throw CancellationException("Ben inference cancelled")
                        }
                        message.contents.contents.filterIsInstance<Content.Text>().forEach { part ->
                            send(part.text)
                        }
                    }
                    lastUsedAtMs = System.currentTimeMillis()
                    policy.recordBackendSuccess()
                } catch (error: CancellationException) {
                    runCatching { conversation?.cancelProcess() }
                    closeLocked()
                    throw error
                } catch (error: Exception) {
                    BenNeuralTelemetry.error("Ben SLM (\${selected.name}): \${error.javaClass.simpleName}")
                    policy.recordBackendFailure()
                    closeLocked()
                    throw error
                }
            }
        }
    }

    private fun initialize(modelFile: File, selected: BenNeuralModelRegistry.ModelProfile) {
        closeLocked()
        val candidate = Engine(
            EngineConfig(
                modelPath = modelFile.absolutePath,
                backend = Backend.CPU(),
                maxNumTokens = selected.recommendedMaxSequenceLength.coerceIn(1_024, 4_096),
                cacheDir = File(app.cacheDir, "ben_litertlm_cpu").apply { mkdirs() }.absolutePath,
            )
        )
        var initialized = false
        try {
            candidate.initialize()
            initialized = true
            val newConversation = candidate.createConversation(
                ConversationConfig(
                    samplerConfig = SamplerConfig(
                        topK = selected.topK,
                        topP = selected.topP,
                        temperature = selected.temperature,
                    ),
                    thinkingConfig = ThinkingConfig(
                        enableThinking = selected.thinkingEnabled,
                        thinkingTokenBudget = selected.thinkingTokenBudget,
                    ),
                    systemInstruction = Contents.of(
                        Content.Text(
                            "You are Ben, an offline medical-study assistant. " +
                                "Use supplied local QBank and study evidence as the factual basis. " +
                                "Distinguish established facts from uncertainty. Do not invent doses, " +
                                "guidelines, citations, patient findings or answer-key evidence. " +
                                "Explain the decisive concept and relevant distractor distinction concisely. " +
                                "Ben's deterministic verifier remains authoritative."
                        )
                    )
                )
            )
            engine = candidate
            conversation = newConversation
            activeModelPath = modelFile.absolutePath
            lastUsedAtMs = System.currentTimeMillis()
            BenNeuralTelemetry.stage(BenNeuralTelemetry.Stage.GENERATION, "LiteRT-LM CPU backend selected", selected.name, "CPU")
        } catch (error: Exception) {
            if (initialized) runCatching { candidate.close() }
            throw error
        }
    }

    private fun closeLocked() {
        val oldConversation = conversation
        conversation = null
        runCatching { oldConversation?.close() }
        val oldEngine = engine
        engine = null
        runCatching { oldEngine?.close() }
        activeModelPath = null
        lastUsedAtMs = 0L
    }

    override fun close() {
        if (!closed.compareAndSet(false, true)) return
        runCatching { runBlocking(nativeDispatcher) { mutex.withLock { closeLocked() } } }
        nativeDispatcher.close()
    }

    companion object {
        private const val SESSION_IDLE_TIMEOUT_MS = 120_000L
    }
}
'''
replace_file(base + "BenLiteRtLmGenerator.kt", generator)

patch(base + "BenInferenceProcessService.kt",
"""        val profile = BenNeuralModelRegistry.selectGenerative(applicationContext)
        val installed = BenNeuralModelManager(applicationContext).installed(profile)
""",
"""        val profile = BenNeuralModelRegistry.selectGenerative(applicationContext)
            ?: run {
                sendTerminal(control, failed = true, error = "No installed Ben model passes resource admission")
                return
            }
        val installed = BenNeuralModelManager(applicationContext).installed(profile)
""", "service nullable model selection")
patch(base + "BenGroundedNeuralPipeline.kt",
"""        val generatorProfile = BenNeuralModelRegistry.selectGenerative(app)
        BenNeuralTelemetry.stage(BenNeuralTelemetry.Stage.GENERATION, "Generating grounded draft", generatorProfile.name, "Generation")
""",
"""        val generatorProfile = BenNeuralModelRegistry.selectGenerative(app) ?: run {
            BenNeuralTelemetry.stage(BenNeuralTelemetry.Stage.FALLBACK, "No installed neural model passed resource admission")
            return@withContext null
        }
        BenNeuralTelemetry.stage(BenNeuralTelemetry.Stage.GENERATION, "Generating grounded draft", generatorProfile.name, "Generation")
""", "grounded pipeline nullable model selection")

patch(base + "BenLiteRtLmDirectSession.kt",
"""    private val profile: BenNeuralModelRegistry.ModelProfile
        get() = BenNeuralModelRegistry.selectGenerative(app)
""",
"""    private val profile: BenNeuralModelRegistry.ModelProfile?
        get() = BenNeuralModelRegistry.selectGenerative(app)
""", "direct session nullable profile")
patch(base + "BenLiteRtLmDirectSession.kt",
"""        val installed = models.installed(profile)
            ?: return@withContext Result.failure(IllegalStateException("No supported Gemma SLM is installed"))
        if (!governor.mayRun(policy, profile.estimatedModelMb, profile.estimatedRuntimeMb, foreground = true))
""",
"""        val selected = profile
            ?: return@withContext Result.failure(IllegalStateException("No installed model passes resource admission"))
        val installed = models.installed(selected)
            ?: return@withContext Result.failure(IllegalStateException("Selected model is not installed"))
        if (!governor.mayRun(policy, selected.estimatedModelMb, selected.estimatedRuntimeMb, foreground = true))
""", "direct session selected profile")
patch(base + "BenLiteRtLmDirectSession.kt", "initialize(installed.file, profile)", "initialize(installed.file, selected)", "direct session initialization profile")
patch(base + "BenLiteRtLmDirectSession.kt",
"""import com.google.ai.edge.litertlm.SamplerConfig
""",
"""import com.google.ai.edge.litertlm.SamplerConfig
import com.google.ai.edge.litertlm.ThinkingConfig
""", "direct session thinking import")
patch(base + "BenLiteRtLmDirectSession.kt",
"""                        samplerConfig = SamplerConfig(topK = 20, topP = 0.9, temperature = 0.2),
""",
"""                        samplerConfig = SamplerConfig(topK = selectedProfile.topK, topP = selectedProfile.topP, temperature = selectedProfile.temperature),
                        thinkingConfig = ThinkingConfig(enableThinking = selectedProfile.thinkingEnabled, thinkingTokenBudget = selectedProfile.thinkingTokenBudget),
""", "direct session sampling policy")
patch(base + "BenLiteRtLmDirectSession.kt",
"""        for (backendName in listOf("GPU", "CPU")) {
            val backend = if (backendName == "GPU") Backend.GPU() else Backend.CPU()
            val candidate = Engine(
""",
"""        val backendName = "CPU"
        run {
            val candidate = Engine(
""", "direct session CPU-only backend")
patch(base + "BenLiteRtLmDirectSession.kt",
"""                        Content.Text("You are Gemma, Ben's offline medical-study SLM. Answer from supplied context, do not invent facts or citations, and explain uncertainty.")
""",
"""                        Content.Text("You are Ben, an offline medical-study assistant. Answer from supplied local evidence, state uncertainty, and do not invent medical facts or citations.")
""", "direct session generic instruction")

patch(base + "BenModelLabActivity.kt",
"""Download the official .litertlm bundle from litert-community/MiniCPM5-1B, then import it here.""",
"""Download minicpm_wi4b32_wi8_afp32.litertlm from litert-community/MiniCPM5-1B, then import it here. Thinking is disabled for bounded mobile latency; grounded retrieval and Ben's verifier remain active.""",
"exact MiniCPM5 bundle guidance")
patch("app/build.gradle.kts", "versionCode = 814", "versionCode = 815", "versionCode")
patch("app/build.gradle.kts", 'versionName = "8.3.728"', 'versionName = "8.3.729"', "versionName")

test = r'''package com.localqbank.library

import java.io.File
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class BenPortableMiniCpmRuntimeRegressionTest {
    private fun source(path: String): String {
        val root = File(System.getProperty("user.dir"))
        val candidates = listOf(File(root, "src/main/$path"), File(root, "app/src/main/$path"))
        return candidates.firstOrNull { it.isFile }?.readText() ?: error("Missing $path")
    }

    @Test fun evidenceUsesActualTextProperty() {
        val memory = source("java/com/localqbank/library/BenWorkingMemory.kt")
        val pipeline = source("java/com/localqbank/library/BenGroundedNeuralPipeline.kt")
        assertTrue(memory.contains("data class Evidence(val sourceId: Long, val text: String)"))
        assertTrue(pipeline.contains("it.text.startsWith"))
        assertFalse(pipeline.contains("it.note.startsWith"))
    }

    @Test fun miniCpmUsesPortableCpuAndNoTruncatedThinkingDefault() {
        val registry = source("java/com/localqbank/library/BenNeuralModelRegistry.kt")
        val generator = source("java/com/localqbank/library/BenLiteRtLmGenerator.kt")
        assertTrue(registry.contains("minicpm5_1b_w4"))
        assertTrue(registry.contains("estimatedRuntimeMb = 2300"))
        assertTrue(registry.contains("thinkingEnabled = false"))
        assertTrue(registry.contains("recommendedMaxSequenceLength = 2048"))
        assertTrue(generator.contains("Executors.newSingleThreadExecutor"))
        assertTrue(generator.contains("Backend.CPU()"))
        assertFalse(generator.contains("Backend.GPU()"))
        assertTrue(generator.contains("ThinkingConfig("))
    }

    @Test fun modelSelectionNeverReturnsAnUninstalledFallback() {
        val registry = source("java/com/localqbank/library/BenNeuralModelRegistry.kt")
        assertTrue(registry.contains("fun selectGenerative(context: android.content.Context): ModelProfile?"))
        assertTrue(registry.contains("return candidates.firstOrNull"))
        assertFalse(registry.contains("?: gemma3_270m"))
    }

    @Test fun modelLabImportsMiniCpm() {
        val lab = source("java/com/localqbank/library/BenModelLabActivity.kt")
        assertTrue(lab.contains("minicpm5Code"))
        assertTrue(lab.contains("BenNeuralModelRegistry.minicpm5_1b"))
        assertTrue(lab.contains("minicpm_wi4b32_wi8_afp32.litertlm"))
    }
}
'''
replace_file("app/src/test/java/com/localqbank/library/BenPortableMiniCpmRuntimeRegressionTest.kt", test)
print("PASS: Phase 15 native ownership, safe model admission and MiniCPM5 reasoning defaults applied (v8.3.729 / versionCode 815)")
