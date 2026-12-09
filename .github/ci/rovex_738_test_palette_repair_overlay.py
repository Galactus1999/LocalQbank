#!/usr/bin/env python3
"""Pinned v8.3.735 CI source/test contract repair; exact anchors, fail closed."""
from pathlib import Path
import sys

def once(text, old, new, label):
    n=text.count(old)
    if n==0 and new in text: return text
    if n!=1: raise SystemExit(f"FATAL: {label}: expected one anchor, found {n}")
    return text.replace(old,new,1)

def patch(project):
    base=project/"app/src/main/java/com/localqbank/library"
    tests=project/"app/src/test/java/com/localqbank/library"
    f=base/"RovexPremiumPalette.kt"
    s=f.read_text()
    if "private fun rgb(" not in s:
        s=once(s,'    const val PANDORA = "pandora"\n','''    const val PANDORA = "pandora"

    // Pure ARGB packing keeps palette factories testable on the host JVM.
    // Android framework color factories throw from AGP's mockable android.jar.
    private fun rgb(red: Int, green: Int, blue: Int): Int =
        (0xFF shl 24) or ((red and 0xFF) shl 16) or ((green and 0xFF) shl 8) or (blue and 0xFF)
''',"palette helper")
    s=s.replace("Color.rgb(","rgb(")
    if "Color.rgb(" in s or s.count("private fun rgb(")!=1: raise SystemExit("FATAL: palette postcondition")
    f.write_text(s)

    def edit(name, transform):
        p=tests/name
        if not p.is_file(): raise SystemExit(f"FATAL: missing test {p}")
        p.write_text(transform(p.read_text()))

    def ben(t):
        old='''    @Test fun cockpitPanelRoutesUserPromptIntoExistingBenActivity() {
        val home = source("java/com/localqbank/library/RovexHomeRevolution.kt")
        val ren = source("java/com/localqbank/library/RenActivity.kt")
        assertTrue(home.contains("rovex_home_ben_study_panel"))
        assertTrue(home.contains("putExtra(\\"ben_study_prompt\\",query)"))
        assertTrue(ren.contains("getStringExtra(\\"ben_study_prompt\\")"))
        assertTrue(ren.contains("override fun onNewIntent(intent: Intent)"))
    }'''
        new='''    @Test fun homeDoesNotReintroduceRedundantBenPanelAndBenActivityKeepsPromptDelivery() {
        val home = source("java/com/localqbank/library/RovexHomeRevolution.kt")
        val ren = source("java/com/localqbank/library/RenActivity.kt")
        // The Home Ben study card was deliberately removed; Ben remains available elsewhere.
        assertTrue(!home.contains("rovex_home_ben_study_panel"))
        assertTrue(!home.contains("benPanel"))
        assertTrue(ren.contains("getStringExtra(\\"ben_study_prompt\\")"))
        assertTrue(ren.contains("override fun onNewIntent(intent: Intent)"))
    }'''
        return once(t,old,new,"Ben Home contract")

    def access(t):
        # The v8.3.735 archive still contains the original Ben-panel contract.
        # A previous overlay revision expected an intermediate test body that
        # was never present in the pinned archive. Accept only the two exact,
        # reviewed legacy bodies; never fuzzy-match or silently weaken a test.
        legacy_archive = r'''    @Test fun primaryStudyActionsPrecedeBenAndRemainEasyToTap() {
        val home = source("RovexHomeRevolution.kt")
        val progress = home.indexOf("tag=\\"rovex_home_today_progress\\"")
        val features = home.indexOf("val grid=GridLayout(a)")
        val quick = home.indexOf("content.addView(tv(a,\\"Quick Access\\"")
        val ben = home.indexOf("content.addView(withMotionSurface(benPanel")
        assertTrue(progress >= 0 && features > progress && quick > features && ben > quick)
        assertTrue(home.contains("benActions.addView(benAction(\\"ASK BEN\\",\\"__INPUT__\\",true),LinearLayout.LayoutParams(0,d(48,a)"))
        assertTrue(home.contains("minHeight = d(48,a)"))
        assertTrue(home.contains("minimumHeight=d(48,a)"))
        assertTrue(home.contains("LinearLayout.LayoutParams(-1,d(48,a))"))
    }'''
        legacy_intermediate = r'''    @Test fun primaryStudyActionsPrecedeBenAndRemainEasyToTap() {
        val home = source("RovexHomeRevolution.kt")
        val progress = home.indexOf("tag=\\"rovex_home_today_progress\\"")
        val features = home.indexOf("val grid=GridLayout(a)")
        val quick = home.indexOf("content.addView(tv(a,\\"Quick Access\\"")
        // Home intentionally has no duplicate Ben panel; keep primary study actions ordered.
        assertTrue(progress >= 0 && features > progress && quick > features)
        assertFalse(home.contains("benPanel"))
        assertTrue(home.contains("benActions.addView(benAction(\\"ASK BEN\\",\\"__INPUT__\\",true),LinearLayout.LayoutParams(0,d(48,a)"))
        assertTrue(home.contains("minHeight = d(48,a)"))
        assertTrue(home.contains("minimumHeight=d(48,a)"))
        assertTrue(home.contains("LinearLayout.LayoutParams(-1,d(48,a))"))
    }'''
        new = r'''    @Test fun primaryStudyActionsPrecedeQuickAccessAndRemainEasyToTap() {
        val home = source("RovexHomeRevolution.kt")
        val progress = home.indexOf("tag=\\"rovex_home_today_progress\\"")
        val features = home.indexOf("val grid=GridLayout(a)")
        val qbankActions = home.indexOf("val qbankActions = LinearLayout(a)")
        val quick = home.indexOf("sectionDivider(a,\\"QUICK ACCESS\\")")
        assertTrue(progress >= 0 && features > progress && qbankActions > features && quick > qbankActions)
        assertFalse(home.contains("benPanel"))
        // Assert touch targets that actually exist in this Home implementation.
        assertTrue(home.contains("minHeight = d(48,a)"))
        assertTrue(home.contains("minimumHeight=d(48,a)"))
        assertTrue(home.contains("LinearLayout.LayoutParams(-1,d(48,a))"))
        assertTrue(home.contains("LinearLayout.LayoutParams(-1,d(72,a))"))
    }'''
        repaired_count = t.count(new)
        if repaired_count == 1:
            return t
        if repaired_count > 1:
            raise SystemExit(f"FATAL: Home primary-action contract: expected one repaired contract, found {repaired_count}")
        matches = [(old, t.count(old)) for old in (legacy_archive, legacy_intermediate)]
        total = sum(count for _, count in matches)
        if total != 1:
            raise SystemExit(f"FATAL: Home primary-action contract: expected one reviewed legacy anchor or one repaired contract, found {total}")
        old = next(old for old, count in matches if count == 1)
        return t.replace(old, new, 1)

    def glass(t):
        return once(t,'        assertTrue(engine.contains("RovexVisualSurfaceStyle.interactiveGlass(a,18f,true)"))\n        assertTrue(engine.contains("RovexVisualSurfaceStyle.interactiveGlass(a,18f,false)"))','        assertTrue(engine.contains("RovexVisualSurfaceStyle.interactiveGlass(a,if(pixel)30f else 18f,true)"))\n        assertTrue(engine.contains("RovexVisualSurfaceStyle.interactiveGlass(a,18f,false)"))',"glass engine")

    def version(t):
        t=once(t,'assertTrue(gradle.contains("versionCode = 819"))','assertTrue(gradle.contains("versionCode = 821"))',"versionCode")
        return once(t,'assertTrue(gradle.contains("versionName = \\"8.3.733\\""))','assertTrue(gradle.contains("versionName = \\"8.3.735\\""))',"versionName")

    edit("BenStudyCockpitAndMultiHopRegressionTest.kt",ben)
    edit("RovexCompactGlassAccessibilityContractTest.kt",access)
    edit("RovexLivingGlassRegressionSourceTest.kt",glass)
    edit("RovexPhase22HomeAndStudyToolsContractTest.kt",version)
    home=(base/"RovexHomeRevolution.kt").read_text()
    ren=(base/"RenActivity.kt").read_text()
    engine=(base/"RovexThemeEngine.kt").read_text()
    gradle=(project/"app/build.gradle.kts").read_text()
    if "benPanel" in home or "rovex_home_ben_study_panel" in home: raise SystemExit("FATAL: unexpected Home Ben panel")
    if 'getStringExtra("ben_study_prompt")' not in ren: raise SystemExit("FATAL: Ben prompt handling missing")
    if "interactiveGlass(a,if(pixel)30f else 18f,true)" not in engine: raise SystemExit("FATAL: theme-engine glass contract missing")
    if "versionCode = 821" not in gradle or 'versionName = "8.3.735"' not in gradle: raise SystemExit("FATAL: source version mismatch")
    if "Color.rgb(" in f.read_text(): raise SystemExit("FATAL: Android Color.rgb remains in palette factories")
    print("PASS: v8.3.735 tests aligned; palette factories are host-JVM deterministic")

if __name__=="__main__":
    if len(sys.argv)!=2: raise SystemExit("usage: rovex_738_test_palette_repair_overlay.py PROJECT_DIR")
    patch(Path(sys.argv[1]))
