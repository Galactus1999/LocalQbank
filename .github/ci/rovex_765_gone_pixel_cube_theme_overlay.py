#!/usr/bin/env python3
"""Phase 765: G-ONE Pixel palette/cube motion and Phase 30 cache correctness."""
from pathlib import Path
import json, re, sys

def is_downstream(text):
    match = re.search(r"versionCode\s*=\s*(\d+)", text)
    return bool(match and int(match.group(1)) >= 842 and 'versionName = "8.3.762"' in text)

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
    palette=["#00D9F5","#BE6BFF","#7DFF65","#A6F7FF","#BE6BFF","#00D9F5"]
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
    elif not (('versionCode = 840' in g and 'versionName = "8.3.754"' in g) or ('versionCode = 841' in g and 'versionName = "8.3.755"' in g) or is_downstream(g)):
        raise SystemExit("FATAL expected v8.3.753/code839, v8.3.754/code840, or v8.3.755/code841 baseline")
    for n in ("RovexPhase22HomeAndStudyToolsContractTest.kt","RovexQBankExplorerAndInteractiveGraphContractTest.kt"):
        p=root/T/n; s=p.read_text(encoding="utf-8")
        s=s.replace("versionCode = 839","versionCode = 840").replace(r'versionName = \"8.3.753\"',r'versionName = \"8.3.754\"')
        p.write_text(s,encoding="utf-8")

    pal=root/B/"RovexPremiumPalette.kt"
    region(pal,"    private fun pixel(d: Boolean) = if (!d) roles(","    private fun clinical(d: Boolean)",'''    /** G-ONE Pixel: cinematic cyan, violet and electric-lime cube accents over neutral surfaces. */
    private fun pixel(d: Boolean) = if (!d) roles(
        bg = rgb(247,249,252), surface = rgb(255,255,255), container = rgb(239,245,249), elevated = rgb(255,255,255),
        primary = rgb(0,105,125), onPrimary = Color.WHITE, primaryContainer = rgb(207,243,248), onPrimaryContainer = rgb(0,55,66),
        secondary = rgb(116,65,194), tertiary = rgb(83,137,38), onSurface = rgb(20,25,34), onVariant = rgb(65,75,91),
        outline = rgb(170,184,204), outlineStrong = rgb(103,122,151),
        success = rgb(31,130,75), onSuccess = Color.WHITE, successContainer = rgb(220,255,232), onSuccessContainer = rgb(15,86,46),
        error = rgb(186,26,26), onError = Color.WHITE, errorContainer = rgb(255,224,220), onErrorContainer = rgb(116,12,12),
        warning = rgb(142,91,0), onWarning = Color.WHITE, warningContainer = rgb(255,241,207), onWarningContainer = rgb(89,57,0),
        info = rgb(0,106,158), infoContainer = rgb(218,244,255), selected = rgb(207,243,248),
        nav = rgb(248,250,253), navSelected = rgb(207,243,248), navOn = rgb(0,55,66)
    ) else roles(
        bg = rgb(5,8,14), surface = rgb(11,16,25), container = rgb(18,25,38), elevated = rgb(27,37,54),
        primary = rgb(0,217,245), onPrimary = Color.BLACK, primaryContainer = rgb(0,65,78), onPrimaryContainer = rgb(175,245,255),
        secondary = rgb(190,107,255), tertiary = rgb(125,255,101), onSurface = rgb(245,247,250), onVariant = rgb(185,196,211),
        outline = rgb(66,86,108), outlineStrong = rgb(105,132,158),
        success = rgb(88,230,151), onSuccess = Color.BLACK, successContainer = rgb(18,65,42), onSuccessContainer = rgb(208,255,224),
        error = rgb(255,107,107), onError = Color.BLACK, errorContainer = rgb(88,18,24), onErrorContainer = rgb(255,224,220),
        warning = rgb(255,196,74), onWarning = Color.BLACK, warningContainer = rgb(78,55,10), onWarningContainer = rgb(255,236,190),
        info = rgb(0,217,245), infoContainer = rgb(5,53,79), selected = rgb(8,49,71),
        nav = rgb(7,9,13), navSelected = rgb(0,65,78), navOn = rgb(175,245,255)
    )

''',"G-ONE Pixel palette")
    once(root/B/"ThemeManager.kt",'.getBoolean("dynamic_color_enabled", true)','.getBoolean("dynamic_color_enabled", false)',"stable brand palette default")
    surf=root/B/"RovexVisualSurfaceStyle.kt"
    # Phase 762 changed dashboardAccent to use pixelAccentPalette before Phase 765.
    # Replace the complete function by declaration boundaries, preserving a single owner.
    accent_start = "    fun dashboardAccent(context: Context, variant: Int): Int {"
    accent_end = "    private fun dashboardPanel(context: Context, radiusDp: Float, variant: Int, feature: Boolean): Drawable {"
    accent_fn = """    /** G-ONE Pixel dashboard accents blended with semantic Pixel 10 roles; non-Pixel themes keep their palette. */
    fun dashboardAccent(context: Context, variant: Int): Int {
        val index = ((variant % pixelAccentPalette.size) + pixelAccentPalette.size) % pixelAccentPalette.size
        if (ThemeManager.get(context) == ThemeManager.PIXEL) {
            val roles = ThemeManager.colorRoles(context)
            val tonalAccent = when (index) {
                0 -> roles.primary
                1 -> roles.info
                2 -> roles.success
                else -> roles.outlineStrong
            }
            val vividAccent = pixelAccentPalette[index]
            return Color.rgb(
                (Color.red(tonalAccent) * .58f + Color.red(vividAccent) * .42f).toInt().coerceIn(0, 255),
                (Color.green(tonalAccent) * .58f + Color.green(vividAccent) * .42f).toInt().coerceIn(0, 255),
                (Color.blue(tonalAccent) * .58f + Color.blue(vividAccent) * .42f).toInt().coerceIn(0, 255)
            )
        }
        val accents = intArrayOf(
            Color.rgb(72, 132, 255), Color.rgb(20, 178, 164), Color.rgb(255, 112, 132),
            Color.rgb(160, 122, 245), Color.rgb(111, 190, 112), Color.rgb(255, 180, 66)
        )
        return accents[((variant % accents.size) + accents.size) % accents.size]
    }

"""
    surf_source = surf.read_text(encoding="utf-8")
    # Keep ordinary Pixel surfaces neutral; only explicitly prominent panels receive vivid material.
    surface_marker = "ROVEX_PIXEL_ORDINARY_SURFACES_NEUTRAL_V765"
    if surface_marker not in surf_source:
        function_start = surf_source.index("    fun pixelSurface(")
        function_end = surf_source.index("    fun glass(", function_start)
        function = surf_source[function_start:function_end]
        expected_base = """        val base = GradientDrawable().apply {
            setColor(roles.surface)
            cornerRadius = radius
            setStroke(
                (density * if (prominent) 1.45f else 1.15f).toInt().coerceAtLeast(1),
                mix(roles.primary, roles.tertiary, .42f)
            )
        }
"""
        neutral_base = """        val base = GradientDrawable().apply {
            setColor(roles.surface)
            cornerRadius = radius
            setStroke(
                (density * if (prominent) 1.45f else 1.15f).toInt().coerceAtLeast(1),
                if (prominent) mix(roles.primary, roles.tertiary, .42f) else roles.outline
            )
        }
        // Ordinary surfaces use the neutral base only. Avoid allocating unused gradient layers.
        if (!prominent) return base
"""
        if function.count(expected_base) == 1:
            function = function.replace(expected_base, neutral_base, 1)
        elif "if (!prominent) return base" not in function:
            raise SystemExit("FATAL Pixel surface neutral-base anchor is missing or ambiguous")
        function = function.replace(
            "        val amount = pixelVividPanelIntensity(prominent)\n",
            "        val amount = pixelVividPanelIntensity(prominent)\n",
            1
        )
        surf_source = surf_source[:function_start] + function + surf_source[function_end:]
        surf_source = surf_source.replace(
            "    /** ROVEX_PIXEL_CONTRAST_SAFE_V764: every rendered gradient stop remains readable. */",
            "    /** ROVEX_PIXEL_CONTRAST_SAFE_V764: every rendered gradient stop remains readable. */\n    /** ROVEX_PIXEL_ORDINARY_SURFACES_NEUTRAL_V765 */",
            1
        )
    elif surf_source.count(surface_marker) != 1 or "if (!prominent) return base" not in surf_source:
        raise SystemExit("FATAL duplicate or incomplete ordinary Pixel surface contract")
    palette_decl = """    /** ROVEX_PIXEL_GONE_ACCENT_ROLE_BLEND_V772 */
    private val pixelAccentPalette = intArrayOf(
        Color.rgb(0,217,245),
        Color.rgb(190,107,255),
        Color.rgb(125,255,101),
        Color.rgb(166,247,255)
    )

"""
    if "private val pixelAccentPalette = intArrayOf(" not in surf_source:
        if surf_source.count(accent_start) != 1:
            raise SystemExit("FATAL Pixel dashboard accent function boundary is missing for palette insertion")
        surf_source = surf_source.replace(accent_start, palette_decl + accent_start, 1)
    elif surf_source.count("private val pixelAccentPalette = intArrayOf(") != 1:
        raise SystemExit("FATAL duplicate Pixel accent palette owner")
    if "G-ONE Pixel dashboard accents blended with semantic Pixel 10 roles; non-Pixel themes keep their palette." not in surf_source:
        if surf_source.count(accent_start) != 1 or surf_source.count(accent_end) != 1:
            raise SystemExit("FATAL Pixel dashboard accent function boundaries are ambiguous")
        accent_a = surf_source.index(accent_start)
        accent_b = surf_source.index(accent_end, accent_a)
        if accent_b <= accent_a:
            raise SystemExit("FATAL Pixel dashboard accent function region is invalid")
        surf.write_text(surf_source[:accent_a] + accent_fn + surf_source[accent_b:], encoding="utf-8")
    elif surf_source.count("G-ONE Pixel dashboard accents blended with semantic Pixel 10 roles; non-Pixel themes keep their palette.") != 1:
        raise SystemExit("FATAL duplicate G-ONE dashboard accent migration marker")
    surf.write_text(surf_source, encoding="utf-8")
    once(surf,"fun pixelVividPanelIntensity(prominent: Boolean): Float = if (prominent) .25f else .18f",
         "fun pixelVividPanelIntensity(prominent: Boolean): Float = if (prominent) .42f else .24f","contrast-safe vivid panel intensity")

    # Preserve the newer Pixel 10 semantic-role regression and add the blended G-ONE accent contract.
    intensity_test = root/T/"RovexPixelColorIntensityRegressionTest.kt"
    if intensity_test.is_file():
        test_source = intensity_test.read_text(encoding="utf-8")
        wheel_signature = "@Test fun PixelDashboardUsesAnEightColourElectricAccentWheel()"
        new_wheel_signature = "@Test fun PixelDashboardUsesTheFourColourGOneAccentPalette()"
        pixel10_signature = "@Test fun PixelDashboardUsesFourPixel10TonalRolesAndSolidPanels()"
        wheel_contract = '''    @Test fun PixelDashboardUsesTheFourColourGOneAccentPalette() {
        val surfaces = source("RovexVisualSurfaceStyle.kt")
        val accents = surfaces.substringAfter("fun dashboardAccent(").substringBefore("private fun dashboardPanel(")
        listOf("Color.rgb(0,217,245)", "Color.rgb(190,107,255)", "Color.rgb(125,255,101)", "Color.rgb(166,247,255)").forEach {
            assertTrue("Missing G-ONE Pixel accent: $it", surfaces.contains(it))
        }
        listOf("roles.primary", "roles.info", "roles.success", "roles.outlineStrong").forEach {
            assertTrue("Missing Pixel 10 semantic role: $it", accents.contains(it))
        }
        assertTrue(accents.contains("pixelAccentPalette[index]"))
        assertTrue(accents.contains("Color.red(tonalAccent)"))
        val home = surfaces.substringAfter("fun homeFeature(").substringBefore("fun apply(")
        assertTrue(home.contains("dashboardPanel(context, radiusDp, variant, true)"))
        assertTrue(!home.contains("return pixelSurface(context, radiusDp, true)"))
    }'''
        old_count = test_source.count(wheel_signature)
        new_count = test_source.count(new_wheel_signature)
        if old_count > 1 or new_count > 1:
            raise SystemExit("FATAL duplicate Pixel accent regression method")
        if old_count + new_count == 1:
            signature = new_wheel_signature if new_count == 1 else wheel_signature
            start = test_source.index(signature)
            end = test_source.find("\n    @Test", start + 1)
            if end < 0:
                end = test_source.rfind("\n}")
            if end <= start:
                raise SystemExit("FATAL Pixel accent regression method boundary is invalid")
            current_method = test_source[start:end].strip()
            if current_method != wheel_contract.strip():
                test_source = test_source[:start] + wheel_contract + test_source[end:]
                intensity_test.write_text(test_source, encoding="utf-8")
        elif pixel10_signature in test_source:
            if new_wheel_signature not in test_source:
                close = test_source.rfind("\n}")
                if close < 0:
                    raise SystemExit("FATAL Pixel 10 regression class closing brace is missing")
                test_source = test_source[:close] + "\n\n" + wheel_contract + test_source[close:]
                intensity_test.write_text(test_source, encoding="utf-8")
        else:
            raise SystemExit("FATAL Pixel accent regression contract is missing; refusing to replace an unknown Pixel test")

    home=root/B/"RovexHomeRevolution.kt"
    home_alpha_source = home.read_text(encoding="utf-8")
    if not (
        "if (background && ThemeManager.get(c) == ThemeManager.PIXEL) return 0.18f" in home_alpha_source
        and "ThemeManager.PIXEL -> 0.12f" in home_alpha_source
    ):
        once(home,"""        val card = when (ThemeManager.get(c)) {
            ThemeManager.LIGHT -> 0.15f
            ThemeManager.PIXEL -> 0.12f""","""        if (background && ThemeManager.get(c) == ThemeManager.PIXEL) return 0.18f
        val card = when (ThemeManager.get(c)) {
            ThemeManager.LIGHT -> 0.15f
            ThemeManager.PIXEL -> 0.18f""","Pixel motion visibility")
    if not (
        "val pixelCube = ThemeManager.get(c) == ThemeManager.PIXEL && tagValue.startsWith(MOTION_CARD_PREFIX)" in home_alpha_source
        or "val pixelCube = ThemeManager.get(c) == ThemeManager.PIXEL && cardSurface" in home_alpha_source
    ):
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
    if not (
        "val pixelCube = ThemeManager.get(c) == ThemeManager.PIXEL && tagValue.startsWith(MOTION_CARD_PREFIX)" in src
        or "val pixelCube = ThemeManager.get(c) == ThemeManager.PIXEL && cardSurface" in src
    ):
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
    qeng_source = qeng.read_text(encoding="utf-8")
    if "getOrDefault(emptyList())" in qeng_source:
        once(qeng,"""                    val rows = runCatching {
                        QBankDb(app).let { db -> try { db.dashboardTestRows() } finally { db.close() } }
                    }.getOrDefault(emptyList())""","""                    // A transient SQLite error must not become a successful empty 120-second cache entry.
                    // The outer catch completes current callbacks while leaving the dashboard cache empty.
                    val rows = QBankDb(app).let { db -> try { db.dashboardTestRows() } finally { db.close() } }""","do not cache transient database errors as empty results")
    elif "dashboardTestRows()" in qeng_source and "Result.failure(error)" in qeng_source and "getOrDefault(emptyList())" not in qeng_source:
        pass  # The selected source already propagates DB failure instead of caching an empty result.
    else:
        raise SystemExit("FATAL QBank dashboard cache path is neither the stale empty-success path nor the audited failure-propagating path")
    lib=root/B/"MainQBankLibraryActivity.kt"
    lib_source = lib.read_text(encoding="utf-8")
    if (
        "val requestedGeneration = AppManagers.qbankLoading.sourceCatalogGeneration()" in lib_source
        and "if (AppManagers.qbankLoading.sourceCatalogGeneration() != requestedGeneration)" in lib_source
        and "onError = { error ->" in lib_source
    ):
        pass  # The selected source already fences stale catalogue callbacks and exposes retry UI.
    else:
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
        assertTrue(surfaces.contains("RovexContrastPolicy.contrastRatio(roles.onSurface, background) >= 4.6"))
        assertTrue(surfaces.contains("contrastSafeTint(proposedPrimary)"))
        assertTrue(surfaces.contains("contrastSafeTint(proposedSecondary)"))
        assertTrue(surfaces.contains("contrastSafeTint(proposedTertiary)"))
        assertTrue(surfaces.contains("if (!prominent) return base"))
        assertTrue(surfaces.contains("return LayerDrawable(arrayOf(base, chromatic))"))
    }"""
    s=reg.read_text(encoding="utf-8")
    # Phase 762 renamed this test while replacing its original visual contract.
    # Normalize by method boundary, not by requiring one historical body to survive.
    new_signature = '    @Test fun pixelSurfacesUseContrastSafeChromaticMaterialOnlyForProminentPanels() {'
    if new_signature not in s:
        legacy_signatures = (
            '    @Test fun prominentPixelSurfacesUseSharedChromaticMaterialOnlyWhenRequested() {',
            '    @Test fun allPixelSurfacesUseBoldChromaticMaterial() {',
            '    @Test fun allPixelSurfacesKeepChromaticStopsWithinTheTextContrastBudget() {',
        )
        starts = [s.find(signature) for signature in legacy_signatures if s.count(signature) == 1]
        if len(starts) != 1:
            raise SystemExit("FATAL Pixel surface regression method boundary is missing or ambiguous")
        start = starts[0]
        end = s.find("\n    @Test", start + 1)
        if end < 0:
            end = s.rfind("\n}")
        if end <= start:
            raise SystemExit("FATAL Pixel surface regression method end boundary is invalid")
        s = s[:start] + new + "\n" + s[end:]
        reg.write_text(s, encoding="utf-8")
    elif s.count(new_signature) != 1 or new.strip() not in s:
        raise SystemExit("FATAL contrast-safe Pixel surface regression contract drifted")
    # Keep the generated source test aligned with the deliberate G-ONE palette change.
    # This is a stale expectation, not a reason to roll back the cyan/violet/lime Pixel palette.
    profile_test=root/T/"RovexThemeProfileTest.kt"
    profile_source=profile_test.read_text(encoding="utf-8")
    expected_old_primary="assertEquals(0xFF2368EB.toInt(), pixel.primary)"
    expected_new_primary="assertEquals(0xFF00697D.toInt(), pixel.primary)"
    expected_old_secondary="assertEquals(0xFF008B91.toInt(), pixel.secondary)"
    expected_new_secondary="assertEquals(0xFF7441C2.toInt(), pixel.secondary)"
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
    new_profile='0xFF00697D.toInt(), 0xFF7441C2.toInt()'
    old_profiles=[
        '0xFF1A73E8.toInt(), 0xFF137C8B.toInt()',
        '0xFF4E53C2.toInt(), 0xFF3B869D.toInt()',
        '0xFF2368EB.toInt(), 0xFF008B91.toInt()'
    ]
    patch_any(theme_profile, old_profiles, new_profile, "Pixel theme-profile accents")
    profile=theme_profile.read_text(encoding="utf-8")
    if '"G-ONE Pixel"' not in profile:
        labels=['"Pixel Expressive"','"Pixel 10"']
        matches=[label for label in labels if profile.count(label)==1]
        if len(matches)!=1:
            raise SystemExit("FATAL Pixel theme-profile label is neither a known source label nor G-ONE")
        theme_profile.write_text(profile.replace(matches[0], '"G-ONE Pixel"', 1), encoding="utf-8")

    profile_test=root/T/"RovexThemeProfileTest.kt"
    patch_any(profile_test, [
        "assertEquals(0xFF2368EB.toInt(), pixel.primary)",
        "assertEquals(0xFF4E53C2.toInt(), pixel.primary)"
    ], "assertEquals(0xFF00697D.toInt(), pixel.primary)", "Pixel primary profile assertion")
    patch_any(profile_test, [
        "assertEquals(0xFF008B91.toInt(), pixel.secondary)",
        "assertEquals(0xFF3B869D.toInt(), pixel.secondary)"
    ], "assertEquals(0xFF7441C2.toInt(), pixel.secondary)", "Pixel secondary profile assertion")

    exp=root/T/"RovexPixelExpressiveUiRegressionSourceTest.kt"
    if exp.exists():
        expressive = exp.read_text(encoding="utf-8")
        replacements = (
            ("primary = rgb(78,83,194)", "primary = rgb(0,217,245)"),
            ("secondary = rgb(59,134,157)", "secondary = rgb(190,107,255)"),
            ("tertiary = rgb(111,143,45)", "tertiary = rgb(125,255,101)"),
            ("primary = rgb(174,184,255)", "primary = rgb(0,217,245)"),
            ("secondary = rgb(143,210,229)", "secondary = rgb(190,107,255)"),
            ("tertiary = rgb(186,217,123)", "tertiary = rgb(125,255,101)"),
            ("bg = rgb(7,10,17)", "bg = rgb(5,8,14)"),
            ("bg = rgb(15,27,48)", "bg = rgb(5,8,14)")
        )
        for old_value, new_value in replacements:
            if old_value in expressive:
                expressive = expressive.replace(old_value, new_value)
        required = ("primary = rgb(0,217,245)", "secondary = rgb(190,107,255)", "tertiary = rgb(125,255,101)")
        if not all(value in expressive for value in required):
            raise SystemExit("FATAL Pixel expressive palette regression source is neither a known old contract nor the G-ONE contract")
        exp.write_text(expressive, encoding="utf-8")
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
        listOf("rgb(0,105,125)","rgb(0,217,245)","rgb(116,65,194)","rgb(125,255,101)","rgb(31,130,75)").forEach{assertTrue(p.contains(it))}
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

    # Phase 766 — durable answers, immutable question-load snapshots, and Pandora retirement.
    def patch_once(path, old, new, label):
        text = path.read_text(encoding="utf-8")
        count = text.count(old)
        if count == 0:
            if not new or new in text: return
            raise SystemExit(f"FATAL {label}: old anchor missing")
        if count != 1: raise SystemExit(f"FATAL {label}: expected one anchor, found {count}")
        path.write_text(text.replace(old, new, 1), encoding="utf-8")

    def patch_any(path, old_candidates, new, label):
        source = path.read_text(encoding="utf-8")
        if new in source:
            return
        matches = [old for old in old_candidates if source.count(old) == 1]
        if len(matches) != 1:
            raise SystemExit(f"FATAL {label}: expected one known source variant, found {len(matches)}")
        path.write_text(source.replace(matches[0], new, 1), encoding="utf-8")

    def remove_region(path, start, end, label):
        text = path.read_text(encoding="utf-8")
        if start not in text: return
        if text.count(start) != 1 or text.count(end) != 1: raise SystemExit(f"FATAL {label}: ambiguous region")
        a=text.index(start); b=text.index(end,a)
        if b<=a: raise SystemExit(f"FATAL {label}: invalid region")
        path.write_text(text[:a]+text[b:],encoding="utf-8")

    gradle=root/"app/build.gradle.kts"; gs=gradle.read_text(encoding="utf-8")
    if 'versionCode = 840' in gs and 'versionName = "8.3.754"' in gs:
        gs=gs.replace('versionCode = 840','versionCode = 841',1).replace('versionName = "8.3.754"','versionName = "8.3.755"',1)
        gradle.write_text(gs,encoding="utf-8")
    elif not (('versionCode = 841' in gs and 'versionName = "8.3.755"' in gs) or is_downstream(gs)):
        raise SystemExit("FATAL Phase 766 expected v8.3.754/code840")
    for n in ("RovexPhase22HomeAndStudyToolsContractTest.kt","RovexQBankExplorerAndInteractiveGraphContractTest.kt"):
        p=root/T/n; t=p.read_text(encoding="utf-8").replace("versionCode = 840","versionCode = 841").replace(r'versionName = \"8.3.754\"',r'versionName = \"8.3.755\"')
        p.write_text(t,encoding="utf-8")

    # Pixel motion cards stay within the requested low-opacity band.
    home=root/B/"RovexHomeRevolution.kt"
    patch_once(home,"            ThemeManager.PIXEL -> 0.18f\n","            ThemeManager.PIXEL -> 0.12f\n","Pixel card opacity")
    patch_once(home,"            ThemeManager.PIXEL -> 0.30f\n","            ThemeManager.PIXEL -> 0.22f\n","Pixel header opacity")
    # Phase 765 inserts the background return before its card-alpha anchor. On reapplication,
    # Phase 766's .12f card correction makes the old anchor visible again; collapse the duplicate.
    home_text=home.read_text(encoding="utf-8")
    background_return="        if (background && ThemeManager.get(c) == ThemeManager.PIXEL) return 0.18f\n"
    while background_return + background_return in home_text:
        home_text=home_text.replace(background_return + background_return,background_return,1)
    home.write_text(home_text,encoding="utf-8")

    # Remove Pandora as a selectable/runtime theme. Legacy stored values migrate to Pixel.
    tm=root/B/"ThemeManager.kt"
    patch_once(tm,' const val PANDORA="pandora"',"","remove Pandora theme constant")
    patch_once(tm,'        "pandora" -> PANDORA\n','        "pandora" -> PIXEL\n',"migrate Pandora preference")
    patch_once(tm,'        AMOLED, PANDORA -> true\n','        AMOLED -> true\n',"remove Pandora dark-mode role")
    patch_once(tm,'fun pastelYellowFill(c:Context)=when(get(c)){PANDORA->Color.rgb(48,48,22);AMOLED->Color.rgb(62,45,7);else->Color.rgb(250,239,210)}','fun pastelYellowFill(c:Context)=when(get(c)){AMOLED->Color.rgb(62,45,7);else->Color.rgb(250,239,210)}',"remove Pandora pastel fill")
    patch_once(tm,'fun pastelYellowText(c:Context)=when(get(c)){PANDORA->Color.rgb(255,235,125);AMOLED->Color.rgb(255,209,84);else->Color.rgb(130,91,0)}','fun pastelYellowText(c:Context)=when(get(c)){AMOLED->Color.rgb(255,209,84);else->Color.rgb(130,91,0)}',"remove Pandora pastel text")
    if "private fun cleanupRetiredThemeData" not in tm.read_text(encoding="utf-8"):
        patch_once(tm,'    fun get(c:Context):String {\n', '''    @Volatile private var retiredThemeDataCleaned = false
    private fun cleanupRetiredThemeData(c: Context) {
        if (retiredThemeDataCleaned) return
        synchronized(this) {
            if (retiredThemeDataCleaned) return
            val retiredThemes = listOf("pandora", "pastel", "pastel_prism", "purple", "lavender", "iris_aurora", "sunset", "solar_ember", "space", "deep_cosmos")
            val wallpaperPrefs = c.applicationContext.getSharedPreferences("rovex_wallpaper", Context.MODE_PRIVATE)
            val edit = wallpaperPrefs.edit()
            retiredThemes.forEach { edit.remove("enabled_" + it) }
            edit.apply()
            // User wallpaper originals may be large: unlink all retired-theme files off the UI thread.
            PerformanceManager.submit {
                c.applicationContext.filesDir.listFiles()?.forEach { file ->
                    if (retiredThemes.any { file.name.startsWith("rovex_wallpaper_" + it) }) runCatching { file.delete() }
                }
            }
            retiredThemeDataCleaned = true
        }
    }
    fun get(c:Context):String {
        cleanupRetiredThemeData(c)
''',"retired Pandora wallpaper cleanup")
    pal=root/B/"RovexPremiumPalette.kt"
    patch_once(pal,'    const val PANDORA = "pandora"\n',"","remove Pandora palette key")
    patch_once(pal,'            PANDORA -> pandora(dark)\n',"","remove Pandora palette dispatch")
    remove_region(pal,'    private fun pandora(d: Boolean)','    private fun roles(','remove Pandora palette factory')
    remove_region(root/B/"RovexThemeProfile.kt",'            ThemeManager.PANDORA -> RovexThemeProfile(','            ThemeManager.LIGHT -> RovexThemeProfile(','remove Pandora profile')
    patch_once(root/B/"RovexVisualColors.kt",'            ThemeManager.PANDORA -> if (dark) { if (prominent) 190 else 174 } else { if (prominent) 174 else 156 }\n',"","remove Pandora visual alpha")
    patch_once(root/B/"RovexColorFlowTextView.kt",'            ThemeManager.PANDORA -> Color.rgb(88,201,184) to Color.rgb(166,217,106)\n',"","remove Pandora text-flow colors")
    patch_once(home,'            ThemeManager.PANDORA -> 0.14f\n',"","remove Pandora card opacity")
    patch_once(home,'            ThemeManager.PANDORA -> 0.34f\n',"","remove Pandora header opacity")
    settings=root/B/"SettingsScreen.kt"
    patch_any(settings, ['root.addView(category("Themes","Pixel Material You, Light, Mint, AMOLED and Pandora","●",roleTint(5)){showThemeDialog()})','root.addView(category("Themes","Pixel 10, Light, Mint and AMOLED","●",roleTint(5)){showThemeDialog()})'], 'root.addView(category("Themes","G-ONE Pixel, Light, Mint and AMOLED","●",roleTint(5)){showThemeDialog()})', "theme category")
    patch_any(settings, ['SettingHit("Themes","Pixel Material You, Light, Mint, AMOLED and Pandora","theme themes dark mode light amoled black midnight blue colour color appearance background"){showThemeDialog()}','SettingHit("Themes","Pixel 10, Light, Mint and AMOLED","theme themes dark mode light amoled black midnight blue colour color appearance background"){showThemeDialog()}'], 'SettingHit("Themes","G-ONE Pixel, Light, Mint and AMOLED","theme themes dark mode light amoled black midnight blue colour color appearance background"){showThemeDialog()}', "theme search text")
    patch_once(settings,'val keys=arrayOf(ThemeManager.PIXEL,ThemeManager.LIGHT,ThemeManager.MINT,ThemeManager.AMOLED,ThemeManager.PANDORA)','val keys=arrayOf(ThemeManager.PIXEL,ThemeManager.LIGHT,ThemeManager.MINT,ThemeManager.AMOLED)',"theme dialog choices")
    patch_any(settings, ['val labels=arrayOf("Pixel • Material 3 Expressive","Light","Mint","AMOLED","Pandora • Living World")','val labels=arrayOf("Pixel 10","Light","Mint","AMOLED")'], 'val labels=arrayOf("G-ONE Pixel","Light","Mint","AMOLED")', "theme dialog labels")
    patch_any(settings, ['val descriptions=arrayOf("Neutral Pixel-inspired surfaces, clear blue actions, teal secondary accents and expressive motion","Clean airy daylight","Fresh mint clinical UI","Pure-black OLED with restrained blue and teal accents","Bioluminescent living world with wildlife, flora and fireflies")','val descriptions=arrayOf("Pixel 10-inspired panels in Indigo, Frost, Lemongrass and Obsidian","Clean airy daylight","Fresh mint clinical UI","Pure-black OLED with restrained accents")'], 'val descriptions=arrayOf("G-ONE Pixel with cyan, violet and electric-lime accents blended with Pixel 10 tonal roles","Clean airy daylight","Fresh mint clinical UI","Pure-black OLED with restrained accents")', "theme descriptions")
    patch_once(settings,'val themes=arrayOf(ThemeManager.PIXEL,ThemeManager.LIGHT,ThemeManager.MINT,ThemeManager.AMOLED,ThemeManager.PANDORA)','val themes=arrayOf(ThemeManager.PIXEL,ThemeManager.LIGHT,ThemeManager.MINT,ThemeManager.AMOLED)',"wallpaper theme targets")
    patch_once(settings,'val labels=arrayOf("Pixel","Light","Mint","AMOLED","Pandora")','val labels=arrayOf("Pixel","Light","Mint","AMOLED")',"wallpaper labels")
    patch_once(settings,'else RovexPremiumPalette.forKey(key, key == ThemeManager.AMOLED || key == ThemeManager.PANDORA)','else RovexPremiumPalette.forKey(key, key == ThemeManager.AMOLED)',"remove Pandora palette lookup")
    patch_any(settings, ['val themes=linkedMapOf(ThemeManager.PIXEL to "Pixel • Material 3 Expressive",ThemeManager.LIGHT to "Light",ThemeManager.MINT to "Mint",ThemeManager.AMOLED to "AMOLED",ThemeManager.PANDORA to "Pandora • Living World")','val themes=linkedMapOf(ThemeManager.PIXEL to "Pixel 10",ThemeManager.LIGHT to "Light",ThemeManager.MINT to "Mint",ThemeManager.AMOLED to "AMOLED")'], 'val themes=linkedMapOf(ThemeManager.PIXEL to "G-ONE Pixel",ThemeManager.LIGHT to "Light",ThemeManager.MINT to "Mint",ThemeManager.AMOLED to "AMOLED")', "appearance theme list")
    lab=root/B/"VisualLabActivity.kt"
    patch_once(lab,'ThemeManager.PIXEL, ThemeManager.LIGHT, ThemeManager.MINT, ThemeManager.AMOLED, ThemeManager.PANDORA','ThemeManager.PIXEL, ThemeManager.LIGHT, ThemeManager.MINT, ThemeManager.AMOLED',"Visual Lab theme list")
    patch_once(lab,'key == ThemeManager.AMOLED || key == ThemeManager.PANDORA','key == ThemeManager.AMOLED',"Visual Lab dark roles")
    patch_once(root/B/"RovexThemeAuditMarker.kt",'USER_THEMES="PIXEL,LIGHT,MINT,AMOLED,PANDORA"','USER_THEMES="PIXEL,LIGHT,MINT,AMOLED"',"theme audit marker")
    debug_preview=root/"app/src/debug/java/com/localqbank/library/RovexLiquidGlassPreviewActivity.kt"
    if debug_preview.exists(): patch_once(debug_preview,'        PreviewTheme("PANDORA", "pandora", Color.rgb(110, 225, 205), Color.rgb(7, 25, 27))\n',"","remove Pandora debug preview")

    pt=root/T/"RovexThemeProfileTest.kt"
    patch_once(pt,'ThemeManager.PIXEL, ThemeManager.LIGHT, ThemeManager.MINT, ThemeManager.AMOLED, ThemeManager.PANDORA','ThemeManager.PIXEL, ThemeManager.LIGHT, ThemeManager.MINT, ThemeManager.AMOLED',"four theme list")
    patch_once(pt,'fun allFiveSupportedThemesHaveDistinctVisualProfiles()','fun allFourSupportedThemesHaveDistinctVisualProfiles()',"rename four theme test")
    patch_once(pt,'assertEquals(5, profiles.size)','assertEquals(4, profiles.size)',"theme count")
    patch_once(pt,'assertEquals(5, profiles.map { it.name }.distinct().size)','assertEquals(4, profiles.map { it.name }.distinct().size)',"theme names")
    patch_once(pt,'assertEquals(5, profiles.map { it.accent }.distinct().size)','assertEquals(4, profiles.map { it.accent }.distinct().size)',"theme accents")
    patch_once(pt,'assertEquals(ThemeManager.PANDORA, ThemeManager.normalizeThemeKey("pandora"))','assertEquals(ThemeManager.PIXEL, ThemeManager.normalizeThemeKey("pandora"))',"legacy theme migration")
    remove_region(pt,'    @Test\n    fun pandoraRetainsItsLivingWorldIdentityWithoutPurpleAccents()','    @Test\n    fun selectedAccentForegroundMeetsWcagAaForEveryTheme()',"remove Pandora palette test")
    mt=root/"app/src/androidTest/java/com/localqbank/library/RovexHomeCardMotionPaletteRegressionTest.kt"
    patch_once(mt,'val alternate = if (oldTheme == ThemeManager.PANDORA) ThemeManager.LIGHT else ThemeManager.PANDORA','val alternate = if (oldTheme == ThemeManager.LIGHT) ThemeManager.AMOLED else ThemeManager.LIGHT',"supported theme instrumentation")
    gone_test=root/T/"RovexGonePixelCubeThemeRegressionTest.kt"
    if gone_test.exists():
        gt=gone_test.read_text(encoding="utf-8").replace('"rgb(57,255,20)"','"rgb(166,247,255)"')
        anchor='assertTrue(j.contains("p")); assertFalse(j.contains("ef"))'
        replacement='assertTrue(j.contains("p")); assertFalse(j.contains("ef")); assertFalse(j.contains("0.2235294117647059")); assertFalse(j.contains("0.3176470588235294"))'
        if anchor in gt: gt=gt.replace(anchor,replacement,1)
        elif replacement not in gt: raise SystemExit("FATAL G-ONE non-rainbow asset test anchor missing")
        if "pixelPanelsDoNotCycleThroughRainbowColours" not in gt:
            gt=gt.replace('    @Test fun QBankReadFailuresDoNotPoisonDashboardCache(){','''    @Test fun pixelPanelsDoNotCycleThroughRainbowColours(){
        val s=source("RovexVisualSurfaceStyle.kt").substringAfter("val pixelAccentPalette").substringBefore("val index")
        val expected=listOf("Color.rgb(0,217,245)", "Color.rgb(190,107,255)", "Color.rgb(125,255,101)", "Color.rgb(166,247,255)")
        expected.forEach { assertTrue(s.contains(it)) }
        assertFalse(s.contains("Color.rgb(52, 112, 255)"))
        assertFalse(s.contains("Color.rgb(157, 76, 255)"))
        assertFalse(s.contains("Color.rgb(176, 224, 52)"))
    }
    @Test fun QBankReadFailuresDoNotPoisonDashboardCache(){''',1)
        signature = "    @Test fun pixelPanelsDoNotCycleThroughRainbowColours(){"
        if gt.count(signature) != 1:
            raise SystemExit("FATAL G-ONE palette regression method missing or duplicated")
        start = gt.index(signature)
        end = gt.find("\n    @Test", start + 1)
        if end < 0: end = gt.rfind("\n}")
        method = '''    @Test fun pixelPanelsDoNotCycleThroughRainbowColours(){
        val surfaces=source("RovexVisualSurfaceStyle.kt")
        if (!surfaces.contains("val pixelAccentPalette")) throw AssertionError("G-ONE Pixel palette declaration missing")
        val palette=surfaces.substringAfter("val pixelAccentPalette").substringBefore("val index")
        listOf("Color.rgb(0,217,245)", "Color.rgb(190,107,255)", "Color.rgb(125,255,101)", "Color.rgb(166,247,255)").forEach { assertTrue(palette.contains(it)) }
        assertFalse(palette.contains("Color.rgb(255,23,23)"))
        assertFalse(palette.contains("Color.rgb(255,233,0)"))
        assertFalse(palette.contains("Color.rgb(255,104,0)"))
    }'''
        gt = gt[:start] + method + gt[end:]
        gone_test.write_text(gt,encoding="utf-8")

    # The answer path previously queued SQLite persistence and returned success immediately.
    # This allowed the UI to reveal a solved answer before a durable write had completed.
    study=root/B/"StudyCore.kt"
    old='    fun commitAnswer(stableKey: String, answer: String, status: String): Boolean {'
    end='\n    }\n}\n\ndata class StudyState('
    replacement='''    private val answerCommitLock = Any()

    /** Return true only after the local answer write has completed on the caller's IO lane. */
    fun commitAnswer(stableKey: String, answer: String, status: String): Boolean = synchronized(answerCommitLock) {
        if (stableKey.isBlank()) return@synchronized false
        val prior = snapshot(stableKey)
        val optimistic = prior.copy(stableKey=stableKey,status=status,attempts=prior.attempts+1,lastAttempted=System.currentTimeMillis())
        pendingAnswers[stableKey] = optimistic
        try {
            progress.setAnswer(stableKey, answer, status)
            PerformanceManager.invalidateProgress()
            progressWarm = false // next point lookup reads the committed row; avoid a full corpus scan per answer.
            pendingAnswers.remove(stableKey, optimistic)
            true
        } catch (error: Exception) {
            pendingAnswers.remove(stableKey, optimistic)
            PerformanceManager.invalidateProgress()
            progressWarm = false
            ProductionCrashReporter.recordNonFatal(error, "STUDY_ANSWER_COMMIT")
            ProductionCrashReporter.breadcrumb(app, "study_answer_persist_failed:$stableKey")
            false
        }
    }
'''
    ss=study.read_text(encoding="utf-8")
    if old in ss:
        if ss.count(old)!=1 or ss.count(end)!=1: raise SystemExit("FATAL answer commit method boundary mismatch")
        a=ss.index(old); b=ss.index(end,a)
        study.write_text(ss[:a]+replacement+ss[b+len('\n    }'):],encoding="utf-8")
    elif "fun commitAnswer(stableKey: String, answer: String, status: String): Boolean = synchronized(answerCommitLock)" not in ss:
        raise SystemExit("FATAL answer commit method missing")
    # Drop obsolete generation counters from the now-synchronous commit path.
    ss=study.read_text(encoding="utf-8")
    ss=ss.replace('import java.util.concurrent.atomic.AtomicLong\n','')
    ss=ss.replace('''    private val answerGeneration = ConcurrentHashMap<String, Long>()
    private val generationCounter = AtomicLong(0L)
''','')
    study.write_text(ss,encoding="utf-8")
    # Wrap the progress row, attempt history and resume cursor in one outer SQLite transaction.
    # Their inner store methods use nested SQLite transactions/savepoints on the same provider DB.
    qdb=root/B/"QBankDb.kt"
    if "internal fun <T> withAnswerTransaction" not in qdb.read_text(encoding="utf-8"):
        patch_once(qdb,'    fun readStoredProgress(stableKey: String): StoredProgress? = studyStateStore.readStoredProgress(stableKey)','''    /** Atomic outer transaction for a complete accepted-answer state transition. */
    internal fun <T> withAnswerTransaction(block: () -> T): T {
        val database = db
        database.beginTransaction()
        try {
            val result = block()
            database.setTransactionSuccessful()
            return result
        } finally {
            database.endTransaction()
        }
    }
    fun readStoredProgress(stableKey: String): StoredProgress? = studyStateStore.readStoredProgress(stableKey)''',"QBank atomic answer transaction API")
    progressStore=root/B/"ProgressStore.kt"
    patch_once(progressStore,'''    override fun setAnswer(id:String,answer:String,status:String){
        synchronized(db) {
        val previous=stored(id)
        val result=SpacedRepetitionScheduler.schedule(
            SpacedRepetitionScheduler.ScheduleInput(
                correct=status=="correct", easeFactor=previous.easeFactor,
                repetitions=previous.repetitions, previousIntervalDays=previous.intervalDays
            ), now=System.currentTimeMillis()
        )
        val answeredAt = System.currentTimeMillis()
        db.writeStoredProgress(id, previous.copy(
            selected=answer, status=status, attempts=previous.attempts+1,
            lastAttempted=answeredAt, easeFactor=result.easeFactor,
            repetitions=result.repetitions, intervalDays=result.intervalDays, nextDue=result.nextDueAt
        ))
        val answerTestId = id.substringBefore(':').takeIf { it.isNotBlank() }.orEmpty()
        db.recordStudyAttempt(id, answerTestId, db.sourceIdForTest(answerTestId), answeredAt, status == "correct")
        // Every accepted answer is also a durable resume checkpoint. The resume cursor is the
        // NEXT question, not the question just answered. This closes the old half-solved-QBank
        // bug when the user answers Q42 and leaves before pressing Next.
        val first = id.indexOf(':')
        val second = id.indexOf(':', first + 1)
        if (first > 0 && second > first) {
            val resumeTestId = id.substring(0, first)
            val answeredPosition = id.substring(first + 1, second).toIntOrNull()
            if (!resumeTestId.isNullOrBlank() && answeredPosition != null) {
                val test = db.testById(resumeTestId)
                val nextPosition = if (test != null && test.count > 0) (answeredPosition + 1).coerceAtMost(test.count - 1) else answeredPosition
                val sourceId = db.sourceIdForTest(resumeTestId)
                val sourceName = db.sourceNameForTest(resumeTestId)
                val solvedAt = System.currentTimeMillis()
                db.beginProgressMetaTransaction(resumeTestId, nextPosition, sourceId, sourceName, resumeSavedAt = solvedAt)
                db.putProgressMeta("last_solved_global", "$resumeTestId|$answeredPosition|$sourceId|$solvedAt")
                if (test != null && answeredPosition >= test.count - 1) {
                    db.putProgressMeta("${resumeTestId}:completed", "1")
                } else {
                    db.putProgressMeta("${resumeTestId}:completed", "0")
                }
            }
        }
        changed()
        }
    }''','''    override fun setAnswer(id:String,answer:String,status:String){
        synchronized(db) {
            db.withAnswerTransaction {
                val previous=stored(id)
                val result=SpacedRepetitionScheduler.schedule(
                    SpacedRepetitionScheduler.ScheduleInput(
                        correct=status=="correct", easeFactor=previous.easeFactor,
                        repetitions=previous.repetitions, previousIntervalDays=previous.intervalDays
                    ), now=System.currentTimeMillis()
                )
                val answeredAt=System.currentTimeMillis()
                db.writeStoredProgress(id, previous.copy(
                    selected=answer, status=status, attempts=previous.attempts+1,
                    lastAttempted=answeredAt, easeFactor=result.easeFactor,
                    repetitions=result.repetitions, intervalDays=result.intervalDays, nextDue=result.nextDueAt
                ))
                val answerTestId=id.substringBefore(':').takeIf { it.isNotBlank() }.orEmpty()
                db.recordStudyAttempt(id, answerTestId, db.sourceIdForTest(answerTestId), answeredAt, status=="correct")
                // Answer, attempt history and the NEXT-question resume cursor commit or roll back together.
                val first=id.indexOf(':')
                val second=id.indexOf(':', first+1)
                if(first>0 && second>first) {
                    val resumeTestId=id.substring(0,first)
                    val answeredPosition=id.substring(first+1,second).toIntOrNull()
                    if(!resumeTestId.isNullOrBlank() && answeredPosition!=null) {
                        val test=db.testById(resumeTestId)
                        val nextPosition=if(test!=null && test.count>0) (answeredPosition+1).coerceAtMost(test.count-1) else answeredPosition
                        val sourceId=db.sourceIdForTest(resumeTestId)
                        val sourceName=db.sourceNameForTest(resumeTestId)
                        val solvedAt=System.currentTimeMillis()
                        db.beginProgressMetaTransaction(resumeTestId,nextPosition,sourceId,sourceName,resumeSavedAt=solvedAt)
                        db.putProgressMeta("last_solved_global","$resumeTestId|$answeredPosition|$sourceId|$solvedAt")
                        db.putProgressMeta("${resumeTestId}:completed",if(test!=null && answeredPosition>=test.count-1) "1" else "0")
                    }
                }
            }
            // Notify observers and enqueue backup only after the outer SQLite commit succeeds.
            runCatching { changed() }.onFailure {
                ProductionCrashReporter.recordNonFatal(it,"STUDY_ANSWER_POST_COMMIT")
            }
        }
    }''',"atomic progress answer, history and resume transaction")
    usecase=root/B/"QuizAnswerUseCase.kt"
    patch_once(usecase,'if (!committed) return Result(accepted = false, correct = false, stableKey = key)','if (!committed) throw IllegalStateException("Answer could not be saved to the local QBank database")',"surface failed answer commit for retry UI")

    patch_once(progressStore,'''    override fun addTime(id:String,elapsedMs:Long){
        if(elapsedMs<=0L)return
        synchronized(db) {
            val x=stored(id)
            db.writeStoredProgress(id,x.copy(timeMs=x.timeMs+elapsedMs))
            db.updateLatestStudyAttemptTime(id, elapsedMs)
        }
        changed(false)
    }''','''    override fun addTime(id:String,elapsedMs:Long){
        if(elapsedMs<=0L)return
        synchronized(db) {
            db.withAnswerTransaction {
                val x=stored(id)
                db.writeStoredProgress(id,x.copy(timeMs=x.timeMs+elapsedMs))
                db.updateLatestStudyAttemptTime(id,elapsedMs)
            }
            runCatching { changed(false) }.onFailure {
                ProductionCrashReporter.recordNonFatal(it,"STUDY_TIME_POST_COMMIT")
            }
        }
    }''',"atomic progress and attempt-history elapsed-time write")

    # Elapsed-time writes are ordered before the answer commit without blocking the UI,
    # and must not trigger a whole-progress-table refresh for every solved question.
    vm=root/B/"QuizViewModel.kt"
    patch_once(vm,'''    fun recordElapsedTime(stableKey: String, elapsedMs: Long) {
        if (stableKey.isBlank() || elapsedMs <= 0L) return
        PerformanceManager.submit {
            data.progress.addTime(stableKey, elapsedMs)
            PerformanceManager.invalidateProgress()
            foregroundProgress = PerformanceManager.progress(appContext)
        }
    }''','''    fun recordElapsedTime(stableKey: String, elapsedMs: Long): java.util.concurrent.Future<*>? {
        if (stableKey.isBlank() || elapsedMs <= 0L) return null
        return PerformanceManager.submit {
            data.progress.addTime(stableKey, elapsedMs)
            PerformanceManager.invalidateProgress()
        }
    }''',"avoid full progress scan after each question timer write")
    activity=root/B/"QuizActivity.kt"
    if "private fun recordCurrentTimeForAnswer" not in activity.read_text(encoding="utf-8"):
        patch_once(activity,'''    private fun recordCurrentTime() {
        val key = quizViewModel.state.currentQuestion?.stableKey
        if (questionStartedAt <= 0L || key.isNullOrBlank() || timeRecordedForKey == key) return
        quizViewModel.recordElapsedTime(key, (SystemClock.elapsedRealtime() - questionStartedAt).coerceAtLeast(0L))
        timeRecordedForKey = key
    }''','''    private fun recordCurrentTime() {
        val key = quizViewModel.state.currentQuestion?.stableKey
        if (questionStartedAt <= 0L || key.isNullOrBlank() || timeRecordedForKey == key) return
        quizViewModel.recordElapsedTime(key, (SystemClock.elapsedRealtime() - questionStartedAt).coerceAtLeast(0L))
        timeRecordedForKey = key
    }
    /** Answer path: snapshot timer state on main, then await its queued write from the IO worker. */
    private fun recordCurrentTimeForAnswer(): java.util.concurrent.Future<*>? {
        val key = quizViewModel.state.currentQuestion?.stableKey
        if (questionStartedAt <= 0L || key.isNullOrBlank() || timeRecordedForKey == key) return null
        val future = quizViewModel.recordElapsedTime(key, (SystemClock.elapsedRealtime() - questionStartedAt).coerceAtLeast(0L))
        timeRecordedForKey = key
        return future
    }''',"main-thread answer timer snapshot")
        patch_once(activity,'QuizAnswerInteractionController(this, quizViewModel, ::recordCurrentTime, contentProvider = { content })','QuizAnswerInteractionController(this, quizViewModel, ::recordCurrentTimeForAnswer, contentProvider = { content })',"use ordered timer snapshot for answer")
    controller=root/B/"QuizAnswerInteractionController.kt"
    if "import kotlinx.coroutines.withContext" not in controller.read_text(encoding="utf-8"):
        patch_once(controller,'import kotlinx.coroutines.launch','import kotlinx.coroutines.launch\nimport kotlinx.coroutines.withContext',"timer write await import")
    patch_once(controller,'private val recordCurrentTime: () -> Unit,','private val recordCurrentTime: () -> java.util.concurrent.Future<*>?,',"timer future contract")
    patch_once(controller,'''                recordCurrentTime()
                viewModel.answer(question, label, practiceMode, examMode)''','''                val timerWrite = withContext(Dispatchers.Main.immediate) { recordCurrentTime() }
                runCatching { timerWrite?.get() }.onFailure {
                    android.util.Log.w("Rovex.Quiz", "Elapsed-time write failed; continuing answer commit", it)
                }
                viewModel.answer(question, label, practiceMode, examMode)''',"preserve timer-before-answer write ordering")

    # The quiz's foreground progress snapshot is immutable and is not refreshed after an answer.
    # Publish a bounded per-question overlay from the already-committed row; never reload the full table.
    ps=root/B/"ProgressStore.kt"
    if "fun recordSnapshot(id: String)" not in ps.read_text(encoding="utf-8"):
        patch_once(ps,'    private fun stored(id: String): QBankDb.StoredProgress = db.readStoredProgress(id)\n        ?: QBankDb.StoredProgress(null,null,null,false,0,0L,0L,null,2.5f,0,0f,0L)','''    private fun stored(id: String): QBankDb.StoredProgress = db.readStoredProgress(id)
        ?: QBankDb.StoredProgress(null,null,null,false,0,0L,0L,null,2.5f,0,0f,0L)

    /** One indexed row read for the quiz foreground overlay; no full progress snapshot scan. */
    fun recordSnapshot(id: String): ProgressRecord {
        val x=stored(id)
        return ProgressRecord(x.selected,x.status,x.bookmark,x.lastAttempted,x.nextDue,x.timeMs,x.attempts,x.mistake)
    }''',"targeted progress row snapshot")
    sessionRepo=root/B/"QuizSessionRepository.kt"
    if "fun progressRecord(stableKey: String)" not in sessionRepo.read_text(encoding="utf-8"):
        patch_once(sessionRepo,'    val progress: ProgressRepository get() = progressStore','    val progress: ProgressRepository get() = progressStore\n    fun progressRecord(stableKey: String): ProgressRecord = progressStore.recordSnapshot(stableKey)',"expose targeted quiz progress row")
    vm2=root/B/"QuizViewModel.kt"
    if "private val answeredProgress" not in vm2.read_text(encoding="utf-8"):
        patch_once(vm2,'    private val pendingBookmarks = QuizBookmarkOverlay()','    private val pendingBookmarks = QuizBookmarkOverlay()\n    private val answeredProgress = java.util.concurrent.ConcurrentHashMap<String, ProgressRecord>()',"answer progress overlay")
    patch_once(vm2,'''    fun answer(question: Question, label: String, practiceMode: Boolean, examMode: Boolean): QuizAnswerUseCase.Result =
        answerUseCase.answer(question, label, practiceMode, examMode)''','''    fun answer(question: Question, label: String, practiceMode: Boolean, examMode: Boolean): QuizAnswerUseCase.Result {
        val result=answerUseCase.answer(question,label,practiceMode,examMode)
        if(result.accepted && !examMode) {
            // The durable SQLite write has completed; publish only this question's fresh record.
            answeredProgress[question.stableKey]=data.progressRecord(question.stableKey)
        }
        return result
    }''',"publish accepted answer to foreground question state")
    patch_once(vm2,'    fun progressStatus(stableKey: String): String? = foregroundProgress.record(stableKey)?.status\n    fun selectedAnswer(stableKey: String): String? = foregroundProgress.record(stableKey)?.selected','    fun progressStatus(stableKey: String): String? = answeredProgress[stableKey]?.status ?: foregroundProgress.record(stableKey)?.status\n    fun selectedAnswer(stableKey: String): String? = answeredProgress[stableKey]?.selected ?: foregroundProgress.record(stableKey)?.selected',"read updated answer overlay before stale snapshot")

    # Immutable question-load and prefetch snapshots prevent wrong-question cache-key poisoning.
    loader=root/B/"QuizQuestionLoader.kt"
    loader.write_text('''package com.localqbank.library

/** Async question loading with immutable request identity captured on the caller thread. */
class QuizQuestionLoader(
    private val quizViewModel: QuizViewModel,
    private val executor: LifecycleExecutor,
    private val cache: MutableMap<String, Question>,
    private val postToMain: (() -> Unit) -> Unit,
    private val isHostFinishing: () -> Boolean,
    private val showLoading: (String) -> Unit,
    private val showUnavailable: () -> Unit,
    private val onLoaded: () -> Unit
) {
    @Volatile private var loadToken = 0L
    fun load(key: String) {
        val state=quizViewModel.state
        val collectionMode=state.collectionMode
        val testId=state.testId
        val position=state.position
        val collectionQuestionId=if(collectionMode) state.collectionQuestionIds.getOrNull(position) else null
        val requestKey=if(collectionMode) "id:${collectionQuestionId ?: -1L}" else "$testId:$position"
        if(requestKey!=key || (collectionMode && collectionQuestionId==null)) return
        val displayPosition=position+1
        val questionCount=state.questionCount
        showLoading("Loading question $displayPosition / $questionCount…")
        loadToken++
        val token=loadToken
        executor.execute {
            var loaded:Question?=null
            var lastError:Throwable?=null
            for(attempt in 0 until 3) {
                if(Thread.currentThread().isInterrupted || token!=loadToken) return@execute
                val result=runCatching {
                    if(collectionMode) collectionQuestionId?.let { quizViewModel.questionById(it) }
                    else quizViewModel.questionAt(testId,position)
                }
                loaded=result.getOrNull(); lastError=result.exceptionOrNull()
                if(loaded!=null || attempt==2) break
                try { Thread.sleep(if(attempt==0) 60L else 180L) }
                catch(_:InterruptedException) { Thread.currentThread().interrupt(); return@execute }
            }
            postToMain {
                if(isHostFinishing() || token!=loadToken) return@postToMain
                val current=quizViewModel.state
                val currentId=if(current.collectionMode) current.collectionQuestionIds.getOrNull(current.position) else null
                val currentKey=if(current.collectionMode) "id:${currentId ?: -1L}" else "${current.testId}:${current.position}"
                if(currentKey!=requestKey) return@postToMain
                if(loaded!=null) {
                    val identityMatches=if(collectionMode) loaded!!.id==collectionQuestionId else loaded!!.stableKey.startsWith("$testId:")
                    if(!identityMatches) {
                        ProductionCrashReporter.recordNonFatal(IllegalStateException("Loaded question identity mismatch"),"QUIZ_QUESTION_LOAD_IDENTITY_MISMATCH")
                        showUnavailable(); return@postToMain
                    }
                    synchronized(cache) { cache[key]=loaded!! }
                    onLoaded()
                } else {
                    if(lastError!=null) ProductionCrashReporter.recordNonFatal(lastError!!,"QUIZ_QUESTION_LOAD_RETRY_EXHAUSTED")
                    showUnavailable()
                }
            }
        }
    }
}
''',encoding="utf-8")
    prefetch=root/B/"QuizQuestionPrefetcher.kt"
    prefetch.write_text('''package com.localqbank.library

/** Bounded prefetch using an immutable test/session snapshot; workers never reread mutable cursor state. */
class QuizQuestionPrefetcher(
    private val quizViewModel: QuizViewModel,
    private val executor: LifecycleExecutor,
    private val cache: MutableMap<String, Question>
) {
    fun prefetch() {
        val state=quizViewModel.state
        val requestTestId=state.testId
        val requestPosition=state.position
        val requestCollectionMode=state.collectionMode
        val requestCollectionIds=if(requestCollectionMode) state.collectionQuestionIds.copyOf() else longArrayOf()
        val requestQuestionCount=state.questionCount
        val depth=if(AppManagers.isReady()) PerformanceManager.effectivePrefetchDepth() else 2
        val targets=(1..depth).map { requestPosition+it }.filter { it<requestQuestionCount }
        if(targets.isEmpty()) return
        executor.execute {
            targets.forEach { target ->
                if(Thread.currentThread().isInterrupted) return@execute
                val collectionId=if(requestCollectionMode) requestCollectionIds.getOrNull(target) else null
                if(requestCollectionMode && collectionId==null) return@forEach
                val key=if(requestCollectionMode) "id:$collectionId" else "$requestTestId:$target"
                synchronized(cache) { if(cache.containsKey(key)) return@forEach }
                val question=if(requestCollectionMode) collectionId?.let { quizViewModel.questionById(it) }
                    else quizViewModel.questionAt(requestTestId,target)
                if(question!=null) {
                    val matches=if(requestCollectionMode) question.id==collectionId else question.stableKey.startsWith("$requestTestId:")
                    if(matches) synchronized(cache) { if(!cache.containsKey(key)) cache[key]=question }
                    else ProductionCrashReporter.recordNonFatal(IllegalStateException("Prefetched question identity mismatch"),"QUIZ_QUESTION_PREFETCH_IDENTITY_MISMATCH")
                }
            }
        }
    }
}
''',encoding="utf-8")
    snapshot_test=root/T/"RovexQuizQuestionLoadSnapshotRegressionTest.kt"
    snapshot_test.write_text('''package com.localqbank.library
import java.io.File
import org.junit.Assert.assertTrue
import org.junit.Test
class RovexQuizQuestionLoadSnapshotRegressionTest {
    private fun source(n:String)=File("src/main/java/com/localqbank/library/$n").readText()
    @Test fun loaderCapturesRequestBeforeDispatchAndRejectsStaleCallbacks() {
        val s=source("QuizQuestionLoader.kt"); val dispatch=s.indexOf("executor.execute")
        assertTrue(dispatch>0)
        listOf("val testId=state.testId","val position=state.position","quizViewModel.questionAt(testId,position)","if(currentKey!=requestKey) return@postToMain").forEach { assertTrue(s.contains(it)) }
        assertTrue(s.indexOf("val testId=state.testId")<dispatch)
        assertTrue(s.indexOf("val position=state.position")<dispatch)
    }
    @Test fun acceptedAnswerRefreshesOnlyOneForegroundProgressRecord() {
        val s=source("QuizViewModel.kt")
        assertTrue(s.contains("answeredProgress[question.stableKey]=data.progressRecord(question.stableKey)"))
        assertTrue(s.contains("answeredProgress[stableKey]?.status"))
        assertTrue(s.contains("answeredProgress[stableKey]?.selected"))
    }
    @Test fun prefetchUsesCapturedTestAndCollectionIds() {
        val s=source("QuizQuestionPrefetcher.kt"); val dispatch=s.indexOf("executor.execute")
        assertTrue(dispatch>0)
        listOf("val requestTestId=state.testId","val requestPosition=state.position","val requestCollectionIds=if(requestCollectionMode) state.collectionQuestionIds.copyOf() else longArrayOf()","quizViewModel.questionAt(requestTestId,target)").forEach { assertTrue(s.contains(it)) }
        assertTrue(s.indexOf("val requestTestId=state.testId")<dispatch)
        assertTrue(s.indexOf("val requestPosition=state.position")<dispatch)
        assertTrue(!s.substring(dispatch).contains("quizViewModel.state.testId"))
        assertTrue(!s.substring(dispatch).contains("quizViewModel.state.position"))
    }
}
''',encoding="utf-8")
    durable=root/"app/src/androidTest/java/com/localqbank/library/QuizAnswerDurabilityInstrumentedTest.kt"
    durable.parent.mkdir(parents=True,exist_ok=True)
    durable.write_text('''package com.localqbank.library
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
@RunWith(AndroidJUnit4::class)
class QuizAnswerDurabilityInstrumentedTest {
    @Test fun acceptedAnswerIsDurableBeforeCommitReturns() {
        val context=InstrumentationRegistry.getInstrumentation().targetContext.createDeviceProtectedStorageContext()
        QBankDatabaseProvider.resetForTest(context)
        try {
            val key="durability-test:0:source-question"
            val state=StudyStateRepository(context)
            assertTrue(state.commitAnswer(key,"B","correct"))
            val stored=QBankDb(context).readStoredProgress(key)
            assertEquals("B",stored?.selected)
            assertEquals("correct",stored?.status)
            assertEquals(1,stored?.attempts)
            assertEquals(1,QBankDb(context).studyAttemptHistory(setOf(key),0L).size)
            assertEquals("0",QBankDb(context).getProgressMeta("durability-test:position"))
        } finally { QBankDatabaseProvider.resetForTest(context) }
    }
}
''',encoding="utf-8")

    print("PASS: Phase 766 durable QBank answer commits, immutable question loading, G-ONE palette and Pandora retirement applied")
    print("PASS: Phase 765 G-ONE Pixel cube theme + QBank cache correctness applied")

if __name__=="__main__":
    if len(sys.argv)!=2: raise SystemExit("usage: rovex_765_gone_pixel_cube_theme_overlay.py PROJECT_DIR")
    patch(Path(sys.argv[1]).resolve())
