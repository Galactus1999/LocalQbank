#!/usr/bin/env python3
"""Repair the v8.3.735 instrumentation test's reference to a retired theme token.

The source archive intentionally removed SPACE from ThemeManager. The motion
regression test should exercise a theme that the current palette actually
supports. Keep this archive-specific, exact-count, fail-closed and idempotent.
"""
from pathlib import Path
import sys

RELATIVE = Path("app/src/androidTest/java/com/localqbank/library/RovexHomeCardMotionPaletteRegressionTest.kt")
OLD = "ThemeManager.SPACE"
NEW = "ThemeManager.PANDORA"


def patch(project: Path) -> None:
    target = project / RELATIVE
    if not target.is_file():
        raise SystemExit(f"FATAL: missing Home motion palette instrumentation test: {target}")
    source = target.read_text(encoding="utf-8")
    old_count = source.count(OLD)
    new_count = source.count(NEW)
    if old_count == 0 and new_count == 2:
        print("PASS: Home motion instrumentation already uses supported PANDORA theme token")
        return
    if old_count != 2 or new_count != 0:
        raise SystemExit(
            "FATAL: expected exactly two retired SPACE references and no PANDORA replacements; "
            f"found SPACE={old_count}, PANDORA={new_count}"
        )
    updated = source.replace(OLD, NEW)
    if updated.count(NEW) != 2 or OLD in updated:
        raise SystemExit("FATAL: Home motion palette theme-token postcondition failed")
    target.write_text(updated, encoding="utf-8")
    print("PASS: Home motion instrumentation uses supported PANDORA theme token")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: rovex_739_motion_theme_token_overlay.py PROJECT_DIR")
    patch(Path(sys.argv[1]))
