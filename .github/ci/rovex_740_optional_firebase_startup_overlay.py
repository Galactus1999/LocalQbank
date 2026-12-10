#!/usr/bin/env python3
"""Make Firebase-backed optional services safe when source-only/offline builds omit Firebase config.

Pinned to the v8.3.735 source archive. The default Firebase app is the runtime
capability boundary: no auth listener, presence lifecycle observer, or study
event subscription is installed unless that app exists. This preserves normal
Firebase behavior in configured builds and keeps local study startup independent.
"""
from pathlib import Path
import sys

BASE = Path("app/src/main/java/com/localqbank/library")


def replace_once(source: str, old: str, new: str, label: str) -> str:
    count = source.count(old)
    if count == 0 and new in source:
        return source
    if count != 1:
        raise SystemExit(f"FATAL: {label}: expected exactly one anchor, found {count}")
    return source.replace(old, new, 1)


def patch_presence(project: Path) -> None:
    path = project / BASE / "RovexPresenceManager.kt"
    if not path.is_file():
        raise SystemExit(f"FATAL: missing presence manager: {path}")
    source = path.read_text(encoding="utf-8")
    if "import com.google.firebase.FirebaseApp" not in source:
        source = replace_once(
            source,
            "import com.google.firebase.auth.FirebaseAuth\n",
            "import com.google.firebase.FirebaseApp\nimport com.google.firebase.auth.FirebaseAuth\n",
            "presence FirebaseApp import",
        )
    old = """    fun install(context: Context) {
        if (!installed.compareAndSet(false, true)) return
        appContext = context.applicationContext
"""
    new = """    fun install(context: Context) {
        val app = context.applicationContext
        // Firebase is an optional cloud capability. In source-only/offline builds the
        // FirebaseInitProvider has no google-services configuration and no default app.
        // Do not register lifecycle/auth hooks or make local app startup depend on it.
        if (FirebaseApp.getApps(app).none { it.name == FirebaseApp.DEFAULT_APP_NAME }) {
            android.util.Log.i("RovexPresence", "Presence disabled: default Firebase app is not configured")
            return
        }
        if (!installed.compareAndSet(false, true)) return
        appContext = app
"""
    source = replace_once(source, old, new, "presence install Firebase capability guard")
    if "FirebaseApp.getApps(app).none { it.name == FirebaseApp.DEFAULT_APP_NAME }" not in source:
        raise SystemExit("FATAL: presence capability guard postcondition failed")
    path.write_text(source, encoding="utf-8")


def patch_sync(project: Path) -> None:
    path = project / BASE / "RovexOnline.kt"
    if not path.is_file():
        raise SystemExit(f"FATAL: missing online coordinator source: {path}")
    source = path.read_text(encoding="utf-8")
    if "import com.google.firebase.FirebaseApp" not in source:
        source = replace_once(
            source,
            "import com.google.firebase.auth.FirebaseAuth\n",
            "import com.google.firebase.FirebaseApp\nimport com.google.firebase.auth.FirebaseAuth\n",
            "online sync FirebaseApp import",
        )
    old = """    fun install(context: Context) {
        if (!installed.compareAndSet(false, true)) return
        StudyEventSpine.subscribe(listener)
    }
"""
    new = """    fun install(context: Context) {
        val app = context.applicationContext
        // Study-event cloud projection is optional; do not subscribe a listener that
        // would later call FirebaseAuth.getInstance() in an unconfigured process.
        if (FirebaseApp.getApps(app).none { it.name == FirebaseApp.DEFAULT_APP_NAME }) {
            android.util.Log.i("RovexOnlineSync", "Cloud study sync disabled: default Firebase app is not configured")
            return
        }
        if (!installed.compareAndSet(false, true)) return
        StudyEventSpine.subscribe(listener)
    }
"""
    source = replace_once(source, old, new, "online sync install Firebase capability guard")
    if "FirebaseApp.getApps(app).none { it.name == FirebaseApp.DEFAULT_APP_NAME }" not in source:
        raise SystemExit("FATAL: online sync capability guard postcondition failed")
    path.write_text(source, encoding="utf-8")


def patch(project: Path) -> None:
    patch_presence(project)
    patch_sync(project)
    print("PASS: optional Firebase presence and study-sync startup are gated by default-app availability")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: rovex_740_optional_firebase_startup_overlay.py PROJECT_DIR")
    patch(Path(sys.argv[1]))
