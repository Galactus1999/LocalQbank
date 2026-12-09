#!/usr/bin/env python3
"""Phase 9: make QBank-to-Ben knowledge ingestion replay-safe and auditable."""
from pathlib import Path
import sys

root = Path(sys.argv[1])

def patch(rel, old, new, label):
    path = root / rel
    source = path.read_text()
    count = source.count(old)
    if count != 1:
        raise SystemExit(f"{label}: expected exactly one match, found {count} in {rel}")
    path.write_text(source.replace(old, new, 1))

base = "app/src/main/java/com/localqbank/library/"
patch(base + "BenLocalKnowledgeIndex.kt",
'''private class BenKnowledgeIndexDbHelper private constructor(context: Context) : SQLiteOpenHelper(context.applicationContext, "ben_knowledge_index.db", null, 1) {
    override fun onCreate(db: SQLiteDatabase) {
        db.enableWriteAheadLogging()
        db.execSQL("CREATE TABLE IF NOT EXISTS concept(id TEXT PRIMARY KEY, label TEXT NOT NULL, domains TEXT NOT NULL, seen INTEGER NOT NULL DEFAULT 0, wrong INTEGER NOT NULL DEFAULT 0)")
        db.execSQL("CREATE TABLE IF NOT EXISTS edge(source TEXT NOT NULL, target TEXT NOT NULL, weight INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(source,target))")
        db.execSQL("CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY, value TEXT NOT NULL)")
    }
    override fun onUpgrade(db: SQLiteDatabase, oldVersion: Int, newVersion: Int) = Unit
''',
'''private class BenKnowledgeIndexDbHelper private constructor(context: Context) : SQLiteOpenHelper(context.applicationContext, "ben_knowledge_index.db", null, 2) {
    override fun onCreate(db: SQLiteDatabase) {
        db.enableWriteAheadLogging()
        db.execSQL("CREATE TABLE IF NOT EXISTS concept(id TEXT PRIMARY KEY, label TEXT NOT NULL, domains TEXT NOT NULL, seen INTEGER NOT NULL DEFAULT 0, wrong INTEGER NOT NULL DEFAULT 0)")
        db.execSQL("CREATE TABLE IF NOT EXISTS edge(source TEXT NOT NULL, target TEXT NOT NULL, weight INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(source,target))")
        db.execSQL("CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY, value TEXT NOT NULL)")
        db.execSQL("CREATE TABLE IF NOT EXISTS observed_question(question_id INTEGER PRIMARY KEY, fingerprint TEXT NOT NULL, observed_at INTEGER NOT NULL)")
    }
    override fun onUpgrade(db: SQLiteDatabase, oldVersion: Int, newVersion: Int) {
        if (oldVersion < 2) {
            db.execSQL("CREATE TABLE IF NOT EXISTS observed_question(question_id INTEGER PRIMARY KEY, fingerprint TEXT NOT NULL, observed_at INTEGER NOT NULL)")
        }
    }
''', "knowledge index schema v2")

