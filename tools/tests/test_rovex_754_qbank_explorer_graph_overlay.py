#!/usr/bin/env python3
import importlib.util
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OVERLAY = ROOT / ".github/ci/rovex_754_qbank_explorer_graph_overlay.py"

class QBankExplorerGraphOverlayTest(unittest.TestCase):
    def setUp(self):
        spec = importlib.util.spec_from_file_location("rovex_754", OVERLAY)
        self.module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.module)
        self.temp = tempfile.TemporaryDirectory(prefix="rovex-754-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        main = self.root / "app/src/main/java/com/localqbank/library"
        main.mkdir(parents=True)
        (self.root / "app/src/test/java/com/localqbank/library").mkdir(parents=True)
        (self.root / "app/src/androidTest/java/com/localqbank/library").mkdir(parents=True)
        (self.root / "app/build.gradle.kts").write_text('''android { defaultConfig { applicationId = "com.localqbank.library"; versionCode = 827; versionName = "8.3.741" } }
dependencies { implementation("androidx.recyclerview:recyclerview:1.4.0") }''')
        (main / "ExamQBankDistributionActivity.kt").write_text("old activity")
        (main / "TodayProgressGraphView.kt").write_text("old graph")
        (main / "RovexHomeRevolution.kt").write_text('''        progress.addView(progressGraph,LinearLayout.LayoutParams(-1,d(80,a)).apply{topMargin=d(7,a)})
        // ROVEX_751_CONTINUE_QBANK_BELOW_TODAY_GRAPH: primary resume action follows the graph.
        progress.addView(continueButton,LinearLayout.LayoutParams(-1,d(52,a)).apply{topMargin=d(8,a)})
        progress.addView(progressMeta,LinearLayout.LayoutParams(-1,-2).apply{topMargin=d(4,a)})
        content.addView(withMotionSurface(progress,a,"today-progress",18f),LinearLayout.LayoutParams(-1,-2).apply{bottomMargin=d(7,a)})''')
        (self.root / "app/src/androidTest/java/com/localqbank/library/RovexHomeCompactGeometryRegressionTest.kt").write_text("""                check(graph.measuredHeight / activity.resources.displayMetrics.density <= 80f) {
                    "Home progress graph exceeded compact height budget"
                }""")
        (self.root / "app/src/test/java/com/localqbank/library/RovexPhase22HomeAndStudyToolsContractTest.kt").write_text('assertTrue(gradle.contains("versionCode = 827"))\nassertTrue(gradle.contains("versionName = \\"8.3.741\\""))')

    def test_overlay_applies_versioned_explorer_graph_and_home_layout(self):
        self.module.patch(self.root)
        gradle = (self.root / "app/build.gradle.kts").read_text()
        activity = (self.root / "app/src/main/java/com/localqbank/library/ExamQBankDistributionActivity.kt").read_text()
        graph = (self.root / "app/src/main/java/com/localqbank/library/TodayProgressGraphView.kt").read_text()
        home = (self.root / "app/src/main/java/com/localqbank/library/RovexHomeRevolution.kt").read_text()
        contract = (self.root / "app/src/test/java/com/localqbank/library/RovexPhase22HomeAndStudyToolsContractTest.kt").read_text()
        self.assertIn("versionCode = 829", gradle)
        self.assertIn('versionName = "8.3.743"', gradle)
        self.assertIn('applicationId = "com.localqbank.library"', gradle)
        self.assertIn("RecyclerView", activity)
        self.assertIn("Has questions", activity)
        self.assertIn("globalSearchItems", activity)
        self.assertIn("setSingleLine(true)", activity)
        self.assertNotIn("singleLine = true", activity)
        self.assertIn("ROVEX_754_MAIN_THREAD_QBANK_CALLBACK", activity)
        self.assertIn("Process.THREAD_PRIORITY_BACKGROUND", activity)
        self.assertIn("rovex_qbank_explorer_list", activity)
        self.assertIn("rovex_qbank_explorer_search", activity)
        self.assertIn("onTouchEvent", graph)
        self.assertIn("if (total == 1) 0.5f else", graph)
        self.assertIn("intArrayOf(100, 50, 0)", graph)
        self.assertIn("ensureGeometry", graph)
        instrumented = (self.root / "app/src/androidTest/java/com/localqbank/library/RovexTodayProgressGraphInstrumentedTest.kt").read_text()
        self.assertIn("percent accuracy", instrumented)
        self.assertIn("MotionEvent.ACTION_UP", instrumented)
        qbank_instrumented = (self.root / "app/src/androidTest/java/com/localqbank/library/RovexQBankExplorerInstrumentedTest.kt").read_text()
        self.assertIn("scrollToPosition", qbank_instrumented)
        self.assertIn("cardiology", qbank_instrumented)
        self.assertIn("isNestedScrollingEnabled", qbank_instrumented)
        self.assertIn("ROVEX_754_CONTINUE_QBANK_OUTSIDE_TODAY_PANEL", home)
        self.assertIn("d(142,a)", home)
        geometry_test = (self.root / "app/src/androidTest/java/com/localqbank/library/RovexHomeCompactGeometryRegressionTest.kt").read_text()
        self.assertIn("graphHeightDp in 138f..146f", geometry_test)
        self.assertNotIn("<= 80f", geometry_test)
        self.assertNotIn("progress.addView(continueButton", home)
        self.assertNotIn("ROVEX_751_CONTINUE_QBANK_BELOW_TODAY_GRAPH", home)
        self.assertGreater(home.index("content.addView(continueButton"), home.index("content.addView(withMotionSurface(progress"))
        self.assertIn('versionName = \\"8.3.743\\"', contract)
        visual = (self.root / "app/src/test/java/com/localqbank/library/RovexHomeVisualRepairContractTest.kt")
        if visual.is_file():
            visual_text = visual.read_text()
            self.assertIn("todayGraphUsesAccessibleTimeAccuracyAxesAndLightCurtain", visual_text)

    def test_overlay_is_idempotent(self):
        self.module.patch(self.root)
        files = [
            self.root / "app/build.gradle.kts",
            self.root / "app/src/main/java/com/localqbank/library/ExamQBankDistributionActivity.kt",
            self.root / "app/src/main/java/com/localqbank/library/TodayProgressGraphView.kt",
            self.root / "app/src/main/java/com/localqbank/library/RovexHomeRevolution.kt",
            self.root / "app/src/androidTest/java/com/localqbank/library/RovexTodayProgressGraphInstrumentedTest.kt",
            self.root / "app/src/androidTest/java/com/localqbank/library/RovexQBankExplorerInstrumentedTest.kt",
            self.root / "app/src/androidTest/java/com/localqbank/library/RovexHomeCompactGeometryRegressionTest.kt",
        ]
        before = [p.read_bytes() for p in files]
        self.module.patch(self.root)
        self.assertEqual(before, [p.read_bytes() for p in files])

if __name__ == "__main__": unittest.main(verbosity=2)
