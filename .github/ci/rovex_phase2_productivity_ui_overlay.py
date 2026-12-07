#!/usr/bin/env python3
"""Productivity-first Home and navigation visual refresh for v8.3.716."""
import sys
from pathlib import Path

root = Path(sys.argv[1]).resolve()
base = root / "app/src/main/java/com/localqbank/library"

def replace_once(path, old, new, label):
    text = path.read_text()
    count = text.count(old)
    if count != 1:
        raise SystemExit(f"{label}: expected exactly one anchor, found {count}")
    path.write_text(text.replace(old, new, 1))

gradle = root / "app/build.gradle.kts"
g = gradle.read_text()
if 'versionCode = 801' not in g or 'versionName = "8.3.715"' not in g:
    raise SystemExit("Refusing unexpected baseline; expected v8.3.715 / code 801")
gradle.write_text(g.replace('versionCode = 801', 'versionCode = 802', 1).replace('versionName = "8.3.715"', 'versionName = "8.3.716"', 1))

home_path = base / "RovexHomeRevolution.kt"
home = home_path.read_text()
# Defer optional social/motivation surfaces until after primary study actions.
for line, label in [
    ('        content.addView(withMotionSurface(online,a,"online-card",22f),LinearLayout.LayoutParams(-1,-2).apply{bottomMargin=d(8,a)})\n', "online placement"),
    ('        content.addView(withMotionSurface(quote,a,"daily-motivation",22f),LinearLayout.LayoutParams(-1,-2).apply{bottomMargin=d(9,a)})\n', "motivation placement")
]:
    if home.count(line) != 1: raise SystemExit(label + " anchor mismatch")
    home = home.replace(line, "", 1)

old_hero = '''        if (ThemeManager.get(a) == ThemeManager.LIGHT) {
            val hero = FrameLayout(a).apply {
                background = RovexClinicalSurfaceDrawable(d(24,a).toFloat(), ThemeManager.accent(a), ThemeManager.accentSecondary(a), AnimationPolicy.enabled(a))
                elevation = d(5,a).toFloat()
                setPadding(d(14,a),d(9,a),d(10,a),d(9,a))
                tag = "rovex_home_clinical_hero"
                contentDescription = "Clinical Day study cockpit"
            }
            val copy = LinearLayout(a).apply { orientation = LinearLayout.VERTICAL }
            copy.addView(tv(a,"TODAY • STUDY COCKPIT",10f,ThemeManager.accent(a),true))
            copy.addView(tv(a,"Build momentum, one question at a time.",16f,ThemeManager.text(a),true),LinearLayout.LayoutParams(-1,-2).apply{topMargin=d(5,a)})
            hero.addView(copy,FrameLayout.LayoutParams(-1,-1).apply{rightMargin=d(78,a);gravity=Gravity.START or Gravity.CENTER_VERTICAL})
            val ring = RovexClinicalFocusRingView(a).apply { tag="rovex_home_clinical_focus_ring" }
            hero.addView(ring,FrameLayout.LayoutParams(d(64,a),d(64,a),Gravity.END or Gravity.CENTER_VERTICAL))
            content.addView(withMotionSurface(hero,a,"clinical-hero",24f,true),LinearLayout.LayoutParams(-1,d(88,a)).apply{bottomMargin=d(9,a)})
        }
'''
new_hero = '''        run {
            val lightTheme = ThemeManager.get(a) == ThemeManager.LIGHT
            val hero = FrameLayout(a).apply {
                background = if (lightTheme) {
                    RovexClinicalSurfaceDrawable(d(24,a).toFloat(), ThemeManager.accent(a), ThemeManager.accentSecondary(a), AnimationPolicy.enabled(a))
                } else {
                    val accent = ThemeManager.accent(a)
                    val tint = GradientDrawable().apply {
                        cornerRadius = d(24,a).toFloat()
                        setColor(Color.argb(if (ThemeManager.isDark(a)) 24 else 15, Color.red(accent), Color.green(accent), Color.blue(accent)))
                    }
                    val rim = GradientDrawable().apply {
                        cornerRadius = d(24,a).toFloat()
                        setColor(Color.TRANSPARENT)
                        setStroke(d(1,a), Color.argb(if (ThemeManager.isDark(a)) 145 else 105, Color.red(accent), Color.green(accent), Color.blue(accent)))
                    }
                    android.graphics.drawable.LayerDrawable(arrayOf(RovexVisualSurfaceStyle.glass(a,24f,true), tint, rim))
                }
                elevation = d(5,a).toFloat()
                setPadding(d(14,a),d(9,a),d(10,a),d(9,a))
                tag = "rovex_home_clinical_hero"
                contentDescription = "Today's study cockpit"
            }
            val copy = LinearLayout(a).apply { orientation = LinearLayout.VERTICAL }
            copy.addView(tv(a,"TODAY • STUDY COCKPIT",10f,ThemeManager.accent(a),true))
            copy.addView(tv(a,"Build momentum, one question at a time.",16f,ThemeManager.text(a),true),LinearLayout.LayoutParams(-1,-2).apply{topMargin=d(5,a)})
            hero.addView(copy,FrameLayout.LayoutParams(-1,-1).apply{rightMargin=d(78,a);gravity=Gravity.START or Gravity.CENTER_VERTICAL})
            val ring = RovexClinicalFocusRingView(a).apply { tag="rovex_home_clinical_focus_ring" }
            hero.addView(ring,FrameLayout.LayoutParams(d(64,a),d(64,a),Gravity.END or Gravity.CENTER_VERTICAL))
            content.addView(withMotionSurface(hero,a,"clinical-hero",24f,true),LinearLayout.LayoutParams(-1,d(88,a)).apply{bottomMargin=d(9,a)})
        }
'''
if home.count(old_hero) != 1: raise SystemExit("Home hero baseline mismatch")
home = home.replace(old_hero, new_hero, 1)

