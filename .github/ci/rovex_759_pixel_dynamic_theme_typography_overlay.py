#!/usr/bin/env python3
"""Pixel wallpaper-tonal expansion, prominent surfaces and Plus Jakarta Sans typography for v8.3.747."""
from pathlib import Path
import shutil
import sys

BASE = Path("app/src/main/java/com/localqbank/library")
FONT = "PlusJakartaSans[wght].ttf"

def once(path: Path, old: str, new: str, label: str) -> None:
    source = path.read_text(encoding="utf-8")
    count = source.count(old)
    if count == 0 and new in source:
        return
    if count != 1:
        raise SystemExit(f"FATAL {label}: expected exactly one anchor, found {count}")
    path.write_text(source.replace(old, new, 1), encoding="utf-8")

def patch(root: Path) -> None:
    gradle = root / "app/build.gradle.kts"
    g = gradle.read_text(encoding="utf-8")
    if 'versionCode = 833' in g and 'versionName = "8.3.747"' in g:
        if (root / "app/src/main/assets/fonts" / FONT).is_file():
            print("PASS: v8.3.747 Pixel theme overlay already applied")
            return
        raise SystemExit("FATAL partial v8.3.747 Pixel theme overlay")
    if 'versionCode = 832' not in g or 'versionName = "8.3.746"' not in g:
        raise SystemExit("FATAL Pixel theme overlay accepts only v8.3.746/code 832")

    repo = Path(__file__).resolve().parents[1]
    assets = repo / "assets"
    font = assets / FONT
    license_file = assets / "PlusJakartaSans-OFL.txt"
    if not font.is_file() or font.stat().st_size < 150_000 or not license_file.is_file():
        raise SystemExit("FATAL missing or truncated Plus Jakarta Sans variable font / OFL license")
    font_dir = root / "app/src/main/assets/fonts"
    font_dir.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(font, font_dir / FONT)
    shutil.copyfile(license_file, font_dir / "PlusJakartaSans-OFL.txt")

    palette = root / BASE / "RovexPremiumPalette.kt"
    s = palette.read_text(encoding="utf-8")
    start = s.find("    fun forContext(context: Context, key: String, dark: Boolean): RovexColorRoles {")
    marker = "    /** Pixel Material 3 Expressive: vivid blue, teal, coral and amber over chromatic surfaces. */"
    end = s.find(marker, start)
    if start < 0 or end < 0:
        if 'tone("neutral2"' not in s:
            raise SystemExit("FATAL Pixel palette forContext anchor mismatch")
    else:
        dynamic = '''    fun forContext(context: Context, key: String, dark: Boolean): RovexColorRoles {
        val fallback = forKey(key, dark)
        if (key != PIXEL || !hasSystemPalette(context) || !ThemeManager.dynamicColorEnabled(context)) return fallback
        // Read each Android 12+ wallpaper-derived tone independently; partial OEM resource sets fail safe.
        fun tone(palette: String, value: Int): Int? {
            val id = context.resources.getIdentifier("system_" + palette + "_" + value, "color", "android")
            if (id == 0) return null
            return runCatching { context.getColor(id) }.getOrNull()
        }
        fun readable(candidate: Int, background: Int, stableFallback: Int): Int {
            if (RovexContrastPolicy.contrastRatio(candidate, background) >= 4.5) return candidate
            if (RovexContrastPolicy.contrastRatio(stableFallback, background) >= 4.5) return stableFallback
            return RovexContrastPolicy.onColor(background)
        }
        val background = tone("neutral1", if (dark) 900 else 10) ?: fallback.background
        val surface = tone("neutral1", if (dark) 800 else 0) ?: fallback.surface
        val container = tone("neutral1", if (dark) 700 else 50) ?: fallback.surfaceContainer
        val elevated = tone("neutral1", if (dark) 600 else 0) ?: fallback.surfaceElevated
        val primary = tone("accent1", if (dark) 200 else 600) ?: fallback.primary
        val primaryContainer = tone("accent1", if (dark) 700 else 100) ?: fallback.primaryContainer
        val secondary = tone("accent2", if (dark) 200 else 600) ?: fallback.secondary
        val tertiary = tone("accent3", if (dark) 200 else 600) ?: fallback.tertiary
        val onSurfaceCandidate = tone("neutral1", if (dark) 100 else 900) ?: fallback.onSurface
        val onVariantCandidate = tone("neutral2", if (dark) 200 else 700) ?: fallback.onSurfaceVariant
        val outline = tone("neutral2", if (dark) 500 else 400) ?: fallback.outline
        val outlineStrong = tone("neutral2", if (dark) 300 else 600) ?: fallback.outlineStrong
        val infoCandidate = tone("accent2", if (dark) 200 else 700) ?: fallback.info
        val infoContainer = tone("accent2", if (dark) 700 else 100) ?: fallback.infoContainer
        val selected = tone("accent1", if (dark) 700 else 100) ?: fallback.selectedContainer
        val nav = tone("neutral1", if (dark) 900 else 10) ?: fallback.navSurface
        val navSelected = tone("accent1", if (dark) 700 else 100) ?: fallback.navSelected
        val navOn = tone("accent1", if (dark) 100 else 900) ?: fallback.navOnSelected
        val onPrimaryCandidate = tone("accent1", if (dark) 800 else 0) ?: fallback.onPrimary
        val onPrimaryContainerCandidate = tone("accent1", if (dark) 100 else 900) ?: fallback.onPrimaryContainer
        // Success, error and warning roles are deliberately omitted: wallpaper hues never redefine status meaning.
        return fallback.copy(
            background = background, surface = surface, surfaceContainer = container, surfaceElevated = elevated,
            primary = primary, onPrimary = readable(onPrimaryCandidate, primary, fallback.onPrimary),
            primaryContainer = primaryContainer,
            onPrimaryContainer = readable(onPrimaryContainerCandidate, primaryContainer, fallback.onPrimaryContainer),
            secondary = secondary, tertiary = tertiary,
            onSurface = readable(onSurfaceCandidate, surface, fallback.onSurface),
            onSurfaceVariant = readable(onVariantCandidate, surface, fallback.onSurfaceVariant),
            outline = outline, outlineStrong = outlineStrong, info = readable(infoCandidate, infoContainer, fallback.info), infoContainer = infoContainer,
            selectedContainer = selected, navSurface = nav, navSelected = navSelected,
            navOnSelected = readable(navOn, navSelected, fallback.navOnSelected)
        )
    }

'''
        palette.write_text(s[:start] + dynamic + s[end:], encoding="utf-8")

    # Extend the existing shared Pixel surface owner; do not create a second theme engine.
    surfaces = root / BASE / "RovexVisualSurfaceStyle.kt"
    pixel_surface = '''    private fun alphaColor(color: Int, alpha: Int): Int =
        Color.argb(alpha.coerceIn(0, 255), Color.red(color), Color.green(color), Color.blue(color))

    /** Chromatic Pixel treatment for prominent surfaces; ordinary surfaces remain neutral. */
    fun pixelSurface(context: Context, radiusDp: Float, prominent: Boolean): Drawable {
        val roles = ThemeManager.colorRoles(context)
        val dark = ThemeManager.isDark(context)
        val radius = radiusPx(context, radiusDp)
        val base = GradientDrawable(
            GradientDrawable.Orientation.TL_BR,
            intArrayOf(
                if (prominent) roles.surfaceElevated else roles.surfaceContainer,
                if (prominent) roles.surface else roles.surfaceElevated
            )
        ).apply { cornerRadius = radius }
        if (!prominent) return base
        val wash = GradientDrawable(
            GradientDrawable.Orientation.TL_BR,
            intArrayOf(
                alphaColor(roles.primary, if (dark) 44 else 30),
                alphaColor(roles.secondary, if (dark) 26 else 16),
                alphaColor(roles.tertiary, if (dark) 18 else 12),
                Color.TRANSPARENT
            )
        ).apply { cornerRadius = radius }
        return LayerDrawable(arrayOf(base, wash))
    }

'''
    once(surfaces,
         "    fun glass(context: Context, radiusDp: Float, prominent: Boolean = false): Drawable {",
         pixel_surface + "    fun glass(context: Context, radiusDp: Float, prominent: Boolean = false): Drawable {",
         "Pixel prominent surface material")
    # Scope the insertion to glass() because the glass-disabled guard also exists in selection().
    surface_source = surfaces.read_text(encoding="utf-8")
    glass_start = surface_source.find("    fun glass(context: Context, radiusDp: Float, prominent: Boolean = False): Drawable {")
    if glass_start < 0:
        glass_start = surface_source.find("    fun glass(context: Context, radiusDp: Float, prominent: Boolean = false): Drawable {")
    glass_end = surface_source.find("    /** Platform ripple", glass_start)
    if glass_start < 0 or glass_end < 0:
        raise SystemExit("FATAL Pixel glass() boundaries changed")
    glass_body = surface_source[glass_start:glass_end]
    glass_guard = "        if (!RovexSurfaceSettings.isGlassEnabled(context)) {"
    glass_route = "        if (ThemeManager.get(context) == ThemeManager.PIXEL && prominent) return pixelSurface(context, radiusDp, true)\n"
    if glass_route.strip() not in glass_body:
        if glass_body.count(glass_guard) != 1:
            raise SystemExit(f"FATAL prominent Pixel glass routing: expected one guard inside glass(), found {glass_body.count(glass_guard)}")
        glass_body = glass_body.replace(glass_guard, glass_route + glass_guard, 1)
        surface_source = surface_source[:glass_start] + glass_body + surface_source[glass_end:]
        surfaces.write_text(surface_source, encoding="utf-8")
    # Route filled interactive Home surfaces and Home panels through this same material owner.
    surface_source = surfaces.read_text(encoding="utf-8")
    interactive_start = surface_source.find("    fun homeInteractive(")
    panel_start = surface_source.find("    fun homePanel(", interactive_start)
    apply_start = surface_source.find("    fun apply(", panel_start)
    if interactive_start < 0 or panel_start < 0 or apply_start < 0:
        raise SystemExit("FATAL Pixel Home surface function boundaries changed")
    interactive_body = surface_source[interactive_start:panel_start]
    interactive_route = "        if (filled && ThemeManager.get(context) == ThemeManager.PIXEL) {"
    if interactive_route not in interactive_body:
        signature_end = interactive_body.find("{")
        if signature_end < 0:
            raise SystemExit("FATAL Pixel homeInteractive signature changed")
        ripple_branch = """ 
        if (filled && ThemeManager.get(context) == ThemeManager.PIXEL) {
            val radius = radiusPx(context, radiusDp)
            val mask = GradientDrawable().apply { setColor(Color.WHITE); cornerRadius = radius }
            val accent = ThemeManager.accent(context)
            return RippleDrawable(
                ColorStateList.valueOf(Color.argb(if (ThemeManager.isDark(context)) 54 else 34,
                    Color.red(accent), Color.green(accent), Color.blue(accent))),
                pixelSurface(context, radiusDp, true),
                mask
            )
        }
"""
        interactive_body = interactive_body[:signature_end + 1] + ripple_branch + interactive_body[signature_end + 1:]
        surface_source = surface_source[:interactive_start] + interactive_body + surface_source[panel_start:]
        panel_start = surface_source.find("    fun homePanel(", interactive_start)
        apply_start = surface_source.find("    fun apply(", panel_start)
    panel_body = surface_source[panel_start:apply_start]
    panel_route = "        if (ThemeManager.get(context) == ThemeManager.PIXEL) return pixelSurface(context, radiusDp, true)\n"
    if panel_route.strip() not in panel_body:
        signature_end = panel_body.find("{")
        if signature_end < 0:
            raise SystemExit("FATAL Pixel homePanel signature changed")
        panel_body = panel_body[:signature_end + 1] + "\n" + panel_route + panel_body[signature_end + 1:]
        surface_source = surface_source[:panel_start] + panel_body + surface_source[apply_start:]
    surfaces.write_text(surface_source, encoding="utf-8")


    # Keep one shared typography owner and a bounded variable-font cache.
    typography = root / BASE / "RovexVisualTypography.kt"
    typography.write_text('''package com.localqbank.library

import android.content.Context
import android.graphics.Typeface
import android.widget.TextView
import androidx.compose.ui.text.font.FontFamily
import java.util.concurrent.ConcurrentHashMap

/** Shared typography tokens and font loader; no parallel theme owner is introduced. */
object RovexVisualTypography {
    const val ACTION_SP = 11.5f
    const val ACTION_EMPHASIS_SP = 10.5f
    const val PLUS_JAKARTA = "plus-jakarta-sans"
    private const val PLUS_JAKARTA_ASSET = "fonts/PlusJakartaSans[wght].ttf"
    private val cache = ConcurrentHashMap<Int, Typeface>()

    private fun load(context: Context, requestedWeight: Int): Typeface? {
        val weight = requestedWeight.coerceIn(200, 800)
        cache[weight]?.let { return it }
        val loaded = try {
            Typeface.Builder(context.assets, PLUS_JAKARTA_ASSET).setWeight(weight)
                .setFontVariationSettings("'wght' $weight").setFallback("sans-serif").build()
        } catch (_: Exception) { return null }
        return cache.putIfAbsent(weight, loaded) ?: loaded
    }

    fun pixelTypeface(context: Context, weight: Int): Typeface? =
        if (ThemeManager.get(context) == ThemeManager.PIXEL) load(context, weight) else null

    fun resolveTypeface(context: Context, family: String, weight: Int): Typeface =
        if (family == PLUS_JAKARTA) load(context, weight)
            ?: Typeface.create("sans-serif", if (weight >= 600) Typeface.BOLD else Typeface.NORMAL)
        else Typeface.create(family, if (weight >= 600) Typeface.BOLD else Typeface.NORMAL)

    fun applyPixelTypeface(view: TextView, context: Context, weight: Int) {
        pixelTypeface(context, weight)?.let { view.typeface = it }
    }

    fun composeFontFamily(context: Context): FontFamily = pixelTypeface(context, 500)?.let { FontFamily(it) } ?: FontFamily.SansSerif
}
''', encoding="utf-8")

    engine = root / BASE / "RovexThemeEngine.kt"
    old_apply = '''    fun apply(a: Activity) {
        val root = a.window.decorView.findViewById<ViewGroup>(android.R.id.content) ?: return
        if (root.background == null) root.background = ThemeManager.backgroundDrawable(a)
        walk(root, a, 0)
        RovexTouchFeedback.bindTree(root)
    }
'''
    new_apply = old_apply + '''
    /** Apply typography to screen-owned renderers without replacing their semantic colours. */
    fun applyTypographyOnly(a: Activity) {
        val root = a.window.decorView.findViewById<ViewGroup>(android.R.id.content) ?: return
        applyTypographyTree(root, a)
    }

    private fun applyTypographyTree(view: View, activity: Activity) {
        if (view.tag == "rovexThemeSkip" || (view.tag as? String)?.startsWith("quiz:") == true) return
        when (view) {
            is EditText -> RovexVisualTypography.applyPixelTypeface(view, activity, 400)
            is Button -> RovexVisualTypography.applyPixelTypeface(view, activity, 600)
            is TextView -> {
                val id = runCatching { view.resources.getResourceEntryName(view.id).lowercase() }.getOrDefault("")
                val textSp = view.textSize / activity.resources.displayMetrics.scaledDensity.coerceAtLeast(1f)
                val weight = when {
                    id.contains("title") || id.contains("headline") || id.contains("hero") || textSp >= 22f -> 700
                    view.typeface?.isBold == true -> 600
                    textSp >= 16f -> 500
                    else -> 400
                }
                RovexVisualTypography.applyPixelTypeface(view, activity, weight)
            }
        }
        if (view is ViewGroup) for (index in 0 until view.childCount) applyTypographyTree(view.getChildAt(index), activity)
    }
'''
    once(engine, old_apply, new_apply, "screen-owned typography traversal")
    s = engine.read_text(encoding="utf-8")
    old_text = '        if (v.textSize >= 16f) v.typeface = Typeface.create(v.typeface, Typeface.BOLD)'
    new_text = '''        if (ThemeManager.get(a) == ThemeManager.PIXEL) {
            val textSp = v.textSize / a.resources.displayMetrics.scaledDensity.coerceAtLeast(1f)
            val weight = when {
                id.contains("title") || id.contains("headline") || id.contains("hero") || textSp >= 22f -> 700
                v.typeface?.isBold == true -> 600
                textSp >= 16f -> 500
                else -> 400
            }
            RovexVisualTypography.applyPixelTypeface(v, a, weight)
        } else if (v.textSize >= 16f) v.typeface = Typeface.create(v.typeface, Typeface.BOLD)'''
    once(engine, old_text, new_text, "Pixel TextView weight mapping")
    once(engine, '        v.letterSpacing = .005f',
         '        v.letterSpacing = .005f\n        RovexVisualTypography.applyPixelTypeface(v, a, 600)', "Pixel button typography")
    once(engine, '        if (v.elevation == 0f) v.elevation = dp(2, v).toFloat()',
         '        if (v.elevation == 0f) v.elevation = dp(2, v).toFloat()\n        RovexVisualTypography.applyPixelTypeface(v, a, 400)', "Pixel EditText typography")

    # Quiz font preference: Pixel default unless the user has an explicit saved choice.
    prefs = root / BASE / "QuizUiPreferences.kt"
    s = prefs.read_text(encoding="utf-8")
    s = s.replace('private val prefs = context.getSharedPreferences("ui", Context.MODE_PRIVATE)',
                  'private val app = context.applicationContext\n    private val prefs = app.getSharedPreferences("ui", Context.MODE_PRIVATE)')
    s = s.replace('fun fontFamily(): String = prefs.getString("quiz_font_family", "sans-serif") ?: "sans-serif"',
                  'fun fontFamily(): String = prefs.getString("quiz_font_family", null) ?: if (ThemeManager.get(app) == ThemeManager.PIXEL) RovexVisualTypography.PLUS_JAKARTA else "sans-serif"')
    if "RovexVisualTypography.PLUS_JAKARTA" not in s: raise SystemExit("FATAL QuizUiPreferences font default anchor")
    prefs.write_text(s, encoding="utf-8")

    main_prefs = root / BASE / "MainUiPreferences.kt"
    s = main_prefs.read_text(encoding="utf-8")
    s = s.replace('private val prefs = context.getSharedPreferences("ui", Context.MODE_PRIVATE)',
                  'private val app = context.applicationContext\n    private val prefs = app.getSharedPreferences("ui", Context.MODE_PRIVATE)')
    s = s.replace('fun quizFontFamily(): String = prefs.getString("quiz_font_family", "sans-serif") ?: "sans-serif"',
                  'fun quizFontFamily(): String = prefs.getString("quiz_font_family", null) ?: if (ThemeManager.get(app) == ThemeManager.PIXEL) RovexVisualTypography.PLUS_JAKARTA else "sans-serif"')
    s = s.replace('setOf("sans-serif", "serif", "sans-serif-condensed", "sans-serif-light")',
                  'setOf("sans-serif", "serif", "sans-serif-condensed", "sans-serif-light", RovexVisualTypography.PLUS_JAKARTA)')
    if "RovexVisualTypography.PLUS_JAKARTA" not in s: raise SystemExit("FATAL MainUiPreferences font picker anchor")
    main_prefs.write_text(s, encoding="utf-8")

    settings_repo = root / BASE / "SettingsViewModel.kt"
    s = settings_repo.read_text(encoding="utf-8")
    s = s.replace('fun quizFont(): String = ui.getString("quiz_font_family", "sans-serif") ?: "sans-serif"',
                  'fun quizFont(): String = ui.getString("quiz_font_family", null) ?: if (ThemeManager.get(app) == ThemeManager.PIXEL) RovexVisualTypography.PLUS_JAKARTA else "sans-serif"')
    if "RovexVisualTypography.PLUS_JAKARTA" not in s: raise SystemExit("FATAL SettingsRepository font default anchor")
    settings_repo.write_text(s, encoding="utf-8")

    settings = root / BASE / "SettingsScreen.kt"
    s = settings.read_text(encoding="utf-8")
    s = s.replace('val keys=arrayOf("sans-serif","serif","sans-serif-condensed","monospace")',
                  'val keys=arrayOf("sans-serif","serif","sans-serif-condensed","monospace",RovexVisualTypography.PLUS_JAKARTA)')
    s = s.replace('val labels=arrayOf("Modern Sans","Textbook Serif","Compact Sans","Monospace")',
                  'val labels=arrayOf("Modern Sans","Textbook Serif","Compact Sans","Monospace","Plus Jakarta Sans")')
    s = s.replace('Typeface.create(key,Typeface.BOLD)', 'RovexVisualTypography.resolveTypeface(activity,key,700)')
    s = s.replace('Typeface.create(key,Typeface.NORMAL)', 'RovexVisualTypography.resolveTypeface(activity,key,400)')
    if "Plus Jakarta Sans" not in s: raise SystemExit("FATAL Settings font picker anchor")
    settings.write_text(s, encoding="utf-8")

    replacements = {
        "QuizActivity.kt": [('Typeface.create(fontFamily, Typeface.NORMAL)', 'RovexVisualTypography.resolveTypeface(this@QuizActivity, fontFamily, 400)')],
        "QuizLayoutBuilder.kt": [('Typeface.create(fontFamily, Typeface.BOLD)', 'RovexVisualTypography.resolveTypeface(context, fontFamily, 700)')],
        "QuizAnswerPresentationController.kt": [('Typeface.create(fontFamily(),Typeface.BOLD)', 'RovexVisualTypography.resolveTypeface(context,fontFamily(),700)')],
        "QuizRichTextRenderer.kt": [
            ('setTypeface(Typeface.create(fontFamily, if (bold) Typeface.BOLD else Typeface.NORMAL), if (bold) Typeface.BOLD else Typeface.NORMAL)', 'setTypeface(RovexVisualTypography.resolveTypeface(context, fontFamily, if (bold) 700 else 400))'),
            ('Typeface.create(fontFamily, if (bold) Typeface.BOLD else Typeface.NORMAL)', 'RovexVisualTypography.resolveTypeface(context, fontFamily, if (bold) 700 else 400)'),
            ('Typeface.create(fontFamily, Typeface.BOLD)', 'RovexVisualTypography.resolveTypeface(context, fontFamily, 700)')],
        "QuizQuestionPresentationRenderer.kt": [('Typeface.create(fontFamily, Typeface.BOLD)', 'RovexVisualTypography.resolveTypeface(context, fontFamily, 700)')]
    }
    for name, pairs in replacements.items():
        path = root / BASE / name
        s = path.read_text(encoding="utf-8")
        for old, new in pairs: s = s.replace(old, new)
        if "Typeface.create(fontFamily" in s or "Typeface.create(fontFamily()" in s:
            raise SystemExit(f"FATAL unresolved quiz font family call: {name}")
        path.write_text(s, encoding="utf-8")

    ai = root / BASE / "ui/ai/BenAiComposeSurface.kt"
    s = ai.read_text(encoding="utf-8")
    if "RovexVisualTypography.composeFontFamily(context)" not in s:
        s = s.replace('package com.localqbank.library.ui.ai\n', 'package com.localqbank.library.ui.ai\n\nimport com.localqbank.library.RovexVisualTypography\n')
        if "import androidx.compose.ui.platform.LocalContext" not in s:
            s = s.replace('import androidx.compose.ui.Modifier\n', 'import androidx.compose.ui.Modifier\nimport androidx.compose.ui.platform.LocalContext\n')
        s = s.replace('''    val scheme = if (dark) {\n''', '''    val context = LocalContext.current\n    val fontFamily = RovexVisualTypography.composeFontFamily(context)\n    val scheme = if (dark) {\n''')
        s = s.replace('Text(title, style = MaterialTheme.typography.titleMedium)', 'Text(title, style = MaterialTheme.typography.titleMedium.copy(fontFamily = fontFamily))')
        s = s.replace('Text(profile)', 'Text(profile, fontFamily = fontFamily)')
        s = s.replace('Text("Evidence $localEvidence")', 'Text("Evidence $localEvidence", fontFamily = fontFamily)')
        s = s.replace('Text(neuralState)', 'Text(neuralState, fontFamily = fontFamily)')
    if "RovexVisualTypography.composeFontFamily(context)" not in s: raise SystemExit("FATAL Ben Compose font anchor")
    ai.write_text(s, encoding="utf-8")

    qbank = root / BASE / "ExamQBankDistributionActivity.kt"
    s = qbank.read_text(encoding="utf-8")
    s = s.replace('Text(mode.label, fontSize = 12.sp)',
                  'Text(mode.label, fontSize = 12.sp, fontFamily = RovexVisualTypography.composeFontFamily(this@ExamQBankDistributionActivity))')
    if "RovexVisualTypography.composeFontFamily(this@ExamQBankDistributionActivity)" not in s:
        raise SystemExit("FATAL QBank Compose font anchor")
    qbank.write_text(s, encoding="utf-8")

    lifecycle = root / BASE / "ResilienceManager.kt"
    old_lifecycle = '''                if (!hasScreenOwnedTheme(activity)) {\n                    RovexAdaptiveUi.apply(activity)\n                    RovexThemeEngine.apply(activity)\n                }\n'''
    new_lifecycle = '''                if (!hasScreenOwnedTheme(activity)) {\n                    RovexAdaptiveUi.apply(activity)\n                    RovexThemeEngine.apply(activity)\n                } else {\n                    // Preserve screen-owned semantic colours while sharing the theme typography.\n                    RovexThemeEngine.applyTypographyOnly(activity)\n                }\n'''
    once(lifecycle, old_lifecycle, new_lifecycle, "screen-owned typography lifecycle")

    # Align the existing source contract with the equivalent resource-name construction.
    profile_test = root / "app/src/test/java/com/localqbank/library/RovexThemeProfileTest.kt"
    old_contract = "        assertTrue(palette.contains(\"system_${'$'}{palette}_${'$'}tone\"))"
    new_contract = "        assertTrue(palette.contains(\"\\\"system_\\\" + palette + \\\"_\\\" + value\"))"
    profile_source = profile_test.read_text(encoding="utf-8")
    if old_contract in profile_source:
        profile_source = profile_source.replace(old_contract, new_contract, 1)
    elif new_contract not in profile_source:
        raise SystemExit("FATAL dynamic Material You resource-name source contract changed")
    profile_test.write_text(profile_source, encoding="utf-8")
    # Regression and runtime tests are copied from this PR's pinned source assets.
    test_assets = [
        ("RovexPixelDynamicThemeTypographyRegressionSourceTest.kt", "app/src/test/java/com/localqbank/library/RovexPixelDynamicThemeTypographyRegressionSourceTest.kt"),
        ("RovexPixelDynamicThemeTypographyInstrumentedTest.kt", "app/src/androidTest/java/com/localqbank/library/RovexPixelDynamicThemeTypographyInstrumentedTest.kt")
    ]
    for source_name, target_name in test_assets:
        source = assets / source_name
        target = root / target_name
        if not source.is_file(): raise SystemExit(f"FATAL missing theme regression test asset: {source_name}")
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)

    for contract_name in ("RovexPhase22HomeAndStudyToolsContractTest.kt", "RovexQBankExplorerAndInteractiveGraphContractTest.kt"):
        contract = root / "app/src/test/java/com/localqbank/library" / contract_name
        text = contract.read_text(encoding="utf-8")
        old_code, new_code = "versionCode = 832", "versionCode = 833"
        if text.count(old_code) == 1:
            text = text.replace(old_code, new_code, 1)
        elif text.count(new_code) != 1:
            raise SystemExit(
                f"FATAL unexpected versionCode contract in {contract_name}: "
                f"code832={text.count(old_code)}, code833={text.count(new_code)}"
            )
        # Some generated source contracts assert only versionCode. Update the versionName
        # literal when present, but do not require an assertion the contract never had.
        old_name, new_name = "8.3.746", "8.3.747"
        if text.count(old_name) == 1 and text.count(new_name) == 0:
            text = text.replace(old_name, new_name, 1)
        elif text.count(old_name) > 1 or text.count(new_name) > 1:
            raise SystemExit(f"FATAL ambiguous versionName contract in {contract_name}")
        contract.write_text(text, encoding="utf-8")

    g = gradle.read_text(encoding="utf-8")
    if g.count("versionCode = 832") != 1 or g.count('versionName = "8.3.746"') != 1:
        raise SystemExit("FATAL ambiguous Gradle version transition")
    g = g.replace("versionCode = 832", "versionCode = 833", 1).replace('versionName = "8.3.746"', 'versionName = "8.3.747"', 1)
    gradle.write_text(g, encoding="utf-8")
    print("PASS: v8.3.747 Pixel dynamic colours and Plus Jakarta Sans applied")

