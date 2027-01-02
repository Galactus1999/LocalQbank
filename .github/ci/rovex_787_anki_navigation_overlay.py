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
            contentDescription = "Browse and filters. Activate to choose exam, question availability, or subject and topic browsing."
        }
        root.addView(browseAndFiltersSelector, LinearLayout.LayoutParams(-1, dp(48)).apply {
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
            browseAndFiltersSelector.contentDescription = "Browse and filters. " +
                (track?.label ?: "NEET-PG") + ". Questions: " + questionLabel +
                ". Activate to choose exam, question availability, or subject and topic browsing."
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
    ins, count = re.subn(
        r'\s*val exam = activity\.window\.decorView\.findViewWithTag<android\.widget\.TextView>\("rovex_exam_selector"\)\n\s*val filter = activity\.window\.decorView\.findViewWithTag<android\.widget\.TextView>\("rovex_question_filter_selector"\)\n\s*val browse = activity\.window\.decorView\.findViewWithTag<android\.widget\.TextView>\("rovex_browse_selector"\)\n\s*assertTrue\("exam popup reachable", exam != null\)\n\s*assertTrue\("question popup reachable", filter != null\)\n\s*assertTrue\("browse popup reachable", browse != null\)',
        '\n                        val menu = activity.window.decorView.findViewWithTag<android.widget.TextView>("rovex_browse_filters_selector")\n                        assertTrue("unified browse and filters menu reachable", menu != null && menu.isClickable && menu.isFocusable && menu.minimumHeight >= 48)',
        ins
    )
    if count == 0 and "rovex_browse_filters_selector" in ins:
        pass
    elif count != 1:
        raise SystemExit(f"Phase 787 QBank instrumentation: expected one obsolete triple-selector assertion block, found {count}")
    instrumented.write_text(ins, encoding="utf-8")

    flash = root / BASE / "FlashcardActivity.kt"
    sub_once(
        flash,
        r'^([ \t]*)root\.addView\(deckFilterRow\)[ \t]*$',
        r'''\1// Fixed horizontal deck-section navigation; deck content retains one vertical scroll owner.
\1val deckNavigationRail = android.widget.HorizontalScrollView(this).apply {
\1    isHorizontalScrollBarEnabled = true
\1    overScrollMode = View.OVER_SCROLL_NEVER
\1    clipToPadding = false
\1    isHorizontalFadingEdgeEnabled = true
\1    horizontalFadingEdgeLength = dp(12)
\1    isFillViewport = true
\1    contentDescription = "Deck filters. Scroll horizontally to reveal all filters."
\1    importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_YES
\1    addView(deckFilterRow, android.widget.FrameLayout.LayoutParams(-2, -2))
\1    tag = "rovex_flashcard_horizontal_deck_navigation"
\1}
\1root.addView(deckNavigationRail, LinearLayout.LayoutParams(-1, -2))''',
        "flashcard horizontal rail",
        "rovex_flashcard_horizontal_deck_navigation"
    )

    flash_source_before = flash.read_text(encoding="utf-8")
    if "LinearLayout.LayoutParams(0,dp(48),1f)" in flash_source_before:
        flash_source_before = flash_source_before.replace(
            "LinearLayout.LayoutParams(0,dp(48),1f)",
            "LinearLayout.LayoutParams(dp(112),dp(48))"
        )
        flash.write_text(flash_source_before, encoding="utf-8")

    sub_once(
        flash,
        r'^[ \t]*private fun filterChip\(filter\s*:\s*String\)\s*:\s*TextView\s*\{.*?^[ \t]*\}[ \t]*(?=\n[ \t]*private fun updateDeckFilterVisuals)',
        '''    private fun filterChip(filter:String):TextView{
        val label=when(filter){"ALL"->"All decks";"MANUAL"->"Created here";else->"Imported"}
        return TextView(this).apply{
            text=label;textSize=12f;typeface=Typeface.DEFAULT_BOLD;gravity=Gravity.CENTER
            setPadding(dp(14),0,dp(14),0)
            minWidth=dp(112);minHeight=dp(48)
            isClickable=true;isFocusable=true
            tag="rovex_flashcard_filter_"+filter
            contentDescription="$label decks"
            setOnClickListener{selectDeckFilter(filter)}
        }
    }

    ''',
        "accessible filter chip sizing and labels",
        'tag="rovex_flashcard_filter_"+filter'
    )
    flash_source = flash.read_text(encoding="utf-8")
    if "chip.contentDescription=if(selected)" not in flash_source:
        lines = flash_source.splitlines(keepends=True)
        anchors = [i for i, line in enumerate(lines) if line.strip() == "val selected=deckFilter==filter"]
        if len(anchors) != 1:
            raise SystemExit(f"Phase 787 selected filter accessibility state: expected one selection-state anchor, found {len(anchors)}")
        index = anchors[0]
        indent = lines[index][:len(lines[index]) - len(lines[index].lstrip())]
        lines[index + 1:index + 1] = [
            indent + "chip.isSelected=selected\n",
            indent + 'val label=when(filter){"ALL"->"All decks";"MANUAL"->"Created here";else->"Imported"}\n',
            indent + 'chip.contentDescription=if(selected) "$label decks, selected" else "$label decks"\n'
        ]
        flash.write_text("".join(lines), encoding="utf-8")
    q_source = q.read_text(encoding="utf-8")
    if "browseAndFiltersSelector.minimumHeight = dp(48)" not in q_source:
        q_source = q_source.replace(
            '        root.addView(browseAndFiltersSelector, LinearLayout.LayoutParams(-1, dp(48)).apply {',
            '        browseAndFiltersSelector.minimumHeight = dp(48)\n        root.addView(browseAndFiltersSelector, LinearLayout.LayoutParams(-1, dp(48)).apply {'
        )
        q.write_text(q_source, encoding="utf-8")

    qbank_instrumented = root / "app/src/androidTest/java/com/localqbank/library/RovexPhase787QBankMenuInstrumentedTest.kt"
    qbank_instrumented.write_text("""package com.localqbank.library
import androidx.test.core.app.ActivityScenario
import androidx.test.espresso.Espresso.onView
import androidx.test.espresso.Espresso.pressBack
import androidx.test.espresso.action.ViewActions.click
import androidx.test.espresso.assertion.ViewAssertions.matches
import androidx.test.espresso.matcher.ViewMatchers.isDisplayed
import androidx.test.espresso.matcher.ViewMatchers.withText
import androidx.test.ext.junit.runners.AndroidJUnit4
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class RovexPhase787QBankMenuInstrumentedTest {
 @Test fun oneAccessibleMenuOpensAllThreeWorkingDestinations() {
  ActivityScenario.launch(ExamQBankDistributionActivity::class.java).use { scenario ->
   scenario.onActivity { activity ->
    val menu=activity.window.decorView.findViewWithTag<android.widget.TextView>("rovex_browse_filters_selector")
    assertNotNull("unified QBank menu must exist",menu)
    assertTrue("unified QBank menu must be clickable",menu!!.isClickable)
    assertTrue("unified QBank menu must be focusable",menu.isFocusable)
    assertTrue("unified QBank menu must meet 48dp target",menu.minimumHeight >= (48*activity.resources.displayMetrics.density).toInt())
    menu.performClick()
   }
   onView(withText("QBank explorer")).check(matches(isDisplayed()))
   onView(withText("Choose exam")).perform(click())
   onView(withText("Choose exam")).check(matches(isDisplayed()))
   pressBack()
   scenario.onActivity { activity ->
    activity.window.decorView.findViewWithTag<android.widget.TextView>("rovex_browse_filters_selector")!!.performClick()
   }
   onView(withText("Question availability")).perform(click())
   onView(withText("Show question sets")).check(matches(isDisplayed()))
   pressBack()
   scenario.onActivity { activity ->
    activity.window.decorView.findViewWithTag<android.widget.TextView>("rovex_browse_filters_selector")!!.performClick()
   }
   onView(withText("Browse by subject / topic")).perform(click())
   onView(withText("Browse QBank by")).check(matches(isDisplayed()))
  }
 }
}
""",encoding="utf-8")

    flash_instrumented = root / "app/src/androidTest/java/com/localqbank/library/RovexPhase787FlashcardNavigationInstrumentedTest.kt"
    flash_instrumented.write_text("""package com.localqbank.library
import android.content.Intent
import android.widget.HorizontalScrollView
import android.widget.LinearLayout
import android.widget.TextView
import androidx.test.core.app.ActivityScenario
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class RovexPhase787FlashcardNavigationInstrumentedTest {
 @Test fun horizontalDeckFiltersAreVisibleAccessibleAndActuallySelectable() {
  val context=InstrumentationRegistry.getInstrumentation().targetContext
  ActivityScenario.launch<FlashcardActivity>(Intent(context,FlashcardActivity::class.java)).use { scenario ->
   scenario.onActivity { activity ->
    val rail=activity.window.decorView.findViewWithTag<HorizontalScrollView>("rovex_flashcard_horizontal_deck_navigation")
    assertNotNull("horizontal deck filter rail must be attached",rail)
    assertEquals("HorizontalScrollView must contain exactly one scrolling child",1,rail!!.childCount)
    val row=rail.getChildAt(0) as? LinearLayout
    assertNotNull("scrolling child must be the horizontal filter row",row)
    assertEquals(3,row!!.childCount)
    val keys=listOf("ALL","MANUAL","IMPORTED")
    keys.forEachIndexed { index,key ->
     val chip=row.getChildAt(index) as TextView
     assertEquals("rovex_flashcard_filter_"+key,chip.tag)
     assertTrue("$key filter must be visible",chip.isShown)
     assertTrue("$key filter must be clickable",chip.isClickable)
     assertTrue("$key filter must be keyboard/TalkBack focusable",chip.isFocusable)
     assertTrue("$key filter must have a descriptive accessibility label",!chip.contentDescription.isNullOrBlank())
     assertTrue("$key filter touch target must be at least 48dp",chip.minimumHeight >= (48*activity.resources.displayMetrics.density).toInt())
     assertTrue("filter child must have fixed nonzero width inside horizontal scrolling row",chip.layoutParams.width > 0)
    }
    val all=row.getChildAt(0) as TextView
    val manual=row.getChildAt(1) as TextView
    assertTrue("ALL is selected initially",all.isSelected)
    manual.performClick()
    assertTrue("MANUAL becomes selected after a real click",manual.isSelected)
    assertFalse("ALL is deselected after changing filter",all.isSelected)
   }
  }
 }
}
""",encoding="utf-8")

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
  assertTrue(s.contains("dp(48)"))
  assertTrue(s.contains("Browse and filters."))
  assertFalse(s.contains("private lateinit var examSelector"))
  assertFalse(s.contains("private lateinit var questionFilterSelector"))
  assertFalse(s.contains("private lateinit var browseSelector"))
 }
}
""", encoding="utf-8")
    (tests / "RovexPhase787FlashcardNavigationRegressionTest.kt").write_text("""package com.localqbank.library
