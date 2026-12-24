package com.localqbank.library

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class RovexThemeProfileTest {
    private val keys = listOf(
        ThemeManager.PIXEL, ThemeManager.LIGHT, ThemeManager.MINT, ThemeManager.AMOLED
    )

    @Test
    fun allFourSupportedThemesHaveDistinctVisualProfiles() {
        val profiles = keys.map(RovexThemeProfile::forKey)
        assertEquals(4, profiles.size)
        assertEquals(4, profiles.map { it.name }.distinct().size)
        assertEquals(4, profiles.map { it.accent }.distinct().size)
        assertTrue(profiles.all { it.cornerDp in 20..28 })
    }


    @Test
    fun retiredPurpleSunsetAndCosmosPalettesResolveToPixelRoles() {
        val pixel = RovexPremiumPalette.forKey(ThemeManager.PIXEL, false)
        listOf("pastel", "purple", "lavender", "sunset", "space", "deep_cosmos").forEach { retired ->
            assertEquals(pixel, RovexPremiumPalette.forKey(retired, false))
        }
        assertEquals(0xFF4E53C2.toInt(), pixel.primary)
        assertEquals(0xFF3B869D.toInt(), pixel.secondary)
    }

    @Test
    fun retiredThemePreferencesMigrateToPixelWithoutBreakingSupportedThemes() {
        listOf("pastel", "pastel_prism", "purple", "lavender", "iris_aurora", "sunset", "solar_ember", "space", "deep_cosmos").forEach { old ->
            assertEquals(ThemeManager.PIXEL, ThemeManager.normalizeThemeKey(old))
        }
        assertEquals(ThemeManager.PIXEL, ThemeManager.normalizeThemeKey(null))
        assertEquals(ThemeManager.LIGHT, ThemeManager.normalizeThemeKey("light"))
        assertEquals(ThemeManager.MINT, ThemeManager.normalizeThemeKey("mint"))
        assertEquals(ThemeManager.AMOLED, ThemeManager.normalizeThemeKey("amoled_dark"))
        assertEquals(ThemeManager.PIXEL, ThemeManager.normalizeThemeKey("pandora"))
    }

    @Test
    fun selectedAccentForegroundMeetsWcagAaForEveryTheme() {
        keys.map(RovexThemeProfile::forKey).forEach { profile ->
            val foreground = RovexContrastPolicy.onColor(profile.accent)
            assertTrue(
                "${profile.name} accent contrast was ${RovexContrastPolicy.contrastRatio(foreground, profile.accent)}",
                RovexContrastPolicy.contrastRatio(foreground, profile.accent) >= 4.5
            )
        }
    }

    @Test
    fun contrastPolicyChoosesReadableForegroundForLightAndDarkFills() {
        val fills = listOf(
            0xFFFFFFFF.toInt(), 0xFF000000.toInt(),
            0xFF00B09A.toInt(), 0xFFF55D30.toInt(), 0xFF34BDFF.toInt(),
            0xFF78AEFF.toInt(), 0xFF7048FF.toInt(), 0xFF222222.toInt()
        )
        fills.forEach { fill ->
            val foreground = RovexContrastPolicy.onColor(fill)
            assertTrue(
                "Contrast too low for fill 0x${fill.toUInt().toString(16)}",
                RovexContrastPolicy.contrastRatio(foreground, fill) >= 4.5
            )
        }
    }


    @Test
    fun dynamicMaterialYouRolesAreResolvedFromAndroidSystemTonalResources() {
        val palette = java.io.File("src/main/java/com/localqbank/library/RovexPremiumPalette.kt").readText()
        val manager = java.io.File("src/main/java/com/localqbank/library/ThemeManager.kt").readText()
        assertTrue(palette.contains("\"system_\" + palette + \"_\" + value"))
        assertTrue(palette.contains("Build.VERSION_CODES.S"))
        assertTrue(palette.contains("system_accent1"))
        assertTrue(manager.contains("fun dynamicColorEnabled"))
        assertTrue(manager.contains("fun colorRoles(c:Context)"))
        assertTrue(manager.contains("invalidatePaletteCache()"))
    }

    @Test
    fun allScreenPaletteAccessUsesTheThemeManagerAdapter() {
        val source = java.io.File("src/main/java/com/localqbank/library").walkTopDown()
            .filter { it.isFile && it.extension == "kt" && !it.name.contains("RovexPremiumPalette") }
            .joinToString("\n") { it.readText() }
        assertTrue(source.contains("ThemeManager.colorRoles"))
        assertTrue(!source.contains("RovexPremiumPalette.forKey(ThemeManager.get"))
    }


    @Test
    fun pixelThemeUsesSharedTonalSurfacePathAndOneDynamicPreferenceControl() {
        val surfaces = java.io.File("src/main/java/com/localqbank/library/RovexVisualSurfaceStyle.kt").readText()
        val app = java.io.File("src/main/java/com/localqbank/library/ResilienceManager.kt").readText()
        val settings = java.io.File("src/main/java/com/localqbank/library/SettingsScreen.kt").readText()
        assertTrue(surfaces.contains("ThemeManager.get(context) == ThemeManager.PIXEL"))
        assertTrue(surfaces.contains("roles.surfaceContainer"))
        assertTrue(surfaces.contains("roles.navSelected"))
        assertTrue(app.contains("DynamicColors.applyToActivitiesIfAvailable"))
        assertTrue(settings.contains("Use device wallpaper colors"))
        assertEquals(1, Regex("Use device wallpaper colors").findAll(settings).count())
    }

    @Test
    fun motionProfilesRemainBounded() {
        keys.map(RovexThemeProfile::forKey).forEach { profile ->
            assertTrue(profile.flowSpeed > 0f && profile.flowSpeed <= 1f)
            assertTrue(profile.motionAlpha >= 0f && profile.motionAlpha <= 1f)
        }
    }
}
