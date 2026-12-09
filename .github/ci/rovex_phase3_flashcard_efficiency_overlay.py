#!/usr/bin/env python3
"""v8.3.717: coalesce redundant Flashcard refreshes and batch category unsuspend."""
import sys
from pathlib import Path

root = Path(sys.argv[1]).resolve()

def replace_once(path: Path, old: str, new: str, label: str) -> None:
    text = path.read_text()
    count = text.count(old)
    if count != 1:
        raise SystemExit(f"{label} anchor mismatch: expected exactly one, found {count}")
    path.write_text(text.replace(old, new, 1))

gradle = root / "app/build.gradle.kts"
g = gradle.read_text()
if 'versionCode = 802' not in g or 'versionName = "8.3.716"' not in g:
    raise SystemExit("Refusing unexpected baseline; expected v8.3.716 / code 802")
g = g.replace('versionCode = 802', 'versionCode = 803', 1)
g = g.replace('versionName = "8.3.716"', 'versionName = "8.3.717"', 1)
gradle.write_text(g)

db_path = root / "app/src/main/java/com/localqbank/library/FlashcardDb.kt"
replace_once(
    db_path,
    '    fun deleteSource(sourceFile:String):Int{',
    '''    /**
     * Unsuspend every deck in a named category with one set-based SQLite update.
     * Escape LIKE metacharacters so category names containing %, _ or \\ remain literal.
     */
    fun unsuspendDeckTree(categoryName: String): Int {
        val name = categoryName.trim()
        if (name.isBlank()) return 0
        val escaped = name.replace("\\\\", "\\\\\\\\").replace("%", "\\\\%").replace("_", "\\\\_")
        val statement = db.compileStatement(
            "UPDATE card SET suspended=0 WHERE deck_id IN (SELECT id FROM deck WHERE name=? OR name LIKE ? ESCAPE '\\\\')"
        )
        val changed = try {
            db.beginTransaction()
            try {
                statement.bindString(1, name)
                statement.bindString(2, escaped + "::%")
                val count = statement.executeUpdateDelete()
                db.setTransactionSuccessful()
                count
            } finally {
                db.endTransaction()
            }
        } finally {
            statement.close()
        }
        if (changed > 0) AppState.changed()
        return changed
    }

    fun deleteSource(sourceFile:String):Int{''',
    "set-based category unsuspend"
)

repo_path = root / "app/src/main/java/com/localqbank/library/FlashcardReviewRepository.kt"
replace_once(
    repo_path,
    '    fun unsuspendDeck(deckId: Long, includeChildren: Boolean = false): Int\n',
    '    fun unsuspendDeck(deckId: Long, includeChildren: Boolean = false): Int\n    fun unsuspendDeckTree(categoryName: String): Int\n',
    "repository category-unsuspend contract"
)
replace_once(
    repo_path,
    '    override fun unsuspendDeck(deckId: Long, includeChildren: Boolean) = db.unsuspendDeck(deckId, includeChildren)\n',
    '    override fun unsuspendDeck(deckId: Long, includeChildren: Boolean) = db.unsuspendDeck(deckId, includeChildren)\n    override fun unsuspendDeckTree(categoryName: String) = db.unsuspendDeckTree(categoryName)\n',
    "SQLite repository category-unsuspend implementation"
)

vm_path = root / "app/src/main/java/com/localqbank/library/FlashcardViewModel.kt"
vm = vm_path.read_text()
replace_once(
    vm_path,
    'import kotlinx.coroutines.Dispatchers\n',
    'import kotlinx.coroutines.CancellationException\nimport kotlinx.coroutines.Dispatchers\nimport kotlinx.coroutines.Job\n',
    "ViewModel coroutine imports"
)
replace_once(
    vm_path,
    'import kotlinx.coroutines.flow.update\n',
    'import kotlinx.coroutines.flow.update\nimport java.util.concurrent.atomic.AtomicLong\n',
    "ViewModel refresh generation import"
)
replace_once(
    vm_path,
    '    private val repositoryMutex = Mutex()\n',
    '''    private val repositoryMutex = Mutex()
    // onCreate, onResume and AppState notifications can request the same snapshot.
    // Cancel queued obsolete reads and fence completion of a blocking read that cannot
    // be interrupted while SQLite is executing.
    private val refreshGeneration = AtomicLong(0L)
    private var refreshJob: Job? = null
''',
    "latest-refresh-wins state"
)
replace_once(
    vm_path,
    '''    fun refresh() {
        setLoading()
        viewModelScope.launch(Dispatchers.IO) {
            resultOf {
                repositoryMutex.withLock { readState() }
            }.onSuccess { state ->
                _uiState.value = state
            }.onFailure { error ->
                _uiState.update {
                    it.copy(
                        loading = false,
                        error = error.message ?: error.javaClass.simpleName
                    )
                }
            }
        }
    }
''',
    '''    fun refresh() {
        val request = refreshGeneration.incrementAndGet()
        refreshJob?.cancel()
        setLoading()
        refreshJob = viewModelScope.launch(Dispatchers.IO) {
            try {
                val state = repositoryMutex.withLock {
                    // A newer refresh may have arrived while this request waited for
                    // the repository. Do not spend another full snapshot reading SQLite.
                    if (request != refreshGeneration.get()) null else readState()
                }
                // A blocking SQLite read may finish after cancellation. Never let its
                // stale result overwrite the newest requested state.
                if (request == refreshGeneration.get() && state != null) {
                    _uiState.value = state
                }
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (error: Exception) {
                if (request == refreshGeneration.get()) {
                    _uiState.update {
                        it.copy(
                            loading = false,
                            error = error.message ?: error.javaClass.simpleName
                        )
                    }
                }
            }
        }
    }
''',
    "coalesced latest-wins refresh"
)

