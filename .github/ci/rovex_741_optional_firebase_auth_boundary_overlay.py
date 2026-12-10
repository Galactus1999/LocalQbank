#!/usr/bin/env python3
"""Route v8.3.735 cloud auth lookups through an optional Firebase capability boundary.

The absence of google-services.json means Rovex Online is unavailable; it must
not prevent local Home, QBank, or other app screens from rendering.
"""
from pathlib import Path
import sys

BASE = Path("app/src/main/java/com/localqbank/library")


def once(s, old, new, label):
    n = s.count(old)
    if n == 0 and new in s:
        return s
    if n != 1:
        raise SystemExit(f"FATAL: {label}: expected exactly one anchor, found {n}")
    return s.replace(old, new, 1)


def patch(project):
    p = project / BASE / "RovexOnline.kt"
    s = p.read_text(encoding="utf-8")
    s = once(s, """object RovexOnlineAuth {
    private val auth: FirebaseAuth get() = FirebaseAuth.getInstance()

    fun currentUser(): FirebaseUser? = auth.currentUser
""", """object RovexOnlineAuth {
    /** Null when the optional default Firebase app is not configured. */
    fun firebaseAppOrNull(context: Context): FirebaseApp? =
        FirebaseApp.getApps(context.applicationContext).firstOrNull { it.name == FirebaseApp.DEFAULT_APP_NAME }

    /** Used only by explicit cloud operations, never by local startup/rendering. */
    fun requireFirebaseApp(context: Context): FirebaseApp = firebaseAppOrNull(context)
        ?: throw IllegalStateException("Rovex Online is not configured: default Firebase app is unavailable.")

    private fun authOrNull(context: Context): FirebaseAuth? =
        firebaseAppOrNull(context)?.let { FirebaseAuth.getInstance(it) }

    fun currentUser(context: Context): FirebaseUser? = authOrNull(context)?.currentUser
""", "RovexOnlineAuth boundary")

    auth_guard = """        val configuredAuth = authOrNull(activity)
            ?: throw IllegalStateException("Rovex Online is not configured. Add Firebase configuration before signing in.")
"""
    manager_anchor = "        val manager = CredentialManager.create(activity)\n"
    if auth_guard in s:
        if s.count(auth_guard) != 1:
            raise SystemExit("FATAL: duplicate configured-auth guard in sign-in path")
        if s.count(manager_anchor) != 1:
            raise SystemExit("FATAL: configured-auth guard exists but CredentialManager anchor is not unique")
    else:
        s = once(s, manager_anchor, auth_guard + manager_anchor, "sign-in Firebase capability guard")

    s = s.replace("Tasks.await(auth.signInWithCredential(firebaseCredential), 30, TimeUnit.SECONDS).user",
                  "Tasks.await(configuredAuth.signInWithCredential(firebaseCredential), 30, TimeUnit.SECONDS).user", 1)
    s = once(s, """    suspend fun signOut(activity: Activity) {
        auth.signOut()
""", """    suspend fun signOut(activity: Activity) {
        authOrNull(activity)?.signOut()
""", "optional sign-out")
    s = once(s, "private val db get() = FirebaseFirestore.getInstance()",
             "private val db get() = FirebaseFirestore.getInstance(RovexOnlineAuth.requireFirebaseApp(app))", "repository Firestore binding")
    s = once(s, "private val auth get() = FirebaseAuth.getInstance()",
             "private val auth get() = FirebaseAuth.getInstance(RovexOnlineAuth.requireFirebaseApp(app))", "repository Auth binding")
    s = s.replace("FirebaseAuth.getInstance().currentUser == null", "RovexOnlineAuth.currentUser(app) == null")
    s = s.replace("""            val user = FirebaseAuth.getInstance().currentUser
            if (user != null) {""", """            val user = RovexOnlineAuth.currentUser(RovexApplicationContextHolder.context)
            if (user != null) {""", 1)
    s = s.replace("""            val user = FirebaseAuth.getInstance().currentUser
                ?: return@withContext androidx.work.ListenableWorker.Result.success()""", """            val user = RovexOnlineAuth.currentUser(applicationContext)
                ?: return@withContext androidx.work.ListenableWorker.Result.success()""", 1)
    s = s.replace("""        val user = FirebaseAuth.getInstance().currentUser ?: return@withContext androidx.work.ListenableWorker.Result.success()""",
                  """        val user = RovexOnlineAuth.currentUser(applicationContext) ?: return@withContext androidx.work.ListenableWorker.Result.success()""", 1)
    if "FirebaseAuth.getInstance()" in s.replace("would later call FirebaseAuth.getInstance() in an unconfigured process.", ""):
        raise SystemExit("FATAL: no-argument FirebaseAuth.getInstance() remains in RovexOnline.kt")
    p.write_text(s, encoding="utf-8")

    p = project / BASE / "RovexHomeRevolution.kt"
    s = p.read_text(encoding="utf-8").replace("RovexOnlineAuth.currentUser()!=null", "RovexOnlineAuth.currentUser(a)!=null")
    if s.count("RovexOnlineAuth.currentUser(a)") != 2 or "RovexOnlineAuth.currentUser()!=null" in s:
        raise SystemExit("FATAL: Home optional-auth lookup postcondition failed")
    p.write_text(s, encoding="utf-8")

    p = project / BASE / "RovexOnlineActivity.kt"
    s = p.read_text(encoding="utf-8")
    s = once(s, "    private val auth get() = FirebaseAuth.getInstance()\n", "", "OnlineActivity direct auth property")
    s = s.replace("auth.currentUser", "RovexOnlineAuth.currentUser(this)")
    if "FirebaseAuth.getInstance()" in s or "auth.currentUser" in s:
        raise SystemExit("FATAL: OnlineActivity direct Firebase Auth lookup remains")
    p.write_text(s, encoding="utf-8")

    # Fail closed if a new unguarded access is introduced in the affected online boundary.
    for rel in ("RovexOnline.kt", "RovexOnlineActivity.kt", "RovexHomeRevolution.kt"):
        text = (project / BASE / rel).read_text(encoding="utf-8")
        if "RovexOnlineAuth.currentUser()" in text:
            raise SystemExit(f"FATAL: context-free currentUser() remains in {rel}")
    print("PASS: optional Firebase auth boundary covers Home, Online UI, repository, sign-in, and persisted workers")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: rovex_741_optional_firebase_auth_boundary_overlay.py PROJECT_DIR")
    patch(Path(sys.argv[1]))
