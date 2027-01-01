#!/usr/bin/env bash
set -euo pipefail
ROOT="$GITHUB_WORKSPACE"
WORK="$RUNNER_TEMP/adaptive-android"
rm -rf "$WORK" "$ROOT/.adaptive-source"
mkdir -p "$WORK/source" "$WORK/reports"
log() { printf '[adaptive] %s\n' "$*"; }
fail() { log "FATAL: $*"; exit 1; }
candidate="$SOURCE_FILE"
if [[ -n "$candidate" && -f "$ROOT/$candidate" ]]; then candidate="$ROOT/$candidate"; elif [[ -n "$candidate" && ! -f "$candidate" ]]; then fail "Requested SOURCE_FILE does not exist: $candidate"; fi
if [[ -z "$candidate" && -f "$ROOT/phase0-selected-source.txt" ]]; then
  p="$(head -n1 "$ROOT/phase0-selected-source.txt" | tr -d '\r')"
  if [[ -f "$p" ]]; then
    candidate="$p"
  elif [[ -f "$ROOT/$p" ]]; then
    candidate="$ROOT/$p"
  fi
fi
if [[ -z "$candidate" ]]; then candidate="$(python3 - "$ROOT" <<'PY'
import os,re,sys,zipfile
root=sys.argv[1]; items=[]
for dp,dn,fn in os.walk(root):
    dn[:] = [d for d in dn if d != '.git']
    for n in fn:
        if n.lower().endswith('.zip'):
            p=os.path.join(dp,n); code=-1
            try:
                with zipfile.ZipFile(p) as z:
                    for name in z.namelist():
                        if not name.endswith(('build.gradle','build.gradle.kts')): continue
                        try: text=z.read(name).decode('utf-8','ignore')
                        except Exception: continue
                        for m in re.finditer(r'\bversionCode\s*(?:=|\s)\s*(\d+)',text): code=max(code,int(m.group(1)))
            except Exception: pass
            items.append((code,os.path.getmtime(p),p))
if items:
    # Prefer a compile-repair archive over the original move archive when
    # multiple archives expose the same highest versionCode.
    items.sort(
        key=lambda x: (
            x[0],
            1 if "CompileRepair_Source.zip" in os.path.basename(x[2]) else 0,
            x[1],
            x[2],
        ),
        reverse=True,
    )
    print(items[0][2])
