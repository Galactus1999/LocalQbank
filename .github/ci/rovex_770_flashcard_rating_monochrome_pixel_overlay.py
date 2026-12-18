#!/usr/bin/env python3
"""Phase 770: restore SRS controls after successful review; monochrome G-ONE Pixel treatment."""
from pathlib import Path
import json
import sys

BASE = Path("app/src/main/java/com/localqbank/library")
TEST = Path("app/src/test/java/com/localqbank/library")
ASSET = Path("app/src/main/res/raw/rovex_gone_cube_panels.json")

def once(path: Path, old: str, new: str, label: str) -> None:
    source = path.read_text(encoding="utf-8")
    if new in source:
        return
    if source.count(old) != 1:
        raise SystemExit(f"FATAL Phase 770 {label}: expected one anchor, found {source.count(old)}")
    path.write_text(source.replace(old, new, 1), encoding="utf-8")

def region(path: Path, start: str, end: str, replacement: str, label: str) -> None:
    source = path.read_text(encoding="utf-8")
    if replacement.strip() in source:
        return
    if source.count(start) != 1 or source.count(end) != 1:
        raise SystemExit(f"FATAL Phase 770 {label}: ambiguous region")
    a = source.index(start)
    b = source.index(end, a + len(start))
    if b <= a:
        raise SystemExit(f"FATAL Phase 770 {label}: invalid region")
    path.write_text(source[:a] + replacement + source[b:], encoding="utf-8")

def rgba(hex_color: str):
    value = hex_color.lstrip("#")
    return [int(value[i:i+2], 16) / 255.0 for i in (0, 2, 4)] + [1.0]

def recolor_animation(path: Path) -> None:
    data = json.loads(path.read_text(encoding="utf-8"))
    shades = {
        "Right side fill": "#8F0D20",
        "Top face fill": "#FF6876",
        "Front face fill": "#FF263A",
    }
    changed = 0
    def visit(value):
        nonlocal changed
        if isinstance(value, dict):
            if value.get("ty") == "fl" and isinstance(value.get("nm"), str) and value["nm"] in shades:
                value.setdefault("c", {})["k"] = rgba(shades[value["nm"]])
                changed += 1
            for child in value.values():
                visit(child)
        elif isinstance(value, list):
            for child in value:
                visit(child)
    visit(data)
    if changed < 3:
        raise SystemExit(f"FATAL Phase 770 expected cube face fills, recolored {changed}")
    path.write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")

