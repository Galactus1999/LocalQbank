#!/usr/bin/env python3
"""Phase 787: consolidate QBank controls and make flashcard section navigation horizontal."""
from pathlib import Path
import re
import sys

BASE = Path("app/src/main/java/com/localqbank/library")
TEST = Path("app/src/test/java/com/localqbank/library")

def sub_once(path: Path, pattern: str, replacement: str, label: str, marker: str) -> None:
    source = path.read_text(encoding="utf-8")
    if marker in source:
        return
    updated, count = re.subn(pattern, replacement, source, count=1, flags=re.MULTILINE | re.DOTALL)
    if count != 1:
        if label == "flashcard horizontal rail":
            hints = [line.strip() for line in source.splitlines() if "deckFilterRow" in line or "root.addView" in line]
            print("PHASE787_FLASHCARD_DIAGNOSTIC: " + repr(hints[:40]))
        raise SystemExit(f"Phase 787 {label}: expected one source region, found {count}")
    path.write_text(updated, encoding="utf-8")

def remove_browse_selector(path: Path) -> None:
    source = path.read_text(encoding="utf-8")
    if "browseSelector = action" not in source:
        return
    lines = source.splitlines(keepends=True)
    start = [i for i, line in enumerate(lines) if "browseSelector = action" in line]
    end = [i for i, line in enumerate(lines) if "root.addView(browseSelector," in line]
    if len(start) != 1 or len(end) != 1 or end[0] < start[0]:
        raise SystemExit("Phase 787 separate browse selector: source region mismatch")
    stop = end[0] + 1
    if stop < len(lines) and not lines[stop].strip():
        stop += 1
    del lines[start[0]:stop]
    path.write_text("".join(lines), encoding="utf-8")