old_continue = '''        content.addView(tv(a,"Continue Learning",18f,ThemeManager.text(a),true),LinearLayout.LayoutParams(-1,-2).apply{leftMargin=d(3,a);bottomMargin=d(7,a)})
        val hs=HorizontalScrollView(a).apply{isHorizontalScrollBarEnabled=false};val hr=LinearLayout(a).apply{orientation=LinearLayout.HORIZONTAL;id=R.id.rovexHomeContinueRow};hs.addView(hr)
        content.addView(hs,LinearLayout.LayoutParams(-1,d(128,a)).apply{bottomMargin=d(13,a)})
        refreshContinue(a,hr)
'''
if home.count(old_continue) != 1: raise SystemExit("Continue Learning original placement mismatch")
home = home.replace(old_continue, "", 1)
progress_anchor = '''        content.addView(withMotionSurface(progress,a,"today-progress",22f),LinearLayout.LayoutParams(-1,-2).apply{bottomMargin=d(9,a)})

        val grid=GridLayout(a).apply{columnCount=2}
'''
new_progress = '''        content.addView(withMotionSurface(progress,a,"today-progress",22f),LinearLayout.LayoutParams(-1,-2).apply{bottomMargin=d(9,a)})

        // Resume is a primary study action, so keep it immediately below today's progress.
        content.addView(tv(a,"Continue Learning",18f,ThemeManager.text(a),true),LinearLayout.LayoutParams(-1,-2).apply{leftMargin=d(3,a);bottomMargin=d(7,a)})
        val hs=HorizontalScrollView(a).apply{isHorizontalScrollBarEnabled=false}
        val hr=LinearLayout(a).apply{orientation=LinearLayout.HORIZONTAL;id=R.id.rovexHomeContinueRow}
        hs.addView(hr)
        content.addView(hs,LinearLayout.LayoutParams(-1,d(116,a)).apply{bottomMargin=d(10,a)})
        refreshContinue(a,hr)

        val grid=GridLayout(a).apply{columnCount=2}
'''
if home.count(progress_anchor) != 1: raise SystemExit("Home progress/grid anchor mismatch")
home = home.replace(progress_anchor, new_progress, 1)
if "lp.height=d(128,a);" not in home: raise SystemExit("Feature tile height anchor mismatch")
home = home.replace("lp.height=d(128,a);", "lp.height=d(116,a);", 1)