PY
)"; fi
project="$ROOT"
if [[ -n "$candidate" && "$candidate" == *.zip ]]; then
  log "Selected source archive: $candidate"
  sha256sum "$candidate" | tee "$WORK/reports/source.sha256"
  unzip -q "$candidate" -d "$WORK/source/unpacked"
  project=""
  while IFS= read -r settings_file; do
    root="$(dirname "$settings_file")"; found=false
    while IFS= read -r build_file; do
      if grep -Eq 'com\.android\.application|com\.android\.application\.kotlin|com\.android\.library|com\.android\.library\.kotlin' "$build_file"; then found=true; break; fi
    done < <(find "$root" -maxdepth 2 -type f \( -name build.gradle -o -name build.gradle.kts \) -print)
    if [[ "$found" == true ]]; then project="$root"; break; fi
  done < <(find "$WORK/source/unpacked" -type f \( -name settings.gradle -o -name settings.gradle.kts \) -print)
  [[ -n "$project" ]] || fail "ZIP contains Gradle settings but no Android application/library module"
  # v8.3.732 carries malformed Phase 21 source-contract assertions; repair only its test source.
  if [[ "$(basename "$candidate")" == "Rovex_v8.3.732_Phase22_Home_StudyTools_Source.zip" ]]; then
    python3 "$ROOT/.github/ci/rovex_phase21_contract_test_repair_overlay.py" "$project"
  fi
  # v8.3.446 is an auditable CI overlay over the repository-stored v8.3.445
  # source archive. It is intentionally version-specific and is applied only to
  # that exact baseline; future source archives must carry their own repairs.
  if [[ "$(basename "$candidate")" == "Rovex_v8.3.445_CI_RuntimeRegression_RootRepair_Source.zip" ]]; then
    python3 "$ROOT/.github/ci/rovex_446_overlay2.py" "$project"
  fi
  if [[ "$(basename "$candidate")" == "Rovex_v8.3.615_Clinical_Day_Imported_Motion_Phase_Source.zip" ]]; then
    python3 "$ROOT/.github/ci/rovex_616_clinical_day_background_overlay.py" "$project"
  fi

  # v8.3.735 conditionally applies the Crashlytics Gradle plugin when Firebase
  # configuration is present, but unconditionally configures its extension.
  # Guard that DSL only for this exact archive so offline/source-only CI builds
  # do not fail during Gradle project configuration.
  if [[ "$(basename "$candidate")" == "Rovex_v8.3.735_Material_You_Dynamic_Theme_Source.zip" ]]; then
    python3 "$ROOT/.github/ci/rovex_736_crashlytics_optional_plugin_overlay.py" "$project"
  fi
  if [[ "$(basename "$candidate")" == "Rovex_v8.3.735_Material_You_Dynamic_Theme_Source.zip" ]]; then
    python3 "$ROOT/.github/ci/rovex_737_google_client_id_optional_resource_overlay.py" "$project"
  fi
  # v8.3.735 has stale source-contract assertions from older Home/theme revisions.
  # Align only those assertions and make palette factories host-JVM deterministic.
  if [[ "$(basename "$candidate")" == "Rovex_v8.3.735_Material_You_Dynamic_Theme_Source.zip" ]]; then
    python3 "$ROOT/.github/ci/rovex_738_test_palette_repair_overlay.py" "$project"
  fi
  if [[ "$(basename "$candidate")" == "Rovex_v8.3.735_Material_You_Dynamic_Theme_Source.zip" ]]; then
    python3 "$ROOT/.github/ci/rovex_739_motion_theme_token_overlay.py" "$project"
  fi
  if [[ "$(basename "$candidate")" == "Rovex_v8.3.735_Material_You_Dynamic_Theme_Source.zip" ]]; then
    python3 "$ROOT/.github/ci/rovex_740_optional_firebase_startup_overlay.py" "$project"
  fi
  if [[ "$(basename "$candidate")" == "Rovex_v8.3.735_Material_You_Dynamic_Theme_Source.zip" ]]; then
    python3 "$ROOT/.github/ci/rovex_741_optional_firebase_auth_boundary_overlay.py" "$project"
  fi

  # Pixel Expressive UI is a separate, version-pinned presentation chain.
  # Keep the existing Firebase/source-boundary overlays above intact.
  if [[ "$(basename "$candidate")" == "Rovex_v8.3.735_Material_You_Dynamic_Theme_Source.zip" ]]; then
    python3 "$ROOT/.github/ci/rovex_742_pixel_expressive_ui_overlay.py" "$project"
    python3 "$ROOT/.github/ci/rovex_743_pixel_home_surface_hierarchy_overlay.py" "$project"
    python3 "$ROOT/.github/ci/rovex_744_quiz_chrome_overlay.py" "$project"
    python3 "$ROOT/.github/ci/rovex_745_remove_theme_wallpapers_overlay.py" "$project"
    python3 "$ROOT/.github/ci/rovex_746_exam_distribution_overlay.py" "$project"
    python3 "$ROOT/.github/ci/rovex_747_home_progress_compaction_overlay.py" "$project"
    python3 "$ROOT/.github/ci/rovex_748_chromatic_dashboard_overlay.py" "$project"
    python3 "$ROOT/.github/ci/rovex_749_dashboard_proportion_audit_overlay.py" "$project"
    python3 "$ROOT/.github/ci/rovex_750_home_today_glass_overlay.py" "$project"
    python3 "$ROOT/.github/ci/rovex_751_home_continue_qbank_footer_overlay.py" "$project"
    python3 "$ROOT/.github/ci/rovex_752_aurora_progress_graph_overlay.py" "$project"
    python3 "$ROOT/.github/ci/rovex_753_semantic_color_ownership_overlay.py" "$project"
    python3 "$ROOT/.github/ci/rovex_754_qbank_explorer_graph_overlay.py" "$project"
    python3 "$ROOT/.github/ci/rovex_756_compose_kotlin_alignment_overlay.py" "$project"
    python3 "$ROOT/.github/ci/rovex_755_clinical_route_overlay.py" "$project"
    python3 "$ROOT/.github/ci/rovex_757_qbank_catalog_terminal_overlay.py" "$project"
    python3 -m py_compile "$ROOT/.github/ci/rovex_758_flashcard_session_snapshot_overlay.py"
    python3 "$ROOT/.github/ci/rovex_758_flashcard_session_snapshot_overlay.py" "$project"
    python3 -m py_compile "$ROOT/.github/ci/rovex_759_pixel_dynamic_theme_typography_overlay.py"
    python3 "$ROOT/.github/ci/rovex_759_pixel_dynamic_theme_typography_overlay.py" "$project"
    python3 -m py_compile "$ROOT/.github/ci/rovex_760_qbank_exam_selector_overlay.py"
    python3 "$ROOT/.github/ci/rovex_760_qbank_exam_selector_overlay.py" "$project"
    python3 -m py_compile "$ROOT/.github/ci/rovex_761_m3_expressive_qbank_back_overlay.py"
    python3 "$ROOT/.github/ci/rovex_761_m3_expressive_qbank_back_overlay.py" "$project"
    # Phase 762 replaces the muted glass-like Pixel surfaces with vivid, multi-accent material.
    python3 -m py_compile "$ROOT/.github/ci/rovex_762_pixel_vivid_surfaces_overlay.py"
    python3 "$ROOT/.github/ci/rovex_762_pixel_vivid_surfaces_overlay.py" "$project"
    pixel_vivid_before="$(find "$project" -type f ! -path '*/build/*' ! -path '*/.gradle/*' -print0 | sort -z | xargs -0 -r sha256sum | sha256sum | awk '{print $1}')"
    python3 "$ROOT/.github/ci/rovex_762_pixel_vivid_surfaces_overlay.py" "$project"
    pixel_vivid_after="$(find "$project" -type f ! -path '*/build/*' ! -path '*/.gradle/*' -print0 | sort -z | xargs -0 -r sha256sum | sha256sum | awk '{print $1}')"
    [[ "$pixel_vivid_before" == "$pixel_vivid_after" ]] || fail "Phase 762 Pixel vivid-surface overlay is not idempotent"
    log "PASS: Phase 762 vivid Pixel surfaces and second-application idempotence"

    # Apply Phase 23 after the 742–761 stack but before Phase 1/2 data/performance overlays.
    python3 -m py_compile "$ROOT/.github/ci/rovex_phase23_ben_minicpm_orbit_overlay.py"
    python3 "$ROOT/.github/ci/rovex_phase23_ben_minicpm_orbit_overlay.py" "$project"
    # Phase 24 pins the selected model across Binder/native layers, moves model imports off-main, and hardens MBBS evidence mapping.
    python3 -m py_compile "$ROOT/.github/ci/rovex_phase24_minicpm_qbank_audit_overlay.py"
    python3 "$ROOT/.github/ci/rovex_phase24_minicpm_qbank_audit_overlay.py" "$project"
    # Keep the pre-existing MiniCPM primary-path source contract aligned with the pinned-model call.
    python3 -m py_compile "$ROOT/.github/ci/rovex_phase24_minicpm_test_contract_overlay.py"
    python3 "$ROOT/.github/ci/rovex_phase24_minicpm_test_contract_overlay.py" "$project"

    # Re-run the complete Phase 23/24 stack before later overlays. The hash guard
    # proves that a second application is a true no-op, not merely a successful exit.
    overlay_manifest() {
      find "$project" -type f ! -path '*/build/*' ! -path '*/.gradle/*' -print0 |
        sort -z | xargs -0 -r sha256sum
    }
    overlay_before_manifest="$(overlay_manifest)"
    overlay_before="$(printf '%s\n' "$overlay_before_manifest" | sha256sum | awk '{print $1}')"
    python3 "$ROOT/.github/ci/rovex_phase23_ben_minicpm_orbit_overlay.py" "$project"
    python3 "$ROOT/.github/ci/rovex_phase24_minicpm_qbank_audit_overlay.py" "$project"
    python3 "$ROOT/.github/ci/rovex_phase24_minicpm_test_contract_overlay.py" "$project"
    overlay_after_manifest="$(overlay_manifest)"
    overlay_after="$(printf '%s\n' "$overlay_after_manifest" | sha256sum | awk '{print $1}')"
    if [[ "$overlay_before" != "$overlay_after" ]]; then
      echo "Phase 23/24 second-application changed-file manifest:"
      diff -u <(printf '%s\n' "$overlay_before_manifest") <(printf '%s\n' "$overlay_after_manifest") || true
      fail "Phase 23/24 overlays changed source on second application"
    fi
    log "PASS: Phase 23/24 ordering and repeat-application idempotence"

    python3 -m py_compile "$ROOT/.github/ci/rovex_phase1_qbank_stability_overlay.py"
    python3 "$ROOT/.github/ci/rovex_phase1_qbank_stability_overlay.py" "$project"
    python3 -m py_compile "$ROOT/.github/ci/rovex_phase2_flashcard_performance_overlay.py"
    python3 "$ROOT/.github/ci/rovex_phase2_flashcard_performance_overlay.py" "$project"

    # Phase 25 removes MiniCPM from Ben and applies a separately owned process,
    # model store, resource governor, IPC, workspace, memory, tools and analytics.
    python3 -m py_compile "$ROOT/.github/ci/rovex_phase25_minicpm_independent_runtime_overlay.py"
    python3 "$ROOT/.github/ci/rovex_phase25_minicpm_independent_runtime_overlay.py" "$project"
    phase25_applied_manifest="$(overlay_manifest)"
    python3 "$ROOT/.github/ci/rovex_phase25_minicpm_independent_runtime_overlay.py" "$project"
    phase25_repeat_manifest="$(overlay_manifest)"
    if [[ "$phase25_applied_manifest" != "$phase25_repeat_manifest" ]]; then
      echo "Phase 25 second-application changed-file manifest:"
      diff -u <(printf '%s\\n' "$phase25_applied_manifest") <(printf '%s\\n' "$phase25_repeat_manifest") || true
      fail "Phase 25 overlay changed source on second application"
    fi
    log "PASS: Phase 25 overlay applied once and is idempotent"

    # Phase 26 adds reviewable MiniCPM-generated question sets through the existing QBank writer.
    python3 -m py_compile "$ROOT/.github/ci/rovex_phase26_custom_question_set_overlay.py"
    python3 "$ROOT/.github/ci/rovex_phase26_custom_question_set_overlay.py" "$project"
    phase26_applied_manifest="$(overlay_manifest)"
    python3 "$ROOT/.github/ci/rovex_phase26_custom_question_set_overlay.py" "$project"
    phase26_repeat_manifest="$(overlay_manifest)"
    if [[ "$phase26_applied_manifest" != "$phase26_repeat_manifest" ]]; then
      echo "Phase 26 second-application changed-file manifest:"
      diff -u <(printf '%s\\n' "$phase26_applied_manifest") <(printf '%s\\n' "$phase26_repeat_manifest") || true
      fail "Phase 26 overlay changed source on second application"
    fi
    log "PASS: Phase 26 custom question-set overlay applied once and is idempotent"

    # Phase 27 makes neural medical drafts fail closed when no retrieved evidence exists.
    python3 -m py_compile "$ROOT/.github/ci/rovex_phase27_ben_grounding_overlay.py"
    python3 "$ROOT/.github/ci/rovex_phase27_ben_grounding_overlay.py" "$project"
    phase27_applied_manifest="$(overlay_manifest)"
    python3 "$ROOT/.github/ci/rovex_phase27_ben_grounding_overlay.py" "$project"
    phase27_repeat_manifest="$(overlay_manifest)"
    if [[ "$phase27_applied_manifest" != "$phase27_repeat_manifest" ]]; then
      echo "Phase 27 second-application changed-file manifest:"
      diff -u <(printf '%s\n' "$phase27_applied_manifest") <(printf '%s\n' "$phase27_repeat_manifest") || true
      fail "Phase 27 Ben grounding overlay changed source on second application"
    fi
    log "PASS: Phase 27 Ben grounding overlay applied once and is idempotent"

    # Phase 28 avoids Maven Central 429 throttling while preserving Central as a fallback.
    python3 -m py_compile "$ROOT/.github/ci/rovex_phase28_maven_mirror_overlay.py"
    python3 "$ROOT/.github/ci/rovex_phase28_maven_mirror_overlay.py" "$project"
    phase28_applied_manifest="$(overlay_manifest)"
    python3 "$ROOT/.github/ci/rovex_phase28_maven_mirror_overlay.py" "$project"
    phase28_repeat_manifest="$(overlay_manifest)"
    if [[ "$phase28_applied_manifest" != "$phase28_repeat_manifest" ]]; then
      echo "Phase 28 second-application changed-file manifest:"
      diff -u <(printf '%s\n' "$phase28_applied_manifest") <(printf '%s\n' "$phase28_repeat_manifest") || true
      fail "Phase 28 Maven mirror overlay changed source on second application"
    fi
    log "PASS: Phase 28 Maven mirror overlay applied once and is idempotent"

    # Phase 29 hardens the independent MiniCPM runtime and its failure boundaries.
    python3 -m py_compile "$ROOT/.github/ci/rovex_phase29_minicpm_runtime_overlay.py"
    python3 "$ROOT/.github/ci/rovex_phase29_minicpm_runtime_overlay.py" "$project"
    phase29_applied_manifest="$(overlay_manifest)"
    python3 "$ROOT/.github/ci/rovex_phase29_minicpm_runtime_overlay.py" "$project"
    phase29_repeat_manifest="$(overlay_manifest)"
    if [[ "$phase29_applied_manifest" != "$phase29_repeat_manifest" ]]; then
      echo "Phase 29 second-application changed-file manifest:"
      diff -u <(printf '%s\n' "$phase29_applied_manifest") <(printf '%s\n' "$phase29_repeat_manifest") || true
      fail "Phase 29 MiniCPM runtime overlay changed source on second application"
    fi
    log "PASS: Phase 29 MiniCPM runtime overlay applied once and is idempotent"

    python3 -m py_compile "$ROOT/.github/ci/rovex_phase29b_minicpm_final_overlay.py"
    python3 "$ROOT/.github/ci/rovex_phase29b_minicpm_final_overlay.py" "$project"
    phase29b_applied_manifest="$(overlay_manifest)"
    python3 "$ROOT/.github/ci/rovex_phase29b_minicpm_final_overlay.py" "$project"
    phase29b_repeat_manifest="$(overlay_manifest)"
    if [[ "$phase29b_applied_manifest" != "$phase29b_repeat_manifest" ]]; then
      echo "Phase 29B second-application changed-file manifest:"
      diff -u <(printf '%s\n' "$phase29b_applied_manifest") <(printf '%s\n' "$phase29b_repeat_manifest") || true
      fail "Phase 29B MiniCPM finalization overlay changed source on second application"
    fi
    log "PASS: Phase 29B MiniCPM finalization overlay applied once and is idempotent"

    # Phase 30 removes redundant QBank/Flashcard lifecycle reloads and reuses the exam taxonomy index.
    python3 -m py_compile "$ROOT/.github/ci/rovex_loading_reuse_overlay.py"
    python3 "$ROOT/.github/ci/rovex_loading_reuse_overlay.py" "$project"
    phase30_applied_manifest="$(overlay_manifest)"
    python3 "$ROOT/.github/ci/rovex_loading_reuse_overlay.py" "$project"
    phase30_repeat_manifest="$(overlay_manifest)"
    if [[ "$phase30_applied_manifest" != "$phase30_repeat_manifest" ]]; then
      echo "Phase 30 second-application changed-file manifest:"
      diff -u <(printf '%s\n' "$phase30_applied_manifest") <(printf '%s\n' "$phase30_repeat_manifest") || true
      fail "Phase 30 loading reuse overlay changed source on second application"
    fi
    log "PASS: Phase 30 QBank/Flashcard loading reuse overlay applied once and is idempotent"

    # Re-assert ViewCompat after every source transformation: later overlays can
    # rewrite RenActivity's import header. The compile input is the acceptance boundary.
    python3 -m py_compile "$ROOT/.github/ci/rovex_763_ren_viewcompat_import_overlay.py"
    python3 "$ROOT/.github/ci/rovex_763_ren_viewcompat_import_overlay.py" "$project"
    phase763_final_before="$(find "$project" -type f ! -path '*/build/*' ! -path '*/.gradle/*' -print0 | sort -z | xargs -0 -r sha256sum | sha256sum | awk '{print $1}')"
    python3 "$ROOT/.github/ci/rovex_763_ren_viewcompat_import_overlay.py" "$project"
    phase763_final_after="$(find "$project" -type f ! -path '*/build/*' ! -path '*/.gradle/*' -print0 | sort -z | xargs -0 -r sha256sum | sha256sum | awk '{print $1}')"
    [[ "$phase763_final_before" == "$phase763_final_after" ]] || fail "Final RenActivity ViewCompat repair is not idempotent"
    python3 - "$project" <<'PY'
