#!/usr/bin/env python3
"""Regression tests for direct Compose implementation resolution and Kotlin 2.4 alignment."""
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
        (self.root / "settings.gradle.kts").write_text(
            "pluginManagement { repositories { google(); mavenCentral(); gradlePluginPortal() } }\n"
            "rootProject.name = \"Rovex\"\ninclude(\":app\")\n",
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

    def test_maps_plugin_id_to_published_implementation_module(self):
        MODULE.patch(self.root)
        root = (self.root / "build.gradle.kts").read_text(encoding="utf-8")
        settings = (self.root / "settings.gradle.kts").read_text(encoding="utf-8")
        self.assertIn('id("com.android.application") version "9.1.1" apply false', root)
        self.assertIn('id("org.jetbrains.kotlin.plugin.compose") version "2.4.10" apply false', root)
        self.assertNotIn('version "2.2.10"', root)
        self.assertIn('if (requested.id.id == "org.jetbrains.kotlin.plugin.compose")', settings)
        self.assertIn(
            'useModule("org.jetbrains.kotlin:compose-compiler-gradle-plugin:" + requested.version)',
            settings,
        )
        self.assertIn("mavenCentral()", settings)
        self.assertIn("gradlePluginPortal()", settings)

    def test_is_idempotent(self):
        MODULE.patch(self.root)
        before = (self.root / "settings.gradle.kts").read_bytes()
        MODULE.patch(self.root)
        self.assertEqual(before, (self.root / "settings.gradle.kts").read_bytes())

    def test_rejects_unknown_agp_baseline(self):
        path = self.root / "build.gradle.kts"
        path.write_text(
            path.read_text(encoding="utf-8").replace('version "9.1.1"', 'version "9.2.0"'),
            encoding="utf-8",
        )
        with self.assertRaises(SystemExit):
            MODULE.patch(self.root)

    def test_rejects_wrong_compose_version(self):
        path = self.root / "build.gradle.kts"
        path.write_text(
            path.read_text(encoding="utf-8").replace('version "2.4.10"', 'version "2.2.10"'),
            encoding="utf-8",
        )
        with self.assertRaises(SystemExit):
            MODULE.patch(self.root)

    def test_rejects_unknown_settings_baseline(self):
        path = self.root / "settings.gradle.kts"
        path.write_text(
            path.read_text(encoding="utf-8").replace("mavenCentral()", "mavenLocal()"),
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