old_icons = '''        if (ThemeManager.get(a) == ThemeManager.LIGHT) {
            val iconKind = when (title) { "QBank" -> 0; "Flashcards" -> 1; "Performance Lab" -> 2; "Study Health" -> 3; else -> 4 }
            val iconFrame = FrameLayout(a).apply {
                background = GradientDrawable().apply {
                    shape = GradientDrawable.OVAL
                    setColor(Color.argb(28, 38, 91, 230))
                    setStroke(d(1,a), Color.argb(70, 38, 91, 230))
                }
                elevation = d(2,a).toFloat()
            }
            iconFrame.addView(RovexClinicalFeatureIconView(a, iconKind), FrameLayout.LayoutParams(-1,-1).apply { setMargins(d(8,a),d(8,a),d(8,a),d(8,a)) })
            col.addView(iconFrame,LinearLayout.LayoutParams(d(40,a),d(40,a)).apply{bottomMargin=d(6,a)})
        } else if(title=="Frankenstein") {
            col.addView(RovexHeaderCosmicView(a),LinearLayout.LayoutParams(d(54,a),d(54,a)).apply{bottomMargin=d(6,a)})
        } else {
            col.addView(tv(a,icon,29f,iconColor,true).apply{gravity=Gravity.CENTER;background=GradientDrawable().apply{shape=GradientDrawable.OVAL;setColor(Color.argb(if(ThemeManager.isDark(a))55 else 95,Color.red(iconColor),Color.green(iconColor),Color.blue(iconColor)));setStroke(d(1,a),Color.argb(90,Color.red(iconColor),Color.green(iconColor),Color.blue(iconColor)))}},LinearLayout.LayoutParams(d(50,a),d(50,a)).apply{bottomMargin=d(8,a)})
        }
'''
new_icons = '''        if(title=="Frankenstein") {
            col.addView(RovexHeaderCosmicView(a),LinearLayout.LayoutParams(d(48,a),d(48,a)).apply{bottomMargin=d(6,a)})
        } else {
            val iconKind = when (title) { "QBank" -> 0; "Flashcards" -> 1; "Performance Lab" -> 2; "Study Health" -> 3; else -> 4 }
            val iconFrame = FrameLayout(a).apply {
                background = GradientDrawable().apply {
                    shape = GradientDrawable.OVAL
                    setColor(RovexVisualColors.primaryContainer(a))
                    setStroke(d(1,a), RovexVisualColors.border(a, true))
                }
                elevation = d(2,a).toFloat()
            }
            iconFrame.addView(RovexClinicalFeatureIconView(a, iconKind), FrameLayout.LayoutParams(-1,-1).apply { setMargins(d(8,a),d(8,a),d(8,a),d(8,a)) })
            col.addView(iconFrame,LinearLayout.LayoutParams(d(42,a),d(42,a)).apply{bottomMargin=d(6,a)})
        }
'''
if home.count(old_icons) != 1: raise SystemExit("Feature icon branch mismatch")
home = home.replace(old_icons, new_icons, 1)
for old, new, label in [
    ("LinearLayout.LayoutParams(-1,d(46,a))", "LinearLayout.LayoutParams(-1,d(48,a))", "search target"),
    ("LinearLayout.LayoutParams(0,d(44,a),1f).apply{rightMargin=d(4,a)}", "LinearLayout.LayoutParams(0,d(48,a),1f).apply{rightMargin=d(4,a)}", "QBank browse target"),
    ("LinearLayout.LayoutParams(0,d(44,a),1f).apply{leftMargin=d(4,a)}", "LinearLayout.LayoutParams(0,d(48,a),1f).apply{leftMargin=d(4,a)}", "QBank import target"),
    ("LinearLayout.LayoutParams(-1,d(44,a)).apply{topMargin=d(8,a)}", "LinearLayout.LayoutParams(-1,d(48,a)).apply{topMargin=d(8,a)}", "QBank action row"),
    ("LinearLayout.LayoutParams(-1,d(40,a)).apply{topMargin=d(8,a)}", "LinearLayout.LayoutParams(-1,d(48,a)).apply{topMargin=d(8,a)}", "bookmark target"),
    ("LinearLayout.LayoutParams(-1,d(38,a)).apply{topMargin=d(8,a)}", "LinearLayout.LayoutParams(-1,d(48,a)).apply{topMargin=d(8,a)}", "weekly goal target"),
    ("LinearLayout.LayoutParams(-1,d(34,a)).apply{topMargin=d(5,a)}", "LinearLayout.LayoutParams(-1,d(48,a)).apply{topMargin=d(5,a)}", "continue target"),
    ("LinearLayout.LayoutParams(d(42,a),d(42,a)))", "LinearLayout.LayoutParams(d(48,a),d(48,a)))", "settings target")
]:
    if home.count(old) != 1: raise SystemExit(label + " anchor mismatch")
    home = home.replace(old, new, 1)

secondary_anchor = '''        // No legacy footer here. RovexBottomNavigation installs the single persistent
'''
secondary = '''        // Secondary surfaces are deliberately below core study actions to reduce first-screen clutter.
        content.addView(withMotionSurface(online,a,"online-card",22f),LinearLayout.LayoutParams(-1,-2).apply{bottomMargin=d(8,a)})
        content.addView(withMotionSurface(quote,a,"daily-motivation",22f),LinearLayout.LayoutParams(-1,-2).apply{bottomMargin=d(9,a)})

        // No legacy footer here. RovexBottomNavigation installs the single persistent
'''
if home.count(secondary_anchor) != 1: raise SystemExit("Secondary card insertion anchor mismatch")
home = home.replace(secondary_anchor, secondary, 1)

