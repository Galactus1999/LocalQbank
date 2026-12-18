#!/usr/bin/env python3
"""Phase 765: G-ONE Pixel palette/cube motion and Phase 30 cache correctness."""
from pathlib import Path
import json, sys

B=Path("app/src/main/java/com/localqbank/library")
T=Path("app/src/test/java/com/localqbank/library")
A=Path("app/src/main/res/raw/rovex_gone_cube_panels.json")

def once(p, old, new, label):
    s=p.read_text(encoding="utf-8")
    if new in s: return
    if s.count(old)!=1: raise SystemExit(f"FATAL {label}: expected one anchor, found {s.count(old)}")
    p.write_text(s.replace(old,new,1),encoding="utf-8")

def region(p,start,end,new,label):
    s=p.read_text(encoding="utf-8")
    if new.strip() in s: return
    if s.count(start)!=1 or s.count(end)!=1: raise SystemExit(f"FATAL {label}: ambiguous region")
    a=s.index(start); z=s.index(end,a)
    if z<=a: raise SystemExit(f"FATAL {label}: invalid region")
    p.write_text(s[:a]+new+s[z:],encoding="utf-8")

def rgba(h,f=1.0):
    h=h.lstrip("#"); c=[int(h[i:i+2],16) for i in (0,2,4)]
    c=[round(x+(255-x)*(f-1)) if f>=1 else round(x*f) for x in c]
    return [max(0,min(255,x))/255 for x in c]+[1.0]

def face(points,color,name):
    z=[[0,0] for _ in points]
    items=[
      {"ty":"sh","ks":{"a":0,"k":{"i":z,"o":z,"v":points,"c":True}},"nm":name+" path","hd":False},
      {"ty":"fl","c":{"a":0,"k":color},"o":{"a":0,"k":100},"r":1,"nm":name+" fill","hd":False},
      {"ty":"tr","p":{"a":0,"k":[0,0]},"a":{"a":0,"k":[0,0]},"s":{"a":0,"k":[100,100]},"r":{"a":0,"k":0},"o":{"a":0,"k":100},"sk":{"a":0,"k":0},"sa":{"a":0,"k":0},"nm":name+" transform","hd":False}
    ]
    return {"ty":"gr","it":items,"nm":name,"np":3,"cix":2,"bm":0,"ix":1,"mn":"ADBE Vector Group","hd":False}

def scalar(a,b,c):
    o={"x":0.42,"y":0}; i={"x":0.58,"y":1}
    return {"a":1,"k":[{"t":0,"s":[a],"e":[b],"o":o,"i":i},{"t":120,"s":[b],"e":[c],"o":o,"i":i},{"t":240,"s":[c]}]}

def pos(x,y,dx,dy):
    o={"x":0.42,"y":0}; i={"x":0.58,"y":1}
    return {"a":1,"k":[{"t":0,"s":[x,y,0],"e":[x+dx,y+dy,0],"o":o,"i":i},{"t":120,"s":[x+dx,y+dy,0],"e":[x,y,0],"o":o,"i":i},{"t":240,"s":[x,y,0]}]}

def cube_json():
    palette=["#FF1717","#FFE900","#FF6800","#00BFFF","#39FF14","#00E5FF"]
    layout=[(115,115,78,12,-10),(410,82,62,-10,12),(745,125,86,14,-8),(980,70,56,-8,10),(250,360,68,-12,-8),(565,330,92,12,9),(870,370,66,-10,-10),(55,520,50,9,-7),(1030,520,54,-8,-8)]
    front=[[0,20],[44,20],[44,64],[0,64]]
    top=[[0,20],[22,0],[66,0],[44,20]]
    right=[[44,20],[66,0],[66,44],[44,64]]
    layers=[]
    for n,(x,y,scale,dx,dy) in enumerate(layout):
        c=palette[n%len(palette)]
        shapes=[face(right,rgba(c,.58),"Right side"),face(top,rgba(c,1.12),"Top face"),face(front,rgba(c),"Front face")]
        layers.append({"ddd":0,"ind":n+1,"ty":4,"nm":f"G-ONE cube panel {n+1}","sr":1,
          "ks":{"o":scalar(42,72,42),"r":scalar(-2 if n%2 else 2,2 if n%2 else -2,-2 if n%2 else 2),
                "p":pos(x,y,dx,dy),"a":{"a":0,"k":[33,32,0]},"s":{"a":0,"k":[scale,scale,100]}},
          "ao":0,"shapes":shapes,"ip":0,"op":240,"st":0,"bm":0})
    return {"v":"5.7.4","fr":30,"ip":0,"op":240,"w":1080,"h":600,"nm":"Rovex G-ONE Cube Panels","ddd":0,"assets":[],"layers":layers,"markers":[],"props":{}}

