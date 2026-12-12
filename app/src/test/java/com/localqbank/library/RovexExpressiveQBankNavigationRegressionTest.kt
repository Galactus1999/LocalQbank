package com.localqbank.library

import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.File

class RovexExpressiveQBankNavigationRegressionTest {
    private fun source(name: String) = File("src/main/java/com/localqbank/library/$name").readText()

    @Test fun oklchGuardRejectsNeutralWallpaperColors() {
        assertTrue(RovexPremiumPalette.hasExpressiveChroma(0xFF2368EB.toInt()))
        assertTrue(RovexPremiumPalette.hasExpressiveChroma(0xFF008B91.toInt()))
        assertFalse(RovexPremiumPalette.hasExpressiveChroma(0xFF888888.toInt()))
        assertFalse(RovexPremiumPalette.hasExpressiveChroma(0xFFF2F2F2.toInt()))
    }

    @Test fun qbankUsesChromaticCardsAndPixelGlassRenderer() {
        val surfaces = source("RovexVisualSurfaceStyle.kt")
        val activity = source("ExamQBankDistributionActivity.kt")
        assertTrue(surfaces.contains("return pixelSurface(context, radiusDp, prominent)"))
        assertTrue(surfaces.contains("fun interactiveHomePanel(context: Context, radiusDp: Float, variant: Int)"))
        assertTrue(activity.contains("interactiveHomePanel(this@ExamQBankDistributionActivity, 18f, item.key.hashCode())"))
    }

    @Test fun expressivePixelSurfacesUseVisibleChromaticTintRoles() {
        val palette = source("RovexPremiumPalette.kt")
        assertTrue(palette.contains("else .055f"))
        assertTrue(palette.contains("else .060f"))
        assertTrue(palette.contains("else .080f"))
        assertTrue(palette.contains("else .050f"))
    }

    @Test fun continueQbankSuppressesOnlyItsWhiteSpecularLines() {
        assertTrue(source("RovexClinicalDayHomeVisuals.kt").contains("RovexVisualSurfaceStyle.glass(context,radiusDp,true, false)"))
        assertTrue(source("RovexVisualSurfaceStyle.kt").contains("if (showSpecularEdge)"))
    }

    @Test fun graphUsesTonalAreaAndExpressiveGradient() {
        val graph = source("Last28StudyDaysGraphView.kt")
        assertTrue(graph.contains("val area = Path(path)"))
        assertTrue(graph.contains("ThemeManager.accentSecondary(context)"))
    }

    @Test fun backReducerUnwindsTestsThenSubtopicThenTopicThenSubject() {
        val activity = source("ExamQBankDistributionActivity.kt")
        val reducer = activity.substringAfter("private fun navigateBackWithinQBank(): Boolean").substringBefore("override fun onDestroy()")
        assertTrue(activity.contains("onBackPressedDispatcher.addCallback"))
        assertTrue(reducer.indexOf("if (selectedTests != null)") < reducer.indexOf("if (selectedSubtopic != null)"))
        assertTrue(reducer.indexOf("if (selectedSubtopic != null)") < reducer.indexOf("if (selectedTopic != null)"))
        assertTrue(reducer.indexOf("if (selectedTopic != null)") < reducer.indexOf("if (selectedGroup != null)"))
    }
}
