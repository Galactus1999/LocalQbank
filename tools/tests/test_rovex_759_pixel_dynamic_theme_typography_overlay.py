#!/usr/bin/env python3
"""Regression tests for the pinned v8.3.746 -> v8.3.747 Pixel theme overlay."""
from __future__ import annotations
import importlib.util
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ARCHIVE = ROOT / "Rovex_v8.3.735_Material_You_Dynamic_Theme_Source.zip"
BASE = Path("app/src/main/java/com/localqbank/library")

def load(name: str, filename: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / ".github/ci" / filename)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

OVERLAYS = [
    load("rovex_742", "rovex_742_pixel_expressive_ui_overlay.py"),
    load("rovex_743", "rovex_743_pixel_home_surface_hierarchy_overlay.py"),
    load("rovex_744", "rovex_744_quiz_chrome_overlay.py"),
    load("rovex_745", "rovex_745_remove_theme_wallpapers_overlay.py"),
    load("rovex_746", "rovex_746_exam_distribution_overlay.py"),
    load("rovex_747", "rovex_747_home_progress_compaction_overlay.py"),
    load("rovex_748", "rovex_748_chromatic_dashboard_overlay.py"),
    load("rovex_749", "rovex_749_dashboard_proportion_audit_overlay.py"),
    load("rovex_750", "rovex_750_home_today_glass_overlay.py"),
    load("rovex_751", "rovex_751_home_continue_qbank_footer_overlay.py"),
    load("rovex_752", "rovex_752_aurora_progress_graph_overlay.py"),
    load("rovex_753", "rovex_753_semantic_color_ownership_overlay.py"),
    load("rovex_754", "rovex_754_qbank_explorer_graph_overlay.py"),
    load("rovex_756", "rovex_756_compose_kotlin_alignment_overlay.py"),
    load("rovex_755", "rovex_755_clinical_route_overlay.py"),
    load("rovex_757", "rovex_757_qbank_catalog_terminal_overlay.py"),
    load("rovex_758", "rovex_758_flashcard_session_snapshot_overlay.py"),
    load("rovex_759", "rovex_759_pixel_dynamic_theme_typography_overlay.py"),
]