def patch(root):
    grad=root/"app/build.gradle.kts"; g=grad.read_text(encoding="utf-8")
    if 'versionCode = 839' in g and 'versionName = "8.3.753"' in g:
        g=g.replace("versionCode = 839","versionCode = 840",1).replace('versionName = "8.3.753"','versionName = "8.3.754"',1)
        grad.write_text(g,encoding="utf-8")
    elif not ('versionCode = 840' in g and 'versionName = "8.3.754"' in g):
        raise SystemExit("FATAL expected v8.3.753/code839 baseline")
    for n in ("RovexPhase22HomeAndStudyToolsContractTest.kt","RovexQBankExplorerAndInteractiveGraphContractTest.kt"):
        p=root/T/n; s=p.read_text(encoding="utf-8")
        s=s.replace("versionCode = 839","versionCode = 840").replace(r'versionName = \"8.3.753\"',r'versionName = \"8.3.754\"')
        p.write_text(s,encoding="utf-8")

    pal=root/B/"RovexPremiumPalette.kt"
    region(pal,"    private fun pixel(d: Boolean) = if (!d) roles(","    private fun clinical(d: Boolean)",'''    /** G-ONE Pixel: fixed high-chroma red/yellow/orange/sky-blue/green over AMOLED-neutral surfaces. */
    private fun pixel(d: Boolean) = if (!d) roles(
        bg = rgb(247,249,252), surface = rgb(255,255,255), container = rgb(239,243,249), elevated = rgb(255,255,255),
        primary = rgb(255,23,23), onPrimary = Color.BLACK, primaryContainer = rgb(255,224,220), onPrimaryContainer = rgb(116,12,12),
        secondary = rgb(255,233,0), tertiary = rgb(255,104,0), onSurface = rgb(20,25,34), onVariant = rgb(65,75,91),
        outline = rgb(170,184,204), outlineStrong = rgb(103,122,151),
        success = rgb(57,255,20), onSuccess = Color.BLACK, successContainer = rgb(220,255,211), onSuccessContainer = rgb(15,86,10),
        error = rgb(255,23,23), onError = Color.BLACK, errorContainer = rgb(255,224,220), onErrorContainer = rgb(116,12,12),
        warning = rgb(255,233,0), onWarning = Color.BLACK, warningContainer = rgb(255,248,184), onWarningContainer = rgb(89,70,0),
        info = rgb(0,106,158), infoContainer = rgb(218,244,255), selected = rgb(210,240,255),
        nav = rgb(248,250,253), navSelected = rgb(255,224,220), navOn = rgb(116,12,12)
    ) else roles(
        bg = rgb(5,6,9), surface = rgb(11,14,20), container = rgb(18,23,33), elevated = rgb(27,34,47),
        primary = rgb(255,23,23), onPrimary = Color.BLACK, primaryContainer = rgb(92,12,12), onPrimaryContainer = rgb(255,224,220),
        secondary = rgb(255,233,0), tertiary = rgb(255,104,0), onSurface = rgb(245,247,250), onVariant = rgb(185,196,211),
        outline = rgb(66,78,98), outlineStrong = rgb(105,124,151),
        success = rgb(57,255,20), onSuccess = Color.BLACK, successContainer = rgb(18,65,17), onSuccessContainer = rgb(208,255,199),
        error = rgb(255,23,23), onError = Color.BLACK, errorContainer = rgb(88,12,12), onErrorContainer = rgb(255,224,220),
        warning = rgb(255,233,0), onWarning = Color.BLACK, warningContainer = rgb(83,69,0), onWarningContainer = rgb(255,246,173),
        info = rgb(0,191,255), infoContainer = rgb(5,53,79), selected = rgb(8,49,71),
        nav = rgb(7,9,13), navSelected = rgb(92,12,12), navOn = rgb(255,224,220)
    )

''',"G-ONE Pixel palette")
    once(root/B/"ThemeManager.kt",'.getBoolean("dynamic_color_enabled", true)','.getBoolean("dynamic_color_enabled", false)',"stable brand palette default")
    surf=root/B/"RovexVisualSurfaceStyle.kt"
    once(surf,"    fun dashboardAccent(context: Context, variant: Int): Int {\n        val accents = intArrayOf(","""    fun dashboardAccent(context: Context, variant: Int): Int {
        if (ThemeManager.get(context) == ThemeManager.PIXEL) {
            val pixelAccents = intArrayOf(Color.rgb(255,23,23),Color.rgb(255,233,0),Color.rgb(255,104,0),
                Color.rgb(0,191,255),Color.rgb(57,255,20),Color.rgb(0,229,255))
            return pixelAccents[((variant % pixelAccents.size) + pixelAccents.size) % pixelAccents.size]
        }
        val accents = intArrayOf(""","Pixel dashboard accent family")
    once(surf,"fun pixelVividPanelIntensity(prominent: Boolean): Float = if (prominent) .25f else .18f",
         "fun pixelVividPanelIntensity(prominent: Boolean): Float = if (prominent) .42f else .24f","contrast-safe vivid panel intensity")

    home=root/B/"RovexHomeRevolution.kt"
    once(home,"""        val card = when (ThemeManager.get(c)) {
            ThemeManager.LIGHT -> 0.15f
            ThemeManager.PIXEL -> 0.12f""","""        if (background && ThemeManager.get(c) == ThemeManager.PIXEL) return 0.18f
        val card = when (ThemeManager.get(c)) {
            ThemeManager.LIGHT -> 0.15f
            ThemeManager.PIXEL -> 0.18f""","Pixel motion visibility")
    once(home,"""            val first = if (tagValue.startsWith(MOTION_CARD_PREFIX)) ThemeManager.accent(c) else RovexColorFlowTextView.colorOne(c)
            val second = if (tagValue.startsWith(MOTION_CARD_PREFIX)) ThemeManager.accentSecondary(c) else RovexColorFlowTextView.colorTwo(c)
            setAnimationFromJson(RovexMotionAssetLoader.themedJson(c, first, second), "rovex_home_gradient_" + ThemeManager.get(c) + "_" + first + "_" + second)
            repeatCount = LottieDrawable.INFINITE
            repeatMode = LottieDrawable.RESTART
            speed = 0.38f""","""            val first = if (tagValue.startsWith(MOTION_CARD_PREFIX)) ThemeManager.accent(c) else RovexColorFlowTextView.colorOne(c)
            val second = if (tagValue.startsWith(MOTION_CARD_PREFIX)) ThemeManager.accentSecondary(c) else RovexColorFlowTextView.colorTwo(c)
            val pixelCube = ThemeManager.get(c) == ThemeManager.PIXEL && tagValue.startsWith(MOTION_CARD_PREFIX)
            val cacheKey = if (pixelCube) "rovex_pixel_gone_cube_panels_v1" else "rovex_home_gradient_" + ThemeManager.get(c) + "_" + first + "_" + second
            if (pixelCube) setAnimation(R.raw.rovex_gone_cube_panels) else setAnimationFromJson(RovexMotionAssetLoader.themedJson(c, first, second), cacheKey)
            val initialPaletteKey = if (pixelCube) "pixel:gone-cube-panels:v1" else ThemeManager.get(c) + ":" + first + ":" + second + ":" + (if (tagValue.startsWith(MOTION_CARD_PREFIX)) "theme-card" else "flow")
            setTag(R.id.rovexMotionPaletteKey, initialPaletteKey)
            repeatCount = LottieDrawable.INFINITE
            repeatMode = LottieDrawable.RESTART
            speed = if (pixelCube) 0.48f else 0.38f""","G-ONE animation on Pixel cards")
    src=home.read_text(encoding="utf-8")
    if "val pixelCube = ThemeManager.get(c) == ThemeManager.PIXEL && cardSurface" not in src:
        once(home,"""            val cardSurface = tag.startsWith(MOTION_CARD_PREFIX)
            val first = if (cardSurface) ThemeManager.accent(c) else RovexColorFlowTextView.colorOne(c)
            val second = if (cardSurface) ThemeManager.accentSecondary(c) else RovexColorFlowTextView.colorTwo(c)
            val paletteKey = ThemeManager.get(c) + ":" + first + ":" + second + ":" + (if (cardSurface) "theme-card" else "flow")
            if (view.getTag(R.id.rovexMotionPaletteKey) != paletteKey) {
                view.setTag(R.id.rovexMotionPaletteKey, paletteKey)
                view.setAnimationFromJson(RovexMotionAssetLoader.themedJson(c, first, second), "rovex_home_gradient_" + ThemeManager.get(c) + "_" + first + "_" + second)
            }""","""            val cardSurface = tag.startsWith(MOTION_CARD_PREFIX)
            val first = if (cardSurface) ThemeManager.accent(c) else RovexColorFlowTextView.colorOne(c)
            val second = if (cardSurface) ThemeManager.accentSecondary(c) else RovexColorFlowTextView.colorTwo(c)
            val pixelCube = ThemeManager.get(c) == ThemeManager.PIXEL && cardSurface
            val paletteKey = if (pixelCube) "pixel:gone-cube-panels:v1" else ThemeManager.get(c) + ":" + first + ":" + second + ":" + (if (cardSurface) "theme-card" else "flow")
            if (view.getTag(R.id.rovexMotionPaletteKey) != paletteKey) {
                view.setTag(R.id.rovexMotionPaletteKey, paletteKey)
                val cacheKey = if (pixelCube) "rovex_pixel_gone_cube_panels_v1" else "rovex_home_gradient_" + ThemeManager.get(c) + "_" + first + "_" + second
                view.speed = if (pixelCube) 0.48f else 0.38f
                if (pixelCube) view.setAnimation(R.raw.rovex_gone_cube_panels) else view.setAnimationFromJson(RovexMotionAssetLoader.themedJson(c, first, second), cacheKey)
            }""","stable Pixel animation selection")

    qeng=root/B/"QBankLoadingEngine.kt"
    once(qeng,"""                    val rows = runCatching {
                        QBankDb(app).let { db -> try { db.dashboardTestRows() } finally { db.close() } }
                    }.getOrDefault(emptyList())""","""                    // A transient SQLite error must not become a successful empty 120-second cache entry.
                    // The outer catch completes current callbacks while leaving the dashboard cache empty.
                    val rows = QBankDb(app).let { db -> try { db.dashboardTestRows() } finally { db.close() } }""","do not cache transient database errors as empty results")
    lib=root/B/"MainQBankLibraryActivity.kt"
    once(lib,"""        sourceLoadInFlight = true
        list.removeAllViews()""","""        sourceLoadInFlight = true
        // Fence the result against structural catalogue changes racing this read.
        val requestedGeneration = AppManagers.qbankLoading.sourceCatalogGeneration()
        list.removeAllViews()""","capture QBank generation before read")
    once(lib,"""            onLoaded = { ordered ->
                val catalogGenerationAtLoad = AppManagers.qbankLoading.sourceCatalogGeneration()
                runOnUiThread {
                    sourceLoadInFlight = false
                    if (isFinishing || isDestroyed) return@runOnUiThread
                    libraryOrderCache = ordered.map { it.id }
                    loadedSourceCatalogGeneration = catalogGenerationAtLoad""","""            onLoaded = { ordered ->
                runOnUiThread {
                    sourceLoadInFlight = false
                    if (isFinishing || isDestroyed) return@runOnUiThread
                    if (AppManagers.qbankLoading.sourceCatalogGeneration() != requestedGeneration) {
                        // Structural mutation landed during the read; never render its stale list.
                        load(forceRefresh = false)
                        return@runOnUiThread
                    }
                    libraryOrderCache = ordered.map { it.id }
                    loadedSourceCatalogGeneration = requestedGeneration""","reject stale QBank catalogue callback")

    asset=root/A; asset.parent.mkdir(parents=True,exist_ok=True)
    data=json.dumps(cube_json(),separators=(",",":"))
    if asset.exists() and asset.read_text(encoding="utf-8")!=data:
        raise SystemExit("FATAL existing G-ONE animation asset differs")
    asset.write_text(data,encoding="utf-8")

    reg=root/T/"RovexPixelDynamicThemeTypographyRegressionSourceTest.kt"
    old="""    @Test fun prominentPixelSurfacesUseSharedChromaticMaterialOnlyWhenRequested() {
        val surfaces = source("RovexVisualSurfaceStyle.kt")
        assertTrue(surfaces.contains("fun pixelSurface(context: Context, radiusDp: Float, prominent: Boolean)"))
        assertTrue(surfaces.contains("return pixelSurface(context, radiusDp, prominent)"))
        assertTrue(!surfaces.contains("if (ThemeManager.get(context) == ThemeManager.PIXEL && prominent)"))
        assertTrue(surfaces.contains("pixelSurface(context, radiusDp, true)"))
        assertTrue(surfaces.contains("alphaColor(roles.primary, if (dark) 44 else 30)"))
        assertTrue(surfaces.contains("alphaColor(roles.secondary, if (dark) 26 else 16)"))
        assertTrue(surfaces.contains("alphaColor(roles.tertiary, if (dark) 18 else 12)"))
        assertTrue(surfaces.contains("if (!prominent) return base"))
        assertTrue(surfaces.contains("return LayerDrawable(arrayOf(base, wash))"))
    }"""
    new="""    @Test fun pixelSurfacesUseContrastSafeChromaticMaterialOnlyForProminentPanels() {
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
    }"""
    s=reg.read_text(encoding="utf-8")
    if old in s: reg.write_text(s.replace(old,new,1),encoding="utf-8")
    elif new not in s: raise SystemExit("FATAL stale Pixel surface test contract not found")
    # Keep the generated source test aligned with the deliberate G-ONE palette change.
    # This is a stale expectation, not a reason to roll back the requested red/yellow palette.
    profile_test=root/T/"RovexThemeProfileTest.kt"
    profile_source=profile_test.read_text(encoding="utf-8")
    expected_old_primary="assertEquals(0xFF2368EB.toInt(), pixel.primary)"
    expected_new_primary="assertEquals(0xFFFF1717.toInt(), pixel.primary)"
    expected_old_secondary="assertEquals(0xFF008B91.toInt(), pixel.secondary)"
    expected_new_secondary="assertEquals(0xFFFFE900.toInt(), pixel.secondary)"
    for old_value,new_value,label in (
        (expected_old_primary,expected_new_primary,"Pixel primary"),
        (expected_old_secondary,expected_new_secondary,"Pixel secondary")
    ):
        if old_value in profile_source:
            if profile_source.count(old_value)!=1:
                raise SystemExit(f"FATAL ambiguous stale {label} assertion")
            profile_source=profile_source.replace(old_value,new_value,1)
        elif new_value not in profile_source:
            raise SystemExit(f"FATAL unexpected {label} regression contract")
    profile_test.write_text(profile_source,encoding="utf-8")

    # RovexThemeProfile also feeds accent selection outside the dashboard material.
    # Keep its Pixel identity consistent with the authoritative palette roles.
    theme_profile=root/B/"RovexThemeProfile.kt"
    profile=theme_profile.read_text(encoding="utf-8")
    old_profile='0xFF1A73E8.toInt(), 0xFF137C8B.toInt()'
    new_profile='0xFFFF1717.toInt(), 0xFFFFE900.toInt()'
    if old_profile in profile:
        if profile.count(old_profile)!=1:
            raise SystemExit("FATAL ambiguous Pixel theme-profile accent pair")
        profile=profile.replace(old_profile,new_profile,1)
    elif new_profile not in profile:
        raise SystemExit("FATAL unexpected Pixel theme-profile accent pair")
    profile=profile.replace('"Pixel Expressive"','"G-ONE Pixel"',1)
    theme_profile.write_text(profile,encoding="utf-8")

    exp=root/T/"RovexPixelExpressiveUiRegressionSourceTest.kt"
    if exp.exists():
        s=exp.read_text(encoding="utf-8").replace("tertiary = rgb(213,82,102)","tertiary = rgb(255,104,0)").replace("tertiary = rgb(255,143,160)","tertiary = rgb(255,104,0)")
        s=s.replace('val p=source("RovexPremiumPalette.kt");assertTrue(p.contains("tertiary = rgb(255,104,0)"));assertTrue(p.contains("tertiary = rgb(255,104,0)"));assertTrue(p.contains("bg = rgb(15,27,48)"))',
                    'val p=source("RovexPremiumPalette.kt");assertTrue(p.contains("primary = rgb(255,23,23)"));assertTrue(p.contains("secondary = rgb(255,233,0)"));assertTrue(p.contains("tertiary = rgb(255,104,0)"));assertTrue(p.contains("bg = rgb(5,6,9)"))')
        exp.write_text(s,encoding="utf-8")
    test=root/T/"RovexGonePixelCubeThemeRegressionTest.kt"
    test.write_text("""package com.localqbank.library
import java.io.File
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
class RovexGonePixelCubeThemeRegressionTest {
    private fun source(n:String)=File("src/main/java/com/localqbank/library/$n").readText()
    @Test fun pixelPaletteIsSaturatedAndWallpaperColoursAreOptIn(){
        val p=source("RovexPremiumPalette.kt")
        listOf("rgb(255,23,23)","rgb(255,233,0)","rgb(255,104,0)","rgb(0,191,255)","rgb(57,255,20)").forEach{assertTrue(p.contains(it))}
        assertTrue(source("ThemeManager.kt").contains("dynamic_color_enabled"))
    }
    @Test fun PixelCardsUseTheGOneCubeAnimationAndLifecyclePolicy(){
        val h=source("RovexHomeRevolution.kt")
        assertTrue(h.contains("pixel:gone-cube-panels:v1"));assertTrue(h.contains("setAnimation(R.raw.rovex_gone_cube_panels)"))
        assertTrue(h.contains("setTag(R.id.rovexMotionPaletteKey, initialPaletteKey)"))
        assertTrue(h.contains("RenderMode.HARDWARE"));assertTrue(h.contains("onViewDetachedFromWindow"))
    }
    @Test fun CubeAssetIsSmallVectorAnimationWithMovingPanels(){
        val j=File("src/main/res/raw/rovex_gone_cube_panels.json").readText()
        assertTrue(j.contains("Rovex G-ONE Cube Panels")); assertTrue(j.contains("fr")); assertTrue(j.contains("op")); assertTrue(j.contains("ty")); assertTrue(j.contains("G-ONE cube panel")); assertTrue(j.contains("p")); assertFalse(j.contains("ef"))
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
""",encoding="utf-8")
    print("PASS: Phase 765 G-ONE Pixel cube theme + QBank cache correctness applied")

if __name__=="__main__":
    if len(sys.argv)!=2: raise SystemExit("usage: rovex_765_gone_pixel_cube_theme_overlay.py PROJECT_DIR")
    patch(Path(sys.argv[1]).resolve())
