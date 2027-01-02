#!/usr/bin/env python3
"""Phase 767: correct flashcard action completion and reliable horizontal swipe routing."""
from pathlib import Path
import sys


def replace_once(path: Path, old: str, new: str, label: str) -> None:
    text = path.read_text(encoding="utf-8")
    if new:
        if new in text:
            return
    elif old not in text:
        return
    count = text.count(old)
    if count != 1:
        raise SystemExit(f"Phase 767 {label}: expected one anchor, found {count}")
    path.write_text(text.replace(old, new, 1), encoding="utf-8")


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("usage: rovex_767_flashcard_interaction_overlay.py <project-root>")

    root = Path(sys.argv[1]).resolve()
    activity = root / "app/src/main/java/com/localqbank/library/FlashcardStudyActivity.kt"
    if not activity.is_file():
        raise SystemExit(f"Phase 767: missing source file: {activity}")

    replace_once(
        activity,
        "import android.app.Activity\n",
        "import android.app.Activity\nimport android.content.Context\n",
        "Context import",
    )
    replace_once(activity, "import kotlin.math.abs\n", "", "unused swipe import")

    gesture_types = '''/** Pure threshold policy shared by the reviewer gesture handler and JVM regression tests. */
internal object FlashcardSwipePolicy {
    fun isHorizontalSwipe(dx: Float, dy: Float, minimumDistancePx: Float): Boolean =
        kotlin.math.abs(dx) >= minimumDistancePx &&
            kotlin.math.abs(dx) >= kotlin.math.abs(dy) * 1.25f
}

/** Observes the WebView touch stream without stealing ordinary taps, links or vertical scrolling. */
private class FlashcardGestureWebView(
    context: Context,
    private val minimumDistancePx: Float,
    private val onSwipe: (towardPrevious: Boolean) -> Unit,
) : WebView(context) {
    private var startX = 0f
    private var startY = 0f
    private var swipeInProgress = false
    private var multiTouchSeen = false

    override fun onTouchEvent(event: MotionEvent): Boolean {
        when (event.actionMasked) {
            MotionEvent.ACTION_DOWN -> {
                startX = event.x
                startY = event.y
                swipeInProgress = false
                multiTouchSeen = false
                return super.onTouchEvent(event)
            }
            MotionEvent.ACTION_POINTER_DOWN -> {
                multiTouchSeen = true
            }
            MotionEvent.ACTION_MOVE -> {
                if (!swipeInProgress && !multiTouchSeen && event.pointerCount == 1 &&
                    FlashcardSwipePolicy.isHorizontalSwipe(
                        event.x - startX, event.y - startY, minimumDistancePx
                    )) {
                    // Cancel the WebView's pending click/link/selection before taking over navigation.
                    val cancel = MotionEvent.obtain(event)
                    try {
                        cancel.action = MotionEvent.ACTION_CANCEL
                        super.onTouchEvent(cancel)
                    } finally {
                        cancel.recycle()
                    }
                    swipeInProgress = true
                    return true
                }
            }
            MotionEvent.ACTION_UP -> {
                if (swipeInProgress) {
                    onSwipe(event.x > startX)
                    resetGesture()
                    return true
                }
            }
            MotionEvent.ACTION_CANCEL -> {
                if (swipeInProgress) {
                    resetGesture()
                    return true
                }
            }
        }

        val handled = super.onTouchEvent(event)
        if (event.actionMasked == MotionEvent.ACTION_UP || event.actionMasked == MotionEvent.ACTION_CANCEL) {
            resetGesture()
        }
        return handled
    }

    private fun resetGesture() {
        swipeInProgress = false
        multiTouchSeen = false
        startX = 0f
        startY = 0f
    }
}

'''
    replace_once(
        activity,
        "/** High-speed, exam-oriented flashcard reviewer with safe offline SRS controls. */\n",
        gesture_types + "/** High-speed, exam-oriented flashcard reviewer with safe offline SRS controls. */\n",
        "gesture policy and WebView subclass",
    )

    replace_once(
        activity,
        "    private var downX = 0f\n    private var downY = 0f\n",
        "",
        "obsolete Activity-level swipe coordinates",
    )

    old_action = '''    private fun runCardDb(block: (FlashcardDb) -> Unit, onDone: (() -> Unit)? = null) {
        cardIo.execute {
            var workerDb: FlashcardDb? = null
            try {
                workerDb = acquireWorkerDb()
                if (workerDb == null) {
                    runOnUiThread {
                        if (!isFinishing && !isDestroyed) {
                            Toast.makeText(this, "Flashcards are temporarily unavailable. Reopen the study session.", Toast.LENGTH_LONG).show()
                        }
                    }
                } else {
                    block(workerDb)
                }
            } catch (t: Exception) {
                runOnUiThread { if (!isFinishing && !isDestroyed) ProductionCrashReporter.recordNonFatal(t, "FLASHCARD_DB_ACTION") }
            } finally {
                onDone?.let { done -> runOnUiThread { if (!isFinishing && !isDestroyed) done() } }
            }
        }
    }
'''
    new_action = '''    private fun runCardDb(block: (FlashcardDb) -> Boolean, onDone: (() -> Unit)? = null) {
        cardIo.execute {
            val actionSucceeded = try {
                val workerDb = acquireWorkerDb()
                workerDb != null && block(workerDb)
            } catch (t: Exception) {
                ProductionCrashReporter.recordNonFatal(t, "FLASHCARD_DB_ACTION")
                false
            }
            runOnUiThread {
                if (isFinishing || isDestroyed) return@runOnUiThread
                if (actionSucceeded) {
                    onDone?.invoke()
                } else {
                    Toast.makeText(
                        this,
                        "That flashcard action was not saved. Your current card has been kept; please try again.",
                        Toast.LENGTH_LONG
                    ).show()
                }
            }
        }
    }
'''
    current_action = activity.read_text(encoding="utf-8")
    if (
        "private fun runCardDb(block: (FlashcardDb) -> Boolean" in current_action
        and "val actionSucceeded = try" in current_action
        and "if (actionSucceeded)" in current_action
        and "Your current card has been kept" in current_action
    ):
        # The source already has success-only completion plus in-flight control locking.
        pass
    else:
        replace_once(activity, old_action, new_action, "success-only flashcard DB completion")

    replace_once(
        activity,
        'cardView=WebView(this).apply{\n',
        '''cardView=FlashcardGestureWebView(this, dp(72).toFloat()) { towardPrevious ->
            val now = System.currentTimeMillis()
            if (now >= swipeLockedUntil) {
                swipeLockedUntil = now + 360L
                if (towardPrevious) previousCard() else nextCard()
            }
        }.apply{
''',
        "gesture-aware WebView construction",
    )

    old_listener = '''            setOnTouchListener{_,e->when(e.actionMasked){
                MotionEvent.ACTION_DOWN->{downX=e.rawX;downY=e.rawY;false}
                MotionEvent.ACTION_UP->{
                    val dx=e.rawX-downX;val dy=e.rawY-downY;val now=System.currentTimeMillis()
                    val deliberate=abs(dx)>=dp(72)&&abs(dx)>=abs(dy)*1.25f&&now>=swipeLockedUntil
                    if(deliberate){swipeLockedUntil=now+360L;if(dx>0)previousCard()else nextCard();true}else false
                }
                else->false
            }}
'''
    replace_once(activity, old_listener, "", "remove non-delivering OnTouchListener")

    # Toggle APIs return the new toggle state, not an operation-success bit; normalize those
    # successful side effects to true. UndoLast already returns a genuine success/failure result.
    replace_once(
        activity,
        'runCardDb({dbx -> dbx.toggleBookmarked(card.id)}, { refreshCardData() })',
        'runCardDb({ dbx -> dbx.toggleBookmarked(card.id); true }, { refreshCardData() })',
        "bookmark action result semantics",
    )
    replace_once(
        activity,
        'runCardDb({dbx -> dbx.toggleMarked(card.id)}, { refreshCardData() })',
        'runCardDb({ dbx -> dbx.toggleMarked(card.id); true }, { refreshCardData() })',
        "mark action result semantics",
    )
    replace_once(
        activity,
        'runCardDb({dbx -> dbx.buryUntilTomorrow(card.id)},{Toast.makeText(this,"Buried until tomorrow",Toast.LENGTH_SHORT).show();nextCard()})',
        'runCardDb({ dbx -> dbx.buryUntilTomorrow(card.id); true },{Toast.makeText(this,"Buried until tomorrow",Toast.LENGTH_SHORT).show();nextCard()})',
        "bury action result semantics",
    )
    replace_once(
        activity,
        'runCardDb({dbx -> dbx.setSuspended(card.id,true)},{Toast.makeText(this,"Card suspended",Toast.LENGTH_SHORT).show();nextCard()})',
        'runCardDb({ dbx -> dbx.setSuspended(card.id,true); true },{Toast.makeText(this,"Card suspended",Toast.LENGTH_SHORT).show();nextCard()})',
        "suspend action result semantics",
    )

    old_rating = '''    private var ratingInFlight=false
    private fun rateAndNext(rating:Int){
     if(ratingInFlight)return;val c=currentCard()?:return;ratingInFlight=true
     cardIo.execute{try{val worker=acquireWorkerDb()?:return@execute;val persisted=worker.review(c.id,rating)
      runOnUiThread{if(isFinishing||isDestroyed)return@runOnUiThread
       if(!persisted){position++;currentCardCache=null;showingBack=false;ratingInFlight=false;refreshCardData();return@runOnUiThread}
       lastRatedCardId=c.id;studied++;elapsedSeconds=(System.currentTimeMillis()-startedAt)/1000L;position++
       if(position<count)shuffleRemainingCards(position)
       savePosition();StudyEventSpine.publishAsync(StudyEventSpine.Event("flashcard_reviewed",source="flashcards",metadata=mapOf("rating" to rating.toString(),"deckId" to deckId.toString())))
       showingBack=false;ratingInFlight=false
       if((sessionLimit>0&&studied>=sessionLimit)||position>=count){completeSession();return@runOnUiThread}
       refreshCardData()
      }
     }catch(t:Exception){runOnUiThread{if(!isFinishing&&!isDestroyed){ratingInFlight=false;ProductionCrashReporter.recordNonFatal(t,"FLASHCARD_RATING_SAVE");RovexUndoSnackbar.show(window.decorView,"Could not save rating. Please try again.","RETRY"){rateAndNext(rating)}}}}
     }
    }

'''
    new_rating = '''    private var ratingInFlight = false

    private fun setRatingControlsEnabled(enabled: Boolean) {
        if (!::ratingRow.isInitialized) return
        for (i in 0 until ratingRow.childCount) ratingRow.getChildAt(i).isEnabled = enabled
        (ratingRow.getChildAt(1) as? ViewGroup)?.let { group ->
            for (i in 0 until group.childCount) group.getChildAt(i).isEnabled = enabled
        }
    }

    private fun rateAndNext(rating: Int) {
        if (ratingInFlight) return
        val card = currentCard() ?: return
        ratingInFlight = true
        setRatingControlsEnabled(false)
        cardIo.execute {
            var failure: Exception? = null
            val persisted = try {
                val worker = acquireWorkerDb()
                    ?: throw IllegalStateException("Flashcard database is temporarily unavailable")
                worker.review(card.id, rating).also { saved ->
                    if (!saved) failure = IllegalStateException("Flashcard review row was not updated")
                }
            } catch (error: Exception) {
                failure = error
                false
            }
            runOnUiThread {
                if (isFinishing || isDestroyed) return@runOnUiThread
                ratingInFlight = false
                if (!persisted) {
                    setRatingControlsEnabled(true)
                    failure?.let { ProductionCrashReporter.recordNonFatal(it, "FLASHCARD_RATING_SAVE") }
                    RovexUndoSnackbar.show(
                        window.decorView,
                        "Could not save this rating. The current card has been kept.",
                        "RETRY"
                    ) { rateAndNext(rating) }
                    return@runOnUiThread
                }

                lastRatedCardId = card.id
                studied++
                elapsedSeconds = (System.currentTimeMillis() - startedAt) / 1000L
                position++
                if (position < count) shuffleRemainingCards(position)
                savePosition()
                StudyEventSpine.publishAsync(
                    StudyEventSpine.Event(
                        "flashcard_reviewed",
                        source = "flashcards",
                        metadata = mapOf("rating" to rating.toString(), "deckId" to deckId.toString())
                    )
                )
                showingBack = false
                if ((sessionLimit > 0 && studied >= sessionLimit) || position >= count) {
                    completeSession()
                    return@runOnUiThread
                }
                refreshCardData()
            }
        }
    }

'''
    current_rating = activity.read_text(encoding="utf-8")
    if (
        "if (ratingInFlight || cardActionInFlight)" in current_rating
        and "failure?.let { ProductionCrashReporter.recordNonFatal(it, \"FLASHCARD_RATING_SAVE\") }" in current_rating
        and "current card has been kept" in current_rating
    ):
        # Preserve the newer rating path, which also fences concurrent card actions.
        pass
    else:
        replace_once(activity, old_rating, new_rating, "persisted-rating-only advancement and recovery")

    test_path = root / "app/src/test/java/com/localqbank/library/FlashcardStudyInteractionRegressionTest.kt"
    test_path.parent.mkdir(parents=True, exist_ok=True)
    test_text = '''package com.localqbank.library

import java.io.File
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class FlashcardStudyInteractionRegressionTest {
    private fun source(): String =
        File("src/main/java/com/localqbank/library/FlashcardStudyActivity.kt").readText()

    @Test fun databaseSuccessCallbacksAreNotRunForUnavailableOrFailedOperations() {
        val activity = source()
        val action = activity.substringAfter("private fun runCardDb(")
            .substringBefore("private fun build():LinearLayout")
        assertTrue(action.contains("val actionSucceeded = try"))
        assertTrue(action.contains("workerDb != null && block(workerDb)"))
        assertTrue(action.contains("if (actionSucceeded)"))
        assertTrue(action.contains("onDone?.invoke()") || action.contains("if (onDone != null) onDone.invoke()"))
        assertFalse(action.contains("finally"))
        assertTrue(action.contains("Your current card has been kept"))
    }

    @Test fun swipeDetectionUsesTheWebViewTouchStreamAndCancelsOnlyRecognisedHorizontalSwipes() {
        val activity = source()
        assertTrue(activity.contains("FlashcardGestureWebView(this, dp(72).toFloat())"))
        assertTrue(activity.contains("super.onTouchEvent(cancel)"))
        assertTrue(activity.contains("onSwipe(event.x > startX)"))
        assertTrue(activity.contains("multiTouchSeen = true"))
        assertFalse(activity.contains("downX=e.rawX;downY=e.rawY;false"))
    }

    @Test fun failedRatingPersistenceKeepsTheCurrentCardAndRestoresRetryControls() {
        val activity = source()
        val rating = activity.substringAfter("private fun rateAndNext(rating: Int)")
            .substringBefore("private fun nextCard()")
        val failureBranch = rating.substringAfter("if (!persisted)").substringBefore("lastRatedCardId = card.id")
        assertTrue(rating.contains("acquireWorkerDb()"))
        assertTrue(rating.contains("setRatingControlsEnabled(false)"))
        assertTrue(failureBranch.contains("setRatingControlsEnabled(true)"))
        assertTrue(failureBranch.contains("current card has been kept"))
        assertFalse(failureBranch.contains("position++"))
        assertTrue(rating.contains("RETRY"))
    }

    @Test fun horizontalSwipePolicyAcceptsBothDirectionsButRejectsVerticalAndShortMovements() {
        assertTrue(FlashcardSwipePolicy.isHorizontalSwipe(80f, 20f, 72f))
        assertTrue(FlashcardSwipePolicy.isHorizontalSwipe(-80f, 20f, 72f))
        assertFalse(FlashcardSwipePolicy.isHorizontalSwipe(80f, 70f, 72f))
        assertFalse(FlashcardSwipePolicy.isHorizontalSwipe(40f, 0f, 72f))
    }
}
'''
    # Do not overwrite a pre-existing regression test from the source archive: it may
    # contain additional assertions or a different but valid test structure. Keep it
    # intact and add a separately named, focused Phase 767 contract test.
    if not test_path.exists():
        test_path.write_text(test_text, encoding="utf-8")
    elif test_path.read_text(encoding="utf-8") != test_text:
        phase_test = test_path.with_name("FlashcardStudyInteractionPhase767ContractTest.kt")
        phase_text = test_text.replace(
            "class FlashcardStudyInteractionRegressionTest {",
            "class FlashcardStudyInteractionPhase767ContractTest {",
            1,
        )
        if phase_test.exists():
            existing_phase_test = phase_test.read_text(encoding="utf-8")
            old_callback_assertion = 'assertTrue(action.contains("onDone?.invoke()"))'
            new_callback_assertion = 'assertTrue(action.contains("onDone?.invoke()") || action.contains("if (onDone != null) onDone.invoke()"))'
            if old_callback_assertion in existing_phase_test:
                existing_phase_test = existing_phase_test.replace(old_callback_assertion, new_callback_assertion, 1)
                phase_test.write_text(existing_phase_test, encoding="utf-8")
            elif new_callback_assertion not in existing_phase_test:
                raise SystemExit("Phase 767 dedicated regression contract has an unknown callback assertion")
        else:
            phase_test.write_text(phase_text, encoding="utf-8")

    updated = activity.read_text(encoding="utf-8")
    if "private fun runCardDb(block: (FlashcardDb) -> Boolean" not in updated:
        raise SystemExit("Phase 767 failed to install success-aware DB action signature")
    if "cardView=FlashcardGestureWebView(this, dp(72).toFloat())" not in updated:
        raise SystemExit("Phase 767 failed to install gesture-aware WebView")
    if "downX=e.rawX;downY=e.rawY;false" in updated:
        raise SystemExit("Phase 767 legacy WebView swipe listener remains")
    if "if (!persisted)" not in updated or "setRatingControlsEnabled(true)" not in updated:
        raise SystemExit("Phase 767 failed to preserve and unlock the card after a failed SRS save")
    for marker in (
        "dbx.toggleBookmarked(card.id); true",
        "dbx.toggleMarked(card.id); true",
        "dbx.buryUntilTomorrow(card.id); true",
        "dbx.setSuspended(card.id,true); true",
    ):
        if marker not in updated:
            raise SystemExit(f"Phase 767 action success normalization missing: {marker}")
    print("PASS: Phase 767 flashcard action and swipe repair applied.")


if __name__ == "__main__":
    main()
