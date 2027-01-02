#!/usr/bin/env python3
"""Phase 773 fixture and idempotence test."""
from pathlib import Path
import importlib.util
import re
import tempfile

SCRIPT = Path(__file__).resolve().parents[2] / ".github/ci/rovex_773_reliability_settings_tools_overlay.py"
spec = importlib.util.spec_from_file_location("phase773", SCRIPT)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

def put(root, relative, content):
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")

def main():
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        put(root, "app/src/main/java/com/localqbank/library/ManagerContracts.kt", """        ManagerContract("RovexOnlineSyncCoordinator", listOf("committed quiz/flashcard events"), listOf("queued online study-event sync"),
            listOf("online sync subscription only"), "ignore online failure; preserve local study state", "event callback only; network work remains queued/offline-safe"),
""")
        put(root, "tools/ruthless_audit.sh", """if 'Thread.sleep(if (attempt == 0) 60L else 180L)' not in s:
    raise SystemExit('UNREVIEWED_PRODUCTION_SLEEP: question-load retry delay changed')
if 'Thread.currentThread().isInterrupted || token != loadToken' not in s or 'catch (_: InterruptedException)' not in s:
    raise SystemExit('UNSAFE_PRODUCTION_SLEEP: retry must be cancellation-aware')
if 'for (attempt in 0 until 3)' not in s:
    raise SystemExit('UNBOUNDED_PRODUCTION_SLEEP: retry count must stay bounded')""")
        tools = """import android.os.Bundle
import android.view.Gravity
    private var pendingScrollY=0
    private fun build():ScrollView{
        val scroll=
        root.addView(TextView(this).apply{
            text="Choose a workflow. Your study history and saved sets stay connected."
            textSize=12f
            setTextColor(ThemeManager.muted(this@StudyToolsActivity))
            setPadding(dp(4),dp(2),dp(4),dp(10))
        })
val grid = GridLayout(this).apply { columnCount = 2 }
                orientation = LinearLayout.HORIZONTAL
                gravity = Gravity.CENTER_VERTICAL
                setPadding(dp(8),dp(8),dp(6),dp(8))
                minimumHeight = dp(88)
card.addView(iconFrame,LinearLayout.LayoutParams(dp(36),dp(36)).apply{rightMargin=dp(7)})
            textColumn.addView(TextView(this).apply {
                text = tool.subtitle
                textSize = 12f
                maxLines = 2
                ellipsize = android.text.TextUtils.TruncateAt.END
                setTextColor(ThemeManager.muted(this@StudyToolsActivity))
            })
textSize = 13f
                maxLines = 2
                typeface = Typeface.DEFAULT_BOLD
                setTextColor(ThemeManager.text(this@StudyToolsActivity))
card.addView(textColumn,LinearLayout.LayoutParams(0,-2,1f))
            card.addView(TextView(this).apply {
                text = "›"
                textSize = 19f
                gravity = Gravity.CENTER
                setTextColor(ThemeManager.accent(this@StudyToolsActivity))
            },LinearLayout.LayoutParams(dp(16),dp(48)))
lp.height = dp(94)
        section.addView(grid,LinearLayout.LayoutParams(-1,-2))"""
        put(root, "app/src/main/java/com/localqbank/library/StudyToolsActivity.kt", tools)
        put(root, "app/src/main/java/com/localqbank/library/SettingsScreen.kt", """setPadding(dp(14),dp(14),dp(12),dp(14))
addView(iconTile,LinearLayout.LayoutParams(dp(48),dp(48)).apply{setMargins(0,0,dp(12),0)})
copy.addView(TextView(activity).apply{text=title;textSize=15.5f;typeface=Typeface.DEFAULT_BOLD;setTextColor(ThemeManager.text(activity))})
addView(chevron,LinearLayout.LayoutParams(dp(26),dp(26)).apply{setMargins(dp(8),0,0,0)})""")
        module.patch(root)
        first = {str(p.relative_to(root)): p.read_bytes() for p in root.rglob("*") if p.is_file()}
        module.patch(root)
        second = {str(p.relative_to(root)): p.read_bytes() for p in root.rglob("*") if p.is_file()}
        assert first == second, "Phase 773 must be idempotent"
        assert "QBankSearchIndexCoordinator" in (root/"app/src/main/java/com/localqbank/library/ManagerContracts.kt").read_text()
        audit = (root/"tools/ruthless_audit.sh").read_text()
        overlay = SCRIPT.read_text(encoding="utf-8")
        assert "re.sub" in overlay and r"Thread\.sleep" in overlay
        assert re.search(r"Thread\.sleep\s*\(\s*if\s*\(\s*attempt\s*==\s*0\s*\)\s*60L\s*else\s*180L\s*\)", audit)
        assert re.search(r"Thread\.currentThread\(\)\.isInterrupted\s*\|\|\s*token\s*!=\s*loadToken", audit)
        assert re.search(r"catch\s*\(\s*_\s*:\s*InterruptedException\s*\)", audit)
        assert re.search(r"for\s*\(\s*attempt\s+in\s+0\s+until\s+3\s*\)", audit)
        ui = (root/"app/src/main/java/com/localqbank/library/StudyToolsActivity.kt").read_text()
        assert "Find a study tool" in ui and "columnCount = 3" in ui and "ToolFilterEntry" in ui
        assert "setSingleLine(true)" in ui and "singleLine = true" not in ui, "EditText must use the Android TextView setter API"
        settings = (root/"app/src/main/java/com/localqbank/library/SettingsScreen.kt").read_text()
        assert "dp(40),dp(40)" in settings and "textSize=14.5f" in settings
    print("PASS Phase 773 fixture and idempotence")

if __name__ == "__main__":
    main()
