#!/usr/bin/env python3
"""Regression coverage for removing bundled theme wallpaper backgrounds."""
from __future__ import annotations
import importlib.util
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ARCHIVE = ROOT / "Rovex_v8.3.735_Material_You_Dynamic_Theme_Source.zip"
BASE = Path("app/src/main/java/com/localqbank/library")

def load(name, filename):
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
]

class ThemeWallpaperRemovalTest(unittest.TestCase):
    def setUp(self):
        self.assertTrue(ARCHIVE.is_file(), f"Missing pinned archive: {ARCHIVE}")
        self.tmp = tempfile.TemporaryDirectory(prefix="rovex-745-")
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name) / "project"
        self.root.mkdir()
        with zipfile.ZipFile(ARCHIVE) as archive:
            archive.extractall(self.root)
        for overlay in OVERLAYS:
            overlay.patch(self.root)

    def test_pixel_theme_contract_avoids_duplicate_local_theme_binding(self):
        pixel_test = (self.root / "app/src/test/java/com/localqbank/library/RovexPixelExpressiveUiRegressionSourceTest.kt").read_text(encoding="utf-8")
        self.assertNotIn('val theme=source("ThemeManager.kt")', pixel_test)
        self.assertIn('source("ThemeManager.kt").contains("val bitmap = custom ?: return base")', pixel_test)

    def test_only_explicitly_imported_user_backgrounds_can_render(self):
        theme = (self.root / BASE / "ThemeManager.kt").read_text(encoding="utf-8")
        self.assertIn("val bitmap = custom ?: return base", theme)
        self.assertIn("RovexWallpaperManager.bitmap(c, get(c))", theme)
        self.assertNotIn("RovexBundledVisualAssets", theme)
        self.assertNotIn("RovexPixelExpressiveDrawable", theme)
        self.assertNotIn("val bundled =", theme)
        self.assertFalse((self.root / BASE / "RovexBundledVisualAssets.kt").exists())
        self.assertFalse((self.root / BASE / "RovexPixelExpressiveDrawable.kt").exists())
        for name in ("rovex_wallpaper_light.jpg", "rovex_wallpaper_amoled.jpg",
                     "rovex_wallpaper_mint.jpg", "rovex_wallpaper_pandora.jpg"):
            self.assertFalse((self.root / "app/src/main/res/drawable-nodpi" / name).exists())
        manifest = self.root / "app/src/main/assets/rovex/RovexVisualAssetManifest.json"
        if manifest.exists():
            import json
            data = json.loads(manifest.read_text(encoding="utf-8"))
            self.assertFalse(any(item.get("type") == "wallpaper" for item in data.get("assets", [])))

    def test_bundled_wallpaper_decode_is_not_started_at_application_boot(self):
        resilience = (self.root / BASE / "ResilienceManager.kt").read_text(encoding="utf-8")
        self.assertNotIn("RovexBundledVisualAssets.preload", resilience)

    def test_settings_explains_clean_theme_background_and_custom_opt_in(self):
        settings = (self.root / BASE / "SettingsScreen.kt").read_text(encoding="utf-8")
        self.assertIn("Custom background images", settings)
        self.assertIn("No custom image active; using clean theme colours", settings)
        self.assertIn("RovexWallpaperManager.isEnabled", settings)
        self.assertIn("clearRovexWallpaper", settings)
        self.assertNotIn("Controls moving theme wallpapers", settings)
        self.assertNotIn("Animated wallpaper is independent", settings)
        self.assertIn("Background motion is independent of the surface style", settings)

    def test_overlay_chain_is_idempotent(self):
        before = {
            str(p.relative_to(self.root)): p.read_bytes()
            for p in self.root.rglob("*") if p.is_file()
        }
        OVERLAYS[-1].patch(self.root)
        after = {
            str(p.relative_to(self.root)): p.read_bytes()
            for p in self.root.rglob("*") if p.is_file()
        }
        self.assertEqual(before, after)

if __name__ == "__main__":
    unittest.main(verbosity=2)
