#!/usr/bin/env python3
"""Phase 768: make app-level swipes cancel child touch streams and protect quiz/card input."""
from pathlib import Path
import sys


def replace_once(path: Path, old: str, new: str, label: str) -> None:
    text = path.read_text(encoding="utf-8")
    if new and new in text:
        return
    if not old:
        raise SystemExit(f"Phase 768 {label}: empty source anchor")
    count = text.count(old)
    if count == 0 and not new:
        return
    if count != 1:
        raise SystemExit(f"Phase 768 {label}: expected exactly one anchor, found {count}")
    path.write_text(text.replace(old, new, 1), encoding="utf-8")


def replace_whole(path: Path, old: str, new: str, label: str) -> None:
    text = path.read_text(encoding="utf-8")
    if text == new:
        return
    if text != old:
        raise SystemExit(f"Phase 768 {label}: source differs from the audited baseline")
    path.write_text(new, encoding="utf-8")


def replace_exact_count(path: Path, old: str, new: str, expected: int, label: str) -> None:
    text = path.read_text(encoding="utf-8")
    if text.count(new) == expected:
        return
    count = text.count(old)
    if count != expected:
        raise SystemExit(f"Phase 768 {label}: expected {expected} baseline anchors, found {count}")
    path.write_text(text.replace(old, new), encoding="utf-8")



def replace_kotlin_test_method(path: Path, signature: str, method: str, label: str) -> None:
    source = path.read_text(encoding="utf-8")
    if source.count(signature) != 1:
        raise SystemExit(f"Phase 768 {label}: expected exactly one method, found {source.count(signature)}")
    start = source.index(signature)
    end = source.find("\n    @Test", start + len(signature))
    if end < 0:
        end = source.rfind("\n}")
    if end <= start:
        raise SystemExit(f"Phase 768 {label}: invalid method boundary")
    updated = source[:start] + method + source[end:]
    if updated != source:
        path.write_text(updated, encoding="utf-8")