# The compact Home geometry instrumentation measured this card at 237.7dp.
# Keep the existing content and card, but reclaim 16dp from the chart viewport
# so the full card stays within the 225dp compact-card contract without clipping
# text, controls, or changing the test's acceptance threshold.
progress_graph_old = 'progress.addView(progressGraph,LinearLayout.LayoutParams(-1,d(96,a)).apply{topMargin=d(6,a)})'
progress_graph_new = 'progress.addView(progressGraph,LinearLayout.LayoutParams(-1,d(80,a)).apply{topMargin=d(6,a)})'
if home.count(progress_graph_old) != 1:
    raise SystemExit("Today progress graph geometry anchor mismatch")
home = home.replace(progress_graph_old, progress_graph_new, 1)
home_path.write_text(home)

# Guard the single-owner Home shell against duplicate cards or duplicate footer
# when MainActivity installs navigation in onCreate and idempotently reconfigures
# it again on resume.
duplicate_ui_test = root / "app/src/androidTest/java/com/localqbank/library/RovexHomeNoDuplicateSurfaceRegressionTest.kt"
duplicate_ui_test.parent.mkdir(parents=True, exist_ok=True)
duplicate_ui_test.write_text("""package com.localqbank.library

import android.content.Intent
import android.view.View
import android.view.ViewGroup
import androidx.test.core.app.ActivityScenario
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class RovexHomeNoDuplicateSurfaceRegressionTest {
    @Test
    fun homeHasExactlyOnePrimaryShellProgressCardAndBottomNavigation() {
        val instrumentation = InstrumentationRegistry.getInstrumentation()
        val context = instrumentation.targetContext
        ActivityScenario.launch<MainActivity>(Intent(context, MainActivity::class.java)).use { scenario ->
            instrumentation.waitForIdleSync()
            scenario.onActivity { activity ->
                val content = activity.findViewById<ViewGroup>(android.R.id.content)
                    ?: error("Activity content root missing")
                fun countTag(view: View, expected: String): Int {
                    val own = if (view.tag == expected) 1 else 0
                    if (view !is ViewGroup) return own
                    var total = own
                    for (i in 0 until view.childCount) total += countTag(view.getChildAt(i), expected)
                    return total
                }
                check(countTag(content, "ROVEX_HOME_SHELL") == 1) { "Home shell was duplicated" }
                check(countTag(content, "rovex_home_today_progress") == 1) { "Today's Progress card was duplicated" }
                check(countTag(content, "rovex_home_clinical_hero") == 1) { "Study Cockpit hero was duplicated" }
                check(countTag(content, "rovex_bottom_navigation") == 1) { "Persistent bottom navigation was duplicated" }
                check(countTag(content, "rovex_home_online") == 1) { "Online card was duplicated" }
                check(countTag(content, "rovex_home_daily_motivation") == 1) { "Daily motivation card was duplicated" }
            }
        }
    }
}
""")


visual_path = base / "RovexClinicalDayHomeVisuals.kt"
visual = visual_path.read_text()
replace_once(visual_path, '''        ringShader = LinearGradient(
            cx - r, cy - r, cx + r, cy + r,
            Color.rgb(38, 91, 230),
            Color.rgb(0, 171, 190),
            Shader.TileMode.CLAMP
        )
''', '''        ringShader = LinearGradient(
            cx - r, cy - r, cx + r, cy + r,
            ThemeManager.accent(context),
            ThemeManager.accentSecondary(context),
            Shader.TileMode.CLAMP
        )
''', "ring gradient")
replace_once(visual_path, "        track.color = Color.argb(32, 31, 77, 120)\n", '''        val trackColor = ThemeManager.muted(context)
        track.color = Color.argb(if (ThemeManager.isDark(context)) 82 else 48, Color.red(trackColor), Color.green(trackColor), Color.blue(trackColor))
''', "ring track")
replace_once(visual_path, "        label.color = Color.rgb(24, 48, 82)\n", "        label.color = ThemeManager.text(context)\n", "ring value text")
replace_once(visual_path, "        label.color = Color.rgb(84, 103, 130)\n", "        label.color = ThemeManager.muted(context)\n", "ring caption text")
replace_once(visual_path, '''/** Small line-art icons for the Clinical Day Home; replaces emoji glyph dependence on the reference screen. */
class RovexClinicalFeatureIconView(context: android.content.Context, private val kind: Int) : View(context) {
    private val paint = Paint(Paint.ANTI_ALIAS_FLAG).apply { style = Paint.Style.STROKE; strokeCap = Paint.Cap.ROUND; strokeJoin = Paint.Join.ROUND }
    private val path = Path()
    override fun onDraw(canvas: Canvas) {
''', '''/** Small theme-adaptive line-art icons shared by the Home study-module cards. */
class RovexClinicalFeatureIconView(context: android.content.Context, private val kind: Int) : View(context) {
    private val paint = Paint(Paint.ANTI_ALIAS_FLAG).apply { style = Paint.Style.STROKE; strokeCap = Paint.Cap.ROUND; strokeJoin = Paint.Join.ROUND }
    private val path = Path()
    private var iconShader: LinearGradient? = null
    override fun onSizeChanged(w: Int, h: Int, oldw: Int, oldh: Int) {
        super.onSizeChanged(w, h, oldw, oldh)
        iconShader = LinearGradient(0f, 0f, w.toFloat().coerceAtLeast(1f), h.toFloat().coerceAtLeast(1f), ThemeManager.accent(context), ThemeManager.accentSecondary(context), Shader.TileMode.CLAMP)
    }
    override fun onDraw(canvas: Canvas) {
''', "feature icon theme shader")
replace_once(visual_path, "        paint.color = Color.rgb(38, 91, 230)\n", "        paint.shader = iconShader\n", "feature icon color")
# Reload the cumulatively patched file before adding the final draw cleanup.
visual = visual_path.read_text()
# Clear shader before leaving the icon draw routine.
needle = '''        }
    }
}
'''
idx = visual.rfind(needle)
if idx < 0: raise SystemExit("Feature icon end anchor missing")
visual = visual[:idx] + '''        }
        paint.shader = null
    }
}
''' + visual[idx+len(needle):]
visual_path.write_text(visual)

