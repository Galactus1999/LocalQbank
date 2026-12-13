#!/usr/bin/env python3
from pathlib import Path
import sys
root=Path(sys.argv[1]).resolve()
pkg=root/'app/src/main/java/com/localqbank/library'
test=root/'app/src/test/java/com/localqbank/library'
def patch(path,old,new,label):
 s=path.read_text()
 if new and new in s:return
 if not new and old not in s:return
 if s.count(old)!=1:raise SystemExit(f'{label}: anchor count {s.count(old)} in {path.name}')
 path.write_text(s.replace(old,new,1))

p=pkg/'ExamQBankDistributionActivity.kt'
patch(p,'''        buildShell(savedInstanceState)
        RovexThemeTransition.prepareEntry(window.decorView.findViewById<View>(android.R.id.content))''','''        buildShell(savedInstanceState)
        onBackPressedDispatcher.addCallback(this, object : androidx.activity.OnBackPressedCallback(true) {
            override fun handleOnBackPressed() { if (!navigateBackWithinQBank()) finish() }
        })
        RovexThemeTransition.prepareEntry(window.decorView.findViewById<View>(android.R.id.content))''','register Back')
patch(p,'''    override fun onDestroy() {''','''    private fun navigateBackWithinQBank(): Boolean {
        if (query.isNotBlank() || pendingQuery.isNotBlank()) {
            queryRunnable?.let(queryHandler::removeCallbacks); queryRunnable = null
            query = ""; pendingQuery = ""
            if (::search.isInitialized && search.text.isNotEmpty()) search.setText("")
            queryRunnable?.let(queryHandler::removeCallbacks); queryRunnable = null; pendingQuery = ""
            render(); return true
        }
        if (selectedTests != null) { selectedTests = null; render(); return true }
        if (selectedSubtopic != null) { selectedSubtopic = null; selectedTests = null; render(); return true }
        if (selectedTopic != null) { selectedTopic = null; selectedSubtopic = null; selectedTests = null; render(); return true }
        if (selectedGroup != null) { selectedGroup = null; selectedTopic = null; selectedSubtopic = null; selectedTests = null; render(); return true }
        if (browseRoute != MedicalTaxonomyRoute.ALL || selectedBrowseSystem != null) {
            browseRoute = MedicalTaxonomyRoute.ALL; selectedBrowseSystem = null; render(); return true
        }
        return false
    }

    override fun onDestroy() {''','add hierarchy reducer')
patch(p,'''background = if (selected) RovexVisualSurfaceStyle.selection(this@ExamQBankDistributionActivity, 15f) else RovexVisualSurfaceStyle.interactiveGlass(this@ExamQBankDistributionActivity, 15f, false)''','''background = if (selected) RovexVisualSurfaceStyle.selection(this@ExamQBankDistributionActivity, 15f) else RovexVisualSurfaceStyle.interactiveHomePanel(this@ExamQBankDistributionActivity, 15f, label.hashCode())''','selector accent')
patch(p,'''            holder.root.background = when { item.kind == 1 -> null; item.kind == 2 -> RovexVisualSurfaceStyle.glass(this@ExamQBankDistributionActivity, 16f, false); else -> RovexVisualSurfaceStyle.interactiveGlass(this@ExamQBankDistributionActivity, 18f, false) }''','''            holder.root.background = when {
                item.kind == 1 -> null
                item.kind == 2 -> RovexVisualSurfaceStyle.glass(this@ExamQBankDistributionActivity, 16f, false)
                else -> RovexVisualSurfaceStyle.interactiveHomePanel(this@ExamQBankDistributionActivity, 18f, item.key.hashCode())
            }''','QBank card accent')

p=pkg/'RovexPremiumPalette.kt'
patch(p,'''    fun forContext(context: Context, key: String, dark: Boolean): RovexColorRoles {''','''    internal fun oklchChroma(color: Int): Float {
        fun linear(channel: Int): Double { val v = channel / 255.0; return if (v <= .04045) v / 12.92 else Math.pow((v + .055) / 1.055, 2.4) }
        val r = linear((color ushr 16) and 255); val g = linear((color ushr 8) and 255); val b = linear(color and 255)
        val l = Math.cbrt(.4122214708*r + .5363325363*g + .0514459929*b)
        val m = Math.cbrt(.2119034982*r + .6806995451*g + .1073969566*b)
        val s = Math.cbrt(.0883024619*r + .2817188376*g + .6299787095*b)
        val a = 1.9779984951*l - 2.4285922050*m + .4505937099*s
        val bb = .0259040371*l + .7827717662*m - .8086757660*s
        return kotlin.math.sqrt(a*a + bb*bb).toFloat()
    }
    internal fun hasExpressiveChroma(color: Int) = oklchChroma(color) >= .075f
    private fun tint(base: Int, accent: Int, amount: Float): Int {
        val t = amount.coerceIn(0f,1f); val inv = 1f-t
        fun ch(shift:Int)=((((base ushr shift) and 255)*inv)+(((accent ushr shift) and 255)*t)).toInt().coerceIn(0,255)
        return (0xFF shl 24) or (ch(16) shl 16) or (ch(8) shl 8) or ch(0)
    }
    fun forContext(context: Context, key: String, dark: Boolean): RovexColorRoles {''','OKLCH guard')
