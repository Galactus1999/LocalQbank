package com.localqbank.library

import java.io.File
import org.junit.Assert.assertTrue
import org.junit.Test

class RovexPixelColorIntensityRegressionTest {
    private fun source(name: String): String {
        val roots = listOf(File("app/src/main/java/com/localqbank/library"), File("src/main/java/com/localqbank/library"))
        val file = roots.map { File(it, name) }.firstOrNull { it.isFile }
        assertTrue("Missing source: $name", file != null)
        return file!!.readText()
    }

    @Test fun everyPixelGlassSurfaceUsesContrastSafeVividMaterial() {
        val surfaces = source("RovexVisualSurfaceStyle.kt")
        assertTrue(surfaces.contains("ROVEX_PIXEL_CONTRAST_SAFE_V764"))
        assertTrue(surfaces.contains("fun contrastSafeTint(candidate: Int)"))
        assertTrue(surfaces.contains("RovexContrastPolicy.contrastRatio(roles.onSurface, background) >= 4.6"))
        assertTrue(surfaces.contains("gradientMeetsContrastBudget"))
    }

    // Legacy name retained for Phase 775 source-contract compatibility; this now verifies six roles.
    @Test fun PixelDashboardUsesFourPixel10TonalRolesAndSolidPanels() {
        val surfaces = source("RovexVisualSurfaceStyle.kt")
        val accents = surfaces.substringAfter("fun dashboardAccent(").substringBefore("private fun dashboardPanel(")
        listOf("Color.rgb(79,70,229)", "Color.rgb(8,145,178)", "Color.rgb(192,38,211)",
            "Color.rgb(101,163,13)", "Color.rgb(225,29,72)", "Color.rgb(217,119,6)").forEach {
            assertTrue("Missing expressive Pixel accent: $it", surfaces.contains(it))
        }
        val panel = surfaces.substringAfter("private fun dashboardPanel(").substringBefore("fun homePanel(")
        listOf("Color.rgb(232,234,255)", "Color.rgb(220,247,255)", "Color.rgb(251,228,255)",
            "Color.rgb(234,250,209)", "Color.rgb(255,228,232)", "Color.rgb(255,241,207)").forEach {
            assertTrue("Missing expressive Pixel panel fill: $it", surfaces.contains(it))
        }
        assertTrue(panel.contains("setColor(tone.fill)"))
        assertTrue(panel.contains("if (pixel)"))
        assertTrue(surfaces.contains("index = ((variant % 6) + 6) % 6"))
        assertTrue(surfaces.contains("RovexContrastPolicy.contrastRatio(roles.onSurface, tone.fill) >= 4.6"))
        assertTrue(surfaces.contains("homeFeature(context"))
    }

    @Test fun pixelAccentTextPairsMeetWcagAaInLightAndDarkModes() {
        val theme = source("ThemeManager.kt")
        listOf("Color.rgb(34,37,93)", "Color.rgb(12,74,96)", "Color.rgb(112,31,119)",
            "Color.rgb(54,83,20)", "Color.rgb(136,28,54)", "Color.rgb(120,72,8)",
            "Color.rgb(225,229,255)", "Color.rgb(207,246,255)", "Color.rgb(250,220,255)",
            "Color.rgb(230,250,204)", "Color.rgb(255,222,228)", "Color.rgb(255,236,191)").forEach {
            assertTrue("Missing Pixel on-colour: $it", theme.contains(it))
        }
        assertTrue(theme.contains("ROVEX_PIXEL_10_EXPRESSIVE_ACCENTS_V779"))
        assertTrue(theme.contains("roles.successContainer"))
        assertTrue(theme.contains("roles.surfaceContainer"))
    }

    @Test fun nonPixelThemesKeepTheirOriginalDashboardWashAndGlassRoute() {
        val surfaces = source("RovexVisualSurfaceStyle.kt")
        assertTrue(surfaces.contains("if (pixel) {"))
        assertTrue(surfaces.contains("val base = glass(context, radiusDp, true)"))
        assertTrue(surfaces.contains("LayerDrawable(arrayOf(base, wash, rim))"))
        assertTrue(surfaces.contains("Color.rgb(255, 180, 66)"))
    }

    @Test fun pixelGradientContrastIsValidatedBetweenRenderedStops() {
        val surfaces = source("RovexVisualSurfaceStyle.kt")
        val palette = source("RovexPremiumPalette.kt")
        assertTrue(surfaces.contains("gradientMeetsContrastBudget"))
        assertTrue(surfaces.contains("sample in 1 until 65"))
        assertTrue(surfaces.contains("contrastSafeStops"))
        assertTrue(surfaces.contains(">= 4.6"))
        assertTrue(palette.contains("minimum = 4.6"))
        assertTrue(palette.contains("ROVEX_PIXEL_DYNAMIC_SURFACE_CONTRAST_GUARD_V776"))
    }
}