nav_path = base / "RovexBottomNavigation.kt"
nav = nav_path.read_text()
nav = nav.replace("import android.animation.ArgbEvaluator\nimport android.animation.ValueAnimator\n", "", 1)
nav_path.write_text(nav)
replace_once(nav_path, "    private const val NAV_HEIGHT_DP = 44\n", "    private const val NAV_HEIGHT_DP = 48\n", "navigation height")
replace_once(nav_path, "            textSize = 8.5f\n", "            textSize = 9f\n", "navigation label size")
old_nav = '''            val accent = ThemeManager.accent(activity)
            val secondary = ThemeManager.accentSecondary(activity)
            val tint = if (selected) accent else ThemeManager.muted(activity)
            val oldAnimator = item.getTag(R.id.rovexNavAnimator) as? ValueAnimator
            oldAnimator?.cancel()
            item.setTag(R.id.rovexNavAnimator, null)
            icon?.scaleX = 1f; icon?.scaleY = 1f
            icon?.setColorFilter(tint)
            label?.setTextColor(tint)
            item.alpha = if (selected) 1f else .88f
            if (selected && activity is MainActivity && ThemeManager.get(activity) == ThemeManager.LIGHT) {
                val animator=ValueAnimator.ofFloat(0f,1f).apply {
                    duration=1800L
                    repeatCount=ValueAnimator.INFINITE
                    repeatMode=ValueAnimator.REVERSE
                    addUpdateListener { va ->
                        val f=va.animatedValue as Float
                        val c=ArgbEvaluator().evaluate(f,accent,secondary) as Int
                        icon?.setColorFilter(c)
                        label?.setTextColor(c)
                        val scale=1f + 0.035f*f
                        icon?.scaleX=scale; icon?.scaleY=scale
                        item.alpha=0.94f + 0.06f*f
                    }
                }
                item.setTag(R.id.rovexNavAnimator, animator)
                animator.start()
            }
'''
new_nav = '''            val tint = if (selected) RovexVisualColors.navOnSelected(activity) else ThemeManager.muted(activity)
            icon?.scaleX = if (selected) 1.04f else 1f
            icon?.scaleY = if (selected) 1.04f else 1f
            icon?.setColorFilter(tint)
            label?.setTextColor(tint)
            item.alpha = if (selected) 1f else .82f
            item.contentDescription = if (selected) "${activity.getString(Destination.entries[i].titleRes)}, selected" else activity.getString(Destination.entries[i].titleRes)
            item.background = if (selected) android.graphics.drawable.GradientDrawable().apply {
                cornerRadius = dp(activity, 15).toFloat()
                setColor(RovexVisualColors.navSelected(activity))
            } else android.graphics.drawable.ColorDrawable(android.graphics.Color.TRANSPARENT)
'''
replace_once(nav_path, old_nav, new_nav, "navigation selected-state")
nav = nav_path.read_text()
nav = nav.replace(''' * latter carries a Material-3 minimum-height/indicator policy that made the old footer visually
 * oversized on this compact phone UI. The shell has an exact bounded footprint and no per-item
 * outline/indicator.
''',''' * latter carries a Material-3 minimum-height policy that made the old footer oversized on this
 * compact phone UI. This shell keeps a bounded floating capsule with a semantic selected-state
 * container and theme-aware foreground contrast.
''',1)
nav_path.write_text(nav)

