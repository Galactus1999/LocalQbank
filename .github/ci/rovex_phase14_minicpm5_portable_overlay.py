#!/usr/bin/env python3
"""Phase 14: portable MiniCPM5-1B LiteRT-LM backend and compile repair."""
from pathlib import Path
import sys

root = Path(sys.argv[1])

def patch(rel, old, new, label):
    path = root / rel
    source = path.read_text()
    count = source.count(old)
    if count != 1:
        raise SystemExit(f"{label}: expected exactly one match, found {count} in {rel}")
    path.write_text(source.replace(old, new, 1))

base = "app/src/main/java/com/localqbank/library/"

# Repair the current CI blocker: BenWorkingMemory.Evidence exposes text, not note.
patch(base + "BenGroundedNeuralPipeline.kt",
      '.filter { it.note.startsWith("Second-hop") }',
      '.filter { it.text.startsWith("Second-hop") }',
      "Evidence property compile repair")

# Keep model-specific reasoning controls in model metadata; do not scatter model IDs.
patch(base + "BenNeuralModelRegistry.kt",
      """        val recommendedMaxSequenceLength: Int,
        val offline: Boolean = true
""",
      """        val recommendedMaxSequenceLength: Int,
        val offline: Boolean = true,
        val thinkingEnabled: Boolean = false,
        val thinkingTokenBudget: Int = 0
""", "model profile reasoning policy")

patch(base + "BenNeuralModelRegistry.kt",
      """    /** Select the strongest installed model admitted by the existing resource governor. */
    fun selectGenerative(context: android.content.Context): ModelProfile {
        val app = context.applicationContext
        val models = BenNeuralModelManager(app)
        val governor = BenAiResourceGovernor(app)
        val policy = BenAiRuntimePolicy(app)
        val candidates = listOf(gemma3_1b_int4, gemma3_270m)
        return candidates.firstOrNull { profile ->
            models.installed(profile) != null &&
                governor.mayRun(policy, profile.estimatedModelMb, profile.estimatedRuntimeMb, foreground = true)
        } ?: candidates.firstOrNull { models.installed(it) != null } ?: gemma3_270m
    }
""",
      """    /**
     * Portable MiniCPM5 bundle: generic ARM64 CPU execution works across Snapdragon
     * and Dimensity without vendor NPU libraries. Runtime RAM estimate is deliberately
     * conservative and is independently checked by BenAiResourceGovernor.
     */
    val minicpm5_1b = ModelProfile(
        id = "minicpm5_1b_w4",
        name = "MiniCPM5 1B • INT4",
        role = "Portable reasoning and medical-study language model",
        format = ".litertlm",
        estimatedModelMb = 840,
        estimatedRuntimeMb = 2300,
        recommendedMaxSequenceLength = 1024,
        thinkingEnabled = true,
        thinkingTokenBudget = 128
    )

    /** Select the strongest installed model that passes the complete RAM/thermal gate. */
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
""", "MiniCPM5 registry and safe model admission")

patch(base + "BenNeuralModelRegistry.kt",
      "fun all(): List<ModelProfile> = listOf(embeddingGemma300m, gemma3_270m, gemma3_1b_int4)",
      "fun all(): List<ModelProfile> = listOf(embeddingGemma300m, gemma3_270m, gemma3_1b_int4, minicpm5_1b)",
      "model registry enumeration")

# Use CPU-only as the portable baseline. GPU initialization can succeed before a missing
# OpenCL library is first exercised; vendor acceleration must not be a dependency.
for rel in ("BenLiteRtLmGenerator.kt", "BenLiteRtLmDirectSession.kt"):
    patch(base + rel, 'for (backendName in listOf("GPU", "CPU"))',
          'for (backendName in listOf("CPU"))', rel + " portable CPU baseline")
    patch(base + rel, 'val backend = if (backendName == "GPU") Backend.GPU() else Backend.CPU()',
          'val backend = Backend.CPU()', rel + " CPU backend selection")

patch(base + "BenLiteRtLmGenerator.kt",
      "import com.google.ai.edge.litertlm.SamplerConfig\n",
      "import com.google.ai.edge.litertlm.SamplerConfig\nimport com.google.ai.edge.litertlm.ThinkingConfig\n",
      "ThinkingConfig import")