patch(base + "BenLocalKnowledgeIndex.kt",
'''        try {
            db.beginTransaction()
            var added = 0L
            observations.forEach { observation ->
                val normalized = observation.concepts.map(::normalize).filter { it.length >= 3 }.distinct().take(8)
                if (normalized.isEmpty()) return@forEach
                normalized.forEach { concept ->
''',
'''        try {
            db.beginTransaction()
            var added = 0L
            val insertObserved = db.compileStatement(
                "INSERT OR IGNORE INTO observed_question(question_id,fingerprint,observed_at) VALUES(?,?,?)"
            )
            observations.forEach { observation ->
                val normalized = observation.concepts.map(::normalize).filter { it.length >= 3 }.distinct().take(8)
                if (normalized.isEmpty()) return@forEach
                // The worker may be replayed after a process death between index commit and
                // cursor persistence. A stable question key makes this batch idempotent.
                val fingerprint = (normalized.sorted().joinToString("|") + "#" + observation.domains.sorted().joinToString("|"))
                insertObserved.clearBindings()
                insertObserved.bindLong(1, observation.questionId)
                insertObserved.bindString(2, fingerprint)
                insertObserved.bindLong(3, System.currentTimeMillis())
                if (insertObserved.executeInsert() == -1L) return@forEach
                normalized.forEach { concept ->
''', "idempotent observation insert")
patch(base + "BenLocalKnowledgeIndex.kt",
'''            val old = db.rawQuery("SELECT value FROM meta WHERE key='observations'", null).use { c -> if (c.moveToFirst()) c.getLong(0) else 0L }
            db.execSQL("INSERT OR REPLACE INTO meta(key,value) VALUES('observations',?)", arrayOf((old + added).coerceAtMost(1000000L).toString()))
''',
'''            val old = db.rawQuery("SELECT value FROM meta WHERE key='observations'", null).use { c -> if (c.moveToFirst()) c.getLong(0) else 0L }
            db.execSQL("INSERT OR REPLACE INTO meta(key,value) VALUES('observations',?)", arrayOf((old + added).coerceAtMost(1000000L).toString()))
            insertObserved.close()
''', "close observation statement")
patch(base + "BenLocalKnowledgeIndex.kt",
'''try { db.beginTransaction(); db.delete("edge", null, null); db.delete("concept", null, null); db.delete("meta", null, null); db.setTransactionSuccessful() }''',
'''try { db.beginTransaction(); db.delete("edge", null, null); db.delete("concept", null, null); db.delete("observed_question", null, null); db.delete("meta", null, null); db.setTransactionSuccessful() }''',
"reset observed question ledger")

test = '''package com.localqbank.library

import java.io.File
import org.junit.Assert.assertTrue
import org.junit.Test

class BenQBankLearningIdempotencyRegressionTest {
    private fun source(path: String): String {
        val root = File(System.getProperty("user.dir"))
        val candidates = listOf(File(root, "src/main/$path"), File(root, "app/src/main/$path"))
        return candidates.firstOrNull { it.isFile }?.readText() ?: error("Missing $path")
    }
    @Test fun knowledgeIndexUsesDurableQuestionLedgerAndMigration() {
        val index = source("java/com/localqbank/library/BenLocalKnowledgeIndex.kt")
        assertTrue(index.contains("ben_knowledge_index.db\\\", null, 2"))
        assertTrue(index.contains("CREATE TABLE IF NOT EXISTS observed_question(question_id INTEGER PRIMARY KEY"))
        assertTrue(index.contains("insertObserved.executeInsert() == -1L"))
        assertTrue(index.contains("db.delete(\\\"observed_question\\\", null, null)"))
    }
    @Test fun workerCommitsKnowledgeBeforePersistingResumeCursor() {
        val worker = source("java/com/localqbank/library/BenKnowledgeBuildWorker.kt")
        assertTrue(worker.indexOf("index.observeBatch(observations)") < worker.indexOf("putLong(\\\"last_question_id\\\", cursor)"))
        assertTrue(worker.contains("BATCH_SIZE = 48"))
        assertTrue(worker.contains("Dispatchers.IO"))
    }
}
'''
tp = root / "app/src/test/java/com/localqbank/library/BenQBankLearningIdempotencyRegressionTest.kt"
tp.parent.mkdir(parents=True, exist_ok=True)
tp.write_text(test)

for gradle in root.glob("app/build.gradle*"):
    source = gradle.read_text()
    if 'versionCode = 808' in source and 'versionName = "8.3.722"' in source:
        gradle.write_text(source.replace("versionCode = 808", "versionCode = 809", 1).replace('versionName = "8.3.722"', 'versionName = "8.3.723"', 1))
        break
else:
    raise SystemExit("Expected v8.3.722/versionCode 808 declaration was not found")
print("PASS: Phase 9 replay-safe QBank learning overlay applied (v8.3.723 / 809)")
