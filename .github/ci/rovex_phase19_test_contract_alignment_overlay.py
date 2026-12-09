#!/usr/bin/env python3
"""Phase 19: align source-contract regression tests with the audited single-owner CPU runtime."""
from pathlib import Path
import sys

root = Path(sys.argv[1])
tests = root / "app/src/test/java/com/localqbank/library"
tests.mkdir(parents=True, exist_ok=True)

def write(name: str, body: str) -> None:
    (tests / name).write_text(body)

write("BenLiteRtBackendFallbackRegressionTest.kt", r"""package com.localqbank.library

import java.io.File
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class BenLiteRtBackendFallbackRegressionTest {
    private fun source(path: String): String {
        val root = File(System.getProperty("user.dir"))
        val candidates = listOf(File(root, "src/main/$path"), File(root, "app/src/main/$path"))
        return candidates.firstOrNull { it.isFile }?.readText() ?: error("Missing $path")
    }

    @Test fun productionGeneratorUsesPortableCpuAndOwnsNativeLifecycle() {
        val generator = source("java/com/localqbank/library/BenLiteRtLmGenerator.kt")
        assertTrue(generator.contains("backend = Backend.CPU()"))
        assertFalse(generator.contains("Backend.GPU()"))
        assertTrue(generator.contains("Executors.newSingleThreadExecutor"))
        assertTrue(generator.contains("candidate.initialize()"))
        assertTrue(generator.contains("if (initialized) runCatching { candidate.close() }"))
        assertTrue(generator.contains("closeQuietly(oldConversation)"))
        assertTrue(generator.contains("closeQuietly(oldEngine)"))
    }

    @Test fun removedDirectSessionDoesNotCreateASecondNativeEngineOwner() {
        val root = File(System.getProperty("user.dir"))
        val directCandidates = listOf(
            File(root, "src/main/java/com/localqbank/library/BenLiteRtLmDirectSession.kt"),
            File(root, "app/src/main/java/com/localqbank/library/BenLiteRtLmDirectSession.kt")
        )
        assertFalse("Obsolete second Engine owner must remain absent", directCandidates.any { it.exists() })
        val generator = source("java/com/localqbank/library/BenLiteRtLmGenerator.kt")
        assertTrue(generator.contains("class BenLiteRtLmGenerator"))
        assertTrue(generator.contains("private var engine: Engine?"))
    }
}
""")

write("BenPortableMiniCpmRuntimeRegressionTest.kt", r"""package com.localqbank.library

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

    @Test fun miniCpmUsesPortableCpuAndBundleCompatibleContext() {
        val registry = source("java/com/localqbank/library/BenNeuralModelRegistry.kt")
        val generator = source("java/com/localqbank/library/BenLiteRtLmGenerator.kt")
        assertTrue(registry.contains("minicpm5_1b_w4"))
        assertTrue(registry.contains("estimatedRuntimeMb = 2300"))
        assertTrue(registry.contains("thinkingEnabled = false"))
        assertTrue(registry.contains("thinkingTokenBudget = 0"))
        assertTrue(registry.contains("recommendedMaxSequenceLength = 1024"))
        assertTrue(registry.contains("expectedSizeBytes = 792_619_648L"))
        assertTrue(registry.contains("ee1b70697ef583c46d26df5772055946d4ca2a9a80b059149bb51f4ab9646863"))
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
        assertTrue(lab.contains("IMPORT MINICPM5-1B"))
    }
}
""")

write("BenSlmPeakMemoryAdmissionRegressionTest.kt", r"""package com.localqbank.library

import java.io.File
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class BenSlmPeakMemoryAdmissionRegressionTest {
    private fun source(path: String): String {
        val root = File(System.getProperty("user.dir"))
        val candidates = listOf(File(root, "src/main/$path"), File(root, "app/src/main/$path"))
        return candidates.firstOrNull { it.isFile }?.readText() ?: error("Missing $path")
    }

    @Test fun runtimeRamIsCheckedSeparatelyFromQuantizedModelSize() {
        val governor = source("java/com/localqbank/library/BenAiResourceGovernor.kt")
        val policy = source("java/com/localqbank/library/BenAiRuntimePolicy.kt")
        val registry = source("java/com/localqbank/library/BenNeuralModelRegistry.kt")
        assertTrue(governor.contains("runtimeMb: Int"))
        assertTrue(governor.contains("policy.blockReason(modelMb, runtimeMb"))
        assertTrue(policy.contains("snapshot.availableMemoryMb < runtimeMb + BenAiResourceGate.MIN_FREE_HEADROOM_MB"))
        assertTrue(registry.contains("estimatedRuntimeMb = 2300"))
        assertTrue(registry.contains("estimatedRuntimeMb = 1500"))
    }

    @Test fun everyProductionEntryUsesFullPeakMemoryAdmissionAndOneRuntimeOwner() {
        val generator = source("java/com/localqbank/library/BenLiteRtLmGenerator.kt")
        val service = source("java/com/localqbank/library/BenInferenceProcessService.kt")
        assertTrue(generator.contains("governor.mayRun(policy, selected.estimatedModelMb, selected.estimatedRuntimeMb"))
        assertTrue(service.contains("governor.mayRun(policy, profile.estimatedModelMb, profile.estimatedRuntimeMb"))
        assertTrue(service.contains("private var generator: BenLiteRtLmGenerator?"))
        val root = File(System.getProperty("user.dir"))
        assertFalse(File(root, "app/src/main/java/com/localqbank/library/BenLiteRtLmDirectSession.kt").exists())
    }
}
""")

write("BenSmallLanguageModelRoutingRegressionTest.kt", r"""package com.localqbank.library

import java.io.File
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class BenSmallLanguageModelRoutingRegressionTest {
    private fun source(path: String): String {
        val root = File(System.getProperty("user.dir"))
        val candidates = listOf(File(root, "src/main/$path"), File(root, "app/src/main/$path"))
        return candidates.firstOrNull { it.isFile }?.readText() ?: error("Missing $path")
    }

    @Test fun modelFallbackOrderIsOptionalAndAdmissionAware() {
        val registry = source("java/com/localqbank/library/BenNeuralModelRegistry.kt")
        assertTrue(registry.contains("gemma3_1b_int4"))
        assertTrue(registry.contains("estimatedRuntimeMb = 1500"))
        assertTrue(registry.contains("listOf(minicpm5_1b, gemma3_1b_int4, gemma3_270m)"))
        assertTrue(registry.contains("governor.mayRun(policy, profile.estimatedModelMb, profile.estimatedRuntimeMb"))
        assertTrue(registry.contains("models.installed(profile) != null"))
    }

    @Test fun runtimeEntryPointsShareRegistryAndModelLabUsesIpc() {
        val generator = source("java/com/localqbank/library/BenLiteRtLmGenerator.kt")
        val service = source("java/com/localqbank/library/BenInferenceProcessService.kt")
        val lab = source("java/com/localqbank/library/BenModelLabActivity.kt")
        assertTrue(generator.contains("selectGenerative(app)"))
        assertTrue(service.contains("selectGenerative(applicationContext)"))
        assertTrue(lab.contains("BenInferenceProcessClient(this@BenModelLabActivity)"))
        assertTrue(lab.contains("minicpm5Code"))
        assertTrue(lab.contains("gemma1bCode"))
        val root = File(System.getProperty("user.dir"))
        assertFalse(File(root, "app/src/main/java/com/localqbank/library/BenLiteRtLmDirectSession.kt").exists())
    }
}
""")

print("PASS: Phase 19 synchronized four stale source-contract test classes with Phases 15–17 architecture.")