patch(p,'''        val background = tone("neutral1", if (dark) 900 else 10) ?: fallback.background
        val surface = tone("neutral1", if (dark) 800 else 0) ?: fallback.surface
        val container = tone("neutral1", if (dark) 700 else 50) ?: fallback.surfaceContainer
        val elevated = tone("neutral1", if (dark) 600 else 0) ?: fallback.surfaceElevated
        val primary = tone("accent1", if (dark) 200 else 600) ?: fallback.primary
        val primaryContainer = tone("accent1", if (dark) 700 else 100) ?: fallback.primaryContainer
        val secondary = tone("accent2", if (dark) 200 else 600) ?: fallback.secondary
        val tertiary = tone("accent3", if (dark) 200 else 600) ?: fallback.tertiary''','''        val dp = tone("accent1", if (dark) 200 else 600)
        val ds = tone("accent2", if (dark) 200 else 600)
        val dt = tone("accent3", if (dark) 200 else 600)
        val primary = dp?.takeIf(::hasExpressiveChroma) ?: fallback.primary
        val secondary = ds?.takeIf(::hasExpressiveChroma) ?: fallback.secondary
        val tertiary = dt?.takeIf(::hasExpressiveChroma) ?: fallback.tertiary
        val primaryDynamic = dp != null && primary == dp
        val secondaryDynamic = ds != null && secondary == ds
        val background = tint(fallback.background, primary, if (dark) .075f else .055f)
        val surface = tint(fallback.surface, secondary, if (dark) .065f else .060f)
        val container = tint(fallback.surfaceContainer, tertiary, if (dark) .105f else .080f)
        val elevated = tint(fallback.surfaceElevated, primary, if (dark) .085f else .055f)
        val primaryContainer = if (primaryDynamic) tone("accent1", if (dark) 700 else 100) ?: fallback.primaryContainer else fallback.primaryContainer''','expressive wallpaper roles')
patch(p,'''        val infoCandidate = tone("accent2", if (dark) 200 else 700) ?: fallback.info
        val infoContainer = tone("accent2", if (dark) 700 else 100) ?: fallback.infoContainer
        val selected = tone("accent1", if (dark) 700 else 100) ?: fallback.selectedContainer
        val nav = tone("neutral1", if (dark) 900 else 10) ?: fallback.navSurface
        val navSelected = tone("accent1", if (dark) 700 else 100) ?: fallback.navSelected
        val navOn = tone("accent1", if (dark) 100 else 900) ?: fallback.navOnSelected
        val onPrimaryCandidate = tone("accent1", if (dark) 800 else 0) ?: fallback.onPrimary
        val onPrimaryContainerCandidate = tone("accent1", if (dark) 100 else 900) ?: fallback.onPrimaryContainer''','''        val infoCandidate = if (secondaryDynamic) tone("accent2", if (dark) 200 else 700) ?: fallback.info else fallback.info
        val infoContainer = if (secondaryDynamic) tone("accent2", if (dark) 700 else 100) ?: fallback.infoContainer else fallback.infoContainer
        val selected = if (primaryDynamic) tone("accent1", if (dark) 700 else 100) ?: fallback.selectedContainer else fallback.selectedContainer
        val nav = tint(fallback.navSurface, primary, if (dark) .055f else .050f)
        val navSelected = if (primaryDynamic) tone("accent1", if (dark) 700 else 100) ?: fallback.navSelected else fallback.navSelected
        val navOn = if (primaryDynamic) tone("accent1", if (dark) 100 else 900) ?: fallback.navOnSelected else fallback.navOnSelected
        val onPrimaryCandidate = if (primaryDynamic) tone("accent1", if (dark) 800 else 0) ?: fallback.onPrimary else fallback.onPrimary
        val onPrimaryContainerCandidate = if (primaryDynamic) tone("accent1", if (dark) 100 else 900) ?: fallback.onPrimaryContainer else fallback.onPrimaryContainer''','semantic roles')
