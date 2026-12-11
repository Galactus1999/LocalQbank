#!/usr/bin/env python3
"""Remove bundled theme wallpaper layers while retaining explicitly imported user images."""
from pathlib import Path
import json
import sys

BASE = Path("app/src/main/java/com/localqbank/library")

def once(path: Path, old: str, new: str, label: str):
    source = path.read_text(encoding="utf-8")
    count = source.count(old)
    if count == 0 and new in source:
        return
    if count != 1:
        raise SystemExit(f"FATAL {label}: expected exactly one anchor, found {count}")
    path.write_text(source.replace(old, new, 1), encoding="utf-8")

def replace_one_of(path: Path, old_values: tuple[str, ...], new: str, label: str):
    source = path.read_text(encoding="utf-8")
    if source.count(new) == 1 and all(source.count(old) == 0 for old in old_values):
        return
    matches = [old for old in old_values if source.count(old) == 1]
    if len(matches) != 1 or any(source.count(old) > 1 for old in old_values):
        counts = [source.count(old) for old in old_values]
        raise SystemExit(f"FATAL {label}: expected exactly one known source version; counts={counts}, new={source.count(new)}")
    path.write_text(source.replace(matches[0], new, 1), encoding="utf-8")

def patch(root: Path):
    theme = root / BASE / "ThemeManager.kt"
    old = """        // Do not flash a bundled default while the user's selected wallpaper is loading.
        // Light and Pixel intentionally use clean theme gradients; the bundled artwork in these
        // palettes was rejected for visual clutter. Explicit user wallpapers remain supported.
        val selectedTheme = get(c)
        val bundled = if (!customSelected && selectedTheme != LIGHT && selectedTheme != PIXEL)
            RovexBundledVisualAssets.bitmapIfReady(c, selectedTheme) else null
        if (selectedTheme == PIXEL && custom == null && bundled == null) {
            return LayerDrawable(arrayOf(base, RovexPixelExpressiveDrawable(c)))
        }
        val bitmap = custom ?: bundled ?: return base
"""
    new = """        // Theme defaults are clean semantic gradients. Only an image explicitly imported
        // by the user is allowed to add a bitmap layer over the theme background.
        val bitmap = custom ?: return base
"""
    once(theme, old, new, "remove Pixel decorative wallpaper and bundled wallpaper fallback")

    resilience = root / BASE / "ResilienceManager.kt"
    once(resilience,
         "        runCatching { RovexBundledVisualAssets.preload(this) }\n",
         "",
         "remove bundled wallpaper startup preload")

    settings = root / BASE / "SettingsScreen.kt"
    once(settings,
         'category("Background wallpaper","Choose a local image from Gallery, or remove the current wallpaper"',
         'category("Custom background image","Import an optional local image, or clear it to use clean theme colours"',
         "custom background settings label")
    once(settings,
         'contentDescription="Theme wallpapers. Choose a theme and import its wallpaper. The original stays on this device; nothing is uploaded."',
         'contentDescription="Optional custom background images. Choose a theme, import a local image, or remove it to restore the clean theme background."',
         "custom background dialog accessibility description")
    once(settings,
         'text="Theme wallpapers"',
         'text="Custom background images"',
         "custom background dialog title")
    once(settings,
         'text="Wallpaper target"',
         'text="Theme target"',
         "custom background target label")
    once(settings,
         'else "Built-in background for "+labels[i]+". "',
         'else "No custom image active; using clean theme colours for "+labels[i]+". "',
         "remove built-in wallpaper status claim")
    once(settings,
         "Controls moving theme wallpapers and flowing Home background/card layers. Turning this off keeps the selected theme colours and tap feedback, but stops live background motion.",
         "Controls flowing Home card layers and theme-adaptive motion accents. Turning this off keeps the selected theme colours and tap feedback, but stops live motion.",
         "clarify live motion is not a theme wallpaper")
    once(settings,
         "Animated wallpaper is independent of the surface style. Turn it off to keep the wallpaper still; Android animation accessibility settings are respected.",
         "Background motion is independent of the surface style. Turn it off to keep the theme background still; Android animation accessibility settings are respected.",
         "clarify motion settings copy")

    bundled = root / BASE / "RovexBundledVisualAssets.kt"
    if bundled.exists():
        bundled.unlink()
    drawable_dir = root / "app/src/main/res/drawable-nodpi"
    for name in ("rovex_wallpaper_light.jpg", "rovex_wallpaper_amoled.jpg",
                 "rovex_wallpaper_mint.jpg", "rovex_wallpaper_pandora.jpg"):
        asset = drawable_dir / name
        if asset.exists():
            asset.unlink()

    pixel_drawable = root / BASE / "RovexPixelExpressiveDrawable.kt"
    if pixel_drawable.exists():
        pixel_drawable.unlink()

    manifest = root / "app/src/main/assets/rovex/RovexVisualAssetManifest.json"
    if manifest.exists():
        data = json.loads(manifest.read_text(encoding="utf-8"))
        assets = data.get("assets", [])
        data["assets"] = [item for item in assets if item.get("type") != "wallpaper"]
        policy = data.setdefault("qualityPolicy", {})
        policy["decodePolicy"] = "optional user-imported image only; theme defaults use semantic gradients"
        data["generatedBy"] = "Rovex clean theme backgrounds; bundled wallpaper defaults removed"
        manifest.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")

    # Keep source-level regression contracts aligned with the deliberate clean-background policy
    # and the Pixel/quiz/Home transformations applied earlier in this same overlay chain.
    tests = root / "app/src/test/java/com/localqbank/library"
    once(tests / "RovexLivingGlassRegressionSourceTest.kt",
         'assertTrue(home.contains("interactiveGlass(a,18f,true)"))',
         'assertTrue(home.contains("homeInteractiveSurface(a,18f,false)"))',
         "Home interactive surface contract")
    once(tests / "RovexPhase21AdaptiveUiContractTest.kt",
         '''        assertTrue(quizLayout.contains("RovexVisualSurfaceStyle.glass(context, 17f, true)"))
        assertTrue(quizLayout.contains("RovexVisualSurfaceStyle.glass(context,20f,true)"))''',
         '''        val normalizedQuizLayout = quizLayout.replace(Regex("\\\\s+"), "")
        assertTrue(normalizedQuizLayout.contains("RovexVisualSurfaceStyle.glass(context,24f,true)"))
        assertTrue(normalizedQuizLayout.contains("RovexVisualSurfaceStyle.glass(context,20f,true)"))''',
         "quiz conditional Pixel/default footer capsule contract")
    replace_one_of(
        tests / "RovexPhase22HomeAndStudyToolsContractTest.kt",
        ('assertTrue(gradle.contains("versionCode = 819"))',
         'assertTrue(gradle.contains("versionCode = 821"))'),
        'assertTrue(gradle.contains("versionCode = 822"))',
        "version code contract")
    replace_one_of(
        tests / "RovexPhase22HomeAndStudyToolsContractTest.kt",
        (r'assertTrue(gradle.contains("versionName = \"8.3.733\""))',
         r'assertTrue(gradle.contains("versionName = \"8.3.735\""))'),
        r'assertTrue(gradle.contains("versionName = \"8.3.736\""))',
        "version name contract")

    pixel_test = tests / "RovexPixelExpressiveUiRegressionSourceTest.kt"
    pixel_source = pixel_test.read_text(encoding="utf-8")
    old_pixel_test = ''' @Test fun pixelPaletteIsChromaticAndHasGeometry(){
  val p=source("RovexPremiumPalette.kt");assertTrue(p.contains("tertiary = rgb(218,88,76)"));assertTrue(p.contains("tertiary = rgb(255,153,132)"));assertTrue(p.contains("bg = rgb(15,27,48)"))
  val d=source("RovexPixelExpressiveDrawable.kt");assertTrue(d.contains("canvas.drawOval"));assertTrue(d.contains("canvas.drawRoundRect"));assertTrue(d.contains("canvas.drawPath"))
 }
'''
    new_pixel_test = ''' @Test fun pixelPaletteIsChromaticAndThemeBackgroundRemainsClean(){
  val p=source("RovexPremiumPalette.kt");assertTrue(p.contains("tertiary = rgb(218,88,76)"));assertTrue(p.contains("tertiary = rgb(255,153,132)"));assertTrue(p.contains("bg = rgb(15,27,48)"))
  assertTrue(source("ThemeManager.kt").contains("val bitmap = custom ?: return base"));assertFalse(source("ThemeManager.kt").contains("RovexPixelExpressiveDrawable"));assertFalse(source("ThemeManager.kt").contains("RovexBundledVisualAssets"))
 }
'''
    once(pixel_test, old_pixel_test, new_pixel_test, "Pixel clean-background contract")
    generated_pixel_test = pixel_test.read_text(encoding="utf-8")
    if 'val theme=source("ThemeManager.kt")' in generated_pixel_test:
        raise SystemExit("FATAL duplicate-prone local theme binding remains in Pixel regression test")
    once(tests / "RovexThemeProfileTest.kt",
         "assertEquals(0xFF1A73E8.toInt(), pixel.primary)",
         "assertEquals(0xFF2368EB.toInt(), pixel.primary)",
         "Pixel primary palette contract")
    once(tests / "RovexThemeProfileTest.kt",
         "assertEquals(0xFF137C8B.toInt(), pixel.secondary)",
         "assertEquals(0xFF008B91.toInt(), pixel.secondary)",
         "Pixel secondary palette contract")

    final_theme = theme.read_text(encoding="utf-8")
    if "RovexBundledVisualAssets" in final_theme or "RovexPixelExpressiveDrawable" in final_theme:
        raise SystemExit("FATAL theme manager still references a default wallpaper renderer")
    if "val bitmap = custom ?: return base" not in final_theme:
        raise SystemExit("FATAL user-selected wallpaper fallback contract missing")
    if "RovexWallpaperManager.bitmap(c, get(c))" not in final_theme:
        raise SystemExit("FATAL custom wallpaper path was unexpectedly removed")
    print("PASS: theme defaults use clean gradients; bundled wallpaper assets/preload removed; imported user images remain opt-in")

if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: overlay.py PROJECT_DIR")
    patch(Path(sys.argv[1]).resolve())