def patch(root: Path) -> None:
    q = root / BASE / "ExamQBankDistributionActivity.kt"
    sub_once(
        q,
        r'^[ \t]*private lateinit var examSelector: TextView[ \t]*\n[ \t]*private lateinit var questionFilterSelector: TextView[ \t]*\n[ \t]*private lateinit var browseSelector: TextView[ \t]*$',
        '    private lateinit var browseAndFiltersSelector: TextView',
        "selector fields",
        "private lateinit var browseAndFiltersSelector"
    )
    sub_once(
        q,
        r'^[ \t]*val selectors = LinearLayout\(this\)\.apply \{ orientation = LinearLayout\.HORIZONTAL \}\n.*?^[ \t]*root\.addView\(selectors\)[ \t]*$',
        '''        // One entry point keeps exam, availability and taxonomy navigation out of the content flow.
        browseAndFiltersSelector = action("Browse & filters  ·  " + (track?.label ?: "NEET-PG") + "  ▾") {
            showBrowseAndFilters()
        }.apply {
            tag = "rovex_browse_filters_selector"
            contentDescription = "Open exam, question availability and browse filters"
        }
        root.addView(browseAndFiltersSelector, LinearLayout.LayoutParams(-1, dp(44)).apply {
            bottomMargin = dp(6)
        })''',
        "exam and question selector row",
        'tag = "rovex_browse_filters_selector"'
    )
    remove_browse_selector(q)
    sub_once(
        q,
        r'^[ \t]*private fun refreshSelectorLabels\(\) \{.*?(?=^[ \t]*private fun showExamSelector\(\))',
        '''    private fun refreshSelectorLabels() {
        if (::browseAndFiltersSelector.isInitialized) {
            val questionLabel = when (lens) {
                Lens.ALL -> "All"
                Lens.AVAILABLE -> "Has questions"
                Lens.UNSOLVED -> "Unsolved"
            }
            browseAndFiltersSelector.text = "Browse & filters  ·  " +
                (track?.label ?: "NEET-PG") + " · " + questionLabel + "  ▾"
        }
    }

    private fun showBrowseAndFilters() {
        val options = arrayOf("Choose exam", "Question availability", "Browse by subject / topic")
        AlertDialog.Builder(this).setTitle("QBank explorer")
            .setItems(options) { dialog, which ->
                dialog.dismiss()
                when (which) {
                    0 -> showExamSelector()
                    1 -> showQuestionFilter()
                    2 -> showBrowseSelector()
                }
            }.setNegativeButton("Close", null).show()
    }

''',
        "selector label/action region",
        "private fun showBrowseAndFilters()"
    )

    contract = root / TEST / "RovexQBankExplorerAndInteractiveGraphContractTest.kt"
    cs = contract.read_text(encoding="utf-8")
    cs = cs.replace('assertTrue(activity.contains("rovex_exam_selector"))',
                    'assertTrue(activity.contains("rovex_browse_filters_selector"))')
    cs = cs.replace('assertTrue(activity.contains("rovex_question_filter_selector"))', '')
    cs = cs.replace('assertTrue(activity.contains("rovex_browse_selector"))', '')
    if "Question availability" not in cs:
        cs = cs.replace(
            'assertFalse(activity.contains("FilterChip("))',
            'assertFalse(activity.contains("FilterChip("))\n        assertTrue(activity.contains("Choose exam"))\n        assertTrue(activity.contains("Question availability"))\n        assertTrue(activity.contains("Browse by subject / topic"))'
        )
    contract.write_text(cs, encoding="utf-8")

    instrumented = root / "app/src/androidTest/java/com/localqbank/library/RovexQBankExplorerInstrumentedTest.kt"
    ins = instrumented.read_text(encoding="utf-8")
    ins = ins.replace("rovex_exam_selector", "rovex_browse_filters_selector")
    ins = ins.replace("rovex_question_filter_selector", "rovex_browse_filters_selector")
    ins = ins.replace("rovex_browse_selector", "rovex_browse_filters_selector")
    instrumented.write_text(ins, encoding="utf-8")

    flash = root / BASE / "FlashcardActivity.kt"
    sub_once(
        flash,
        r'^([ \t]*)root\.addView\(deckFilterRow\)[ \t]*$',
        r'''\1// Fixed horizontal deck-section navigation; deck content retains one vertical scroll owner.
\1val deckNavigationRail = android.widget.HorizontalScrollView(this).apply {
\1    isHorizontalScrollBarEnabled = false
\1    overScrollMode = View.OVER_SCROLL_NEVER
\1    clipToPadding = false
\1    addView(deckFilterRow, android.widget.HorizontalScrollView.LayoutParams(-2, -2))
\1    tag = "rovex_flashcard_horizontal_deck_navigation"
\1}
\1root.addView(deckNavigationRail, LinearLayout.LayoutParams(-1, -2))''',
        "flashcard horizontal rail",
        "rovex_flashcard_horizontal_deck_navigation"
    )

    tests = root / TEST
    (tests / "RovexPhase787CompactExplorerRegressionTest.kt").write_text("""package com.localqbank.library
import java.io.File
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
class RovexPhase787CompactExplorerRegressionTest {
 @Test fun oneExplorerControlPreservesAllFilterDomains() {
  val s=File("src/main/java/com/localqbank/library/ExamQBankDistributionActivity.kt").readText()
  assertTrue(s.contains("browseAndFiltersSelector")); assertTrue(s.contains("showBrowseAndFilters()"))
  assertTrue(s.contains("Choose exam")); assertTrue(s.contains("Question availability"))
  assertTrue(s.contains("Browse by subject / topic"))
  assertFalse(s.contains("private lateinit var examSelector"))
  assertFalse(s.contains("private lateinit var questionFilterSelector"))
  assertFalse(s.contains("private lateinit var browseSelector"))
 }
}
""", encoding="utf-8")
    (tests / "RovexPhase787FlashcardNavigationRegressionTest.kt").write_text("""package com.localqbank.library
import java.io.File
import org.junit.Assert.assertTrue
import org.junit.Test
class RovexPhase787FlashcardNavigationRegressionTest {
 @Test fun deckNavigationIsHorizontalAndDeckContentKeepsOneVerticalScrollOwner() {
  val s=File("src/main/java/com/localqbank/library/FlashcardActivity.kt").readText()
  assertTrue(s.contains("HorizontalScrollView(this)"))
  assertTrue(s.contains("rovex_flashcard_horizontal_deck_navigation"))
  assertTrue(s.contains("addView(deckFilterRow"))
  assertTrue(s.contains("scroll.addView(list)"))
  assertTrue(s.contains("root.addView(scroll,LinearLayout.LayoutParams(-1,0,1f))"))
  assertTrue(s.indexOf("root.addView(deckNavigationRail") < s.indexOf("root.addView(scroll,LinearLayout.LayoutParams(-1,0,1f))"))
 }
}
""", encoding="utf-8")
    print("PASS Phase 787: unified QBank entry point and horizontally navigable flashcard section controls.")

if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: phase787 PROJECT_ROOT")
    patch(Path(sys.argv[1]).resolve())
