#!/usr/bin/env python3
"""Semantic colour ownership and lifecycle cost repair: v8.3.741 -> v8.3.742."""
from pathlib import Path
import sys

BASE = Path("app/src/main/java/com/localqbank/library")

def once(path: Path, old: str, new: str, label: str) -> None:
    source = path.read_text(encoding="utf-8")
    if source.count(old) == 0 and new in source:
        return
    if source.count(old) != 1:
        raise SystemExit(f"FATAL {label}: expected exactly one anchor, found {source.count(old)}")
    path.write_text(source.replace(old, new, 1), encoding="utf-8")

def patch(root: Path) -> None:
    gradle = root / "app/build.gradle.kts"
    g = gradle.read_text(encoding="utf-8")
    if 'versionCode = 828' in g and 'versionName = "8.3.742"' in g:
        engine = (root / BASE / "RovexThemeEngine.kt").read_text(encoding="utf-8")
        manager = (root / BASE / "ThemeManager.kt").read_text(encoding="utf-8")
        resilience = (root / BASE / "ResilienceManager.kt").read_text(encoding="utf-8")
        if all(x in engine for x in ("hasChromaticForeground", "v.background == null", "v.progressTintList == null")) and \
           "roles.successContainer;else->roles.warningContainer" in manager and \
           "a.window.decorView.post { RovexAdaptiveUi.apply(a); RovexThemeEngine.apply(a) }" not in resilience:
            print("PASS: v8.3.742 semantic colour ownership and lifecycle repair already applied")
            return
        raise SystemExit("FATAL partial v8.3.742 transformation")
    if 'versionCode = 827' not in g or 'versionName = "8.3.741"' not in g:
        raise SystemExit("FATAL baseline mismatch; expected v8.3.741 / code 827")

    manager_path = root / BASE / "ThemeManager.kt"
    once(manager_path,
         "    fun pastelPinkFill(c:Context)=colorRoles(c).surfaceContainer",
         """    fun pastelPinkFill(c:Context)=if(get(c)==PIXEL)mix(profile(c).panel,profile(c).accentSecondary,if(isDark(c)) .18f else .10f) else colorRoles(c).surfaceContainer""",
         "Pixel secondary container")

    old_fill = """    fun pastelAccentFill(c:Context,index:Int):Int {
        val i=((index%4)+4)%4
        return when(get(c)) {
            LIGHT -> when(i){0->Color.rgb(235,244,255);1->Color.rgb(224,241,239);2->Color.rgb(255,247,224);else->Color.rgb(232,239,249)}
            PIXEL -> when(i){0->colorRoles(c).primaryContainer;1->colorRoles(c).surfaceContainer;2->colorRoles(c).infoContainer;else->colorRoles(c).surfaceElevated}
            MINT -> when(i){0->Color.rgb(218,247,237);1->Color.rgb(215,242,248);2->Color.rgb(237,249,220);else->Color.rgb(218,240,231)}
            else -> when(i){0->pastelBlueFill(c);1->pastelPinkFill(c);2->pastelYellowFill(c);else->pastelBlueFill(c)}
        }
    }
    fun pastelAccentText(c:Context,index:Int)=when(index%4){0->pastelBlueText(c);1->pastelPinkText(c);2->pastelYellowText(c);else->neutralSlateText(c)}
"""
    new_fill = """    /**
     * Four distinct semantic containers in Pixel mode: primary blue, information blue,
     * success green and warning amber. Avoid neutral surface aliases in accent slots.
     */
    fun pastelAccentFill(c:Context,index:Int):Int {
        val i=((index%4)+4)%4
        val roles=colorRoles(c)
        return when(get(c)) {
            LIGHT -> when(i){0->Color.rgb(235,244,255);1->Color.rgb(224,241,239);2->Color.rgb(255,247,224);else->Color.rgb(232,239,249)}
            PIXEL -> when(i){0->roles.primaryContainer;1->roles.infoContainer;2->roles.successContainer;else->roles.warningContainer}
            MINT -> when(i){0->Color.rgb(218,247,237);1->Color.rgb(215,242,248);2->Color.rgb(237,249,220);else->Color.rgb(218,240,231)}
            else -> when(i){0->pastelBlueFill(c);1->pastelPinkFill(c);2->pastelYellowFill(c);else->pastelBlueFill(c)}
        }
    }
    fun pastelAccentText(c:Context,index:Int):Int {
        val i=((index%4)+4)%4
        val roles=colorRoles(c)
        return when(get(c)) {
            PIXEL -> when(i){0->roles.onPrimaryContainer;1->roles.info;2->roles.onSuccessContainer;else->roles.onWarningContainer}
            else -> when(i){0->pastelBlueText(c);1->pastelPinkText(c);2->pastelYellowText(c);else->neutralSlateText(c)}
        }
    }
"""
    once(manager_path, old_fill, new_fill, "Pixel semantic accent slot mapping")

    palette_path = root / BASE / "RovexPremiumPalette.kt"
    once(palette_path, "tertiary = rgb(218,88,76)", "tertiary = rgb(213,82,102)", "Pixel light tertiary accent")
    once(palette_path, "tertiary = rgb(255,153,132)", "tertiary = rgb(255,143,160)", "Pixel dark tertiary accent")

    engine_path = root / BASE / "RovexThemeEngine.kt"
    engine = """package com.localqbank.library

import android.app.Activity
import android.content.res.ColorStateList
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.view.View
import android.view.ViewGroup
import android.widget.*

/**
 * Conservative app-wide fallback styling.
 *
 * Explicit screen-owned backgrounds and chromatic foregrounds are authoritative. The
 * lifecycle pass may fill missing defaults, but must never flatten semantic UI styling.
 */
object RovexThemeEngine {
    private fun dp(v: Int, x: View) = (v * x.resources.displayMetrics.density).toInt().coerceAtLeast(1)

    private fun surface(x: View, top: Int, bottom: Int, stroke: Int, r: Int = 20) =
        GradientDrawable(GradientDrawable.Orientation.TL_BR, intArrayOf(top, bottom)).apply {
            cornerRadius = dp(r, x).toFloat()
            setStroke(dp(1, x), stroke)
        }

    fun apply(a: Activity) {
        val root = a.window.decorView.findViewById<ViewGroup>(android.R.id.content) ?: return
        if (root.background == null) root.background = ThemeManager.backgroundDrawable(a)
        walk(root, a, 0)
        RovexTouchFeedback.bindTree(root)
    }

    private fun walk(v: View, a: Activity, depth: Int) {
        if (v.tag == "rovexThemeSkip") return
        if ((v.tag as? String)?.startsWith("quiz:") == true) return
        when (v) {
            is Button -> { button(v, a); RovexTouchFeedback.bind(v) }
            is ImageButton -> imageButton(v, a)
            is EditText -> edit(v, a)
            is ProgressBar -> if (v.progressTintList == null) {
                v.progressTintList = ColorStateList.valueOf(ThemeManager.accent(a))
            }
            is ImageView -> image(v, a)
            is TextView -> text(v, a)
            is ViewGroup -> group(v, a, depth)
        }
        if (v is ViewGroup) {
            for (i in 0 until v.childCount) walk(v.getChildAt(i), a, depth + 1)
        }
    }

    private fun group(v: ViewGroup, a: Activity, depth: Int) {
        if (depth == 0) {
            if (v.background == null) v.background = ThemeManager.backgroundDrawable(a)
            return
        }
        val id = runCatching { v.resources.getResourceEntryName(v.id).lowercase() }.getOrDefault("")
        val cn = v.javaClass.name.lowercase()
        val semantic = id.contains("card") || id.contains("panel") || id.contains("sheet") ||
            id.contains("dialog") || id.contains("hero") || id.contains("nav") ||
            id.contains("pill") || id.contains("toolbar") || id.contains("search") ||
            cn.contains("cardview") || cn.contains("bottomsheet")
        // A pre-existing drawable is an explicit design decision; do not replace it.
        if (semantic && v.background == null && !id.contains("scroll") && !id.contains("list")) {
            val ac = ThemeManager.accent(a)
            val pixel = ThemeManager.get(a) == ThemeManager.PIXEL
            v.background = if (pixel) {
                RovexVisualSurfaceStyle.glass(a, if (id.contains("nav") || id.contains("pill")) 28f else 24f, prominent = true)
            } else {
                surface(v, ThemeManager.elevated(a), ThemeManager.panel(a),
                    Color.argb(if (ThemeManager.isDark(a)) 150 else 70, Color.red(ac), Color.green(ac), Color.blue(ac)),
                    if (id.contains("nav") || id.contains("pill")) 26 else 22)
            }
            v.elevation = if (pixel) 0f else dp(if (id.contains("nav") || id.contains("hero")) 8 else 3, v).toFloat()
            v.clipToOutline = true
        }
    }

    private fun image(v: ImageView, a: Activity) {
        val id = runCatching { v.resources.getResourceEntryName(v.id).lowercase() }.getOrDefault("")
        if (v.background == null && (id.contains("icon") || id.contains("avatar") ||
                id.contains("hero") || id.contains("medical") || id.contains("cube"))) {
            val ac = ThemeManager.accent(a)
            val pixel = ThemeManager.get(a) == ThemeManager.PIXEL
            v.background = if (pixel) RovexVisualSurfaceStyle.glass(a, 24f, prominent = true)
                else surface(v, ThemeManager.elevated(a), ThemeManager.peacockFill(a),
                    Color.argb(100, Color.red(ac), Color.green(ac), Color.blue(ac)), 18)
            v.elevation = if (pixel) 0f else dp(4, v).toFloat()
            v.clipToOutline = true
        }
    }

    /** Keep explicitly assigned chromatic status/accent colours intact. */
    private fun hasChromaticForeground(color: Int): Boolean {
        val hsv = FloatArray(3)
        Color.colorToHSV(color, hsv)
        return Color.alpha(color) >= 160 && hsv[1] >= 0.20f
    }

    private fun text(v: TextView, a: Activity) {
        val id = runCatching { v.resources.getResourceEntryName(v.id).lowercase() }.getOrDefault("")
        when {
            // Preserve screen-owned semantic/status colours before applying any generic fallback.
            hasChromaticForeground(v.currentTextColor) -> Unit
            id.contains("ai") || id.contains("ben") || id.contains("franken") ->
                v.setTextColor(ThemeManager.aiText(a))
            id.contains("hint") || id.contains("sub") || id.contains("muted") ->
                v.setTextColor(ThemeManager.muted(a))
            else -> v.setTextColor(ThemeManager.text(a))
        }
        if (v.textSize >= 16f) v.typeface = Typeface.create(v.typeface, Typeface.BOLD)
    }

    private fun button(v: Button, a: Activity) {
        val pixel = ThemeManager.get(a) == ThemeManager.PIXEL
        if (v.background == null) {
            v.background = RovexVisualSurfaceStyle.interactiveGlass(a, if (pixel) 30f else 18f, true)
        }
        if (!hasChromaticForeground(v.currentTextColor)) v.setTextColor(ThemeManager.peacockText(a))
        v.stateListAnimator = null
        v.elevation = if (pixel) 0f else dp(6, v).toFloat()
        v.minHeight = dp(48, v)
        v.isAllCaps = false
        v.setPadding(dp(16, v), dp(8, v), dp(16, v), dp(8, v))
        v.letterSpacing = .005f
    }

    private fun imageButton(v: ImageButton, a: Activity) {
        if (v.background == null) v.background = RovexVisualSurfaceStyle.interactiveGlass(a, 18f, false)
        if (v.elevation == 0f) v.elevation = dp(5, v).toFloat()
    }

    private fun edit(v: EditText, a: Activity) {
        val pixel = ThemeManager.get(a) == ThemeManager.PIXEL
        val ac = ThemeManager.accent(a)
        if (v.background == null) {
            v.background = if (pixel) RovexVisualSurfaceStyle.glass(a, 16f, false)
                else surface(v, ThemeManager.elevated(a), ThemeManager.panel(a),
                    Color.argb(80, Color.red(ac), Color.green(ac), Color.blue(ac)), 18)
        }
        if (!hasChromaticForeground(v.currentTextColor)) v.setTextColor(ThemeManager.text(a))
        v.setHintTextColor(ThemeManager.muted(a))
        v.setPadding(dp(15, v), v.paddingTop, dp(15, v), v.paddingBottom)
        if (v.elevation == 0f) v.elevation = dp(2, v).toFloat()
    }
}
"""
    engine_path.write_text(engine, encoding="utf-8")

    resilience_path = root / BASE / "ResilienceManager.kt"
    once(resilience_path,
         """                if (!hasScreenOwnedTheme(a)) {
                    a.window.decorView.post { RovexAdaptiveUi.apply(a); RovexThemeEngine.apply(a) }
                }
""",
         """                // Theme/adaptive traversal is performed after the Activity is resumed.
                // Repeating the same full-tree mutation from onActivityCreated caused a
                // redundant first-entry pass and could overwrite freshly inflated screen styles.
""",
         "remove duplicate onActivityCreated theme traversal")


    # Keep generated source contracts aligned with the intentional v8.3.742
    # semantic-theme ownership and version changes. These assertions validate
    # the new behavior; they do not weaken the production regression coverage.
    test_root = root / "app/src/test/java/com/localqbank/library"

    owner_test = test_root / "RovexHomeSingleThemeOwnerContractTest.kt"
    once(owner_test,
         """    @Test
    fun modernScreensOwnTheirThemeWithoutGlobalPostBuildMutation() {
        val lifecycle = source("ResilienceManager.kt")
        assertTrue(lifecycle.contains("activity is MainActivity"))
        assertTrue(lifecycle.contains("activity is MainQBankLibraryActivity"))
        assertTrue(lifecycle.contains("activity is RenActivity"))
        assertTrue(lifecycle.contains("activity is FlashcardActivity"))
        assertTrue(lifecycle.contains("if (!hasScreenOwnedTheme(activity))"))
        assertTrue(lifecycle.contains("if (!hasScreenOwnedTheme(a))"))
    }""",
         """    @Test
    fun themeTraversalUsesSingleResumedFallbackPass() {
        val lifecycle = source("ResilienceManager.kt")
        assertTrue(lifecycle.contains("activity is MainActivity"))
        assertTrue(lifecycle.contains("activity is MainQBankLibraryActivity"))
        assertTrue(lifecycle.contains("activity is RenActivity"))
        assertTrue(lifecycle.contains("activity is FlashcardActivity"))
        assertTrue(lifecycle.contains("if (!hasScreenOwnedTheme(activity))"))
        assertTrue(lifecycle.contains("RovexAdaptiveUi.apply(activity)"))
        assertTrue(lifecycle.contains("RovexThemeEngine.apply(activity)"))
        assertTrue(lifecycle.split("RovexAdaptiveUi.apply(activity)").size == 2)
        assertTrue(lifecycle.split("RovexThemeEngine.apply(activity)").size == 2)
        assertFalse(lifecycle.contains("if (!hasScreenOwnedTheme(a))"))
        assertFalse(lifecycle.contains("a.window.decorView.post { RovexAdaptiveUi.apply(a); RovexThemeEngine.apply(a) }"))
    }""",
         "single resumed theme traversal contract")

    glass_test = test_root / "RovexLivingGlassRegressionSourceTest.kt"
    glass_source = glass_test.read_text(encoding="utf-8")
    method_start = "    @Test fun interactiveSurfacesKeepPlatformRippleAndTouchFeedback() {"
    method_end = "    @Test fun selectedNavigationUsesThemeAdaptiveGlassCapsule() {"
    if glass_source.count(method_start) != 1 or glass_source.count(method_end) != 1:
        raise SystemExit("FATAL Living Glass interaction test boundaries changed")
    method_begin = glass_source.index(method_start)
    method_finish = glass_source.index(method_end, method_begin)
    new_method = """    @Test fun interactiveSurfacesKeepPlatformRippleAndTouchFeedback() {
        val glass = source("RovexVisualSurfaceStyle.kt")
        assertTrue(glass.contains("RippleDrawable("))
        assertTrue(glass.contains("RovexTouchFeedback.bind(view)"))
        val home = source("RovexHomeRevolution.kt")
        assertTrue(home.contains("homeInteractiveSurface(a,18f,false)"))
        val engine = source("RovexThemeEngine.kt")
        val normalizedEngine = engine.filterNot { it.isWhitespace() }
        assertTrue(normalizedEngine.contains("RovexVisualSurfaceStyle.interactiveGlass(a,if(pixel)30felse18f,true)"))
        assertTrue(normalizedEngine.contains("RovexVisualSurfaceStyle.interactiveGlass(a,18f,false)"))
    }

"""
    if new_method.strip() not in glass_source[method_begin:method_finish]:
        glass_source = glass_source[:method_begin] + new_method + glass_source[method_finish:]
        glass_test.write_text(glass_source, encoding="utf-8")

    version_test = test_root / "RovexPhase22HomeAndStudyToolsContractTest.kt"
    once(version_test, 'versionCode = 827', 'versionCode = 828', "version code contract")
    once(version_test, '8.3.741', '8.3.742', "version name contract")

    pixel_test = test_root / "RovexPixelExpressiveUiRegressionSourceTest.kt"
    once(pixel_test, 'tertiary = rgb(218,88,76)', 'tertiary = rgb(213,82,102)', "Pixel light tertiary contract")
    once(pixel_test, 'tertiary = rgb(255,153,132)', 'tertiary = rgb(255,143,160)', "Pixel dark tertiary contract")
    once(pixel_test,
         'val p=source("RovexPremiumPalette.kt");assertTrue(p.contains("tertiary = rgb(213,82,102)"));assertTrue(p.contains("tertiary = rgb(255,143,160)"));assertTrue(p.contains("bg = rgb(15,27,48)"))',
         'val p=source("RovexPremiumPalette.kt");assertTrue(p.contains("tertiary = rgb(213,82,102)"));assertTrue(p.contains("tertiary = rgb(255,143,160)"));assertTrue(p.contains("bg = rgb(15,27,48)"));assertTrue(source("ThemeManager.kt").contains("roles.successContainer"));assertTrue(source("ThemeManager.kt").contains("roles.warningContainer"))',
         "Pixel semantic accent mapping contract")
    generated_pixel_test = pixel_test.read_text(encoding="utf-8")
    if 'val theme=source("ThemeManager.kt")' in generated_pixel_test:
        raise SystemExit("FATAL duplicate-prone local theme binding remains in Pixel regression test")

    g2 = g.replace('versionCode = 827', 'versionCode = 828', 1).replace('versionName = "8.3.741"', 'versionName = "8.3.742"', 1)
    if g2 == g or 'versionCode = 828' not in g2 or 'versionName = "8.3.742"' not in g2:
        raise SystemExit("FATAL version update postcondition failed")
    gradle.write_text(g2, encoding="utf-8")

    # Required postconditions prevent a partially transformed source from reaching Gradle.
    manager = manager_path.read_text(encoding="utf-8")
    palette = palette_path.read_text(encoding="utf-8")
    engine_now = engine_path.read_text(encoding="utf-8")
    resilience = resilience_path.read_text(encoding="utf-8")
    checks = [
        "roles.successContainer;else->roles.warningContainer" in manager,
        "roles.onSuccessContainer;else->roles.onWarningContainer" in manager,
        "mix(profile(c).panel,profile(c).accentSecondary" in manager,
        "tertiary = rgb(213,82,102)" in palette,
        "tertiary = rgb(255,143,160)" in palette,
        "hasChromaticForeground" in engine_now,
        "v.background == null" in engine_now,
        "v.progressTintList == null" in engine_now,
        "a.window.decorView.post { RovexAdaptiveUi.apply(a); RovexThemeEngine.apply(a) }" not in resilience,
    ]
    if not all(checks):
        raise SystemExit("FATAL v8.3.742 semantic colour/lifecycle postcondition failed")
    print("PASS: v8.3.742 semantic colour ownership and lifecycle repair")

if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: rovex_753_semantic_color_ownership_overlay.py PROJECT_DIR")
    patch(Path(sys.argv[1]))