patch(p,'''            onSurface = readable(onSurfaceCandidate, surface, fallback.onSurface),
            onSurfaceVariant = readable(onVariantCandidate, surface, fallback.onSurfaceVariant),''','''            onSurface = readable(onSurfaceCandidate, surface, fallback.onSurface),
            onSurfaceVariant = readable(onVariantCandidate, container, fallback.onSurfaceVariant),''','surface contrast')

p=pkg/'RovexVisualSurfaceStyle.kt'
patch(p,'''        if (ThemeManager.get(context) == ThemeManager.PIXEL) {
            val roles = ThemeManager.colorRoles(context)
            return GradientDrawable(GradientDrawable.Orientation.TL_BR, intArrayOf(
                if (prominent) roles.surfaceElevated else roles.surfaceContainer,
                if (prominent) roles.surface else roles.surfaceElevated
            )).apply { cornerRadius = radius }
        }
        if (ThemeManager.get(context) == ThemeManager.PIXEL && prominent) return pixelSurface(context, radiusDp, true)''','''        if (ThemeManager.get(context) == ThemeManager.PIXEL) return pixelSurface(context, radiusDp, prominent)''','Pixel surface path')
patch(p,'''    fun glass(context: Context, radiusDp: Float, prominent: Boolean = false): Drawable {''','''    fun glass(context: Context, radiusDp: Float, prominent: Boolean = false, showSpecularEdge: Boolean = true): Drawable {''','specular policy')
patch(p,'''RovexGlassOpticsDrawable(context, accent, secondaryAccent, tertiaryAccent, radius)''','''RovexGlassOpticsDrawable(context, accent, secondaryAccent, tertiaryAccent, radius, showSpecularEdge)''','pass specular policy')
patch(p,'''    private val tertiaryAccent: Int,
    private val radiusPx: Float
) : Drawable() {''','''    private val tertiaryAccent: Int,
    private val radiusPx: Float,
    private val showSpecularEdge: Boolean
) : Drawable() {''','optics constructor')
patch(p,'''        // A faint inset hairline adds physical depth without turning the rim into a neon frame.
        val inset = density * 2.1f
        innerContour.color = Color.WHITE
        innerContour.strokeWidth = density.coerceAtLeast(1f) * .55f
        innerContour.alpha = (if (dark) 30 else 42) * drawableAlpha / 255
        val innerRect = RectF(rect.left + inset, rect.top + inset, rect.right - inset, rect.bottom - inset)
        if (innerRect.width() > 0f && innerRect.height() > 0f) {
            canvas.drawRoundRect(innerRect, (cornerRadius - inset).coerceAtLeast(2f), (cornerRadius - inset).coerceAtLeast(2f), innerContour)
        }

        // Short specular edge: it gives the surface a glass lip without a neon outline.
        contour.color = Color.WHITE
        contour.strokeWidth = density.coerceAtLeast(1f) * .8f
        contour.alpha = (if (dark) 92 else 112) * drawableAlpha / 255
        val y = rect.top + density
        canvas.drawLine(rect.left + cornerRadius * .72f, y, rect.right - cornerRadius * 1.15f, y, contour)''','''        if (showSpecularEdge) {
            val inset = density * 2.1f
            innerContour.color = Color.WHITE
            innerContour.strokeWidth = density.coerceAtLeast(1f) * .55f
            innerContour.alpha = (if (dark) 30 else 42) * drawableAlpha / 255
            val innerRect = RectF(rect.left + inset, rect.top + inset, rect.right - inset, rect.bottom - inset)
            if (innerRect.width() > 0f && innerRect.height() > 0f) canvas.drawRoundRect(innerRect, (cornerRadius - inset).coerceAtLeast(2f), (cornerRadius - inset).coerceAtLeast(2f), innerContour)
            contour.color = Color.WHITE
            contour.strokeWidth = density.coerceAtLeast(1f) * .8f
            contour.alpha = (if (dark) 92 else 112) * drawableAlpha / 255
            val y = rect.top + density
            canvas.drawLine(rect.left + cornerRadius * .72f, y, rect.right - cornerRadius * 1.15f, y, contour)
        }''','gate white specular lines')
