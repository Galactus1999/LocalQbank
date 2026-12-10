#!/usr/bin/env python3
"""Disable optional Firebase cloud listeners when no default Firebase app exists.

Pinned to the v8.3.735 source archive. Offline/source-only builds must retain
local QBank startup when google-services.json is absent. This gates only the
cloud presence and study-event subscriptions; it does not swallow failures
when Firebase is configured.
"""
from pathlib import Path
import sys

PRESENCE = Path("app/src/main/java/com/localqbank/library/RovexPresenceManager.kt")
ONLINE = Path("app/src/main/java/com/localqbank/library/RovexOnline.kt")


def patch_file(path: Path, old: str, new: str, import_anchor: str, label: str) -> None:
    if not path.is_file():
        raise SystemExit(f"FATAL: expected {label} source missing: {path}")
    text = path.read_text(encoding="utf-8")
    if new in text:
        if old in text:
            raise SystemExit(f"FATAL: {label}: guarded and unguarded forms both present")
        if "import com.google.firebase.FirebaseApp" not in text:
            raise SystemExit(f"FATAL: {label}: FirebaseApp import missing")
        print(f"PASS: {label} Firebase capability gate already present")
        return
    if text.count(old) != 1:
        raise SystemExit(f"FATAL: {label}: expected exactly one original install block, found {text.count(old)}")
    if "import com.google.firebase.FirebaseApp" in text:
        raise SystemExit(f"FATAL: {label}: import exists but guard is missing")
    if text.count(import_anchor) != 1:
        raise SystemExit(f"FATAL: {label}: package/import insertion anchor is ambiguous")
    text = text.replace(import_anchor, import_anchor + "\nimport com.google.firebase.FirebaseApp", 1)
    text = text.replace(old, new, 1)
    path.write_text(text, encoding="utf-8")
    updated = path.read_text(encoding="utf-8")
    if updated.count(new) != 1 or old in updated or updated.count("import com.google.firebase.FirebaseApp") != 1:
        raise SystemExit(f"FATAL: {label}: Firebase capability gate postcondition failed")
    print(f"PASS: {label} Firebase capability gate installed")


def patch(project: Path) -> None:
    presence_old = """    fun install(context: Context) {
        if (!installed.compareAndSet(false, true)) return
        appContext = context.applicationContext
        ProcessLifecycleOwner.get().lifecycle.addObserver(this)
        FirebaseAuth.getInstance().addAuthStateListener { auth ->"""
    presence_new = """    fun install(context: Context) {
        val app = context.applicationContext
        // Cloud presence is optional; local/offline startup must not require Firebase config.
        if (FirebaseApp.getApps(app).none { it.name == FirebaseApp.DEFAULT_APP_NAME }) {
            android.util.Log.i("RovexPresence", "Presence disabled: default Firebase app is not configured")
            return
        }
        if (!installed.compareAndSet(false, true)) return
        appContext = app
        ProcessLifecycleOwner.get().lifecycle.addObserver(this)
        FirebaseAuth.getInstance().addAuthStateListener { auth ->"""
    online_old = """    fun install(context: Context) {
        if (!installed.compareAndSet(false, true)) return
        StudyEventSpine.subscribe(listener)
    }"""
    online_new = """    fun install(context: Context) {
        val app = context.applicationContext
        // Do not register a listener that would later access Firebase in an offline process.
        if (FirebaseApp.getApps(app).none { it.name == FirebaseApp.DEFAULT_APP_NAME }) {
            android.util.Log.i("RovexOnlineSync", "Cloud study sync disabled: default Firebase app is not configured")
            return
        }
        if (!installed.compareAndSet(false, true)) return
        StudyEventSpine.subscribe(listener)
    }"""
    patch_file(project / PRESENCE, presence_old, presence_new,
               "import com.google.firebase.auth.FirebaseAuth", "RovexPresenceManager")
    patch_file(project / ONLINE, online_old, online_new,
               "import com.google.firebase.auth.FirebaseAuth", "RovexOnlineSyncCoordinator")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: rovex_740_optional_firebase_startup_overlay.py PROJECT_DIR")
    patch(Path(sys.argv[1]))
