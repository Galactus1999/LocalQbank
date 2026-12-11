#!/usr/bin/env python3
"""Replay the Home overlay chain and guard the Today/flowing-glass redesign."""
import importlib.util
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path
import unittest

ROOT=Path(__file__).resolve().parents[2]
ARCHIVE=ROOT/"Rovex_v8.3.735_Material_You_Dynamic_Theme_Source.zip"
BASE=Path("app/src/main/java/com/localqbank/library")
CHAIN=[
 ("o742",".github/ci/rovex_742_pixel_expressive_ui_overlay.py"),
 ("o743",".github/ci/rovex_743_pixel_home_surface_hierarchy_overlay.py"),
 ("o744",".github/ci/rovex_744_quiz_chrome_overlay.py"),
 ("o745",".github/ci/rovex_745_remove_theme_wallpapers_overlay.py"),
 ("o747",".github/ci/rovex_747_home_progress_compaction_overlay.py"),
 ("o748",".github/ci/rovex_748_chromatic_dashboard_overlay.py"),
 ("o749",".github/ci/rovex_749_dashboard_proportion_audit_overlay.py"),
 ("o750",".github/ci/rovex_750_home_today_glass_overlay.py"),
 ("o751",".github/ci/rovex_751_home_continue_qbank_footer_overlay.py"),
 ("o752",".github/ci/rovex_752_aurora_progress_graph_overlay.py"),
 ("o753",".github/ci/rovex_753_qbank_graph_overlay.py"),
]

def load(name,relative):
 spec=importlib.util.spec_from_file_location(name,ROOT/relative)
 assert spec and spec.loader
 module=importlib.util.module_from_spec(spec)
 spec.loader.exec_module(module)
 return module

