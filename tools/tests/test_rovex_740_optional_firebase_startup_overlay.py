#!/usr/bin/env python3
"""Regression tests for the pinned v8.3.735 optional Firebase startup overlay."""
from __future__ import annotations

import importlib.util
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ARCHIVE = ROOT / "Rovex_v8.3.735_Material_You_Dynamic_Theme_Source.zip"
OVERLAY_PATH = ROOT / ".github/ci/rovex_740_optional_firebase_startup_overlay.py"
SPEC = importlib.util.spec_from_file_location("rovex_740_overlay", OVERLAY_PATH)
assert SPEC and SPEC.loader
OVERLAY = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(OVERLAY)

PRESENCE = Path("app/src/main/java/com/localqbank/library/RovexPresenceManager.kt")
ONLINE = Path("app/src/main/java/com/localqbank/library/RovexOnline.kt")


class OptionalFirebaseStartupOverlayTest(unittest.TestCase):
    def setUp(self):
        self.assertTrue(ARCHIVE.is_file(), f"Missing pinned source archive: {ARCHIVE}")
        self.temp = tempfile.TemporaryDirectory(prefix="rovex-740-test-")
        self.addCleanup(self.temp.cleanup)
        self.project = Path(self.temp.name) / "source"
        self.project.mkdir()
        with zipfile.ZipFile(ARCHIVE) as archive:
            archive.extractall(self.project)

    def test_exact_archive_gets_both_capability_gates(self):
        OVERLAY.patch(self.project)
        presence = (self.project / PRESENCE).read_text(encoding="utf-8")
        online = (self.project / ONLINE).read_text(encoding="utf-8")
        self.assertIn("FirebaseApp.getApps(app)", presence)
        self.assertLess(presence.index("FirebaseApp.getApps(app)"),
                        presence.index("FirebaseAuth.getInstance().addAuthStateListener"))
        self.assertIn("FirebaseApp.getApps(app)", online)
        self.assertLess(online.index("FirebaseApp.getApps(app)"),
                        online.index("StudyEventSpine.subscribe(listener)"))
        self.assertEqual(presence.count("import com.google.firebase.FirebaseApp"), 1)
        self.assertEqual(online.count("import com.google.firebase.FirebaseApp"), 1)

    def test_overlay_is_idempotent(self):
        OVERLAY.patch(self.project)
        first_presence = (self.project / PRESENCE).read_text(encoding="utf-8")
        first_online = (self.project / ONLINE).read_text(encoding="utf-8")
        OVERLAY.patch(self.project)
        self.assertEqual(first_presence, (self.project / PRESENCE).read_text(encoding="utf-8"))
        self.assertEqual(first_online, (self.project / ONLINE).read_text(encoding="utf-8"))

    def test_missing_presence_anchor_fails_closed(self):
        path = self.project / PRESENCE
        path.write_text(path.read_text(encoding="utf-8").replace(
            "FirebaseAuth.getInstance().addAuthStateListener", "unexpectedAuthCall"
        ), encoding="utf-8")
        with self.assertRaises(SystemExit):
            OVERLAY.patch(self.project)

    def test_missing_sync_anchor_fails_closed(self):
        path = self.project / ONLINE
        path.write_text(path.read_text(encoding="utf-8").replace(
            "StudyEventSpine.subscribe(listener)", "unexpectedSubscription"
        ), encoding="utf-8")
        with self.assertRaises(SystemExit):
            OVERLAY.patch(self.project)


if __name__ == "__main__":
    unittest.main(verbosity=2)
