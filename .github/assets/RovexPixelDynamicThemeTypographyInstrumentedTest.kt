package com.localqbank.library

import android.os.Build
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class RovexPixelDynamicThemeTypographyInstrumentedTest {
    @Test fun bundledVariableFontLoadsAndSemanticStatusRolesStayStable() {
        val context = InstrumentationRegistry.getInstrumentation().targetContext
        val oldTheme = ThemeManager.get(context)
        val oldDynamic = ThemeManager.dynamicColorEnabled(context)
        try {
            ThemeManager.set(context, ThemeManager.PIXEL)
            ThemeManager.setDynamicColorEnabled(context, true)
            val regular = RovexVisualTypography.pixelTypeface(context, 400)
            val medium = RovexVisualTypography.pixelTypeface(context, 500)
            val bold = RovexVisualTypography.pixelTypeface(context, 700)
            assertNotNull("Plus Jakarta Sans regular failed to load", regular)
            assertNotNull("Plus Jakarta Sans medium failed to load", medium)
            assertNotNull("Plus Jakarta Sans bold failed to load", bold)
            if (Build.VERSION.SDK_INT >= 28) {
                assertEquals(400, regular!!.weight)
                assertEquals(500, medium!!.weight)
                assertEquals(700, bold!!.weight)
            }
            val dark = ThemeManager.isDark(context)
            val fallback = RovexPremiumPalette.forKey(ThemeManager.PIXEL, dark)
            val resolved = RovexPremiumPalette.forContext(context, ThemeManager.PIXEL, dark)
            assertEquals(fallback.success, resolved.success)
            assertEquals(fallback.onSuccess, resolved.onSuccess)
            assertEquals(fallback.successContainer, resolved.successContainer)
            assertEquals(fallback.error, resolved.error)
            assertEquals(fallback.onError, resolved.onError)
            assertEquals(fallback.errorContainer, resolved.errorContainer)
            assertEquals(fallback.warning, resolved.warning)
            assertEquals(fallback.onWarning, resolved.onWarning)
            assertEquals(fallback.warningContainer, resolved.warningContainer)
            assertTrue(RovexContrastPolicy.contrastRatio(resolved.onPrimary, resolved.primary) >= 4.5)
            assertTrue(RovexContrastPolicy.contrastRatio(resolved.onPrimaryContainer, resolved.primaryContainer) >= 4.5)
            assertTrue(RovexContrastPolicy.contrastRatio(resolved.onSurface, resolved.surface) >= 4.5)
            assertTrue(RovexContrastPolicy.contrastRatio(resolved.onSurfaceVariant, resolved.surface) >= 4.5)
            assertTrue(RovexContrastPolicy.contrastRatio(resolved.info, resolved.infoContainer) >= 4.5)
            assertTrue(RovexContrastPolicy.contrastRatio(resolved.navOnSelected, resolved.navSelected) >= 4.5)
        } finally {
            ThemeManager.setDynamicColorEnabled(context, oldDynamic)
            ThemeManager.set(context, oldTheme)
        }
    }
}