import java.io.File
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
class RovexPhase787FlashcardNavigationRegressionTest {
 @Test fun deckNavigationIsHorizontalAndDeckContentKeepsOneVerticalScrollOwner() {
  val s=File("src/main/java/com/localqbank/library/FlashcardActivity.kt").readText()
  assertTrue(s.contains("HorizontalScrollView(this)"))
  assertTrue(s.contains("rovex_flashcard_horizontal_deck_navigation"))
  assertTrue(s.contains("android.widget.FrameLayout.LayoutParams(-2, -2)"))
  assertFalse(s.contains("HorizontalScrollView.LayoutParams"))
  assertTrue(s.contains("isHorizontalScrollBarEnabled = true"))
  assertTrue(s.contains("Deck filters. Scroll horizontally"))
  assertTrue(s.contains("minWidth=dp(112);minHeight=dp(48)"))
  assertTrue(s.contains("LinearLayout.LayoutParams(dp(112),dp(48))"))
  assertFalse(s.contains("LinearLayout.LayoutParams(0,dp(48),1f)"))
  assertTrue(s.contains("chip.isSelected=selected"))
  assertTrue(s.contains("chip.contentDescription=if(selected)"))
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
,
            lambda match: match.group(1) + 'val selected=deckFilter==filter\\n' +
                match.group(1) + 'chip.isSelected=selected\\n' +
                match.group(1) + 'val label=when(filter){"ALL"->"All decks";"MANUAL"->"Created here";else->"Imported"}\\n' +
                match.group(1) + 'chip.contentDescription=if(selected) "$label decks, selected" else "$label decks"',
            flash_source,
            count=1,
            flags=re.MULTILINE
        )
        if count != 1:
            raise SystemExit("Phase 787 selected filter accessibility state: expected one selection-state anchor")
        flash.write_text(flash_source, encoding="utf-8")
    q_source = q.read_text(encoding="utf-8")
    if "browseAndFiltersSelector.minimumHeight = dp(48)" not in q_source:
        q_source = q_source.replace(
            '        root.addView(browseAndFiltersSelector, LinearLayout.LayoutParams(-1, dp(48)).apply {',
            '        browseAndFiltersSelector.minimumHeight = dp(48)\n        root.addView(browseAndFiltersSelector, LinearLayout.LayoutParams(-1, dp(48)).apply {'
        )
        q.write_text(q_source, encoding="utf-8")

