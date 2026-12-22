# Rovex — LocalQBank

**An offline-first Android study platform for medical question banks, exam preparation, flashcards, and local AI-assisted learning.**

Rovex is the Android application developed in this repository. LocalQBank is the project/repository name used for its question-bank library and development pipeline. The project is designed around locally stored study material and a shared question-bank data model, with optional online services and optional on-device model runtimes.

> **Development status:** Active development. Features, model backends, and release readiness vary by source archive and device. A successful CI build is not proof that every optional AI backend has been validated on physical hardware.

## What the app is for

Rovex brings imported question banks and revision material into one Android study environment. Its main goals are to let a learner keep their own study sources organised, practise questions, review flashcards, track learning activity, and retrieve relevant material without making a cloud AI service the source of truth.

### Main capabilities

- **Question-bank library:** Import and organise supported HTML-based QBank packages, browse tests and questions, search imported material, and work through questions in the app.
- **Question practice:** Use the existing quiz flow for question navigation, answer selection, review, bookmarks, and study progress. Imported question content remains the source of truth; catalogue metadata does not fabricate questions.
- **Flashcards:** Review flashcards, including supported Anki package (APKG) imports, with local review and scheduling data.
- **Exam-aware navigation:** Separate study contexts are provided for **NEET-PG, INI-CET, NEET-SS, and INI-SS**. Their catalogues organise navigation over imported content; they do not imply that a matching question is present in a user's library.
- **Clinical knowledge discovery:** Browse the medical taxonomy through subject/topic and alternate clinical routes. These routes resolve back to the same canonical concepts and existing QBank indexes rather than creating a second question store.
- **Ben study assistant:** A local-first assistant/retrieval architecture intended to use the learner's imported QBank material and study context. Deterministic local retrieval and fallback remain important when an optional model backend is unavailable.
- **Themes and adaptive UI:** Material-based visual styling, dynamic theme support, and Pixel-oriented visual treatments are part of the Android UI work.
- **Optional online capabilities:** Firebase/Google Sign-In configuration is supplied at build time when those capabilities are required. The core project is designed to keep local study data and local study workflows distinct from optional online services.

Some AI/model features are experimental or device-dependent. In particular, successful compilation, emulator startup, or an IPC test alone does not establish that a large on-device model can load and generate reliably on a physical device.

## Data and architecture principles

The project follows a few important boundaries:

1. **One authoritative QBank data model.** Imported tests, questions, options, attempts, bookmarks, and progress belong to the existing QBank persistence layer. Exam catalogues and clinical routes are navigation/discovery projections, not parallel question databases.
2. **Safe import lifecycle.** Import work is expected to stage and validate content before committing it and making it visible in the catalogue. A failed or empty import must not silently replace valid existing study data.
3. **Local-first study.** Local databases and imported files are central to ordinary study workflows. Optional Firebase features are separate capabilities and require configuration.
4. **Single ownership of core services.** Existing managers, repositories, import coordination, database providers, and inference clients remain the owners of their respective responsibilities. New UI or AI features should integrate through those contracts rather than introduce competing owners.
5. **Graceful AI fallback.** Model inference is optional, resource-governed, and must not block foreground study. Retrieved QBank evidence and deterministic fallback should remain distinguishable from model-generated text.

These are architectural contracts and design goals; consult the current source and tests before assuming that every roadmap item is fully implemented.

## Repository layout

The repository is currently organised as a source-bundle and CI-orchestration repository rather than a conventional Android project with a complete Gradle project at its root.

