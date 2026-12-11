#!/usr/bin/env python3
"""Home dashboard cleanup and Today/flowing-glass redesign: 8.3.739 -> 8.3.740."""
from pathlib import Path
import sys
BASE=Path("app/src/main/java/com/localqbank/library")

def replace(text, old, new, label):
    n=text.count(old)
    if n==0 and new in text: return text
    if n!=1: raise SystemExit(f"FATAL {label}: expected one anchor, found {n}")
    return text.replace(old,new,1)

def patch(root):
    gradle=root/"app/build.gradle.kts"
    g=gradle.read_text()
    hp=root/BASE/"RovexHomeRevolution.kt"
    vp=root/BASE/"RovexClinicalDayHomeVisuals.kt"
    if 'versionCode = 826' in g and 'versionName = "8.3.740"' in g:
        h=hp.read_text(); v=vp.read_text()
        if "RovexFlowingGlassDrawable(a,18f)" in h and "class RovexFlowingGlassDrawable" in v and "rovex_home_clinical_hero" not in h:
            print("PASS: v8.3.740 dashboard transformation already applied"); return
        raise SystemExit("FATAL partial v8.3.740 transformation")
    if 'versionCode = 825' not in g or 'versionName = "8.3.739"' not in g:
        raise SystemExit("FATAL baseline mismatch; expected v8.3.739 / code 825")

    h=hp.read_text()
    a=h.find("        run {\n            val lightTheme = ThemeManager.get(a) == ThemeManager.LIGHT")
    b=h.find('        val search=tv(a,"⌕   Search questions or topics…   ✦",',a)
    if a<0 or b<0 or h.find("        run {\n            val lightTheme = ThemeManager.get(a) == ThemeManager.LIGHT",a+1)>=0:
        raise SystemExit("FATAL Study Cockpit block boundaries")
    h=h[:a]+h[b:]

    h=replace(h,'''        val progressTitle=tv(a,"Today's Progress",13.5f,ThemeManager.text(a),true)
        val progressValue=tv(a,"Loading calibrated progress…",19f,ThemeManager.text(a),true).apply{tag="rovex_home_progress_value"}
        val progressMeta=tv(a,"Using saved answers only",11f,ThemeManager.muted(a),false).apply{tag="rovex_home_progress_meta"}''',
'''        val progressHeading=LinearLayout(a).apply{orientation=LinearLayout.HORIZONTAL;gravity=Gravity.CENTER_VERTICAL;contentDescription="Today's solved question count"}
        progressHeading.addView(tv(a,"Today (",16f,ThemeManager.text(a),true))
        val progressValue=tv(a,"0",20f,Color.rgb(255,72,112),true).apply{
            tag="rovex_home_progress_value"
            setShadowLayer(d(7,a).toFloat(),0f,0f,Color.argb(175,255,54,104))
            contentDescription="0 questions solved today"
        }
        progressHeading.addView(progressValue,LinearLayout.LayoutParams(-2,-2))
        progressHeading.addView(tv(a,")",16f,ThemeManager.text(a),true))
        val progressMeta=tv(a,"Using saved answers only",11f,ThemeManager.muted(a),false).apply{tag="rovex_home_progress_meta"}''',"Today heading/count")

    h=replace(h,'''        val continueButton=tv(a,"▶  Continue QBank",11.5f,ThemeManager.accent(a),true).apply{gravity=Gravity.CENTER;minHeight=d(48,a);background=GradientDrawable().apply{setColor(ThemeManager.elevated(a));cornerRadius=d(17,a).toFloat();setStroke(d(1,a),ThemeManager.accent(a))};setOnClickListener{''',
'''        val continueGlass=RovexFlowingGlassDrawable(a,18f)
        val continueButton=tv(a,"▶  Continue QBank",13f,ThemeManager.text(a),true).apply{
            tag="rovex_home_continue_qbank"
            contentDescription="Continue QBank"
            gravity=Gravity.CENTER
            isFocusable=true
            minHeight=d(48,a)
            setPadding(d(12,a),d(4,a),d(12,a),d(4,a))
            background=continueGlass
            addOnAttachStateChangeListener(object:View.OnAttachStateChangeListener{
                override fun onViewAttachedToWindow(v:View){continueGlass.setVisible(AnimationPolicy.enabled(a),true)}
                override fun onViewDetachedFromWindow(v:View){continueGlass.setVisible(false,false)}
            })
            setOnClickListener{''',"Continue QBank glass CTA")

    h=replace(h,'''        progress.addView(progressTitle);progress.addView(progressValue,LinearLayout.LayoutParams(-1,-2).apply{topMargin=d(2,a)});progress.addView(progressGraph,LinearLayout.LayoutParams(-1,d(80,a)).apply{topMargin=d(5,a)});progress.addView(progressMeta,LinearLayout.LayoutParams(-1,-2).apply{topMargin=d(2,a)});progress.addView(continueButton,LinearLayout.LayoutParams(-1,d(48,a)).apply{topMargin=d(5,a)})''',
'''        progress.addView(progressHeading)
        progress.addView(progressGraph,LinearLayout.LayoutParams(-1,d(80,a)).apply{topMargin=d(7,a)})
        progress.addView(progressMeta,LinearLayout.LayoutParams(-1,-2).apply{topMargin=d(4,a)})
        progress.addView(continueButton,LinearLayout.LayoutParams(-1,d(52,a)).apply{topMargin=d(8,a)})''',"Today card order")

    popup='''        // Continue Learning is intentionally a popup: it keeps Home compact while preserving
        // direct resume access to each imported source.
        val continueLearning = tv(a,"CONTINUE LEARNING  ›",12.5f,ThemeManager.accent(a),true).apply {
            tag = "rovex_home_continue_learning_popup"
            gravity = Gravity.CENTER_VERTICAL
            setPadding(d(14,a),0,d(12,a),0)
            minHeight = d(48,a)
            background = homeInteractiveSurface(a,16f,false)
            contentDescription = "Open Continue Learning popup"
            setOnClickListener { showContinueLearningDialog(a) }
        }
        content.addView(continueLearning,LinearLayout.LayoutParams(-1,d(48,a)).apply{bottomMargin=d(9,a)})

'''
    h=replace(h,popup,"","Continue Learning popup")
    ds=h.find("    private fun showContinueLearningDialog(a:MainActivity) {")
    de=h.find("    private fun refreshDynamic(a:MainActivity,value:TextView,meta:TextView,graph:TodayProgressGraphView,goalText:TextView,goalBar:ProgressBar){",ds)
    if ds<0 or de<0: raise SystemExit("FATAL Continue Learning dialog boundaries")
    h=h[:ds]+h[de:]
    h=replace(h,'                value.text="$today solved today"',
'''                value.text=today.toString()
                value.contentDescription=if(today==1)"1 question solved today" else "$today questions solved today"''',"dynamic solved count")
    ring='''                val ring = a.findViewById<View>(android.R.id.content)?.findViewWithTag<RovexClinicalFocusRingView>("rovex_home_clinical_focus_ring")
                val dailyFraction = daily.takeIf { it > 0 }?.let { today.toFloat() / it.toFloat() }
                ring?.setProgress(today, dailyFraction)
'''
    h=replace(h,ring,"","Study Cockpit ring update")
    for x in ("rovex_home_clinical_hero","TODAY • STUDY COCKPIT","Today's study cockpit",
              "rovex_home_continue_learning_popup","showContinueLearningDialog(a)",'"$today solved today"'):
        if x in h: raise SystemExit("FATAL obsolete Home content remains: "+x)
    for x in ("Today (","rovex_home_continue_qbank","RovexFlowingGlassDrawable(a,18f)",
              "value.text=today.toString()","AppManagers.qbankLoading.loadLatestResumeTarget { target ->",
              'putExtra("resumeLaunch", true)'):
        if x not in h: raise SystemExit("FATAL Home postcondition missing: "+x)
    hp.write_text(h)

    v=vp.read_text()
    marker="/** Compact clinical telemetry ring used only by the Clinical Day Home reference screen. */"
    drawable='''/**
 * Low-cost flowing glass surface for Home's Continue QBank action.
 * Uses the existing glass owner and a bounded shader sweep. No animator, bitmap,
 * blur, worker thread or parallel theme engine is introduced.
 */
class RovexFlowingGlassDrawable(context: android.content.Context, radiusDp: Float) : Drawable() {
    private val density=context.resources.displayMetrics.density
    private val radius=radiusDp*density
    private val base: Drawable = if (RovexSurfaceSettings.isGlassEnabled(context)) {
        RovexVisualSurfaceStyle.glass(context,radiusDp,true)
    } else android.graphics.drawable.GradientDrawable().apply {
        cornerRadius=radius
        setColor(ThemeManager.elevated(context))
    }
    private val sweepPaint=Paint(Paint.ANTI_ALIAS_FLAG)
    private val rimPaint=Paint(Paint.ANTI_ALIAS_FLAG).apply { style=Paint.Style.STROKE; strokeWidth=density }
    private val highlightPaint=Paint(Paint.ANTI_ALIAS_FLAG).apply { style=Paint.Style.STROKE; strokeWidth=density }
    private val rect=RectF()
    private val clip=Path()
    private val matrix=Matrix()
    private val accent=ThemeManager.accent(context)
    private val secondary=ThemeManager.accentSecondary(context)
    private val allowed=AnimationPolicy.enabled(context)
    private var active=false
    private var sweep: LinearGradient?=null
    private var rim: LinearGradient?=null
    private val tick=Runnable { invalidateSelf() }

    override fun onBoundsChange(bounds: android.graphics.Rect) {
        super.onBoundsChange(bounds)
        val w=bounds.width().toFloat().coerceAtLeast(1f)
        val h=bounds.height().toFloat().coerceAtLeast(1f)
        rect.set(bounds.left.toFloat(),bounds.top.toFloat(),bounds.right.toFloat(),bounds.bottom.toFloat())
        sweep=LinearGradient(-w,0f,w,h,intArrayOf(
            Color.TRANSPARENT,
            Color.argb(24,Color.red(accent),Color.green(accent),Color.blue(accent)),
            Color.argb(86,Color.red(secondary),Color.green(secondary),Color.blue(secondary)),
            Color.argb(70,255,104,151),
            Color.TRANSPARENT
        ),floatArrayOf(0f,.28f,.48f,.68f,1f),Shader.TileMode.CLAMP)
        rim=LinearGradient(rect.left,rect.top,rect.right,rect.bottom,intArrayOf(
            Color.argb(210,Color.red(accent),Color.green(accent),Color.blue(accent)),
            Color.argb(150,Color.red(secondary),Color.green(secondary),Color.blue(secondary)),
            Color.argb(175,255,112,154)
        ),null,Shader.TileMode.CLAMP)
    }

    override fun draw(canvas: Canvas) {
        val b=bounds
        if (b.isEmpty()) return
        base.bounds=b
        val save=canvas.save()
        clip.reset()
        clip.addRoundRect(rect,radius,radius,Path.Direction.CW)
        canvas.clipPath(clip)
        base.draw(canvas)
        val shader=sweep
        if (shader!=null) {
            val w=rect.width().coerceAtLeast(1f)
            val travel=if(active && allowed) ((SystemClock.uptimeMillis()%5600L)/5600f) else .34f
            matrix.setTranslate(-w+(travel*2.4f*w),0f)
            shader.setLocalMatrix(matrix)
            sweepPaint.shader=shader
            canvas.drawRect(rect,sweepPaint)
            sweepPaint.shader=null
        }
        rimPaint.shader=rim
        canvas.drawRoundRect(rect,radius,radius,rimPaint)
        rimPaint.shader=null
        highlightPaint.color=Color.argb(92,255,255,255)
        val top=RectF(rect.left+density,rect.top+density,rect.right-density,rect.top+rect.height()*.24f)
        canvas.drawRoundRect(top,radius*.72f,radius*.72f,highlightPaint)
        canvas.restoreToCount(save)
        if(active && allowed && isVisible() && getCallback()!=null) {
            scheduleSelf(tick,SystemClock.uptimeMillis()+72L)
        }
    }

    override fun setVisible(visible:Boolean,restart:Boolean):Boolean {
        active=visible && allowed
        if(!active) unscheduleSelf(tick)
        invalidateSelf()
        return super.setVisible(visible,restart)
    }
    override fun jumpToCurrentState() {
        active=false
        unscheduleSelf(tick)
        super.jumpToCurrentState()
    }
    override fun setAlpha(alpha:Int) {
        sweepPaint.alpha=alpha; rimPaint.alpha=alpha; highlightPaint.alpha=alpha; base.setAlpha(alpha)
    }
    override fun setColorFilter(filter:android.graphics.ColorFilter?) {
        sweepPaint.colorFilter=filter; rimPaint.colorFilter=filter; highlightPaint.colorFilter=filter; base.setColorFilter(filter)
    }
    override fun getOpacity():Int=android.graphics.PixelFormat.TRANSLUCENT
}

'''
    if v.count(marker)!=1: raise SystemExit("FATAL visual insertion marker")
    if "class RovexFlowingGlassDrawable" not in v:
        v=v.replace(marker,drawable+marker,1)
        vp.write_text(v)

    prod=root/"app/src/test/java/com/localqbank/library/RovexHomeProductivityUiContractTest.kt"
    t=prod.read_text()
    old='''    @Test fun studyCockpitHeroIsThemeAdaptiveAndBenLauncherIsNotDuplicatedOnHome() {
        val home = source("RovexHomeRevolution.kt")
        assertTrue(home.contains("val lightTheme = ThemeManager.get(a) == ThemeManager.LIGHT"))
        assertTrue(home.contains("RovexVisualSurfaceStyle.glass(a,20f,true)"))
        assertTrue(home.contains("Today's study cockpit"))
        assertFalse(home.contains("BEN • STUDY INTELLIGENCE"))
        assertFalse(home.contains("rovex_home_ben_prompt"))
        assertFalse(home.contains("if (ThemeManager.get(a) == ThemeManager.LIGHT) {\\n            val hero"))
    }

    @Test fun resumeLearningPrecedesModuleGridAndSecondaryCardsFollowIt() {
        val home = source("RovexHomeRevolution.kt")
        val resume = home.indexOf("showContinueLearningDialog(a)")
        val grid = home.indexOf("val grid=GridLayout(a)")
        val online = home.indexOf("content.addView(withMotionSurface(online")
        val quote = home.indexOf("content.addView(withMotionSurface(quote")
        assertTrue(resume >= 0 && grid > resume)
        assertTrue(home.contains("rovex_home_continue_learning_popup"))
        assertTrue(home.contains("AlertDialog.Builder(a).setTitle(\\"Continue Learning\\")"))
        assertTrue(online > grid && quote > online)
    }'''
    new='''    @Test fun studyCockpitIsRemovedFromEveryThemeAndBenLauncherIsNotDuplicatedOnHome() {
        val home = source("RovexHomeRevolution.kt")
        assertFalse(home.contains("rovex_home_clinical_hero"))
        assertFalse(home.contains("TODAY • STUDY COCKPIT"))
        assertFalse(home.contains("Today's study cockpit"))
        assertFalse(home.contains("RovexClinicalFocusRingView(a)"))
        assertFalse(home.contains("BEN • STUDY INTELLIGENCE"))
        assertFalse(home.contains("rovex_home_ben_prompt"))
    }

    @Test fun todayProgressOwnsContinueQBankAndSecondaryCardsFollowModuleGrid() {
        val home = source("RovexHomeRevolution.kt")
        val progress = home.indexOf("val progress=LinearLayout(a)")
        val graph = home.indexOf("val progressGraph=TodayProgressGraphView(a)")
        val action = home.indexOf("val continueButton=tv(a,\\"▶  Continue QBank\\"")
        val grid = home.indexOf("val grid=GridLayout(a)")
        val online = home.indexOf("content.addView(withMotionSurface(online")
        val quote = home.indexOf("content.addView(withMotionSurface(quote")
        assertTrue(progress >= 0 && graph > progress && action > graph && grid > action)
        assertFalse(home.contains("rovex_home_continue_learning_popup"))
        assertFalse(home.contains("showContinueLearningDialog(a)"))
        assertFalse(home.contains("AlertDialog.Builder(a).setTitle(\\"Continue Learning\\")"))
        assertTrue(online > grid && quote > online)
    }

    @Test fun todayCountIsInlineAndGlowingWithoutSolvedTodayHeadline() {
        val home = source("RovexHomeRevolution.kt")
        assertTrue(home.contains("Today ("))
        assertTrue(home.contains("Color.rgb(255,72,112)"))
        assertTrue(home.contains("setShadowLayer(d(7,a).toFloat()"))
        assertTrue(home.contains("value.text=today.toString()"))
        assertFalse(home.contains("\\"\\$today solved today\\""))
        assertTrue(home.contains("rovex_home_progress_meta"))
    }'''
    if t.count(old)!=1: raise SystemExit("FATAL productivity test anchor")
    prod.write_text(t.replace(old,new,1))

    repair=root/"app/src/test/java/com/localqbank/library/RovexHomeVisualRepairContractTest.kt"
    rt=repair.read_text()
    old='''    @Test fun continueLearningUsesDialogAndNoInlineHorizontalDeckStrip() {
        val home=source("RovexHomeRevolution.kt")
        assertTrue(home.contains("rovex_home_continue_learning_popup"))
        assertTrue(home.contains("showContinueLearningDialog(a)"))
        assertFalse(home.contains("RovexHomeContinueRow"))
        assertFalse(home.contains("private fun refreshContinue"))
    }'''
    new='''    @Test fun continueQBankUsesLifecycleAwareFlowingGlassAndNoContinueLearningPopup() {
        val home=source("RovexHomeRevolution.kt")
        val visual=source("RovexClinicalDayHomeVisuals.kt")
        assertTrue(home.contains("RovexFlowingGlassDrawable(a,18f)"))
        assertTrue(home.contains("rovex_home_continue_qbank"))
        assertTrue(home.contains("continueGlass.setVisible(false,false)"))
        assertFalse(home.contains("rovex_home_continue_learning_popup"))
        assertFalse(home.contains("showContinueLearningDialog(a)"))
        assertFalse(home.contains("private fun showContinueLearningDialog"))
        assertTrue(visual.contains("class RovexFlowingGlassDrawable"))
        assertTrue(visual.contains("scheduleSelf(tick"))
        assertTrue(visual.contains("AnimationPolicy.enabled(context)"))
        assertFalse(home.contains("RovexHomeContinueRow"))
        assertFalse(home.contains("private fun refreshContinue"))
    }'''
    if rt.count(old)!=1: raise SystemExit("FATAL visual repair test anchor")
    repair.write_text(rt.replace(old,new,1))

    android=root/"app/src/androidTest/java/com/localqbank/library/RovexHomeNoDuplicateSurfaceRegressionTest.kt"
    at=android.read_text()
    old='''                check(countTag(content, "rovex_home_clinical_hero") == 1) { "Study Cockpit hero was duplicated" }'''
    new='''                check(countTag(content, "rovex_home_clinical_hero") == 0) { "Study Cockpit must be absent in every theme" }
                check(countTag(content, "rovex_home_continue_qbank") == 1) { "Continue QBank action is missing or duplicated" }
                check(countTag(content, "rovex_home_continue_learning_popup") == 0) { "Obsolete Continue Learning popup remains on Home" }'''
    if at.count(old)!=1: raise SystemExit("FATAL instrumentation contract anchor")
    android.write_text(at.replace(old,new,1))

    if g.count('versionCode = 825')!=1 or g.count('versionName = "8.3.739"')!=1:
        raise SystemExit("FATAL Gradle version anchor")
    gradle.write_text(g.replace('versionCode = 825','versionCode = 826',1).replace('versionName = "8.3.739"','versionName = "8.3.740"',1))
    phase=root/"app/src/test/java/com/localqbank/library/RovexPhase22HomeAndStudyToolsContractTest.kt"
    p=phase.read_text()
    if p.count('versionCode = 825')!=1 or p.count('versionName = \\"8.3.739\\"')!=1:
        raise SystemExit("FATAL Phase22 version contract anchor")
    phase.write_text(p.replace('versionCode = 825','versionCode = 826',1).replace('versionName = \\"8.3.739\\"','versionName = \\"8.3.740\\"',1))
    print("PASS: cockpit removed; Today count inline/glowing; Continue QBank glass CTA; v8.3.740")

if __name__=="__main__":
    if len(sys.argv)!=2: raise SystemExit("usage: overlay.py PROJECT_DIR")
    patch(Path(sys.argv[1]).resolve())
