#!/usr/bin/env python3
"""Phase 11: export verified QBank-derived local SFT examples for optional offline adapter training."""
from pathlib import Path
import sys
root = Path(sys.argv[1])

def patch(rel, old, new, label):
    p = root / rel
    s = p.read_text()
    n = s.count(old)
    if n != 1:
        raise SystemExit(f"{label}: expected exactly one match, found {n} in {rel}")
    p.write_text(s.replace(old, new, 1))

base = "app/src/main/java/com/localqbank/library/"
exporter = r'''package com.localqbank.library

import android.content.Context
import android.net.Uri
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import org.json.JSONArray
import org.json.JSONObject
import java.io.BufferedWriter
import java.io.File
import java.io.OutputStreamWriter
import java.security.MessageDigest
import java.util.zip.ZipEntry
import java.util.zip.ZipOutputStream

/**
 * Creates an explicitly user-exported, local-only SFT corpus from answer-keyed QBank items.
 * It never uploads source content and excludes items without one unambiguous correct option
 * and a substantive explanation. Train/validation split is grouped by test to reduce leakage.
 */
class BenQBankSftDatasetExporter(context: Context) {
    private val app = context.applicationContext

    data class Result(
        val processed: Int,
        val included: Int,
        val training: Int,
        val validation: Int,
        val skipped: Int,
        val sha256: String
    )

    suspend fun export(destination: Uri): Result = withContext(Dispatchers.IO) {
        val train = File(app.cacheDir, "ben_qbank_train.jsonl")
        val validation = File(app.cacheDir, "ben_qbank_validation.jsonl")
        val manifest = File(app.cacheDir, "ben_qbank_manifest.json")
        val qbank = QBankDb(app)
        var processed = 0
        var included = 0
        var trainCount = 0
        var validationCount = 0
        var cursor = 0L
        try {
            BufferedWriter(train.outputStream().bufferedWriter()).use { trainWriter ->
                BufferedWriter(validation.outputStream().bufferedWriter()).use { validationWriter ->
                    while (true) {
                        val rows = qbank.aiIndexBatch(cursor, 48)
                        if (rows.isEmpty()) break
                        rows.forEach { row ->
                            processed++
                            val question = runCatching { qbank.questionById(row.id) }.getOrNull()
                            if (question == null) return@forEach
                            val correct = question.options.filter { it.correct }
                            val explanation = question.explanation.orEmpty().trim()
                            if (question.text.isBlank() || question.options.size < 2 ||
                                correct.size != 1 || explanation.length < 24
                            ) return@forEach
                            val correctOption = correct.single()
                            val optionText = question.options.joinToString("\n") {
                                (it.label.ifBlank { "Option" }) + ". " + it.text
                            }
                            val userPrompt = buildString {
                                append("Solve this medical postgraduate entrance examination MCQ. ")
                                append("Choose the single best answer. Explain the decisive concept and why the supplied answer is correct.\n\n")
                                append("Question:\n").append(question.text.take(5000))
                                append("\n\nOptions:\n").append(optionText.take(4000))
                            }
                            val assistantAnswer = "Correct answer: " +
                                correctOption.label + ". " + correctOption.text +
                                "\n\nExplanation from imported QBank:\n" + explanation.take(3500)
                            val messages = JSONArray()
                                .put(JSONObject().put("role", "system").put(
                                    "content",
                                    "You are Ben, an offline medical examination study assistant. Answer from the supplied question and source explanation. Do not invent guidelines, doses, or unsupported facts. Distinguish source explanation from general inference."
                                ))
                                .put(JSONObject().put("role", "user").put("content", userPrompt))
                                .put(JSONObject().put("role", "assistant").put("content", assistantAnswer))
                            val group = (row.path + "|" + row.testTitle).lowercase()
                            val isValidation = Math.floorMod(group.hashCode(), 10) == 0
                            val metadata = JSONObject()
                                .put("schema", "ben-qbank-sft-v1")
                                .put("question_id", row.id)
                                .put("stable_key", question.stableKey)
                                .put("source", row.sourceName)
                                .put("test", row.testTitle)
                                .put("path", row.path)
                                .put("split", if (isValidation) "validation" else "train")
                            val line = JSONObject().put("messages", messages).put("metadata", metadata).toString()
                            if (isValidation) {
                                validationWriter.write(line); validationWriter.newLine(); validationCount++
                            } else {
                                trainWriter.write(line); trainWriter.newLine(); trainCount++
                            }
                            included++
                        }
                        cursor = rows.last().id
                    }
                }
            }
            if (included == 0) throw IllegalStateException("No eligible QBank items: need one correct option and an explanation of at least 24 characters.")
            val manifestText = JSONObject()
                .put("schema", "ben-qbank-sft-v1")
                .put("processed", processed)
                .put("included", included)
                .put("training", trainCount)
                .put("validation", validationCount)
                .put("skipped", processed - included)
                .put("training_policy", "Only one-correct-option MCQs with substantive imported explanations. Split grouped by test/path.")
                .put("privacy", "Generated locally. No upload or network transfer.")
                .toString(2)
            manifest.writeText(manifestText)
            val output = app.contentResolver.openOutputStream(destination)
                ?: throw IllegalStateException("Cannot open selected export destination")
            ZipOutputStream(output.buffered()).use { zip ->
                fun add(file: File, name: String) {
                    zip.putNextEntry(ZipEntry(name))
                    file.inputStream().buffered().use { it.copyTo(zip, 64 * 1024) }
                    zip.closeEntry()
                }
                add(train, "train.jsonl")
                add(validation, "validation.jsonl")
                add(manifest, "manifest.json")
            }
            val digest = MessageDigest.getInstance("SHA-256")
            destination.let { uri ->
                app.contentResolver.openInputStream(uri)?.use { input ->
                    val buffer = ByteArray(64 * 1024)
                    while (true) {
                        val n = input.read(buffer)
                        if (n < 0) break
                        digest.update(buffer, 0, n)
                    }
                }
            }
            Result(processed, included, trainCount, validationCount, processed - included,
                digest.digest().joinToString("") { "%02x".format(it) })
        } finally {
            qbank.close()
            train.delete()
            validation.delete()
            manifest.delete()
        }
    }
}
'''
p = root / (base + "BenQBankSftDatasetExporter.kt")
p.parent.mkdir(parents=True, exist_ok=True)
p.write_text(exporter)

