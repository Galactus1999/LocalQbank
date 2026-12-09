#!/usr/bin/env python3
"""ColorOS 17-inspired Living Glass visual upgrade for Rovex v8.3.718."""
from pathlib import Path
import shutil
import sys

root = Path(sys.argv[1]).resolve()
base = root / "app/src/main/java/com/localqbank/library"

def replace_once(path: Path, old: str, new: str, label: str) -> None:
    source = path.read_text()
    count = source.count(old)
    if count != 1:
        raise SystemExit(f"{label}: expected exactly one anchor, found {count}")
    path.write_text(source.replace(old, new, 1))

gradle = root / "app/build.gradle.kts"
g = gradle.read_text()
if 'versionCode = 804' not in g or 'versionName = "8.3.718"' not in g:
    raise SystemExit("Refusing unexpected baseline; expected v8.3.718 / code 804")
gradle.write_text(g.replace('versionCode = 804', 'versionCode = 805', 1).replace('versionName = "8.3.718"', 'versionName = "8.3.719"', 1))

# The renderer is kept as a reviewable source file in this repository and copied
# into the selected source archive. Do not fork the application's theme owner.
renderer = Path(__file__).resolve().parent / "rovex_living_glass/RovexVisualSurfaceStyle.kt"
if not renderer.is_file():
    raise SystemExit("Living Glass renderer source is missing")
shutil.copy2(renderer, base / "RovexVisualSurfaceStyle.kt")

colors = base / "RovexVisualColors.kt"
replace_once(colors,
'''    fun glassBase(context: Context, prominent: Boolean = false): Int {
        val base=if(prominent)p(context).surfaceElevated else p(context).surface
        val alpha=if(ThemeManager.isDark(context)) if(prominent)150 else 126 else if(prominent)156 else 132
        return Color.argb(alpha,Color.red(base),Color.green(base),Color.blue(base))
    }
    fun glassTint(context: Context, prominent: Boolean = false): Int {
        val a=p(context).primary
        val alpha=if(ThemeManager.isDark(context)) if(prominent)34 else 24 else if(prominent)26 else 18
        return Color.argb(alpha,Color.red(a),Color.green(a),Color.blue(a))
    }
    fun glassHighlight(context: Context): Int =
        Color.argb(if(ThemeManager.isDark(context))72 else 108,255,255,255)
    fun glassSheen(context: Context): Int =
        Color.argb(if(ThemeManager.isDark(context))24 else 42,255,255,255)
    fun glassShadow(context: Context): Int =
        Color.argb(if(ThemeManager.isDark(context))46 else 22,0,0,0)
''',
'''    /** Frosted material opacity is graded per theme; content remains legible over busy wallpapers. */
    fun glassBase(context: Context, prominent: Boolean = false): Int {
        val base = if (prominent) p(context).surfaceElevated else p(context).surface
        val dark = ThemeManager.isDark(context)
        val alpha = when (ThemeManager.get(context)) {
            ThemeManager.AMOLED -> if (prominent) 204 else 188
            ThemeManager.PANDORA, ThemeManager.SPACE -> if (dark) { if (prominent) 190 else 174 } else { if (prominent) 174 else 156 }
            else -> if (dark) { if (prominent) 194 else 178 } else { if (prominent) 182 else 164 }
        }
        return Color.argb(alpha, Color.red(base), Color.green(base), Color.blue(base))
    }
    fun glassTint(context: Context, prominent: Boolean = false): Int {
        val accent = p(context).primary
        val alpha = if (ThemeManager.isDark(context)) { if (prominent) 30 else 19 } else { if (prominent) 23 else 13 }
        return Color.argb(alpha, Color.red(accent), Color.green(accent), Color.blue(accent))
    }
    fun glassHighlight(context: Context): Int =
        Color.argb(if (ThemeManager.isDark(context)) 62 else 82, 255, 255, 255)
    fun glassSheen(context: Context): Int =
        Color.argb(if (ThemeManager.isDark(context)) 32 else 48, 255, 255, 255)
    fun glassShadow(context: Context): Int =
        Color.argb(if (ThemeManager.isDark(context)) 54 else 30, 0, 0, 0)
''', "theme glass color grading")