import sys
from pathlib import Path
files = list((Path(sys.argv[1]) / "app/src/main/java").glob("**/RenActivity.kt"))
if len(files) != 1:
    raise SystemExit(f"FAIL: expected one final RenActivity.kt, found {len(files)}")
source = files[0].read_text(encoding="utf-8")
symbol = "import androidx.core.view.ViewCompat"
usage = "ViewCompat.requestApplyInsets(root)"
if source.splitlines().count(symbol) != 1 or source.count(usage) != 1:
    raise SystemExit("FAIL: final Gradle input does not contain exactly one ViewCompat import and call")
print("PASS: final Gradle input contains exactly one ViewCompat import and requestApplyInsets call")
PY
    log "PASS: final compile-input ViewCompat contract"

    # Phase 764 repairs three independent emulator instrumentation defects:
    # WorkManager test cleanup races, asynchronous IME visibility synchronization,
    # and WCAG contrast loss in vivid Pixel gradient stops.
    python3 -m py_compile "$ROOT/.github/ci/rovex_764_instrumentation_contrast_overlay.py"
    python3 "$ROOT/.github/ci/rovex_764_instrumentation_contrast_overlay.py" "$project"
    phase764_applied_manifest="$(overlay_manifest)"
    python3 "$ROOT/.github/ci/rovex_764_instrumentation_contrast_overlay.py" "$project"
    phase764_repeat_manifest="$(overlay_manifest)"
    if [[ "$phase764_applied_manifest" != "$phase764_repeat_manifest" ]]; then
      echo "Phase 764 second-application changed-file manifest:"
      diff -u <(printf '%s\n' "$phase764_applied_manifest") <(printf '%s\n' "$phase764_repeat_manifest") || true
      fail "Phase 764 instrumentation/contrast overlay is not idempotent"
    fi
    log "PASS: Phase 764 instrumentation repairs and second-application idempotence"

    mkdir -p "$project/app/src/test/java/com/localqbank/library" "$project/app/src/androidTest/java/com/localqbank/library"
    cp "$ROOT/app/src/test/java/com/localqbank/library/RovexExpressiveQBankNavigationRegressionTest.kt" "$project/app/src/test/java/com/localqbank/library/"
    cp "$ROOT/app/src/androidTest/java/com/localqbank/library/RovexQBankBackNavigationInstrumentedTest.kt" "$project/app/src/androidTest/java/com/localqbank/library/"
  fi

  if [[ "$(basename "$candidate")" == "Rovex_v8.3.711_Phase1_SearchIndexReadinessCostFix_Source.zip" ]]; then
    python3 "$ROOT/.github/ci/rovex_phase0_overlay.py" "$project"
    python3 "$ROOT/.github/ci/rovex_phase1_import_flashcard_performance_overlay.py" "$project"
    python3 "$ROOT/.github/ci/rovex_phase2_productivity_ui_overlay.py" "$project"
    python3 "$ROOT/.github/ci/rovex_phase3_flashcard_efficiency_overlay.py" "$project"
    python3 "$ROOT/.github/ci/rovex_phase4_qbank_callbacks_overlay.py" "$project"
    python3 "$ROOT/.github/ci/rovex_phase5_living_glass_overlay.py" "$project"
    python3 "$ROOT/.github/ci/rovex_phase6_ime_qbank_density_overlay.py" "$project"
    python3 "$ROOT/.github/ci/rovex_phase7_flashcard_snapshot_overlay.py" "$project"
    python3 "$ROOT/.github/ci/rovex_phase8_ben_cockpit_intelligence_overlay.py" "$project"
    python3 "$ROOT/.github/ci/rovex_phase9_ben_qbank_learning_overlay.py" "$project"
    python3 "$ROOT/.github/ci/rovex_phase10_ben_slm_overlay.py" "$project"
    python3 "$ROOT/.github/ci/rovex_phase11_ben_qbank_sft_export_overlay.py" "$project"
    python3 "$ROOT/.github/ci/rovex_phase12_ben_gpu_backend_overlay.py" "$project"
    python3 "$ROOT/.github/ci/rovex_phase13_ben_slm_memory_gate_overlay.py" "$project"
    python3 "$ROOT/.github/ci/rovex_phase14_minicpm5_portable_overlay.py" "$project"
    python3 "$ROOT/.github/ci/rovex_phase15_ben_native_ownership_audit_overlay.py" "$project"
    python3 "$ROOT/.github/ci/rovex_phase16_ben_model_integrity_overlay.py" "$project"
    python3 "$ROOT/.github/ci/rovex_phase17_ben_runtime_cleanup_overlay.py" "$project"
    python3 "$ROOT/.github/ci/rovex_phase18_kotlin_test_tempdir_overlay.py" "$project"
    python3 "$ROOT/.github/ci/rovex_phase19_test_contract_alignment_overlay.py" "$project"
    python3 "$ROOT/.github/ci/rovex_phase20_compact_glass_accessibility_overlay.py" "$project"
  fi

