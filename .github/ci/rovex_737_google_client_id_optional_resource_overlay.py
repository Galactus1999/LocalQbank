#!/usr/bin/env python3
"""Remove compile-time dependency on the optional Google Services resource.

Pinned to the v8.3.735 archive. Google Services generates default_web_client_id
only when app/google-services.json is present; RovexOnline must still compile
in source-only/offline CI without that optional file.
"""
from pathlib import Path
import sys


def patch(project: Path) -> None:
    source = project / "app" / "src" / "main" / "java" / "com" / "localqbank" / "library" / "RovexOnline.kt"
    if not source.is_file():
        raise SystemExit(f"FATAL: expected RovexOnline source missing: {source}")

    text = source.read_text(encoding="utf-8")
    old = '.setServerClientId(activity.getString(R.string.default_web_client_id))'
    new = '.setServerClientId(resolveServerClientId(activity))'
    helper_anchor = '''    private suspend fun getCredential(
        manager: CredentialManager,
        activity: Activity,
        filterAuthorized: Boolean
    ) = manager.getCredential('''
    helper = '''    /**
     * Google Services creates this resource only when google-services.json is supplied.
     * Resolve it dynamically so optional Firebase configuration does not break compilation.
     */
    private fun resolveServerClientId(activity: Activity): String {
        val resourceId = activity.resources.getIdentifier(
            "default_web_client_id", "string", activity.packageName
        )
        check(resourceId != 0) {
            "Google sign-in is not configured: add the app's google-services.json with a Web OAuth client."
        }
        return activity.getString(resourceId).also { clientId ->
            check(clientId.isNotBlank()) { "Google sign-in Web OAuth client ID is empty." }
        }
    }

'''
    if old in text:
        if text.count(old) != 1:
            raise SystemExit(f"FATAL: expected one generated-resource reference, found {text.count(old)}")
        if helper_anchor not in text:
            raise SystemExit("FATAL: getCredential insertion anchor missing; refusing fuzzy patch")
        if "private fun resolveServerClientId(" in text:
            raise SystemExit("FATAL: helper exists while old generated-resource reference remains")
        text = text.replace(old, new, 1).replace(helper_anchor, helper + helper_anchor, 1)
    elif new in text and "private fun resolveServerClientId(" in text:
        print("PASS: optional Google Services resource is dynamically resolved")
        return
    else:
        raise SystemExit("FATAL: expected v8.3.735 Google client-ID call not found")

    source.write_text(text, encoding="utf-8")
    updated = source.read_text(encoding="utf-8")
    if "R.string.default_web_client_id" in updated or updated.count(new) != 1:
        raise SystemExit("FATAL: Google client-ID compile-time reference remains")
    if updated.count("private fun resolveServerClientId(") != 1:
        raise SystemExit("FATAL: Google client-ID helper postcondition failed")
    print("PASS: RovexOnline no longer requires Google Services generated R symbol at compile time")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: rovex_737_google_client_id_optional_resource_overlay.py PROJECT_DIR")
    patch(Path(sys.argv[1]))