class PixelDynamicThemeTypographyOverlayTest(unittest.TestCase):
    def setUp(self):
        self.assertTrue(ARCHIVE.is_file(), f"Missing pinned source archive: {ARCHIVE}")
        self.assertTrue((ROOT / ".github/assets/PlusJakartaSans[wght].ttf").is_file())
        self.assertTrue((ROOT / ".github/assets/PlusJakartaSans-OFL.txt").is_file())
        self.temp = tempfile.TemporaryDirectory(prefix="rovex-759-")
        self.addCleanup(self.temp.cleanup)
        self.project = Path(self.temp.name) / "source"
        self.project.mkdir()
        with zipfile.ZipFile(ARCHIVE) as archive:
            archive.extractall(self.project)
        for overlay in OVERLAYS:
            overlay.patch(self.project)

    def test_dynamic_roles_use_full_tonal_system_but_keep_status_colours(self):
        palette = (self.project / BASE / "RovexPremiumPalette.kt").read_text(encoding="utf-8")
        for name in ("accent1", "accent2", "accent3", "neutral1", "neutral2"):
            self.assertIn(f'tone("{name}"', palette)
        dynamic = palette.split("fun forContext(context: Context, key: String, dark: Boolean)", 1)[1].split(
            "/** Pixel Material 3 Expressive", 1
        )[0]
        for role in ("background", "surface", "surfaceContainer", "surfaceElevated", "primary", "secondary", "tertiary", "infoContainer", "navSurface"):
            self.assertIn(f"{role} =", dynamic)
        for semantic in ("success =", "error =", "warning ="):
            self.assertNotIn(semantic, dynamic)
        self.assertIn("contrastRatio(candidate, background) >= 4.5", dynamic)
        self.assertIn("info = readable(infoCandidate, infoContainer, fallback.info)", dynamic)

    def test_dynamic_resource_lookup_contract_matches_concatenated_android_name(self):
        profile = (self.project / "app/src/test/java/com/localqbank/library/RovexThemeProfileTest.kt").read_text(encoding="utf-8")
        self.assertIn('palette.contains("\"system_\" + palette + \"_\" + value")', profile)
        self.assertNotIn(r'system_${'
    def test_variable_font_is_bundled_licensed_and_version_pinned(self):
        gradle = (self.project / "app/build.gradle.kts").read_text(encoding="utf-8")
        self.assertIn("versionCode = 833", gradle)
        self.assertIn('versionName = "8.3.747"', gradle)
        font = self.project / "app/src/main/assets/fonts/PlusJakartaSans[wght].ttf"
        license_file = self.project / "app/src/main/assets/fonts/PlusJakartaSans-OFL.txt"
        self.assertGreater(font.stat().st_size, 150_000)
        self.assertEqual(font.read_bytes()[:4], b"\x00\x01\x00\x00")
        self.assertIn("SIL OPEN FONT LICENSE", license_file.read_text(encoding="utf-8"))

    def test_existing_theme_owner_handles_views_compose_and_quiz_fonts(self):
        typography = (self.project / BASE / "RovexVisualTypography.kt").read_text(encoding="utf-8")
        engine = (self.project / BASE / "RovexThemeEngine.kt").read_text(encoding="utf-8")
        lifecycle = (self.project / BASE / "ResilienceManager.kt").read_text(encoding="utf-8")
        prefs = (self.project / BASE / "QuizUiPreferences.kt").read_text(encoding="utf-8")
        self.assertIn("Typeface.Builder(context.assets, PLUS_JAKARTA_ASSET)", typography)
        self.assertIn("setFontVariationSettings", typography)
        self.assertIn("applyTypographyOnly", engine)
        self.assertIn("RovexThemeEngine.applyTypographyOnly(activity)", lifecycle)
        self.assertIn("RovexVisualTypography.PLUS_JAKARTA", prefs)
        self.assertTrue((self.project / BASE / "RovexPixelDynamicThemeTypographyRegressionSourceTest.kt").is_file())
        self.assertTrue((self.project / "app/src/androidTest/java/com/localqbank/library/RovexPixelDynamicThemeTypographyInstrumentedTest.kt").is_file())

    def test_prominent_pixel_surfaces_are_chromatic_and_contrast_tested(self):
        style = (self.project / BASE / "RovexVisualSurfaceStyle.kt").read_text(encoding="utf-8")
        self.assertIn("fun pixelSurface(context: Context, radiusDp: Float, prominent: Boolean)", style)
        self.assertIn("if (ThemeManager.get(context) == ThemeManager.PIXEL && prominent) return pixelSurface(context, radiusDp, true)", style)
        self.assertIn("pixelSurface(context, radiusDp, true)", style)
        source_test = (self.project / "app/src/test/java/com/localqbank/library/RovexPixelDynamicThemeTypographyRegressionSourceTest.kt").read_text(encoding="utf-8")
        device_test = (self.project / "app/src/androidTest/java/com/localqbank/library/RovexPixelDynamicThemeTypographyInstrumentedTest.kt").read_text(encoding="utf-8")
        self.assertIn("prominentPixelSurfacesUseSharedChromaticMaterialOnlyWhenRequested", source_test)
        self.assertIn("prominentPixelSurfaceMaintainsOnSurfaceContrastInLightAndDarkModes", device_test)
        for contract_name in ("RovexPhase22HomeAndStudyToolsContractTest.kt", "RovexQBankExplorerAndInteractiveGraphContractTest.kt"):
            contract = (self.project / "app/src/test/java/com/localqbank/library" / contract_name).read_text(encoding="utf-8")
            self.assertIn("versionCode = 833", contract)
            self.assertNotIn("versionCode = 832", contract)
            self.assertNotIn("8.3.746", contract)

    def test_overlay_is_idempotent_and_preserves_package_identity(self):
        gradle = self.project / "app/build.gradle.kts"
        before = gradle.read_text(encoding="utf-8")
        self.assertIn('applicationId = "com.localqbank.library"', before)
        OVERLAYS[-1].patch(self.project)
        self.assertEqual(before, gradle.read_text(encoding="utf-8"))

if __name__ == "__main__":
    unittest.main()
}{palette}_${'
    def test_variable_font_is_bundled_licensed_and_version_pinned(self):
        gradle = (self.project / "app/build.gradle.kts").read_text(encoding="utf-8")
        self.assertIn("versionCode = 833", gradle)
        self.assertIn('versionName = "8.3.747"', gradle)
        font = self.project / "app/src/main/assets/fonts/PlusJakartaSans[wght].ttf"
        license_file = self.project / "app/src/main/assets/fonts/PlusJakartaSans-OFL.txt"
        self.assertGreater(font.stat().st_size, 150_000)
        self.assertEqual(font.read_bytes()[:4], b"\x00\x01\x00\x00")
        self.assertIn("SIL OPEN FONT LICENSE", license_file.read_text(encoding="utf-8"))

    def test_existing_theme_owner_handles_views_compose_and_quiz_fonts(self):
        typography = (self.project / BASE / "RovexVisualTypography.kt").read_text(encoding="utf-8")
        engine = (self.project / BASE / "RovexThemeEngine.kt").read_text(encoding="utf-8")
        lifecycle = (self.project / BASE / "ResilienceManager.kt").read_text(encoding="utf-8")
        prefs = (self.project / BASE / "QuizUiPreferences.kt").read_text(encoding="utf-8")
        self.assertIn("Typeface.Builder(context.assets, PLUS_JAKARTA_ASSET)", typography)
        self.assertIn("setFontVariationSettings", typography)
        self.assertIn("applyTypographyOnly", engine)
        self.assertIn("RovexThemeEngine.applyTypographyOnly(activity)", lifecycle)
        self.assertIn("RovexVisualTypography.PLUS_JAKARTA", prefs)
        self.assertTrue((self.project / BASE / "RovexPixelDynamicThemeTypographyRegressionSourceTest.kt").is_file())
        self.assertTrue((self.project / "app/src/androidTest/java/com/localqbank/library/RovexPixelDynamicThemeTypographyInstrumentedTest.kt").is_file())

    def test_prominent_pixel_surfaces_are_chromatic_and_contrast_tested(self):
        style = (self.project / BASE / "RovexVisualSurfaceStyle.kt").read_text(encoding="utf-8")
        self.assertIn("fun pixelSurface(context: Context, radiusDp: Float, prominent: Boolean)", style)
        self.assertIn("if (ThemeManager.get(context) == ThemeManager.PIXEL && prominent) return pixelSurface(context, radiusDp, true)", style)
        self.assertIn("pixelSurface(context, radiusDp, true)", style)
        source_test = (self.project / "app/src/test/java/com/localqbank/library/RovexPixelDynamicThemeTypographyRegressionSourceTest.kt").read_text(encoding="utf-8")
        device_test = (self.project / "app/src/androidTest/java/com/localqbank/library/RovexPixelDynamicThemeTypographyInstrumentedTest.kt").read_text(encoding="utf-8")
        self.assertIn("prominentPixelSurfacesUseSharedChromaticMaterialOnlyWhenRequested", source_test)
        self.assertIn("prominentPixelSurfaceMaintainsOnSurfaceContrastInLightAndDarkModes", device_test)
        for contract_name in ("RovexPhase22HomeAndStudyToolsContractTest.kt", "RovexQBankExplorerAndInteractiveGraphContractTest.kt"):
            contract = (self.project / "app/src/test/java/com/localqbank/library" / contract_name).read_text(encoding="utf-8")
            self.assertIn("versionCode = 833", contract)
            self.assertNotIn("versionCode = 832", contract)
            self.assertNotIn("8.3.746", contract)

    def test_overlay_is_idempotent_and_preserves_package_identity(self):
        gradle = self.project / "app/build.gradle.kts"
        before = gradle.read_text(encoding="utf-8")
        self.assertIn('applicationId = "com.localqbank.library"', before)
        OVERLAYS[-1].patch(self.project)
        self.assertEqual(before, gradle.read_text(encoding="utf-8"))

if __name__ == "__main__":
    unittest.main()
}tone', profile)
    def test_variable_font_is_bundled_licensed_and_version_pinned(self):
        gradle = (self.project / "app/build.gradle.kts").read_text(encoding="utf-8")
        self.assertIn("versionCode = 833", gradle)
        self.assertIn('versionName = "8.3.747"', gradle)
        font = self.project / "app/src/main/assets/fonts/PlusJakartaSans[wght].ttf"
        license_file = self.project / "app/src/main/assets/fonts/PlusJakartaSans-OFL.txt"
        self.assertGreater(font.stat().st_size, 150_000)
        self.assertEqual(font.read_bytes()[:4], b"\x00\x01\x00\x00")
        self.assertIn("SIL OPEN FONT LICENSE", license_file.read_text(encoding="utf-8"))

    def test_existing_theme_owner_handles_views_compose_and_quiz_fonts(self):
        typography = (self.project / BASE / "RovexVisualTypography.kt").read_text(encoding="utf-8")
        engine = (self.project / BASE / "RovexThemeEngine.kt").read_text(encoding="utf-8")
        lifecycle = (self.project / BASE / "ResilienceManager.kt").read_text(encoding="utf-8")
        prefs = (self.project / BASE / "QuizUiPreferences.kt").read_text(encoding="utf-8")
        self.assertIn("Typeface.Builder(context.assets, PLUS_JAKARTA_ASSET)", typography)
        self.assertIn("setFontVariationSettings", typography)
        self.assertIn("applyTypographyOnly", engine)
        self.assertIn("RovexThemeEngine.applyTypographyOnly(activity)", lifecycle)
        self.assertIn("RovexVisualTypography.PLUS_JAKARTA", prefs)
        self.assertTrue((self.project / BASE / "RovexPixelDynamicThemeTypographyRegressionSourceTest.kt").is_file())
        self.assertTrue((self.project / "app/src/androidTest/java/com/localqbank/library/RovexPixelDynamicThemeTypographyInstrumentedTest.kt").is_file())

    def test_prominent_pixel_surfaces_are_chromatic_and_contrast_tested(self):
        style = (self.project / BASE / "RovexVisualSurfaceStyle.kt").read_text(encoding="utf-8")
        self.assertIn("fun pixelSurface(context: Context, radiusDp: Float, prominent: Boolean)", style)
        self.assertIn("if (ThemeManager.get(context) == ThemeManager.PIXEL && prominent) return pixelSurface(context, radiusDp, true)", style)
        self.assertIn("pixelSurface(context, radiusDp, true)", style)
        source_test = (self.project / "app/src/test/java/com/localqbank/library/RovexPixelDynamicThemeTypographyRegressionSourceTest.kt").read_text(encoding="utf-8")
        device_test = (self.project / "app/src/androidTest/java/com/localqbank/library/RovexPixelDynamicThemeTypographyInstrumentedTest.kt").read_text(encoding="utf-8")
        self.assertIn("prominentPixelSurfacesUseSharedChromaticMaterialOnlyWhenRequested", source_test)
        self.assertIn("prominentPixelSurfaceMaintainsOnSurfaceContrastInLightAndDarkModes", device_test)
        for contract_name in ("RovexPhase22HomeAndStudyToolsContractTest.kt", "RovexQBankExplorerAndInteractiveGraphContractTest.kt"):
            contract = (self.project / "app/src/test/java/com/localqbank/library" / contract_name).read_text(encoding="utf-8")
            self.assertIn("versionCode = 833", contract)
            self.assertNotIn("versionCode = 832", contract)
            self.assertNotIn("8.3.746", contract)

    def test_overlay_is_idempotent_and_preserves_package_identity(self):
        gradle = self.project / "app/build.gradle.kts"
        before = gradle.read_text(encoding="utf-8")
        self.assertIn('applicationId = "com.localqbank.library"', before)
        OVERLAYS[-1].patch(self.project)
        self.assertEqual(before, gradle.read_text(encoding="utf-8"))

if __name__ == "__main__":
    unittest.main()
