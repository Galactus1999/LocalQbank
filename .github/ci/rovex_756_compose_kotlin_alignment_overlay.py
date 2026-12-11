#!/usr/bin/env python3
"""Align the Compose compiler plugin with AGP 9.1.1 built-in Kotlin (KGP 2.2.10)."""
from pathlib import Path
import sys

AGP_VERSION = "9.1.1"
KOTLIN_VERSION = "2.2.10"
OLD_DECLARATION = 'id("org.jetbrains.kotlin.plugin.compose") version "2.4.10" apply false'
NEW_DECLARATION = f'id("org.jetbrains.kotlin.plugin.compose") version "{KOTLIN_VERSION}" apply false'


def patch(root: Path) -> None:
    root = root.resolve()
    root_build = root / "build.gradle.kts"
    app_build = root / "app/build.gradle.kts"
    if not root_build.is_file() or not app_build.is_file():
        raise SystemExit("FATAL Compose/Kotlin alignment: expected root and app Gradle build files")

    root_text = root_build.read_text(encoding="utf-8")
    agp_declaration = f'id("com.android.application") version "{AGP_VERSION}" apply false'
    if root_text.count(agp_declaration) != 1:
        raise SystemExit(
            f"FATAL Compose/Kotlin alignment: expected exactly one AGP {AGP_VERSION} declaration"
        )

    old_count = root_text.count(OLD_DECLARATION)
    new_count = root_text.count(NEW_DECLARATION)
    if old_count == 1 and new_count == 0:
        root_text = root_text.replace(OLD_DECLARATION, NEW_DECLARATION, 1)
        root_build.write_text(root_text, encoding="utf-8")
    elif old_count == 0 and new_count == 1:
        pass  # Idempotent: the source already carries the aligned version.
    else:
        raise SystemExit(
            "FATAL Compose/Kotlin alignment: expected exactly one Compose plugin "
            "2.4.10 declaration or the already-aligned 2.2.10 declaration"
        )

    app_text = app_build.read_text(encoding="utf-8")
    if app_text.count('id("org.jetbrains.kotlin.plugin.compose")') != 1:
        raise SystemExit("FATAL Compose/Kotlin alignment: app must apply the Compose compiler plugin once")
    if "compose = true" not in app_text:
        raise SystemExit("FATAL Compose/Kotlin alignment: app Compose build feature is not enabled")
    if "org.jetbrains.kotlin.android" in root_text or "org.jetbrains.kotlin.android" in app_text:
        raise SystemExit(
            "FATAL Compose/Kotlin alignment: this AGP 9.1.1 source uses built-in Kotlin; "
            "do not introduce the legacy kotlin-android plugin"
        )
    if OLD_DECLARATION in root_text or root_text.count(NEW_DECLARATION) != 1:
        raise SystemExit("FATAL Compose/Kotlin alignment postcondition failed")

    print(
        "PASS: Compose compiler plugin 2.2.10 is aligned with AGP 9.1.1 built-in Kotlin/KGP 2.2.10"
    )


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: rovex_756_compose_kotlin_alignment_overlay.py PROJECT_DIR")
    patch(Path(sys.argv[1]))
