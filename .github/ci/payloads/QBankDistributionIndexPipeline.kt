package com.localqbank.library

import android.content.Context
import android.os.Process
import android.util.Log
import java.util.LinkedHashMap
import java.util.Locale
import java.util.concurrent.CancellationException
import java.util.concurrent.FutureTask
import java.util.concurrent.LinkedBlockingQueue
import java.util.concurrent.ThreadPoolExecutor
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicLong

/**
 * Immutable distribution projection. It contains only test metadata/progress summaries,
 * never question bodies or duplicated question records.
 */
internal data class QBankDistributionBucket(
    val id: String,
    val name: String,
    val subtitle: String,
    val courses: List<String>,
    val topics: List<String>,
    val rows: List<DashboardTestRow>
)

internal data class QBankDistributionBuiltIndex(
    val buckets: List<QBankDistributionBucket>,
    val rowsByTopic: Map<Pair<String, String>, List<DashboardTestRow>>,
    val rowsBySubtopic: Map<Triple<String, String, String>, List<DashboardTestRow>>,
    val importedPathFacets: Map<String, List<Pair<String, List<DashboardTestRow>>>>,
    val rowsById: Map<String, DashboardTestRow>
)

internal data class QBankDistributionMetadataKey(
    val testId: String,
    val name: String,
    val path: String,
    val source: String
)

/**
 * Builds the taxonomy projection away from the Activity. Classification is a metadata-only
 * pass; the result can be rebound to fresh progress rows without repeating taxonomy work.
 */
internal class QBankDistributionIndexBuilder(context: Context) {
    private val app = context.applicationContext
    private val pathSeparator = Regex("[/\\\\|›>]+")

    fun metadataKey(
        rows: List<DashboardTestRow>,
        ensureActive: () -> Unit
    ): List<QBankDistributionMetadataKey> = buildList {
        rows.forEach { row ->
            ensureActive()
            add(QBankDistributionMetadataKey(row.testId, row.name, row.path, row.source))
        }
    }

    fun rebind(
        index: QBankDistributionBuiltIndex,
        latestRows: List<DashboardTestRow>,
        ensureActive: () -> Unit
    ): QBankDistributionBuiltIndex {
        val currentById = HashMap<String, DashboardTestRow>(latestRows.size)
        latestRows.forEach { row -> ensureActive(); currentById[row.testId] = row }
        fun current(rows: List<DashboardTestRow>): List<DashboardTestRow> = buildList {
            rows.forEach { row -> ensureActive(); currentById[row.testId]?.let(::add) }
        }
        return QBankDistributionBuiltIndex(
            buckets = index.buckets.map { bucket -> bucket.copy(rows = current(bucket.rows)) },
            rowsByTopic = index.rowsByTopic.mapValues { current(it.value) },
            rowsBySubtopic = index.rowsBySubtopic.mapValues { current(it.value) },
            importedPathFacets = index.importedPathFacets.mapValues { (_, facets) ->
                facets.map { (label, facetRows) -> label to current(facetRows) }
            },
            rowsById = currentById
        )
    }

    private fun hasSpecificTopicEvidence(match: MedicalTaxonomyMatch): Boolean {
        val node = match.node
        val terms = (listOf(node.topic, node.subtopic) + node.deepTopics + node.aliases)
            .map(MedicalTaxonomyRepository::normalize).filter { it.length >= 2 }.toSet()
        return match.matchedTerms.map(MedicalTaxonomyRepository::normalize).any { it in terms }
    }

    private fun hasSpecificSubtopicEvidence(match: MedicalTaxonomyMatch): Boolean {
        val node = match.node
        val terms = (listOf(node.subtopic) + node.deepTopics)
            .map(MedicalTaxonomyRepository::normalize).filter { it.length >= 2 }.toSet()
        return terms.isNotEmpty() && match.matchedTerms.map(MedicalTaxonomyRepository::normalize).any { it in terms }
    }