fi

# Later source archives can already contain the independent MiniCPM runtime while
# retaining the older 256-token decode/640-character prompt policy. Keep the
# policy migration active for those archives too; the full Phase 25 overlay above
# remains exclusive to its original v8.3.735 source chain.
if [[ "$(basename "$candidate")" != "Rovex_v8.3.735_Material_You_Dynamic_Theme_Source.zip" && \
      -f "$project/app/src/main/java/com/localqbank/library/MiniCpmInferenceService.kt" && \
      -f "$project/app/src/main/java/com/localqbank/library/MiniCpmContextBudget.kt" ]]; then
  python3 -m py_compile "$ROOT/.github/ci/rovex_phase25_minicpm_independent_runtime_overlay.py"
  python3 "$ROOT/.github/ci/rovex_phase25_minicpm_independent_runtime_overlay.py" "$project" --context-budget-only
  phase25_budget_after="$(find "$project" -type f ! -path '*/build/*' ! -path '*/.gradle/*' -print0 | sort -z | xargs -0 -r sha256sum | sha256sum | awk '{print $1}')"
  python3 "$ROOT/.github/ci/rovex_phase25_minicpm_independent_runtime_overlay.py" "$project" --context-budget-only
  phase25_budget_repeat="$(find "$project" -type f ! -path '*/build/*' ! -path '*/.gradle/*' -print0 | sort -z | xargs -0 -r sha256sum | sha256sum | awk '{print $1}')"
  [[ "$phase25_budget_after" == "$phase25_budget_repeat" ]] || fail "Downstream MiniCPM context-budget migration is not idempotent"
  log "PASS: downstream MiniCPM context-budget migration and idempotence"
