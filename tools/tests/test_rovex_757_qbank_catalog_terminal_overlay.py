#!/usr/bin/env python3
"""Fail-closed and idempotency tests for the v8.3.745 QBank catalogue overlay."""
import importlib.util
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OVERLAY = ROOT / ".github/ci/rovex_757_qbank_catalog_terminal_overlay.py"
SPEC = importlib.util.spec_from_file_location("rovex_757", OVERLAY)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)

class QBankCatalogOverlayTest(unittest.TestCase):
    def fixture(self, version_code="830", version_name="8.3.744"):
        temp = tempfile.TemporaryDirectory(prefix="rovex-757-")
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        (root / "app/src/main/java/com/localqbank/library").mkdir(parents=True)
        (root / "app/src/test/java/com/localqbank/library").mkdir(parents=True)
        (root / "app/build.gradle.kts").write_text(
            f'android {{ defaultConfig {{ applicationId = "com.localqbank.library"; versionCode = {version_code}; versionName = "{version_name}" }} }}\n',
            encoding="utf-8")
        contract = (
            f'assertTrue(gradle.contains("versionCode = {version_code}"))\n'
            f'assertTrue(gradle.contains("versionName = \\"{version_name}\\""))\n'
        )
        (root / "app/src/test/java/com/localqbank/library/RovexPhase22HomeAndStudyToolsContractTest.kt").write_text(
            contract, encoding="utf-8")
        (root / "app/src/test/java/com/localqbank/library/RovexQBankExplorerAndInteractiveGraphContractTest.kt").write_text(
            'assertTrue(gradle.contains("versionCode = 830"))\n'
            'assertTrue(gradle.contains("versionName = \\"8.3.744\\""))\n',
            encoding="utf-8")
        (root / "app/src/main/java/com/localqbank/library/QBankLoadingEngine.kt").write_text(
            '''import java.util.concurrent.atomic.AtomicLong
    /** Fast Home-library source path.
    fun loadSources(forceRefresh: Boolean = false, onLoaded: (List<Source>) -> Unit) {
    }
    /**
     * Foreground-only resume lookup.
    private val sourceCache = ConcurrentHashMap<Long, Pair<Source?, Long>>()
    private val cacheLock = Any()
    private val cacheEpoch = AtomicLong(0L)
    private val ttlMs = 30_000L
    fun invalidate(sourceId: Long? = null) = synchronized(cacheLock) {
        cacheEpoch.incrementAndGet()
        if (sourceId == null) { testCache.clear(); bundleCache.clear(); sourceCache.clear(); dashboardCache = null }
        else { testCache.remove(sourceId); bundleCache.remove(sourceId); sourceCache.remove(sourceId); dashboardCache = null }
    }
    private fun isCurrentEpoch(epoch: Long): Boolean = synchronized(cacheLock) { cacheEpoch.get() == epoch }
    ''', encoding="utf-8")
        (root / "app/src/main/java/com/localqbank/library/MainQBankLibraryActivity.kt").write_text(
            '''    private fun load(forceRefresh: Boolean = false) {
        if (!::list.isInitialized || sourceLoadInFlight) return
    }
    private fun persistOrder(sources: List<Source>) {
    }
    ''', encoding="utf-8")
        return root

    def test_patch_adds_complete_snapshot_and_terminal_error_path(self):
        root = self.fixture()
        MODULE.patch(root)
        engine = (root / "app/src/main/java/com/localqbank/library/QBankLoadingEngine.kt").read_text()
        activity = (root / "app/src/main/java/com/localqbank/library/MainQBankLibraryActivity.kt").read_text()
        self.assertIn("SourceCatalogCache", engine)
        self.assertIn("sourceCatalogCache = null", engine)
        self.assertIn("attempt(true)", engine)
        self.assertIn("onError: (Exception) -> Unit", engine)
        self.assertIn("QBANK_SOURCE_CATALOG_LOAD", activity)
        self.assertIn("Your data has not been deleted", activity)
        explorer = (root / "app/src/test/java/com/localqbank/library/RovexQBankExplorerAndInteractiveGraphContractTest.kt").read_text()
        self.assertIn("versionCode = 831", explorer)
        self.assertIn("8.3.745", explorer)

    def test_patch_is_idempotent(self):
        root = self.fixture()
        MODULE.patch(root)
        paths = [root / "app/build.gradle.kts",
                 root / "app/src/main/java/com/localqbank/library/QBankLoadingEngine.kt",
                 root / "app/src/main/java/com/localqbank/library/MainQBankLibraryActivity.kt",
                 root / "app/src/test/java/com/localqbank/library/RovexQBankExplorerAndInteractiveGraphContractTest.kt"]
        before = [p.read_bytes() for p in paths]
        MODULE.patch(root)
        self.assertEqual(before, [p.read_bytes() for p in paths])

    def test_wrong_version_fails_closed(self):
        root = self.fixture(version_code="829", version_name="8.3.743")
        with self.assertRaises(SystemExit):
            MODULE.patch(root)

if __name__ == "__main__":
    unittest.main(verbosity=2)