def patch(root: Path) -> None:
    root = root.resolve()
    gradle = root / "app/build.gradle.kts"
    g = gradle.read_text(encoding="utf-8")
    if 'versionCode = 843' in g and 'versionName = "8.3.757"' in g:
        g = g.replace("versionCode = 843", "versionCode = 844", 1).replace('versionName = "8.3.757"', 'versionName = "8.3.758"', 1)
        gradle.write_text(g, encoding="utf-8")
    elif 'versionCode = 844' not in g or 'versionName = "8.3.758"' not in g:
        raise SystemExit("FATAL Phase 770 expected v8.3.757/code843")

    for name in ("RovexPhase22HomeAndStudyToolsContractTest.kt", "RovexQBankExplorerAndInteractiveGraphContractTest.kt"):
        p = root / TEST / name
        s = p.read_text(encoding="utf-8")
        if "versionCode = 844" not in s:
            if s.count("versionCode = 843") != 1 or s.count("8.3.757") != 1:
                raise SystemExit(f"FATAL Phase 770 stale version contract: {name}")
            p.write_text(s.replace("versionCode = 843", "versionCode = 844", 1).replace("8.3.757", "8.3.758", 1), encoding="utf-8")

    # Root cause: Phase 767 disables all rating-row children while a review is in flight.
    # The Phase 768 successful-card publication only re-enabled bookmark/mark controls.
    # Thus the first successful rating permanently disabled Again/Hard/Good/Easy.
    activity = root / BASE / "FlashcardStudyActivity.kt"
    once(activity,
         "        bookmark.isEnabled=true;mark.isEnabled=true\n        updateModeLabel();savePosition()}",
         "        bookmark.isEnabled=true;mark.isEnabled=true\n        setRatingControlsEnabled(true)\n        updateModeLabel();savePosition()}",
         "re-enable SRS controls after successful card publication")

    # A single saturated crimson accent on neutral AMOLED surfaces; retain semantic
    # success/warning/error colours for status meaning, not decorative panel colouring.
    palette = root / BASE / "RovexPremiumPalette.kt"
    pixel = '''    /** G-ONE Pixel: monochrome crimson light over neutral cinematic surfaces. */
    private fun pixel(d: Boolean) = if (!d) roles(
        bg = rgb(247,248,250), surface = rgb(255,255,255), container = rgb(239,240,243), elevated = rgb(255,255,255),
        primary = rgb(196,0,30), onPrimary = Color.WHITE, primaryContainer = rgb(255,225,230), onPrimaryContainer = rgb(92,0,14),
        secondary = rgb(196,0,30), tertiary = rgb(196,0,30), onSurface = rgb(20,21,25), onVariant = rgb(65,67,75),
        outline = rgb(174,176,184), outlineStrong = rgb(108,110,120),
        success = rgb(31,130,75), onSuccess = Color.WHITE, successContainer = rgb(220,255,232), onSuccessContainer = rgb(15,86,46),
        error = rgb(186,26,26), onError = Color.WHITE, errorContainer = rgb(255,224,220), onErrorContainer = rgb(116,12,12),
        warning = rgb(142,91,0), onWarning = Color.WHITE, warningContainer = rgb(255,241,207), onWarningContainer = rgb(89,57,0),
        info = rgb(196,0,30), infoContainer = rgb(255,225,230), selected = rgb(255,225,230),
        nav = rgb(248,249,251), navSelected = rgb(255,225,230), navOn = rgb(92,0,14)
    ) else roles(
        bg = rgb(4,5,8), surface = rgb(10,11,15), container = rgb(17,18,23), elevated = rgb(25,26,32),
        primary = rgb(255,38,58), onPrimary = Color.WHITE, primaryContainer = rgb(67,8,17), onPrimaryContainer = rgb(255,220,224),
        secondary = rgb(255,38,58), tertiary = rgb(255,38,58), onSurface = rgb(247,247,249), onVariant = rgb(190,190,198),
        outline = rgb(76,38,44), outlineStrong = rgb(126,55,64),
        success = rgb(88,230,151), onSuccess = Color.BLACK, successContainer = rgb(18,65,42), onSuccessContainer = rgb(208,255,224),
        error = rgb(255,107,107), onError = Color.BLACK, errorContainer = rgb(88,18,24), onErrorContainer = rgb(255,224,220),
        warning = rgb(255,196,74), onWarning = Color.BLACK, warningContainer = rgb(78,55,10), onWarningContainer = rgb(255,236,190),
        info = rgb(255,38,58), infoContainer = rgb(67,8,17), selected = rgb(67,8,17),
        nav = rgb(7,8,11), navSelected = rgb(67,8,17), navOn = rgb(255,220,224)
    )

'''
    region(palette, "    private fun pixel(d: Boolean) = if (!d) roles(", "    private fun clinical(d: Boolean)", pixel, "Pixel palette")

    surfaces = root / BASE / "RovexVisualSurfaceStyle.kt"
    once(surfaces,
         '''        if (ThemeManager.get(context) == ThemeManager.PIXEL) {
            val pixelAccents = intArrayOf(Color.rgb(0,217,245),Color.rgb(190,107,255),Color.rgb(125,255,101),
                Color.rgb(166,247,255))
            return pixelAccents[((variant % pixelAccents.size) + pixelAccents.size) % pixelAccents.size]
        }''',
         '''        if (ThemeManager.get(context) == ThemeManager.PIXEL) return Color.rgb(255,38,58)''',
         "single Pixel panel accent")

    profile = root / BASE / "RovexThemeProfile.kt"
    once(profile, "0xFFFF1717.toInt(), 0xFFFFE900.toInt()", "0xFFFF263A.toInt(), 0xFFFF263A.toInt()", "theme profile accent pair")

    recolor_animation(root / ASSET)

    # Keep existing source contracts aligned with the actual monochrome Pixel palette.
    exp = root / TEST / "RovexPixelExpressiveUiRegressionSourceTest.kt"
    s = exp.read_text(encoding="utf-8")
    replacements = (
        ("primary = rgb(0,105,125)", "primary = rgb(255,38,58)"),
        ("secondary = rgb(116,65,194)", "secondary = rgb(255,38,58)"),
        ("tertiary = rgb(83,137,38)", "tertiary = rgb(255,38,58)"),
        ("bg = rgb(5,8,14)", "bg = rgb(4,5,8)"),
    )
    for old, new in replacements:
        if new not in s:
            if s.count(old) != 1:
                raise SystemExit(f"FATAL Phase 770 test contract mismatch: {old}")
            s = s.replace(old, new, 1)
    exp.write_text(s, encoding="utf-8")

    profile_test = root / TEST / "RovexThemeProfileTest.kt"
    s = profile_test.read_text(encoding="utf-8")
    for old, new in (
        ("assertEquals(0xFF00697D.toInt(), pixel.primary)", "assertEquals(0xFFFF263A.toInt(), pixel.primary)"),
        ("assertEquals(0xFF7441C2.toInt(), pixel.secondary)", "assertEquals(0xFFFF263A.toInt(), pixel.secondary)"),
    ):
        if new not in s:
            if s.count(old) != 1:
                raise SystemExit(f"FATAL Phase 770 theme profile contract mismatch: {old}")
            s = s.replace(old, new, 1)
    profile_test.write_text(s, encoding="utf-8")

    cube_test = root / TEST / "RovexGonePixelCubeThemeRegressionTest.kt"
    s = cube_test.read_text(encoding="utf-8")
    old = 'listOf("rgb(0,105,125)","rgb(0,217,245)","rgb(116,65,194)","rgb(125,255,101)","rgb(31,130,75)")'
    new = 'listOf("rgb(255,38,58)","rgb(31,130,75)")'
    if new not in s:
        if s.count(old) != 1:
            raise SystemExit("FATAL Phase 770 G-ONE palette contract mismatch")
        s = s.replace(old, new, 1)
    cube_test.write_text(s, encoding="utf-8")

    regression = root / TEST / "RovexPhase770FlashcardPixelRegressionTest.kt"
    test = '''package com.localqbank.library
import java.io.File
import org.junit.Assert.assertTrue
import org.junit.Test
class RovexPhase770FlashcardPixelRegressionTest {
    private fun source(name: String) = File("src/main/java/com/localqbank/library/$name").readText()
    @Test fun ratingControlsAreRestoredAfterTheNextCardIsPublished() {
        val a = source("FlashcardStudyActivity.kt")
        assertTrue(a.contains("setRatingControlsEnabled(false)"))
        val publish = a.substringAfter("bookmark.isEnabled=true;mark.isEnabled=true")
            .substringBefore("updateModeLabel();savePosition()}")
        assertTrue(publish.contains("setRatingControlsEnabled(true)"))
        assertTrue(a.contains("if (ratingInFlight || cardActionInFlight) return"))
    }
    @Test fun pixelUsesOneSaturatedAccentFamily() {
        val p = source("RovexPremiumPalette.kt")
        assertTrue(p.contains("primary = rgb(255,38,58)"))
        assertTrue(p.contains("secondary = rgb(255,38,58), tertiary = rgb(255,38,58)"))
        val s = source("RovexVisualSurfaceStyle.kt")
        assertTrue(s.contains("return Color.rgb(255,38,58)"))
        val asset = File("src/main/res/raw/rovex_gone_cube_panels.json").readText()
        assertTrue(asset.contains("Rovex G-ONE Cube Panels"))
        assertTrue(asset.contains("1,0.14901960784313725,0.22745098039215686,1"))
    }
}
'''
    if regression.exists():
        if regression.read_text(encoding="utf-8") != test:
            raise SystemExit("FATAL Phase 770 regression test collision")
    else:
        regression.write_text(test, encoding="utf-8")

    print("PASS Phase 770: SRS rating controls recover after each successful review; Pixel panels use monochrome crimson.")

if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: phase770 <project-root>")
    patch(Path(sys.argv[1]))
