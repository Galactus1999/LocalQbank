#!/usr/bin/env python3
"""Regression tests for v8.3.742 semantic colour ownership and Activity lifecycle work."""
import importlib.util
import tempfile
import zipfile
import sys
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]
ARCHIVE = ROOT / "Rovex_v8.3.735_Material_You_Dynamic_Theme_Source.zip"
BASE = Path("app/src/main/java/com/localqbank/library")
CHAIN = [
    # The 753 transformation normalizes a glass assertion first introduced by 738.
    # Reproduce that prerequisite so this test uses the same source contract as CI.
    ".github/ci/rovex_738_test_palette_repair_overlay.py",
    ".github/ci/rovex_742_pixel_expressive_ui_overlay.py",
    ".github/ci/rovex_743_pixel_home_surface_hierarchy_overlay.py",
    ".github/ci/rovex_744_quiz_chrome_overlay.py",
    ".github/ci/rovex_745_remove_theme_wallpapers_overlay.py",
    ".github/ci/rovex_746_exam_distribution_overlay.py",
    ".github/ci/rovex_747_home_progress_compaction_overlay.py",
    ".github/ci/rovex_748_chromatic_dashboard_overlay.py",
    ".github/ci/rovex_749_dashboard_proportion_audit_overlay.py",
    ".github/ci/rovex_750_home_today_glass_overlay.py",
    ".github/ci/rovex_751_home_continue_qbank_footer_overlay.py",
    ".github/ci/rovex_752_aurora_progress_graph_overlay.py",
]

