#!/usr/bin/env python3
"""Repair quiz safe insets and simplify Pixel quiz header/footer geometry."""
from pathlib import Path
import sys

BASE = Path("app/src/main/java/com/localqbank/library")

def once(path, old, new, label):
    source = path.read_text(encoding="utf-8")
    count = source.count(old)
    if count == 0 and new in source:
        return
    if count != 1:
        raise SystemExit(f"FATAL {label}: expected exactly one anchor, found {count}")
    path.write_text(source.replace(old, new, 1), encoding="utf-8")

def patch(root: Path):
    activity = root / BASE / "QuizActivity.kt"
    builder = root / BASE / "QuizLayoutBuilder.kt"

    imports = activity.read_text(encoding="utf-8")
    if "import androidx.core.view.ViewCompat\n" not in imports:
        once(activity, "import androidx.core.view.WindowCompat\n",
             "import androidx.core.view.WindowCompat\nimport androidx.core.view.ViewCompat\nimport androidx.core.view.WindowInsetsCompat\n",
             "inset imports")

    old_policy = """            WindowCompat.setDecorFitsSystemWindows(window, false)
            window.statusBarColor = Color.TRANSPARENT
            window.navigationBarColor = Color.TRANSPARENT
            WindowInsetsControllerCompat(window, window.decorView).apply {
                isAppearanceLightStatusBars = !ThemeManager.isDark(this@QuizActivity)
                isAppearanceLightNavigationBars = !ThemeManager.isDark(this@QuizActivity)
                systemBarsBehavior = WindowInsetsControllerCompat.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE
                hide(androidx.core.view.WindowInsetsCompat.Type.systemBars())
            }
"""
    new_policy = """            WindowCompat.setDecorFitsSystemWindows(window, false)
            window.statusBarColor = Color.TRANSPARENT
            window.navigationBarColor = Color.TRANSPARENT
            val bars = WindowInsetsControllerCompat(window, window.decorView)
            bars.isAppearanceLightStatusBars = !ThemeManager.isDark(this@QuizActivity)
            bars.isAppearanceLightNavigationBars = !ThemeManager.isDark(this@QuizActivity)
            bars.systemBarsBehavior = WindowInsetsControllerCompat.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE
            // Keep the study screen immersive at the top, but protect camera cutouts
            // and keep the bottom dock above the system navigation/gesture region.
            bars.hide(WindowInsetsCompat.Type.statusBars())
            bars.show(WindowInsetsCompat.Type.navigationBars())
            val content = window.decorView.findViewById<ViewGroup>(android.R.id.content)
            val quizRoot = content?.getChildAt(0)
            if (quizRoot != null) {
                quizRoot.setPadding(0, 0, 0, 0)
                ViewCompat.setOnApplyWindowInsetsListener(quizRoot) { view, insets ->
                    val cutoutTop = insets.getInsets(WindowInsetsCompat.Type.displayCutout()).top
                    val navBottom = insets.getInsets(WindowInsetsCompat.Type.navigationBars()).bottom
                    view.setPadding(view.paddingLeft, cutoutTop, view.paddingRight, navBottom)
                    insets
                }
                ViewCompat.requestApplyInsets(quizRoot)
            }
"""
    once(activity, old_policy, new_policy, "quiz immersive inset policy")

    replacements = [
        ("root.addView(top, LinearLayout.LayoutParams(-1, dp(50)))",
         "root.addView(top, LinearLayout.LayoutParams(-1, dp(48)))", "header row height"),
        ("top.addView(back, LinearLayout.LayoutParams(dp(48), dp(48)).apply { setMargins(0, 0, dp(6), 0) })",
         "top.addView(back, LinearLayout.LayoutParams(dp(42), dp(42)).apply { setMargins(0, 0, dp(8), 0) })", "header back size"),
        ("top.addView(titleBox, LinearLayout.LayoutParams(0, dp(46), 1f))",
         "top.addView(titleBox, LinearLayout.LayoutParams(0, dp(44), 1f))", "header title box"),
        ("root.addView(infoRow, LinearLayout.LayoutParams(-1, dp(50)))",
         "root.addView(infoRow, LinearLayout.LayoutParams(-1, dp(42)))", "progress row height"),
        ("infoRow.addView(counter, LinearLayout.LayoutParams(0, dp(48), 1f))",
         "infoRow.addView(counter, LinearLayout.LayoutParams(0, dp(42), 1f))", "counter row height"),
        ("infoRow.addView(settingsButton, LinearLayout.LayoutParams(dp(48), dp(48)).apply { setMargins(dp(2),0,dp(2),0) })",
         "infoRow.addView(settingsButton, LinearLayout.LayoutParams(dp(40), dp(40)).apply { setMargins(dp(4),0,dp(4),0) })", "settings control size"),
        ("infoRow.addView(jumpButton, LinearLayout.LayoutParams(dp(48), dp(48)).apply { setMargins(dp(2), 0, 0, 0) })",
         "infoRow.addView(jumpButton, LinearLayout.LayoutParams(dp(38), dp(40)).apply { setMargins(dp(2), 0, 0, 0) })", "jump control size"),
        ("""            setPadding(dp(10), dp(4), dp(10), dp(4))
            background=android.graphics.drawable.ColorDrawable(Color.TRANSPARENT)
""",
         """            setPadding(dp(8), dp(4), dp(8), dp(4))
            background = if (ThemeManager.get(context) == ThemeManager.PIXEL) RovexVisualSurfaceStyle.glass(context, 24f, true) else RovexVisualSurfaceStyle.glass(context, 20f, true)
""", "footer single capsule"),
        ("""            setPadding(dp(2), 0, dp(2), 0)
            background = android.graphics.drawable.ColorDrawable(Color.TRANSPARENT)
            elevation = 0f
""",
         """            setPadding(0, 0, 0, 0)
            background = android.graphics.drawable.ColorDrawable(Color.TRANSPARENT)
            elevation = 0f
""", "footer inner row de-nesting"),
        ("actionBar.addView(previous, LinearLayout.LayoutParams(dp(48), dp(48)).apply { setMargins(0, 0, dp(4), 0) })",
         "actionBar.addView(previous, LinearLayout.LayoutParams(dp(42), dp(44)).apply { setMargins(0, 0, dp(6), 0) })", "footer back size"),
        ("actionBar.addView(bookmarkButton, LinearLayout.LayoutParams(0, dp(48), 1.05f).apply { setMargins(dp(2), 0, dp(4), 0) })",
         "actionBar.addView(bookmarkButton, LinearLayout.LayoutParams(0, dp(44), 1.0f).apply { setMargins(dp(2), 0, dp(4), 0) })", "footer bookmark size"),
        ("actionBar.addView(nextButton, LinearLayout.LayoutParams(0, dp(48), 1.35f).apply { setMargins(dp(4), 0, 0, 0) })",
         "actionBar.addView(nextButton, LinearLayout.LayoutParams(0, dp(44), 1.2f).apply { setMargins(dp(4), 0, 0, 0) })", "footer next size"),
        ("actionWrap.addView(actionBar, FrameLayout.LayoutParams(-1, dp(48)))",
         "actionWrap.addView(actionBar, FrameLayout.LayoutParams(-1, dp(44)))", "footer inner row height"),
        ("root.addView(actionWrap, LinearLayout.LayoutParams(-1, dp(56)))",
         "root.addView(actionWrap, LinearLayout.LayoutParams(-1, dp(52)).apply { setMargins(dp(12), 0, dp(12), dp(4)) })", "footer dock dimensions"),
        ("""            RovexVisualButtonStyle.apply(this, context)
            setPadding(dp(8), 0, dp(8), 0)
            setOnClickListener { onShowQuestionJump(this) }
""",
         """            setBackgroundColor(Color.TRANSPARENT)
            setPadding(dp(8), 0, dp(8), 0)
            setOnClickListener { onShowQuestionJump(this) }
""", "jump number open label"),
        ("""            RovexVisualButtonStyle.apply(this, context)
            contentDescription = "Previous question"
""",
         """            if (ThemeManager.get(context) == ThemeManager.PIXEL) setBackgroundColor(Color.TRANSPARENT)
            else RovexVisualButtonStyle.apply(this, context)
            contentDescription = "Previous question"
""", "footer back control surface"),
    ]
    for old, new, label in replacements:
        once(builder, old, new, label)

    print("PASS: quiz chrome safe insets, compact header and single-capsule footer")

if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: overlay.py PROJECT_DIR")
    patch(Path(sys.argv[1]).resolve())
