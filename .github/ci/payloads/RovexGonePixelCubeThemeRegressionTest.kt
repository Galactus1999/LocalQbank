package com.localqbank.library
import java.io.File
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
class RovexGonePixelCubeThemeRegressionTest {
    private fun source(n:String)=File("src/main/java/com/localqbank/library/$n").readText()
    @Test fun pixelPaletteIsSaturatedAndWallpaperColoursAreOptIn(){
        val p=source("RovexPremiumPalette.kt")
        listOf("rgb(79,70,229)","rgb(8,145,178)","rgb(219,39,119)","rgb(165,180,252)","rgb(103,232,249)","rgb(249,168,212)").forEach{assertTrue(p.contains(it))}
        assertTrue(source("ThemeManager.kt").contains("dynamic_color_enabled"))
    }
    @Test fun PixelCardsUseThePixel10CubeAnimationAndLifecyclePolicy(){
        val h=source("RovexHomeRevolution.kt")
        assertTrue(h.contains("pixel:pixel10-panels:v2"));assertTrue(h.contains("setAnimation(R.raw.rovex_pixel10_panels)"))
        assertTrue(h.contains("setTag(R.id.rovexMotionPaletteKey, initialPaletteKey)"))
        assertTrue(h.contains("RenderMode.HARDWARE"));assertTrue(h.contains("onViewDetachedFromWindow"))
    }
    @Test fun CubeAssetIsSmallVectorAnimationWithMovingPanels(){
        val j=File("src/main/res/raw/rovex_pixel10_panels.json").readText()
        assertTrue(j.contains("Rovex Pixel 10 Panels")); assertTrue(j.contains("fr")); assertTrue(j.contains("op")); assertTrue(j.contains("ty")); assertTrue(j.contains("Pixel 10 panel")); assertTrue(j.contains("p")); assertFalse(j.contains("ef")); assertFalse(j.contains("0.2235294117647059")); assertFalse(j.contains("0.3176470588235294"))
    }
    @Test fun pixelPanelsUseSixDistinctExpressiveHuesAndNoLegacyOrangeAccent() {
        val surfaces=source("RovexVisualSurfaceStyle.kt")
        val panel=surfaces.substringAfter("fun dashboardAccent(").substringBefore("private fun pixelPanelFill(")
        listOf("roles.primary", "roles.secondary", "roles.tertiary", "roles.info", "roles.success", "roles.warning").forEach { assertTrue(panel.contains(it)) }
        assertTrue(panel.contains("variant % accents.size"))
        val manager=source("ThemeManager.kt")
        val accentFill=manager.substringAfter("fun pastelAccentFill(").substringBefore("fun pastelAccentText(")
        assertTrue(accentFill.contains("else->roles.surfaceContainer"))
        assertFalse(accentFill.contains("roles.warningContainer"))
        val cube=File("src/main/res/raw/rovex_pixel10_panels.json").readText()
        assertTrue(cube.contains("Rovex Pixel 10 Panels"))
        assertFalse(cube.contains("G-ONE"))
    }

    @Test fun QBankReadFailuresDoNotPoisonDashboardCache(){
        val q=source("QBankLoadingEngine.kt")
        val dashboard=q.substringAfter("fun loadDashboardRows").substringBefore("private fun <T> registerCallback"); assertTrue(dashboard.contains("val rows = QBankDb(app).let")); assertFalse(dashboard.contains("getOrDefault(emptyList())")); assertTrue(dashboard.contains("publishIfCurrent(epoch)"))
    }
    @Test fun CatalogueReadRejectsConcurrentStructuralMutation(){
        val s=source("MainQBankLibraryActivity.kt").substringAfter("private fun load(forceRefresh: Boolean = false)").substringBefore("private fun persistOrder(")
        assertTrue(s.contains("val requestedGeneration = AppManagers.qbankLoading.sourceCatalogGeneration()"))
        assertTrue(s.contains("sourceCatalogGeneration() != requestedGeneration"))
        assertTrue(s.indexOf("sourceCatalogGeneration() != requestedGeneration") < s.indexOf("renderSources(ordered)"))
        assertFalse(s.contains("catalogGenerationAtLoad"))
    }
}
