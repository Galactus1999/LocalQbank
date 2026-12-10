#!/usr/bin/env python3
"""Fail-closed validation for the Android Firebase client configuration."""
import json
import pathlib
import sys

def fail(message):
    raise SystemExit("FIREBASE_CONFIG_ERROR: " + message)

if len(sys.argv) != 3:
    fail("usage: validate_google_services.py GOOGLE_SERVICES_JSON EXPECTED_ANDROID_PACKAGE")

path = pathlib.Path(sys.argv[1])
expected_package = sys.argv[2]
try:
    data = json.loads(path.read_text(encoding="utf-8"))
except Exception as exc:
    fail(f"configuration is not valid JSON ({type(exc).__name__})")

project = data.get("project_info") or {}
if not project.get("project_id") or not project.get("project_number"):
    fail("project_info.project_id/project_number is missing")

matches = []
for client in data.get("client", []):
    info = client.get("client_info") or {}
    android = info.get("android_client_info") or {}
    if android.get("package_name") == expected_package:
        matches.append((client, info))

if len(matches) != 1:
    fail(f"expected exactly one Android client for {expected_package}; found {len(matches)}")

client, info = matches[0]
if not info.get("mobilesdk_app_id"):
    fail("matching Android client has no mobilesdk_app_id")
if not client.get("api_key") or not any(x.get("current_key") for x in client["api_key"]):
    fail("matching Android client has no API key")
oauth = client.get("oauth_client") or []
types = {entry.get("client_type") for entry in oauth}
if 1 not in types:
    fail("Android OAuth client (client_type=1) is missing")
android_entries = [entry for entry in oauth if entry.get("client_type") == 1]
if not any((entry.get("android_info") or {}).get("certificate_hash") for entry in android_entries):
    fail("Android OAuth client has no signing-certificate SHA-1 registration")
if 3 not in types:
    fail("Web OAuth client (client_type=3) is missing; Credential Manager needs the Web client ID")
web_ids = [entry.get("client_id", "") for entry in oauth if entry.get("client_type") == 3]
if not any(value.endswith(".apps.googleusercontent.com") for value in web_ids):
    fail("Web OAuth client ID is malformed")

print("FIREBASE_CONFIG_JSON=VALID")
print(f"FIREBASE_PROJECT_ID_PRESENT=true")
print(f"ANDROID_PACKAGE_MATCH={expected_package}")
print("ANDROID_OAUTH_CLIENT=PRESENT")
print("WEB_OAUTH_CLIENT=PRESENT")