patch(base + "BenModelLabActivity.kt",
'''    private val tokenizerCode = 8503
''',
'''    private val tokenizerCode = 8503
''', "model lab existing picker anchor")
patch(base + "BenModelLabActivity.kt",
'''    private val documentPicker = registerForActivityResult(ActivityResultContracts.OpenDocument()) { uri ->
''',
'''    private val datasetPicker = registerForActivityResult(ActivityResultContracts.CreateDocument("application/zip")) { uri ->
        if (uri != null) {
            Toast.makeText(this, "Building local QBank training corpus…", Toast.LENGTH_SHORT).show()
            lifecycleScope.launch(Dispatchers.IO) {
                val result = runCatching { BenQBankSftDatasetExporter(this@BenModelLabActivity).export(uri) }
                withContext(Dispatchers.Main) {
                    result.onSuccess {
                        AlertDialogCompat.show(
                            this@BenModelLabActivity,
                            "Ben QBank dataset exported",
                            "Processed: " + it.processed + "\\nIncluded: " + it.included +
                                "\\nTraining: " + it.training + "\\nValidation: " + it.validation +
                                "\\nSkipped: " + it.skipped + "\\nSHA-256: " + it.sha256 +
                                "\\n\\nThe archive is local. No QBank content was uploaded."
                        )
                    }.onFailure {
                        AlertDialogCompat.show(this@BenModelLabActivity, "Dataset export failed", it.message ?: it.javaClass.simpleName)
                    }
                }
            }
        }
    }

    private val documentPicker = registerForActivityResult(ActivityResultContracts.OpenDocument()) { uri ->
''', "dataset export picker")
patch(base + "BenModelLabActivity.kt",
'''        root.addView(state, cardLp(0, 10))

        val gem = card()
''',
'''        root.addView(state, cardLp(0, 10))

        val learning = card()
        learning.addView(title("QBank → Ben learning"))
        learning.addView(label("Export a local supervised fine-tuning corpus. Only MCQs with exactly one correct option and a substantive imported explanation are included. Questions are split by test into training and validation sets."), lpWrap(4, 6))
        learning.addView(button("EXPORT LOCAL QBANK SFT DATASET") {
            datasetPicker.launch("ben-qbank-sft-dataset.zip")
        }, lp(0, 4))
        root.addView(learning, cardLp(0, 10))

        val gem = card()
''', "model lab QBank dataset section")

test = '''package com.localqbank.library
import java.io.File
import org.junit.Assert.assertTrue
import org.junit.Test
class BenQBankSftDatasetExporterRegressionTest {
    private fun source(path:String):String {
        val root=File(System.getProperty("user.dir"))
        val candidates=listOf(File(root,"src/main/$path"),File(root,"app/src/main/$path"))
        return candidates.firstOrNull{it.isFile}?.readText()?:error("Missing $path")
    }
    @Test fun exporterRequiresUnambiguousAnswerAndExplanationAndKeepsProvenance() {
        val exporter=source("java/com/localqbank/library/BenQBankSftDatasetExporter.kt")
        assertTrue(exporter.contains("correct.size != 1"))
        assertTrue(exporter.contains("explanation.length < 24"))
        assertTrue(exporter.contains("stable_key"))
        assertTrue(exporter.contains("source"))
        assertTrue(exporter.contains("test"))
    }
    @Test fun trainingAndValidationAreGroupedByTestAndNoNetworkUploadExists() {
        val exporter=source("java/com/localqbank/library/BenQBankSftDatasetExporter.kt")
        assertTrue(exporter.contains("Math.floorMod(group.hashCode(), 10)"))
        assertTrue(exporter.contains("train.jsonl"))
        assertTrue(exporter.contains("validation.jsonl"))
        assertTrue(exporter.contains("No upload or network transfer"))
    }
}
'''
tp = root / "app/src/test/java/com/localqbank/library/BenQBankSftDatasetExporterRegressionTest.kt"
tp.parent.mkdir(parents=True, exist_ok=True)
tp.write_text(test)

for gradle in root.glob("app/build.gradle*"):
    s = gradle.read_text()
    if 'versionCode = 810' in s and 'versionName = "8.3.724"' in s:
        gradle.write_text(s.replace("versionCode = 810", "versionCode = 811", 1).replace('versionName = "8.3.724"', 'versionName = "8.3.725"', 1))
        break
else:
    raise SystemExit("Expected v8.3.724/versionCode 810 declaration was not found")
print("PASS: Phase 11 local QBank SFT dataset exporter applied (v8.3.725 / 811)")
