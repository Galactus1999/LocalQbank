package com.localqbank.library

import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Assume.assumeTrue
import org.junit.Test
import org.junit.runner.RunWith
import java.io.File

/** Seeds and verifies real app-private and flashcard-database data across an APK replacement. */
@RunWith(AndroidJUnit4::class)
class RovexUpgradeDataSentinelInstrumentedTest {
    private val sourceName = "__rovex_ci_upgrade_sentinel__"
    private val deckName = "Rovex CI Upgrade Sentinel"
    private val preferenceName = "rovex_ci_upgrade_sentinel"
    private val sentinel = "persisted-across-package-replacement-v1"

    private fun requirePhase(expected: String) {
        val actual = InstrumentationRegistry.getArguments().getString("rovex_upgrade_phase")
        assumeTrue("Sentinel runs only when explicitly selected by the release-upgrade smoke", actual == expected)
    }

    @Test fun seed() {
        requirePhase("seed")
        val context = InstrumentationRegistry.getInstrumentation().targetContext
        assertTrue(context.getSharedPreferences(preferenceName, 0).edit().putString("token", sentinel).commit())
        File(context.filesDir, ".rovex-ci-upgrade-sentinel").writeText(sentinel)
        val db = FlashcardDb(context)
        try {
            val deckId = db.upsertDeck(deckName, sourceName, 0)
            db.insertCard(deckId, "upgrade-sentinel-front", "upgrade-sentinel-back", "ci", 0)
            db.setDeckCount(deckId, 1)
        } finally { db.close() }
    }

    @Test fun verifyAndClean() {
        requirePhase("verify")
        val context = InstrumentationRegistry.getInstrumentation().targetContext
        assertEquals(sentinel, context.getSharedPreferences(preferenceName, 0).getString("token", null))
        assertEquals(sentinel, File(context.filesDir, ".rovex-ci-upgrade-sentinel").readText())
        val db = FlashcardDb(context)
        try {
            val deck = db.decks().firstOrNull { it.source == sourceName && it.name == deckName }
            assertNotNull("Flashcard deck did not survive APK replacement", deck)
            deck ?: return
            assertEquals(1, db.cardCount(deck.id))
            assertEquals("upgrade-sentinel-front", db.cardAt(deck.id, 0)?.front)
            assertEquals("upgrade-sentinel-back", db.cardAt(deck.id, 0)?.back)
            db.deleteSource(sourceName)
        } finally {
            db.close()
            context.getSharedPreferences(preferenceName, 0).edit().clear().commit()
            File(context.filesDir, ".rovex-ci-upgrade-sentinel").delete()
        }
    }
}
