#!/usr/bin/env python3
"""Phase 786 regression and idempotence tests."""
from pathlib import Path
import importlib.util
import tempfile

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("phase786", ROOT / ".github/ci/rovex_786_activity_lifecycle_scope_overlay.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

def main():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        base = root / module.BASE
        base.mkdir(parents=True)
        for name in module.ACTIVITIES:
            cleanup = "    override fun onDestroy() {startupScope.cancel(); executor.shutdownNow(); super.onDestroy() }\n" if name == "BenPdfImportActivity.kt" else "    override fun onDestroy() { startupScope.cancel(); super.onDestroy() }\n"
            (base / name).write_text(
                "package com.localqbank.library\nimport androidx.appcompat.app.AppCompatActivity\n"
                f"class {name.removesuffix('.kt')} : AppCompatActivity() {{\n"
                "    fun waitForStartup() { startupScope.launch { StartupCoordinator.awaitReady(applicationContext) } }\n"
                + cleanup + "}\n", encoding="utf-8")
        (base / "FlashcardStudyActivity.kt").write_text(
            "package com.localqbank.library\nimport android.content.Context\nimport android.content.Context\nclass FlashcardStudyActivity\n", encoding="utf-8")
        module.patch(root)
        for name in module.ACTIVITIES:
            source = (base / name).read_text(encoding="utf-8")
            assert "startupScope" not in source, name
            assert "lifecycleScope.launch" in source, name
            assert "import androidx.lifecycle.lifecycleScope" in source, name
            assert "import kotlinx.coroutines.launch" in source, name
            if name == "BenPdfImportActivity.kt":
                assert "executor.shutdownNow()" in source
        flashcard = (base / "FlashcardStudyActivity.kt").read_text(encoding="utf-8")
        assert flashcard.splitlines().count("import android.content.Context") == 1
        before = {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}
        module.patch(root)
        after = {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}
        assert before == after, "Phase 786 overlay is not idempotent"
    print("PASS: Phase 786 repairs nine Activities, preserves executor cleanup, removes duplicate import, and is idempotent")

if __name__ == "__main__":
    main()
