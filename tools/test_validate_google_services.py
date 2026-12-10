#!/usr/bin/env python3
"""Regression tests for the fail-closed Google Services JSON validator."""
import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

VALID = {
    "project_info": {"project_number": "123456789", "project_id": "rovex-81c4e"},
    "client": [{
        "client_info": {
            "mobilesdk_app_id": "1:123456789:android:fixture",
            "android_client_info": {"package_name": "com.localqbank.library"},
        },
        "api_key": [{"current_key": "fixture-only-not-a-real-key"}],
        "oauth_client": [
            {
                "client_id": "android-fixture.apps.googleusercontent.com",
                "client_type": 1,
                "android_info": {
                    "package_name": "com.localqbank.library",
                    "certificate_hash": "00112233445566778899AABBCCDDEEFF00112233",
                },
            },
            {"client_id": "web-fixture.apps.googleusercontent.com", "client_type": 3},
        ],
    }],
}

class GoogleServicesValidatorTest(unittest.TestCase):
    def run_validator(self, data):
        with tempfile.TemporaryDirectory() as directory:
            path = pathlib.Path(directory) / "google-services.json"
            path.write_text(json.dumps(data), encoding="utf-8")
            return subprocess.run(
                [sys.executable, "tools/validate_google_services.py", str(path), "com.localqbank.library"],
                text=True, capture_output=True, check=False,
            )

    def test_accepts_matching_android_and_web_oauth_clients(self):
        result = self.run_validator(VALID)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("WEB_OAUTH_CLIENT=PRESENT", result.stdout)

    def test_rejects_wrong_android_package(self):
        data = json.loads(json.dumps(VALID))
        data["client"][0]["client_info"]["android_client_info"]["package_name"] = "com.example.wrong"
        result = self.run_validator(data)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("expected exactly one Android client", result.stderr)

    def test_rejects_missing_web_oauth_client(self):
        data = json.loads(json.dumps(VALID))
        data["client"][0]["oauth_client"] = [data["client"][0]["oauth_client"][0]]
        result = self.run_validator(data)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Web OAuth client", result.stderr)

    def test_rejects_android_oauth_without_certificate_hash(self):
        data = json.loads(json.dumps(VALID))
        data["client"][0]["oauth_client"][0]["android_info"].pop("certificate_hash")
        result = self.run_validator(data)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("signing-certificate SHA-1", result.stderr)

if __name__ == "__main__":
    unittest.main(verbosity=2)