if __name__ == "__main__":
    if len(sys.argv) != 2: raise SystemExit("usage: rovex_759_pixel_dynamic_theme_typography_overlay.py PROJECT_ROOT")
    patch(Path(sys.argv[1]))
}{palette}_${'
    new_contract = '        assertTrue(palette.contains("\"system_\" + palette + \"_\" + value"))'
    profile_source = profile_test.read_text(encoding="utf-8")
    if old_contract in profile_source:
        profile_source = profile_source.replace(old_contract, new_contract, 1)
    elif new_contract not in profile_source:
        raise SystemExit("FATAL dynamic Material You resource-name source contract changed")
    profile_test.write_text(profile_source, encoding="utf-8")
    # Regression and runtime tests are copied from this PR's pinned source assets.
    test_assets = [
        ("RovexPixelDynamicThemeTypographyRegressionSourceTest.kt", "app/src/test/java/com/localqbank/library/RovexPixelDynamicThemeTypographyRegressionSourceTest.kt"),
        ("RovexPixelDynamicThemeTypographyInstrumentedTest.kt", "app/src/androidTest/java/com/localqbank/library/RovexPixelDynamicThemeTypographyInstrumentedTest.kt")
    ]
    for source_name, target_name in test_assets:
        source = assets / source_name
        target = root / target_name
        if not source.is_file(): raise SystemExit(f"FATAL missing theme regression test asset: {source_name}")
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)

    for contract_name in ("RovexPhase22HomeAndStudyToolsContractTest.kt", "RovexQBankExplorerAndInteractiveGraphContractTest.kt"):
        contract = root / "app/src/test/java/com/localqbank/library" / contract_name
        text = contract.read_text(encoding="utf-8")
        old_code, new_code = "versionCode = 832", "versionCode = 833"
        if text.count(old_code) == 1:
            text = text.replace(old_code, new_code, 1)
        elif text.count(new_code) != 1:
            raise SystemExit(
                f"FATAL unexpected versionCode contract in {contract_name}: "
                f"code832={text.count(old_code)}, code833={text.count(new_code)}"
            )
        # Some generated source contracts assert only versionCode. Update the versionName
        # literal when present, but do not require an assertion the contract never had.
        old_name, new_name = "8.3.746", "8.3.747"
        if text.count(old_name) == 1 and text.count(new_name) == 0:
            text = text.replace(old_name, new_name, 1)
        elif text.count(old_name) > 1 or text.count(new_name) > 1:
            raise SystemExit(f"FATAL ambiguous versionName contract in {contract_name}")
        contract.write_text(text, encoding="utf-8")

    g = gradle.read_text(encoding="utf-8")
    if g.count("versionCode = 832") != 1 or g.count('versionName = "8.3.746"') != 1:
        raise SystemExit("FATAL ambiguous Gradle version transition")
    g = g.replace("versionCode = 832", "versionCode = 833", 1).replace('versionName = "8.3.746"', 'versionName = "8.3.747"', 1)
    gradle.write_text(g, encoding="utf-8")
    print("PASS: v8.3.747 Pixel dynamic colours and Plus Jakarta Sans applied")