patch(base + "BenLiteRtLmGenerator.kt",
      "maxOutputToken = interactiveMaxTokens.coerceIn(32, 192)",
      """maxOutputToken = interactiveMaxTokens.coerceIn(32, 256),
                    thinkingConfig = ThinkingConfig(
                        enableThinking = selectedProfile.thinkingEnabled,
                        thinkingTokenBudget = selectedProfile.thinkingTokenBudget
                    )""", "bounded model-specific reasoning config")
patch(base + "BenLiteRtLmGenerator.kt",
      '"You are the compact Gemma SLM inside Ben, an offline medical-study assistant. " +',
      '"You are Ben, an offline medical-study assistant. " +', "generic model identity")
patch(base + "BenLiteRtLmGenerator.kt",
      '"Gemma 3 270M: ${error.javaClass.simpleName}"',
      '"Ben SLM (${selectedProfile.name}): ${error.javaClass.simpleName}"', "model-specific telemetry")
patch(base + "BenLiteRtLmGenerator.kt",
      '"Gemma generation blocked by policy/resource governor"',
      '"Ben SLM generation blocked by policy/resource governor"', "generic policy telemetry")

patch(base + "BenLiteRtLmDirectSession.kt",
      "import com.google.ai.edge.litertlm.SamplerConfig\n",
      "import com.google.ai.edge.litertlm.SamplerConfig\nimport com.google.ai.edge.litertlm.ThinkingConfig\n",
      "direct ThinkingConfig import")
patch(base + "BenLiteRtLmDirectSession.kt",
      "maxOutputToken = maxOutputTokens.coerceIn(32, 192)",
      """maxOutputToken = maxOutputTokens.coerceIn(32, 256),
                thinkingConfig = ThinkingConfig(
                    enableThinking = profile.thinkingEnabled,
                    thinkingTokenBudget = profile.thinkingTokenBudget
                )""", "direct bounded reasoning config")
patch(base + "BenLiteRtLmDirectSession.kt",
      'Content.Text("You are Gemma, Ben\'s offline medical-study SLM. Answer from supplied context, do not invent facts or citations, and explain uncertainty.")',
      'Content.Text("You are Ben, an offline medical-study assistant. Answer from supplied context, do not invent facts or citations, and explain uncertainty.")',
      "direct generic system identity")

patch(base + "BenInferenceProcessClient.kt", "maxTokens.coerceIn(32, 192)",
      "maxTokens.coerceIn(32, 256)", "IPC generation token bound")
patch(base + "BenGroundedNeuralPipeline.kt", "inference.generateStream(prompt, 160)",
      "inference.generateStream(prompt, 256)", "grounded generation budget")
patch(base + "BenModelLabActivity.kt", "generateSuspend(q, 160)",
      "generateSuspend(q, 256)", "direct Model Lab reasoning budget")

# Model Lab supports explicit user import of the official .litertlm bundle.
patch(base + "BenModelLabActivity.kt", "    private val gemma1bCode = 8504\n",
      "    private val gemma1bCode = 8504\n    private val minicpm5Code = 8505\n",
      "MiniCPM5 picker code")
patch(base + "BenModelLabActivity.kt",
      '        gem.addView(title("Gemma 3 270M • Direct Chat"))',
      """        gem.addView(title("Ben portable SLM • Direct Chat"))
        gem.addView(label("Preferred global model: MiniCPM5-1B INT4. Download the official .litertlm bundle from litert-community/MiniCPM5-1B, then import it here. CPU backend is used for Snapdragon and Dimensity portability; no vendor NPU is required."), lpWrap(4, 6))
        gem.addView(button(if (installed(BenNeuralModelRegistry.minicpm5_1b)) "REPLACE MINICPM5-1B" else "IMPORT MINICPM5-1B • ~840 MB") { pick(minicpm5Code) }, lp(0, 8))""",
      "MiniCPM5 Model Lab import entry")
patch(base + "BenModelLabActivity.kt",
      "embeddingCode, generativeCode, gemma1bCode -> {",
      "embeddingCode, generativeCode, gemma1bCode, minicpm5Code -> {",
      "MiniCPM5 document picker")
patch(base + "BenModelLabActivity.kt",
      "                    gemma1bCode -> BenNeuralModelRegistry.gemma3_1b_int4\n                    else -> BenNeuralModelRegistry.gemma3_270m",
      "                    gemma1bCode -> BenNeuralModelRegistry.gemma3_1b_int4\n                    minicpm5Code -> BenNeuralModelRegistry.minicpm5_1b\n                    else -> BenNeuralModelRegistry.gemma3_270m",
      "MiniCPM5 profile import routing")
