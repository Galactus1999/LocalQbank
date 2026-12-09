#!/usr/bin/env python3
"""Phase 7: collapse flashcard library refresh fan-out into one bounded dashboard snapshot."""
from pathlib import Path
import sys
root = Path(sys.argv[1])

def patch(rel, old, new, label):
    p = root / rel
    s = p.read_text()
    n = s.count(old)
    if n != 1:
        raise SystemExit(f"{label}: expected exactly one match, found {n} in {rel}")
    p.write_text(s.replace(old, new, 1))

base = "app/src/main/java/com/localqbank/library/"
patch(base + "FlashcardDb.kt",
'''    data class DueStats(val due:Int,val learning:Int,val hard:Int,val good:Int,val easy:Int)
''',
'''    data class DueStats(val due:Int,val learning:Int,val hard:Int,val good:Int,val easy:Int)
    data class DashboardSnapshot(
        val decks: List<Deck>, val dueStats: DueStats, val reviewCount: Int,
        val bookmarkCount: Int, val reviewedToday: Int, val totalReviews: Int,
        val allCardCount: Int, val dailyNewLimit: Int, val dailyReviewLimit: Int,
        val settings: Map<String, String>, val modeCounts: Map<String, Int>,
        val deckDueStats: Map<Long, DueStats>
    )
''', "dashboard snapshot contract")