def patch_pixel_gone_palette(root: Path) -> None:
    """Reassert the final G-ONE palette after every earlier source overlay."""
    base = root / "app/src/main/java/com/localqbank/library"
    tests = root / "app/src/test/java/com/localqbank/library"
    surface_path = base / "RovexVisualSurfaceStyle.kt"
    source = surface_path.read_text(encoding="utf-8")
    start_marker = "    fun dashboardAccent(context: Context, variant: Int): Int {"
    end_marker = "    private fun dashboardPanel(context: Context, radiusDp: Float, variant: Int, feature: Boolean): Drawable {"
    if source.count(start_marker) != 1 or source.count(end_marker) != 1:
        raise SystemExit("Phase 768 G-ONE palette: dashboardAccent boundaries are missing or ambiguous")
    start = source.index(start_marker)
    end = source.index(end_marker, start)
    if end <= start:
        raise SystemExit("Phase 768 G-ONE palette: invalid dashboardAccent function range")

    function = """    /** G-ONE Pixel dashboard accents; non-Pixel themes retain their established palette. */
    fun dashboardAccent(context: Context, variant: Int): Int {
        // ROVEX_GONE_PIXEL_CYAN_VIOLET_LIME_PALETTE_V768
        val pixelAccentPalette = intArrayOf(
            Color.rgb(0,217,245),   // electric cyan
            Color.rgb(190,107,255), // vivid violet
            Color.rgb(125,255,101), // electric lime
            Color.rgb(166,247,255)  // pale cyan
        )
        val index = ((variant % pixelAccentPalette.size) + pixelAccentPalette.size) % pixelAccentPalette.size
        if (ThemeManager.get(context) == ThemeManager.PIXEL) return pixelAccentPalette[index]
        val accents = intArrayOf(
            Color.rgb(72, 132, 255), Color.rgb(20, 178, 164), Color.rgb(255, 112, 132),
            Color.rgb(160, 122, 245), Color.rgb(111, 190, 112), Color.rgb(255, 180, 66)
        )
        return accents[((variant % accents.size) + accents.size) % accents.size]
    }

"""
    if "ROVEX_GONE_PIXEL_CYAN_VIOLET_LIME_PALETTE_V768" not in source[start:end]:
        source = source[:start] + function + source[end:]
        surface_path.write_text(source, encoding="utf-8")

    # Fail closed on the final production input, including the non-Pixel fallback.
    source = surface_path.read_text(encoding="utf-8")
    start = source.index(start_marker)
    end = source.index(end_marker, start)
    accent = source[start:end]
    for value in ("Color.rgb(0,217,245)", "Color.rgb(190,107,255)", "Color.rgb(125,255,101)", "Color.rgb(166,247,255)"):
        if accent.count(value) != 1:
            raise SystemExit(f"Phase 768 G-ONE palette: expected exactly one {value}")
    for value in ("Color.rgb(255,23,23)", "Color.rgb(255,233,0)", "Color.rgb(255,104,0)", "Color.rgb(0,191,255)"):
        if value in accent:
            raise SystemExit(f"Phase 768 G-ONE palette: stale legacy accent remains: {value}")
    if any(value in accent for value in (
        "Color.rgb(52, 112, 255)", "Color.rgb(157, 76, 255)", "Color.rgb(176, 224, 52)",
        "Color.rgb(0, 183, 255)", "Color.rgb(255, 74, 213)"
    )):
        raise SystemExit("Phase 768 G-ONE palette: stale eight-colour Pixel wheel remains")
    if "if (ThemeManager.get(context) == ThemeManager.PIXEL) return pixelAccentPalette[index]" not in accent:
        raise SystemExit("Phase 768 G-ONE palette: Pixel-only routing is missing")
    if "val accents = intArrayOf(" not in accent or "return accents[" not in accent:
        raise SystemExit("Phase 768 G-ONE palette: non-Pixel fallback route is missing")
    for value in (
        "Color.rgb(72, 132, 255)", "Color.rgb(20, 178, 164)", "Color.rgb(255, 112, 132)",
        "Color.rgb(160, 122, 245)", "Color.rgb(111, 190, 112)", "Color.rgb(255, 180, 66)"
    ):
        if value not in accent:
            raise SystemExit(f"Phase 768 G-ONE palette: non-Pixel fallback colour missing: {value}")

    gone_test = tests / "RovexGonePixelCubeThemeRegressionTest.kt"
    gone_signature = "    @Test fun pixelPanelsDoNotCycleThroughRainbowColours(){"
    gone_method = """    @Test fun pixelPanelsDoNotCycleThroughRainbowColours(){
        val surfaces=source("RovexVisualSurfaceStyle.kt")
        assertTrue(surfaces.contains("val pixelAccentPalette"))
        val palette=surfaces.substringAfter("val pixelAccentPalette").substringBefore("val index")
        listOf("Color.rgb(0,217,245)", "Color.rgb(190,107,255)", "Color.rgb(125,255,101)", "Color.rgb(166,247,255)").forEach { assertTrue(palette.contains(it)) }
        listOf("Color.rgb(255,23,23)", "Color.rgb(255,233,0)", "Color.rgb(255,104,0)", "Color.rgb(0,191,255)").forEach { assertFalse(palette.contains(it)) }
        assertFalse(palette.contains("Color.rgb(52, 112, 255)"))
        assertFalse(palette.contains("Color.rgb(157, 76, 255)"))
        assertFalse(palette.contains("Color.rgb(176, 224, 52)"))
    }"""
    if not gone_test.is_file():
        raise SystemExit("Phase 768 G-ONE palette: cube regression test is missing")
    replace_kotlin_test_method(gone_test, gone_signature, gone_method, "G-ONE cube palette test")

    intensity_test = tests / "RovexPixelColorIntensityRegressionTest.kt"
    intensity_signature = "    @Test fun PixelDashboardUsesTheFourColourGOneAccentPalette() {"
    intensity_method = """    @Test fun PixelDashboardUsesTheFourColourGOneAccentPalette() {
        val surfaces = source("RovexVisualSurfaceStyle.kt")
        val paletteStart = surfaces.indexOf("val pixelAccentPalette")
        assertTrue("Pixel palette declaration missing", paletteStart >= 0)
        val palette = surfaces.substring(paletteStart).substringBefore("val index")
        listOf("Color.rgb(0,217,245)", "Color.rgb(190,107,255)", "Color.rgb(125,255,101)", "Color.rgb(166,247,255)").forEach {
            assertTrue("Missing G-ONE palette colour: $it", palette.contains(it))
        }
        listOf("Color.rgb(255,23,23)", "Color.rgb(255,233,0)", "Color.rgb(255,104,0)", "Color.rgb(0,191,255)").forEach {
            assertFalse("Legacy G-ONE colour remains: $it", palette.contains(it))
        }
        assertFalse(palette.contains("Color.rgb(52, 112, 255)"))
        assertFalse(palette.contains("Color.rgb(157, 76, 255)"))
        assertFalse(palette.contains("Color.rgb(176, 224, 52)"))
        assertTrue(surfaces.contains("if (ThemeManager.get(context) == ThemeManager.PIXEL) return pixelAccentPalette[index]"))
        assertTrue(surfaces.contains("if (pixel) 132 else 76"))
        assertTrue(surfaces.contains("if (pixel) 96 else 36"))
        val home = surfaces.substringAfter("fun homeFeature(").substringBefore("fun apply(")
        assertTrue(home.contains("dashboardPanel(context, radiusDp, variant, true)"))
        assertFalse(home.contains("return pixelSurface(context, radiusDp, true)"))
    }"""
    if not intensity_test.is_file():
        raise SystemExit("Phase 768 G-ONE palette: Pixel intensity regression test is missing")
    replace_kotlin_test_method(intensity_test, intensity_signature, intensity_method, "Pixel dashboard palette test")
    print("PASS: Phase 768 final G-ONE Pixel palette and regression contracts")