    fun build(
        active: QBankExamTrack,
        sourceRows: List<DashboardTestRow>,
        ensureActive: () -> Unit
    ): QBankDistributionBuiltIndex {
        val topicMatches = LinkedHashMap<String, Set<String>>()
        val subtopicTopics = LinkedHashMap<String, List<Pair<String, String>>>()
        val rowsById = LinkedHashMap<String, DashboardTestRow>(sourceRows.size)
        sourceRows.forEach { row -> ensureActive(); rowsById[row.testId] = row }
        val catalog = ExamQBankDistributionRepository.get(app)
        check(catalog.hasRequiredGroups(active)) { "The " + active.label + " topic catalogue failed its integrity check" }
        val medicalTaxonomy = if (active == QBankExamTrack.NEET_PG || active == QBankExamTrack.INI_CET)
            MedicalTaxonomyRepository.get(app) else null
        if (medicalTaxonomy != null) check(medicalTaxonomy.hasValidCurriculum()) {
            "The original 19-subject MBBS curriculum catalogue is incomplete or corrupted"
        }
        // Load and compile the vocabulary once per index build, never once per imported test.
        val mbbsVocabulary = if (medicalTaxonomy != null) MbbsSubjectVocabulary.load(app) else null

        val grouped: Map<String, List<DashboardTestRow>>
        val built: List<QBankDistributionBucket>
        if (active == QBankExamTrack.NEET_PG || active == QBankExamTrack.INI_CET) {
            val taxonomy = medicalTaxonomy ?: return QBankDistributionBuiltIndex(emptyList(), emptyMap(), emptyMap(), emptyMap(), rowsById)
            // Reuse the canonical label set for every row and for the final 19-subject projection.
            val canonicalSubjects = taxonomy.subjects()
            val assignments = sourceRows.mapNotNull { row ->
                ensureActive()
                val metadata = listOf(row.source, row.path, row.name).joinToString(" ")
                if (!catalog.isCompatibleTrack(active, metadata)) return@mapNotNull null
                val metadataSegments = buildList {
                    add(row.name)
                    add(row.source)
                    row.path.split(pathSeparator).map(String::trim).filter { it.length >= 3 }.forEach(::add)
                }.distinct()
                val candidates = ArrayList<MedicalTaxonomyMatch>()
                candidates.addAll(taxonomy.classify(metadata, 20))
                metadataSegments.forEach { segment ->
                    ensureActive()
                    candidates.addAll(taxonomy.search(segment, 12))
                }
                val ranked = candidates.groupBy { it.node.conceptId }.values.map { variants ->
                    val best = variants.maxBy { it.score }
                    best.copy(matchedTerms = variants.flatMap { it.matchedTerms }.distinct())
                }.sortedWith(compareByDescending<MedicalTaxonomyMatch> { it.score }.thenBy { it.node.path })
                val lexicalEvidence = mbbsVocabulary?.classify(metadata).orEmpty()
                if (ranked.isEmpty() && lexicalEvidence.isEmpty()) return@mapNotNull null
                val subjectScores = LinkedHashMap<String, Int>()
                ranked.groupBy { it.node.subject }.forEach { (subject, matches) ->
                    val specific = matches.filter(::hasSpecificTopicEvidence)
                    val evidence = (if (specific.isNotEmpty()) specific else matches)
                        .sortedByDescending { it.score }.take(3)
                    val best = evidence.firstOrNull()?.score ?: 0
                    val score = best + evidence.drop(1).sumOf { it.score / 4 } + if (specific.isNotEmpty()) 24 else 0
                    subjectScores[subject] = maxOf(subjectScores[subject] ?: 0, score)
                }
                lexicalEvidence.forEach { evidence ->
                    val canonicalSubject = MbbsSubjectVocabulary.resolveSubjectLabel(evidence.subject, canonicalSubjects)
                        ?: return@forEach
                    subjectScores[canonicalSubject] = maxOf(subjectScores[canonicalSubject] ?: 0, evidence.score)
                }
                val orderedSubjects = subjectScores.entries.sortedWith(
                    compareByDescending<Map.Entry<String, Int>> { it.value }.thenBy { it.key }
                )
                val winner = orderedSubjects.firstOrNull() ?: return@mapNotNull null
                val runnerUp = orderedSubjects.getOrNull(1)
                if (runnerUp != null && winner.value - runnerUp.value < 18) return@mapNotNull null
                val subject = winner.key
                val nodes = ranked.filter { it.node.subject == subject && hasSpecificTopicEvidence(it) }.map { it.node }
                topicMatches[row.testId] = nodes.map { it.topic }.toSet()
                subtopicTopics[row.testId] = ranked.asSequence()
                    .filter { it.node.subject == subject && hasSpecificSubtopicEvidence(it) }
                    .flatMap { match ->
                        (listOf(match.node.subtopic) + match.node.deepTopics).asSequence()
                            .filter(String::isNotBlank).map { it to match.node.topic }
                    }.distinct().toList()
                subject to row
            }
            grouped = assignments.groupBy({ it.first }, { it.second })
            built = canonicalSubjects.map { subject ->
                ensureActive()
                val nodes = taxonomy.nodesForSubject(subject)
                QBankDistributionBucket(
                    subject, subject,
                    if (active == QBankExamTrack.INI_CET) "Integrated MBBS • " + nodes.size + " curriculum nodes"
                    else "MBBS broad specialty • " + nodes.size + " curriculum nodes",
                    emptyList(), nodes.map { it.topic }.distinct(), grouped[subject].orEmpty()
                )
            }
        } else {
            val assignments = sourceRows.mapNotNull { row ->
                ensureActive()
                val metadata = listOf(row.source, row.path, row.name).joinToString(" ")
                val group = catalog.classifyGroup(active, metadata)?.group ?: return@mapNotNull null
                val matches = catalog.classify(active, metadata, 10, groupId = group.id)
                topicMatches[row.testId] = matches.map { it.topic.topic }.toSet()
                val subtopicMatches = catalog.classify(active, metadata, 10, requireSubtopicEvidence = true, groupId = group.id)
                subtopicTopics[row.testId] = subtopicMatches.map { it.topic.subtopic to it.topic.topic }
                group.id to row
            }
            grouped = assignments.groupBy({ it.first }, { it.second })
            built = catalog.groups(active).map { group ->
                ensureActive()
                QBankDistributionBucket(
                    group.id, group.name,
                    if (active == QBankExamTrack.INI_SS) group.courses.size.toString() + " course pathways"
                    else "Feeder: " + group.feederSpecialty,
                    group.courses, group.topics.map { it.topic }.distinct(), grouped[group.id].orEmpty()
                )
            }
        }

        val topicIndex = LinkedHashMap<Pair<String, String>, MutableList<DashboardTestRow>>()
        val subtopicIndex = LinkedHashMap<Triple<String, String, String>, MutableList<DashboardTestRow>>()
        built.forEach { bucket ->
            ensureActive()
            bucket.rows.forEach { row ->
                ensureActive()
                topicMatches[row.testId].orEmpty().forEach { topic ->
                    topicIndex.getOrPut(bucket.id to topic) { mutableListOf() }.add(row)
                }
                subtopicTopics[row.testId].orEmpty().forEach { (subtopic, topic) ->
                    subtopicIndex.getOrPut(Triple(bucket.id, topic, subtopic)) { mutableListOf() }.add(row)
                }
            }
        }

        val pathFacets = LinkedHashMap<String, List<Pair<String, List<DashboardTestRow>>>>()
        val allCatalogNodes = if (medicalTaxonomy == null) catalog.allTopics(active) else emptyList()
        built.forEach { bucket ->
            ensureActive()
            val known = bucket.topics.map { it.lowercase(Locale.ROOT) }.toMutableSet()
            if (medicalTaxonomy != null) {
                medicalTaxonomy.nodesForSubject(bucket.id).forEach { node ->
                    (listOf(node.topic, node.subtopic) + node.deepTopics + node.aliases)
                        .forEach { known.add(it.lowercase(Locale.ROOT)) }
                }
            } else {
                allCatalogNodes.filter { it.groupId == bucket.id }.forEach { node ->
                    (listOf(node.topic, node.subtopic) + node.keywords).forEach { known.add(it.lowercase(Locale.ROOT)) }
                }
            }
            val facets = LinkedHashMap<String, MutableList<DashboardTestRow>>()
            bucket.rows.forEach { row ->
                ensureActive()
                val label = row.path.split(pathSeparator).map(String::trim).lastOrNull().orEmpty()
                val normalized = label.lowercase(Locale.ROOT)
                if (label.length in 3..48 && '.' !in label && normalized !in known &&
                    normalized !in setOf("other", "misc", "unknown", "general")) {
                    facets.getOrPut(label) { mutableListOf() }.add(row)
                }
            }
            if (facets.isNotEmpty()) {
                pathFacets[bucket.id] = facets.entries.sortedBy { it.key.lowercase(Locale.ROOT) }
                    .map { it.key to it.value.toList() }
            }
        }
        ensureActive()
        return QBankDistributionBuiltIndex(
            built,
            topicIndex.mapValues { it.value.toList() },
            subtopicIndex.mapValues { it.value.toList() },
            pathFacets,
            rowsById
        )
    }
}

