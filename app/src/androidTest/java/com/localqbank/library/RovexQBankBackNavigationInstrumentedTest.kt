package com.localqbank.library

import android.content.Context
import androidx.recyclerview.widget.RecyclerView
import androidx.test.core.app.ActivityScenario
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit

@RunWith(AndroidJUnit4::class)
class RovexQBankBackNavigationInstrumentedTest {
    @Test fun systemBackUnwindsTestsSubtopicsTopicsAndSubjectsInsteadOfFinishingExplorer() {
        val context = InstrumentationRegistry.getInstrumentation().targetContext
        val preferences = context.getSharedPreferences("qbank_exam_distribution", Context.MODE_PRIVATE)
        val oldTrack = preferences.getString("active_track", null)
        val oldProfile = currentBenExamProfile(context)
        try {
            QBankExamTrackStore.select(context, QBankExamTrack.NEET_PG)
            ActivityScenario.launch(ExamQBankDistributionActivity::class.java).use { scenario ->
                val loaded = CountDownLatch(1)
                var recycler: RecyclerView? = null
                var observer: RecyclerView.AdapterDataObserver? = null
                scenario.onActivity { activity ->
                    val listField = activity.javaClass.getDeclaredField("list").apply { isAccessible = true }
                    recycler = listField.get(activity) as RecyclerView
                    val adapter = recycler!!.adapter!!
                    if (adapter.itemCount > 0) {
                        loaded.countDown()
                    } else {
                        observer = object : RecyclerView.AdapterDataObserver() {
                            override fun onChanged() { if (adapter.itemCount > 0) loaded.countDown() }
                            override fun onItemRangeInserted(positionStart: Int, itemCount: Int) {
                                if (adapter.itemCount > 0) loaded.countDown()
                            }
                        }
                        adapter.registerAdapterDataObserver(observer!!)
                    }
                }
                assertTrue("QBank rows did not load", loaded.await(20, TimeUnit.SECONDS))
                InstrumentationRegistry.getInstrumentation().waitForIdleSync()
                scenario.onActivity { activity ->
                    observer?.let { recycler!!.adapter!!.unregisterAdapterDataObserver(it) }
                    fun field(name: String) = activity.javaClass.getDeclaredField(name).apply { isAccessible = true }
                    val buckets = field("buckets").get(activity) as List<*>
                    assertTrue("QBank fixture must contain a subject", buckets.isNotEmpty())
                    val bucket = buckets.firstOrNull { candidate ->
                        val values = candidate!!.javaClass.getDeclaredField("topics").apply { isAccessible = true }.get(candidate) as List<*>
                        values.isNotEmpty()
                    } ?: throw AssertionError("QBank fixture has no subject with topics")
                    val groupId = bucket.javaClass.getDeclaredField("id").apply { isAccessible = true }.get(bucket) as String
                    val topics = bucket.javaClass.getDeclaredField("topics").apply { isAccessible = true }.get(bucket) as List<*>
                    assertTrue("QBank subject must contain a topic", topics.isNotEmpty())
                    field("selectedGroup").set(activity, groupId)
                    field("selectedTopic").set(activity, topics.first() as String)
                    field("selectedSubtopic").set(activity, "Regression subtopic")
                    field("selectedTests").set(activity, emptyList<Any>())

                    activity.onBackPressedDispatcher.onBackPressed()
                    assertNotNull("Back from tests must return to the subtopic list", field("selectedTopic").get(activity))
                    assertNull("Back from tests must clear the test list", field("selectedTests").get(activity))
                    assertEquals("Back from tests must preserve the selected subtopic", "Regression subtopic", field("selectedSubtopic").get(activity))
                    activity.onBackPressedDispatcher.onBackPressed()
                    assertNull("Back from subtopic must clear only the subtopic", field("selectedSubtopic").get(activity))
                    assertNotNull("Back from subtopic must preserve its topic", field("selectedTopic").get(activity))
                    activity.onBackPressedDispatcher.onBackPressed()
                    assertNull("Back from topic must return to the subject list", field("selectedTopic").get(activity))
                    assertEquals(groupId, field("selectedGroup").get(activity))
                    activity.onBackPressedDispatcher.onBackPressed()
                    assertNull("Back from subject must return to exam overview", field("selectedGroup").get(activity))
                    assertFalse("Back within QBank must not finish the Activity", activity.isFinishing)
                }
            }
        } finally {
            setBenExamProfile(context, oldProfile)
            preferences.edit().let {
                if (oldTrack == null) it.remove("active_track") else it.putString("active_track", oldTrack)
                it.apply()
            }
        }
    }
}
