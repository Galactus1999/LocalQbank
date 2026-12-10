#!/usr/bin/env python3
"""Regression coverage for Pixel Home surface hierarchy overlay."""
import importlib.util
import tempfile
import unittest
import zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
ARCHIVE=ROOT/"Rovex_v8.3.735_Material_You_Dynamic_Theme_Source.zip"
OVERLAY=ROOT/".github/ci/rovex_743_pixel_home_surface_hierarchy_overlay.py"
SPEC=importlib.util.spec_from_file_location("rovex_743_overlay",OVERLAY)
assert SPEC and SPEC.loader
MOD=importlib.util.module_from_spec(SPEC); SPEC.loader.exec_module(MOD)
HOME=Path("app/src/main/java/com/localqbank/library/RovexHomeRevolution.kt")
class PixelHomeSurfaceHierarchyTest(unittest.TestCase):
 def setUp(self):
  self.assertTrue(ARCHIVE.is_file(),f"Missing pinned source archive: {ARCHIVE}")
  self.tmp=tempfile.TemporaryDirectory(prefix="rovex-743-")
  self.addCleanup(self.tmp.cleanup)
  self.root=Path(self.tmp.name)/"project"; self.root.mkdir()
  with zipfile.ZipFile(ARCHIVE) as z: z.extractall(self.root)
 def test_home_sections_use_open_pixel_surface_hierarchy(self):
  MOD.patch(self.root); s=(self.root/HOME).read_text()
  self.assertIn("private fun homeInteractiveSurface",s)
  style=(self.root/"app/src/main/java/com/localqbank/library/RovexVisualSurfaceStyle.kt").read_text()
  daily=(self.root/"app/src/main/java/com/localqbank/library/RovexDailyStudyHub.kt").read_text()
  self.assertIn("fun homeInteractive(",style)
  self.assertIn("fun homePanel(",style)
  self.assertIn("RovexVisualSurfaceStyle.homePanel(c, 22f)",daily)
  self.assertIn("ThemeManager.get(c) == ThemeManager.PIXEL) 0f",daily)
  self.assertIn("background=homeInteractiveSurface(a,18f,false)",s)
  self.assertIn("background=homeInteractiveSurface(a,24f,true)",s)
  self.assertIn("background=if(ThemeManager.get(a)==ThemeManager.PIXEL) android.graphics.drawable.ColorDrawable(Color.TRANSPARENT) else card(a,2)",s)
  self.assertIn("background = homeInteractiveSurface(a,16f,false)",s)
  self.assertIn("ThemeManager.get(a) != ThemeManager.PIXEL) setStroke",s)
  self.assertIn('tag="rovex_home_clinical_hero"',s)
  self.assertIn('tag="rovex_home_today_progress"',s)
 def test_overlay_is_idempotent(self):
  MOD.patch(self.root); first=(self.root/HOME).read_text()
  MOD.patch(self.root); self.assertEqual(first,(self.root/HOME).read_text())
 def test_existing_theme_and_navigation_owners_remain(self):
  s=(self.root/HOME).read_text()
  self.assertIn("ThemeManager.get(c)",s)
  self.assertIn("RovexVisualSurfaceStyle",s)
  self.assertIn("private fun navigateNav",s)
  self.assertIn("RovexBottomNavigation",s)
if __name__=="__main__": unittest.main(verbosity=2)