| Path | Purpose |
|---|---|
| `.github/workflows/` | GitHub Actions workflows for Android CI, verification, Firebase checks, and workflow linting. |
| `.github/ci/` | Source discovery, build helpers, version-specific source overlays, instrumentation scripts, and CI support. |
| `Rovex_v*_Source.zip` | Versioned Android source archives and historical handoff snapshots. |
| `app/src/main/assets/` | Repository-side exam distribution/catalogue data used by the CI integration. |
| `app/src/test/` | Repository-side JVM regression tests copied into the generated Android project where configured. |
| `app/src/androidTest/` | Repository-side Android instrumentation tests copied into the generated project where configured. |
| `tools/` | Static audits, source checks, overlay regression tests, and maintenance utilities. |
| `docs/` | Architecture notes, exam-catalogue scope, CI configuration, and engineering guidance. |
| `build.gradle.kts` | Root plugin version declarations used by repository tooling; this is not by itself a complete app project. |

The full Android Gradle project is contained in the selected source archive. The adaptive build workflow extracts that archive, locates its Gradle settings and Android module, applies the relevant version-specific overlays, and builds the resulting project. The exact source archive and overlay sequence are defined by `.github/ci/adaptive-discover.sh`; that script is the authority when the repository changes.

**Important:** Do not run `./gradlew` from the repository root. The root checkout does not contain the complete Gradle wrapper/project. Use the Adaptive Android workflow for the supported reproducible build path.

## Build and CI

### Automatic checks

The **Rovex Adaptive Android CI** workflow runs for pushes to `main` and pull requests. The build pipeline broadly performs the following work:

1. Checks out the repository and configures Java and the Android SDK.
2. Selects a source archive (or uses an explicitly supplied `source_file`), extracts it, and discovers the Android Gradle project.
3. Applies the archive-specific source overlays and associated source-contract/regression checks.
4. Discovers the available Gradle tasks from the extracted project.
5. Runs the discovered JVM unit-test task, builds the debug target, and builds the Android-test target when available.
6. Runs instrumentation on an Android emulator when an Android-test APK is produced.
7. Builds the release target, validates/signs the APK when the required signing capability is configured, and performs a release emulator smoke test.
8. Checks the required Zstandard JNI native library, packages the APK and transformed source archive, and generates SHA-256 checksums.

The **Phase 0 Verification Gate** is a separate static/source-contract gate. It checks source and regression-test contracts; it does not replace JVM tests, instrumentation, a successful Android build, or physical-device validation.

### Run a build manually

1. Open the repository's **Actions** tab.
2. Select **Rovex Adaptive Android CI**.
3. Choose **Run workflow**.
4. Leave `source_file` blank to use automatic source discovery, or enter a repository-relative path to a specific source ZIP.
5. Choose `strict` according to the capabilities being validated, then run the workflow.

For repeatable diagnosis, specify the exact source archive rather than relying on automatic discovery. Automatic discovery examines ZIPs for their embedded Android `versionCode`; versioned overlays may then be applied to the selected archive. An overlay phase number is not the Android app version.

### Build artifacts

A successful Adaptive Android CI run publishes the `adaptive-android-output` artifact containing:

- `adaptive-release.apk` — the built release APK;
- `adaptive-source.zip` — the extracted and transformed Android source project;
- `adaptive-artifacts.sha256` — SHA-256 checksums for the release APK and source archive.

The workflow also uploads diagnostic reports and a source-candidate artifact for troubleshooting and verification. Artifact availability and retention are governed by the workflow configuration; these artifacts are not the same as a published GitHub Release.

### Release signing

For an update-safe Rovex release, configure the persistent signing key and independently verified certificate fingerprint as GitHub Actions secrets/variables:

- `ROVEX_SIGNING_KEYSTORE_BASE64` (or the legacy `ROVEX_SIGNING_KEYSTORE_B64`);
- `ROVEX_SIGNING_STORE_PASSWORD`;
- `ROVEX_SIGNING_KEY_ALIAS`;
- `ROVEX_SIGNING_KEY_PASSWORD`;
- `ROVEX_SIGNING_CERT_SHA256` (or the repository variable of the same name).

The workflow checks the resulting certificate fingerprint. A temporary CI-only signing key may be used for smoke testing, but it is **not** an acceptable production/update signing identity and must not be treated as a releasable APK.

### Firebase / Google Sign-In

