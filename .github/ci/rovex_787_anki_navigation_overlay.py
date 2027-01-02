#!/usr/bin/env python3
"""Phase 787: consolidate QBank controls and make flashcard section navigation horizontal."""
from pathlib import Path
import sys
BASE=Path("app/src/main/java/com/localqbank/library")
TEST=Path("app/src/test/java/com/localqbank/library")
def once(p,a,b,label):
 s=p.read_text(encoding="utf-8")
 if b and b in s:return
 if not b and a not in s:return
 if s.count(a)!=1:raise SystemExit(f"Phase 787 {label}: expected one anchor, found {s.count(a)}")
 p.write_text(s.replace(a,b,1),encoding="utf-8")
def region(p,a,b,n,label):
 s=p.read_text(encoding="utf-8")
 if n.strip() in s:return
 if s.count(a)!=1 or s.count(b)!=1:raise SystemExit(f"Phase 787 {label}: boundary mismatch")
 i=s.index(a);j=s.index(b,i+len(a))
 if j<=i:raise SystemExit(f"Phase 787 {label}: invalid region")
 p.write_text(s[:i]+n+s[j:],encoding="utf-8")
def patch(root):
 q=root/BASE/"ExamQBankDistributionActivity.kt"
 qsource=q.read_text(encoding="utf-8")
 expected_fields="""    private lateinit var examSelector: TextView
    private lateinit var questionFilterSelector: TextView
    private lateinit var browseSelector: TextView
"""
 if expected_fields not in qsource and "private lateinit var browseAndFiltersSelector" not in qsource:
  print("PHASE787_DIAGNOSTIC: QBank Activity navigation declarations:")
  print("\\n".join(line for line in qsource.splitlines() if any(token in line.lower() for token in ("selector","browse","filter","lens","exam:","questions:"))))
 once(q,"""    private lateinit var examSelector: TextView
    private lateinit var questionFilterSelector: TextView
    private lateinit var browseSelector: TextView
""","""    private lateinit var browseAndFiltersSelector: TextView
""","selector fields")
 once(q,"""        // Compact popups replace four always-visible exam tabs.
        val selectors = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
        examSelector = action("Exam: " + (track?.label ?: "NEET-PG") + "  ▾") { showExamSelector() }.apply { tag = "rovex_exam_selector" }
        questionFilterSelector = action("Questions: All  ▾") { showQuestionFilter() }.apply { tag = "rovex_question_filter_selector" }
        selectors.addView(examSelector, LinearLayout.LayoutParams(0, dp(42), 1.15f).apply { marginEnd = dp(6) })
        selectors.addView(questionFilterSelector, LinearLayout.LayoutParams(0, dp(42), 1f))
        root.addView(selectors)
""","""        // One entry point keeps exam, availability and taxonomy navigation out of the content flow.
        browseAndFiltersSelector = action("Browse & filters  ·  " + (track?.label ?: "NEET-PG") + "  ▾") {
            showBrowseAndFilters()
        }.apply {
            tag = "rovex_browse_filters_selector"
            contentDescription = "Open exam, question availability and browse filters"
        }
        root.addView(browseAndFiltersSelector, LinearLayout.LayoutParams(-1, dp(44)).apply {
            bottomMargin = dp(6)
        })
""","single QBank selector")
 once(q,"""        browseSelector = action("Browse: Subjects  ▾") { showBrowseSelector() }.apply { tag = "rovex_browse_selector" }
        root.addView(browseSelector, LinearLayout.LayoutParams(-1, dp(40)).apply { topMargin = dp(6); bottomMargin = dp(3) })

""","","remove browse selector")
 region(q,"    private fun refreshSelectorLabels() {","    private fun showExamSelector() {","""    private fun refreshSelectorLabels() {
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

""","unified selector actions")
 c=root/TEST/"RovexQBankExplorerAndInteractiveGraphContractTest.kt"
 cs=c.read_text(encoding="utf-8")
 cs=cs.replace('assertTrue(activity.contains("rovex_exam_selector"))','assertTrue(activity.contains("rovex_browse_filters_selector"))')
 cs=cs.replace('assertTrue(activity.contains("rovex_question_filter_selector"))','')
 cs=cs.replace('assertTrue(activity.contains("rovex_browse_selector"))','')
 cs=cs.replace('assertTrue(activity.contains("showExamSelector()"))','assertTrue(activity.contains("showBrowseAndFilters()"))')
 cs=cs.replace('assertTrue(activity.contains("showQuestionFilter()"))','')
 cs=cs.replace('assertTrue(activity.contains("showBrowseSelector()"))','')
 if "Question availability" not in cs:
  cs=cs.replace('assertFalse(activity.contains("FilterChip("))','assertFalse(activity.contains("FilterChip("))\n        assertTrue(activity.contains("Choose exam"))\n        assertTrue(activity.contains("Question availability"))\n        assertTrue(activity.contains("Browse by subject / topic"))')
 c.write_text(cs,encoding="utf-8")
 i=root/"app/src/androidTest/java/com/localqbank/library/RovexQBankExplorerInstrumentedTest.kt"
 ins=i.read_text(encoding="utf-8")
 ins=ins.replace('val exam = activity.window.decorView.findViewWithTag<android.widget.TextView>("rovex_exam_selector")\n                        val filter = activity.window.decorView.findViewWithTag<android.widget.TextView>("rovex_question_filter_selector")\n                        val browse = activity.window.decorView.findViewWithTag<android.widget.TextView>("rovex_browse_selector")','val menu = activity.window.decorView.findViewWithTag<android.widget.TextView>("rovex_browse_filters_selector")')
 ins=ins.replace('assertTrue("exam popup reachable", exam != null)\n                        assertTrue("question popup reachable", filter != null)\n                        assertTrue("browse popup reachable", browse != null)','assertTrue("unified browse and filters menu reachable", menu != null)')
 if any(x in ins for x in ("rovex_exam_selector","rovex_question_filter_selector","rovex_browse_selector")):raise SystemExit("Phase 787 stale QBank instrumentation reference")
 i.write_text(ins,encoding="utf-8")
 f=root/BASE/"FlashcardActivity.kt"
 once(f,"        root.addView(deckFilterRow)\n",'''        // Fixed horizontal deck-section navigation, matching the collection-browser interaction pattern.
        // Deck/card content remains the only vertical scrolling surface.
        val deckNavigationRail = android.widget.HorizontalScrollView(this).apply {
            isHorizontalScrollBarEnabled = false
            overScrollMode = View.OVER_SCROLL_NEVER
            clipToPadding = false
            addView(deckFilterRow, android.widget.HorizontalScrollView.LayoutParams(-2, -2))
            tag = "rovex_flashcard_horizontal_deck_navigation"
        }
        root.addView(deckNavigationRail, LinearLayout.LayoutParams(-1, -2))
''',"horizontal flashcard deck navigation")
 tests=root/TEST
 (tests/"RovexPhase787CompactExplorerRegressionTest.kt").write_text("""package com.localqbank.library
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
""",encoding="utf-8")
 (tests/"RovexPhase787FlashcardNavigationRegressionTest.kt").write_text("""package com.localqbank.library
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
""",encoding="utf-8")
 print("PASS Phase 787 transformations")
if __name__=="__main__":
 if len(sys.argv)!=2:raise SystemExit("usage: phase787 PROJECT_ROOT")
 patch(Path(sys.argv[1]).resolve())
