#!/usr/bin/env python3
"""Resolve Compose Compiler 2.4.10 directly to its Maven implementation module."""
from pathlib import Path
import sys

AGP_VERSION = "9.1.1"
KOTLIN_VERSION = "2.4.10"
COMPOSE_PLUGIN_ID = "org.jetbrains.kotlin.plugin.compose"
IMPLEMENTATION_MODULE = "org.jetbrains.kotlin:compose-compiler-gradle-plugin"
OLD_SETTINGS = "pluginManagement { repositories { google(); mavenCentral(); gradlePluginPortal() } }"
NEW_SETTINGS = """pluginManagement {
    resolutionStrategy {
        eachPlugin {
            if (requested.id.id == "org.jetbrains.kotlin.plugin.compose") {
                useModule("org.jetbrains.kotlin:compose-compiler-gradle-plugin:" + requested.version)
            }
        }
    }
    repositories { google(); mavenCentral(); gradlePluginPortal() }
}"""


def patch(root: Path) -> None:
    root = root.resolve()
    root_build = root / "build.gradle.kts"
    app_build = root / "app/build.gradle.kts"
    settings = root / "settings.gradle.kts"
    if not root_build.is_file() or not app_build.is_file() or not settings.is_file():
        raise SystemExit("FATAL Compose plugin resolution: expected root, app and settings Gradle files")

    root_text = root_build.read_text(encoding="utf-8")
    agp_declaration = f'id("com.android.application") version "{AGP_VERSION}" apply false'
    compose_declaration = f'id("{COMPOSE_PLUGIN_ID}") version "{KOTLIN_VERSION}" apply false'
    if root_text.count(agp_declaration) != 1:
        raise SystemExit(f"FATAL Compose plugin resolution: expected exactly one AGP {AGP_VERSION} declaration")
    if root_text.count(compose_declaration) != 1:
        raise SystemExit(
            "FATAL Compose plugin resolution: expected exactly one Compose plugin 2.4.10 declaration; "
            "preserve the Kotlin 2.4 metadata-compatible toolchain"
        )

    settings_text = settings.read_text(encoding="utf-8")
    if settings_text.count(NEW_SETTINGS) == 1 and OLD_SETTINGS not in settings_text:
        pass
    elif settings_text.count(OLD_SETTINGS) == 1 and IMPLEMENTATION_MODULE not in settings_text:
        settings_text = settings_text.replace(OLD_SETTINGS, NEW_SETTINGS, 1)
        settings.write_text(settings_text, encoding="utf-8")
    else:
        raise SystemExit(
            "FATAL Compose plugin resolution: settings.gradle.kts differs from the reviewed "
            "v8.3.735 pluginManagement baseline or contains a conflicting resolution rule"
        )

    app_text = app_build.read_text(encoding="utf-8")
    if app_text.count(f'id("{COMPOSE_PLUGIN_ID}")') != 1:
        raise SystemExit("FATAL Compose plugin resolution: app must apply the Compose plugin exactly once")
    if "compose = true" not in app_text:
        raise SystemExit("FATAL Compose plugin resolution: app Compose build feature is not enabled")
    if "org.jetbrains.kotlin.android" in root_text or "org.jetbrains.kotlin.android" in app_text:
        raise SystemExit("FATAL Compose plugin resolution: do not add legacy kotlin-android under AGP 9.1.1")

    if settings_text.count(IMPLEMENTATION_MODULE) != 1 or settings_text.count("resolutionStrategy") != 1:
        raise SystemExit("FATAL Compose plugin resolution postcondition failed")
    if "mavenCentral()" not in settings_text or "gradlePluginPortal()" not in settings_text:
        raise SystemExit("FATAL Compose plugin resolution: preserve Maven Central and Plugin Portal repositories")
    if compose_declaration not in root_text:
        raise SystemExit("FATAL Compose plugin resolution: Kotlin/Compose version was changed unexpectedly")

    print(
        "PASS: Compose plugin 2.4.10 resolves directly to "
        "org.jetbrains.kotlin:compose-compiler-gradle-plugin:2.4.10"
    )


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: rovex_756_compose_kotlin_alignment_overlay.py PROJECT_DIR")
    patch(Path(sys.argv[1]))