class HomeTodayGlassOverlayTest(unittest.TestCase):
 def setUp(self):
  self.assertTrue(ARCHIVE.is_file(),f"Missing pinned source archive: {ARCHIVE}")
  self.tmp=tempfile.TemporaryDirectory(prefix="rovex-750-")
  self.addCleanup(self.tmp.cleanup)
  self.root=Path(self.tmp.name)/"project"
  self.root.mkdir()
  with zipfile.ZipFile(ARCHIVE) as archive: archive.extractall(self.root)

 def apply_chain(self):
  for name,relative in CHAIN[:4]: load(name,relative).patch(self.root)
  subprocess.run([sys.executable,str(ROOT/".github/ci/rovex_746_exam_distribution_overlay.py"),str(self.root)],
                 cwd=ROOT,check=True,capture_output=True,text=True)
  for name,relative in CHAIN[4:]: load(name,relative).patch(self.root)

 def test_cockpit_and_continue_learning_are_absent(self):
  self.apply_chain()
  home=(self.root/BASE/"RovexHomeRevolution.kt").read_text()
  for token in ("rovex_home_clinical_hero","TODAY • STUDY COCKPIT","Today's study cockpit",
                "RovexClinicalFocusRingView(a)","rovex_home_continue_learning_popup",
                "showContinueLearningDialog(a)","private fun showContinueLearningDialog"):
   self.assertNotIn(token,home)

 def test_today_count_is_inline_and_resume_action_is_below_today_graph(self):
  self.apply_chain()
  home=(self.root/BASE/"RovexHomeRevolution.kt").read_text()
  gradle=(self.root/"app/build.gradle.kts").read_text()
  self.assertIn("versionCode = 829",gradle)
  self.assertIn('versionName = "8.3.743"',gradle)
  for token in ('tv(a,"Today ("','tv(a,")",16f','Color.rgb(255,72,112)',
                "setShadowLayer(d(7,a).toFloat()","value.text=today.toString()",
                "value.contentDescription=if(today==1)",'meta.text="$accuracy% accuracy'):
   self.assertIn(token,home)
  self.assertNotIn('"$today solved today"',home)
  self.assertIn("progress.addView(progressGraph,LinearLayout.LayoutParams(-1,d(142,a))",home)
  self.assertIn("ROVEX_753_CONTINUE_QBANK_OUTSIDE_TODAY_CARD",home)
  self.assertNotIn("progress.addView(continueButton",home)
  self.assertIn("content.addView(continueButton",home)
  self.assertGreater(home.index("content.addView(continueButton"),home.index('content.addView(withMotionSurface(progress,a,"today-progress"'))
  self.assertIn("AppManagers.qbankLoading.loadLatestResumeTarget { target ->",home)
  self.assertIn('putExtra("resumeLaunch", true)',home)

 def test_glass_drawable_respects_motion_and_view_lifecycle(self):
  self.apply_chain()
  home=(self.root/BASE/"RovexHomeRevolution.kt").read_text()
  visual=(self.root/BASE/"RovexClinicalDayHomeVisuals.kt").read_text()
  for token in ("RovexFlowingGlassDrawable(a,18f)","rovex_home_continue_qbank",
                "continueGlass.setVisible(true,true)",
                "continueGlass.setVisible(false,false)"):
   self.assertIn(token,home)
  for token in ("class RovexFlowingGlassDrawable","RovexVisualSurfaceStyle.glass(context,radiusDp,true)",
                "AnimationPolicy.enabled(context)","active=visible && allowed","scheduleSelf(tick,SystemClock.uptimeMillis()+72L)",
                "unscheduleSelf(tick)"):
   self.assertIn(token,visual)
  self.assertNotIn("ValueAnimator.of",visual)
  self.assertNotIn("Handler(",visual)
  self.assertNotIn("Thread(",visual)

 def test_jvm_and_instrumentation_contracts_are_updated(self):
  self.apply_chain()
  prod=(self.root/"app/src/test/java/com/localqbank/library/RovexHomeProductivityUiContractTest.kt").read_text()
  repair=(self.root/"app/src/test/java/com/localqbank/library/RovexHomeVisualRepairContractTest.kt").read_text()
  android=(self.root/"app/src/androidTest/java/com/localqbank/library/RovexHomeNoDuplicateSurfaceRegressionTest.kt").read_text()
  phase=(self.root/"app/src/test/java/com/localqbank/library/RovexPhase22HomeAndStudyToolsContractTest.kt").read_text()
  compact=(self.root/"app/src/androidTest/java/com/localqbank/library/RovexHomeCompactGeometryRegressionTest.kt").read_text()
  home=(self.root/BASE/"RovexHomeRevolution.kt").read_text()
  self.assertIn("obsoleteBenLauncherAndStudyCockpitAreAbsentAndContinueQBankIsBelowTodayGraph",compact)
  self.assertIn("rovex_home_continue_qbank",compact)
  self.assertIn("ROVEX_753_CONTINUE_QBANK_OUTSIDE_TODAY_CARD",home)
  self.assertIn("<= 142f",compact)
  self.assertIn("studyCockpitIsRemovedFromEveryTheme",prod)
  self.assertIn("todayCountIsInlineAndGlowing",prod)
  self.assertIn("continueQBankUsesLifecycleAwareFlowingGlass",repair)
  graph=(self.root/BASE/"TodayProgressGraphView.kt").read_text()
  for token in ('drawText("TIME"','drawText("ACCURACY"','intArrayOf(100, 50, 0)',
                "override fun onTouchEvent","drawTooltip","drawLightCurtain","ensureGeometry","ensureShaders"):
   self.assertIn(token,graph)
  self.assertIn("todayGraphUsesAccessibleTimeAccuracyAxesAndRetainsLightCurtain",repair)
  self.assertIn('countTag(content, "rovex_home_clinical_hero") == 0',android)
  self.assertIn('countTag(content, "rovex_home_continue_qbank") == 1',android)
  self.assertIn("versionCode = 829",phase)
  self.assertIn("8.3.743",phase)
  home=(self.root/BASE/"RovexHomeRevolution.kt").read_text()
  self.assertIn("ROVEX_753_CONTINUE_QBANK_OUTSIDE_TODAY_CARD",home)
  self.assertNotIn("progress.addView(continueButton",home)
  self.assertIn("content.addView(continueButton",home)
  activity=(self.root/BASE/"ExamQBankDistributionActivity.kt").read_text()
  self.assertIn("RecyclerView",activity)
  for token in ("RecyclerView","ListAdapter","DiffUtil.ItemCallback","globalSearchItems",
                "Has questions","Unsolved","Mixed / not confidently classified",
                "Other tests in this pathway","requireSubtopicEvidence = true","Set<Pair<String, String>>",
                "worker.execute","Process.THREAD_PRIORITY_BACKGROUND","searchGeneration"):
   self.assertIn(token,activity)
  self.assertNotIn("import android.widget.ScrollView",activity)
  self.assertTrue((self.root/"app/src/test/java/com/localqbank/library/RovexQBankExplorerAndInteractiveGraphContractTest.kt").is_file())
  self.assertTrue((self.root/"app/src/androidTest/java/com/localqbank/library/RovexTodayProgressGraphInstrumentedTest.kt").is_file())
  self.assertTrue((self.root/"app/src/androidTest/java/com/localqbank/library/RovexQBankExplorerInstrumentedTest.kt").is_file())
  graph=(self.root/BASE/"TodayProgressGraphView.kt").read_text()
  self.assertIn("override fun onTouchEvent",graph)
  self.assertIn("drawTooltip",graph)


 def test_overlay_is_idempotent(self):
  self.apply_chain()
  home_path=self.root/BASE/"RovexHomeRevolution.kt"
  visual_path=self.root/BASE/"RovexClinicalDayHomeVisuals.kt"
  first_home=home_path.read_text(); first_visual=visual_path.read_text()
  activity_path=self.root/BASE/"ExamQBankDistributionActivity.kt"
  graph_path=self.root/BASE/"TodayProgressGraphView.kt"
  first_activity=activity_path.read_text(); first_graph=graph_path.read_text()
  load("o753_repeat",CHAIN[-1][1]).patch(self.root)
  self.assertEqual(first_home,home_path.read_text())
  self.assertEqual(first_visual,visual_path.read_text())
  self.assertEqual(first_activity,activity_path.read_text())
  self.assertEqual(first_graph,graph_path.read_text())

if __name__=="__main__": unittest.main(verbosity=2)
