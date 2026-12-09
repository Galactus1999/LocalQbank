#!/usr/bin/env python3
"""Guard optional Crashlytics Gradle DSL when Firebase config is absent.

Pinned by adaptive-discover.sh to the exact v8.3.735 source archive.
This does not change runtime dependencies or Firebase behavior; it only skips
symbol-upload DSL configuration when the optional Gradle plugin is not applied.
"""
from pathlib import Path
import sys


def patch(project: Path) -> None:
    gradle_file = project / "app" / "build.gradle.kts"
    if not gradle_file.is_file():
        raise SystemExit(f"FATAL: expected app Gradle file missing: {gradle_file}")

    text = gradle_file.read_text(encoding="utf-8")
    old = '''            configure<CrashlyticsExtension> {
                nativeSymbolUploadEnabled = true
                unstrippedNativeLibsDir = file("src/main/jniLibs")
            }'''
    new = '''            // Crashlytics is optional and is applied only when google-services.json exists.
            // Avoid resolving its extension in offline/source-only builds without that plugin.
            if (pluginManager.hasPlugin("com.google.firebase.crashlytics")) {
                configure<CrashlyticsExtension> {
                    nativeSymbolUploadEnabled = true
                    unstrippedNativeLibsDir = file("src/main/jniLibs")
                }
            }'''

    count = text.count(old)
    if count == 0:
        if new in text:
            print("PASS: optional Crashlytics extension guard already present")
            return
        raise SystemExit("FATAL: v8.3.735 Crashlytics DSL anchor not found; refusing fuzzy patch")
    if count != 1:
        raise SystemExit(f"FATAL: expected exactly one Crashlytics DSL block, found {count}")

    gradle_file.write_text(text.replace(old, new, 1), encoding="utf-8")
    updated = gradle_file.read_text(encoding="utf-8")
    if old in updated or updated.count(new) != 1:
        raise SystemExit("FATAL: Crashlytics DSL guard postcondition failed")
    print("PASS: Crashlytics extension configuration is guarded by plugin presence")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: rovex_736_crashlytics_optional_plugin_overlay.py PROJECT_DIR")
    patch(Path(sys.argv[1]))
