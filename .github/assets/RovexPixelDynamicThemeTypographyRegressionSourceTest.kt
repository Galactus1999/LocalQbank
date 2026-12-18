package com.localqbank.library

import org.junit.Assert.assertTrue
import org.junit.Test

class RovexPixelDynamicThemeTypographyRegressionSourceTest {
    private fun source(name: String) = java.io.File("src/main/java/com/localqbank/library/$name").readText()

    @Test fun dynamicPixelUsesAllThreeAccentsAndBothNeutralPalettes() {
        val palette = source("RovexPremiumPalette.kt")
        listOf("accent1", "accent2", "accent3", "neutral1", "neutral2").forEach { tone ->
            assertTrue("Missing dynamic tonal palette $tone", palette.contains("tone(\"$tone\""))
        }
        listOf("surfaceContainer = container", "surfaceElevated = elevated", "secondary = secondary",
            "tertiary = tertiary", "infoContainer = infoContainer", "navSurface = nav").forEach {
            assertTrue("Missing dynamic role mapping $it", palette.contains(it))
        }
    }

    @Test fun wallpaperColoursNeverReplaceSuccessErrorOrWarningSemantics() {
        val palette = source("RovexPremiumPalette.kt")
        val body = palette.substringAfter("fun forContext(context: Context, key: String, dark: Boolean)")
            .substringBefore("/** Pixel Material 3 Expressive")
        assertTrue(body.contains("Success, error and warning roles are deliberately omitted"))
        assertTrue(body.contains("return fallback.copy("))
        assertTrue(!body.contains("success ="))
        assertTrue(!body.contains("error ="))
        assertTrue(!body.contains("warning ="))
        assertTrue(body.contains("contrastRatio(candidate, background) >= 4.5"))
        assertTrue(body.contains("info = readable(infoCandidate, infoContainer, fallback.info)"))
    }

    @Test fun plusJakartaSansIsBundledAndUsesNativeVariableWeightApi() {
        val typography = source("RovexVisualTypography.kt")
        assertTrue(typography.contains("Typeface.Builder(context.assets, PLUS_JAKARTA_ASSET)"))
        assertTrue(typography.contains("setFontVariationSettings(\"'wght' \$weight\")"))
        assertTrue(typography.contains("setFallback(\"sans-serif\")"))
        assertTrue(java.io.File("src/main/assets/fonts/PlusJakartaSans[wght].ttf").length() > 100_000L)
        assertTrue(java.io.File("src/main/assets/fonts/PlusJakartaSans-OFL.txt").isFile)
    }

    @Test fun themeAndQuizUseOneSharedTypographyOwner() {
        val engine = source("RovexThemeEngine.kt")
        val lifecycle = source("ResilienceManager.kt")
        val prefs = source("QuizUiPreferences.kt")
        val settings = source("SettingsScreen.kt")
        assertTrue(engine.contains("applyTypographyOnly"))
        assertTrue(engine.contains("RovexVisualTypography.applyPixelTypeface"))
        assertTrue(lifecycle.contains("RovexThemeEngine.applyTypographyOnly(activity)"))
        assertTrue(prefs.contains("RovexVisualTypography.PLUS_JAKARTA"))
        assertTrue(settings.contains("Plus Jakarta Sans"))
    }

    @Test fun pixelSurfacesUseContrastSafeChromaticMaterialOnlyForProminentPanels() {
        val surfaces = source("RovexVisualSurfaceStyle.kt")
        assertTrue(surfaces.contains("fun pixelSurface(context: Context, radiusDp: Float, prominent: Boolean)"))
        assertTrue(surfaces.contains("return pixelSurface(context, radiusDp, prominent)"))
        assertTrue(surfaces.contains("fun contrastSafeTint(candidate: Int)"))
        assertTrue(surfaces.contains("RovexContrastPolicy.contrastRatio(roles.onSurface, background) >= 4.5"))
        assertTrue(surfaces.contains("contrastSafeTint(proposedPrimary)"))
        assertTrue(surfaces.contains("contrastSafeTint(proposedSecondary)"))
        assertTrue(surfaces.contains("contrastSafeTint(proposedTertiary)"))
        assertTrue(surfaces.contains("if (!prominent) return base"))
        assertTrue(surfaces.contains("return LayerDrawable(arrayOf(base, chromatic))"))
    }

    @Test fun composeSurfacesShareThePixelTypeface() {
        assertTrue(source("ui/ai/BenAiComposeSurface.kt").contains("RovexVisualTypography.composeFontFamily(context)"))
        assertTrue(source("ExamQBankDistributionActivity.kt").contains("RovexVisualTypography.composeFontFamily(this@ExamQBankDistributionActivity)"))
    }
}
