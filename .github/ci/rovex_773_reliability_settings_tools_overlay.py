#!/usr/bin/env python3
"""Phase 773: reliability contract repair and compact settings/tools navigation."""
from pathlib import Path
import re
import sys

def once(path: Path, old: str, new: str, label: str) -> None:
    source = path.read_text(encoding="utf-8")
    if new in source:
        return
    count = source.count(old)
    if count != 1:
        raise SystemExit(f"FATAL Phase 773 {label}: expected one anchor, found {count}")
    path.write_text(source.replace(old, new, 1), encoding="utf-8")

def patch(root: Path) -> None:
    root = root.resolve()
    base = root / "app/src/main/java/com/localqbank/library"

    contracts = base / "ManagerContracts.kt"
    old_contract = """        ManagerContract("RovexOnlineSyncCoordinator", listOf("committed quiz/flashcard events"), listOf("queued online study-event sync"),
            listOf("online sync subscription only"), "ignore online failure; preserve local study state", "event callback only; network work remains queued/offline-safe"),
"""
    new_contract = """        ManagerContract("QBankSearchIndexCoordinator", listOf("QBank database handle", "index schema and mutation generation"), listOf("FTS schema readiness and bounded search-index health"), listOf("FTS schema migration and deferred index repair only"), "opportunistic FTS with deterministic non-FTS fallback; never rebuild corpus on interactive path", "schema check is bounded; full integrity/rebuild work is deferred to idle maintenance"),
        ManagerContract("RovexOnlineSyncCoordinator", listOf("committed quiz/flashcard events"), listOf("queued online study-event sync"),
            listOf("online sync subscription only"), "ignore online failure; preserve local study state", "event callback only; network work remains queued/offline-safe"),
"""
    once(contracts, old_contract, new_contract, "QBank search-index ownership contract")

    audit = root / "tools/ruthless_audit.sh"
    source = audit.read_text(encoding="utf-8")
    old_audit = """if 'Thread.sleep(if (attempt == 0) 60L else 180L)' not in s:
    raise SystemExit('UNREVIEWED_PRODUCTION_SLEEP: question-load retry delay changed')
if 'Thread.currentThread().isInterrupted || token != loadToken' not in s or 'catch (_: InterruptedException)' not in s:
    raise SystemExit('UNSAFE_PRODUCTION_SLEEP: retry must be cancellation-aware')
if 'for (attempt in 0 until 3)' not in s:
    raise SystemExit('UNBOUNDED_PRODUCTION_SLEEP: retry count must stay bounded')"""
    new_audit = """import re
compact = re.sub(r"\\s+", "", s)
if not re.search(r"Thread\.sleep\(if\(attempt==0\)60Lelse180L\)", compact):
    raise SystemExit('UNREVIEWED_PRODUCTION_SLEEP: question-load retry delay changed')
if "Thread.currentThread().isInterrupted||token!=loadToken" not in compact or "catch(_:InterruptedException)" not in compact:
    raise SystemExit('UNSAFE_PRODUCTION_SLEEP: retry must be cancellation-aware')
if "for(attempt in 0 until 3)" not in compact:
    raise SystemExit('UNBOUNDED_PRODUCTION_SLEEP: retry count must stay bounded')"""
    audit_contract_present = (
        re.search(r"Thread\.sleep\s*\(\s*if\s*\(\s*attempt\s*==\s*0\s*\)\s*60L\s*else\s*180L\s*\)", source)
        and re.search(r"Thread\.currentThread\(\)\.isInterrupted\s*\|\|\s*token\s*!=\s*loadToken", source)
        and re.search(r"catch\s*\(\s*_\s*:\s*InterruptedException\s*\)", source)
        and re.search(r"for\s*\(\s*attempt\s+in\s+0\s+until\s+3\s*\)", source)
    )
    if new_audit not in source and not audit_contract_present:
        if source.count(old_audit) != 1:
            raise SystemExit(f"FATAL Phase 773 retry-audit contract mismatch: expected old or semantically equivalent bounded retry contract; anchor count={source.count(old_audit)}")
        audit.write_text(source.replace(old_audit, new_audit, 1), encoding="utf-8")

    tools = base / "StudyToolsActivity.kt"
    once(tools, "import android.os.Bundle\nimport android.view.Gravity",
         "import android.os.Bundle\nimport android.text.Editable\nimport android.text.TextWatcher\nimport android.view.Gravity",
         "Study Tools search imports")
    once(tools, "    private var pendingScrollY=0\n",
         """    private var pendingScrollY=0
    private data class ToolFilterEntry(val card: View, val section: View, val searchText: String)
    private val toolFilterEntries = mutableListOf<ToolFilterEntry>()
    private fun applyToolFilter(raw: String) {
        val query = raw.trim().lowercase()
        val visibleBySection = mutableMapOf<View, Int>()
        toolFilterEntries.forEach { entry ->
            val visible = query.isBlank() || entry.searchText.contains(query)
            entry.card.visibility = if (visible) View.VISIBLE else View.GONE
            if (visible) visibleBySection[entry.section] = (visibleBySection[entry.section] ?: 0) + 1
        }
        toolFilterEntries.map { it.section }.distinct().forEach { section ->
            section.visibility = if ((visibleBySection[section] ?: 0) > 0) View.VISIBLE else View.GONE
        }
    }
""", "bounded Study Tools filter state")
    once(tools, "    private fun build():ScrollView{\n        val scroll=",
         "    private fun build():ScrollView{\n        toolFilterEntries.clear()\n        val scroll=", "clear tool filter entries on rebuild")
    once(tools, """        root.addView(TextView(this).apply{
            text="Choose a workflow. Your study history and saved sets stay connected."
            textSize=12f
            setTextColor(ThemeManager.muted(this@StudyToolsActivity))
            setPadding(dp(4),dp(2),dp(4),dp(10))
        })
""", """        root.addView(TextView(this).apply{
            text="Choose a workflow. Your study history and saved sets stay connected."
            textSize=12f
            setTextColor(ThemeManager.muted(this@StudyToolsActivity))
            setPadding(dp(4),dp(2),dp(4),dp(10))
        })
        val toolSearch = EditText(this).apply {
            hint = "Find a study tool"
            textSize = 14f
            setSingleLine(true)
            setTextColor(ThemeManager.text(this@StudyToolsActivity))
            setHintTextColor(ThemeManager.muted(this@StudyToolsActivity))
            setPadding(dp(14), 0, dp(14), 0)
            background = RovexVisualSurfaceStyle.interactiveGlass(this@StudyToolsActivity, 14f, false)
            contentDescription = "Search study tools"
            addTextChangedListener(object : TextWatcher {
                override fun beforeTextChanged(s: CharSequence?, start: Int, count: Int, after: Int) = Unit
                override fun onTextChanged(s: CharSequence?, start: Int, before: Int, count: Int) { applyToolFilter(s?.toString().orEmpty()) }
                override fun afterTextChanged(s: Editable?) = Unit
            })
        }
        root.addView(toolSearch, LinearLayout.LayoutParams(-1, dp(48)).apply { bottomMargin = dp(8) })
""", "Study Tools search control")
    once(tools, "val grid = GridLayout(this).apply { columnCount = 2 }",
         "val grid = GridLayout(this).apply { columnCount = 3; useDefaultMargins = false }", "three-column tool grid")
    once(tools, """orientation = LinearLayout.HORIZONTAL
                gravity = Gravity.CENTER_VERTICAL
                setPadding(dp(8),dp(8),dp(6),dp(8))
                minimumHeight = dp(88)""",
         """orientation = LinearLayout.VERTICAL
                gravity = Gravity.CENTER
                setPadding(dp(5),dp(8),dp(5),dp(7))
                minimumHeight = dp(88)""", "compact tool tile layout")
    once(tools, "card.addView(iconFrame,LinearLayout.LayoutParams(dp(36),dp(36)).apply{rightMargin=dp(7)})",
         "card.addView(iconFrame,LinearLayout.LayoutParams(dp(40),dp(40)).apply{bottomMargin=dp(5)})", "centered tool icon")
    once(tools, """            textColumn.addView(TextView(this).apply {
                text = tool.subtitle
                textSize = 12f
                maxLines = 2
                ellipsize = android.text.TextUtils.TruncateAt.END
                setTextColor(ThemeManager.muted(this@StudyToolsActivity))
            })
""", "", "remove repeated visible tool subtitles")
    once(tools, """textSize = 13f
                maxLines = 2
                typeface = Typeface.DEFAULT_BOLD
                setTextColor(ThemeManager.text(this@StudyToolsActivity))""",
         """textSize = 12f
                maxLines = 2
                gravity = Gravity.CENTER
                typeface = Typeface.DEFAULT_BOLD
                setTextColor(ThemeManager.text(this@StudyToolsActivity))""", "compact centered tool labels")
    once(tools, "card.addView(textColumn,LinearLayout.LayoutParams(0,-2,1f))",
         "card.addView(textColumn,LinearLayout.LayoutParams(-1,-2))", "vertical tool label width")
    once(tools, """            card.addView(TextView(this).apply {
                text = "›"
                textSize = 19f
                gravity = Gravity.CENTER
                setTextColor(ThemeManager.accent(this@StudyToolsActivity))
            },LinearLayout.LayoutParams(dp(16),dp(48)))
""", """            toolFilterEntries.add(ToolFilterEntry(card, section, "${tool.title} ${tool.subtitle}".lowercase()))
""", "remove chevron and register searchable tool tile")
    once(tools, "lp.height = dp(94)", "lp.height = dp(88)", "compact tool tile height")
    once(tools, "        section.addView(grid,LinearLayout.LayoutParams(-1,-2))",
         "        section.addView(grid,LinearLayout.LayoutParams(-1,-2))\n        applyToolFilter(\"\")", "apply initial tool filter")

    settings = base / "SettingsScreen.kt"
    once(settings, "setPadding(dp(14),dp(14),dp(12),dp(14))",
         "setPadding(dp(10),dp(8),dp(9),dp(8))", "compact settings category padding")
    once(settings, "addView(iconTile,LinearLayout.LayoutParams(dp(48),dp(48)).apply{setMargins(0,0,dp(12),0)})",
         "addView(iconTile,LinearLayout.LayoutParams(dp(40),dp(40)).apply{setMargins(0,0,dp(9),0)})", "compact settings category icon")
    once(settings, "copy.addView(TextView(activity).apply{text=title;textSize=15.5f;typeface=Typeface.DEFAULT_BOLD;setTextColor(ThemeManager.text(activity))})",
         "copy.addView(TextView(activity).apply{text=title;textSize=14.5f;typeface=Typeface.DEFAULT_BOLD;setTextColor(ThemeManager.text(activity))})", "compact settings category title")
    once(settings, "addView(chevron,LinearLayout.LayoutParams(dp(26),dp(26)).apply{setMargins(dp(8),0,0,0)})",
         "addView(chevron,LinearLayout.LayoutParams(dp(22),dp(22)).apply{setMargins(dp(5),0,0,0)})", "compact settings category affordance")
    print("PASS Phase 773: QBank index ownership registered, whitespace-safe retry audit, compact searchable tool tiles and denser settings navigation.")

if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: phase773 <project-root>")
    patch(Path(sys.argv[1]))
