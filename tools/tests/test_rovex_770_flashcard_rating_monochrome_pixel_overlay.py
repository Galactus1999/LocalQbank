#!/usr/bin/env python3
"""Fixture and idempotence test for the palette-neutral Phase 770 SRS repair."""
from pathlib import Path
import importlib.util
import tempfile

SCRIPT = Path(__file__).resolve().parents[2] / ".github/ci/rovex_770_flashcard_rating_monochrome_pixel_overlay.py"
spec = importlib.util.spec_from_file_location("phase770", SCRIPT)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

def put(root, relative, content):
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")

def main():
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        put(root, "app/build.gradle.kts", 'versionCode = 843\nversionName = "8.3.757"\n')
        put(root, "app/src/main/java/com/localqbank/library/FlashcardStudyActivity.kt",
             "        bookmark.isEnabled=true;mark.isEnabled=true\n        updateModeLabel();savePosition()}\n")
        for name in ("RovexPhase22HomeAndStudyToolsContractTest.kt", "RovexQBankExplorerAndInteractiveGraphContractTest.kt"):
            put(root, "app/src/test/java/com/localqbank/library/" + name, "versionCode = 843\n8.3.757\n")
        module.patch(root)
        first = {str(p.relative_to(root)): p.read_bytes() for p in root.rglob("*") if p.is_file()}
        module.patch(root)
        second = {str(p.relative_to(root)): p.read_bytes() for p in root.rglob("*") if p.is_file()}
        assert first == second, "Phase 770 must be idempotent"
        activity = (root / "app/src/main/java/com/localqbank/library/FlashcardStudyActivity.kt").read_text()
        assert "setRatingControlsEnabled(true)" in activity
        assert "versionCode = 844" in (root / "app/build.gradle.kts").read_text()
        assert not (root / "app/src/main/res/raw/rovex_gone_cube_panels.json").exists(), "Phase 770 must not rewrite palette assets"
    print("PASS Phase 770 SRS recovery fixture and idempotence")

if __name__ == "__main__":
    main()