patch(p,'''    fun homePanel(context: Context, radiusDp: Float, variant: Int = 0): Drawable =
        dashboardPanel(context, radiusDp, variant, false)

    fun homeFeature(context: Context, radiusDp: Float, variant: Int): Drawable {''','''    fun homePanel(context: Context, radiusDp: Float, variant: Int = 0): Drawable =
        dashboardPanel(context, radiusDp, variant, false)

    fun interactiveHomePanel(context: Context, radiusDp: Float, variant: Int): Drawable {
        val accent = dashboardAccent(context, variant); val radius = radiusPx(context, radiusDp)
        val mask = GradientDrawable().apply { setColor(Color.WHITE); cornerRadius = radius }
        return RippleDrawable(ColorStateList.valueOf(Color.argb(if (ThemeManager.isDark(context)) 66 else 42, Color.red(accent), Color.green(accent), Color.blue(accent))), dashboardPanel(context, radiusDp, variant, false), mask)
    }

    fun homeFeature(context: Context, radiusDp: Float, variant: Int): Drawable {''','interactive expressive panel')
patch(p,'''            feature && dark -> 76
            feature -> 54
            dark -> 54
            else -> 36''','''            feature && dark -> 92
            feature -> 68
            dark -> 68
            else -> 48''','increase wash')
patch(p,'''Color.argb(if (dark) 112 else 82, Color.red(accent), Color.green(accent), Color.blue(accent)))''','''Color.argb(if (dark) 136 else 104, Color.red(accent), Color.green(accent), Color.blue(accent)))''','stronger rim')

p=pkg/'RovexClinicalDayHomeVisuals.kt'
patch(p,'''RovexVisualSurfaceStyle.glass(context,radiusDp,true)''','''RovexVisualSurfaceStyle.glass(context,radiusDp,true, false)''','remove Continue QBank hairline')

p=pkg/'Last28StudyDaysGraphView.kt'
patch(p,'''import android.graphics.DashPathEffect''','', 'remove dotted graph import')
patch(p,''' * 28-day accuracy trend. The primary visual is deliberately a dotted line rather than bars:
 * each day is a dot, its vertical position is that day's accuracy, and the dotted path connects
 * observed days. Solved volume is retained in the accessibility/content description and is not
 * allowed to visually dominate the accuracy signal.''',''' * 28-day accuracy trend. A continuous chromatic line and restrained tonal area communicate
 * the trend, while individual daily markers preserve point-level accuracy. Solved volume remains
 * in the accessibility/content description and does not dominate the accuracy signal.''','graph contract')
patch(p,'''        pathEffect = DashPathEffect(floatArrayOf(2f, 7f), 0f)
''','', 'remove dotted path')
patch(p,'''        val path = Path()
        days.forEachIndexed { i, day ->''','''        val path = Path()
        var firstPointX = left
        var lastPointX = right
        days.forEachIndexed { i, day ->''','graph extents')
patch(p,'''            val y = if (hasData) bottom - (bottom - top) * accuracy / 100f else bottom
            if (i == 0) path.moveTo(x, y) else path.lineTo(x, y)''','''            val y = if (hasData) bottom - (bottom - top) * accuracy / 100f else bottom
            if (i == 0) { firstPointX = x; path.moveTo(x, y) } else path.lineTo(x, y)
            lastPointX = x''','graph endpoints')
patch(p,'''        if (days.size > 1) {
            // Continuous luminous connector; the moving highlight is gated by motion settings.
            glow.color=android.graphics.Color.argb(if(dark)95 else 75,android.graphics.Color.red(accent),android.graphics.Color.green(accent),android.graphics.Color.blue(accent))''','''        if (days.size > 1) {
            val area = Path(path).apply { lineTo(lastPointX, bottom); lineTo(firstPointX, bottom); close() }
            val areaPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
                style = Paint.Style.FILL
                shader = LinearGradient(0f, top, 0f, bottom,
                    android.graphics.Color.argb(if (dark) 72 else 46, android.graphics.Color.red(accent), android.graphics.Color.green(accent), android.graphics.Color.blue(accent)),
                    android.graphics.Color.TRANSPARENT, Shader.TileMode.CLAMP)
            }
            c.drawPath(area, areaPaint)
            // Continuous luminous connector; the moving highlight is gated by motion settings.
            glow.color=android.graphics.Color.argb(if(dark)110 else 88,android.graphics.Color.red(accent),android.graphics.Color.green(accent),android.graphics.Color.blue(accent))''','graph area')