    qbank_instrumented = root / "app/src/androidTest/java/com/localqbank/library/RovexPhase787QBankMenuInstrumentedTest.kt"
    qbank_instrumented.write_text("""package com.localqbank.library
import androidx.test.core.app.ActivityScenario
import androidx.test.espresso.Espresso.onView
import androidx.test.espresso.Espresso.pressBack
import androidx.test.espresso.action.ViewActions.click
import androidx.test.espresso.assertion.ViewAssertions.matches
import androidx.test.espresso.matcher.ViewMatchers.isDisplayed
import androidx.test.espresso.matcher.ViewMatchers.withText
import androidx.test.ext.junit.runners.AndroidJUnit4
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class RovexPhase787QBankMenuInstrumentedTest {
 @Test fun oneAccessibleMenuOpensAllThreeWorkingDestinations() {
  ActivityScenario.launch(ExamQBankDistributionActivity::class.java).use { scenario ->
   scenario.onActivity { activity ->
    val menu=activity.window.decorView.findViewWithTag<android.widget.TextView>("rovex_browse_filters_selector")
    assertNotNull("unified QBank menu must exist",menu)
    assertTrue("unified QBank menu must be clickable",menu!!.isClickable)
    assertTrue("unified QBank menu must be focusable",menu.isFocusable)
    assertTrue("unified QBank menu must meet 48dp target",menu.minimumHeight >= (48*activity.resources.displayMetrics.density).toInt())
    menu.performClick()
   }
   onView(withText("QBank explorer")).check(matches(isDisplayed()))
   onView(withText("Choose exam")).perform(click())
   onView(withText("Choose exam")).check(matches(isDisplayed()))
   pressBack()
   scenario.onActivity { activity ->
    activity.window.decorView.findViewWithTag<android.widget.TextView>("rovex_browse_filters_selector")!!.performClick()
   }
   onView(withText("Question availability")).perform(click())
   onView(withText("Show question sets")).check(matches(isDisplayed()))
   pressBack()
   scenario.onActivity { activity ->
    activity.window.decorView.findViewWithTag<android.widget.TextView>("rovex_browse_filters_selector")!!.performClick()
   }
   onView(withText("Browse by subject / topic")).perform(click())
   onView(withText("Browse QBank by")).check(matches(isDisplayed()))
  }
 }
}
""",encoding="utf-8")

