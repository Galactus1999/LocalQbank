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
    pattern = re.compile(r"\bQBankDb\s*\(")
    manifest = ROOT / "tools" / "qbankdb-approved-sites.tsv"
    if not manifest.is_file():
        die("Missing QBankDb approved-site manifest.")

    approved = {}
    for raw in manifest.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        rel, limit = line.split("\t", 1)
        approved[rel] = int(limit)

    cur = {}
    for p in current.rglob("*.kt"):
        # Normalize paths to the Gradle project root, not the ZIP extraction root.
        # Archives may wrap the project in a directory (for example, rovex_old_source/).
        rel = str(p.relative_to(find_project(current)))
        if "/src/main/" not in f"/{rel}" or rel.endswith("/QBankDb.kt"):
            continue
        count = len(pattern.findall(read_text(p)))
        if count:
            cur[rel] = count

    unexpected = []
    for rel, count in sorted(cur.items()):
        limit = approved.get(rel)
        if limit is None:
            unexpected.append(f"{rel}: new production construction site ({count})")
        elif count > limit:
            unexpected.append(f"{rel}: approved {limit}, current {count}")

    if unexpected:
        die("Unapproved production QBankDb construction detected: " + "; ".join(unexpected))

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

def main():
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

    ui_test = ROOT / "tools" / "tests" / "test_rovex_742_pixel_expressive_ui_overlay.py"
    if not ui_test.is_file():
        die("Missing Pixel Expressive UI overlay regression tests.")
    ui_test_result = subprocess.run([sys.executable, str(ui_test)], cwd=ROOT, capture_output=True, text=True)
    if ui_test_result.returncode != 0:
        die("Pixel Expressive UI overlay regression tests failed: " + ui_test_result.stdout + ui_test_result.stderr)
    print(ui_test_result.stdout.strip())

    home_ui_test = ROOT / "tools" / "tests" / "test_rovex_743_pixel_home_surface_hierarchy_overlay.py"
    if not home_ui_test.is_file():
        die("Missing Pixel Home surface hierarchy regression tests.")
    home_ui_result = subprocess.run([sys.executable, str(home_ui_test)], cwd=ROOT, capture_output=True, text=True)
    if home_ui_result.returncode != 0:
        die("Pixel Home surface hierarchy regression tests failed: " + home_ui_result.stdout + home_ui_result.stderr)
    print(home_ui_result.stdout.strip())

    quiz_chrome_test = ROOT / "tools" / "tests" / "test_rovex_744_quiz_chrome_overlay.py"
    if not quiz_chrome_test.is_file():
        die("Missing quiz chrome inset/layout regression tests.")
    quiz_chrome_test_result = subprocess.run([sys.executable, str(quiz_chrome_test)], cwd=ROOT, capture_output=True, text=True)
    if quiz_chrome_test_result.returncode != 0:
        die("Quiz chrome inset/layout regression tests failed: " + quiz_chrome_test_result.stdout + quiz_chrome_test_result.stderr)
    print(quiz_chrome_test_result.stdout.strip())

    wallpaper_test = ROOT / "tools" / "tests" / "test_rovex_745_remove_theme_wallpapers_overlay.py"
    if not wallpaper_test.is_file():
        die("Missing clean theme background regression tests.")
    wallpaper_test_result = subprocess.run([sys.executable, str(wallpaper_test)], cwd=ROOT, capture_output=True, text=True)
    if wallpaper_test_result.returncode != 0:
        die("Clean theme background regression tests failed: " + wallpaper_test_result.stdout + wallpaper_test_result.stderr)
    print(wallpaper_test_result.stdout.strip())

    src = choose_zip()
    print(f"PHASE0 SOURCE: {src.name}")
    with tempfile.TemporaryDirectory(prefix="rovex-phase0-") as td:
        td = Path(td)
        current = td / "current"
        baseline = td / "baseline"
        current.mkdir()
        baseline.mkdir()
        extract(src, current)
        project = find_project(current)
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
            ui_overlay = ROOT / ".github" / "ci" / "rovex_742_pixel_expressive_ui_overlay.py"
            if not ui_overlay.is_file():
                die("Missing exact Pixel Expressive UI overlay.")
            ui_result = subprocess.run([sys.executable, str(ui_overlay), str(project)], capture_output=True, text=True)
            if ui_result.returncode != 0:
                die("Pixel Expressive UI overlay failed: " + ui_result.stdout + ui_result.stderr)
            print(ui_result.stdout.strip())
            home_ui_overlay = ROOT / ".github" / "ci" / "rovex_743_pixel_home_surface_hierarchy_overlay.py"
            if not home_ui_overlay.is_file():
                die("Missing exact Pixel Home surface hierarchy overlay.")
            home_ui_result = subprocess.run([sys.executable, str(home_ui_overlay), str(project)], capture_output=True, text=True)
            if home_ui_result.returncode != 0:
                die("Pixel Home surface hierarchy overlay failed: " + home_ui_result.stdout + home_ui_result.stderr)
            print(home_ui_result.stdout.strip())
            quiz_chrome_overlay = ROOT / ".github" / "ci" / "rovex_744_quiz_chrome_overlay.py"
            if not quiz_chrome_overlay.is_file():
                die("Missing exact quiz chrome inset/layout overlay.")
            quiz_chrome_result = subprocess.run([sys.executable, str(quiz_chrome_overlay), str(project)], capture_output=True, text=True)
            if quiz_chrome_result.returncode != 0:
                die("Quiz chrome inset/layout overlay failed: " + quiz_chrome_result.stdout + quiz_chrome_result.stderr)
            print(quiz_chrome_result.stdout.strip())
            wallpaper_overlay = ROOT / ".github" / "ci" / "rovex_745_remove_theme_wallpapers_overlay.py"
            if not wallpaper_overlay.is_file():
                die("Missing exact theme wallpaper removal overlay.")
            wallpaper_result = subprocess.run([sys.executable, str(wallpaper_overlay), str(project)], capture_output=True, text=True)
            if wallpaper_result.returncode != 0:
                die("Theme wallpaper removal overlay failed: " + wallpaper_result.stdout + wallpaper_result.stderr)
            print(wallpaper_result.stdout.strip())
            theme_manager = read_text(project / "app/src/main/java/com/localqbank/library/ThemeManager.kt")
            resilience_source = read_text(project / "app/src/main/java/com/localqbank/library/ResilienceManager.kt")
            if "RovexBundledVisualAssets" in theme_manager or "RovexPixelExpressiveDrawable" in theme_manager:
                die("Default theme wallpaper renderer remains active.")
            if "val bitmap = custom ?: return base" not in theme_manager:
                die("Explicit user wallpaper opt-in path is missing.")
            if "RovexBundledVisualAssets.preload" in resilience_source:
                die("Bundled wallpaper preload remains active.")
            quiz_activity = read_text(project / "app/src/main/java/com/localqbank/library/QuizActivity.kt")
            quiz_layout = read_text(project / "app/src/main/java/com/localqbank/library/QuizLayoutBuilder.kt")
            for marker in ["bars.hide(WindowInsetsCompat.Type.statusBars())", "bars.show(WindowInsetsCompat.Type.navigationBars())", "Type.displayCutout()).top", "Type.navigationBars()).bottom"]:
                if marker not in quiz_activity:
                    die("Quiz window safe-inset contract is missing: " + marker)
            for marker in ["dp(48)", "dp(42)", "RovexVisualSurfaceStyle.glass(context, 24f, true)", "dp(44)"]:
                if marker not in quiz_layout:
                    die("Quiz header/footer geometry contract is missing: " + marker)
            home_ui_source = read_text(project / "app/src/main/java/com/localqbank/library/RovexHomeRevolution.kt")
            home_style_source = read_text(project / "app/src/main/java/com/localqbank/library/RovexVisualSurfaceStyle.kt")
            daily_hub_source = read_text(project / "app/src/main/java/com/localqbank/library/RovexDailyStudyHub.kt")
            for marker in ["private fun homeInteractiveSurface", "background=homeInteractiveSurface(a,18f,false)", "rovex_home_daily_motivation"]:
                if marker not in home_ui_source:
                    die("Pixel Home surface hierarchy contract is missing: " + marker)
            for marker in ["fun homeInteractive(", "fun homePanel("]:
                if marker not in home_style_source:
                    die("Shared Pixel Home surface owner is missing: " + marker)
            if "RovexVisualSurfaceStyle.homePanel(c, 22f)" not in daily_hub_source:
                die("Daily Study Hub does not use the shared Pixel panel policy.")
            ui_test_source = read_text(project / "app/src/test/java/com/localqbank/library/RovexPixelExpressiveUiRegressionSourceTest.kt")
            for marker in ["pixelPaletteIsChromaticAndHasGeometry", "quizChromeUsesFloatingControls", "flashcardControlsStartLeftAndFooterHasNoSkip"]:
                if marker not in ui_test_source:
                    die("Pixel Expressive regression source is missing: " + marker)
            ui_gradle = read_text(project / "app/build.gradle.kts")
            if 'versionName = "8.3.736"' not in ui_gradle or "versionCode = 822" not in ui_gradle:
                die("Pixel Expressive candidate version increment is missing.")
            home = read_text(project / "app/src/main/java/com/localqbank/library/RovexHomeRevolution.kt")
            online_activity = read_text(project / "app/src/main/java/com/localqbank/library/RovexOnlineActivity.kt")
            if "fun currentUser(context: Context): FirebaseUser? = authOrNull(context)?.currentUser" not in online:
                die("Rovex Online current-user lookup is not routed through the optional Firebase boundary.")
            if "FirebaseAuth.getInstance()" in online:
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
        db_construction_diff(current, baseline)
        test_presence_audit(project)

        out = ROOT / "phase0-verification-manifest.json"
        write_manifest(out, src, project, source_version, source_code)
        print("PHASE0 STATIC AUDIT: PASS (after exact Phase-0 repair application)")
        print("PHASE0 TEST-PRESENCE AUDIT: PASS")
        print("IMPORTANT: executable tests/build/device are separate CI gates.")

if __name__ == "__main__":
    main()