resilience_path = base / "ResilienceManager.kt"
replace_once(resilience_path, """class LocalQBankApplication : android.app.Application() {
""", """private fun hasScreenOwnedTheme(activity: Activity): Boolean =
    activity is MainActivity || activity is MainQBankLibraryActivity ||
        activity is RenActivity || activity is FlashcardActivity

class LocalQBankApplication : android.app.Application() {
""", "screen-owned theme policy")
replace_once(resilience_path, """                RovexAdaptiveUi.apply(activity)
                RovexThemeEngine.apply(activity)
""", """                if (!hasScreenOwnedTheme(activity)) {
                    RovexAdaptiveUi.apply(activity)
                    RovexThemeEngine.apply(activity)
                }
""", "screen-owned theme resume guard")
replace_once(resilience_path, """                a.window.decorView.post { if (a is MainActivity) RovexClinicalDayProductionLayer.apply(a) }
                a.window.decorView.post { RovexAdaptiveUi.apply(a); RovexThemeEngine.apply(a) }
""", """                if (!hasScreenOwnedTheme(a)) {
                    a.window.decorView.post { RovexAdaptiveUi.apply(a); RovexThemeEngine.apply(a) }
                }
""", "remove competing production styling callbacks")

qbank_path = base / "MainQBankLibraryActivity.kt"
replace_once(qbank_path, """        window.decorView.post { RovexQBankProductionLayer.apply(this@MainQBankLibraryActivity) }
""", "", "remove QBank post-build styling")
replace_once(qbank_path, """        val name = EditText(this).apply { setText(source.fileName); setSingleLine(true); hint = "QBank display name" }
        val series = EditText(this).apply { setText(source.seriesNumber); setSingleLine(true); hint = "Series number (optional)" }
""", """        val name = EditText(this).apply {
            setText(source.fileName); setSingleLine(true); hint = "QBank display name"
            setTextColor(ThemeManager.text(this@MainQBankLibraryActivity))
            setHintTextColor(ThemeManager.muted(this@MainQBankLibraryActivity))
            background = bg(ThemeManager.elevated(this@MainQBankLibraryActivity), 12f)
            setPadding(d(12), 0, d(12), 0)
        }
        val series = EditText(this).apply {
            setText(source.seriesNumber); setSingleLine(true); hint = "Series number (optional)"
            setTextColor(ThemeManager.text(this@MainQBankLibraryActivity))
            setHintTextColor(ThemeManager.muted(this@MainQBankLibraryActivity))
            background = bg(ThemeManager.elevated(this@MainQBankLibraryActivity), 12f)
            setPadding(d(12), 0, d(12), 0)
        }
""", "QBank edit controls own their theme")

ren_path = base / "RenActivity.kt"
replace_once(ren_path, """        window.decorView.post { RovexBenProductionLayer.apply(this@RenActivity) }
""", "", "remove Ben post-build styling")

for legacy_name in ("RovexClinicalDayProductionLayer.kt", "RovexQBankProductionLayer.kt", "RovexBenProductionLayer.kt"):
    legacy_file = base / legacy_name
    if legacy_file.exists():
        legacy_file.unlink()

# Remove the unused legacy XML Home instead of keeping a second, hidden dashboard
# implementation in the resource tree. Preserve its one runtime root ID explicitly.
ids_path = root / "app/src/main/res/values/ids.xml"
replace_once(ids_path, """<resources>
""", """<resources>
    <item name="dashboardRoot" type="id" />
""", "stable dashboard root ID")
legacy_home_layout = root / "app/src/main/res/layout/activity_main.xml"
if legacy_home_layout.exists():
    legacy_home_layout.unlink()
main_activity_path = base / "MainActivity.kt"
replace_once(main_activity_path, """        // The legacy XML dashboard remains in the project as a compatibility/reference surface,
        // but the production Home must not inflate and hide a second complete UI tree. Android
        // recommends a single authoritative UI state/navigation path; keeping the old tree
        // instantiated created duplicate Views, IDs, listeners and measurement work.
""", """        // The legacy XML dashboard has been removed. This is the single Home root and
        // the only dashboard view hierarchy; its stable ID lives in values/ids.xml.
""", "single Home implementation")