# Add a single repository/ViewModel operation for an entire category.
replace_once(
    vm_path,
    '    fun deleteDeck(deckId: Long, includeSubdecks: Boolean, callback: (Int) -> Unit) {',
    '''    fun unsuspendDeckTree(categoryName: String, callback: (Int) -> Unit) {
        setLoading()
        viewModelScope.launch(Dispatchers.IO) {
            resultOf {
                repositoryMutex.withLock {
                    val count = repository.unsuspendDeckTree(categoryName)
                    count to readState()
                }
            }.onSuccess { (count, state) ->
                _uiState.value = state
                withContext(Dispatchers.Main.immediate) { callback(count) }
            }.onFailure { error ->
                _uiState.update {
                    it.copy(loading = false, error = error.message ?: error.javaClass.simpleName)
                }
                withContext(Dispatchers.Main.immediate) { callback(0) }
            }
        }
    }

    fun deleteDeck(deckId: Long, includeSubdecks: Boolean, callback: (Int) -> Unit) {''',
    "single category unsuspend ViewModel action"
)

activity_path = root / "app/src/main/java/com/localqbank/library/FlashcardActivity.kt"
replace_once(
    activity_path,
    '''            if(hasChildren && own==null) sheetCard(body,"Unsuspend subdecks","Restore cards across this category"){d->val count=n.children.sumOf{it.deck?.count?:0};n.children.forEach{it.deck?.let{x->flashcardViewModel.unsuspendDeck(x.id,false){}}};Toast.makeText(this,"Unsuspended cards in $count-card category",Toast.LENGTH_SHORT).show();d.dismiss();flashcardViewModel.refresh()}''',
    '''            if(hasChildren && own==null) sheetCard(body,"Unsuspend subdecks","Restore cards across this category"){d->
                flashcardViewModel.unsuspendDeckTree(n.full){count->
                    Toast.makeText(this,"Unsuspended $count card(s)",Toast.LENGTH_SHORT).show()
                    d.dismiss()
                }
            }''',
    "replace per-child unsuspend fan-out"
)

test_path = root / "app/src/test/java/com/localqbank/library/FlashcardEfficiencyRegressionSourceTest.kt"
test_path.parent.mkdir(parents=True, exist_ok=True)
test_path.write_text("""package com.localqbank.library

import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.File

class FlashcardEfficiencyRegressionSourceTest {
    private fun source(name: String): String =
        File("src/main/java/com/localqbank/library/$name").readText()

    @Test
    fun refreshUsesLatestRequestWinsAndRejectsStaleSnapshots() {
        val vm = source("FlashcardViewModel.kt")
        assertTrue(vm.contains("refreshGeneration.incrementAndGet()"))
        assertTrue(vm.contains("refreshJob?.cancel()"))
        assertTrue(vm.contains("request != refreshGeneration.get()"))
        assertTrue(vm.contains("request == refreshGeneration.get() && state != null"))
    }

    @Test
    fun categoryUnsuspendUsesOneSetBasedRepositoryOperation() {
        val activity = source("FlashcardActivity.kt")
        val vm = source("FlashcardViewModel.kt")
        val repository = source("FlashcardReviewRepository.kt")
        val db = source("FlashcardDb.kt")
        assertTrue(activity.contains("flashcardViewModel.unsuspendDeckTree(n.full)"))
        assertFalse(activity.contains("n.children.forEach{it.deck?.let{x->flashcardViewModel.unsuspendDeck"))
        assertTrue(vm.contains("repository.unsuspendDeckTree(categoryName)"))
        assertTrue(repository.contains("override fun unsuspendDeckTree(categoryName: String)"))
        assertTrue(db.contains("UPDATE card SET suspended=0 WHERE deck_id IN"))
        assertTrue(db.contains("executeUpdateDelete()"))
    }
}
""")

# Fail closed on accidental partial application.
assert "versionCode = 803" in gradle.read_text()
assert "versionName = \"8.3.717\"" in gradle.read_text()
assert "refreshGeneration.incrementAndGet()" in vm_path.read_text()
assert "flashcardViewModel.unsuspendDeckTree(n.full)" in activity_path.read_text()
assert "n.children.forEach{it.deck?.let{x->flashcardViewModel.unsuspendDeck" not in activity_path.read_text()
print("PASS: v8.3.717 Flashcard refresh coalescing and category batch-unsuspend overlay.")