def load(name, path):
    spec = importlib.util.spec_from_file_location(name, ROOT / path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

class SemanticColorOwnershipTest(unittest.TestCase):
    def setUp(self):
        self.assertTrue(ARCHIVE.is_file(), f"Missing pinned source archive: {ARCHIVE}")
        self.tmp = tempfile.TemporaryDirectory(prefix="rovex-753-")
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name) / "project"
        self.root.mkdir()
        with zipfile.ZipFile(ARCHIVE) as archive:
            archive.extractall(self.root)

    def apply_chain(self):
        for index, path in enumerate(CHAIN):
            if path.endswith("rovex_746_exam_distribution_overlay.py"):
                # This overlay intentionally runs as a script and consumes PROJECT from argv.
                # Reproduce adaptive-discover.sh rather than importing it without its argument.
                module_path = ROOT / path
                spec = importlib.util.spec_from_file_location(f"prior_{index}", module_path)
                assert spec and spec.loader
                module = importlib.util.module_from_spec(spec)
                previous_argv = sys.argv
                try:
                    sys.argv = [str(module_path), str(self.root)]
                    spec.loader.exec_module(module)
                finally:
                    sys.argv = previous_argv
            else:
                load(f"prior_{index}", path).patch(self.root)
        load("semantic_753", ".github/ci/rovex_753_semantic_color_ownership_overlay.py").patch(self.root)

    def test_fixture_chain_includes_glass_contract_prerequisite(self):
        # Overlay 753 normalizes an assertion introduced by 738; the fixture must
        # replay that prerequisite before the Pixel overlays, matching CI order.
        self.assertIn(".github/ci/rovex_738_test_palette_repair_overlay.py", CHAIN)
        self.assertLess(
            CHAIN.index(".github/ci/rovex_738_test_palette_repair_overlay.py"),
            CHAIN.index(".github/ci/rovex_742_pixel_expressive_ui_overlay.py"),
        )

    def test_pixel_accent_slots_are_chromatic_and_semantically_paired(self):
        self.apply_chain()
        manager = (self.root / BASE / "ThemeManager.kt").read_text()
        palette = (self.root / BASE / "RovexPremiumPalette.kt").read_text()
        self.assertIn("roles.successContainer;else->roles.warningContainer", manager)
        self.assertIn("roles.onSuccessContainer;else->roles.onWarningContainer", manager)
        self.assertIn("roles.infoContainer", manager)
        self.assertIn("mix(profile(c).panel,profile(c).accentSecondary", manager)
        self.assertIn("tertiary = rgb(213,82,102)", palette)
        self.assertIn("tertiary = rgb(255,143,160)", palette)
        self.assertNotIn("PIXEL -> when(i){0->roles.primaryContainer;1->roles.surfaceContainer;2->roles.infoContainer;else->roles.surfaceElevated}", manager)

    def test_global_theme_engine_preserves_existing_semantic_styling(self):
        self.apply_chain()
        engine = (self.root / BASE / "RovexThemeEngine.kt").read_text()
        self.assertIn("private fun hasChromaticForeground(color: Int)", engine)
        self.assertIn("!hasChromaticForeground(v.currentTextColor)", engine)
        self.assertIn("semantic && v.background == null", engine)
        self.assertIn("if (v.background == null) v.background =", engine)
        self.assertIn("if (v.progressTintList == null)", engine)
        self.assertIn("if (root.background == null)", engine)
        text_method = engine.split("private fun text(v: TextView, a: Activity)", 1)[1].split("private fun button", 1)[0]
        self.assertLess(
            text_method.index("hasChromaticForeground(v.currentTextColor)"),
            text_method.index('id.contains("ai")'),
        )

    def test_activity_theme_traversal_is_not_repeated_during_creation_and_resume(self):
        self.apply_chain()
        resilience = (self.root / BASE / "ResilienceManager.kt").read_text()
        self.assertNotIn("a.window.decorView.post { RovexAdaptiveUi.apply(a); RovexThemeEngine.apply(a) }", resilience)
        self.assertIn("RovexAdaptiveUi.apply(activity)", resilience)
        self.assertIn("RovexThemeEngine.apply(activity)", resilience)
        self.assertIn('ProductionCrashReporter.breadcrumb(this@LocalQBankApplication, "ACTIVITY_CREATED:', resilience)

    def test_overlay_is_idempotent_and_versioned(self):
        self.apply_chain()
        gradle = (self.root / "app/build.gradle.kts").read_text()
        self.assertIn("versionCode = 828", gradle)
        self.assertIn('versionName = "8.3.742"', gradle)
        before = {
            name: (self.root / BASE / name).read_text()
            for name in ("ThemeManager.kt", "RovexPremiumPalette.kt", "RovexThemeEngine.kt", "ResilienceManager.kt")
        }
        load("semantic_753_repeat", ".github/ci/rovex_753_semantic_color_ownership_overlay.py").patch(self.root)
        after = {
            name: (self.root / BASE / name).read_text()
            for name in before
        }
        self.assertEqual(before, after)


    def test_generated_contracts_match_v8742_theme_ownership_and_palette(self):
        self.apply_chain()
        tests = self.root / "app/src/test/java/com/localqbank/library"
        owner = (tests / "RovexHomeSingleThemeOwnerContractTest.kt").read_text()
        glass = (tests / "RovexLivingGlassRegressionSourceTest.kt").read_text()
        version = (tests / "RovexPhase22HomeAndStudyToolsContractTest.kt").read_text()
        pixel = (tests / "RovexPixelExpressiveUiRegressionSourceTest.kt").read_text()
        self.assertIn("themeTraversalUsesSingleResumedFallbackPass", owner)
        self.assertIn('assertFalse(lifecycle.contains("if (!hasScreenOwnedTheme(a))"))', owner)
        self.assertIn("interactiveGlass(a,if(pixel)30felse18f,true)", glass)
        self.assertIn("interactiveGlass(a,18f,false)", glass)
        self.assertIn("versionCode = 828", version)
        self.assertIn("8.3.742", version)
        self.assertIn("tertiary = rgb(213,82,102)", pixel)
        self.assertIn("tertiary = rgb(255,143,160)", pixel)
        self.assertIn("roles.successContainer", pixel)
        self.assertIn("roles.warningContainer", pixel)
        self.assertNotIn('val theme=source("ThemeManager.kt")', pixel)

if __name__ == "__main__":
    unittest.main(verbosity=2)
