#!/usr/bin/env python3
"""Fixture/idempotence test for the Phase 28 Maven Central mirror overlay."""
from __future__ import annotations
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OVERLAY = ROOT / ".github/ci/rovex_phase28_maven_mirror_overlay.py"


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="phase28-maven-mirror-") as temp:
        project = Path(temp)
        settings = project / "settings.gradle.kts"
        settings.write_text('''pluginManagement {
    repositories { google(); gradlePluginPortal(); mavenCentral() }
}
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories { google(); mavenCentral()
        maven { url = uri("https://jitpack.io") }
    }
}
rootProject.name = "Rovex"
''', encoding="utf-8")

        def run() -> None:
            result = subprocess.run([sys.executable, str(OVERLAY), str(project)], capture_output=True, text=True)
            if result.returncode:
                raise AssertionError(result.stdout + result.stderr)

        run()
        first = settings.read_text(encoding="utf-8")
        assert first.count("maven-central.storage-download.googleapis.com/maven2/") == 2
        assert first.count("mavenCentral()") == 2
        assert "gradlePluginPortal()" in first and "jitpack.io" in first
        assert first.count("exclusiveContent") == 1
        assert 'includeGroup("com.github.QWEA0")' in first
        assert first.index("exclusiveContent") < first.index("mavenCentral()", first.index("dependencyResolutionManagement"))
        assert 'maven { url = uri("https://jitpack.io") } // Rovex debug-only liquid-glass prototype' not in first
        run()
        second = settings.read_text(encoding="utf-8")
        assert first == second, "Phase 28 overlay is not idempotent"
        print("PASS: Phase 28 mirror overlay fixture, repository fallback and idempotence")


if __name__ == "__main__":
    main()