test_path = root / "app/src/test/java/com/localqbank/library/RovexHomeProductivityUiContractTest.kt"
test_path.parent.mkdir(parents=True, exist_ok=True)
test_path.write_text("""package com.localqbank.library

import org.junit.Assert.assertTrue
import org.junit.Assert.assertFalse
import org.junit.Test
import java.io.File

class RovexHomeProductivityUiContractTest {
    private fun source(name: String): String = File("src/main/java/com/localqbank/library/$name").readText()

    @Test fun studyCockpitIsAvailableAcrossAllThemes() {
        val home = source("RovexHomeRevolution.kt")
        assertTrue(home.contains("val lightTheme = ThemeManager.get(a) == ThemeManager.LIGHT"))
        assertTrue(home.contains("RovexVisualSurfaceStyle.glass(a,24f,true)"))
        assertTrue(home.contains("Today's study cockpit"))
        assertFalse(home.contains("if (ThemeManager.get(a) == ThemeManager.LIGHT) {\\n            val hero"))
    }

    @Test fun resumeLearningPrecedesModuleGridAndSecondaryCardsFollowIt() {
        val home = source("RovexHomeRevolution.kt")
        val resume = home.indexOf("content.addView(tv(a,\\\"Continue Learning\\\"")
        val grid = home.indexOf("val grid=GridLayout(a)")
        val online = home.indexOf("content.addView(withMotionSurface(online")
        val quote = home.indexOf("content.addView(withMotionSurface(quote")
        assertTrue(resume >= 0 && grid > resume)
        assertTrue(online > grid && quote > online)
    }

    @Test fun homeProgressRingAndFeatureIconsUseThemeTokens() {
        val visuals = source("RovexClinicalDayHomeVisuals.kt")
        assertTrue(visuals.contains("ThemeManager.accent(context)"))
        assertTrue(visuals.contains("ThemeManager.accentSecondary(context)"))
        assertTrue(visuals.contains("label.color = ThemeManager.text(context)"))
        assertTrue(visuals.contains("label.color = ThemeManager.muted(context)"))
        assertTrue(visuals.contains("paint.shader = iconShader"))
    }

    @Test fun bottomNavigationUsesAccessibleSelectedContainerWithoutInfinitePulse() {
        val nav = source("RovexBottomNavigation.kt")
        assertTrue(nav.contains("private const val NAV_HEIGHT_DP = 48"))
        assertTrue(nav.contains("RovexVisualColors.navSelected(activity)"))
        assertTrue(nav.contains("RovexVisualColors.navOnSelected(activity)"))
        assertTrue(nav.contains(", selected\\\""))
        assertFalse(nav.contains("ValueAnimator.INFINITE"))
    }
}
""")

single_owner_test = root / "app/src/test/java/com/localqbank/library/RovexHomeSingleThemeOwnerContractTest.kt"
single_owner_test.parent.mkdir(parents=True, exist_ok=True)
single_owner_test.write_text("""package com.localqbank.library

import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.File

class RovexHomeSingleThemeOwnerContractTest {
    private fun source(name: String): String =
        File("src/main/java/com/localqbank/library/$name").readText()

    @Test
    fun modernScreensOwnTheirThemeWithoutGlobalPostBuildMutation() {
        val lifecycle = source("ResilienceManager.kt")
        assertTrue(lifecycle.contains("activity is MainActivity"))
        assertTrue(lifecycle.contains("activity is MainQBankLibraryActivity"))
        assertTrue(lifecycle.contains("activity is RenActivity"))
        assertTrue(lifecycle.contains("activity is FlashcardActivity"))
        assertTrue(lifecycle.contains("if (!hasScreenOwnedTheme(activity))"))
        assertTrue(lifecycle.contains("if (!hasScreenOwnedTheme(a))"))
    }

    @Test
    fun legacyXmlDashboardIsRemovedButStableRootIdRemains() {
        assertFalse(File("src/main/res/layout/activity_main.xml").exists())
        val ids = File("src/main/res/values/ids.xml").readText()
        assertTrue(ids.contains("dashboardRoot"))
    }

    @Test
    fun retiredPostBuildProductionLayersAreNotCalledOrPackaged() {
        val lifecycle = source("ResilienceManager.kt")
        val qbank = source("MainQBankLibraryActivity.kt")
        val ben = source("RenActivity.kt")
        assertFalse(lifecycle.contains("RovexClinicalDayProductionLayer.apply"))
        assertFalse(qbank.contains("RovexQBankProductionLayer.apply"))
        assertFalse(ben.contains("RovexBenProductionLayer.apply"))
        listOf("RovexClinicalDayProductionLayer.kt", "RovexQBankProductionLayer.kt", "RovexBenProductionLayer.kt")
            .forEach { assertFalse(File("src/main/java/com/localqbank/library/$it").exists()) }
    }
}
""")

