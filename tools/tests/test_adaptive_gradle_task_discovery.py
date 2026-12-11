#!/usr/bin/env python3
"""Behavioral tests for bounded Gradle plugin-marker resolution retry."""

import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / ".github/ci/adaptive-gradle-tasks.sh"

FAKE_GRADLE = r'''#!/usr/bin/env bash
set -euo pipefail
if [[ "${1:-}" == "tasks" ]]; then
  count=0
  if [[ -f "$FAKE_GRADLE_STATE" ]]; then count="$(cat "$FAKE_GRADLE_STATE")"; fi
  count=$((count + 1))
  printf '%s' "$count" > "$FAKE_GRADLE_STATE"
  case "$FAKE_GRADLE_MODE" in
    transient)
      if [[ "$count" -eq 1 ]]; then
        echo "Plugin [id: 'org.jetbrains.kotlin.plugin.compose', version: '2.4.10', apply: false] was not found in any of the following sources:"
        exit 1
      fi
      ;;
    persistent)
      echo "Plugin [id: 'org.jetbrains.kotlin.plugin.compose', version: '2.4.10', apply: false] was not found in any of the following sources:"
      exit 1
      ;;
    unrelated)
      echo "Build configuration failed for an unrelated reason"
      exit 1
      ;;
  esac
  echo "Tasks runnable from root project"
  exit 0
fi
case "${1:-}" in
  :app:testDebugUnitTest|:app:assembleDebug|:app:assembleDebugAndroidTest|:app:assembleRelease) exit 0 ;;
  *) exit 1 ;;
esac
'''


class AdaptiveGradleTaskDiscoveryTest(unittest.TestCase):
    def run_discovery(self, mode):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        project = root / "project"
        runner = root / "runner"
        project.mkdir()
        runner.mkdir()
        (project / "gradlew").write_text(FAKE_GRADLE, encoding="utf-8")
        (project / "gradlew").chmod(0o755)
        state = root / "gradle-call-count.txt"
        github_env = root / "github-env.txt"
        github_output = root / "github-output.txt"
        github_env.touch()
        github_output.touch()
        env = os.environ.copy()
        env.update({
            "ADAPTIVE_PROJECT": str(project),
            "ADAPTIVE_MODULE_PATH": ":app",
            "RUNNER_TEMP": str(runner),
            "GITHUB_ENV": str(github_env),
            "GITHUB_OUTPUT": str(github_output),
            "FAKE_GRADLE_STATE": str(state),
            "FAKE_GRADLE_MODE": mode,
            "ADAPTIVE_GRADLE_RETRY_DELAY_SECONDS": "0",
        })
        result = subprocess.run(
            ["bash", str(SCRIPT)],
            cwd=project,
            env=env,
            text=True,
            capture_output=True,
            timeout=30,
        )
        count = int(state.read_text(encoding="utf-8")) if state.exists() else 0
        return result, count, github_env.read_text(encoding="utf-8"), (runner / "adaptive-gradle-tasks.txt").read_text(encoding="utf-8")

    def test_published_plugin_marker_failure_retries_once_and_recovers(self):
        result, count, github_env, log = self.run_discovery("transient")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(count, 2, "the Gradle tasks listing should be attempted exactly twice")
        self.assertIn("retrying once with refreshed dependency metadata", result.stdout)
        self.assertIn("recovered after one dependency-metadata refresh retry", result.stdout)
        self.assertIn("ADAPTIVE_DEBUG_TASK=:app:assembleDebug", github_env)
        self.assertIn("ADAPTIVE_RELEASE_TASK=:app:assembleRelease", github_env)
        self.assertIn("was not found in any of the following sources:", log)

    def test_persistent_plugin_marker_failure_remains_fail_closed(self):
        result, count, _, log = self.run_discovery("persistent")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(count, 2)
        self.assertIn("Gradle task discovery failed", result.stdout)
        self.assertIn("was not found in any of the following sources:", log)

    def test_unrelated_gradle_configuration_failure_is_not_retried(self):
        result, count, _, log = self.run_discovery("unrelated")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(count, 1)
        self.assertNotIn("retrying once", result.stdout)
        self.assertIn("Build configuration failed for an unrelated reason", log)


if __name__ == "__main__":
    unittest.main(verbosity=2)