fi

[[ -d "$project" ]] || fail "Resolved project directory does not exist: $project"
# ZIP archives and cross-platform packagers may strip the Unix executable bit.
# Normalize the launcher before CI invokes it as ./gradlew.
[[ -f "$project/gradlew" ]] || fail "Gradle wrapper not found: $project/gradlew"
chmod 755 "$project/gradlew"
test -x "$project/gradlew" || fail "Gradle wrapper is not executable: $project/gradlew"
log "Gradle launcher executable bit verified"
[[ -f "$project/gradlew" ]] || fail "Gradle wrapper not found: $project/gradlew"
[[ -f "$project/settings.gradle" || -f "$project/settings.gradle.kts" ]] || fail "Gradle settings not found: $project"
# A plugin declaration with "apply false" only makes the plugin available to
# subprojects; it does not make the root project an Android application/library.
# Match actual plugin-application lines and ignore comments and apply-false lines.
has_applied_android_plugin() {
  local file="$1" plugin_regex="$2"
  awk -v pattern="$plugin_regex" '
    /^[[:space:]]*(\/\/|#)/ { next }
    $0 ~ pattern && $0 !~ /apply[[:space:]]+false([[:space:]]|$)/ { found=1 }
    END { exit !found }
  ' "$file"
}
app_module=""; library_module=""
while IFS= read -r f; do
  if has_applied_android_plugin "$f" 'com\.android\.application|com\.android\.application\.kotlin'; then app_module="$(dirname "$f")"; break; fi
  if [[ -z "$library_module" ]] && has_applied_android_plugin "$f" 'com\.android\.library|com\.android\.library\.kotlin'; then library_module="$(dirname "$f")"; fi
done < <(find "$project" -type f \( -name build.gradle -o -name build.gradle.kts \) ! -path '*/build/*' -print)
module="$app_module"; [[ -n "$module" ]] || module="$library_module"; [[ -n "$module" ]] || fail "No Android Gradle application/library module discovered"
if [[ "$module" == "$project" ]]; then module_path=":"; else rel="$(realpath --relative-to="$project" "$module")"; module_path=":$(printf '%s' "$rel" | tr '/' ':')"; fi
is_application=false
[[ -n "$app_module" ]] && is_application=true
{
  printf 'ADAPTIVE_PROJECT=%s\n' "$project"
  printf 'ADAPTIVE_MODULE=%s\n' "$module"
  printf 'ADAPTIVE_MODULE_PATH=%s\n' "$module_path"
  printf 'ADAPTIVE_IS_APPLICATION=%s\n' "$is_application"
} >> "$GITHUB_ENV"
{
  printf 'project=%s\n' "$project"
  printf 'module=%s\n' "$module"
  printf 'module_path=%s\n' "$module_path"
  printf 'is_application=%s\n' "$is_application"
} >> "$GITHUB_OUTPUT"
mkdir -p "$ROOT/.adaptive-source"; cp -a "$project/." "$ROOT/.adaptive-source/"
log "Project: $project"; log "Android module: $module ($module_path)"
