#!/usr/bin/env python3
"""Phase 12: use the Snapdragon Adreno GPU for LiteRT-LM with bounded CPU fallback."""
from pathlib import Path
import sys
root=Path(sys.argv[1])
def patch(rel,old,new,label):
    p=root/rel; s=p.read_text(); n=s.count(old)
    if n!=1: raise SystemExit(f"{label}: expected exactly one match, found {n} in {rel}")
    p.write_text(s.replace(old,new,1))
base="app/src/main/java/com/localqbank/library/"
patch(base+"BenLiteRtLmGenerator.kt",
'''                    initialize(installed.file)
''',
'''                    initialize(installed.file, selectedProfile)
''',"generator profile-aware initialization")
patch(base+"BenLiteRtLmGenerator.kt",
'''    private fun initialize(modelFile: File) {
        closeLocked()
        val newEngine = Engine(
            EngineConfig(
                modelPath = modelFile.absolutePath,
                backend = Backend.CPU(),
                maxNumTokens = 672,
                cacheDir = File(app.cacheDir, "ben_litertlm").apply { mkdirs() }.absolutePath,
            )
        )
        try {
            newEngine.initialize()
            val newConversation = newEngine.createConversation(
                ConversationConfig(
                    samplerConfig = SamplerConfig(topK = 20, topP = 0.9, temperature = 0.2),
                    systemInstruction = Contents.of(
                        Content.Text(
                            "You are Gemma, the neural generation accelerator inside Ben, an offline medical-study assistant. " +
                                "Use only the supplied local context. Understand Indian postgraduate medical-exam shorthand such as INI-CET, NEET-PG, PYQ, IBQ, image-bank, next-best-step and high-yield. " +
                                "Do not invent medical facts, doses, guidelines, citations, patient-specific treatment, or visual findings that were not supplied. " +
                                "Be concise and let Ben's deterministic verifier remain the final authority."
                        )
                    )
                )
            )
            engine = newEngine
            conversation = newConversation
            activeModelPath = modelFile.absolutePath
            lastUsedAtMs = System.currentTimeMillis()
        } catch (error: Exception) {
            runCatching { newEngine.close() }
            throw error
        }
    }
''',
'''    private fun initialize(modelFile: File, selectedProfile: BenNeuralModelRegistry.ModelProfile) {
        closeLocked()
        var lastFailure: Exception? = null
        // Adreno GPU is attempted first on supported Android devices. CPU remains the
        // deterministic fallback if GPU delegate initialization or model execution setup fails.
        for (backendName in listOf("GPU", "CPU")) {
            val backend = if (backendName == "GPU") Backend.GPU() else Backend.CPU()
            val candidate = Engine(
                EngineConfig(
                    modelPath = modelFile.absolutePath,
                    backend = backend,
                    maxNumTokens = selectedProfile.recommendedMaxSequenceLength.coerceIn(512, 1280),
                    cacheDir = File(app.cacheDir, "ben_litertlm_" + backendName.lowercase()).apply { mkdirs() }.absolutePath,
                )
            )
            try {
                candidate.initialize()
                val newConversation = candidate.createConversation(
                    ConversationConfig(
                        samplerConfig = SamplerConfig(topK = 20, topP = 0.9, temperature = 0.2),
                        systemInstruction = Contents.of(
                            Content.Text(
                                "You are the compact Gemma SLM inside Ben, an offline medical-study assistant. " +
                                    "Use only supplied local QBank and study context. Understand Indian postgraduate medical-exam shorthand such as INI-CET, NEET-PG, PYQ, IBQ, image-bank, next-best-step and high-yield. " +
                                    "Do not invent medical facts, doses, guidelines, citations, patient-specific treatment, or visual findings that were not supplied. " +
                                    "Be concise and let Ben's deterministic verifier remain the final authority."
                            )
                        )
                    )
                )
                engine = candidate
                conversation = newConversation
                activeModelPath = modelFile.absolutePath
                lastUsedAtMs = System.currentTimeMillis()
                BenNeuralTelemetry.stage(BenNeuralTelemetry.Stage.GENERATION, "LiteRT-LM backend selected: " + backendName, selectedProfile.name, backendName)
                return
            } catch (error: Exception) {
                lastFailure = error
                runCatching { candidate.close() }
                BenNeuralTelemetry.error("LiteRT-LM " + backendName + " initialization failed: " + error.javaClass.simpleName)
            }
        }
        throw lastFailure ?: IllegalStateException("No LiteRT-LM backend could be initialized")
    }
''',"GPU-first generator with CPU fallback")
patch(base+"BenLiteRtLmDirectSession.kt",
'''            if (engine == null || conversation == null) initialize(installed.file)
''',
'''            if (engine == null || conversation == null) initialize(installed.file, profile)
''',"direct session profile-aware initialization")
patch(base+"BenLiteRtLmDirectSession.kt",
'''    private fun initialize(modelFile: File) {
        close()
        val newEngine = Engine(
            EngineConfig(
                modelPath = modelFile.absolutePath,
                backend = Backend.CPU(),
                maxNumTokens = 672,
                cacheDir = File(app.cacheDir, "ben_litertlm_direct").apply { mkdirs() }.absolutePath,
            )
        )
        newEngine.initialize()
        val newConversation = newEngine.createConversation(
            ConversationConfig(
                samplerConfig = SamplerConfig(topK = 20, topP = 0.9, temperature = 0.2),
                systemInstruction = Contents.of(
                    Content.Text("You are Gemma running inside Ben's local Model Lab. Answer the user's study question clearly. Do not claim internet access or invent citations. Keep answers concise unless the user asks for detail.")
                )
            )
        )
        engine = newEngine
        conversation = newConversation
    }
''',
'''    private fun initialize(modelFile: File, selectedProfile: BenNeuralModelRegistry.ModelProfile) {
        close()
        var lastFailure: Exception? = null
        for (backendName in listOf("GPU", "CPU")) {
            val backend = if (backendName == "GPU") Backend.GPU() else Backend.CPU()
            val candidate = Engine(
                EngineConfig(
                    modelPath = modelFile.absolutePath,
                    backend = backend,
                    maxNumTokens = selectedProfile.recommendedMaxSequenceLength.coerceIn(512, 1280),
                    cacheDir = File(app.cacheDir, "ben_litertlm_direct_" + backendName.lowercase()).apply { mkdirs() }.absolutePath,
                )
            )
            try {
                candidate.initialize()
                val newConversation = candidate.createConversation(
                    ConversationConfig(
                        samplerConfig = SamplerConfig(topK = 20, topP = 0.9, temperature = 0.2),
                        systemInstruction = Contents.of(
                            Content.Text("You are Gemma, Ben's offline medical-study SLM. Answer from supplied context, do not invent facts or citations, and explain uncertainty.")
                        )
                    )
                )
                engine = candidate
                conversation = newConversation
                BenNeuralTelemetry.stage(BenNeuralTelemetry.Stage.GENERATION, "Model Lab backend selected: " + backendName, selectedProfile.name, backendName)
                return
            } catch (error: Exception) {
                lastFailure = error
                runCatching { candidate.close() }
            }
        }
        throw lastFailure ?: IllegalStateException("No LiteRT-LM backend could be initialized")
    }
''',"GPU-first Model Lab with CPU fallback")

