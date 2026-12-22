#!/usr/bin/env python3
"""Apply the P1 parser/WebView trust-boundary repair to an extracted Rovex source tree."""
from __future__ import annotations
import base64, gzip, subprocess, sys
from pathlib import Path

def fail(message):
    raise SystemExit(f"P1 HTML IMPORT SECURITY FAIL: {message}")

def find_project(root):
    if (root / "app/build.gradle.kts").is_file():
        return root
    settings = list(root.rglob("settings.gradle.kts")) + list(root.rglob("settings.gradle"))
    for item in settings:
        project = item.parent
        if (project / "app/build.gradle.kts").is_file():
            return project
    fail(f"No Android app Gradle project found under {root}")

def missing_postconditions(project):
    activity = (project / "app/src/main/java/com/localqbank/library/HtmlImportActivity.kt").read_text()
    extractor = (project / "app/src/main/java/com/localqbank/library/HtmlImportWebExtractor.kt").read_text()
    parser = (project / "app/src/main/java/com/localqbank/library/HtmlImportParser.kt").read_text()
    build = (project / "app/build.gradle.kts").read_text()
    checks = {
        "file access disabled": "allowFileAccess = false" in activity,
        "content access disabled": "allowContentAccess = false" in activity,
        "synthetic HTTPS origin": 'loadDataWithBaseURL("https://rovex.invalid/"' in activity,
        "parser sanitizer": "HtmlImportSanitizer.sanitize(html, baseUri)" in activity,
        "static data parser": "StaticJsDataLiteralParser(raw).parse()" in parser,
        "literal parser source": (project / "app/src/main/java/com/localqbank/library/StaticJsDataLiteralParser.kt").is_file(),
        "jsoup dependency": 'implementation("org.jsoup:jsoup:1.24.1")' in build,
        "NIO desugaring": "isCoreLibraryDesugaringEnabled = true" in build and "desugar_jdk_libs_nio:2.1.5" in build,
        "Function evaluation removed": "Function('return (" not in extractor,
        "sanitizer tests": (project / "app/src/test/java/com/localqbank/library/HtmlImportSanitizerTest.kt").is_file(),
        "WebView instrumentation": (project / "app/src/androidTest/java/com/localqbank/library/HtmlImportSecurityInstrumentedTest.kt").is_file(),
    }
    missing = [key for key, ok in checks.items() if not ok]
    if "web.settings.allowFileAccess = true" in activity or "web.settings.allowContentAccess = true" in activity:
        missing.append("unsafe WebView local-resource access remains enabled")
    return missing

def verify(project):
    missing = missing_postconditions(project)
    if missing:
        fail("missing postconditions: " + ", ".join(missing))
    print("P1_HTML_IMPORT_SECURITY_OVERLAY=PASS")
    print("Verified source postconditions; provider scripts are parsed as data, not evaluated.")

def main():
    if len(sys.argv) != 2:
        fail("Usage: rovex_p1_html_import_security_overlay.py <extracted-project-root>")
    project = find_project(Path(sys.argv[1]).resolve())
    # Check before invoking patch: a repeated patch command creates .rej files
    # with --forward, violating idempotence despite unchanged source.
    if not missing_postconditions(project):
        verify(project)
        return
    payload = Path(__file__).resolve().parent / "payloads/rovex_p1_html_import_security.patch.gz.b64"
    if not payload.is_file():
        fail(f"Missing patch payload: {payload}")
    try:
        patch_data = gzip.decompress(base64.b64decode(payload.read_bytes(), validate=True))
    except Exception as exc:
        fail(f"Patch payload decode failed: {exc}")
    result = subprocess.run(["patch", "--batch", "--forward", "-p1"], cwd=project,
                            input=patch_data, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, check=False)
    if result.returncode:
        sys.stdout.write(result.stdout.decode("utf-8", errors="replace"))
        fail(f"patch application exited {result.returncode}")
    verify(project)

if __name__ == "__main__":
    main()