patch(p,'''line.shader=LinearGradient(left,top,right,bottom,accent,0xCCFFFFFF.toInt(),Shader.TileMode.CLAMP)''','''line.shader=LinearGradient(left,top,right,bottom,accent,ThemeManager.accentSecondary(context),Shader.TileMode.CLAMP)''','graph accent gradient')

p=pkg/'RovexHomeRevolution.kt'
patch(p,'''        val line=View(a).apply { setBackgroundColor(ThemeManager.muted(a)); alpha=.55f }''','''        val line=View(a).apply {
            val primary = ThemeManager.accent(a); val secondary = ThemeManager.accentSecondary(a)
            background = GradientDrawable(GradientDrawable.Orientation.LEFT_RIGHT, intArrayOf(
                Color.argb(if (ThemeManager.isDark(a)) 112 else 78, Color.red(primary), Color.green(primary), Color.blue(primary)),
                Color.argb(if (ThemeManager.isDark(a)) 96 else 64, Color.red(secondary), Color.green(secondary), Color.blue(secondary)), Color.TRANSPARENT
            )).apply { cornerRadius = d(1,a).toFloat() }
        }''','chromatic section divider')

p=test/'RovexPixelDynamicThemeTypographyRegressionSourceTest.kt'
patch(p,'''    @Test fun dynamicPixelUsesAllThreeAccentsAndBothNeutralPalettes() {
        val palette = source("RovexPremiumPalette.kt")
        listOf("accent1", "accent2", "accent3", "neutral1", "neutral2").forEach { tone ->
            assertTrue("Missing dynamic tonal palette $tone", palette.contains("tone(\\\"$tone\\\""))
        }
        listOf("surfaceContainer = container", "surfaceElevated = elevated", "secondary = secondary",
            "tertiary = tertiary", "infoContainer = infoContainer", "navSurface = nav").forEach {
            assertTrue("Missing dynamic role mapping $it", palette.contains(it))
        }
    }''','''    @Test fun dynamicPixelKeepsExpressiveAccentsAndTintedSemanticSurfaces() {
        val palette = source("RovexPremiumPalette.kt")
        listOf("accent1", "accent2", "accent3", "neutral1", "neutral2").forEach { tone ->
            assertTrue("Missing dynamic tonal palette $tone", palette.contains("tone(\\\"$tone\\\""))
        }
        assertTrue(palette.contains("hasExpressiveChroma"))
        assertTrue(palette.contains("tint(fallback.background, primary"))
        assertTrue(palette.contains("tint(fallback.surfaceContainer, tertiary"))
        assertTrue(palette.contains("secondary = secondary")); assertTrue(palette.contains("tertiary = tertiary"))
        assertTrue(palette.contains("navSurface = nav"))
    }''','palette regression')
patch(p,'''        assertTrue(surfaces.contains("if (ThemeManager.get(context) == ThemeManager.PIXEL && prominent) return pixelSurface(context, radiusDp, true)"))''','''        assertTrue(surfaces.contains("return pixelSurface(context, radiusDp, prominent)"))
        assertTrue(!surfaces.contains("if (ThemeManager.get(context) == ThemeManager.PIXEL && prominent)"))''','Pixel surface regression')

# The Living Glass overlay now passes the specular-edge policy into its optics drawable.
# Keep the inherited source contract aligned with the actual six-argument constructor.
p=test/'RovexLivingGlassRegressionSourceTest.kt'
patch(p,'''        assertTrue(glass.contains("RovexGlassOpticsDrawable(context, accent, secondaryAccent, tertiaryAccent, radius)"))''','''        assertTrue(glass.contains("RovexGlassOpticsDrawable(context, accent, secondaryAccent, tertiaryAccent, radius, showSpecularEdge)"))''','Living Glass optics constructor contract')
generated_glass_test=p.read_text()
if 'RovexGlassOpticsDrawable(context, accent, secondaryAccent, tertiaryAccent, radius, showSpecularEdge)' not in generated_glass_test or 'RovexGlassOpticsDrawable(context, accent, secondaryAccent, tertiaryAccent, radius)"))' in generated_glass_test:
    raise SystemExit('Living Glass regression test is stale relative to specular-edge constructor')

# Guard the generated Kotlin contract itself: Python-style boolean operators are not Kotlin.
generated_test=(test/'RovexPixelDynamicThemeTypographyRegressionSourceTest.kt').read_text()
if 'assertTrue(not ' in generated_test or 'assertTrue(!surfaces.contains(' not in generated_test:
    raise SystemExit('Pixel surface regression emitted invalid Kotlin negation')

print('ROVEX_761 applied')