(root / "ROVEX_PRODUCTIVITY_VISUAL_REFRESH_v8.3.716.md").write_text("""# Rovex v8.3.716 — Productivity-first visual refresh

## Baseline and scope
- Baseline: v8.3.715 / versionCode 801 (PR #50 import-throughput and Flashcard fixed-header work).
- Candidate: v8.3.716 / versionCode 802.
- View-based UI architecture and existing theme engine are retained. No database, SRS, QBank, import coordinator, or study business-logic ownership changes.

## Home hierarchy
- The Study Cockpit hero now appears in every supported theme. Clinical Day keeps its bespoke daylight surface; other themes use the existing semantic glass surface with a subtle theme-accent tint and rim.
- Continue Learning / saved QBank resume is promoted directly after Today's Progress and before the feature grid.
- Online/community and daily motivation cards move below the primary study workflow to reduce first-screen competition without removing functionality.
- Feature tiles are modestly denser (116dp) and use theme-adaptive line-art icons rather than emoji-only glyphs. Ben retains its dedicated avatar.
- Common Home actions are raised to 48dp where the layout allows; the Continue button, search, QBank actions, bookmark action, goal action and settings affordance are included.
- Today's Progress retains its existing content and controls but uses an 80dp graph viewport; this brings the measured card under the existing 225dp compact-card regression limit without weakening the test threshold.

## Theme and navigation
- Removed the legacy Home, QBank and Ben post-build production styling passes. Their source files are deleted; the screen builders are the single owners of their own theme tokens and controls.
- The generic adaptive/theme compatibility passes now run only for legacy screens without a native theme owner. Home, QBank Library, Ben and Flashcards are excluded, preventing recursive TextView colour/line-limit rewrites and duplicate control styling.
- QBank name/series EditTexts now receive their text, hint, surface and padding styles at construction time rather than relying on a global styling pass.
- Study progress ring labels, track and gradient use semantic theme tokens; no fixed dark text remains in the cross-theme hero ring.
- Primary navigation retains its single floating capsule owner. Selected destination receives the palette's semantic selected-container background and matching on-selected foreground. Removed the continuous Home-only tint/scale pulse; selected state is now stable and easier to parse.
- Navigation capsule is 48dp high; labels are 9sp. Destination count, order, routes and state restoration are unchanged.

## Evidence basis
- Medical education learning strategies: spacing, interleaving, retrieval practice, elaboration, dual coding and concrete examples. Madan (2023), https://doi.org/10.1007/s40670-023-01798-9
- Android primary navigation guidance: 3–5 destinations at one hierarchy level; use a navigation rail at larger window sizes. https://developer.android.com/design/ui/mobile/guides/layout-and-content/layout-and-nav-patterns
- Android adaptive layout guidance: adapt by window size class; group related content; avoid over-expanding text and content on large screens. https://developer.android.com/codelabs/adaptive-material-guidance

## Verification status
- Local source transformation and static contract checks: run during source preparation.
- Android Gradle/JVM/instrumented/release/emulator CI: pending.
- Screenshot review across Light, Pastel, Mint, Sunset, Lavender, AMOLED, Pandora and Space: pending.
- OnePlus physical-device visual/jank/power measurements: pending.
- No runtime performance or learning-outcome gain is claimed from visual changes alone.
""")

# Fail closed on accidental partial application or an unexpected source shape.
assert "val lightTheme = ThemeManager.get(a) == ThemeManager.LIGHT" in home_path.read_text()
assert "Continue Learning" in home_path.read_text()
assert home_path.read_text().index("Continue Learning") < home_path.read_text().index("val grid=GridLayout(a)") < home_path.read_text().index('content.addView(withMotionSurface(online')
assert "ThemeManager.text(context)" in visual_path.read_text()
assert "ThemeManager.muted(context)" in visual_path.read_text()
assert "RovexVisualColors.navSelected(activity)" in nav_path.read_text()
assert "progress.addView(progressGraph,LinearLayout.LayoutParams(-1,d(80,a))" in home_path.read_text()
assert (root / "app/src/androidTest/java/com/localqbank/library/RovexHomeNoDuplicateSurfaceRegressionTest.kt").is_file()
assert "rovex_bottom_navigation" in (root / "app/src/androidTest/java/com/localqbank/library/RovexHomeNoDuplicateSurfaceRegressionTest.kt").read_text()
assert "ValueAnimator" not in nav_path.read_text()
resilience = resilience_path.read_text()
assert "RovexClinicalDayProductionLayer.apply" not in resilience
assert "if (!hasScreenOwnedTheme(activity))" in resilience
assert "if (!hasScreenOwnedTheme(a))" in resilience
assert not (base / "RovexClinicalDayProductionLayer.kt").exists()
assert not (base / "RovexQBankProductionLayer.kt").exists()
assert not (base / "RovexBenProductionLayer.kt").exists()
assert not (root / "app/src/main/res/layout/activity_main.xml").exists()
assert 'name="dashboardRoot"' in ids_path.read_text()
assert "RovexQBankProductionLayer.apply" not in qbank_path.read_text()
assert "RovexBenProductionLayer.apply" not in ren_path.read_text()
print("PASS: v8.3.716 productivity visual overlay source contracts.")
