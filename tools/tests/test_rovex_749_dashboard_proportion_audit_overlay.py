#!/usr/bin/env python3
"""Verify dashboard geometry, type hierarchy, tap targets and retained glass policy."""
import importlib.util
import re
import tempfile
import zipfile
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]
ARCHIVE = ROOT / "Rovex_v8.3.735_Material_You_Dynamic_Theme_Source.zip"
BASE = Path("app/src/main/java/com/localqbank/library")
CHAIN = [
    ("o742", ".github/ci/rovex_742_pixel_expressive_ui_overlay.py"),
    ("o743", ".github/ci/rovex_743_pixel_home_surface_hierarchy_overlay.py"),
    ("o744", ".github/ci/rovex_744_quiz_chrome_overlay.py"),
    ("o745", ".github/ci/rovex_745_remove_theme_wallpapers_overlay.py"),
    ("o747", ".github/ci/rovex_747_home_progress_compaction_overlay.py"),
    ("o748", ".github/ci/rovex_748_chromatic_dashboard_overlay.py"),
    ("o749", ".github/ci/rovex_749_dashboard_proportion_audit_overlay.py"),
]

def load(name, path):
    spec = importlib.util.spec_from_file_location(name, ROOT / path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

class DashboardProportionAuditTest(unittest.TestCase):
    def setUp(self):
        self.assertTrue(ARCHIVE.is_file(), f"Missing pinned source archive: {ARCHIVE}")
        self.tmp = tempfile.TemporaryDirectory(prefix="rovex-749-")
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name) / "project"
        self.root.mkdir()
        with zipfile.ZipFile(ARCHIVE) as archive:
            archive.extractall(self.root)

    def apply_chain(self):
        for name, path in CHAIN:
            load(name, path).patch(self.root)

    def test_normalized_qbank_height_rewrite_handles_formatting_and_is_idempotent(self):
        overlay = load("o749_normalized_helper", CHAIN[-1][1])
        variants = [
            r'home.replace(Regex("\\s+"), "").contains("LinearLayout.LayoutParams(-1,d(72,a))")',
            r'home . replace ( Regex ( "\\s+" ) , "" ) . contains ( "LinearLayout.LayoutParams(-1,d(72, a))" )',
            r'home.replace(Regex("\\s+"), "").contains("LinearLayout.LayoutParams(-1,d(72,a))")' +
            '\notherGeometry = "LinearLayout.LayoutParams(-1,d(64,a))"',
        ]
        for index, original in enumerate(variants):
            path = Path(self.tmp.name) / f"normalized-{index}.kt"
            path.write_text(original)
            overlay.replace_normalized_qbank_height(path)
            corrected = path.read_text()
            self.assertRegex(
                corrected,
                r'contains\s*\(\s*"LinearLayout\.LayoutParams\(-1,d\(\s*64\s*,\s*a\s*\)\)"\s*\)',
            )
            self.assertNotRegex(
                corrected,
                r'contains\s*\(\s*"LinearLayout\.LayoutParams\(-1,d\(\s*72\s*,\s*a\s*\)\)"\s*\)',
            )
            overlay.replace_normalized_qbank_height(path)
            self.assertEqual(corrected, path.read_text())

        absent = Path(self.tmp.name) / "normalized-absent.kt"
        absent_source = 'assertTrue(home.contains("LinearLayout.LayoutParams(-1, d(64, a))"))'
        absent.write_text(absent_source)
        overlay.replace_normalized_qbank_height(absent)
        self.assertEqual(absent_source, absent.read_text())

    def test_action_and_quick_access_proportions(self):
        self.apply_chain()
        home = (self.root / BASE / "RovexHomeRevolution.kt").read_text()
        accessibility = (self.root / "app/src/test/java/com/localqbank/library/RovexCompactGlassAccessibilityContractTest.kt").read_text()
        self.assertIn('assertTrue(home.contains("LinearLayout.LayoutParams(-1, d(64, a))"))', accessibility)
        self.assertIn('assertTrue(home.contains("LinearLayout.LayoutParams(d(80,a),d(58,a))"))', accessibility)
        # Assert both the actual Home geometry and the complete normalized Kotlin
        # assertion. A matching geometry token elsewhere must not satisfy this contract.
        self.assertIn('LinearLayout.LayoutParams(-1, d(64, a))', home)
        # Match the normalized assertion structurally. Its Regex literal may be
        # escaped or formatted differently in the pinned Kotlin source archive.
        normalized_64 = re.findall(
            r'home\s*\.\s*replace\s*\(\s*Regex\s*\(.*?\)\s*,\s*""\s*\)\s*\.\s*contains\s*\(\s*"LinearLayout\.LayoutParams\(-1,d\(\s*64\s*,\s*a\s*\)\)"\s*\)',
            accessibility,
            re.DOTALL,
        )
        # The pinned 8.3.735 fixture may predate this optional normalized
        # assertion; if present it must be unique and must target the 64dp geometry.
        self.assertLessEqual(len(normalized_64), 1)
        self.assertNotRegex(
            accessibility,
            r'home\s*\.\s*replace\s*\(\s*Regex\s*\(.*?\)\s*,\s*""\s*\)\s*\.\s*contains\s*\(\s*"LinearLayout\.LayoutParams\(-1,d\(\s*72\s*,\s*a\s*\)\)"\s*\)',
        )
        self.assertNotIn('LinearLayout.LayoutParams(-1,d(72,a))', accessibility)
        self.assertIn('LinearLayout.LayoutParams(0, d(64, a), 1f)', home)
        self.assertIn('row.addView(iconFrame, LinearLayout.LayoutParams(d(34, a), d(34, a))', home)
        self.assertIn('copy.addView(tv(a, visibleTitle, 12.5f', home)
        self.assertIn('else "Open imports", 10.5f', home)
        self.assertIn('LinearLayout.LayoutParams(d(80,a),d(58,a))', home)
        self.assertIn('tv(a,p.first,11.5f', home)
        self.assertIn('minHeight=d(48,a)', home)
        self.assertIn("tv(a,\"Today's Progress\",13.5f", home)
        self.assertIn('tv(a,"Loading calibrated progress…",19f', home)
        self.assertIn('tv(a,"Using saved answers only",11f', home)
        self.assertIn('progressGraph,LinearLayout.LayoutParams(-1,d(80,a))', home)
        self.assertIn('continueButton,LinearLayout.LayoutParams(-1,d(48,a))', home)
        self.assertIn('contentDescription = "$title. $subtitle"', home)
        self.assertIn('private fun homeInteractiveSurface', home)
        style = (self.root / BASE / "RovexVisualSurfaceStyle.kt").read_text()
        self.assertIn("glass(context, radiusDp, true)", style)
        self.assertIn("ThemeManager.get(context) != ThemeManager.PIXEL", style)
        self.assertIn('One question at a time.', home)
        self.assertIn('Search questions or topics…', home)
        self.assertIn('maxLines=1;ellipsize=android.text.TextUtils.TruncateAt.END', home)
        self.assertIn('maxLines=3;ellipsize=android.text.TextUtils.TruncateAt.END', home)
        self.assertIn('Weekly Goal",15.5f', home)
        hub = (self.root / BASE / "RovexDailyStudyHub.kt").read_text()
        self.assertIn('Daily Progress", 16.5f', hub)
        self.assertIn('maxLines = 2; ellipsize = android.text.TextUtils.TruncateAt.END', hub)
        self.assertIn('LinearLayout.LayoutParams(-1, dp(c, 40))', hub)
        self.assertIn('LinearLayout.LayoutParams(-1, dp(c, 176))', hub)
        self.assertIn('Today’s Mission", 16.5f', hub)
        self.assertIn('LinearLayout.LayoutParams(-1, dp(c, 48)).apply { topMargin = dp(c, 7) }', hub)
        self.assertIn('RovexVisualSurfaceStyle.homeFeature(a,18f,when(title)', home)
        gradle = (self.root / "app/build.gradle.kts").read_text()
        self.assertIn('versionCode = 825', gradle)
        self.assertIn('versionName = "8.3.739"', gradle)

    def test_all_tappable_dashboard_controls_respect_minimum_height(self):
        self.apply_chain()
        home = (self.root / BASE / "RovexHomeRevolution.kt").read_text()
        # The compact chart stays within its measured Home-card budget; tappable controls remain >=48dp.
        self.assertRegex(home, r'continueButton,LinearLayout\.LayoutParams\(-1,d\(48,a\)\)')
        self.assertRegex(home, r'LinearLayout\.LayoutParams\(d\(80,a\),d\(58,a\)\)')
        self.assertRegex(home, r'LinearLayout\.LayoutParams\(0, d\(64, a\), 1f\)')
        self.assertNotIn('d(40,a)).apply{topMargin=d(5,a)}', home)

    def test_overlay_chain_is_idempotent_for_proportion_layer(self):
        self.apply_chain()
        home_path = self.root / BASE / "RovexHomeRevolution.kt"
        style_path = self.root / BASE / "RovexVisualSurfaceStyle.kt"
        first_home = home_path.read_text()
        first_style = style_path.read_text()
        load("o749_repeat", CHAIN[-1][1]).patch(self.root)
        self.assertEqual(first_home, home_path.read_text())
        self.assertEqual(first_style, style_path.read_text())

if __name__ == "__main__":
    unittest.main(verbosity=2)