patch(base + "FlashcardDb.kt",
'''    fun decks():List<Deck> = db.rawQuery("SELECT id,name,card_count,source_file FROM deck ORDER BY name COLLATE NOCASE",null).use{c->buildList{while(c.moveToNext()){val name=c.getString(1);val parts=name.split("::");add(Deck(c.getLong(0),name,c.getInt(2),c.getString(3),parts.size-1,parts.dropLast(1).joinToString("::").ifBlank{null}))}}}
''',
'''    /** One bounded library snapshot. Daily limits are shared and due statistics are grouped by deck,
     * replacing repeated mode-count query families and the per-deck due-statistics N+1 scan. */
    fun dashboardSnapshot(): DashboardSnapshot {
        val now = System.currentTimeMillis()
        val start = java.util.Calendar.getInstance().apply {
            set(java.util.Calendar.HOUR_OF_DAY, 0); set(java.util.Calendar.MINUTE, 0)
            set(java.util.Calendar.SECOND, 0); set(java.util.Calendar.MILLISECOND, 0)
        }.timeInMillis
        val today = java.text.SimpleDateFormat("yyyy-MM-dd", java.util.Locale.US).format(java.util.Date())
        val settings = settingsSnapshot()
        fun settingInt(key: String, default: Int) = settings[key]?.toIntOrNull() ?: default
        val decks = decks()
        val dueByDeck = LinkedHashMap<Long, DueStats>()
        var dueTotal = 0; var learningTotal = 0; var hardTotal = 0; var goodTotal = 0; var easyTotal = 0
        db.rawQuery(
            "SELECT deck_id, SUM(CASE WHEN due<=? THEN 1 ELSE 0 END), " +
                "SUM(CASE WHEN due<=? AND (interval<=0 OR (lapses>0 AND interval<=1)) THEN 1 ELSE 0 END), " +
                "SUM(CASE WHEN due<=? AND NOT (interval<=0 OR (lapses>0 AND interval<=1)) AND ease<2.2 THEN 1 ELSE 0 END), " +
                "SUM(CASE WHEN due<=? AND NOT (interval<=0 OR (lapses>0 AND interval<=1)) AND ease>=2.7 THEN 1 ELSE 0 END), " +
                "SUM(CASE WHEN due<=? AND NOT (interval<=0 OR (lapses>0 AND interval<=1)) AND ease>=2.2 AND ease<2.7 THEN 1 ELSE 0 END) " +
                "FROM card GROUP BY deck_id",
            arrayOf(now.toString(), now.toString(), now.toString(), now.toString(), now.toString())
        ).use { c ->
            while (c.moveToNext()) {
                val stats = DueStats(c.getLong(1).toInt(), c.getLong(2).toInt(), c.getLong(3).toInt(), c.getLong(5).toInt(), c.getLong(4).toInt())
                dueByDeck[c.getLong(0)] = stats
                dueTotal += stats.due; learningTotal += stats.learning; hardTotal += stats.hard
                goodTotal += stats.good; easyTotal += stats.easy
            }
        }
        val cardCounts = IntArray(8)
        db.rawQuery(
            "SELECT " +
                "COALESCE(SUM(CASE WHEN due<=? AND suspended=0 THEN 1 ELSE 0 END),0)," +
                "COALESCE(SUM(CASE WHEN bookmarked=1 THEN 1 ELSE 0 END),0)," +
                "COALESCE(SUM(CASE WHEN suspended=0 THEN 1 ELSE 0 END),0)," +
                "COALESCE(SUM(CASE WHEN last_rating=2 AND suspended=0 THEN 1 ELSE 0 END),0)," +
                "COALESCE(SUM(CASE WHEN last_rating=1 AND suspended=0 THEN 1 ELSE 0 END),0)," +
                "COALESCE(SUM(CASE WHEN reps=0 AND suspended=0 THEN 1 ELSE 0 END),0)," +
                "COALESCE(SUM(CASE WHEN marked=1 AND suspended=0 THEN 1 ELSE 0 END),0)," +
                "COALESCE(SUM(CASE WHEN bookmarked=1 AND suspended=0 THEN 1 ELSE 0 END),0) FROM card",
            arrayOf(now.toString())
        ).use { c -> if (c.moveToFirst()) for (i in cardCounts.indices) cardCounts[i] = c.getInt(i) }
        var totalReviews = 0; var reviewedToday = 0; var dailyReviewCount = 0; var dailyNewCount = 0
        db.rawQuery(
            "SELECT COUNT(*), SUM(CASE WHEN reviewed_at>=? THEN 1 ELSE 0 END), " +
                "SUM(CASE WHEN reviewed_at>=? AND old_interval>0 THEN 1 ELSE 0 END), " +
                "SUM(CASE WHEN reviewed_at>=? AND old_interval=0 THEN 1 ELSE 0 END) FROM review_log",
            arrayOf(start.toString(), start.toString(), start.toString())
        ).use { c -> if (c.moveToFirst()) {
            totalReviews = c.getInt(0); reviewedToday = c.getInt(1)
            dailyReviewCount = c.getInt(2); dailyNewCount = c.getInt(3)
        } }
        val overridesActive = settings["today_override_date"] == today
        fun effectiveLimit(normalKey: String, todayKey: String, default: Int): Int {
            val normal = settingInt(normalKey, default).coerceAtLeast(0)
            if (!overridesActive) return normal
            val override = settingInt(todayKey, 0)
            return if (override > 0) override else normal
        }
        val totalLeft = (effectiveLimit("max_cards_per_day", "today_total_limit", 300) - reviewedToday).coerceAtLeast(0)
        val reviewLeft = minOf((effectiveLimit("max_reviews_per_day", "today_review_limit", 200) - dailyReviewCount).coerceAtLeast(0), totalLeft)
        val newLeft = minOf((effectiveLimit("new_per_day", "today_new_limit", 30) - dailyNewCount).coerceAtLeast(0), totalLeft)
        val modes = linkedMapOf(
            "due" to minOf(cardCounts[0], reviewLeft), "all" to cardCounts[2],
            "hard" to cardCounts[3], "again" to cardCounts[4], "unseen" to minOf(cardCounts[5], newLeft),
            "marked" to cardCounts[6], "bookmarked" to cardCounts[7]
        )
        return DashboardSnapshot(
            decks, DueStats(dueTotal, learningTotal, hardTotal, goodTotal, easyTotal),
            cardCounts[0], cardCounts[1], reviewedToday, totalReviews, cardCounts[2],
            settingInt("new_per_day", 30), settingInt("max_reviews_per_day", 200),
            settings, modes, dueByDeck
        )
    }

    fun decks():List<Deck> = db.rawQuery("SELECT id,name,card_count,source_file FROM deck ORDER BY name COLLATE NOCASE",null).use{c->buildList{while(c.moveToNext()){val name=c.getString(1);val parts=name.split("::");add(Deck(c.getLong(0),name,c.getInt(2),c.getString(3),parts.size-1,parts.dropLast(1).joinToString("::").ifBlank{null}))}}}
''', "single-pass dashboard snapshot")

patch(base + "FlashcardReviewRepository.kt",
'''    fun decks(): List<FlashcardDb.Deck>
''',
'''    fun dashboardSnapshot(): FlashcardDb.DashboardSnapshot
    fun decks(): List<FlashcardDb.Deck>
''', "repository snapshot contract")
patch(base + "FlashcardReviewRepository.kt",
'''    override fun decks() = db.decks()
''',
'''    override fun dashboardSnapshot() = db.dashboardSnapshot()
    override fun decks() = db.decks()
''', "repository snapshot implementation")

