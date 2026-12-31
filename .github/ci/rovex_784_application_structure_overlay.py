#!/usr/bin/env python3
"""Phase 784: centralize QBank index ownership and make local SFT export cancellable/concurrency-safe."""
from pathlib import Path
import sys

BASE = Path("app/src/main/java/com/localqbank/library")

def replace_once(path: Path, old: str, new: str, label: str) -> None:
    source = path.read_text(encoding="utf-8")
    if new in source:
        return
    count = source.count(old)
    if count != 1:
        raise SystemExit(f"{label}: expected exactly one anchor, found {count}")
    path.write_text(source.replace(old, new, 1), encoding="utf-8")

def patch(root: Path) -> None:
    activity = root / BASE / "ExamQBankDistributionActivity.kt"
    managers = root / BASE / "AppManagers.kt"
    contracts = root / BASE / "ManagerContracts.kt"
    exporter = root / BASE / "BenQBankSftDatasetExporter.kt"

    replace_once(activity,
        "private val indexBuilder by lazy { QBankDistributionIndexBuilder(applicationContext) }",
        "private val indexBuilder by lazy { AppManagers.qbankDistributionIndex }",
        "route index-builder ownership through AppManagers")

    replace_once(managers,
        "    lateinit var qbankLoading: QBankLoadingEngine\n        private set\n",
        "    lateinit var qbankLoading: QBankLoadingEngine\n        private set\n    lateinit var qbankDistributionIndex: QBankDistributionIndexBuilder\n        private set\n",
        "register authoritative QBank index builder")
    replace_once(managers,
        "        qbankLoading = QBankLoadingEngine(app)\n",
        "        qbankLoading = QBankLoadingEngine(app)\n        qbankDistributionIndex = QBankDistributionIndexBuilder(app)\n",
        "initialize QBank index builder with application managers")

    replace_once(contracts,
        '        ManagerContract("RovexOnlineSyncCoordinator", listOf("committed quiz/flashcard events"), listOf("queued online study-event sync"),\n            listOf("online sync subscription only"), "ignore online failure; preserve local study state", "event callback only; network work remains queued/offline-safe"),\n',
        '        ManagerContract("RovexOnlineSyncCoordinator", listOf("committed quiz/flashcard events"), listOf("queued online study-event sync"),\n            listOf("online sync subscription only"), "ignore online failure; preserve local study state", "event callback only; network work remains queued/offline-safe"),\n        ManagerContract("QBankDistributionIndexBuilder", listOf("exam track", "imported QBank metadata"), listOf("immutable subject/topic projection"), emptyList(), "fail closed; Imported QBanks remain accessible", "background executor only; metadata/progress projection; no question bodies or writes"),\n        ManagerContract("QBankDistributionLoadCoordinator", listOf("owner/request IDs", "metadata cache key"), listOf("latest distribution index"), listOf("bounded four-entry process cache and per-owner request state"), "cancel superseded work; stale results never publish", "single bounded background worker; callbacks are dispatched to the UI thread"),\n',
        "document QBank distribution ownership and failure policy")

    replace_once(exporter,
        "import kotlinx.coroutines.Dispatchers\nimport kotlinx.coroutines.withContext\n",
        "import kotlinx.coroutines.CancellationException\nimport kotlinx.coroutines.Dispatchers\nimport kotlinx.coroutines.currentCoroutineContext\nimport kotlinx.coroutines.ensureActive\nimport kotlinx.coroutines.withContext\n",
        "import cooperative cancellation primitives")
    replace_once(exporter,
        "import java.util.zip.ZipOutputStream\n",
        "import java.util.UUID\nimport java.util.zip.ZipOutputStream\n",
        "import unique export workspace IDs")
    replace_once(exporter,
        """        val train = File(app.cacheDir, "ben_qbank_train.jsonl")
        val validation = File(app.cacheDir, "ben_qbank_validation.jsonl")
        val manifest = File(app.cacheDir, "ben_qbank_manifest.json")
        val qbank = QBankDb(app)
""",
        """        val coroutineContext = currentCoroutineContext()
        coroutineContext.ensureActive()
        // Each export owns an isolated workspace; simultaneous exports cannot overwrite or
        // delete one another's intermediate JSONL files.
        val workDir = File(app.cacheDir, "ben_qbank_sft_${UUID.randomUUID()}")
        if (!workDir.mkdirs()) throw IllegalStateException("Cannot create private SFT export workspace")
        val train = File(workDir, "train.jsonl")
        val validation = File(workDir, "validation.jsonl")
        val manifest = File(workDir, "manifest.json")
        val qbank = try { QBankDb(app) } catch (error: Exception) {
            workDir.deleteRecursively()
            throw error
        }
""",
        "isolate concurrent SFT export workspaces")
    replace_once(exporter,
        "                    while (true) {\n                        val rows = qbank.aiIndexBatch(cursor, 48)",
        "                    while (true) {\n                        coroutineContext.ensureActive()\n                        val rows = qbank.aiIndexBatch(cursor, 48)",
        "check cancellation between bounded QBank batches")
    replace_once(exporter,
        "                        rows.forEach { row ->\n                            processed++\n                            val question = runCatching { qbank.questionById(row.id) }.getOrNull()",
        """                        rows.forEach { row ->
                            coroutineContext.ensureActive()
                            processed++
                            val question = try {
                                qbank.questionById(row.id)
                            } catch (cancelled: CancellationException) {
                                throw cancelled
                            } catch (_: Exception) {
                                null
                            }""",
        "preserve cancellation and isolate per-question read failures")
    replace_once(exporter,
        "                    file.inputStream().buffered().use { it.copyTo(zip, 64 * 1024) }",
        """                    file.inputStream().buffered().use { input ->
                        val buffer = ByteArray(64 * 1024)
                        while (true) {
                            coroutineContext.ensureActive()
                            val count = input.read(buffer)
                            if (count < 0) break
                            zip.write(buffer, 0, count)
                        }
                    }""",
        "make ZIP copying cancellation-aware")
    replace_once(exporter,
        "                    while (true) {\n                        val n = input.read(buffer)",
        "                    while (true) {\n                        coroutineContext.ensureActive()\n                        val n = input.read(buffer)",
        "make destination digest cancellation-aware")
    replace_once(exporter,
        """            qbank.close()
            train.delete()
            validation.delete()
            manifest.delete()""",
        """            qbank.close()
            workDir.deleteRecursively()""",
        "clean only the current export workspace")

    print("PASS: Phase 784 centralizes index ownership, registers coordinator contracts, and hardens SFT export cancellation/concurrency.")

if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: rovex_784_application_structure_overlay.py PROJECT_DIR")
    patch(Path(sys.argv[1]).resolve())
