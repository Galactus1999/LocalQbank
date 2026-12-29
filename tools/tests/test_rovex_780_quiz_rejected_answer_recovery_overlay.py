#!/usr/bin/env python3
"""Source contract test for Phase 780 duplicate-answer recovery overlay."""
from pathlib import Path
import tempfile
import importlib.util

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("phase780", ROOT / ".github/ci/rovex_780_quiz_rejected_answer_recovery_overlay.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

def main():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        base = root / "app/src/main/java/com/localqbank/library"
        tests = root / "app/src/test/java/com/localqbank/library"
        base.mkdir(parents=True); tests.mkdir(parents=True)
        (base / "QuizViewModel.kt").write_text("    fun answer(question: Question, label: String, practiceMode: Boolean, examMode: Boolean): QuizAnswerUseCase.Result {")
        (base / "QuizAnswerInteractionController.kt").write_text("""                viewModel.answer(question, label, practiceMode, examMode)
    private val contentProvider: () -> ViewGroup,
    private val onAccepted: (Question, String, QuizAnswerUseCase.Result) -> Unit
                if (result.accepted) onAccepted(question, label, result)""")
        (base / "QuizActivity.kt").write_text("    private val answerController by lazy { QuizAnswerInteractionController(this, quizViewModel, ::recordCurrentTimeForAnswer, contentProvider = { content }) { q, label, outcome -> answerFeedbackController.handleAcceptedAnswer(q, label, outcome) } }")
        module.patch(root)
        for name in ("QuizViewModel.kt", "QuizAnswerInteractionController.kt", "QuizActivity.kt"):
            before = (base / name).read_text()
            module.patch(root)
            assert (base / name).read_text() == before, f"not idempotent: {name}"
        assert (tests / "QuizRejectedAnswerRecoverySourceTest.kt").is_file()
    print("PASS: Phase 780 patch anchors, source-test generation and idempotence.")

if __name__ == "__main__":
    main()