    flash_instrumented = root / "app/src/androidTest/java/com/localqbank/library/RovexPhase787FlashcardNavigationInstrumentedTest.kt"
    flash_instrumented.write_text("""package com.localqbank.library
import android.content.Intent
import android.widget.HorizontalScrollView
import android.widget.LinearLayout
import android.widget.TextView
import androidx.test.core.app.ActivityScenario
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class RovexPhase787FlashcardNavigationInstrumentedTest {
 @Test fun horizontalDeckFiltersAreVisibleAccessibleAndActuallySelectable() {
  val context=InstrumentationRegistry.getInstrumentation().targetContext
  ActivityScenario.launch<FlashcardActivity>(Intent(context,FlashcardActivity::class.java)).use { scenario ->
   scenario.onActivity { activity ->
    val rail=activity.window.decorView.findViewWithTag<HorizontalScrollView>("rovex_flashcard_horizontal_deck_navigation")
    assertNotNull("horizontal deck filter rail must be attached",rail)
    assertEquals("HorizontalScrollView must contain exactly one scrolling child",1,rail!!.childCount)
    val row=rail.getChildAt(0) as? LinearLayout
    assertNotNull("scrolling child must be the horizontal filter row",row)
    assertEquals(3,row!!.childCount)
    val keys=listOf("ALL","MANUAL","IMPORTED")
    keys.forEachIndexed { index,key ->
     val chip=row.getChildAt(index) as TextView
     assertEquals("rovex_flashcard_filter_"+key,chip.tag)
     assertTrue("$key filter must be visible",chip.isShown)
     assertTrue("$key filter must be clickable",chip.isClickable)
     assertTrue("$key filter must be keyboard/TalkBack focusable",chip.isFocusable)
     assertTrue("$key filter must have a descriptive accessibility label",!chip.contentDescription.isNullOrBlank())
     assertTrue("$key filter touch target must be at least 48dp",chip.minimumHeight >= (48*activity.resources.displayMetrics.density).toInt())
     assertTrue("filter child must have fixed nonzero width inside horizontal scrolling row",chip.layoutParams.width > 0)
    }
    val all=row.getChildAt(0) as TextView
    val manual=row.getChildAt(1) as TextView
    assertTrue("ALL is selected initially",all.isSelected)
    manual.performClick()
    assertTrue("MANUAL becomes selected after a real click",manual.isSelected)
    assertFalse("ALL is deselected after changing filter",all.isSelected)
   }
  }
 }
}
""",encoding="utf-8")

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
  assertTrue(s.contains("dp(48)"))
  assertTrue(s.contains("Browse and filters."))
  assertFalse(s.contains("private lateinit var examSelector"))
  assertFalse(s.contains("private lateinit var questionFilterSelector"))
  assertFalse(s.contains("private lateinit var browseSelector"))
 }
}
""", encoding="utf-8")
    (tests / "RovexPhase787FlashcardNavigationRegressionTest.kt").write_text("""package com.localqbank.library
import java.io.File
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
class RovexPhase787FlashcardNavigationRegressionTest {
 @Test fun deckNavigationIsHorizontalAndDeckContentKeepsOneVerticalScrollOwner() {
  val s=File("src/main/java/com/localqbank/library/FlashcardActivity.kt").readText()
  assertTrue(s.contains("HorizontalScrollView(this)"))
  assertTrue(s.contains("rovex_flashcard_horizontal_deck_navigation"))
  assertTrue(s.contains("android.widget.FrameLayout.LayoutParams(-2, -2)"))
  assertFalse(s.contains("HorizontalScrollView.LayoutParams"))
  assertTrue(s.contains("isHorizontalScrollBarEnabled = true"))
  assertTrue(s.contains("Deck filters. Scroll horizontally"))
  assertTrue(s.contains("minWidth=dp(112);minHeight=dp(48)"))
  assertTrue(s.contains("LinearLayout.LayoutParams(dp(112),dp(48))"))
  assertFalse(s.contains("LinearLayout.LayoutParams(0,dp(48),1f)"))
  assertTrue(s.contains("chip.isSelected=selected"))
  assertTrue(s.contains("chip.contentDescription=if(selected)"))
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