Firebase configuration is intentionally not committed to the repository. When Google Sign-In/Firebase capabilities are required, configure `ROVEX_GOOGLE_SERVICES_JSON_BASE64` with the Base64-encoded Firebase Android `google-services.json` for application ID `com.localqbank.library`.

Follow [Google Sign-In CI setup](docs/GOOGLE_SIGN_IN_CI_SETUP.md) for Firebase Console, OAuth client, certificate fingerprint, and secret configuration. A valid JSON file alone does not prove that sign-in works on a real device.

## Development and verification guidance

- Read [the Rovex architecture audit](docs/ROVEX_ARCHITECTURE_AUDIT_2026-12-11.md) before changing core ownership or source-build structure.
- Read [the security, stability, and product roadmap](docs/ROVEX_SECURITY_STABILITY_PRODUCT_ROADMAP_2026-10-18.md) for non-negotiable data-integrity and verification requirements.
- Read [clinical knowledge discovery](docs/CLINICAL_KNOWLEDGE_DISCOVERY.md) before changing taxonomy identities, clinical routes, or concept retrieval.
- Read [exam distribution documentation](docs/NEET_PG_NEET_SS_QBANK_DISTRIBUTION.md) before changing NEET-PG, INI-CET, NEET-SS, or INI-SS catalogue data.
- Use the regression tests under `tools/tests/` and the CI overlays as executable contracts. Do not weaken a failing assertion merely to obtain a green build; identify whether the implementation or the test's source contract is wrong.
- Report verification precisely: static review, static audit, JVM tests, instrumentation, build, CI, and physical-device validation are different evidence levels.
- Do not claim model inference, NPU/Qualcomm acceleration, signing continuity, performance improvements, or device stability without the corresponding test or device evidence.

### Current source-bundle model

The default branch stores a versioned Android source archive and a sequence of source transformations that are applied during CI. This makes the generated project reproducible through the workflow, but it also means that the checked-in source archive alone may not represent the final code compiled by CI. When changing the application:

1. Identify the exact source archive selected by the workflow.
2. Inspect the existing overlay chain and its order.
3. Make transformations version-specific, fail closed when source anchors are missing, and test that repeated application is idempotent.
4. Validate both the build tree and packaged source candidate.
5. Verify the complete workflow on the exact commit before calling the change build-ready.

Longer term, consolidating the validated generated project into one canonical Android source tree would simplify local development and reduce overlay-order coupling.

## Documentation

- [Clinical knowledge discovery architecture](docs/CLINICAL_KNOWLEDGE_DISCOVERY.md)
- [NEET-PG / INI-CET / NEET-SS / INI-SS QBank distribution](docs/NEET_PG_NEET_SS_QBANK_DISTRIBUTION.md)
- [Rovex architecture audit](docs/ROVEX_ARCHITECTURE_AUDIT_2026-12-11.md)
- [Security, stability, and product roadmap](docs/ROVEX_SECURITY_STABILITY_PRODUCT_ROADMAP_2026-10-18.md)
- [Google Sign-In CI setup](docs/GOOGLE_SIGN_IN_CI_SETUP.md)

## Compatibility and identity

- **Android application ID:** `com.localqbank.library`
- **Primary implementation language:** Kotlin
- **Build system:** Gradle (wrapper included in the selected Android source archive)
- **Android build environment in CI:** Java 17 and Android SDK components configured by the workflow
- **Data store:** Local SQLite-backed application databases, with the QBank database as the authoritative imported-question store

Exact `compileSdk`, `targetSdk`, `minSdk`, dependency versions, version name, and version code are defined by the selected source archive and should be read from that archive rather than inferred from the repository root.

## License and content

No `LICENSE` file is currently present at the repository root. Do not assume that the source code, bundled assets, or historical source archives are available for unrestricted reuse. A license should be added by the project owner before redistribution or third-party contributions are accepted under an open-source license.

Rovex is a study and exam-preparation tool. Its generated explanations and retrieval features are not a substitute for authoritative medical references, clinical supervision, or professional clinical judgement.