/**
 * Process-wide, latest-request-wins scheduler and bounded four-entry LRU index cache.
 * A new request interrupts superseded classification; stale results can never publish.
 */
internal object QBankDistributionLoadCoordinator {
    private data class CacheEntry(val value: Any, val createdAtMs: Long)
    private data class OwnerRequest(val id: Long, val task: FutureTask<Unit>)
    private val scheduleLock = Any()
    private val cacheLock = Any()
    private val sequence = AtomicLong(0L)
    private val ownerSequence = AtomicLong(0L)
    private val latestByOwner = HashMap<Long, OwnerRequest>()
    private val cache = LinkedHashMap<Any, CacheEntry>(8, 0.75f, true)
    private val executor = ThreadPoolExecutor(
        1, 1, 15L, TimeUnit.SECONDS, LinkedBlockingQueue<Runnable>(8)
    ) { runnable ->
        Thread(runnable, "qbank-distribution-index").apply { isDaemon = true }
    }

    private fun logCallbackFailure(message: String, error: Exception) {
        // android.util.Log is also a throwing stub in plain local JVM tests.
        try { Log.e("QBankDistribution", message, error) }
        catch (_: RuntimeException) { /* Logging must not escape a callback boundary. */ }
    }

    fun newOwnerId(): Long = ownerSequence.incrementAndGet()

