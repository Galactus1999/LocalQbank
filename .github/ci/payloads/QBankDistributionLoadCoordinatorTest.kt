package com.localqbank.library

import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicInteger
import java.util.concurrent.atomic.AtomicReference
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class QBankDistributionLoadCoordinatorTest {
    @Test fun progressRefreshRebindsCachedIndexWithoutReclassification() {
        val ownerId = QBankDistributionLoadCoordinator.newOwnerId()
        val builds = AtomicInteger()
        val firstDone = CountDownLatch(1)
        val secondDone = CountDownLatch(1)
        val firstValue = AtomicReference<String>()
        val secondValue = AtomicReference<String>()
        val failure = AtomicReference<Throwable?>()
        QBankDistributionLoadCoordinator.submit(
            ownerId = ownerId,
            cacheKey = { "distribution-progress-rebind-contract" },
            ttlMs = 60_000L,
            rebind = { it },
            build = { _ -> builds.incrementAndGet(); "metadata-index" },
            onResult = { firstValue.set(it); firstDone.countDown() },
            onError = { failure.set(it); firstDone.countDown() }
        )
        assertTrue("initial index did not finish", firstDone.await(5, TimeUnit.SECONDS))
        QBankDistributionLoadCoordinator.submit(
            ownerId = ownerId,
            cacheKey = { "distribution-progress-rebind-contract" },
            ttlMs = 60_000L,
            rebind = { it + ":fresh-progress" },
            build = { _ -> builds.incrementAndGet(); "unexpected-rebuild" },
            onResult = { secondValue.set(it); secondDone.countDown() },
            onError = { failure.set(it); secondDone.countDown() }
        )
        assertTrue("progress rebind did not finish", secondDone.await(5, TimeUnit.SECONDS))
        failure.get()?.let { throw AssertionError("pipeline failed", it) }
        assertEquals("metadata-index", firstValue.get())
        assertEquals("metadata-index:fresh-progress", secondValue.get())
        assertEquals("progress-only refresh must not reclassify metadata", 1, builds.get())
    }

    @Test fun newestRequestSupersedesAndPreventsOldResultPublication() {
        val ownerId = QBankDistributionLoadCoordinator.newOwnerId()
        val started = CountDownLatch(1)
        val newestDone = CountDownLatch(1)
        val published = java.util.Collections.synchronizedList(mutableListOf<String>())
        val failure = AtomicReference<Throwable?>()
        QBankDistributionLoadCoordinator.submit(
            ownerId = ownerId,
            cacheKey = { "distribution-cancel-old" },
            ttlMs = 0L,
            rebind = { it },
            build = { ensureActive ->
                started.countDown()
                while (true) {
                    ensureActive()
                    Thread.sleep(5L)
                }
                @Suppress("UNREACHABLE_CODE")
                "old"
            },
            onResult = { published.add(it) },
            onError = { failure.set(it) }
        )
        assertTrue("old request did not start", started.await(5, TimeUnit.SECONDS))
        QBankDistributionLoadCoordinator.submit(
            ownerId = ownerId,
            cacheKey = { "distribution-cancel-new" },
            ttlMs = 0L,
            rebind = { it },
            build = { _ -> "new" },
            onResult = { published.add(it); newestDone.countDown() },
            onError = { failure.set(it); newestDone.countDown() }
        )
        assertTrue("new request did not finish", newestDone.await(5, TimeUnit.SECONDS))
        failure.get()?.let { throw AssertionError("pipeline failed", it) }
        assertEquals(listOf("new"), published.toList())
    }
}
