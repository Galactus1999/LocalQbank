#!/usr/bin/env python3
"""Rovex Phase-0 verification gate.

This gate is intentionally fail-closed. It audits the source archive that the
release workflow would actually build, and distinguishes source/static evidence
from executable-test evidence. It never treats grep/source inspection as a
behavioral PASS.

Exit 0 only when all required Phase-0 static contracts and regression-test
presence contracts are satisfied.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXPECTED_PACKAGE = "com.localqbank.library"
CURRENT_RE = re.compile(r"v(\d+)\.(\d+)\.(\d+)", re.I)
SOURCE_ZIPS = sorted(ROOT.glob("*.zip"))

def die(msg: str) -> None:
    print(f"PHASE0 FAIL: {msg}")
    raise SystemExit(1)

def read_text(p: Path) -> str:
    try:
        return p.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""

def all_text_files(root: Path):
    for p in root.rglob("*"):
        if p.is_file() and p.suffix.lower() in {".kt", ".java", ".kts", ".gradle", ".xml", ".md"}:
            yield p

def valid_source_zip(p: Path) -> bool:
    try:
        with zipfile.ZipFile(p) as z:
            names = {n.rstrip("/") for n in z.namelist()}
            return (
                any(n == "settings.gradle" or n == "settings.gradle.kts" or n.endswith("/settings.gradle") or n.endswith("/settings.gradle.kts") for n in names)
                and any(n == "app/build.gradle" or n == "app/build.gradle.kts" or n.endswith("/app/build.gradle") or n.endswith("/app/build.gradle.kts") for n in names)
                and any(n == "gradlew" or n.endswith("/gradlew") for n in names)
            )
    except (OSError, zipfile.BadZipFile):
        return False

def archive_version_info(p: Path):
    try:
        with zipfile.ZipFile(p) as z:
            gradle_names = [n for n in z.namelist() if n.endswith("app/build.gradle.kts") or n.endswith("app/build.gradle")]
            for name in gradle_names:
                text = z.read(name).decode("utf-8", errors="replace")
                vm = re.search(r'versionName\s*=\s*["\']([^"\']+)["\']', text)
                vc = re.search(r'versionCode\s*=\s*(\d+)\b', text)
                if vm and vc:
                    return vm.group(1), int(vc.group(1))
    except (OSError, zipfile.BadZipFile, KeyError):
        pass
    return None

def choose_zip():
    candidates = []
    for p in SOURCE_ZIPS:
        if not valid_source_zip(p):
            continue
        info = archive_version_info(p)
        if info is None:
            continue
        candidates.append((info[1], info[0], p))
    if not candidates:
        die("No valid source ZIP found in repository root. Upload a source ZIP containing Gradle versionName/versionCode.")
    candidates.sort(key=lambda x: (x[0], x[1], x[2].name))
    top_code = candidates[-1][0]
    top = [c for c in candidates if c[0] == top_code]
    if len(top) != 1:
        names = ", ".join(c[2].name for c in top)
        die(f"Ambiguous latest source: multiple valid source ZIPs have versionCode {top_code}: {names}")
    selected = top[0][2]
    print(f"PHASE0 DISCOVERY: selected latest source by highest versionCode={top_code}: {selected.name}")
    return selected
def find_project(root: Path) -> Path:
    settings = list(root.rglob("settings.gradle.kts")) + list(root.rglob("settings.gradle"))
    settings = [p for p in settings if ".gradle" not in p.parts]
    if not settings:
        die("Extracted source has no settings.gradle(.kts).")
    project = settings[0].parent
    if not (project / "gradlew").is_file():
        die(f"Extracted project has no gradlew: {project}")
    return project

def extract(src: Path, dst: Path):
    with zipfile.ZipFile(src) as z:
        z.extractall(dst)

def source_text(root: Path) -> str:
    chunks = []
    for p in all_text_files(root):
        chunks.append(f"\n// FILE: {p.relative_to(root)}\n{read_text(p)}")
    return "\n".join(chunks)

def code_text(root: Path) -> str:
    chunks = []
    for p in root.rglob("*"):
        if p.is_file() and p.suffix.lower() in {".kt", ".java", ".kts", ".gradle"}:
            chunks.append(f"\n// FILE: {p.relative_to(root)}\n{read_text(p)}")
    return "\n".join(chunks)

def version_audit(project: Path, full: str, source_zip: Path):
    archive_info = archive_version_info(source_zip)
    if archive_info is None:
        die(f"Could not extract versionName/versionCode from selected source archive: {source_zip.name}")
    archive_version, archive_code = archive_info

    gradle_files = list(project.glob("app/build.gradle.kts")) + list(project.glob("app/build.gradle"))
    if not gradle_files:
        die("No app/build.gradle(.kts) found for authoritative version extraction.")
    gradle_text = read_text(gradle_files[0])
    application_id_match = re.search(r"""applicationId\s*=\s*["']([^"']+)["']""", gradle_text)
    if not application_id_match or application_id_match.group(1) != EXPECTED_PACKAGE:
        actual = application_id_match.group(1) if application_id_match else "missing"
        die(f"Application identity mismatch: expected {EXPECTED_PACKAGE}, found {actual}")
    name_match = re.search(r'versionName\s*=\s*["\']([^"\']+)["\']', gradle_text)
    code_match = re.search(r'versionCode\s*=\s*(\d+)\b', gradle_text)
    if not name_match or not code_match:
        die("Could not locate versionName/versionCode in authoritative app Gradle file.")

    source_version = name_match.group(1)
    source_code = int(code_match.group(1))
    # The selected source ZIP is the authoritative build source. A test-only CI
    # overlay must not fabricate a new application version. Accept an unchanged
    # versionCode, but never allow the extracted build source to be older.
    if source_code < archive_code:
        die(f"Build source version is older than selected archive: archive={archive_code}, source={source_code}")

    # Monotonic versionCode gate against the highest valid source archive
    # other than the selected archive.
    previous = []
    for candidate in SOURCE_ZIPS:
        if candidate == source_zip or not valid_source_zip(candidate):
            continue
        info = archive_version_info(candidate)
        if info is not None:
            previous.append((info[1], info[0], candidate))

    if previous:
        previous.sort(key=lambda x: (x[0], x[1], x[2].name), reverse=True)
        previous_code, previous_version, _previous_zip = previous[0]
        if source_code <= previous_code:
            die(f"versionCode is not monotonic: previous={previous_code} ({previous_version}), current={source_code} ({source_version})")

    if EXPECTED_PACKAGE not in full:
        die(f"Expected package/applicationId {EXPECTED_PACKAGE} not found.")

    return source_version, source_code

def escape_audit(full: str):
    # Static contract: a LIKE expression must have an ESCAPE clause. Accept
    # ordinary Kotlin escaped-string or triple-quoted SQL representations.
    occurrences = [m.start() for m in re.finditer(r"\bESCAPE\b", full, re.I)]
    if not occurrences:
        die("No SQL ESCAPE clause found in the current source.")

    sqlish = re.findall(r"(?is).{0,180}\bLIKE\b.{0,180}\bESCAPE\b.{0,80}", full)
    if not sqlish:
        die("ESCAPE exists but no LIKE ... ESCAPE SQL path was detected.")

    # Reject the common regression where the SQL literal contains two
    # backslashes as the runtime escape character. SQLite requires the ESCAPE
    # expression to evaluate to exactly one character.
    bad = []
    for s in sqlish:
        if re.search(r"ESCAPE\s*['\"]\\\\\\\\['\"]", s):
            bad.append(s)
    if bad:
        print("PHASE0 ESCAPE DIAGNOSTIC:")
        for item in bad:
            print(item.replace("\\n", "\\n"))
        die("Suspicious four-backslash SQL ESCAPE literal detected; inspect runtime escape character.")

def throwable_audit(current: Path, baseline: Path):
    def hits(root):
        out = set()
        for p in root.rglob("*.kt"):
            txt = read_text(p)
            if "catch (t: Throwable)" in txt or "catch(t: Throwable)" in txt:
                out.add((str(p.relative_to(root)), "catch(Throwable)"))
        return out
    cur = hits(current)
    if cur:
        die("Broad catch(Throwable) remains in corrected source: " + ", ".join(f"{p}:{k}" for p,k in sorted(cur)))
    old = hits(baseline) if baseline.exists() else set()
    new = sorted(cur - old)
    if new:
        print("PHASE0 THROWABLE DIAGNOSTIC:")
        for rel, _kind in new:
            p = current / rel
            lines = read_text(p).splitlines()
            for i, line in enumerate(lines):
                if "catch (t: Throwable)" in line or "catch(t: Throwable)" in line:
                    lo = max(0, i - 5)
                    hi = min(len(lines), i + 6)
                    print(f"--- {rel}:{i+1} ---")
                    print("\\n".join(lines[lo:hi]))
        die("New catch(Throwable) sites introduced relative to v8.3.435: " + ", ".join(f"{p}:{k}" for p,k in new))

def db_construction_diff(current: Path, baseline: Path):
    """Reject newly added production QBankDb call sites relative to the prior source archive."""
    pattern = re.compile(r"\\bQBankDb\\s*\\(")
    current_project = find_project(current)
    baseline_project = find_project(baseline) if baseline.exists() else None
    if baseline_project is None:
        die("No preceding source archive is available for QBankDb call-site comparison.")

    def inventory(project: Path):
        result = {}
        for path in project.rglob("*.kt"):
            rel = str(path.relative_to(project))
            if "/src/main/" not in f"/{rel}" or rel.endswith("/QBankDb.kt"):
                continue
            count = len(pattern.findall(read_text(path)))
            if count:
                result[rel] = count
        return result

    current_sites = inventory(current_project)
    baseline_sites = inventory(baseline_project)
    added = []
    for rel, count in sorted(current_sites.items()):
        previous = baseline_sites.get(rel, 0)
        if count > previous:
            added.append(f"{rel}: previous {previous}, current {count}")
    if added:
        die("New production QBankDb construction sites detected relative to the immediately preceding source: " + "; ".join(added))
    print("PHASE0 QBANKDB AUDIT: PASS (no per-file constructor-count increases; "
          f"current={sum(current_sites.values())}, previous={sum(baseline_sites.values())})")

def test_presence_audit(project: Path):
    tests = []
    for base in [project / "app" / "src" / "test", project / "app" / "src" / "androidTest"]:
        if base.exists():
            tests.extend(base.rglob("*.kt"))
            tests.extend(base.rglob("*.java"))
    if not tests:
        die("No app JVM/instrumented tests found.")

    corpus = "\n".join(read_text(p) for p in tests)
    requirements = {
        "search ESCAPE regression": [
            r"ESCAPE", r"[%]", r"_", r"\\\\",
        ],
        "QBank import lifecycle": [r"import", r"QBank"],
        "QBank delete lifecycle": [r"delete", r"QBank"],
        "QBank recovery/visibility lifecycle": [r"recover|recovery", r"visible|visibility|catalog"],
    }
    missing = []
    for name, patterns in requirements.items():
        if not all(re.search(p, corpus, re.I) for p in patterns):
            missing.append(name)
    if missing:
        die("Required regression-test coverage is missing from executable test sources: " + ", ".join(missing))

def write_manifest(out: Path, src: Path, project: Path, source_version: str, source_code: int):
    manifest = {
        "phase": "0",
        "source_archive": src.name,
        "source_archive_sha256": __import__("hashlib").sha256(src.read_bytes()).hexdigest(),
        "expected_package": EXPECTED_PACKAGE,
        "expected_version_name": source_version,
        "expected_version_code": source_code,
        "classification": {
            "static_review": "PASS",
            "static_audit": "PASS",
            "executed_tests": "NOT_EXECUTED_BY_THIS_SCRIPT",
            "build": "NOT_EXECUTED_BY_THIS_SCRIPT",
            "ci": "NOT_EXECUTED_BY_THIS_SCRIPT",
            "device": "NOT_EXECUTED_BY_THIS_SCRIPT",
        },
        "project_dir": str(project),
    }
    out.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    (ROOT / "phase0-selected-source.txt").write_text(str(src) + "\n", encoding="utf-8")


def artifact_contract_audit():
    """Prevent successful CI uploads that silently omit or corrupt the generated source ZIP."""
    workflow_path = ROOT / ".github" / "workflows" / "_adaptive-android.yml"
    workflow = read_text(workflow_path)
    if not workflow:
        die("Missing adaptive Android workflow for release-artifact contract audit.")

    required_packaging = [
        'source_zip="$GITHUB_WORKSPACE/adaptive-source.zip"',
        'test -s "$source_zip"',
        'unzip -tq "$source_zip"',
        "unzip -Z1 \"$source_zip\" | grep -Fxq 'gradlew'",
        'sha256sum adaptive-release.apk adaptive-source.zip > adaptive-artifacts.sha256',
    ]
    missing = [item for item in required_packaging if item not in workflow]
    if missing:
        die("Adaptive source-archive validation contract missing: " + "; ".join(missing))

    upload_marker = "      - name: Upload adaptive artifacts"
    if upload_marker not in workflow:
        die("Could not locate adaptive artifact upload step.")
    upload_body = workflow.split(upload_marker, 1)[1].split("      - name:", 1)[0]
    required_uploads = ("adaptive-release.apk", "adaptive-source.zip", "adaptive-artifacts.sha256")
    missing_uploads = [item for item in required_uploads if item not in upload_body]
    if missing_uploads:
        die("Adaptive artifact upload is missing required outputs: " + "; ".join(missing_uploads))
    if "$RUNNER_TEMP/adaptive-source.zip" in upload_body:
        die("Artifact upload uses an unexpanded RUNNER_TEMP variable; source ZIP may be silently omitted.")

    print("PHASE0 ARTIFACT CONTRACT: PASS (validated source ZIP, release APK, and checksum are uploaded)")

def main():
    mesh_import_test = ROOT / "tools" / "tests" / "test_mesh_vocabulary_import.py"
    if not mesh_import_test.is_file():
        die("Missing MeSH vocabulary importer regression test.")
    mesh_result = subprocess.run([sys.executable, str(mesh_import_test)], cwd=ROOT, capture_output=True, text=True)
    if mesh_result.returncode != 0:
        die("MeSH vocabulary importer regression failed: " + mesh_result.stdout + mesh_result.stderr)
    print(mesh_result.stdout.strip())

    qbank_cursor_test = ROOT / "tools" / "tests" / "test_phase0_qbank_missing_source_cursor_overlay.py"
    if not qbank_cursor_test.is_file():
        die("Missing QBank missing-source cursor cleanup overlay regression test.")
    qbank_cursor_result = subprocess.run([sys.executable, str(qbank_cursor_test)], cwd=ROOT, capture_output=True, text=True)
    if qbank_cursor_result.returncode != 0:
        die("QBank missing-source cursor overlay regression failed: " + qbank_cursor_result.stdout + qbank_cursor_result.stderr)
    print(qbank_cursor_result.stdout.strip())

    recovery_cancel_test = ROOT / "tools" / "tests" / "test_rovex_phase0_qbank_recovery_cancel_overlay.py"
    if not recovery_cancel_test.is_file():
        die("Missing QBank recovery-cancellation overlay regression test.")
    recovery_cancel_result = subprocess.run(
        [sys.executable, str(recovery_cancel_test)], cwd=ROOT, capture_output=True, text=True
    )
    if recovery_cancel_result.returncode != 0:
        die("QBank recovery-cancellation overlay regression failed: " + recovery_cancel_result.stdout + recovery_cancel_result.stderr)
    print(recovery_cancel_result.stdout.strip())

    pixel10_test = ROOT / "tools" / "tests" / "test_rovex_775_qbank_pixel10_overlay.py"
    if not pixel10_test.is_file():
        die("Missing Phase 775 QBank and Pixel 10 overlay regression test.")
    pixel10_result = subprocess.run(
        [sys.executable, str(pixel10_test)], cwd=ROOT, capture_output=True, text=True
    )
    if pixel10_result.returncode != 0:
        die("Phase 775 QBank and Pixel 10 regression failed: " + pixel10_result.stdout + pixel10_result.stderr)
    print(pixel10_result.stdout.strip())

    overlay_test = ROOT / "tools" / "tests" / "test_rovex_738_overlay.py"
    if not overlay_test.is_file():
        die("Missing v8.3.735 Home accessibility overlay regression tests.")
    overlay_result = subprocess.run(
        [sys.executable, str(overlay_test)],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    if overlay_result.returncode != 0:
        die("v8.3.735 overlay regression tests failed: " + overlay_result.stdout + overlay_result.stderr)
    print(overlay_result.stdout.strip())

    firebase_test = ROOT / "tools" / "tests" / "test_rovex_740_optional_firebase_startup_overlay.py"
    if not firebase_test.is_file():
        die("Missing optional Firebase startup overlay regression tests.")
    firebase_result = subprocess.run(
        [sys.executable, str(firebase_test)],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    if firebase_result.returncode != 0:
        die("Optional Firebase startup overlay regression tests failed: " + firebase_result.stdout + firebase_result.stderr)
    print(firebase_result.stdout.strip())

    auth_test = ROOT / "tools" / "tests" / "test_rovex_741_optional_firebase_auth_boundary_overlay.py"
    if not auth_test.is_file():
        die("Missing optional Firebase authentication-boundary regression tests.")
    auth_test_result = subprocess.run([sys.executable, str(auth_test)], cwd=ROOT, capture_output=True, text=True)
    if auth_test_result.returncode != 0:
        die("Optional Firebase authentication-boundary regression tests failed: " + auth_test_result.stdout + auth_test_result.stderr)
    print(auth_test_result.stdout.strip())

    phase24_tests = [
        ROOT / "tools" / "tests" / "test_rovex_phase24_minicpm_qbank_audit_overlay.py",
        ROOT / "tools" / "tests" / "test_rovex_phase24_minicpm_test_contract_overlay.py",
        ROOT / "tools" / "tests" / "test_rovex_phase27_ben_grounding_overlay.py",
        ROOT / "tools" / "tests" / "test_rovex_phase28_maven_mirror_overlay.py",
        ROOT / "tools" / "tests" / "test_rovex_phase29_minicpm_runtime_overlay.py",
        ROOT / "tools" / "tests" / "test_rovex_phase29b_minicpm_runtime_overlay.py",
        ROOT / "tools" / "tests" / "test_rovex_litertlm_018_api_contract.py",
    ]
    for phase24_test in phase24_tests:
        if not phase24_test.is_file():
            die(f"Missing Phase regression test: {phase24_test.name}")
        phase24_result = subprocess.run(
            [sys.executable, str(phase24_test)], cwd=ROOT, capture_output=True, text=True
        )
        if phase24_result.returncode != 0:
            die(f"Phase regression test failed ({phase24_test.name}): " + phase24_result.stdout + phase24_result.stderr)
        print(phase24_result.stdout.strip())

    src = choose_zip()
    print(f"PHASE0 SOURCE: {src.name}")
    with tempfile.TemporaryDirectory(prefix="rovex-phase0-") as td:
        td = Path(td)
        current = td / "current"
        baseline = td / "baseline"
        previous_source = td / "previous-source"
        current.mkdir()
        baseline.mkdir()
        previous_source.mkdir()
        extract(src, current)
        project = find_project(current)

        # Compare QBankDb construction against the immediately preceding valid
        # source archive. The historic v8.3.435 baseline remains dedicated to
        # the catch(Throwable) audit and is not a valid current count budget.
        previous_candidates = []
        current_info = archive_version_info(src)
        for candidate in SOURCE_ZIPS:
            if candidate == src or not valid_source_zip(candidate):
                continue
            info = archive_version_info(candidate)
            if info and current_info and info[1] < current_info[1]:
                previous_candidates.append((info[1], info[0], candidate))
        if not previous_candidates:
            die("No immediately preceding source archive available for QBankDb audit.")
        previous_candidates.sort(key=lambda item: (item[0], item[1], item[2].name))
        previous_zip = previous_candidates[-1][2]
        extract(previous_zip, previous_source)
        print(f"PHASE0 QBANKDB BASELINE: {previous_zip.name}")
        if src.name == "Rovex_v8.3.735_Material_You_Dynamic_Theme_Source.zip":
            firebase_overlay = ROOT / ".github" / "ci" / "rovex_740_optional_firebase_startup_overlay.py"
            if not firebase_overlay.is_file():
                die("Missing exact v8.3.735 optional Firebase startup overlay.")
            result = subprocess.run([sys.executable, str(firebase_overlay), str(project)], capture_output=True, text=True)
            if result.returncode != 0:
                die("Optional Firebase startup overlay failed: " + result.stdout + result.stderr)
            print(result.stdout.strip())
            presence = read_text(project / "app/src/main/java/com/localqbank/library/RovexPresenceManager.kt")
            online = read_text(project / "app/src/main/java/com/localqbank/library/RovexOnline.kt")
            if presence.find("FirebaseApp.getApps(app)") < 0 or presence.find("FirebaseApp.getApps(app)") > presence.find("FirebaseAuth.getInstance().addAuthStateListener"):
                die("Presence auth listener is not protected by the Firebase capability gate.")
            if online.find("FirebaseApp.getApps(app)") < 0 or online.find("FirebaseApp.getApps(app)") > online.find("StudyEventSpine.subscribe(listener)"):
                die("Online study-event subscription is not protected by the Firebase capability gate.")
            auth_overlay = ROOT / ".github" / "ci" / "rovex_741_optional_firebase_auth_boundary_overlay.py"
            if not auth_overlay.is_file():
                die("Missing exact optional-Firebase authentication-boundary overlay.")
            auth_result = subprocess.run([sys.executable, str(auth_overlay), str(project)], capture_output=True, text=True)
            if auth_result.returncode != 0:
                die("Optional-Firebase authentication-boundary overlay failed: " + auth_result.stdout + auth_result.stderr)
            print(auth_result.stdout.strip())
            # Re-read after the overlay: the earlier snapshot predates this transformation.
            online = read_text(project / "app/src/main/java/com/localqbank/library/RovexOnline.kt")
            home = read_text(project / "app/src/main/java/com/localqbank/library/RovexHomeRevolution.kt")
            online_activity = read_text(project / "app/src/main/java/com/localqbank/library/RovexOnlineActivity.kt")
            if "fun currentUser(context: Context): FirebaseUser? = authOrNull(context)?.currentUser" not in online:
                die("Rovex Online current-user lookup is not routed through the optional Firebase boundary.")
            if re.search(r"FirebaseAuth\.getInstance\s*\(\s*\)", online):
                die("No-argument FirebaseAuth.getInstance() remains in RovexOnline.")
            if "RovexOnlineAuth.currentUser(a)" not in home or "RovexOnlineAuth.currentUser(this)" not in online_activity:
                die("Home/Online UI does not use context-aware optional Firebase auth lookup.")
        if src.name == "Rovex_v8.3.711_Phase1_SearchIndexReadinessCostFix_Source.zip":
            overlay = ROOT / ".github" / "ci" / "rovex_phase0_overlay.py"
            if not overlay.is_file():
                die("Missing exact Phase-0 source overlay.")
            result = subprocess.run([sys.executable, str(overlay), str(project)], capture_output=True, text=True)
            if result.returncode != 0:
                die("Phase-0 overlay failed: " + result.stderr.strip())
            print(result.stdout.strip())

        # The source archive is a pinned baseline; the overlay is applied explicitly.
        # CI audits it as-is and must never mutate application source online.
        baseline_zips = [p for p in SOURCE_ZIPS if "v8.3.435" in p.name.lower() and valid_source_zip(p)]
        if baseline_zips:
            extract(baseline_zips[0], baseline)

        full = source_text(current)
        source_version, source_code = version_audit(project, full, src)
        escape_audit(code_text(current))
        supply_chain_test = project / "tools" / "tests" / "qualcomm_runtime_supply_chain_test.sh"
        if not supply_chain_test.is_file():
            die("Missing executable Qualcomm runtime supply-chain regression test.")
        test_result = subprocess.run(["bash", str(supply_chain_test)], cwd=project, capture_output=True, text=True)
        if test_result.returncode != 0:
            die("Qualcomm runtime supply-chain regression test failed: " + test_result.stdout + test_result.stderr)
        print(test_result.stdout.strip())

        # Phase-0 A3/A4 contracts must be present in the exact transformed source.
        launcher_text = read_text(project / "gradlew")
        if "b266d5ff6b90eada6dc3b20cb090e3731302e553a27c5d3e4df1f0d76beaff06" not in launcher_text or "SHA-256 mismatch for Gradle distribution" not in launcher_text:
            die("Gradle bootstrap distribution is not pinned and verified before execution.")
        gradle_text = read_text(project / "app/build.gradle.kts")
        if not re.search(r"isMinifyEnabled\s*=\s*false", gradle_text) or not re.search(r"isShrinkResources\s*=\s*false", gradle_text):
            die("Roadmap Phase 0 requires R8 minification/resource shrinking to remain disabled until the full release compatibility matrix passes.")
        html_activity = read_text(project / "app/src/main/java/com/localqbank/library/HtmlImportActivity.kt")
        if "web.settings.blockNetworkLoads = true" not in html_activity:
            die("Untrusted HTML WebView does not block network-backed resource requests.")
        web_test = project / "app/src/androidTest/java/com/localqbank/library/HtmlImportSecurityInstrumentedTest.kt"
        if not web_test.is_file():
            die("Missing WebView hostile-input/renderer-loss instrumented tests.")
        web_test_text = read_text(web_test)
        for contract in ["phase0-hostile-import.html", "shouldOverrideUrlLoading", "onRenderProcessGone", "allowUniversalAccessFromFileURLs"]:
            if contract not in web_test_text:
                die("WebView runtime test is missing required contract: " + contract)
        zstd_test = project / "app/src/androidTest/java/com/localqbank/library/ZstdNativePayloadInstrumentedTest.kt"
        if not zstd_test.is_file() or "Zstd.compress" not in read_text(zstd_test) or "Zstd.decompress" not in read_text(zstd_test):
            die("Missing executable Zstandard JNI round-trip instrumentation test.")
        throwable_audit(current, baseline)
        db_construction_diff(current, previous_source)
        test_presence_audit(project)
        artifact_contract_audit()

        out = ROOT / "phase0-verification-manifest.json"
        write_manifest(out, src, project, source_version, source_code)
        print("PHASE0 STATIC AUDIT: PASS (after exact Phase-0 repair application)")
        print("PHASE0 TEST-PRESENCE AUDIT: PASS")
        print("IMPORTANT: executable tests/build/device are separate CI gates.")

if __name__ == "__main__":
    main()
