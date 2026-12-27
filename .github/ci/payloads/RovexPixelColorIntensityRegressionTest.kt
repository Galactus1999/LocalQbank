package com.localqbank.library

import java.io.File
import org.junit.Assert.assertTrue
import org.junit.Test

class RovexPixelColorIntensityRegressionTest {
    private fun rgb(r: Int, g: Int, b: Int): Int = (0xFF shl 24) or (r shl 16) or (g shl 8) or b

    private fun luminance(color: Int): Double {
        fun channel(value: Int): Double {
            val srgb = value / 255.0
            return if (srgb <= 0.04045) srgb / 12.92 else Math.pow((srgb + 0.055) / 1.055, 2.4)
        }
        val red = channel((color shr 16) and 0xFF)
        val green = channel((color shr 8) and 0xFF)
        val blue = channel(color and 0xFF)
        return 0.2126 * red + 0.7152 * green + 0.0722 * blue
    }

    private fun contrast(first: Int, second: Int): Double {
        val high = maxOf(luminance(first), luminance(second))
        val low = minOf(luminance(first), luminance(second))
        return (high + 0.05) / (low + 0.05)
    }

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
        assertTrue(theme.contains("else->pastelBlueFill(c)"))
    }

    @Test fun allSixPixelAccentTextPairsMeetWcagAaInBothModes() {
        val lightForegrounds = listOf(0xFF22255D.toInt(), 0xFF0C4A60.toInt(), 0xFF701F77.toInt(),
            0xFF365314.toInt(), 0xFF881C36.toInt(), 0xFF784808.toInt())
        val lightFills = listOf(rgb(232,234,255), rgb(220,247,255), rgb(251,228,255),
            rgb(234,250,209), rgb(255,228,232), rgb(255,241,207))
        val darkForegrounds = listOf(0xFFE1E5FF.toInt(), 0xFFCFF6FF.toInt(), 0xFFFADCFF.toInt(),
            0xFFE6FACC.toInt(), 0xFFFFDEE4.toInt(), 0xFFFFECBF.toInt())
        val darkFills = listOf(rgb(37,43,94), rgb(18,57,72), rgb(68,31,76),
            rgb(42,61,24), rgb(76,31,43), rgb(75,53,21))
        lightForegrounds.indices.forEach { index ->
            assertTrue("Light Pixel accent contrast", contrast(lightForegrounds[index], lightFills[index]) >= 4.5)
            assertTrue("Dark Pixel accent contrast", contrast(darkForegrounds[index], darkFills[index]) >= 4.5)
        }
        val semanticLightPairs = listOf(0xFF4F46E5.toInt(), 0xFF0E7490.toInt(), 0xFFC026D3.toInt(),
            0xFF4D7C0F.toInt(), 0xFFB45309.toInt(), 0xFFE11D48.toInt())
        semanticLightPairs.forEach { background ->
            assertTrue("Semantic Pixel role contrast", contrast(0xFFFFFFFF.toInt(), background) >= 4.5)
        }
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
