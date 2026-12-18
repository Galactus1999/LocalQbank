#!/usr/bin/env python3
"""Phase 773 fixture and idempotence test."""
from pathlib import Path
import importlib.util
import tempfile

SCRIPT = Path(__file__).resolve().parents[2] / '.github/ci/rovex_773_reliability_settings_tools_overlay.py'
spec = importlib.util.spec_from_file_location('phase773', SCRIPT)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

def put(root, rel, content):
    p=root/rel; p.parent.mkdir(parents=True,exist_ok=True); p.write_text(content,encoding='utf-8')

def main():
  with tempfile.TemporaryDirectory() as td:
    root=Path(td)
    put(root,'app/src/main/java/com/localqbank/library/ManagerContracts.kt','        ManagerContract("RovexOnlineSyncCoordinator", listOf("committed quiz/flashcard events"), listOf("queued online study-event sync"),\\n            listOf("online sync subscription only"), "ignore online failure; preserve local study state", "event callback only; network work remains queued/offline-safe"),\\n')
    put(root,'tools/ruthless_audit.sh',"if 'Thread.sleep(if (attempt == 0) 60L else 180L)' not in s:\\n    raise SystemExit('UNREVIEWED_PRODUCTION_SLEEP: question-load retry delay changed')\\nif 'Thread.currentThread().isInterrupted || token != loadToken' not in s or 'catch (_: InterruptedException)' not in s:\\n    raise SystemExit('UNSAFE_PRODUCTION_SLEEP: retry must be cancellation-aware')\\nif 'for (attempt in 0 until 3)' not in s:\\n    raise SystemExit('UNBOUNDED_PRODUCTION_SLEEP: retry count must stay bounded')")
    put(root,'app/src/main/java/com/localqbank/library/StudyToolsActivity.kt','import android.os.Bundle\\nimport android.view.Gravity\\n    private var pendingScrollY=0\\n    private fun build():ScrollView{\\n        val scroll=\\n        root.addView(TextView(this).apply{\\n            text="Choose a workflow. Your study history and saved sets stay connected."\\n            textSize=12f\\n            setTextColor(ThemeManager.muted(this@StudyToolsActivity))\\n            setPadding(dp(4),dp(2),dp(4),dp(10))\\n        })\\n        val grid = GridLayout(this).apply { columnCount = 2 }\\n                orientation = LinearLayout.HORIZONTAL\\n                gravity = Gravity.CENTER_VERTICAL\\n                setPadding(dp(8),dp(8),dp(6),dp(8))\\n                minimumHeight = dp(88)\\n            card.addView(TextView(this).apply {\\n                text = "›"\\n                textSize = 19f\\n                gravity = Gravity.CENTER\\n                setTextColor(ThemeManager.accent(this@StudyToolsActivity))\\n            },LinearLayout.LayoutParams(dp(16),dp(48)))\\n            textColumn.addView(TextView(this).apply {\\n                text = tool.subtitle\\n                textSize = 12f\\n                maxLines = 2\\n                ellipsize = android.text.TextUtils.TruncateAt.END\\n                setTextColor(ThemeManager.muted(this@StudyToolsActivity))\\n            })\\n            card.addView(textColumn,LinearLayout.LayoutParams(0,-2,1f))\\n            lp.height = dp(94)\\n        section.addView(grid,LinearLayout.LayoutParams(-1,-2))')
    put(root,'app/src/main/java/com/localqbank/library/SettingsScreen.kt','setPadding(dp(14),dp(14),dp(12),dp(14)) addView(iconTile,LinearLayout.LayoutParams(dp(48),dp(48)).apply{setMargins(0,0,dp(12),0)}) textSize=15.5f;typeface=Typeface.DEFAULT_BOLD addView(chevron,LinearLayout.LayoutParams(dp(26),dp(26)).apply{setMargins(dp(8),0,0,0)})')
    module.patch(root)
    snapshot={str(p.relative_to(root)):p.read_bytes() for p in root.rglob('*') if p.is_file()}
    module.patch(root)
    assert snapshot=={str(p.relative_to(root)):p.read_bytes() for p in root.rglob('*') if p.is_file()},'overlay not idempotent'
    c=(root/'app/src/main/java/com/localqbank/library/ManagerContracts.kt').read_text(); assert 'QBankSearchIndexCoordinator' in c
    a=(root/'tools/ruthless_audit.sh').read_text(); assert 're.sub' in a and 'Thread\\\\.sleep' in a
    t=(root/'app/src/main/java/com/localqbank/library/StudyToolsActivity.kt').read_text(); assert 'Find a study tool' in t and 'columnCount = 3' in t and 'ToolFilterEntry' in t
    s=(root/'app/src/main/java/com/localqbank/library/SettingsScreen.kt').read_text(); assert 'dp(40),dp(40)' in s and 'textSize=14.5f' in s
  print('PASS Phase 773 fixture and idempotence')

if __name__=='__main__': main()
