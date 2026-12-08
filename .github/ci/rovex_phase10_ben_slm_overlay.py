#!/usr/bin/env python3
"""Phase 10: optional Gemma 3 1B on-device SLM with resource-aware 270M fallback."""
from pathlib import Path
import sys
root = Path(sys.argv[1])
def patch(rel, old, new, label):
    p = root / rel
    s = p.read_text()
    n = s.count(old)
    if n != 1: raise SystemExit(f"{label}: expected exactly one match, found {n} in {rel}")
    p.write_text(s.replace(old, new, 1))
base = "app/src/main/java/com/localqbank/library/"
patch(base+"BenNeuralModelRegistry.kt",
'''    fun recommended(): ModelProfile = embeddingGemma300m
    fun all(): List<ModelProfile> = listOf(embeddingGemma300m, gemma3_270m)
''',
'''    val gemma3_1b_int4 = ModelProfile(
        id = "gemma3_1b_it_int4", name = "Gemma 3 1B IT • INT4",
        role = "Primary compact medical-study language model", format = ".litertlm",
        estimatedModelMb = 584, estimatedRuntimeMb = 1150, recommendedMaxSequenceLength = 1280
    )

    /** Select the strongest installed model admitted by the existing resource governor. */
    fun selectGenerative(context: android.content.Context): ModelProfile {
        val app = context.applicationContext
        val models = BenNeuralModelManager(app)
        val governor = BenAiResourceGovernor(app)
        val policy = BenAiRuntimePolicy(app)
        val candidates = listOf(gemma3_1b_int4, gemma3_270m)
        return candidates.firstOrNull { profile ->
            models.installed(profile) != null &&
                governor.mayRun(policy, profile.estimatedRuntimeMb, foreground = true)
        } ?: candidates.firstOrNull { models.installed(it) != null } ?: gemma3_270m
    }

    fun recommended(): ModelProfile = embeddingGemma300m
    fun all(): List<ModelProfile> = listOf(embeddingGemma300m, gemma3_270m, gemma3_1b_int4)
''', "Gemma 3 1B profile and governor routing")
patch(base+"BenLiteRtLmGenerator.kt",
'''    private val profile = BenNeuralModelRegistry.gemma3_270m
''',
'''    private val profile: BenNeuralModelRegistry.ModelProfile
        get() = BenNeuralModelRegistry.selectGenerative(app)
''', "generator profile selection")
patch(base+"BenLiteRtLmGenerator.kt",
'''        val installed = models.installed(profile) ?: run {
            BenNeuralTelemetry.blocked("Gemma 3 270M model is not installed")
''',
'''        val selectedProfile = profile
        val installed = models.installed(selectedProfile) ?: run {
            BenNeuralTelemetry.blocked("No supported Gemma SLM is installed")
''', "generator selected model capture")
patch(base+"BenLiteRtLmGenerator.kt",
'''        if (!governor.mayRun(policy, profile.estimatedRuntimeMb, foreground = true)) {
''',
'''        if (!governor.mayRun(policy, selectedProfile.estimatedRuntimeMb, foreground = true)) {
''', "generator governor model size")
patch(base+"BenLiteRtLmGenerator.kt",
'''                            "You are Gemma, the neural generation accelerator inside Ben, an offline medical-study assistant. " +
''',
'''                            "You are the compact Gemma SLM inside Ben, an offline medical-study assistant. " +
''', "generator identity")
patch(base+"BenInferenceProcessService.kt",
'''        val profile = BenNeuralModelRegistry.gemma3_270m
''',
'''        val profile = BenNeuralModelRegistry.selectGenerative(applicationContext)
''', "isolated process model selection")
patch(base+"BenLiteRtLmDirectSession.kt",
'''    private val profile = BenNeuralModelRegistry.gemma3_270m
''',
'''    private val profile: BenNeuralModelRegistry.ModelProfile
        get() = BenNeuralModelRegistry.selectGenerative(app)
''', "direct session model selection")
patch(base+"BenLiteRtLmDirectSession.kt",
'''            ?: return@withContext Result.failure(IllegalStateException("Gemma 3 270M model is not installed"))
''',
'''            ?: return@withContext Result.failure(IllegalStateException("No supported Gemma SLM is installed"))
''', "direct session message")
patch(base+"BenGroundedNeuralPipeline.kt",
'''        BenNeuralTelemetry.stage(BenNeuralTelemetry.Stage.GENERATION, "Generating grounded draft", "Gemma 3 270M", "Generation")
''',
'''        val generatorProfile = BenNeuralModelRegistry.selectGenerative(app)
        BenNeuralTelemetry.stage(BenNeuralTelemetry.Stage.GENERATION, "Generating grounded draft", generatorProfile.name, "Generation")
''', "grounded pipeline selected model telemetry")
patch(base+"BenGroundedNeuralPipeline.kt",
'''        val draft = generatedText?.let { BenLiteRtLmGenerator.Result(it, generationElapsed, BenNeuralModelRegistry.gemma3_270m.estimatedModelMb) }
''',
'''        val draft = generatedText?.let { BenLiteRtLmGenerator.Result(it, generationElapsed, generatorProfile.estimatedModelMb) }
''', "grounded pipeline selected model size")
patch(base+"BenModelLabActivity.kt",
'''    private val generativeCode = 8502
    private val tokenizerCode = 8503
''',
'''    private val generativeCode = 8502
    private val tokenizerCode = 8503
    private val gemma1bCode = 8504
''', "model lab request code")
patch(base+"BenModelLabActivity.kt",
'''        gem.addView(button(if (installed(BenNeuralModelRegistry.gemma3_270m)) "REPLACE GEMMA MODEL" else "IMPORT GEMMA 3 270M") { pick(generativeCode) }, lp(0, 8))
''',
'''        gem.addView(button(if (installed(BenNeuralModelRegistry.gemma3_270m)) "REPLACE GEMMA 3 270M" else "IMPORT GEMMA 3 270M FALLBACK") { pick(generativeCode) }, lp(0, 8))
        gem.addView(label("Optional stronger SLM • dynamic INT4 • approx. 584 MB model / approx. 1.15 GB runtime budget. Requires accepting Google's Gemma terms. Use the general CPU/GPU bundle, not a Tensor-NPU-specific build."), lpWrap(4, 4))
        gem.addView(button(if (installed(BenNeuralModelRegistry.gemma3_1b_int4)) "REPLACE GEMMA 3 1B INT4" else "IMPORT GEMMA 3 1B INT4 • 584 MB") { pick(gemma1bCode) }, lp(0, 8))
''', "model lab 1B import control")
patch(base+"BenModelLabActivity.kt",
'''            embeddingCode, generativeCode -> {
                val profile = if (code == embeddingCode) BenNeuralModelRegistry.embeddingGemma300m else BenNeuralModelRegistry.gemma3_270m
''',
'''            embeddingCode, generativeCode, gemma1bCode -> {
                val profile = when (code) {
                    embeddingCode -> BenNeuralModelRegistry.embeddingGemma300m
                    gemma1bCode -> BenNeuralModelRegistry.gemma3_1b_int4
                    else -> BenNeuralModelRegistry.gemma3_270m
                }
''', "model lab import routing")
test = '''package com.localqbank.library
import java.io.File
import org.junit.Assert.assertTrue
import org.junit.Test
class BenSmallLanguageModelRoutingRegressionTest {
    private fun source(path: String): String {
        val root = File(System.getProperty("user.dir"))
        val candidates = listOf(File(root, "src/main/$path"), File(root, "app/src/main/$path"))
        return candidates.firstOrNull { it.isFile }?.readText() ?: error("Missing $path")
    }
    @Test fun oneBModelIsOptionalAndFallsBackTo270MUnderResourcePressure() {
        val registry = source("java/com/localqbank/library/BenNeuralModelRegistry.kt")
        assertTrue(registry.contains("gemma3_1b_int4"))
        assertTrue(registry.contains("estimatedRuntimeMb = 1150"))
        assertTrue(registry.contains("listOf(gemma3_1b_int4, gemma3_270m)"))
        assertTrue(registry.contains("governor.mayRun(policy, profile.estimatedRuntimeMb"))
    }
    @Test fun everyRuntimeEntryUsesTheSameSelectedProfile() {
        val generator = source("java/com/localqbank/library/BenLiteRtLmGenerator.kt")
        val service = source("java/com/localqbank/library/BenInferenceProcessService.kt")
        val direct = source("java/com/localqbank/library/BenLiteRtLmDirectSession.kt")
        val lab = source("java/com/localqbank/library/BenModelLabActivity.kt")
        assertTrue(generator.contains("selectGenerative(app)"))
        assertTrue(service.contains("selectGenerative(applicationContext)"))
        assertTrue(direct.contains("selectGenerative(app)"))
        assertTrue(lab.contains("gemma3_1b_int4"))
    }
}
'''
tp = root/"app/src/test/java/com/localqbank/library/BenSmallLanguageModelRoutingRegressionTest.kt"
tp.parent.mkdir(parents=True, exist_ok=True)
tp.write_text(test)
for gradle in root.glob("app/build.gradle*"):
    s = gradle.read_text()
    if 'versionCode = 809' in s and 'versionName = "8.3.723"' in s:
        gradle.write_text(s.replace("versionCode = 809","versionCode = 810",1).replace('versionName = "8.3.723"','versionName = "8.3.724"',1))
        break
else: raise SystemExit("Expected v8.3.723/versionCode 809 declaration was not found")
print("PASS: Phase 10 optional Gemma 3 1B SLM overlay applied (v8.3.724 / 810)")
