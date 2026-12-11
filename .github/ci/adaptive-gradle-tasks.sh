#!/usr/bin/env bash
set -euo pipefail
PROJECT="$ADAPTIVE_PROJECT"
MODULE="$ADAPTIVE_MODULE_PATH"
cd "$PROJECT"
chmod +x gradlew
TASKS="$RUNNER_TEMP/adaptive-gradle-tasks.txt"

echo "[adaptive] Gradle task discovery starting"
echo "[adaptive] Project: $PROJECT"
echo "[adaptive] Module path: $MODULE"
echo "[adaptive] Java runtime:"
java -version
echo "[adaptive] Gradle wrapper properties:"
if [[ -f gradle/wrapper/gradle-wrapper.properties ]]; then
  sed -E 's#(https?://)[^/]+#\1<distribution-host>#' gradle/wrapper/gradle-wrapper.properties
else
  echo "[adaptive] Missing gradle/wrapper/gradle-wrapper.properties"
fi

# Keep the complete output as an artifact/debug file, but stream it to the
# Actions log. The previous redirection hid wrapper download, checksum,
# daemon, settings/plugin and configuration failures, leaving only exit 1.
set +e
./gradlew tasks --all --no-daemon --console=plain 2>&1 | tee "$TASKS"
gradle_status=\${PIPESTATUS[0]}
set -e

# A published Kotlin Compose plugin marker can be temporarily unavailable from
# the remote plugin repositories. Retry this exact resolution failure once,
# forcing Gradle to refresh dependency metadata; all other failures stay fail-fast.
if [[ "$gradle_status" -ne 0 ]] && \
   grep -Fq "Plugin [id: 'org.jetbrains.kotlin.plugin.compose'" "$TASKS" && \
   grep -Fq "was not found in any of the following sources:" "$TASKS"; then
  echo "::warning::Kotlin Compose plugin marker resolution failed; retrying once with refreshed dependency metadata."
  retry_delay="\${ADAPTIVE_GRADLE_RETRY_DELAY_SECONDS:-10}"
  [[ "$retry_delay" =~ ^[0-9]+$ ]] || retry_delay=10
  sleep "$retry_delay"
  set +e
  ./gradlew tasks --all --no-daemon --console=plain --refresh-dependencies --stacktrace --info 2>&1 | tee -a "$TASKS"
  gradle_status=\${PIPESTATUS[0]}
  set -e
  if [[ "$gradle_status" -eq 0 ]]; then
    echo "[adaptive] Gradle task discovery recovered after one dependency-metadata refresh retry"
  fi
fi

if [[ "$gradle_status" -ne 0 ]]; then
  echo "::error::Gradle task discovery failed with exit code $gradle_status"
  echo "[adaptive] Captured Gradle output ($TASKS):"
  cat "$TASKS"
  exit "$gradle_status"
fi

probe() {
  ./gradlew "$1" --dry-run --no-daemon --console=plain >/dev/null 2>&1
}

UNIT_TASK=""
for t in "$MODULE:testDebugUnitTest" "$MODULE:testReleaseUnitTest" "$MODULE:test"; do
  if probe "$t"; then UNIT_TASK="$t"; break; fi
done

DEBUG_TASK=""
for t in "$MODULE:assembleDebug" "$MODULE:assemble"; do
  if probe "$t"; then DEBUG_TASK="$t"; break; fi
done

ANDROID_TEST_TASK=""
for t in "$MODULE:assembleDebugAndroidTest" "$MODULE:assembleAndroidTest"; do
  if probe "$t"; then ANDROID_TEST_TASK="$t"; break; fi
done

RELEASE_TASK=""
for t in "$MODULE:assembleRelease" "$MODULE:assemble"; do
  if probe "$t"; then RELEASE_TASK="$t"; break; fi
done

[[ -n "$DEBUG_TASK" ]] || { echo "No usable Android assemble task discovered."; exit 1; }
[[ -n "$RELEASE_TASK" ]] || { echo "No usable release/assemble task discovered."; exit 1; }

has_android_test=false
if [[ -n "$ANDROID_TEST_TASK" ]]; then
  has_android_test=true
fi
{
  printf 'ADAPTIVE_UNIT_TASK=%s\n' "$UNIT_TASK"
  printf 'ADAPTIVE_DEBUG_TASK=%s\n' "$DEBUG_TASK"
  printf 'ADAPTIVE_ANDROID_TEST_TASK=%s\n' "$ANDROID_TEST_TASK"
  printf 'ADAPTIVE_RELEASE_TASK=%s\n' "$RELEASE_TASK"
  printf 'ADAPTIVE_HAS_ANDROID_TEST=%s\n' "$has_android_test"
} >> "$GITHUB_ENV"
{
  printf 'unit_task=%s\n' "$UNIT_TASK"
  printf 'debug_task=%s\n' "$DEBUG_TASK"
  printf 'android_test_task=%s\n' "$ANDROID_TEST_TASK"
  printf 'release_task=%s\n' "$RELEASE_TASK"
  printf 'has_android_test=%s\n' "$has_android_test"
} >> "$GITHUB_OUTPUT"

echo "Adaptive Gradle task selection:"
echo "  unit: $UNIT_TASK"
echo "  debug: $DEBUG_TASK"
echo "  androidTest: $ANDROID_TEST_TASK"
echo "  release: $RELEASE_TASK"
