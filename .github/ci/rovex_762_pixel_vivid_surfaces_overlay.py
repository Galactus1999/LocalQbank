#!/usr/bin/env python3
"""Bold, high-chroma Pixel panels for the pinned v8.3.735 source chain."""
from pathlib import Path
import sys

BASE = Path("app/src/main/java/com/localqbank/library")
MARKER = "ROVEX_PIXEL_VIVID_SURFACES_V762"


def replace_between(path: Path, start_marker: str, end_marker: str, replacement: str, label: str) -> None:
    source = path.read_text(encoding="utf-8")
    start = source.find(start_marker)
    if start < 0:
        if MARKER in source:
            return
        raise SystemExit(f"FATAL {label}: start marker missing")
    end = source.find(end_marker, start + len(start_marker))
    if end < 0:
        raise SystemExit(f"FATAL {label}: end marker missing")
    path.write_text(source[:start] + replacement + source[end:], encoding="utf-8")


def replace_once(path: Path, old: str, new: str, label: str) -> None:
    source = path.read_text(encoding="utf-8")
    count = source.count(old)
    if count == 0 and new in source:
        return
    if count != 1:
        raise SystemExit(f"FATAL {label}: expected exactly one anchor, found {count}")
    path.write_text(source.replace(old, new, 1), encoding="utf-8")


