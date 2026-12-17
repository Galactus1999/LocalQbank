#!/usr/bin/env python3
"""Phase 763: repair the RenActivity AndroidX ViewCompat import.

The selected v8.3.735 source archive already declares androidx.core:core-ktx.
RenActivity calls ViewCompat.requestApplyInsets(root) but omitted its Kotlin import.
Keep the dependency graph unchanged; repair the source-level symbol resolution.
"""
from pathlib import Path
import re
import sys


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("usage: rovex_763_ren_viewcompat_import_overlay.py <project-root>")

    project = Path(sys.argv[1]).resolve()
    candidates = list(project.glob("app/src/main/java/**/RenActivity.kt"))
    if len(candidates) != 1:
        raise SystemExit(
            f"FAIL: expected exactly one app RenActivity.kt, found {len(candidates)}"
        )

    source = candidates[0]
    text = source.read_text(encoding="utf-8")
    usage = "ViewCompat.requestApplyInsets(root)"
    if usage not in text:
        raise SystemExit("FAIL: expected RenActivity ViewCompat insets call was not found")

    gradle_files = list(project.glob("**/build.gradle")) + list(project.glob("**/build.gradle.kts"))
    gradle_files = [p for p in gradle_files if "build" not in p.parts and ".gradle" not in p.parts]
    dependency_text = "\n".join(p.read_text(encoding="utf-8", errors="ignore") for p in gradle_files)
    if not re.search(r'androidx\.core:core(?:-ktx)?\s*[:"]', dependency_text):
        raise SystemExit("FAIL: ViewCompat is used but androidx.core:core dependency is absent")

    import_line = "import androidx.core.view.ViewCompat"
    if import_line not in text.splitlines():
        package_match = re.search(r"^package [^\n]+\n", text, flags=re.MULTILINE)
        if not package_match:
            raise SystemExit("FAIL: RenActivity.kt has no package declaration")
        text = text[:package_match.end()] + "\n" + import_line + "\n" + text[package_match.end():]
        source.write_text(text, encoding="utf-8")

    final_text = source.read_text(encoding="utf-8")
    if final_text.count(import_line) != 1 or usage not in final_text:
        raise SystemExit("FAIL: ViewCompat import repair did not converge")

    print("PASS: RenActivity ViewCompat import resolves against existing AndroidX Core dependency")


if __name__ == "__main__":
    main()
