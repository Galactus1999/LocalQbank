package com.localqbank.library

import android.os.SystemClock
import android.widget.EditText
import androidx.recyclerview.widget.LinearLayoutManager
import androidx.recyclerview.widget.RecyclerView
import androidx.test.core.app.ActivityScenario
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith

/** Runtime regression for first-open, clinical search and virtualized QBank scrolling. */
@RunWith(AndroidJUnit4::class)
class RovexQBankExplorerInstrumentedTest {
    @Test fun explorerLoadsSearchesAndScrollsWithoutNestedVerticalScrollOwners() {
        val instrumentation = InstrumentationRegistry.getInstrumentation()
        val context = instrumentation.targetContext
        val previousTrack = QBankExamTrackStore.selected(context)
        val previousProfile = currentBenExamProfile(context)
        QBankExamTrackStore.select(context, QBankExamTrack.NEET_PG)
        try {
            ActivityScenario.launch(ExamQBankDistributionActivity::class.java).use { scenario ->
                var loadedCount = 0
                for (attempt in 0 until 40) {
                    instrumentation.waitForIdleSync()
                    scenario.onActivity { activity ->
                        val list = activity.window.decorView.findViewWithTag<RecyclerView>("rovex_qbank_explorer_list")
                        loadedCount = list?.adapter?.itemCount ?: 0
                    }
                    if (loadedCount > 0) break
                    SystemClock.sleep(50L)
                }
                assertTrue("exam curriculum must render on first open without a blocking selector", loadedCount > 0)
                scenario.onActivity { activity ->
                    val list = activity.window.decorView.findViewWithTag<RecyclerView>("rovex_qbank_explorer_list")
                    val search = activity.window.decorView.findViewWithTag<EditText>("rovex_qbank_explorer_search")
                    assertNotNull("QBank must use one virtualized RecyclerView", list)
                    assertNotNull("clinical search must be visible", search)
                    assertTrue("QBank must use LinearLayoutManager", list!!.layoutManager is LinearLayoutManager)
                    assertFalse("QBank must not introduce nested vertical scroll ownership", list.isNestedScrollingEnabled)
                    list.scrollToPosition((list.adapter?.itemCount ?: 1) - 1)
                    list.scrollBy(0, 900)
                    search!!.setText("cardiology")
                }
                var searchCount = 0
                for (attempt in 0 until 24) {
                    SystemClock.sleep(50L)
                    instrumentation.waitForIdleSync()
                    scenario.onActivity { activity ->
                        val list = activity.window.decorView.findViewWithTag<RecyclerView>("rovex_qbank_explorer_list")
                        searchCount = list?.adapter?.itemCount ?: 0
                    }
                    if (searchCount > 0) break
                }
                assertTrue("clinical search should return curriculum matches", searchCount > 0)
            }
        } finally {
            setBenExamProfile(context, previousProfile)
            if (previousTrack != null) QBankExamTrackStore.select(context, previousTrack)
            else QBankExamTrackStore.clear(context)
        }
    }
}
