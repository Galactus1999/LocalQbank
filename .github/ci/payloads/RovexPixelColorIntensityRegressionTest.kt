package com.localqbank.library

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

        @Test fun everyPixelGlassSurfaceUsesContrastSafeVividMaterial() {
        val surfaces = source("RovexVisualSurfaceStyle.kt")
        assertTrue(surfaces.contains("ROVEX_PIXEL_CONTRAST_SAFE_V764"))
        assertTrue(surfaces.contains("pixelVividPanelIntensity(prominent)"))
        assertTrue(surfaces.contains("fun contrastSafeTint(candidate: Int)"))
        assertTrue(surfaces.contains("RovexContrastPolicy.contrastRatio(roles.onSurface, background) >= 4.6"))
        assertTrue(surfaces.contains("contrastSafeTint(proposedPrimary)"))
        assertTrue(surfaces.contains("contrastSafeTint(proposedSecondary)"))
        assertTrue(surfaces.contains("contrastSafeTint(proposedTertiary)"))
    }

        @Test fun PixelDashboardUsesFourPixel10TonalRolesAndSolidPanels() {
        val surfaces = source("RovexVisualSurfaceStyle.kt")
        val accents = surfaces.substringAfter("fun dashboardAccent(").substringBefore("private fun dashboardPanel(")
        listOf("Color.rgb(0,217,245)", "Color.rgb(190,107,255)", "Color.rgb(125,255,101)", "Color.rgb(166,247,255)").forEach {
            assertTrue("Missing G-ONE Pixel accent: $it", accents.contains(it))
        }
        val panel = surfaces.substringAfter("private fun dashboardPanel(").substringBefore("fun homePanel(")
        listOf("roles.primary", "roles.info", "roles.success", "roles.outlineStrong").forEach {
            assertTrue("Missing semantic Pixel panel stroke: $it", panel.contains(it))
        }
        listOf("roles.primaryContainer", "roles.infoContainer", "roles.successContainer", "roles.surfaceContainer").forEach {
            assertTrue("Missing Pixel 10 panel fill: $it", panel.contains(it))
        }
        assertTrue(panel.contains("setColor(fill)"))
        assertTrue(panel.contains("if (pixel)"))
        assertTrue(panel.indexOf("if (pixel)") < panel.indexOf("val base = glass(context, radiusDp, true)"))
        assertFalse(panel.substringBefore("val base = glass(context, radiusDp, true)").contains("GradientDrawable.Orientation.TL_BR"))
        assertTrue(surfaces.contains("homeFeature(context"))
        val home = surfaces.substringAfter("fun homeFeature(").substringBefore("fun apply(")
        assertTrue(home.contains("dashboardPanel(context, radiusDp, variant, true)"))
    }
    @Test fun nonPixelThemesKeepTheirOriginalDashboardWashAndGlassRoute() {
        val surfaces = source("RovexVisualSurfaceStyle.kt")
        assertTrue(surfaces.contains("if (pixel) {"))
        assertTrue(surfaces.contains("val base = glass(context, radiusDp, true)"))
        assertTrue(surfaces.contains("LayerDrawable(arrayOf(base, wash, rim))"))
        assertTrue(surfaces.contains("Color.rgb(255, 180, 66)")) // retained only in the non-Pixel palette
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
