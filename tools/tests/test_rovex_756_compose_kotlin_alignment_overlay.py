#!/usr/bin/env python3
"""Regression tests for the AGP 9.1.1 / built-in Kotlin / Compose version contract."""
import importlib.util
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OVERLAY = ROOT / ".github/ci/rovex_756_compose_kotlin_alignment_overlay.py"
SPEC = importlib.util.spec_from_file_location("rovex_756", OVERLAY)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class ComposeKotlinAlignmentOverlayTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="rovex-756-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / "app").mkdir()
        (self.root / "build.gradle.kts").write_text(
            '''plugins {
    id("com.android.application") version "9.1.1" apply false
    id("org.jetbrains.kotlin.plugin.compose") version "2.4.10" apply false
}
''',
            encoding="utf-8",
        )
        (self.root / "app/build.gradle.kts").write_text(
            '''plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.plugin.compose")
}
android {
    buildFeatures { compose = true }
}
''',
            encoding="utf-8",
        )

    def test_aligns_compose_plugin_to_agp_builtin_kotlin(self):
        MODULE.patch(self.root)
        root = (self.root / "build.gradle.kts").read_text(encoding="utf-8")
        self.assertIn('id("com.android.application") version "9.1.1" apply false', root)
        self.assertIn('id("org.jetbrains.kotlin.plugin.compose") version "2.2.10" apply false', root)
        self.assertNotIn('id("org.jetbrains.kotlin.plugin.compose") version "2.4.10"', root)

    def test_is_idempotent(self):
        MODULE.patch(self.root)
        before = (self.root / "build.gradle.kts").read_bytes()
        MODULE.patch(self.root)
        self.assertEqual(before, (self.root / "build.gradle.kts").read_bytes())

    def test_rejects_unknown_agp_baseline(self):
        path = self.root / "build.gradle.kts"
        path.write_text(
            path.read_text(encoding="utf-8").replace('version "9.1.1"', 'version "9.2.0"'),
            encoding="utf-8",
        )
        with self.assertRaises(SystemExit):
            MODULE.patch(self.root)

    def test_rejects_unknown_compose_plugin_version(self):
        path = self.root / "build.gradle.kts"
        path.write_text(
            path.read_text(encoding="utf-8").replace('version "2.4.10"', 'version "2.3.10"'),
            encoding="utf-8",
        )
        with self.assertRaises(SystemExit):
            MODULE.patch(self.root)

    def test_requires_single_app_plugin_application(self):
        path = self.root / "app/build.gradle.kts"
        path.write_text(
            path.read_text(encoding="utf-8").replace(
                'id("org.jetbrains.kotlin.plugin.compose")',
                'id("org.jetbrains.kotlin.plugin.compose")\n    id("org.jetbrains.kotlin.plugin.compose")',
            ),
            encoding="utf-8",
        )
        with self.assertRaises(SystemExit):
            MODULE.patch(self.root)


if __name__ == "__main__":
    unittest.main(verbosity=2)
