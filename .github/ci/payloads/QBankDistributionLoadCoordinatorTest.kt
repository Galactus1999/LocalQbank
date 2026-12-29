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
            cacheKey = { _ -> "distribution-progress-rebind-contract" },
            ttlMs = 60_000L,
            rebind = { it, _ -> it },
            build = { _ -> builds.incrementAndGet(); "metadata-index" },
            onResult = { firstValue.set(it); firstDone.countDown() },
            onError = { failure.set(it); firstDone.countDown() }
        )
        assertTrue("initial index did not finish", firstDone.await(5, TimeUnit.SECONDS))
        QBankDistributionLoadCoordinator.submit(
            ownerId = ownerId,
            cacheKey = { _ -> "distribution-progress-rebind-contract" },
            ttlMs = 60_000L,
            rebind = { it, _ -> it + ":fresh-progress" },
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

    @Test fun independentVisibleOwnersDoNotCancelEachOther() {
        val firstOwner = QBankDistributionLoadCoordinator.newOwnerId()
        val secondOwner = QBankDistributionLoadCoordinator.newOwnerId()
        val firstStarted = CountDownLatch(1)
        val bothDone = CountDownLatch(2)
        val published = java.util.Collections.synchronizedList(mutableListOf<String>())
        val failure = AtomicReference<Throwable?>()
        QBankDistributionLoadCoordinator.submit(
            ownerId = firstOwner,
            cacheKey = { _ -> "distribution-owner-one" },
            ttlMs = 0L,
            rebind = { it, _ -> it },
            build = { ensureActive ->
                firstStarted.countDown()
                repeat(8) { ensureActive(); Thread.sleep(5L) }
                "owner-one"
            },
            onResult = { published.add(it); bothDone.countDown() },
            onError = { failure.set(it); bothDone.countDown() }
        )
        assertTrue("first owner did not start", firstStarted.await(5, TimeUnit.SECONDS))
        QBankDistributionLoadCoordinator.submit(
            ownerId = secondOwner,
            cacheKey = { _ -> "distribution-owner-two" },
            ttlMs = 0L,
            rebind = { it, _ -> it },
            build = { _ -> "owner-two" },
            onResult = { published.add(it); bothDone.countDown() },
            onError = { failure.set(it); bothDone.countDown() }
        )
        assertTrue("independent owners did not both finish", bothDone.await(5, TimeUnit.SECONDS))
        failure.get()?.let { throw AssertionError("pipeline failed", it) }
        assertEquals(setOf("owner-one", "owner-two"), published.toSet())
    }

    @Test fun newestRequestSupersedesAndPreventsOldResultPublication() {
        val ownerId = QBankDistributionLoadCoordinator.newOwnerId()
        val started = CountDownLatch(1)
        val newestDone = CountDownLatch(1)
        val published = java.util.Collections.synchronizedList(mutableListOf<String>())
        val failure = AtomicReference<Throwable?>()
        QBankDistributionLoadCoordinator.submit(
            ownerId = ownerId,
            cacheKey = { _ -> "distribution-cancel-old" },
            ttlMs = 0L,
            rebind = { it, _ -> it },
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
            cacheKey = { _ -> "distribution-cancel-new" },
            ttlMs = 0L,
            rebind = { it, _ -> it },
            build = { _ -> "new" },
            onResult = { published.add(it); newestDone.countDown() },
            onError = { failure.set(it); newestDone.countDown() }
        )
        assertTrue("new request did not finish", newestDone.await(5, TimeUnit.SECONDS))
        failure.get()?.let { throw AssertionError("pipeline failed", it) }
        assertEquals(listOf("new"), published.toList())
    }
}
