package com.localqbank.library

import android.os.Build
import android.content.res.Configuration
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.drawable.GradientDrawable
import android.graphics.drawable.LayerDrawable
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class RovexPixelDynamicThemeTypographyInstrumentedTest {
    @Test fun prominentPixelSurfaceMaintainsOnSurfaceContrastInLightAndDarkModes() {
        val context = InstrumentationRegistry.getInstrumentation().targetContext
        val oldTheme = ThemeManager.get(context)
        val oldDynamic = ThemeManager.dynamicColorEnabled(context)
        try {
            ThemeManager.set(context, ThemeManager.PIXEL)
            ThemeManager.setDynamicColorEnabled(context, true)
            val modes = listOf(Configuration.UI_MODE_NIGHT_NO, Configuration.UI_MODE_NIGHT_YES)
            modes.forEach { nightMode ->
                val configuration = Configuration(context.resources.configuration).apply {
                    uiMode = (uiMode and Configuration.UI_MODE_NIGHT_MASK.inv()) or nightMode
                }
                val modeContext = context.createConfigurationContext(configuration)
                val roles = ThemeManager.colorRoles(modeContext)
                val prominent = RovexVisualSurfaceStyle.pixelSurface(modeContext, 24f, true)
                assertTrue("Prominent Pixel surface must layer its chromatic wash", prominent is LayerDrawable)
                // Draw at a dp-scaled size and sample only the opaque interior. The old
                // 72px bitmap sampled (8,8), which is outside a 24dp rounded corner on
                // the emulator; transparent bitmap pixels were incorrectly treated as
                // the card's background and produced a false WCAG failure.
                val density = modeContext.resources.displayMetrics.density
                val sizePx = (144f * density).toInt().coerceAtLeast(144)
                val insetPx = (32f * density).toInt().coerceAtLeast(32)
                val stepPx = (8f * density).toInt().coerceAtLeast(8)
                val bitmap = Bitmap.createBitmap(sizePx, sizePx, Bitmap.Config.ARGB_8888)
                try {
                    prominent.setBounds(0, 0, bitmap.width, bitmap.height)
                    prominent.draw(Canvas(bitmap))
                    for (x in insetPx until (sizePx - insetPx) step stepPx) {
                        for (y in insetPx until (sizePx - insetPx) step stepPx) {
                            val rendered = bitmap.getPixel(x, y)
                            assertEquals(
                                "Contrast sample must be inside the opaque surface at ($x,$y)",
                                255, android.graphics.Color.alpha(rendered)
                            )
                            val ratio = RovexContrastPolicy.contrastRatio(roles.onSurface, rendered)
                            assertTrue(
                                "onSurface contrast fell below WCAG AA in nightMode=$nightMode at ($x,$y): $ratio",
                                ratio >= 4.5
                            )
                        }
                    }
                } finally {
                    bitmap.recycle()
                }
                val ordinary = RovexVisualSurfaceStyle.pixelSurface(modeContext, 24f, false)
                assertTrue("Ordinary Pixel surface must remain a single neutral fill", ordinary is GradientDrawable)
                assertFalse(ordinary is LayerDrawable)
            }
        } finally {
            ThemeManager.setDynamicColorEnabled(context, oldDynamic)
            ThemeManager.set(context, oldTheme)
        }
    }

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