home = base / "RovexHomeRevolution.kt"
replace_once(home,
'''        val box=FrameLayout(a).apply{background=card(a,index);setPadding(0,0,0,0);clipChildren=true;clipToPadding=true;isClickable=true;isFocusable=true;elevation=d(4,a).toFloat();setOnClickListener{target()}}
''',
'''        val box=FrameLayout(a).apply{background=RovexVisualSurfaceStyle.interactiveGlass(a,22f,true);setPadding(0,0,0,0);clipChildren=true;clipToPadding=true;isClickable=true;isFocusable=true;elevation=d(4,a).toFloat();setOnClickListener{target()}}
''', "interactive Home feature cards")
replace_once(home,
'''        val search=tv(a,"⌕   Search questions, topics, anything…   ✦",14f,ThemeManager.text(a),false).apply{gravity=Gravity.CENTER_VERTICAL;tag="rovex_home_search";contentDescription="rovexHomeSearch";setPadding(d(12,a),0,d(12,a),0);background=card(a,0);setOnClickListener{a.startActivity(Intent(a,SearchActivity::class.java).putExtra("focusSearch",true))}}
''',
'''        val search=tv(a,"⌕   Search questions, topics, anything…   ✦",14f,ThemeManager.text(a),false).apply{gravity=Gravity.CENTER_VERTICAL;tag="rovex_home_search";contentDescription="rovexHomeSearch";setPadding(d(12,a),0,d(12,a),0);background=RovexVisualSurfaceStyle.interactiveGlass(a,22f,true);setOnClickListener{a.startActivity(Intent(a,SearchActivity::class.java).putExtra("focusSearch",true))}}
''', "Home search glass ripple")
replace_once(home,
'''        val online=LinearLayout(a).apply{tag="rovex_home_online";orientation=LinearLayout.VERTICAL;setPadding(d(12,a),d(8,a),d(12,a),d(7,a));background=card(a,0);isClickable=true;setOnClickListener{a.startActivity(Intent(a,RovexOnlineActivity::class.java))}}
''',
'''        val online=LinearLayout(a).apply{tag="rovex_home_online";orientation=LinearLayout.VERTICAL;setPadding(d(12,a),d(8,a),d(12,a),d(7,a));background=RovexVisualSurfaceStyle.interactiveGlass(a,22f,false);isClickable=true;setOnClickListener{a.startActivity(Intent(a,RovexOnlineActivity::class.java))}}
''', "Home online glass ripple")

nav = base / "RovexBottomNavigation.kt"
replace_once(nav,
'''            item.background = if (selected) android.graphics.drawable.GradientDrawable().apply {
                cornerRadius = dp(activity, 15).toFloat()
                setColor(RovexVisualColors.navSelected(activity))
            } else android.graphics.drawable.ColorDrawable(android.graphics.Color.TRANSPARENT)
''',
'''            item.background = if (selected) RovexVisualSurfaceStyle.selection(activity, 15f)
                else android.graphics.drawable.ColorDrawable(android.graphics.Color.TRANSPARENT)
''', "selected navigation glass capsule")

engine = base / "RovexThemeEngine.kt"
replace_once(engine,
'''private fun button(v:Button,a:Activity){val ac=ThemeManager.accent(a);v.background=surface(v,ThemeManager.peacockFill(a),if(ThemeManager.isDark(a))Color.rgb(8,18,32) else Color.WHITE,Color.argb(130,Color.red(ac),Color.green(ac),Color.blue(ac)),18);v.setTextColor(ThemeManager.peacockText(a));v.stateListAnimator=null;v.elevation=dp(6,v).toFloat();v.minHeight=dp(46,v);v.isAllCaps=false;v.setPadding(dp(15,v),dp(8,v),dp(15,v),dp(8,v));v.letterSpacing=.015f}
''',
'''private fun button(v:Button,a:Activity){v.background=RovexVisualSurfaceStyle.interactiveGlass(a,18f,true);v.setTextColor(ThemeManager.peacockText(a));v.stateListAnimator=null;v.elevation=dp(6,v).toFloat();v.minHeight=dp(46,v);v.isAllCaps=false;v.setPadding(dp(15,v),dp(8,v),dp(15,v),dp(8,v));v.letterSpacing=.015f}
''', "legacy screen glass action buttons")
replace_once(engine,
'''private fun imageButton(v:ImageButton,a:Activity){val ac=ThemeManager.accent(a);v.background=surface(v,ThemeManager.elevated(a),ThemeManager.peacockFill(a),Color.argb(120,Color.red(ac),Color.green(ac),Color.blue(ac)),18);v.elevation=dp(5,v).toFloat()}
''',
'''private fun imageButton(v:ImageButton,a:Activity){v.background=RovexVisualSurfaceStyle.interactiveGlass(a,18f,false);v.elevation=dp(5,v).toFloat()}
''', "legacy screen glass icon buttons")