test='''package com.localqbank.library
import java.io.File
import org.junit.Assert.assertTrue
import org.junit.Test
class BenLiteRtBackendFallbackRegressionTest {
    private fun source(path:String):String {
        val root=File(System.getProperty("user.dir"))
        val candidates=listOf(File(root,"src/main/$path"),File(root,"app/src/main/$path"))
        return candidates.firstOrNull{it.isFile}?.readText()?:error("Missing $path")
    }
    @Test fun productionGeneratorAttemptsGpuBeforeCpuAndClosesFailedEngine() {
        val generator=source("java/com/localqbank/library/BenLiteRtLmGenerator.kt")
        assertTrue(generator.contains("listOf(\\\"GPU\\\", \\\"CPU\\\")"))
        assertTrue(generator.contains("Backend.GPU()"))
        assertTrue(generator.contains("Backend.CPU()"))
        assertTrue(generator.contains("runCatching { candidate.close() }"))
        assertTrue(generator.contains("selectedProfile.recommendedMaxSequenceLength"))
    }
    @Test fun directModelLabUsesSameBackendFallback() {
        val direct=source("java/com/localqbank/library/BenLiteRtLmDirectSession.kt")
        assertTrue(direct.contains("listOf(\\\"GPU\\\", \\\"CPU\\\")"))
        assertTrue(direct.contains("Backend.GPU()"))
        assertTrue(direct.contains("Backend.CPU()"))
    }
}
'''
tp=root/"app/src/test/java/com/localqbank/library/BenLiteRtBackendFallbackRegressionTest.kt"
tp.parent.mkdir(parents=True,exist_ok=True); tp.write_text(test)
for gradle in root.glob("app/build.gradle*"):
    s=gradle.read_text()
    if 'versionCode = 811' in s and 'versionName = "8.3.725"' in s:
        gradle.write_text(s.replace("versionCode = 811","versionCode = 812",1).replace('versionName = "8.3.725"','versionName = "8.3.726"',1))
        break
else: raise SystemExit("Expected v8.3.725/versionCode 811 declaration was not found")
print("PASS: Phase 12 GPU-first LiteRT-LM backend overlay applied (v8.3.726 / 812)")
