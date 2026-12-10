#!/usr/bin/env python3
"""Regression tests for the pinned v8.3.735 optional Firebase auth boundary."""
from __future__ import annotations
import importlib.util
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ARCHIVE = ROOT / "Rovex_v8.3.735_Material_You_Dynamic_Theme_Source.zip"
OVERLAY_PATH = ROOT / ".github/ci/rovex_741_optional_firebase_auth_boundary_overlay.py"
SPEC = importlib.util.spec_from_file_location("rovex_741_overlay", OVERLAY_PATH)
assert SPEC and SPEC.loader
OVERLAY = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(OVERLAY)
BASE = Path("app/src/main/java/com/localqbank/library")

class OptionalFirebaseAuthBoundaryTest(unittest.TestCase):
    def setUp(self):
        self.assertTrue(ARCHIVE.is_file(), f"Missing pinned source archive: {ARCHIVE}")
        self.temp = tempfile.TemporaryDirectory(prefix="rovex-741-test-")
        self.addCleanup(self.temp.cleanup)
        self.project = Path(self.temp.name) / "source"
        self.project.mkdir()
        with zipfile.ZipFile(ARCHIVE) as archive:
            archive.extractall(self.project)

    def test_exact_archive_routes_optional_auth_calls(self):
        OVERLAY.patch(self.project)
        online = (self.project / BASE / "RovexOnline.kt").read_text(encoding="utf-8")
        home = (self.project / BASE / "RovexHomeRevolution.kt").read_text(encoding="utf-8")
        activity = (self.project / BASE / "RovexOnlineActivity.kt").read_text(encoding="utf-8")
        self.assertIn("fun firebaseAppOrNull(context: Context): FirebaseApp?", online)
        self.assertIn("FirebaseApp.getApps(context.applicationContext)", online)
        self.assertIn("fun currentUser(context: Context): FirebaseUser? = authOrNull(context)?.currentUser", online)
        self.assertNotIn("FirebaseAuth.getInstance()", online)
        self.assertEqual(home.count("RovexOnlineAuth.currentUser(a)"), 2)
        self.assertNotIn("RovexOnlineAuth.currentUser()", home)
        self.assertNotIn("FirebaseAuth.getInstance()", activity)
        self.assertIn("RovexOnlineAuth.currentUser(this)", activity)

    def test_phase0_gate_reloads_online_after_auth_overlay(self):
        gate = (ROOT / "tools/rovex_phase0_gate.py").read_text(encoding="utf-8")
        overlay_call = gate.index("auth_result = subprocess.run")
        refreshed_read = gate.index('online = read_text(project / "app/src/main/java/com/localqbank/library/RovexOnline.kt")', overlay_call)
        validation = gate.index('if "fun currentUser(context: Context): FirebaseUser? = authOrNull(context)?.currentUser" not in online:', refreshed_read)
        self.assertLess(overlay_call, refreshed_read)
        self.assertLess(refreshed_read, validation)
        self.assertIn(r'FirebaseAuth\\.getInstance\\s*\\(\\s*\\)', gate)

    def test_overlay_is_idempotent(self):
        OVERLAY.patch(self.project)
        first = {name: (self.project / BASE / name).read_text(encoding="utf-8") for name in ("RovexOnline.kt", "RovexHomeRevolution.kt", "RovexOnlineActivity.kt")}
        OVERLAY.patch(self.project)
        second = {name: (self.project / BASE / name).read_text(encoding="utf-8") for name in first}
        self.assertEqual(first, second)

    def test_missing_contextual_home_anchor_fails_closed(self):
        path = self.project / BASE / "RovexHomeRevolution.kt"
        path.write_text(path.read_text(encoding="utf-8").replace("RovexOnlineAuth.currentUser()!=null", "unexpectedAuthCall"), encoding="utf-8")
        with self.assertRaises(SystemExit):
            OVERLAY.patch(self.project)

if __name__ == "__main__":
    unittest.main(verbosity=2)
