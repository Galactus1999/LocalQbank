#!/usr/bin/env python3
"""Move Continue QBank from the Today card to the former bottom Continue Learning slot."""
from pathlib import Path
import sys

HOME=Path("app/src/main/java/com/localqbank/library/RovexHomeRevolution.kt")
TEST=Path("app/src/androidTest/java/com/localqbank/library/RovexHomeCompactGeometryRegressionTest.kt")

def once(source, old, new, label):
    count=source.count(old)
    if count==0 and new in source:
        return source
    if count!=1:
        raise SystemExit(f"ROVEX_751_{label}_ANCHOR_COUNT_{count}")
    return source.replace(old,new,1)

def patch(root: Path):
    home=root/HOME
    text=home.read_text(encoding="utf-8")
    if "ROVEX_751_CONTINUE_QBANK_BOTTOM" in text:
        final=text
    else:
        text=once(
            text,
            '        progress.addView(continueButton,LinearLayout.LayoutParams(-1,d(52,a)).apply{topMargin=d(8,a)})\n',
            '',
            "TODAY_CARD_CTA"
        )
        anchor='        content.addView(withMotionSurface(quote,a,"daily-motivation",18f),LinearLayout.LayoutParams(-1,-2).apply{bottomMargin=d(9,a)})\n'
        final=once(
            text,
            anchor,
            anchor+
            '\n        // ROVEX_751_CONTINUE_QBANK_BOTTOM: replaces the former Continue Learning footer.\n'
            '        content.addView(continueButton,LinearLayout.LayoutParams(-1,d(52,a)).apply{bottomMargin=d(14,a)})\n',
            "BOTTOM_FOOTER"
        )
    if 'progress.addView(continueButton' in final:
        raise SystemExit("ROVEX_751_CTA_STILL_INSIDE_TODAY_CARD")
    if final.count('content.addView(continueButton,')!=1:
        raise SystemExit("ROVEX_751_BOTTOM_CTA_COUNT_INVALID")
    if final.indexOf if False else False: pass
    if final.index('content.addView(withMotionSurface(quote') > final.index('content.addView(continueButton,'):
        raise SystemExit("ROVEX_751_CTA_NOT_AFTER_DAILY_MOTIVATION")
    home.write_text(final,encoding="utf-8")

    test=root/TEST
    source=test.read_text(encoding="utf-8")
    source=once(
        source,
        '                    assertHeight("rovex_home_clinical_hero", 96f)\n',
        '                    check(root.findViewWithTag<View>("rovex_home_clinical_hero") == null) {\n'
        '                        "Study Cockpit hero must be absent in every theme"\n'
        '                    }\n',
        "COCKPIT_GEOMETRY"
    )
    old='''    @Test
    fun obsoleteBenLauncherIsAbsentAndContinueLearningIsAnExplicitPopup() {
        val instrumentation = InstrumentationRegistry.getInstrumentation()
        val context = instrumentation.targetContext
        ActivityScenario.launch<MainActivity>(Intent(context, MainActivity::class.java)).use { scenario ->
            instrumentation.waitForIdleSync()
            scenario.onActivity { activity ->
                val root = activity.findViewById<ViewGroup>(R.id.dashboardRoot)
                    ?: error("Home dashboard root missing")
                check(root.findViewWithTag<View>("rovex_home_ben_study_panel") == null) {
                    "Obsolete BEN Study Intelligence launcher must not appear on Home"
                }
                check(root.findViewWithTag<View>("rovex_home_ben_prompt") == null) {
                    "Obsolete inline Ben prompt must not appear on Home"
                }
                val popup = root.findViewWithTag<View>("rovex_home_continue_learning_popup")
                    ?: error("Continue Learning popup entry point missing")
                check(popup.isClickable) { "Continue Learning popup entry point is not clickable" }
                val graph = root.findViewWithTag<View>("rovex_home_progress_graph")
                    ?: error("Home progress graph missing")
                check(graph.measuredHeight / activity.resources.displayMetrics.density <= 80f) {
                    "Home progress graph exceeded compact height budget"
                }
            }
        }
    }'''
    new='''    @Test
    fun obsoleteBenLauncherAndStudyCockpitAreAbsentAndContinueQBankIsAtBottom() {
        val instrumentation = InstrumentationRegistry.getInstrumentation()
        val context = instrumentation.targetContext
        ActivityScenario.launch<MainActivity>(Intent(context, MainActivity::class.java)).use { scenario ->
            instrumentation.waitForIdleSync()
            scenario.onActivity { activity ->
                val root = activity.findViewById<ViewGroup>(R.id.dashboardRoot)
                    ?: error("Home dashboard root missing")
                check(root.findViewWithTag<View>("rovex_home_ben_study_panel") == null) {
                    "Obsolete BEN Study Intelligence launcher must not appear on Home"
                }
                check(root.findViewWithTag<View>("rovex_home_ben_prompt") == null) {
                    "Obsolete inline Ben prompt must not appear on Home"
                }
                check(root.findViewWithTag<View>("rovex_home_clinical_hero") == null) {
                    "Study Cockpit must be absent from every theme"
                }
                check(root.findViewWithTag<View>("rovex_home_continue_learning_popup") == null) {
                    "Obsolete Continue Learning entry point remains"
                }
                val action = root.findViewWithTag<View>("rovex_home_continue_qbank")
                    ?: error("Continue QBank bottom action missing")
                check(action.isClickable) { "Continue QBank bottom action is not clickable" }
                val quote = root.findViewWithTag<View>("rovex_home_daily_quote")
                    ?: error("Daily motivation surface missing")
                val quoteLocation = IntArray(2)
                val actionLocation = IntArray(2)
                quote.getLocationOnScreen(quoteLocation)
                action.getLocationOnScreen(actionLocation)
                check(actionLocation[1] >= quoteLocation[1] + quote.height) {
                    "Continue QBank must appear below daily motivation at the bottom of Home"
                }
                val graph = root.findViewWithTag<View>("rovex_home_progress_graph")
                    ?: error("Home progress graph missing")
                check(graph.measuredHeight / activity.resources.displayMetrics.density <= 80f) {
                    "Home progress graph exceeded compact height budget"
                }
            }
        }
    }'''
    source=once(source,old,new,"STALE_INSTRUMENTATION_CONTRACT")
    test.write_text(source,encoding="utf-8")
    print("PASS: Continue QBank moved to Home footer; stale Study Cockpit/Continue Learning instrumentation contracts corrected")

if __name__=="__main__":
    if len(sys.argv)!=2:
        raise SystemExit("usage: rovex_751_home_continue_qbank_footer_overlay.py PROJECT_DIR")
    patch(Path(sys.argv[1]).resolve())
