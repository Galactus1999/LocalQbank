#!/usr/bin/env python3
"""Phase 13: separate on-disk model size from peak runtime RAM in SLM admission."""
from pathlib import Path
import sys
root=Path(sys.argv[1])
def patch(rel,old,new,label):
    p=root/rel; s=p.read_text(); n=s.count(old)
    if n!=1: raise SystemExit(f"{label}: expected exactly one match, found {n} in {rel}")
    p.write_text(s.replace(old,new,1))
base="app/src/main/java/com/localqbank/library/"
patch(base+"BenAiResourceGovernor.kt",
'''    fun mayRun(policy: BenAiRuntimePolicy, modelMb: Int, foreground: Boolean = true): Boolean {
        val s = snapshot(foreground)
        return BenAiResourceGate.mayRun(policy.enabled, policy.conservativeMode, modelMb, s.availableMemoryMb, s.thermalStatus, s.powerSave, s.foreground)
    }
''',
'''    fun mayRun(policy: BenAiRuntimePolicy, modelMb: Int, foreground: Boolean = true): Boolean {
        val s = snapshot(foreground)
        return BenAiResourceGate.mayRun(policy.enabled, policy.conservativeMode, modelMb, s.availableMemoryMb, s.thermalStatus, s.powerSave, s.foreground)
    }

    /** Full admission: conservative policy uses disk/model size; RAM admission uses peak runtime RSS. */
    fun mayRun(
        policy: BenAiRuntimePolicy,
        modelMb: Int,
        runtimeMb: Int,
        foreground: Boolean = true
    ): Boolean = policy.blockReason(modelMb, runtimeMb, snapshot(foreground)) == null
''',"resource governor runtime-aware overload")
patch(base+"BenNeuralModelRegistry.kt",
'''        estimatedModelMb = 584, estimatedRuntimeMb = 1150, recommendedMaxSequenceLength = 1280
''',
'''        estimatedModelMb = 584, estimatedRuntimeMb = 1500, recommendedMaxSequenceLength = 1280
''',"1B peak runtime estimate")
patch(base+"BenNeuralModelRegistry.kt",
'''                governor.mayRun(policy, profile.estimatedRuntimeMb, foreground = true)
''',
'''                governor.mayRun(policy, profile.estimatedModelMb, profile.estimatedRuntimeMb, foreground = true)
''',"registry full memory admission")
patch(base+"BenLiteRtLmGenerator.kt",
'''        if (!governor.mayRun(policy, selectedProfile.estimatedRuntimeMb, foreground = true)) {
''',
'''        if (!governor.mayRun(policy, selectedProfile.estimatedModelMb, selectedProfile.estimatedRuntimeMb, foreground = true)) {
''',"generator full memory admission")
patch(base+"BenInferenceProcessService.kt",
'''        if (installed == null || !governor.mayRun(policy, profile.estimatedRuntimeMb, foreground = true)) {
''',
'''        if (installed == null || !governor.mayRun(policy, profile.estimatedModelMb, profile.estimatedRuntimeMb, foreground = true)) {
''',"service full memory admission")
patch(base+"BenLiteRtLmDirectSession.kt",
'''        if (!governor.mayRun(policy, profile.estimatedRuntimeMb, foreground = true))
''',
'''        if (!governor.mayRun(policy, profile.estimatedModelMb, profile.estimatedRuntimeMb, foreground = true))
''',"direct session full memory admission")
test='''package com.localqbank.library
import java.io.File
import org.junit.Assert.assertTrue
import org.junit.Test
class BenSlmPeakMemoryAdmissionRegressionTest {
    private fun source(path:String):String {
        val root=File(System.getProperty("user.dir"))
        val candidates=listOf(File(root,"src/main/$path"),File(root,"app/src/main/$path"))
        return candidates.firstOrNull{it.isFile}?.readText()?:error("Missing $path")
    }
    @Test fun runtimeRamIsCheckedSeparatelyFromQuantizedModelSize() {
        val governor=source("java/com/localqbank/library/BenAiResourceGovernor.kt")
        val policy=source("java/com/localqbank/library/BenAiRuntimePolicy.kt")
        val registry=source("java/com/localqbank/library/BenNeuralModelRegistry.kt")
        assertTrue(governor.contains("runtimeMb: Int"))
        assertTrue(governor.contains("policy.blockReason(modelMb, runtimeMb"))
        assertTrue(policy.contains("snapshot.availableMemoryMb < runtimeMb + BenAiResourceGate.MIN_FREE_HEADROOM_MB"))
        assertTrue(registry.contains("estimatedRuntimeMb = 1500"))
    }
    @Test fun allGeneratorEntryPointsUseFullPeakMemoryAdmission() {
        val generator=source("java/com/localqbank/library/BenLiteRtLmGenerator.kt")
        val service=source("java/com/localqbank/library/BenInferenceProcessService.kt")
        val direct=source("java/com/localqbank/library/BenLiteRtLmDirectSession.kt")
        assertTrue(generator.contains("selectedProfile.estimatedModelMb, selectedProfile.estimatedRuntimeMb"))
        assertTrue(service.contains("profile.estimatedModelMb, profile.estimatedRuntimeMb"))
        assertTrue(direct.contains("profile.estimatedModelMb, profile.estimatedRuntimeMb"))
    }
}
'''
tp=root/"app/src/test/java/com/localqbank/library/BenSlmPeakMemoryAdmissionRegressionTest.kt"
tp.parent.mkdir(parents=True,exist_ok=True); tp.write_text(test)
for gradle in root.glob("app/build.gradle*"):
    s=gradle.read_text()
    if 'versionCode = 812' in s and 'versionName = "8.3.726"' in s:
        gradle.write_text(s.replace("versionCode = 812","versionCode = 813",1).replace('versionName = "8.3.726"','versionName = "8.3.727"',1))
        break
else: raise SystemExit("Expected v8.3.726/versionCode 812 declaration was not found")
print("PASS: Phase 13 peak-RAM admission overlay applied (v8.3.727 / 813)")
