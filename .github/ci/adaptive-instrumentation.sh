#!/usr/bin/env bash
set -euo pipefail

ROOT="$GITHUB_WORKSPACE"
SERIAL="emulator-$EMULATOR_PORT"
PROJECT="$ROOT/.adaptive-source"
LOG="$ROOT/.adaptive-instrumentation.log"
APK_DIR="$PROJECT/.ci-test-apks"
DEBUG_APK="$APK_DIR/app-debug.apk"
TEST_APK="$APK_DIR/app-debug-androidTest.apk"

: > "$LOG"
cleanup() {
  rc=$?
  if [[ "$rc" -ne 0 ]]; then
    {
      echo "===== adaptive instrumentation diagnostics ====="
      echo "exit=$rc serial=$SERIAL"
      adb -s "$SERIAL" shell pm list instrumentation 2>&1 || true
      adb -s "$SERIAL" shell pm list packages 2>&1 | head -300 || true
      adb -s "$SERIAL" logcat -d -v threadtime 2>&1 || true
    } >> "$LOG"
    cat "$LOG"
  fi
  exit "$rc"
}
trap cleanup EXIT

test -s "$DEBUG_APK"
test -s "$TEST_APK"
adb -s "$SERIAL" wait-for-device

boot_ok=false
for _ in $(seq 1 60); do
  if [[ "$(adb -s "$SERIAL" shell getprop sys.boot_completed 2>/dev/null | tr -d '\r')" == "1" ]]; then
    boot_ok=true
    break
  fi
  sleep 2
done
[[ "$boot_ok" == true ]]

adb -s "$SERIAL" install -r -d "$DEBUG_APK"
adb -s "$SERIAL" install -r -d "$TEST_APK"

runner_line=""
for _ in $(seq 1 30); do
  runner_line="$(adb -s "$SERIAL" shell pm list instrumentation 2>/dev/null | tr -d '\r' | grep '^instrumentation:' | head -1 || true)"
  [[ -n "$runner_line" ]] && break
  sleep 1
done
[[ -n "$runner_line" ]]

runner="$(printf '%s\n' "$runner_line" | sed 's/^instrumentation://' | awk '{print $1}')"
[[ "$runner" == */* ]]
echo "Discovered instrumentation runner: $runner"

set +e
timeout 1800s adb -s "$SERIAL" shell am instrument -w -r "$runner" > "$LOG" 2>&1
adb_rc=$?
set -e
cat "$LOG"

if [[ "$adb_rc" -ne 0 ]]; then
  echo "ADB invocation itself failed: rc=$adb_rc"
  exit "$adb_rc"
fi

if grep -Eq '^INSTRUMENTATION_FAILED:|^INSTRUMENTATION_ABORTED:|^INSTRUMENTATION_STATUS_CODE: -1$|^INSTRUMENTATION_STATUS_CODE: -2$' "$LOG"; then
  echo "Instrumented tests reported an error, assertion failure, or runner abort."
  exit 1
fi

if ! grep -Eq '^INSTRUMENTATION_STATUS_CODE: 0$' "$LOG"; then
  echo "No successful per-test instrumentation result was reported."
  exit 1
fi

# Repeat the source-deletion cursor isolation case in a fresh instrumentation invocation.
# The preceding main run exposed one stale global cursor; a single green full-suite run is not
# enough to distinguish a deterministic fix from a timing-sensitive deletion race.
for attempt in 1 2 3; do
  repeat_log="$ROOT/.delete-cursor-isolation-$attempt.log"
  echo "===== delete cursor isolation repeat $attempt/3 =====" | tee -a "$LOG"
  set +e
  timeout 180s adb -s "$SERIAL" shell am instrument -w -r \
    -e class 'com.localqbank.library.QBankDeletionIsolationTest#deleteClearsOnlyDeletedSourcesGlobalResumeAndSolvedCursors' \
    "$runner" > "$repeat_log" 2>&1
  repeat_rc=$?
  set -e
  cat "$repeat_log" | tee -a "$LOG"
  if [[ "$repeat_rc" -ne 0 ]] || grep -Eq '^INSTRUMENTATION_FAILED:|^INSTRUMENTATION_ABORTED:|^INSTRUMENTATION_STATUS_CODE: -1$|^INSTRUMENTATION_STATUS_CODE: -2
    echo "Delete cursor isolation repeat $attempt failed (rc=$repeat_rc)." | tee -a "$LOG"
    exit 1
  fi
  grep -q '^INSTRUMENTATION_STATUS_CODE: 0
    echo "Delete cursor isolation repeat $attempt produced no successful test result." | tee -a "$LOG"
    exit 1
  }
done

echo "Adaptive instrumentation suite PASS; deletion cursor isolation passed 3 additional isolated repetitions."
 "$repeat_log"; then
    echo "Delete cursor isolation repeat $attempt failed (rc=$repeat_rc)." | tee -a "$LOG"
    exit 1
  fi
  grep -q '^INSTRUMENTATION_STATUS_CODE: 0 "$repeat_log" || {
    echo "Delete cursor isolation repeat $attempt produced no successful test result." | tee -a "$LOG"
    exit 1
  }
done

echo "Adaptive instrumentation suite PASS; deletion cursor isolation passed 3 additional isolated repetitions."
 "$repeat_log" || {
    echo "Delete cursor isolation repeat $attempt produced no successful test result." | tee -a "$LOG"
    exit 1
  }
done

echo "Adaptive instrumentation suite PASS; deletion cursor isolation passed 3 additional isolated repetitions."
 "$repeat_log"; then
    echo "Delete cursor isolation repeat $attempt failed (rc=$repeat_rc)." | tee -a "$LOG"
    exit 1
  fi
  grep -q '^INSTRUMENTATION_STATUS_CODE: 0 "$repeat_log" || {
    echo "Delete cursor isolation repeat $attempt produced no successful test result." | tee -a "$LOG"
    exit 1
  }
done

echo "Adaptive instrumentation suite PASS; deletion cursor isolation passed 3 additional isolated repetitions."
