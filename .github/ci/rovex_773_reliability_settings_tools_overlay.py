#!/usr/bin/env python3
"""Phase 773: reliability contract repair and compact settings/tools navigation."""
from pathlib import Path
import sys

def once(path: Path, old: str, new: str, label: str) -> None:
    source = path.read_text(encoding='utf-8')
    if new in source:
        return
    count = source.count(old)
    if count != 1:
        raise SystemExit(f'FATAL Phase 773 {label}: expected one anchor, found {count}')
    path.write_text(source.replace(old, new, 1), encoding='utf-8')

def patch(root: Path) -> None:
    root = root.resolve()
    base = root / 'app/src/main/java/com/localqbank/library'
    contracts = base / 'ManagerContracts.kt'
    once(contracts,
        '        ManagerContract("RovexOnlineSyncCoordinator", listOf("committed quiz/flashcard events"), listOf("queued online study-event sync"),\n            listOf("online sync subscription only"), "ignore online failure; preserve local study state", "event callback only; network work remains queued/offline-safe"),\n',
        '        ManagerContract("QBankSearchIndexCoordinator", listOf("QBank database handle", "index schema and mutation generation"), listOf("FTS schema readiness and bounded search-index health"), listOf("FTS schema migration and deferred index repair only"), "opportunistic FTS with deterministic non-FTS fallback; never rebuild corpus on interactive path", "schema check is bounded; full integrity/rebuild work is deferred to idle maintenance"),\n        ManagerContract("RovexOnlineSyncCoordinator", listOf("committed quiz/flashcard events"), listOf("queued online study-event sync"),\n            listOf("online sync subscription only"), "ignore online failure; preserve local study state", "event callback only; network work remains queued/offline-safe"),\n',
        'QBank search-index ownership contract')

    audit = root / 'tools/ruthless_audit.sh'
    source = audit.read_text(encoding='utf-8')
    old = "if 'Thread.sleep(if (attempt == 0) 60L else 180L)' not in s:\\n    raise SystemExit('UNREVIEWED_PRODUCTION_SLEEP: question-load retry delay changed')\\nif 'Thread.currentThread().isInterrupted || token != loadToken' not in s or 'catch (_: InterruptedException)' not in s:\\n    raise SystemExit('UNSAFE_PRODUCTION_SLEEP: retry must be cancellation-aware')\\nif 'for (attempt in 0 until 3)' not in s:\\n    raise SystemExit('UNBOUNDED_PRODUCTION_SLEEP: retry count must stay bounded')"
    new = "import re\\ncompact = re.sub(r'\\\\s+', '', s)\\nif not re.search(r'Thread\\\\.sleep\\\\(if\\\\(attempt==0\\\\)60Lelse180L\\\\)', compact):\\n    raise SystemExit('UNREVIEWED_PRODUCTION_SLEEP: question-load retry delay changed')\\nif 'Thread.currentThread().isInterrupted||token!=loadToken' not in compact or 'catch(_:InterruptedException)' not in compact:\\n    raise SystemExit('UNSAFE_PRODUCTION_SLEEP: retry must be cancellation-aware')\\nif 'for(attempt in 0 until 3)' not in compact:\\n    raise SystemExit('UNBOUNDED_PRODUCTION_SLEEP: retry count must stay bounded')"
    if new not in source:
        if source.count(old) != 1:
            raise SystemExit(f'FATAL Phase 773 retry-audit anchor mismatch: {source.count(old)}')
        audit.write_text(source.replace(old, new, 1), encoding='utf-8')

    tools = base / 'StudyToolsActivity.kt'
    once(tools,
        'import android.os.Bundle\\nimport android.view.Gravity',
        'import android.os.Bundle\\nimport android.text.Editable\\nimport android.text.TextWatcher\\nimport android.view.Gravity',
        'Study Tools search imports')
    once(tools,
        '    private var pendingScrollY=0\\n',
        '    private var pendingScrollY=0\\n    private data class ToolFilterEntry(val card: View, val section: View, val searchText: String)\\n    private val toolFilterEntries = mutableListOf<ToolFilterEntry>()\\n    private fun applyToolFilter(raw: String) {\\n        val query = raw.trim().lowercase()\\n        val visibleBySection = mutableMapOf<View, Int>()\\n        toolFilterEntries.forEach { entry ->\\n            val visible = query.isBlank() || entry.searchText.contains(query)\\n            entry.card.visibility = if (visible) View.VISIBLE else View.GONE\\n            if (visible) visibleBySection[entry.section] = (visibleBySection[entry.section] ?: 0) + 1\\n        }\\n        toolFilterEntries.map { it.section }.distinct().forEach { section ->\\n            section.visibility = if ((visibleBySection[section] ?: 0) > 0) View.VISIBLE else View.GONE\\n        }\\n    }\\n',
        'bounded Study Tools filter state')
    once(tools,
        '    private fun build():ScrollView{\\n        val scroll=',
        '    private fun build():ScrollView{\\n        toolFilterEntries.clear()\\n        val scroll=',
        'clear tool filter entries on rebuild')
    once(tools,
        '        root.addView(TextView(this).apply{\\n            text="Choose a workflow. Your study history and saved sets stay connected."\\n            textSize=12f\\n            setTextColor(ThemeManager.muted(this@StudyToolsActivity))\\n            setPadding(dp(4),dp(2),dp(4),dp(10))\\n        })\\n',
        '        root.addView(TextView(this).apply{\\n            text="Choose a workflow. Your study history and saved sets stay connected."\\n            textSize=12f\\n            setTextColor(ThemeManager.muted(this@StudyToolsActivity))\\n            setPadding(dp(4),dp(2),dp(4),dp(10))\\n        })\\n        val toolSearch = EditText(this).apply {\\n            hint = "Find a study tool"\\n            textSize = 14f\\n            singleLine = true\\n            setTextColor(ThemeManager.text(this@StudyToolsActivity))\\n            setHintTextColor(ThemeManager.muted(this@StudyToolsActivity))\\n            setPadding(dp(14), 0, dp(14), 0)\\n            background = RovexVisualSurfaceStyle.interactiveGlass(this@StudyToolsActivity, 14f, false)\\n            contentDescription = "Search study tools"\\n            addTextChangedListener(object : TextWatcher {\\n                override fun beforeTextChanged(s: CharSequence?, start: Int, count: Int, after: Int) = Unit\\n                override fun onTextChanged(s: CharSequence?, start: Int, before: Int, count: Int) { applyToolFilter(s?.toString().orEmpty()) }\\n                override fun afterTextChanged(s: Editable?) = Unit\\n            })\\n        }\\n        root.addView(toolSearch, LinearLayout.LayoutParams(-1, dp(48)).apply { bottomMargin = dp(8) })\\n',
        'Study Tools search control')
    once(tools, 'val grid = GridLayout(this).apply { columnCount = 2 }', 'val grid = GridLayout(this).apply { columnCount = 3; useDefaultMargins = false }', 'three-column tool grid')
    once(tools, 'orientation = LinearLayout.HORIZONTAL\\n                gravity = Gravity.CENTER_VERTICAL\\n                setPadding(dp(8),dp(8),dp(6),dp(8))\\n                minimumHeight = dp(88)', 'orientation = LinearLayout.VERTICAL\\n                gravity = Gravity.CENTER\\n                setPadding(dp(5),dp(8),dp(5),dp(7))\\n                minimumHeight = dp(88)', 'compact tool tile layout')
    once(tools, 'card.addView(iconFrame,LinearLayout.LayoutParams(dp(36),dp(36)).apply{rightMargin=dp(7)})', 'card.addView(iconFrame,LinearLayout.LayoutParams(dp(40),dp(40)).apply{bottomMargin=dp(5)})', 'centered tool icon')
    once(tools,
        '            textColumn.addView(TextView(this).apply {\\n                text = tool.subtitle\\n                textSize = 12f\\n                maxLines = 2\\n                ellipsize = android.text.TextUtils.TruncateAt.END\\n                setTextColor(ThemeManager.muted(this@StudyToolsActivity))\\n            })\\n',
        '',
        'remove repeated visible tool subtitles')
    once(tools, 'textSize = 13f\\n                maxLines = 2\\n                typeface = Typeface.DEFAULT_BOLD\\n                setTextColor(ThemeManager.text(this@StudyToolsActivity))', 'textSize = 12f\\n                maxLines = 2\\n                gravity = Gravity.CENTER\\n                typeface = Typeface.DEFAULT_BOLD\\n                setTextColor(ThemeManager.text(this@StudyToolsActivity))', 'compact centered tool labels')
    once(tools, 'card.addView(textColumn,LinearLayout.LayoutParams(0,-2,1f))', 'card.addView(textColumn,LinearLayout.LayoutParams(-1,-2))', 'vertical tool label width')
    once(tools,
        '            card.addView(TextView(this).apply {\\n                text = "›"\\n                textSize = 19f\\n                gravity = Gravity.CENTER\\n                setTextColor(ThemeManager.accent(this@StudyToolsActivity))\\n            },LinearLayout.LayoutParams(dp(16),dp(48)))\\n',
        '            toolFilterEntries.add(ToolFilterEntry(card, section, "${tool.title} ${tool.subtitle}".lowercase()))\\n',
        'remove chevron and register searchable tool tile')
    once(tools, 'lp.height = dp(94)', 'lp.height = dp(88)', 'compact tool tile height')
    once(tools, '        section.addView(grid,LinearLayout.LayoutParams(-1,-2))', '        section.addView(grid,LinearLayout.LayoutParams(-1,-2))\\n        applyToolFilter("")', 'apply initial tool filter')

    settings = base / 'SettingsScreen.kt'
    once(settings, 'setPadding(dp(14),dp(14),dp(12),dp(14))', 'setPadding(dp(10),dp(8),dp(9),dp(8))', 'compact settings category padding')
    once(settings, 'addView(iconTile,LinearLayout.LayoutParams(dp(48),dp(48)).apply{setMargins(0,0,dp(12),0)})', 'addView(iconTile,LinearLayout.LayoutParams(dp(40),dp(40)).apply{setMargins(0,0,dp(9),0)})', 'compact settings category icon')
    once(settings, 'textSize=15.5f;typeface=Typeface.DEFAULT_BOLD', 'textSize=14.5f;typeface=Typeface.DEFAULT_BOLD', 'compact settings category title')
    once(settings, 'addView(chevron,LinearLayout.LayoutParams(dp(26),dp(26)).apply{setMargins(dp(8),0,0,0)})', 'addView(chevron,LinearLayout.LayoutParams(dp(22),dp(22)).apply{setMargins(dp(5),0,0,0)})', 'compact settings category affordance')
    print('PASS Phase 773: QBank index ownership registered, whitespace-safe retry audit, compact searchable tool tiles and denser settings navigation.')

if __name__ == '__main__':
    if len(sys.argv) != 2:
        raise SystemExit('usage: phase773 <project-root>')
    patch(Path(sys.argv[1]))
