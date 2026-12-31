#!/usr/bin/env python3
"""Phase 784 source contract and idempotence tests."""
from pathlib import Path
import importlib.util
import tempfile

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location(
    "phase784", ROOT / ".github/ci/rovex_784_application_structure_overlay.py"
)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

def main():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        base = root / "app/src/main/java/com/localqbank/library"
        base.mkdir(parents=True)
        (base / "ExamQBankDistributionActivity.kt").write_text(
            "private val indexBuilder by lazy { QBankDistributionIndexBuilder(applicationContext) }\n",
            encoding="utf-8")
        (base / "AppManagers.kt").write_text(
            "    lateinit var qbankLoading: QBankLoadingEngine\n        private set\n"
            "        qbankLoading = QBankLoadingEngine(app)\n", encoding="utf-8")
        (base / "ManagerContracts.kt").write_text(
            '        ManagerContract("RovexOnlineSyncCoordinator", listOf("committed quiz/flashcard events"), listOf("queued online study-event sync"),\n'
            '            listOf("online sync subscription only"), "ignore online failure; preserve local study state", "event callback only; network work remains queued/offline-safe"),\n',
            encoding="utf-8")
        (base / "BenQBankSftDatasetExporter.kt").write_text('''package com.localqbank.library
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.util.zip.ZipOutputStream
class BenQBankSftDatasetExporter {
 suspend fun export(destination: Uri): Result = withContext(Dispatchers.IO) {
        val train = File(app.cacheDir, "ben_qbank_train.jsonl")
        val validation = File(app.cacheDir, "ben_qbank_validation.jsonl")
        val manifest = File(app.cacheDir, "ben_qbank_manifest.json")
        val qbank = QBankDb(app)
                    while (true) {
                        val rows = qbank.aiIndexBatch(cursor, 48)
                        rows.forEach { row ->
                            processed++
                            val question = runCatching { qbank.questionById(row.id) }.getOrNull()
                    file.inputStream().buffered().use { it.copyTo(zip, 64 * 1024) }
                    while (true) {
                        val n = input.read(buffer)
            qbank.close()
            train.delete()
            validation.delete()
            manifest.delete()
 }
}
''', encoding="utf-8")
        module.patch(root)
        activity = (base / "ExamQBankDistributionActivity.kt").read_text()
        managers = (base / "AppManagers.kt").read_text()
        contracts = (base / "ManagerContracts.kt").read_text()
        exporter = (base / "BenQBankSftDatasetExporter.kt").read_text()
        assert "AppManagers.qbankDistributionIndex" in activity
        assert "QBankDistributionIndexBuilder(applicationContext)" not in activity
        assert "lateinit var qbankDistributionIndex: QBankDistributionIndexBuilder" in managers
        assert "qbankDistributionIndex = QBankDistributionIndexBuilder(app)" in managers
        assert '"QBankDistributionLoadCoordinator"' in contracts
        assert '"QBankDistributionIndexBuilder"' in contracts
        assert "currentCoroutineContext()" in exporter and "coroutineContext.ensureActive()" in exporter
        assert "UUID.randomUUID()" in exporter and "workDir.deleteRecursively()" in exporter
        assert "catch (cancelled: CancellationException)" in exporter
        assert "runCatching { qbank.questionById(row.id) }" not in exporter
        assert "ben_qbank_train.jsonl" not in exporter
        before = {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}
        module.patch(root)
        after = {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}
        assert before == after, "Phase 784 overlay is not idempotent"
    print("PASS: Phase 784 ownership, cancellation, concurrent export isolation and idempotence.")

if __name__ == "__main__":
    main()