if __name__ == "__main__":
    if len(sys.argv) != 2: raise SystemExit("usage: rovex_759_pixel_dynamic_theme_typography_overlay.py PROJECT_ROOT")
    patch(Path(sys.argv[1]))
}tone"))'
    new_contract = '        assertTrue(palette.contains("\"system_\" + palette + \"_\" + value"))'
    profile_source = profile_test.read_text(encoding="utf-8")
    if old_contract in profile_source:
        profile_source = profile_source.replace(old_contract, new_contract, 1)
    elif new_contract not in profile_source:
        raise SystemExit("FATAL dynamic Material You resource-name source contract changed")
    profile_test.write_text(profile_source, encoding="utf-8")
    # Regression and runtime tests are copied from this PR's pinned source assets.
    test_assets = [
        ("RovexPixelDynamicThemeTypographyRegressionSourceTest.kt", "app/src/test/java/com/localqbank/library/RovexPixelDynamicThemeTypographyRegressionSourceTest.kt"),
        ("RovexPixelDynamicThemeTypographyInstrumentedTest.kt", "app/src/androidTest/java/com/localqbank/library/RovexPixelDynamicThemeTypographyInstrumentedTest.kt")
    ]
    for source_name, target_name in test_assets:
        source = assets / source_name
        target = root / target_name
        if not source.is_file(): raise SystemExit(f"FATAL missing theme regression test asset: {source_name}")
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)

    for contract_name in ("RovexPhase22HomeAndStudyToolsContractTest.kt", "RovexQBankExplorerAndInteractiveGraphContractTest.kt"):
        contract = root / "app/src/test/java/com/localqbank/library" / contract_name
        text = contract.read_text(encoding="utf-8")
        old_code, new_code = "versionCode = 832", "versionCode = 833"
        if text.count(old_code) == 1:
            text = text.replace(old_code, new_code, 1)
        elif text.count(new_code) != 1:
            raise SystemExit(
                f"FATAL unexpected versionCode contract in {contract_name}: "
                f"code832={text.count(old_code)}, code833={text.count(new_code)}"
            )
        # Some generated source contracts assert only versionCode. Update the versionName
        # literal when present, but do not require an assertion the contract never had.
        old_name, new_name = "8.3.746", "8.3.747"
        if text.count(old_name) == 1 and text.count(new_name) == 0:
            text = text.replace(old_name, new_name, 1)
        elif text.count(old_name) > 1 or text.count(new_name) > 1:
            raise SystemExit(f"FATAL ambiguous versionName contract in {contract_name}")
        contract.write_text(text, encoding="utf-8")

    g = gradle.read_text(encoding="utf-8")
    if g.count("versionCode = 832") != 1 or g.count('versionName = "8.3.746"') != 1:
        raise SystemExit("FATAL ambiguous Gradle version transition")
    g = g.replace("versionCode = 832", "versionCode = 833", 1).replace('versionName = "8.3.746"', 'versionName = "8.3.747"', 1)
    gradle.write_text(g, encoding="utf-8")
    print("PASS: v8.3.747 Pixel dynamic colours and Plus Jakarta Sans applied")

if __name__ == "__main__":
    if len(sys.argv) != 2: raise SystemExit("usage: rovex_759_pixel_dynamic_theme_typography_overlay.py PROJECT_ROOT")
    patch(Path(sys.argv[1]))