def patch(root: Path) -> None:
    surfaces = root / BASE / "RovexVisualSurfaceStyle.kt"
    home = root / BASE / "RovexHomeRevolution.kt"
    if not surfaces.is_file() or not home.is_file():
        raise SystemExit("FATAL Pixel surface owner or Home renderer missing")

    current = surfaces.read_text(encoding="utf-8")
    if MARKER in current:
        if "pixelVividPanelIntensity" not in current or "pixelAccentPalette" not in current:
            raise SystemExit("FATAL partial v762 Pixel surface transformation")
        print("PASS: v762 bold Pixel surfaces already applied")
        return

    pixel_surface = '''    /** ROVEX_PIXEL_VIVID_SURFACES_V762: chromatic material, not glass or grey. */
    fun pixelVividPanelIntensity(prominent: Boolean): Float = if (prominent) .25f else .18f

    fun pixelSurface(context: Context, radiusDp: Float, prominent: Boolean): Drawable {
        val roles = ThemeManager.colorRoles(context)
        val dark = ThemeManager.isDark(context)
        val density = context.resources.displayMetrics.density
        val radius = radiusPx(context, radiusDp)
        val amount = pixelVividPanelIntensity(prominent)
        fun mix(from: Int, to: Int, fraction: Float): Int {
            val t = fraction.coerceIn(0f, 1f)
            fun channel(shift: Int): Int {
                val a = (from ushr shift) and 255
                val b = (to ushr shift) and 255
                return (a + (b - a) * t).toInt().coerceIn(0, 255)
            }
            return android.graphics.Color.rgb(channel(16), channel(8), channel(0))
        }
        val base = GradientDrawable(
            GradientDrawable.Orientation.TL_BR,
            intArrayOf(
                mix(roles.surfaceContainer, roles.primary, amount),
                mix(roles.surfaceElevated, roles.secondary, amount * .88f),
                mix(roles.surface, roles.tertiary, amount * .72f)
            )
        ).apply {
            cornerRadius = radius
            setStroke((density * if (prominent) 1.45f else 1.15f).toInt().coerceAtLeast(1),
                mix(roles.primary, roles.tertiary, .42f))
        }
        val wash = GradientDrawable(
            GradientDrawable.Orientation.TL_BR,
            intArrayOf(
                alphaColor(roles.primary, if (prominent) 70 else 54),
                alphaColor(roles.secondary, if (prominent) 56 else 42),
                alphaColor(roles.tertiary, if (prominent) 44 else 32),
                Color.TRANSPARENT
            )
        ).apply { cornerRadius = radius }
        val layers = LayerDrawable(arrayOf(base, wash))
        layers.setLayerInset(1, (density * 1.2f).toInt(), (density * 1.2f).toInt(),
            (density * 1.2f).toInt(), (density * 1.2f).toInt())
        return layers
    }

'''
    replace_between(
        surfaces,
        "    fun pixelSurface(context: Context, radiusDp: Float, prominent: Boolean): Drawable {",
        "    fun glass(context: Context, radiusDp: Float, prominent: Boolean",
        pixel_surface,
        "shared Pixel material"
    )

    route = "        if (ThemeManager.get(context) == ThemeManager.PIXEL) return pixelSurface(context, radiusDp, prominent)"
    surface_source = surfaces.read_text(encoding="utf-8")
    if route not in surface_source:
        replace_once(
            surfaces,
            "        if (ThemeManager.get(context) == ThemeManager.PIXEL && prominent) return pixelSurface(context, radiusDp, true)",
            route,
            "route every Pixel glass caller through vivid material"
        )
    elif surface_source.count(route) != 1:
        raise SystemExit("FATAL ambiguous Pixel glass route")

    accents = '''    /** A high-energy Pixel-only accent wheel; other themes retain their existing palette. */
    fun dashboardAccent(context: Context, variant: Int): Int {
        val pixelAccentPalette = intArrayOf(
            Color.rgb(52, 112, 255),   // electric blue
            Color.rgb(0, 202, 190),    // vivid turquoise
            Color.rgb(255, 58, 132),   // hot pink
            Color.rgb(157, 76, 255),   // ultraviolet
            Color.rgb(255, 139, 30),   // tangerine
            Color.rgb(176, 224, 52),   // acid lime
            Color.rgb(0, 183, 255),    // laser cyan
            Color.rgb(255, 74, 213)    // neon magenta
        )
        val index = ((variant % pixelAccentPalette.size) + pixelAccentPalette.size) % pixelAccentPalette.size
        if (ThemeManager.get(context) == ThemeManager.PIXEL) return pixelAccentPalette[index]
        val accents = intArrayOf(
            Color.rgb(72, 132, 255), Color.rgb(20, 178, 164), Color.rgb(255, 112, 132),
            Color.rgb(160, 122, 245), Color.rgb(111, 190, 112), Color.rgb(255, 180, 66)
        )
        return accents[((variant % accents.size) + accents.size) % accents.size]
    }

'''
    replace_between(
        surfaces,
        "    fun dashboardAccent(context: Context, variant: Int): Int {",
        "    private fun dashboardPanel(context: Context, radiusDp: Float, variant: Int, feature: Boolean): Drawable {",
        accents,
        "Pixel accent wheel"
    )

    dashboard = '''    private fun dashboardPanel(context: Context, radiusDp: Float, variant: Int, feature: Boolean): Drawable {
        val density = context.resources.displayMetrics.density
        val radius = radiusPx(context, radiusDp)
        val roles = ThemeManager.colorRoles(context)
        val pixel = ThemeManager.get(context) == ThemeManager.PIXEL
        val accent = dashboardAccent(context, variant)
        val secondaryAccent = if (pixel) roles.secondary else accent
        val tertiaryAccent = if (pixel) roles.tertiary else accent
        val dark = ThemeManager.isDark(context)
        val base: Drawable = if (!pixel) {
            glass(context, radiusDp, true)
        } else {
            pixelSurface(context, radiusDp, true)
        }
        val alpha = when {
            feature && dark -> if (pixel) 132 else 76
            feature -> if (pixel) 116 else 54
            dark -> if (pixel) 108 else 54
            else -> if (pixel) 96 else 36
        }
        val wash = GradientDrawable(GradientDrawable.Orientation.TL_BR, intArrayOf(
            Color.argb(alpha, Color.red(accent), Color.green(accent), Color.blue(accent)),
            Color.argb(alpha * 3 / 4, Color.red(secondaryAccent), Color.green(secondaryAccent), Color.blue(secondaryAccent)),
            Color.argb(alpha / 2, Color.red(tertiaryAccent), Color.green(tertiaryAccent), Color.blue(tertiaryAccent)),
            Color.TRANSPARENT
        )).apply { cornerRadius = radius }
        val rimAlpha = if (pixel) { if (dark) 190 else 172 } else { if (dark) 112 else 82 }
        val rim = GradientDrawable().apply {
            setColor(Color.TRANSPARENT)
            cornerRadius = radius
            setStroke((density * if (feature) 1.55f else 1.2f).toInt().coerceAtLeast(1),
                Color.argb(rimAlpha, Color.red(accent), Color.green(accent), Color.blue(accent)))
        }
        return LayerDrawable(arrayOf(base, wash, rim))
    }

'''
    replace_between(
        surfaces,
        "    private fun dashboardPanel(context: Context, radiusDp: Float, variant: Int, feature: Boolean): Drawable {",
        "    fun homePanel(context: Context, radiusDp: Float, variant: Int = 0): Drawable =",
        dashboard,
        "high-chroma dashboard panel renderer"
    )

    # Keep Home feature tiles on the same per-tile accent wheel instead of the old one-colour shortcut.
    surface_source = surfaces.read_text(encoding="utf-8")
    feature_start = surface_source.find("    fun homeFeature(context: Context, radiusDp: Float, variant: Int): Drawable {")
    feature_end = surface_source.find("    fun apply(", feature_start + 10)
    if feature_start < 0 or feature_end < 0:
        raise SystemExit("FATAL Home feature renderer boundaries changed")
    feature_body = surface_source[feature_start:feature_end]
    old_shortcut = "        if (ThemeManager.get(context) == ThemeManager.PIXEL) return pixelSurface(context, radiusDp, true)"
    if old_shortcut in feature_body:
        feature_body = feature_body.replace(old_shortcut, "", 1)
        surfaces.write_text(surface_source[:feature_start] + feature_body + surface_source[feature_end:], encoding="utf-8")
    elif "dashboardPanel(context, radiusDp, variant, true)" not in feature_body:
        raise SystemExit("FATAL Home feature tile is neither original nor fully routed")

    # Update the v759 source contract: ordinary Pixel panels are now chromatic too.
    legacy_contract = root / "app/src/test/java/com/localqbank/library/RovexPixelDynamicThemeTypographyRegressionSourceTest.kt"
    legacy_source = legacy_contract.read_text(encoding="utf-8")
    # Phase 761 legitimately edits earlier methods in this asset, so matching the
    # entire legacy method body is brittle. Replace this method by stable Kotlin
    # declaration boundaries and verify the resulting contract exactly.
    method_start = '    @Test fun prominentPixelSurfacesUseSharedChromaticMaterialOnlyWhenRequested() {'
    new_method_start = '    @Test fun allPixelSurfacesUseBoldChromaticMaterial() {'
    new_contract = '''    @Test fun allPixelSurfacesUseBoldChromaticMaterial() {
        val surfaces = source("RovexVisualSurfaceStyle.kt")
        assertTrue(surfaces.contains("fun pixelVividPanelIntensity(prominent: Boolean)"))
        assertTrue(surfaces.contains("pixelVividPanelIntensity(prominent)"))
        assertTrue(surfaces.contains("mix(roles.surfaceContainer, roles.primary, amount)"))
        assertTrue(surfaces.contains("alphaColor(roles.primary, if (prominent) 70 else 54)"))
        assertTrue(surfaces.contains("alphaColor(roles.secondary, if (prominent) 56 else 42)"))
        assertTrue(surfaces.contains("alphaColor(roles.tertiary, if (prominent) 44 else 32)"))
        assertTrue(!surfaces.contains("if (!prominent) return base"))
        assertTrue(surfaces.contains("val layers = LayerDrawable(arrayOf(base, wash))"))
        assertTrue(surfaces.contains("layers.setLayerInset(1,"))
        assertTrue(surfaces.contains("return layers"))
    }
'''
    method_index = legacy_source.find(method_start)
    if method_index >= 0:
        end_index = legacy_source.find("\n    @Test", method_index + len(method_start))
        if end_index < 0:
            end_index = legacy_source.rfind("\n}")
        if end_index < 0:
            raise SystemExit("FATAL Pixel material regression method end boundary missing")
        legacy_source = legacy_source[:method_index] + new_contract + "\n" + legacy_source[end_index:]
    elif new_method_start in legacy_source:
        current_index = legacy_source.find(new_method_start)
        end_index = legacy_source.find("\n    @Test", current_index + len(new_method_start))
        if end_index < 0:
            end_index = legacy_source.rfind("\n}")
        if end_index < 0:
            raise SystemExit("FATAL updated Pixel material regression method end boundary missing")
        current_contract = legacy_source[current_index:end_index].rstrip()
        if current_contract != new_contract.rstrip():
            raise SystemExit("FATAL updated Pixel material regression contract drifted")
    else:
        raise SystemExit("FATAL Pixel material regression method declaration missing")
    legacy_contract.write_text(legacy_source, encoding="utf-8")

    device_test = root / "app/src/androidTest/java/com/localqbank/library/RovexPixelDynamicThemeTypographyInstrumentedTest.kt"
    device_source = device_test.read_text(encoding="utf-8")
    old_ordinary = '''                val ordinary = RovexVisualSurfaceStyle.pixelSurface(modeContext, 24f, false)
                assertTrue("Ordinary Pixel surface must remain a single neutral fill", ordinary is GradientDrawable)
                assertFalse(ordinary is LayerDrawable)
'''
    new_ordinary = '''                val ordinary = RovexVisualSurfaceStyle.pixelSurface(modeContext, 24f, false)
                assertTrue("Ordinary Pixel panels must also use chromatic material", ordinary is LayerDrawable)
'''
    if old_ordinary in device_source:
        device_source = device_source.replace(old_ordinary, new_ordinary, 1)
        device_source = device_source.replace("import android.graphics.drawable.GradientDrawable\\n", "")
        device_source = device_source.replace("import org.junit.Assert.assertFalse\\n", "")
    elif new_ordinary not in device_source:
        raise SystemExit("FATAL ordinary Pixel instrumentation contract changed")
    device_test.write_text(device_source, encoding="utf-8")

    # Make the visual intent explicit in the Home source contract; no screen-specific renderer is added.
    source_test = root / "app/src/test/java/com/localqbank/library/RovexPixelColorIntensityRegressionTest.kt"
    source_test.parent.mkdir(parents=True, exist_ok=True)
    source_test.write_text('''package com.localqbank.library

import java.io.File
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class RovexPixelColorIntensityRegressionTest {
    private fun source(name: String): String {
        val roots = listOf(
            File("app/src/main/java/com/localqbank/library"),
            File("src/main/java/com/localqbank/library")
        )
        val file = roots.map { File(it, name) }.firstOrNull { it.isFile }
        assertTrue("Missing source: $name", file != null)
        return file!!.readText()
    }

    @Test fun everyPixelGlassSurfaceUsesTheDedicatedVividMaterial() {
        val surfaces = source("RovexVisualSurfaceStyle.kt")
        assertTrue(surfaces.contains("ROVEX_PIXEL_VIVID_SURFACES_V762"))
        assertTrue(surfaces.contains("if (ThemeManager.get(context) == ThemeManager.PIXEL) return pixelSurface(context, radiusDp, prominent)"))
        assertTrue(surfaces.contains("pixelVividPanelIntensity(prominent)"))
        assertTrue(surfaces.contains("mix(roles.surfaceContainer, roles.primary, amount)"))
        assertTrue(surfaces.contains("alphaColor(roles.tertiary"))
    }

    @Test fun PixelDashboardUsesAnEightColourElectricAccentWheel() {
        val surfaces = source("RovexVisualSurfaceStyle.kt")
        assertTrue(surfaces.contains("pixelAccentPalette"))
        assertTrue(surfaces.contains("Color.rgb(255, 58, 132)"))
        assertTrue(surfaces.contains("Color.rgb(157, 76, 255)"))
        assertTrue(surfaces.contains("Color.rgb(176, 224, 52)"))
        assertTrue(surfaces.contains("if (ThemeManager.get(context) == ThemeManager.PIXEL) return pixelAccentPalette[index]"))
        assertTrue(surfaces.contains("if (pixel) 132 else 76"))
        assertTrue(surfaces.contains("if (pixel) 96 else 36"))
        val home = source("RovexVisualSurfaceStyle.kt").substringAfter("fun homeFeature(").substringBefore("fun apply(")
        assertTrue(home.contains("dashboardPanel(context, radiusDp, variant, true)"))
        assertTrue(!home.contains("return pixelSurface(context, radiusDp, true)"))
    }

    @Test fun nonPixelThemesKeepTheirOriginalDashboardWashAndGlassRoute() {
        val surfaces = source("RovexVisualSurfaceStyle.kt")
        assertTrue(surfaces.contains("if (!pixel) {"))
        assertTrue(surfaces.contains("glass(context, radiusDp, true)"))
        assertTrue(surfaces.contains("if (pixel) 116 else 54"))
        assertTrue(surfaces.contains("if (dark) 112 else 82"))
    }
}
''', encoding="utf-8")

    print("PASS: v762 bold Pixel surfaces, vivid accents and source regression added")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: rovex_762_pixel_vivid_surfaces_overlay.py PROJECT_ROOT")
    patch(Path(sys.argv[1]).resolve())
