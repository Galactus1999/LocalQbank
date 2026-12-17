#!/usr/bin/env python3
"""Phase 28: route Maven Central artifacts through Google's hosted mirror, retaining Central fallback."""
from __future__ import annotations
import re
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
    # Keep Central after the exclusive JitPack route in the dependency scope.
    dependency_new = f"repositories {{ google(); {MIRROR};"
    dependency_start = text.find("dependencyResolutionManagement")
    if dependency_start < 0:
        fail("dependencyResolutionManagement block is missing")
    dependency_text = text[dependency_start:]
    if "maven-central.storage-download.googleapis.com/maven2/" not in dependency_text:
        count = dependency_text.count(dependency_old)
        if count != 1:
            fail(f"dependencyResolutionManagement repository anchor must occur exactly once; found {count}")
        text = text[:dependency_start] + dependency_text.replace(dependency_old, dependency_new, 1)

    # LiquidGlass is published by JitPack, not Maven Central. Route its exact
    # group exclusively to JitPack so a Central 429/404 cannot abort resolution
    # before Gradle reaches the correct repository.
    jitpack_pattern = re.compile(
        r'(?m)^(?P<indent>[ \t]*)maven \{ url = uri\("https://jitpack\.io"\) \}(?:[ \t]*//[^\n]*)?[ \t]*\n'
    )
    jitpack_new = '''        exclusiveContent {
            forRepository { maven { url = uri("https://jitpack.io") } }
            filter { includeGroup("com.github.QWEA0") }
        }
'''
    if "exclusiveContent" not in text:
        matches = list(jitpack_pattern.finditer(text))
        if len(matches) != 1:
            fail(f"expected exactly one JitPack repository entry (comment optional); found {len(matches)}")
        indent = matches[0].group("indent")
        replacement = (
            f"{indent}exclusiveContent {{\n"
            f'{indent}    forRepository {{ maven {{ url = uri("https://jitpack.io") }} }}\n'
            f'{indent}    filter {{ includeGroup("com.github.QWEA0") }}\n'
            f"{indent}}}\n"
            f"{indent}mavenCentral()\n"
        )
        text = jitpack_pattern.sub(lambda _match: replacement, text, count=1)
    if text.count("maven-central.storage-download.googleapis.com/maven2/") != 2:
        fail("expected exactly two Maven Central mirror entries")
    if text.count("mavenCentral()") < 2:
        fail("Maven Central fallback must remain in both repository scopes")
    if text.count("exclusiveContent") != 1 or text.count('includeGroup("com.github.QWEA0")') != 1:
        fail("LiquidGlass JitPack exclusive content routing is missing or duplicated")
    if text.index("exclusiveContent") > text.index("mavenCentral()", text.index("dependencyResolutionManagement")):
        fail("JitPack exclusive content routing must precede Maven Central fallback")
    settings.write_text(text, encoding="utf-8")
    print("PASS: Google-hosted Maven Central mirror precedes Central fallback in plugin and dependency repositories")


if __name__ == "__main__":
    main()
