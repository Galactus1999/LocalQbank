#!/usr/bin/env python3
"""Add differentiated chromatic dashboard surfaces without adding a rendering dependency (8.3.737 -> 8.3.738)."""
from pathlib import Path
import sys

BASE = Path("app/src/main/java/com/localqbank/library")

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
    if 'versionCode = 824' in g and 'versionName = "8.3.738"' in g:
        style = (root / BASE / "RovexVisualSurfaceStyle.kt").read_text(encoding="utf-8")
        home = (root / BASE / "RovexHomeRevolution.kt").read_text(encoding="utf-8")
        if all(x in style for x in ("fun dashboardAccent(", "fun homeFeature(", "dashboardPanel(context")) and "homeFeature(a,18f,when(title)" in home:
            print("PASS: v8.3.738 chromatic dashboard layer already applied")
            return
        raise SystemExit("FATAL partial v8.3.738 dashboard palette; refusing to skip missing transformations")
    if 'versionCode = 823' not in g or 'versionName = "8.3.737"' not in g:
        raise SystemExit("FATAL unexpected source baseline; expected v8.3.737 / code 823")

    style_path = root / BASE / "RovexVisualSurfaceStyle.kt"
    style = style_path.read_text(encoding="utf-8")
    old_panel = '''    fun homePanel(context: Context, radiusDp: Float): Drawable {
        if (ThemeManager.get(context) != ThemeManager.PIXEL) return glass(context, radiusDp, true)
        val roles = ThemeManager.colorRoles(context)
        return GradientDrawable(GradientDrawable.Orientation.TL_BR,
            intArrayOf(roles.surfaceContainer, roles.surfaceElevated)).apply { cornerRadius = radiusPx(context, radiusDp) }
    }
'''
    new_panel = '''    /**
     * A restrained chromatic layer for dashboard panels. The semantic surface remains the
     * base; a low-alpha accent wash differentiates sections without sacrificing text contrast.
     * Palette is stable across themes so Pixel/Clinical/OLED all receive intentional colour.
     */
    fun dashboardAccent(context: Context, variant: Int): Int {
        val accents = intArrayOf(
            Color.rgb(72, 132, 255),   // QBank / blue
            Color.rgb(20, 178, 164),   // Flashcards / teal
            Color.rgb(255, 112, 132),  // Motivation / coral
            Color.rgb(160, 122, 245),  // Quick tools / violet
            Color.rgb(111, 190, 112),  // Study health / green
            Color.rgb(255, 180, 66)    // Goals / amber
        )
        return accents[((variant % accents.size) + accents.size) % accents.size]
    }

    private fun dashboardPanel(context: Context, radiusDp: Float, variant: Int, feature: Boolean): Drawable {
        val density = context.resources.displayMetrics.density
        val radius = radiusPx(context, radiusDp)
        val roles = ThemeManager.colorRoles(context)
        val accent = dashboardAccent(context, variant)
        val dark = ThemeManager.isDark(context)
        val base = GradientDrawable(GradientDrawable.Orientation.TL_BR,
            intArrayOf(roles.surfaceContainer, roles.surfaceElevated)).apply { cornerRadius = radius }
        val alpha = when {
            feature && dark -> 76
            feature -> 54
            dark -> 54
            else -> 36
        }
        val wash = GradientDrawable(GradientDrawable.Orientation.TL_BR, intArrayOf(
            Color.argb(alpha, Color.red(accent), Color.green(accent), Color.blue(accent)),
            Color.argb(alpha / 3, Color.red(accent), Color.green(accent), Color.blue(accent)),
            Color.TRANSPARENT
        )).apply { cornerRadius = radius }
        val rim = GradientDrawable().apply {
            setColor(Color.TRANSPARENT)
            cornerRadius = radius
            setStroke((density * if (feature) 1.15f else 0.8f).toInt().coerceAtLeast(1),
                Color.argb(if (dark) 112 else 82, Color.red(accent), Color.green(accent), Color.blue(accent)))
        }
        return LayerDrawable(arrayOf(base, wash, rim))
    }

    fun homePanel(context: Context, radiusDp: Float, variant: Int = 0): Drawable =
        dashboardPanel(context, radiusDp, variant, false)

    fun homeFeature(context: Context, radiusDp: Float, variant: Int): Drawable {
        val accent = dashboardAccent(context, variant)
        val radius = radiusPx(context, radiusDp)
        val mask = GradientDrawable().apply { setColor(Color.WHITE); cornerRadius = radius }
        return RippleDrawable(
            ColorStateList.valueOf(Color.argb(62, Color.red(accent), Color.green(accent), Color.blue(accent))),
            dashboardPanel(context, radiusDp, variant, true),
            mask
        )
    }
'''
    once(style_path, old_panel, new_panel, "shared chromatic dashboard surface API")

    home_path = root / BASE / "RovexHomeRevolution.kt"
    once(home_path,
         "RovexVisualSurfaceStyle.homePanel(c,18f)",
         "RovexVisualSurfaceStyle.homePanel(c,18f,index)",
         "Home card variant propagation")
    once(home_path,
         """background=RovexVisualSurfaceStyle.interactiveGlass(a,18f,true);setPadding(0,0,0,0)""",
         """background=RovexVisualSurfaceStyle.homeFeature(a,18f,when(title) { "QBank" -> 0; "Flashcards" -> 1; "Performance Lab" -> 2; "Study Health" -> 3; else -> 4 });setPadding(0,0,0,0)""",
         "distinct chromatic feature tiles")
    once(home_path,
         "background=card(a,2)}\n        quote.addView",
         "background=card(a,2)}\n        quote.addView",
         "daily motivation card anchor")  # explicit presence guard; its variant is already coral
    once(home_path,
         'tag="rovex_home_today_progress";orientation=LinearLayout.VERTICAL;setPadding(d(12,a),d(10,a),d(12,a),d(10,a));background=card(a,2)',
         'tag="rovex_home_today_progress";orientation=LinearLayout.VERTICAL;setPadding(d(12,a),d(10,a),d(12,a),d(10,a));background=card(a,0)',
         "Today progress blue panel")
    once(home_path,
         'val goal=LinearLayout(a).apply{orientation=LinearLayout.HORIZONTAL;gravity=Gravity.CENTER_VERTICAL;setPadding(d(12,a),d(9,a),d(12,a),d(9,a));background=card(a,2)}',
         'val goal=LinearLayout(a).apply{orientation=LinearLayout.HORIZONTAL;gravity=Gravity.CENTER_VERTICAL;setPadding(d(12,a),d(9,a),d(12,a),d(9,a));background=card(a,5)}',
         "weekly goal amber panel")

    # Tint the feature icon well with the same distinct accent as its containing tile.
    once(home_path,
         'val iconFrame = FrameLayout(a).apply {\n            background = GradientDrawable().apply {\n                shape = GradientDrawable.OVAL\n                setColor(RovexVisualColors.primaryContainer(a))\n                if (ThemeManager.get(a) != ThemeManager.PIXEL) setStroke(d(1,a), RovexVisualColors.border(a, true))\n            }',
         'val iconFrame = FrameLayout(a).apply {\n            val iconAccent = RovexVisualSurfaceStyle.dashboardAccent(a, iconKind)\n            background = GradientDrawable().apply {\n                shape = GradientDrawable.OVAL\n                setColor(Color.argb(if (ThemeManager.isDark(a)) 76 else 42, Color.red(iconAccent), Color.green(iconAccent), Color.blue(iconAccent)))\n                setStroke(d(1,a), Color.argb(145, Color.red(iconAccent), Color.green(iconAccent), Color.blue(iconAccent)))\n            }',
         "feature icon accent well")

    tests = root / "app/src/test/java/com/localqbank/library/RovexPhase22HomeAndStudyToolsContractTest.kt"
    once(tests, 'assertTrue(gradle.contains("versionCode = 823"))',
         'assertTrue(gradle.contains("versionCode = 824"))', "version code contract")
    once(tests, 'assertTrue(gradle.contains("versionName = \\\"8.3.737\\\""))',
         'assertTrue(gradle.contains("versionName = \\\"8.3.738\\\""))', "version name contract")

    gradle.write_text(g.replace('versionCode = 823', 'versionCode = 824', 1).replace('versionName = "8.3.737"', 'versionName = "8.3.738"', 1), encoding="utf-8")
    print("PASS: dashboard panels and feature tiles now use six distinct chromatic washes; base surfaces/text roles and click behaviour remain unchanged")

if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: overlay.py PROJECT_DIR")
    patch(Path(sys.argv[1]).resolve())