    fun <T : Any> submit(
        ownerId: Long,
        cacheKey: (ensureActive: () -> Unit) -> Any,
        ttlMs: Long,
        rebind: (T, ensureActive: () -> Unit) -> T,
        build: (ensureActive: () -> Unit) -> T,
        onResult: (T) -> Unit,
        onError: (Exception) -> Unit
    ): Long {
        require(ownerId > 0L) { "A positive QBank distribution owner ID is required" }
        val requestId = sequence.incrementAndGet()
        val task = FutureTask<Unit> {
            try {
                // Best-effort only: Android's JVM unit-test stubs throw from this API.
                // A failed priority hint must never prevent index work or its callbacks.
                try { Process.setThreadPriority(Process.THREAD_PRIORITY_BACKGROUND) }
                catch (_: Exception) { /* Continue at the executor thread's default priority. */ }
                val checkActive = { ensureActive(ownerId, requestId) }
                checkActive()
                val key = cacheKey(checkActive)
                checkActive()
                val cached = synchronized(cacheLock) {
                    cache[key]?.takeIf { monotonicNowMs() - it.createdAtMs < ttlMs }?.value
                }
                @Suppress("UNCHECKED_CAST")
                val result = if (cached != null) rebind(cached as T, checkActive) else build(checkActive)
                ensureActive(ownerId, requestId)
                synchronized(cacheLock) {
                    cache[key] = CacheEntry(result, monotonicNowMs())
                    while (cache.size > 4) {
                        val eldest = cache.entries.iterator()
                        if (eldest.hasNext()) { eldest.next(); eldest.remove() } else break
                    }
                }
                if (isCurrent(ownerId, requestId)) {
                    try { onResult(result) }
                    catch (error: Exception) { logCallbackFailure("Index result callback failed", error) }
                }
            } catch (_: CancellationException) {
                // Superseded or stopped owners are intentionally silent.
            } catch (error: InterruptedException) {
                Thread.currentThread().interrupt()
                if (isCurrent(ownerId, requestId)) {
                    try { onError(error) }
                    catch (callbackError: Exception) { logCallbackFailure("Index interrupted callback failed", callbackError) }
                }
            } catch (error: Exception) {
                if (isCurrent(ownerId, requestId) && !Thread.currentThread().isInterrupted) {
                    try { onError(error) }
                    catch (callbackError: Exception) { logCallbackFailure("Index error callback failed", callbackError) }
                }
            } finally {
                synchronized(scheduleLock) {
                    if (latestByOwner[ownerId]?.id == requestId) latestByOwner.remove(ownerId)
                }
            }
        }

        var rejected: Exception? = null
        synchronized(scheduleLock) {
            latestByOwner.remove(ownerId)?.task?.cancel(true)
            executor.purge()
            latestByOwner[ownerId] = OwnerRequest(requestId, task)
            try {
                executor.execute(task)
            } catch (error: Exception) {
                latestByOwner.remove(ownerId)
                rejected = error
            }
        }
        rejected?.let { error ->
            try { onError(error) }
            catch (callbackError: Exception) { logCallbackFailure("Rejected-request callback failed", callbackError) }
        }
        return requestId
    }

    fun cancel(ownerId: Long, requestId: Long) = synchronized(scheduleLock) {
        val current = latestByOwner[ownerId]
        if (requestId != 0L && current?.id == requestId) {
            latestByOwner.remove(ownerId)
            current.task.cancel(true)
            executor.purge()
        }
    }

    fun ensureActive(ownerId: Long, requestId: Long) {
        if (Thread.currentThread().isInterrupted || !isCurrent(ownerId, requestId)) {
            throw CancellationException("Superseded QBank distribution build")
        }
    }

    private fun isCurrent(ownerId: Long, requestId: Long): Boolean =
        synchronized(scheduleLock) { latestByOwner[ownerId]?.id == requestId } &&
            !Thread.currentThread().isInterrupted

    private fun monotonicNowMs(): Long = System.nanoTime() / 1_000_000L
}
