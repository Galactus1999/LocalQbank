#!/usr/bin/env python3
"""Regression tests for the v8.3.762 source-version contract repair."""
from pathlib import Path
import importlib.util
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
OVERLAY = ROOT / ".github/ci/rovex_762_source_contract_overlay.py"
SPEC = importlib.util.spec_from_file_location("rovex_762_source_contract_overlay", OVERLAY)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def make_project(root: Path, code: int = 2911, name: str = "8.3.761") -> None:
    gradle = root / "app/build.gradle.kts"
    gradle.parent.mkdir(parents=True, exist_ok=True)
    gradle.write_text(
        'android { defaultConfig { applicationId = "com.localqbank.library" '
        f'versionCode = {code}; versionName = "{name}" }} }}',
        encoding="utf-8",
    )
    for relative in MODULE.TEST_PATHS:
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            'assertTrue(gradle.contains("versionCode >= 842"))\n'
            'assertTrue(gradle.contains("versionName = \\"8.3.760\\""))\n',
            encoding="utf-8",
        )


class SourceVersionOverlayTest(unittest.TestCase):
    def test_updates_version_and_both_tests_idempotently(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            make_project(root)
            MODULE.patch(root)
            first = [(root / p).read_text(encoding="utf-8") for p in ("app/build.gradle.kts", *MODULE.TEST_PATHS)]
            MODULE.patch(root)
            second = [(root / p).read_text(encoding="utf-8") for p in ("app/build.gradle.kts", *MODULE.TEST_PATHS)]
            self.assertEqual(first, second)
            MODULE.validate(root)
            self.assertIn(f"versionCode = {MODULE.TARGET_CODE}", first[0])
            self.assertIn('versionName = "8.3.762"', first[0])

    def test_rejects_unrecognized_source_baseline(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            make_project(root, code=2910, name="8.3.760")
            with self.assertRaises(SystemExit):
                MODULE.patch(root)

    def test_rejects_stale_version_assertion_after_patch(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            make_project(root)
            MODULE.patch(root)
            test = root / MODULE.TEST_PATHS[0]
            test.write_text(test.read_text(encoding="utf-8").replace(MODULE.NEW_ASSERTION, MODULE.OLD_ASSERTION), encoding="utf-8")
            with self.assertRaises(SystemExit):
                MODULE.validate(root)


if __name__ == "__main__":
    unittest.main(verbosity=2)