patch(base + "FlashcardViewModel.kt",
'''    private suspend fun readState(): FlashcardUiState {
        val decks = repository.decks()
        return FlashcardUiState(
            decks = decks,
            reviewCount = repository.reviewCount(),
            bookmarkCount = repository.bookmarkCount(),
            dueStats = repository.dueStatsAll(),
            reviewedToday = repository.reviewedToday(),
            totalReviews = repository.totalReviews(),
            allCardCount = repository.modeCount("all"),
            dailyNewLimit = repository.settingInt("new_per_day", 30),
            dailyReviewLimit = repository.settingInt("max_reviews_per_day", 200),
            settings = repository.settingsSnapshot(),
            modeCounts = listOf("due", "all", "unseen", "hard", "again", "bookmarked", "marked")
                .associateWith { mode -> repository.modeCount(mode) },
            deckDueStats = decks.associate { deck -> deck.id to repository.dueStats(deck.id) },
            loading = false,
            error = null
        )
    }
''',
'''    private suspend fun readState(): FlashcardUiState {
        val snapshot = repository.dashboardSnapshot()
        return FlashcardUiState(
            decks = snapshot.decks,
            reviewCount = snapshot.reviewCount,
            bookmarkCount = snapshot.bookmarkCount,
            dueStats = snapshot.dueStats,
            reviewedToday = snapshot.reviewedToday,
            totalReviews = snapshot.totalReviews,
            allCardCount = snapshot.allCardCount,
            dailyNewLimit = snapshot.dailyNewLimit,
            dailyReviewLimit = snapshot.dailyReviewLimit,
            settings = snapshot.settings,
            modeCounts = snapshot.modeCounts,
            deckDueStats = snapshot.deckDueStats,
            loading = false,
            error = null
        )
    }
''', "viewmodel snapshot consumer")

test = '''package com.localqbank.library

import java.io.File
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class FlashcardDashboardSnapshotRegressionTest {
    private fun source(path: String): String {
        val root = File(System.getProperty("user.dir"))
        val candidates = listOf(File(root, "src/main/$path"), File(root, "app/src/main/$path"))
        return candidates.firstOrNull { it.isFile }?.readText() ?: error("Missing $path")
    }
    @Test fun viewModelUsesOneRepositorySnapshotInsteadOfPerDeckQueries() {
        val vm = source("java/com/localqbank/library/FlashcardViewModel.kt")
        val body = vm.substringAfter("private suspend fun readState(): FlashcardUiState {").substringBefore("\\n    }")
        assertTrue(body.contains("repository.dashboardSnapshot()"))
        assertFalse(body.contains("repository.modeCount("))
        assertFalse(body.contains("repository.dueStats("))
    }
    @Test fun repositoryAndDatabaseExposeGroupedDashboardSnapshot() {
        val repo = source("java/com/localqbank/library/FlashcardReviewRepository.kt")
        val db = source("java/com/localqbank/library/FlashcardDb.kt")
        assertTrue(repo.contains("override fun dashboardSnapshot() = db.dashboardSnapshot()"))
        assertTrue(db.contains("FROM card GROUP BY deck_id"))
        assertTrue(db.contains("SUM(CASE WHEN last_rating=2 AND suspended=0"))
        assertTrue(db.contains("SUM(CASE WHEN reviewed_at>=? AND old_interval>0"))
    }
}
'''
tp = root / "app/src/test/java/com/localqbank/library/FlashcardDashboardSnapshotRegressionTest.kt"
tp.parent.mkdir(parents=True, exist_ok=True)
tp.write_text(test)

for gradle in root.glob("app/build.gradle*"):
    source = gradle.read_text()
    if 'versionCode = 806' in source and 'versionName = "8.3.720"' in source:
        gradle.write_text(source.replace("versionCode = 806", "versionCode = 807", 1).replace('versionName = "8.3.720"', 'versionName = "8.3.721"', 1))
        break
else:
    raise SystemExit("Expected v8.3.720/versionCode 806 declaration was not found")
print("PASS: Phase 7 flashcard dashboard snapshot overlay applied (v8.3.721 / 807)")
