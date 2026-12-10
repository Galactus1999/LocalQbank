# Google Sign-In CI configuration

The app intentionally keeps Firebase configuration out of source control. The adaptive Android
workflow must receive the Firebase-generated Android client configuration at build time or the
resulting APK will have neither the default Firebase app nor Google's generated
`default_web_client_id` resource. In that state, Google sign-in cannot work; a green offline build
does not validate sign-in.

## Configure the repository secret

1. In Firebase Console, open project `rovex-81c4e` and add/register Android app
   `com.localqbank.library`.
2. Download its Firebase-generated `google-services.json`. It must contain both an Android OAuth
   client (client_type 1) and a Web OAuth client (client_type 3).
3. Enable **Google** under Firebase Authentication → Sign-in method.
4. Register the SHA-1 fingerprint of the certificate used to sign the installed APK in the same
   Firebase Android app. For CI release APKs, this is the persistent Rovex signing certificate;
   also register the Android Studio debug certificate if locally debug-signed APKs are used.
5. In GitHub repository Settings → Secrets and variables → Actions, create the repository secret
   `ROVEX_GOOGLE_SERVICES_JSON_BASE64`. Its value is the base64 encoding of the complete JSON file,
   with no added quotes. For example, on macOS/Linux:
   `base64 < app/google-services.json | tr -d '\\n'`
6. Run the Adaptive Android workflow with **strict** enabled. Strict mode fails before Gradle if
   the secret is missing or if the JSON is malformed, for the wrong package, or missing either
   OAuth client.

The workflow writes the JSON only into its ephemeral checkout before Gradle configuration. It is
not committed to Git. The generated APK receives the normal Google Services resources and Firebase
initialization provider. The JSON is Firebase client configuration, not a service-account key;
never put a service-account private key in this secret.

## What this validation does not prove

A structurally valid JSON file cannot prove that Google is enabled in Firebase Authentication,
that the signing SHA-1 is registered in the Firebase Console, that the OAuth consent configuration
is active, or that a real device can complete sign-in. Those require Firebase Console checks and
an actual signed-APK device test. A Google API error 10 / DEVELOPER_ERROR commonly points to an
Android package/certificate OAuth registration mismatch; preserve the full exception cause and
Logcat status code when diagnosing a device failure.
