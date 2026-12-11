package com.localqbank.library

import android.content.Context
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
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit

/** Runtime regression for first-open, clinical search and virtualized QBank scrolling. */
@RunWith(AndroidJUnit4::class)
class RovexQBankExplorerInstrumentedTest {
    private fun awaitAdapterContent(scenario: ActivityScenario<ExamQBankDistributionActivity>, searchQuery: String? = null): Int {
        val updated = CountDownLatch(1)
        var observer: RecyclerView.AdapterDataObserver? = null
        scenario.onActivity { activity ->
            val list = activity.window.decorView.findViewWithTag<RecyclerView>("rovex_qbank_explorer_list")
            assertNotNull("QBank must use one virtualized RecyclerView", list)
            val adapter = list!!.adapter
            assertNotNull("QBank explorer adapter must be installed", adapter)
            val installedAdapter = adapter!!
            val dataObserver = object : RecyclerView.AdapterDataObserver() {
                private fun signalWhenPopulated() {
                    if (installedAdapter.itemCount > 0) updated.countDown()
                }
                override fun onChanged() = signalWhenPopulated()
                override fun onItemRangeChanged(positionStart: Int, itemCount: Int) = signalWhenPopulated()
                override fun onItemRangeChanged(positionStart: Int, itemCount: Int, payload: Any?) = signalWhenPopulated()
                override fun onItemRangeInserted(positionStart: Int, itemCount: Int) = signalWhenPopulated()
                override fun onItemRangeRemoved(positionStart: Int, itemCount: Int) = signalWhenPopulated()
                override fun onItemRangeMoved(fromPosition: Int, toPosition: Int, itemCount: Int) = signalWhenPopulated()
            }
            observer = dataObserver
            installedAdapter.registerAdapterDataObserver(dataObserver)
            if (searchQuery == null && installedAdapter.itemCount > 0) updated.countDown()
            if (searchQuery != null) {
                val search = activity.window.decorView.findViewWithTag<EditText>("rovex_qbank_explorer_search")
                assertNotNull("clinical search must be visible", search)
                search!!.setText(searchQuery)
            }
        }

        // Wait for the actual adapter publication event, not an arbitrary sleep interval.
        val completed = updated.await(10, TimeUnit.SECONDS)
        scenario.onActivity { activity ->
            val list = activity.window.decorView.findViewWithTag<RecyclerView>("rovex_qbank_explorer_list")
            val installedAdapter = list?.adapter
            if (observer != null && installedAdapter != null) {
                installedAdapter.unregisterAdapterDataObserver(observer!!)
            }
        }
        assertTrue(
            if (searchQuery == null) "exam curriculum did not publish on first open"
            else "clinical search did not publish curriculum matches",
            completed
        )
        var count = 0
        scenario.onActivity { activity ->
            val list = activity.window.decorView.findViewWithTag<RecyclerView>("rovex_qbank_explorer_list")
            count = list?.adapter?.itemCount ?: 0
        }
        assertTrue("QBank adapter should contain visible curriculum items", count > 0)
        return count
    }

    @Test fun explorerLoadsSearchesAndScrollsWithoutNestedVerticalScrollOwners() {
        val instrumentation = InstrumentationRegistry.getInstrumentation()
        val context = instrumentation.targetContext
        val trackPreferences = context.getSharedPreferences("qbank_exam_distribution", Context.MODE_PRIVATE)
        val previousTrackRaw = trackPreferences.getString("active_track", null)
        val previousProfile = currentBenExamProfile(context)
        QBankExamTrackStore.select(context, QBankExamTrack.NEET_PG)
        try {
            ActivityScenario.launch(ExamQBankDistributionActivity::class.java).use { scenario ->
                val loadedCount = awaitAdapterContent(scenario)
                scenario.onActivity { activity ->
                    val list = activity.window.decorView.findViewWithTag<RecyclerView>("rovex_qbank_explorer_list")
                    val search = activity.window.decorView.findViewWithTag<EditText>("rovex_qbank_explorer_search")
                    assertNotNull("QBank must use one virtualized RecyclerView", list)
                    assertNotNull("clinical search must be visible", search)
                    assertTrue("QBank must use LinearLayoutManager", list!!.layoutManager is LinearLayoutManager)
                    assertFalse("QBank must not introduce nested vertical scroll ownership", list.isNestedScrollingEnabled)
                    list.scrollToPosition(loadedCount - 1)
                    list.scrollBy(0, 900)
                }
                val searchCount = awaitAdapterContent(scenario, "cardiology")
                assertTrue("clinical search should return curriculum matches", searchCount > 0)
            }
        } finally {
            setBenExamProfile(context, previousProfile)
            trackPreferences.edit().let { editor ->
                if (previousTrackRaw == null) editor.remove("active_track")
                else editor.putString("active_track", previousTrackRaw)
                editor.apply()
            }
        }
    }
}