modern = base / "RovexModernUi.kt"
replace_once(modern,
''' private fun styleButton(b:Button){val c=b.context;b.background=surface(b,ThemeManager.peacockFill(c),Color.argb(80,Color.red(ThemeManager.accent(c)),Color.green(ThemeManager.accent(c)),Color.blue(ThemeManager.accent(c))),16);b.setTextColor(ThemeManager.peacockText(c));b.stateListAnimator=null;b.minHeight=dp(42,b);b.isAllCaps=false;RovexTouchFeedback.bind(b)}
''',
''' private fun styleButton(b:Button){val c=b.context;b.background=RovexVisualSurfaceStyle.interactiveGlass(c,16f,true);b.setTextColor(ThemeManager.peacockText(c));b.stateListAnimator=null;b.minHeight=dp(42,b);b.isAllCaps=false;RovexTouchFeedback.bind(b)}
''', "theme-adaptive glass action buttons")

# Keep the existing navigation contract aligned with the centralized renderer.
# Verify both the integration call site and the retained theme-colour fallback.
nav_test = root / "app/src/test/java/com/localqbank/library/RovexHomeProductivityUiContractTest.kt"
replace_once(nav_test,
'''        assertTrue(nav.contains("RovexVisualColors.navSelected(activity)"))
''',
'''        assertTrue(nav.contains("RovexVisualSurfaceStyle.selection(activity, 15f)"))
        val glass = source("RovexVisualSurfaceStyle.kt")
        assertTrue(glass.contains("RovexVisualColors.navSelected(context)"))
''', "centralized navigation glass contract")

test = root / "app/src/test/java/com/localqbank/library/RovexLivingGlassRegressionSourceTest.kt"
test.parent.mkdir(parents=True, exist_ok=True)
test.write_text('''package com.localqbank.library

import java.io.File
import org.junit.Assert.assertTrue
import org.junit.Test

class RovexLivingGlassRegressionSourceTest {
    private fun source(name: String): String {
        val root = File(System.getProperty("user.dir"))
        val candidates = listOf(
            File(root, "src/main/java/com/localqbank/library/$name"),
            File(root, "app/src/main/java/com/localqbank/library/$name")
        )
        return candidates.firstOrNull { it.isFile }?.readText() ?: error("Missing $name")
    }

    @Test fun glassUsesStaticLayeredOpticsAndNoContinuousBlurLoop() {
        val glass = source("RovexVisualSurfaceStyle.kt")
        assertTrue(glass.contains("RovexVisualColors.glassBase(context, prominent)"))
        assertTrue(glass.contains("RovexVisualColors.glassTint(context, prominent)"))
        assertTrue(glass.contains("RovexGlassOpticsDrawable(context, accent, radius)"))
        assertTrue(glass.contains("override fun onBoundsChange"))
        assertTrue(glass.contains("override fun draw(canvas: Canvas)"))
        assertTrue(!glass.contains("postInvalidateOnAnimation"))
        assertTrue(!glass.contains("RenderEffect"))
    }

    @Test fun interactiveSurfacesKeepPlatformRippleAndTouchFeedback() {
        val glass = source("RovexVisualSurfaceStyle.kt")
        assertTrue(glass.contains("RippleDrawable("))
        assertTrue(glass.contains("RovexTouchFeedback.bind(view)"))
        val home = source("RovexHomeRevolution.kt")
        assertTrue(home.contains("interactiveGlass(a,22f,true)"))
        val engine = source("RovexThemeEngine.kt")
        assertTrue(engine.contains("RovexVisualSurfaceStyle.interactiveGlass(a,18f,true)"))
        assertTrue(engine.contains("RovexVisualSurfaceStyle.interactiveGlass(a,18f,false)"))
    }

    @Test fun selectedNavigationUsesThemeAdaptiveGlassCapsule() {
        val nav = source("RovexBottomNavigation.kt")
        assertTrue(nav.contains("RovexVisualSurfaceStyle.selection(activity, 15f)"))
        val colors = source("RovexVisualColors.kt")
        assertTrue(colors.contains("ThemeManager.AMOLED -> if (prominent) 204 else 188"))
    }
}
''')

if 'versionCode = 805' not in gradle.read_text() or 'versionName = "8.3.719"' not in gradle.read_text():
    raise SystemExit("Version bump did not apply")
for path, marker in [
    (home, "interactiveGlass(a,22f,true)"),
    (nav, "RovexVisualSurfaceStyle.selection(activity, 15f)"),
    (modern, "interactiveGlass(c,16f,true)")
]:
    if marker not in path.read_text():
        raise SystemExit(f"Missing final UI integration: {path.name}")
print("PASS: v8.3.719 ColorOS 17-inspired Living Glass overlay applied")
