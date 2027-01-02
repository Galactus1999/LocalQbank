#!/usr/bin/env python3
"""Phase 787 fixture and idempotence test."""
from pathlib import Path
import importlib.util,tempfile
ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location("phase787",ROOT/".github/ci/rovex_787_anki_navigation_overlay.py")
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
Q='''package com.localqbank.library
class ExamQBankDistributionActivity {
 private lateinit var examSelector: TextView
 private lateinit var questionFilterSelector: TextView
 private lateinit var browseSelector: TextView
 private fun buildShell() {
        // Compact popups replace four always-visible exam tabs.
        val selectors = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
        examSelector = action("Exam: " + (track?.label ?: "NEET-PG") + "  ▾") { showExamSelector() }.apply { tag = "rovex_exam_selector" }
        questionFilterSelector = action("Questions: All  ▾") { showQuestionFilter() }.apply { tag = "rovex_question_filter_selector" }
        selectors.addView(examSelector, LinearLayout.LayoutParams(0, dp(42), 1.15f).apply { marginEnd = dp(6) })
        selectors.addView(questionFilterSelector, LinearLayout.LayoutParams(0, dp(42), 1f))
        root.addView(selectors)
        browseSelector = action("Browse: Subjects  ▾") { showBrowseSelector() }.apply { tag = "rovex_browse_selector" }
        root.addView(browseSelector, LinearLayout.LayoutParams(-1, dp(40)).apply { topMargin = dp(6); bottomMargin = dp(3) })

 }
 private fun refreshSelectorLabels() {
  if (::examSelector.isInitialized) examSelector.text = "Exam: " + (track?.label ?: "NEET-PG") + "  ▾"
  if (::questionFilterSelector.isInitialized) questionFilterSelector.text = "Questions: All  ▾"
  if (::browseSelector.isInitialized) browseSelector.text = "Browse: " + browseRoute.label + "  ▾"
 }
 private fun showExamSelector() {}
 private fun showQuestionFilter() {}
 private fun showBrowseSelector() {}
}
'''
F='''package com.localqbank.library
class FlashcardActivity {
 private fun build() {
  root.addView(board,LinearLayout.LayoutParams(-1,-2))
  root.addView(srsSummary)
  root.addView(sectionHeader)
  deckFilterRow.addView(chip,LinearLayout.LayoutParams(0,dp(48),1f))
  root.addView(deckFilterRow)
  scroll.addView(list)
  root.addView(scroll,LinearLayout.LayoutParams(-1,0,1f))
 }
 private fun filterChip(filter:String):TextView{
  return TextView(this).apply{
   text=filter;textSize=12f
   isClickable=true;isFocusable=true;minHeight=dp(48)
   setOnClickListener{selectDeckFilter(filter)}
  }
 }
 private fun updateDeckFilterVisuals(){
  deckFilterButtons.forEach{(filter,chip)->
   val selected=deckFilter==filter
   val paletteIndex=when(filter){"ALL"->0;"MANUAL"->4;else->1}
  }
 }
}
'''
C='''package com.localqbank.library
class RovexQBankExplorerAndInteractiveGraphContractTest {
 @Test fun examAndQuestionNavigationUsesCompactPopupSelectors() {
  val activity=source("ExamQBankDistributionActivity.kt")
  assertTrue(activity.contains("showExamSelector()"))
  assertTrue(activity.contains("showQuestionFilter()"))
  assertTrue(activity.contains("showBrowseSelector()"))
  assertTrue(activity.contains("rovex_exam_selector"))
  assertTrue(activity.contains("rovex_question_filter_selector"))
  assertTrue(activity.contains("rovex_browse_selector"))
  assertFalse(activity.contains("FilterChip("))
 }
}
'''
I='''package com.localqbank.library
class RovexQBankExplorerInstrumentedTest {
 @Test fun neetPgAndIniCetSelectorsBothOpenSubjectAndFlatSubQBankLists() {
  scenario.onActivity { activity ->
   val exam = activity.window.decorView.findViewWithTag<android.widget.TextView>("rovex_exam_selector")
   val filter = activity.window.decorView.findViewWithTag<android.widget.TextView>("rovex_question_filter_selector")
   val browse = activity.window.decorView.findViewWithTag<android.widget.TextView>("rovex_browse_selector")
   assertTrue("exam popup reachable", exam != null)
   assertTrue("question popup reachable", filter != null)
   assertTrue("browse popup reachable", browse != null)
  }
 }
}
'''
def main():
 with tempfile.TemporaryDirectory() as d:
  r=Path(d);base=r/"app/src/main/java/com/localqbank/library";base.mkdir(parents=True)
  (base/"ExamQBankDistributionActivity.kt").write_text(Q);(base/"FlashcardActivity.kt").write_text(F)
  t=r/"app/src/test/java/com/localqbank/library";t.mkdir(parents=True);(t/"RovexQBankExplorerAndInteractiveGraphContractTest.kt").write_text(C)
  a=r/"app/src/androidTest/java/com/localqbank/library";a.mkdir(parents=True);(a/"RovexQBankExplorerInstrumentedTest.kt").write_text(I)
  m.patch(r)
  q=(base/"ExamQBankDistributionActivity.kt").read_text();f=(base/"FlashcardActivity.kt").read_text()
  assert q.count("browseAndFiltersSelector = action(")==1 and "Choose exam" in q
  assert "rovex_exam_selector" not in (a/"RovexQBankExplorerInstrumentedTest.kt").read_text()
  assert "HorizontalScrollView(this)" in f
  assert "FrameLayout.LayoutParams(-2, -2)" in f
  assert "LinearLayout.LayoutParams(dp(112),dp(48))" in f
  assert "chip.isSelected=selected" in f
  assert "Browse and filters." in q
  assert (a/"RovexPhase787FlashcardNavigationInstrumentedTest.kt").exists()
  assert (a/"RovexPhase787QBankMenuInstrumentedTest.kt").exists()
  assert "rovex_exam_selector" not in (a/"RovexQBankExplorerInstrumentedTest.kt").read_text()
  before={p:p.read_bytes() for p in r.rglob("*") if p.is_file()};m.patch(r)
  after={p:p.read_bytes() for p in r.rglob("*") if p.is_file()}
  assert before==after,"Phase 787 is not idempotent"
 print("PASS Phase 787 fixtures and idempotence")
if __name__=="__main__":main()
