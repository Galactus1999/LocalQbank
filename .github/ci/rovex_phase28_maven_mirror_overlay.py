#!/usr/bin/env python3
"""Phase 28: route Maven Central artifacts through Google's hosted mirror, retaining Central fallback."""
from __future__ import annotations
import sys
from pathlib import Path

MIRROR = 'maven { url = uri("https://maven-central.storage-download.googleapis.com/maven2/") }'


def fail(message: str) -> None:
    raise SystemExit("FATAL Phase28 Maven mirror: " + message)


def main() -> None:
    if len(sys.argv) != 2:
        fail("usage: phase28_maven_mirror_overlay.py <project-root>")
    project = Path(sys.argv[1]).resolve()
    settings = project / "settings.gradle.kts"
    if not settings.is_file():
        fail("expected settings.gradle.kts is missing")
    text = settings.read_text(encoding="utf-8")

    plugin_old = "repositories { google(); gradlePluginPortal(); mavenCentral() }"
    plugin_new = f"repositories {{ google(); {MIRROR}; gradlePluginPortal(); mavenCentral() }}"
    if plugin_new not in text:
        count = text.count(plugin_old)
        if count != 1:
            fail(f"pluginManagement repository anchor must occur exactly once; found {count}")
        text = text.replace(plugin_old, plugin_new, 1)

    dependency_old = "repositories { google(); mavenCentral()"
    dependency_new = f"repositories {{ google(); {MIRROR}; mavenCentral()"
    if dependency_new not in text:
        count = text.count(dependency_old)
        if count != 1:
            fail(f"dependencyResolutionManagement repository anchor must occur exactly once; found {count}")
        text = text.replace(dependency_old, dependency_new, 1)

    if text.count("maven-central.storage-download.googleapis.com/maven2/") != 2:
        fail("expected exactly two Maven Central mirror entries")
    if text.count("mavenCentral()") < 2:
        fail("Maven Central fallback must remain in both repository scopes")
    settings.write_text(text, encoding="utf-8")
    print("PASS: Google-hosted Maven Central mirror precedes Central fallback in plugin and dependency repositories")


if __name__ == "__main__":
    main()