patch(base + "BenModelLabActivity.kt",
      "        val g = m.installed(BenNeuralModelRegistry.gemma3_270m)\n",
      "        val g = m.installed(BenNeuralModelRegistry.gemma3_270m)\n        val mini = m.installed(BenNeuralModelRegistry.minicpm5_1b)\n",
      "MiniCPM5 status lookup")
patch(base + "BenModelLabActivity.kt",
      '            append("Gemma 3 270M: ${if (g != null) "INSTALLED (${g.bytes / (1024 * 1024)} MB)" else "NOT INSTALLED"}\\n")',
      '            append("MiniCPM5-1B: ${if (mini != null) "INSTALLED (${mini.bytes / (1024 * 1024)} MB)" else "NOT INSTALLED"}\\n")\n            append("Gemma 3 270M fallback: ${if (g != null) "INSTALLED (${g.bytes / (1024 * 1024)} MB)" else "NOT INSTALLED"}\\n")',
      "MiniCPM5 status display")

# MiniCPM5 bundles require LiteRT-LM >=0.18.0; this release has Kotlin 2.4 metadata.
patch("build.gradle.kts",
      'id("org.jetbrains.kotlin.plugin.compose") version "2.2.10" apply false',
      'id("org.jetbrains.kotlin.plugin.compose") version "2.4.10" apply false',
      "Kotlin/Compose compiler metadata compatibility")
patch("app/build.gradle.kts",
      "com.google.ai.edge.litertlm:litertlm-android:0.16.1",
      "com.google.ai.edge.litertlm:litertlm-android:0.18.0",
      "MiniCPM5 LiteRT-LM runtime compatibility")
patch("app/build.gradle.kts", "versionCode = 813", "versionCode = 814", "versionCode")
patch("app/build.gradle.kts", 'versionName = "8.3.727"', 'versionName = "8.3.728"', "versionName")

test = r'''package com.localqbank.library

import java.io.File
import org.junit.Assert.assertTrue
import org.junit.Test

class BenPortableMiniCpmRuntimeRegressionTest {
    private fun source(path: String): String {
        val root = File(System.getProperty("user.dir"))
        val candidates = listOf(File(root, "src/main/$path"), File(root, "app/src/main/$path"))
        return candidates.firstOrNull { it.isFile }?.readText() ?: error("Missing $path")
    }

    @Test fun cognitiveEvidenceUsesTheActualEvidenceTextProperty() {
        val memory = source("java/com/localqbank/library/BenWorkingMemory.kt")
        val pipeline = source("java/com/localqbank/library/BenGroundedNeuralPipeline.kt")
        assertTrue(memory.contains("data class Evidence(val sourceId: Long, val text: String)"))
        assertTrue(pipeline.contains("it.text.startsWith(\\"Second-hop\\")"))
        assertTrue(!pipeline.contains("it.note.startsWith(\\"Second-hop\\")"))
    }

    @Test fun miniCpmUsesPortableCpuAndExplicitBoundedThinking() {
        val registry = source("java/com/localqbank/library/BenNeuralModelRegistry.kt")
        val generator = source("java/com/localqbank/library/BenLiteRtLmGenerator.kt")
        val direct = source("java/com/localqbank/library/BenLiteRtLmDirectSession.kt")
        assertTrue(registry.contains("id = \\"minicpm5_1b_w4\\""))
        assertTrue(registry.contains("estimatedRuntimeMb = 2300"))
        assertTrue(registry.contains("thinkingTokenBudget = 128"))
        assertTrue(generator.contains("for (backendName in listOf(\\"CPU\\"))"))
        assertTrue(generator.contains("ThinkingConfig("))
        assertTrue(direct.contains("for (backendName in listOf(\\"CPU\\"))"))
    }

    @Test fun modelLabImportsMiniCpm() {
        val lab = source("java/com/localqbank/library/BenModelLabActivity.kt")
        assertTrue(lab.contains("minicpm5Code"))
        assertTrue(lab.contains("BenNeuralModelRegistry.minicpm5_1b"))
    }
}
'''
test_path = root / "app/src/test/java/com/localqbank/library/BenPortableMiniCpmRuntimeRegressionTest.kt"
test_path.parent.mkdir(parents=True, exist_ok=True)
test_path.write_text(test)

print("PASS: Phase 14 portable MiniCPM5 overlay applied (v8.3.728 / versionCode 814)")
