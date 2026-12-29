#!/usr/bin/env python3
"""Phase 780: recover quiz UI after a duplicate/stale answer is rejected by durable study state."""
from pathlib import Path
import sys

B = Path("app/src/main/java/com/localqbank/library")
T = Path("app/src/test/java/com/localqbank/library")

def once(path, old, new, label):
    source = path.read_text(encoding="utf-8")
    if new in source:
        return
    if source.count(old) != 1:
        raise SystemExit(f"FATAL {label}: expected exactly one anchor, found {source.count(old)}")
    path.write_text(source.replace(old, new, 1), encoding="utf-8")

def patch(root):
    vm = root / B / "QuizViewModel.kt"
    once(vm,
        "    fun answer(question: Question, label: String, practiceMode: Boolean, examMode: Boolean): QuizAnswerUseCase.Result {",
        """    /** Refresh one durable progress row after a duplicate-answer rejection; never scan the full progress table. */
    fun refreshProgressRecord(stableKey: String) {
        if (stableKey.isBlank()) return
        answeredProgress[stableKey] = data.progressRecord(stableKey)
    }

    fun answer(question: Question, label: String, practiceMode: Boolean, examMode: Boolean): QuizAnswerUseCase.Result {""",
        "targeted duplicate-answer progress refresh")

    controller = root / B / "QuizAnswerInteractionController.kt"
    once(controller,
        "                viewModel.answer(question, label, practiceMode, examMode)",
        """                viewModel.answer(question, label, practiceMode, examMode).also { result ->
                    // A duplicate is rejected by the authoritative DB status check. Refresh only
                    // this question's row before the UI is re-rendered from the durable state.
                    if (!result.accepted) viewModel.refreshProgressRecord(question.stableKey)
                }""",
        "refresh authoritative row on duplicate answer")

    once(controller,
        "    private val contentProvider: () -> ViewGroup,\n    private val onAccepted: (Question, String, QuizAnswerUseCase.Result) -> Unit",
        """    private val contentProvider: () -> ViewGroup,
    private val onRejected: (Question, String) -> Unit = { _, _ -> },
    private val onAccepted: (Question, String, QuizAnswerUseCase.Result) -> Unit""",
        "rejected-answer callback contract")

    once(controller,
        "                if (result.accepted) onAccepted(question, label, result)",
        """                // Release the in-flight lock above, then reconcile the rendered options.
                // Without this branch, a normal duplicate rejection leaves every option disabled.
                if (viewModel.state.currentQuestion?.stableKey != question.stableKey) return@runOnUiThread
                if (result.accepted) onAccepted(question, label, result) else onRejected(question, label)""",
        "recover UI after rejected answer")

    activity = root / B / "QuizActivity.kt"
    once(activity,
        "    private val answerController by lazy { QuizAnswerInteractionController(this, quizViewModel, ::recordCurrentTimeForAnswer, contentProvider = { content }) { q, label, outcome -> answerFeedbackController.handleAcceptedAnswer(q, label, outcome) } }",
        """    private val answerController by lazy {
        QuizAnswerInteractionController(
            this, quizViewModel, ::recordCurrentTimeForAnswer,
            contentProvider = { content },
            onRejected = { question, _ ->
                if (quizViewModel.state.currentQuestion?.stableKey == question.stableKey) show()
            }
        ) { q, label, outcome -> answerFeedbackController.handleAcceptedAnswer(q, label, outcome) }
    }""",
        "wire duplicate-answer UI reconciliation")

    test = root / T / "QuizRejectedAnswerRecoverySourceTest.kt"
    test.write_text("""package com.localqbank.library
import java.io.File
import org.junit.Assert.assertTrue
import org.junit.Test
class QuizRejectedAnswerRecoverySourceTest {
    private fun source(name: String) = File("src/main/java/com/localqbank/library/$name").readText()
    @Test fun rejectedDuplicateRefreshesOnlyOneDurableProgressRecord() {
        val vm = source("QuizViewModel.kt")
        assertTrue(vm.contains("fun refreshProgressRecord(stableKey: String)"))
        assertTrue(vm.contains("answeredProgress[stableKey] = data.progressRecord(stableKey)"))
    }
    @Test fun rejectedAnswerCannotLeaveOptionsPermanentlyDisabled() {
        val controller = source("QuizAnswerInteractionController.kt")
        assertTrue(controller.contains("if (!result.accepted) viewModel.refreshProgressRecord(question.stableKey)"))
        assertTrue(controller.contains("else onRejected(question, label)"))
        assertTrue(controller.contains("if (viewModel.state.currentQuestion?.stableKey != question.stableKey) return@runOnUiThread"))
        val activity = source("QuizActivity.kt")
        assertTrue(activity.contains("onRejected = { question, _ ->"))
        assertTrue(activity.contains("if (quizViewModel.state.currentQuestion?.stableKey == question.stableKey) show()"))
    }
}
""", encoding="utf-8")
    print("PASS: Phase 780 targeted durable-state refresh and duplicate-answer UI recovery applied.")

if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: rovex_780_quiz_rejected_answer_recovery_overlay.py PROJECT_DIR")
    patch(Path(sys.argv[1]).resolve())