def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("usage: rovex_768_gesture_and_flashcard_loading_overlay.py <project-root>")
    root = Path(sys.argv[1]).resolve()
    base = root / "app/src/main/java/com/localqbank/library"
    tests = root / "app/src/test/java/com/localqbank/library"
    tests.mkdir(parents=True, exist_ok=True)

    # --- Shared section swipe recognizer: record the swipe first; dispatch it only
    # after the host Activity has delivered ACTION_CANCEL to the previous child target.
    detector = base / "RovexSectionSwipeDetector.kt"
    old_detector = '''package com.localqbank.library

import android.content.Context
import android.graphics.Rect
import android.view.*
import android.webkit.WebView
import android.widget.EditText
import android.widget.HorizontalScrollView
import androidx.recyclerview.widget.RecyclerView
import kotlin.math.abs

/** Gesture recognizer for section navigation. It never intercepts the child hierarchy itself. */
class RovexSectionSwipeDetector(private val context: Context, private val onSwipe: (Int) -> Unit) {
    private val density=context.resources.displayMetrics.density
    private val threshold=92f*density
    private var downX=0f
    private var downY=0f
    private var ignored=false
    private var consumed=false

    fun onTouchEvent(ev: MotionEvent): Boolean {
        when(ev.actionMasked){
            MotionEvent.ACTION_DOWN -> {
                downX=ev.x; downY=ev.y; consumed=false
                ignored=isHorizontalGestureExcluded(context, ev.rawX.toInt(), ev.rawY.toInt())
            }
            MotionEvent.ACTION_UP -> {
                if(!ignored){
                    val dx=ev.x-downX; val dy=ev.y-downY
                    if(abs(dx)>=threshold && abs(dx)>=abs(dy)*1.45f){
                        onSwipe(if(dx<0f) 1 else -1)
                        consumed=true
                    }
                }
                ignored=false
            }
            MotionEvent.ACTION_CANCEL -> ignored=false
        }
        return consumed
    }

    private fun isHorizontalGestureExcluded(c:Context,x:Int,y:Int):Boolean {
        val root=(c as? android.app.Activity)?.window?.decorView ?: return false
        val target=findDeepest(root,x,y) ?: return false
        var v:View?=target
        while(v!=null){
            if(v is WebView || v is EditText || v is HorizontalScrollView) return true
            if(v is RecyclerView && (v.canScrollHorizontally(-1) || v.canScrollHorizontally(1))) return true
            v=v.parent as? View
        }
        // If the actual touched view can already consume horizontal movement, preserve it.
        return target.canScrollHorizontally(-1) || target.canScrollHorizontally(1)
    }

    private fun findDeepest(v:View,x:Int,y:Int):View?{
        val loc=IntArray(2); v.getLocationOnScreen(loc)
        val rect=Rect(loc[0],loc[1],loc[0]+v.width,loc[1]+v.height)
        if(!rect.contains(x,y)) return null
        if(v is ViewGroup){
            for(i in v.childCount-1 downTo 0){
                val hit=findDeepest(v.getChildAt(i),x,y)
                if(hit!=null) return hit
            }
        }
        return v
    }
}
'''
    new_detector = '''package com.localqbank.library

import android.app.Activity
import android.content.Context
import android.graphics.Rect
import android.view.*
import android.webkit.WebView
import android.widget.EditText
import android.widget.HorizontalScrollView
import android.widget.TextView
import androidx.recyclerview.widget.RecyclerView
import kotlin.math.abs

/**
 * Recognizes section swipes without prematurely consuming ACTION_UP.
 * The owning Activity must send ACTION_CANCEL to the previous child target before
 * calling dispatchPendingSwipe(); this preserves the complete Android touch contract.
 */
class RovexSectionSwipeDetector(private val context: Context, private val onSwipe: (Int) -> Unit) {
    private val density=context.resources.displayMetrics.density
    private val threshold=92f*density
    private var downX=0f
    private var downY=0f
    private var ignored=false
    private var consumed=false
    private var pendingDirection:Int?=null

    fun onTouchEvent(ev: MotionEvent): Boolean {
        when(ev.actionMasked){
            MotionEvent.ACTION_DOWN -> {
                downX=ev.x; downY=ev.y; consumed=false; pendingDirection=null
                ignored=isHorizontalGestureExcluded(context, ev.rawX.toInt(), ev.rawY.toInt())
            }
            MotionEvent.ACTION_UP -> {
                if(!ignored){
                    val dx=ev.x-downX; val dy=ev.y-downY
                    if(abs(dx)>=threshold && abs(dx)>=abs(dy)*1.45f){
                        pendingDirection=if(dx<0f) 1 else -1
                        consumed=true
                    }
                }
                ignored=false
            }
            MotionEvent.ACTION_CANCEL -> {
                ignored=false
                pendingDirection=null
                consumed=false
            }
        }
        return consumed
    }

    /** Call only after the host Activity forwards ACTION_CANCEL to the previous child target. */
    fun dispatchPendingSwipe() {
        val direction=pendingDirection ?: return
        pendingDirection=null
        onSwipe(direction)
    }

    companion object {
        /** Preserve WebView, text-selection, horizontal-scroll and horizontally scrollable list input. */
        fun isHorizontalGestureExcluded(c:Context,x:Int,y:Int):Boolean {
            val root=(c as? Activity)?.window?.decorView ?: return false
            val target=findDeepest(root,x,y) ?: return false
            var v:View?=target
            while(v!=null){
                if(v is WebView || v is EditText || v is HorizontalScrollView) return true
                if(v is TextView && v.isTextSelectable) return true
                if(v is RecyclerView && (v.canScrollHorizontally(-1) || v.canScrollHorizontally(1))) return true
                v=v.parent as? View
            }
            return target.canScrollHorizontally(-1) || target.canScrollHorizontally(1)
        }

        private fun findDeepest(v:View,x:Int,y:Int):View?{
            val loc=IntArray(2); v.getLocationOnScreen(loc)
            val rect=Rect(loc[0],loc[1],loc[0]+v.width,loc[1]+v.height)
            if(!rect.contains(x,y)) return null
            if(v is ViewGroup){
                for(i in v.childCount-1 downTo 0){
                    val hit=findDeepest(v.getChildAt(i),x,y)
                    if(hit!=null) return hit
                }
            }
            return v
        }
    }
}
'''
    replace_whole(detector, old_detector, new_detector, "shared section swipe detector")

    cancel_helper = '''    private fun dispatchChildTouchCancel(source: MotionEvent) {
        val cancel = MotionEvent.obtain(source)
        try {
            cancel.action = MotionEvent.ACTION_CANCEL
            super.dispatchTouchEvent(cancel)
        } finally {
            cancel.recycle()
        }
    }
'''
    replace_once(
        base / "MainActivity.kt",
        '''    override fun dispatchTouchEvent(ev:MotionEvent):Boolean{
        val detector=window.decorView.getTag(R.id.dashboardRoot) as? RovexSectionSwipeDetector
        if(detector?.onTouchEvent(ev)==true) return true
        return super.dispatchTouchEvent(ev)
    }
''',
        cancel_helper + '''    override fun dispatchTouchEvent(ev:MotionEvent):Boolean{
        val detector=window.decorView.getTag(R.id.dashboardRoot) as? RovexSectionSwipeDetector
        if(detector?.onTouchEvent(ev)==true) {
            if(ev.actionMasked==MotionEvent.ACTION_UP) {
                dispatchChildTouchCancel(ev)
                detector.dispatchPendingSwipe()
            }
            return true
        }
        return super.dispatchTouchEvent(ev)
    }
''',
        "Home touch cancellation before section navigation",
    )
    replace_once(
        base / "RovexSectionDashboardActivity.kt",
        '''override fun dispatchTouchEvent(ev:android.view.MotionEvent):Boolean{
    if(swipeDetector.onTouchEvent(ev)) return true
    return super.dispatchTouchEvent(ev)
}
''',
        '''private fun dispatchChildTouchCancel(source:android.view.MotionEvent) {
    val cancel=android.view.MotionEvent.obtain(source)
    try {
        cancel.action=android.view.MotionEvent.ACTION_CANCEL
        super.dispatchTouchEvent(cancel)
    } finally { cancel.recycle() }
}
override fun dispatchTouchEvent(ev:android.view.MotionEvent):Boolean{
    if(swipeDetector.onTouchEvent(ev)) {
        if(ev.actionMasked==android.view.MotionEvent.ACTION_UP) {
            dispatchChildTouchCancel(ev)
            swipeDetector.dispatchPendingSwipe()
        }
        return true
    }
    return super.dispatchTouchEvent(ev)
}
''',
        "Section Dashboard touch cancellation before section navigation",
    )

    # Home's shell listener duplicated the Activity-owned gesture detector and had a
    # separate DOWN/UP lifecycle. Remove it so there is one owner for Home section swipes.
    replace_once(
        base / "RovexHomeRevolution.kt",
        '''        var downX=0f;var downY=0f
        shell.setOnTouchListener{_,e->when(e.actionMasked){MotionEvent.ACTION_DOWN->{downX=e.x;downY=e.y;true};MotionEvent.ACTION_UP->{val dx=e.x-downX;val dy=e.y-downY;if(abs(dx)>d(72,a)&&abs(dx)>abs(dy)*1.3f){if(dx<0)navigateNav(a,1,null) else navigateNav(a,3,null);true}else false};else -> false}}
''',
        "",
        "remove duplicate Home shell swipe owner",
    )

    # --- Quiz: preserve nested horizontal tables, image WebViews, editable/selectable text,
    # and send cancellation to the old touch target before changing the question.
    quiz_swipe = base / "QuizSwipeNavigationController.kt"
    old_quiz_swipe = quiz_swipe.read_text(encoding="utf-8")
    new_quiz_swipe = '''package com.localqbank.library

import android.view.MotionEvent
import kotlin.math.abs

/** Handles quiz swipes while allowing nested horizontal content and text selection to own input. */
class QuizSwipeNavigationController(
    private val density: Float,
    private val position: () -> Int,
    private val questionCount: () -> Int,
    private val examMode: () -> Boolean,
    private val onRecordCurrentTime: () -> Unit,
    private val onMoveToPosition: (Int) -> Unit,
    private val onShow: () -> Unit,
    private val onStartGuidanceTimer: () -> Unit,
    private val onFinishStudySession: () -> Unit,
    private val onSubmitExam: () -> Unit,
    private val isGestureExcluded: (MotionEvent) -> Boolean
) {
    private var gestureDownX = 0f
    private var gestureDownY = 0f
    private var ignored = false

    /** cancelChildTouch is invoked before navigation so the old target receives ACTION_CANCEL. */
    fun onTouchEvent(ev: MotionEvent, cancelChildTouch: () -> Unit): Boolean {
        when (ev.actionMasked) {
            MotionEvent.ACTION_DOWN -> {
                gestureDownX = ev.rawX
                gestureDownY = ev.rawY
                ignored = isGestureExcluded(ev)
            }
            MotionEvent.ACTION_UP -> {
                val wasIgnored = ignored
                ignored = false
                val dx = ev.rawX - gestureDownX
                val dy = ev.rawY - gestureDownY
                if (!wasIgnored && abs(dx) > 56f * density && abs(dx) > abs(dy) * 1.15f) {
                    cancelChildTouch()
                    if (dx < 0) {
                        if (position() < questionCount() - 1) {
                            onRecordCurrentTime()
                            onMoveToPosition(position() + 1)
                            onShow()
                            onStartGuidanceTimer()
                        } else if (!examMode()) {
                            onFinishStudySession()
                        } else {
                            onSubmitExam()
                        }
                        return true
                    }
                    if (dx > 0 && position() > 0) {
                        onRecordCurrentTime()
                        onMoveToPosition(position() - 1)
                        onShow()
                        onStartGuidanceTimer()
                        return true
                    }
                }
            }
            MotionEvent.ACTION_CANCEL -> ignored = false
        }
        return false
    }
}
'''
    replace_whole(quiz_swipe, old_quiz_swipe, new_quiz_swipe, "quiz swipe controller")

    replace_once(
        base / "QuizActivity.kt",
        '''    override fun dispatchTouchEvent(ev: MotionEvent): Boolean {
        if (quizSwipeNavigationController.onTouchEvent(ev)) return true
        return super.dispatchTouchEvent(ev)
    }
''',
        cancel_helper + '''    override fun dispatchTouchEvent(ev: MotionEvent): Boolean {
        if (quizSwipeNavigationController.onTouchEvent(ev) { dispatchChildTouchCancel(ev) }) return true
        return super.dispatchTouchEvent(ev)
    }
''',
        "Quiz touch cancellation before navigation",
    )
    replace_once(
        base / "QuizActivity.kt",
        '''            onSubmitExam = { submitExam(false) }
        )
''',
        '''            onSubmitExam = { submitExam(false) },
            isGestureExcluded = { event ->
                RovexSectionSwipeDetector.isHorizontalGestureExcluded(
                    this,
                    event.rawX.toInt(),
                    event.rawY.toInt()
                )
            }
        )
''',
        "Quiz nested content gesture exclusion",
    )

    # --- Flashcard reviewer: after a cursor change, never leave the previous card actionable
    # while the next card loads. Failed refreshes show a retry path instead of silent empty UI.
    flash = base / "FlashcardStudyActivity.kt"
    replace_once(
        flash,
        '''    private val cardLoadGeneration = java.util.concurrent.atomic.AtomicLong(0L)
''',
        '''    private val cardLoadGeneration = java.util.concurrent.atomic.AtomicLong(0L)
    private var loadedPosition = -1
    private var cardLoadFailed = false
    private var cardActionInFlight = false
''',
        "flashcard loaded-position fence",
    )
    replace_once(
        flash,
        '''    private fun refreshCardData() {
''',
        '''    private fun showCardLoadState(error: Boolean) {
        if (!::cardView.isInitialized || isFinishing || isDestroyed) return
        if (::bookmark.isInitialized) bookmark.isEnabled = false
        if (::mark.isInitialized) mark.isEnabled = false
        if (::reveal.isInitialized) reveal.visibility = LinearLayout.GONE
        if (::ratingRow.isInitialized) ratingRow.visibility = LinearLayout.GONE
        if (::progress.isInitialized) progress.progress = if (error) 0 else 12
        counter.text = if (error) "Unable to load card" else "Loading cards…"
        modeLabel.text = if (error) "Your saved review history is unchanged" else "Preparing study set"
        val message = if (error) "Could not load this card. Retry from the action below." else "Loading your flashcards…"
        val page = "<html><body style='background:transparent;color:#888;font-family:sans-serif;text-align:center;padding:24px'><h3>$message</h3></body></html>"
        cardView.loadDataWithBaseURL(null, page, "text/html", "UTF-8", null)
    }

    private fun refreshCardData() {
''',
        "flashcard explicit loading and error presentation",
    )
    replace_once(
        flash,
        '''     val rp=position;val rm=mode;val rd=deckId;val rl=sessionLimit;val rs=shuffle;val old=sessionCardIds?.copyOf();val token=cardLoadGeneration.incrementAndGet()
     cardIo.execute{
''',
        '''     val rp=position;val rm=mode;val rd=deckId;val rl=sessionLimit;val rs=shuffle;val old=sessionCardIds?.copyOf();val token=cardLoadGeneration.incrementAndGet()
     if (loadedPosition != rp || currentCardCache == null) {
         currentCardCache = null
         loadedPosition = -1
         showCardLoadState(false)
     }
     cardIo.execute{
''',
        "clear stale flashcard card before loading a changed cursor",
    )
    replace_once(
        flash,
        '''     cardIo.execute{
      try{
''',
        '''     cardIo.execute{
      var loadFailed = false
      try{
''',
        "keep flashcard load failure state on its worker thread",
    )
    replace_once(
        flash,
        '''       val worker=acquireWorkerDb()?:return@execute;val scope=if(rm=="deck")rd else 0L;val qm=if(rm=="deck")"all" else rm
''',
        '''       val worker=acquireWorkerDb() ?: throw IllegalStateException("Flashcard database is temporarily unavailable")
       val scope=if(rm=="deck")rd else 0L;val qm=if(rm=="deck")"all" else rm
''',
        "fail visibly when flashcard DB admission is unavailable",
    )
    replace_once(
        flash,
        '''        sessionCardIds=rest.toLongArray();count=rest.size;position=pos;currentCardCache=card
''',
        '''         sessionCardIds=rest.toLongArray();count=rest.size;position=pos;loadedPosition=pos;currentCardCache=card
''',
        "publish loaded card cursor identity",
    )
    replace_once(
        flash,
        '''      }catch(t:Exception){runOnUiThread{if(!isFinishing&&!isDestroyed){ProductionCrashReporter.recordNonFatal(t,"FLASHCARD_CARD_LOAD");RovexUndoSnackbar.show(window.decorView,"Could not load this flashcard.")}}}
''',
        '''      }catch(t:Exception){
          loadFailed = true
          runOnUiThread{
          if(!isFinishing&&!isDestroyed && !destroyed && token==cardLoadGeneration.get()){
              ProductionCrashReporter.recordNonFatal(t,"FLASHCARD_CARD_LOAD")
              if(currentCardCache==null){
                  showCardLoadState(true)
                  RovexUndoSnackbar.show(window.decorView,"Could not load this flashcard. Your saved review history is unchanged.","RETRY"){refreshCardData()}
              }else{
                  RovexUndoSnackbar.show(window.decorView,"Could not refresh this flashcard. Your current card is still available.","RETRY"){refreshCardData()}
              }
          }
      }}
''',
        "flashcard load failure recovery",
    )
    replace_once(
        flash,
        '''      finally{cardLoadInFlight.set(false);if(!destroyed&&(token!=cardLoadGeneration.get()||rp!=position||rm!=mode||rd!=deckId||rl!=sessionLimit))runOnUiThread{if(!isFinishing&&!isDestroyed&&!destroyed)refreshCardData()}}
''',
        '''      finally{
          cardLoadInFlight.set(false)
          if(!destroyed&&(token!=cardLoadGeneration.get()||rp!=position||rm!=mode||rd!=deckId||rl!=sessionLimit)){
              runOnUiThread{if(!isFinishing&&!isDestroyed&&!destroyed)refreshCardData()}
          } else if(!destroyed && !loadFailed && token==cardLoadGeneration.get() && currentCardCache==null && count==0){
              runOnUiThread{if(!isFinishing&&!isDestroyed&&!destroyed)show()}
          }
      }
''',
        "release load gate and render completed empty set",
    )
    replace_once(
        flash,
        '''    private fun rateAndNext(rating: Int) {
        if (ratingInFlight) return
''',
        '''    private fun rateAndNext(rating: Int) {
        if (ratingInFlight || cardActionInFlight) return
''',
        "prevent rating while another card DB action is active",
    )
    replace_once(
        flash,
        '''    private fun runCardDb(block: (FlashcardDb) -> Boolean, onDone: (() -> Unit)? = null) {
        cardIo.execute {
''',
        '''    private fun runCardDb(block: (FlashcardDb) -> Boolean, onDone: (() -> Unit)? = null) {
        if (cardActionInFlight || ratingInFlight) return
        cardActionInFlight = true
        if (::bookmark.isInitialized) bookmark.isEnabled = false
        if (::mark.isInitialized) mark.isEnabled = false
        cardIo.execute {
''',
        "prevent overlapping flashcard DB actions",
    )
    replace_once(
        flash,
        '''                if (actionSucceeded) {
                    onDone?.invoke()
                } else {
                    Toast.makeText(
''',
        '''                cardActionInFlight = false
                if (actionSucceeded) {
                    if (onDone != null) onDone.invoke() else {
                        if (::bookmark.isInitialized) bookmark.isEnabled = currentCardCache != null
                        if (::mark.isInitialized) mark.isEnabled = currentCardCache != null
                    }
                } else {
                    if (::bookmark.isInitialized) bookmark.isEnabled = currentCardCache != null
                    if (::mark.isInitialized) mark.isEnabled = currentCardCache != null
                    Toast.makeText(
''',
        "release flashcard action lock after DB completion",
    )
    replace_once(
        flash,
        '''        updateModeLabel();savePosition()}
''',
        '''        bookmark.isEnabled=true;mark.isEnabled=true
        updateModeLabel();savePosition()}
''',
        "re-enable flashcard controls after successful card publication",
    )
    replace_once(
        flash,
        '''            show(); refreshCardData(); timerHandler.post(timerTick)
''',
        '''            refreshCardData(); timerHandler.post(timerTick)
''',
        "remove transient false empty flashcard screen at startup",
    )

    # Accessibility sizing: keep the main repeated-use controls at or above 48dp.
    replace_exact_count(
        flash,
        "FrameLayout.LayoutParams(dp(44),dp(44),Gravity.TOP or Gravity.START)",
        "FrameLayout.LayoutParams(dp(48),dp(48),Gravity.TOP or Gravity.START)",
        2,
        "flashcard bookmark and mark hit targets",
    )
    replace_once(flash, "LinearLayout.LayoutParams(0,dp(42),1f)", "LinearLayout.LayoutParams(0,dp(48),1f)", "flashcard rating hit targets")
    replace_once(flash, "root.addView(ratingRow,LinearLayout.LayoutParams(-1,dp(50)))", "root.addView(ratingRow,LinearLayout.LayoutParams(-1,dp(56)))", "flashcard rating row height")
    replace_once(
        base / "QuizImageController.kt",
        "LinearLayout.LayoutParams(-1, dp(38))",
        "LinearLayout.LayoutParams(-1, dp(48))",
        "quiz save-image action hit target",
    )

    # Source contracts protect interaction ownership and repeated-study state recovery.
    test_path = tests / "HorizontalGestureAndFlashcardLoadingRegressionTest.kt"
    test_text = '''package com.localqbank.library

import java.io.File
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class HorizontalGestureAndFlashcardLoadingRegressionTest {
    private fun main(name: String) = File("src/main/java/com/localqbank/library/$name").readText()

    @Test fun homeAndSectionSwipesCancelTheChildBeforeDispatchingNavigation() {
        val home = main("MainActivity.kt")
        val section = main("RovexSectionDashboardActivity.kt")
        assertTrue(home.indexOf("dispatchChildTouchCancel(ev)") < home.indexOf("detector.dispatchPendingSwipe()"))
        assertTrue(section.indexOf("dispatchChildTouchCancel(ev)") < section.indexOf("swipeDetector.dispatchPendingSwipe()"))
        assertTrue(main("RovexSectionSwipeDetector.kt").contains("private var pendingDirection:Int?=null"))
    }

    @Test fun quizSwipePreservesNestedHorizontalAndSelectableContentAndCancelsBeforeNavigation() {
        val quiz = main("QuizActivity.kt")
        val controller = main("QuizSwipeNavigationController.kt")
        assertTrue(quiz.contains("dispatchChildTouchCancel(ev)"))
        assertTrue(quiz.contains("RovexSectionSwipeDetector.isHorizontalGestureExcluded"))
        assertTrue(controller.contains("private val isGestureExcluded: (MotionEvent) -> Boolean"))
        assertTrue(controller.contains("cancelChildTouch()"))
        assertTrue(controller.contains("if (!wasIgnored"))
    }

    @Test fun homeHasOnlyOneSectionSwipeOwner() {
        val home = main("RovexHomeRevolution.kt")
        assertFalse(home.contains("shell.setOnTouchListener{_,e->when(e.actionMasked)"))
        assertTrue(main("MainActivity.kt").contains("RovexSectionSwipeDetector(this)"))
    }

    @Test fun flashcardCursorChangesDoNotLeaveThePreviousCardActionable() {
        val flash = main("FlashcardStudyActivity.kt")
        val refresh = flash.substringAfter("private fun refreshCardData()").substringBefore("private fun runCardDb(")
        assertTrue(refresh.contains("loadedPosition != rp || currentCardCache == null"))
        assertTrue(refresh.contains("currentCardCache = null"))
        assertTrue(refresh.contains("showCardLoadState(false)"))
        assertTrue(refresh.contains("showCardLoadState(true)"))
        assertTrue(flash.contains("Your saved review history is unchanged"))
        assertTrue(flash.contains("loadedPosition=pos"))
    }

    @Test fun repeatedFlashcardAndImageActionsMeetThe48dpTouchTargetFloor() {
        val flash = main("FlashcardStudyActivity.kt")
        val images = main("QuizImageController.kt")
        assertFalse(flash.contains("FrameLayout.LayoutParams(dp(44),dp(44)"))
        assertFalse(flash.contains("LinearLayout.LayoutParams(0,dp(42),1f)"))
        assertTrue(flash.contains("LinearLayout.LayoutParams(0,dp(48),1f)"))
        assertTrue(images.contains("LinearLayout.LayoutParams(-1, dp(48))"))
    }
}
'''
    if test_path.exists():
        if test_path.read_text(encoding="utf-8") != test_text:
            raise SystemExit("Phase 768 regression contract exists with unexpected content")
    else:
        test_path.write_text(test_text, encoding="utf-8")
    replace_once(
        tests / "FlashcardStudyInteractionRegressionTest.kt",
        'assertTrue(action.contains("onDone?.invoke()"))',
        'assertTrue(action.contains("onDone != null"))',
        "update DB action callback regression contract",
    )

    # Fail closed if any key ownership/recovery invariant was not installed.
    d = detector.read_text(encoding="utf-8")
    if "dispatchPendingSwipe()" not in d or "onSwipe(direction)" not in d:
        raise SystemExit("Phase 768 section swipe pending-dispatch contract missing")
    q = (base / "QuizSwipeNavigationController.kt").read_text(encoding="utf-8")
    if "cancelChildTouch()" not in q or "isGestureExcluded(ev)" not in q:
        raise SystemExit("Phase 768 Quiz swipe cancellation/exclusion contract missing")
    f = flash.read_text(encoding="utf-8")
    if "loadedPosition=pos" not in f or "showCardLoadState(true)" not in f or "cardActionInFlight = true" not in f:
        raise SystemExit("Phase 768 flashcard cursor/load recovery contract missing")
    patch_pixel_gone_palette(root)
    print("PASS: Phase 768 gesture ownership, flashcard loading recovery, touch targets and final Pixel palette applied.")


if __name__ == "__main__":
    main()
