# Rovex source architecture audit — 2026-12-11

Repository: \`Galactus1999/LocalQbank\`  
Audited source baseline: \`Rovex_v8.3.735_Material_You_Dynamic_Theme_Source.zip\` plus CI overlays through v8.3.741.  
Application ID: \`com.localqbank.library\`.

## Confirmed findings

### P1 — Global theme traversal overwrote screen-owned visual semantics

\`RovexThemeEngine\` ran from application-wide Activity lifecycle callbacks. Its previous traversal replaced text colours with one generic foreground and replaced any ViewGroup background whose resource ID looked like a card, panel, sheet, dialog, hero, navigation element, toolbar, or search field. It also replaced ImageView backgrounds, button backgrounds, EditText backgrounds and ProgressBar tints without first checking whether the screen had supplied an intentional semantic style.

This explains why success/error/accent colours and individually designed surfaces could become monochrome after the global pass. v8.3.742 changes the engine into a conservative fallback: explicit backgrounds remain authoritative; chromatic text remains intact; explicit progress tints remain intact; fallback styling is applied only when a background/tint is absent.

### P1 — Pixel accent palette mapped accent slots to neutral surfaces

In the Pixel palette, \`pastelAccentFill()\` mapped slot 1 to \`surfaceContainer\` and slot 3 to \`surfaceElevated\`. Both are intentionally neutral Material surface roles. The fallback tertiary colour was also slate-grey. Consequently, several components that requested four accent variants received only one or two genuinely chromatic fills.

v8.3.742 maps the four Pixel accent slots to primary, information, success and warning containers, with corresponding foreground roles. The secondary/pink helper now receives a restrained secondary-colour wash, and the fallback tertiary role is coral. Dynamic system palettes remain supported; the curated palette remains the fallback.

### P1 — Duplicate Activity theme traversal on initial entry

The application performed \`RovexAdaptiveUi.apply\` and \`RovexThemeEngine.apply\` in a posted \`onActivityCreated\` callback and again in \`onActivityResumed\`. The latter is the correct point for the final attached view tree. The duplicate creation pass added a second full hierarchy walk and could overwrite screen styling immediately before/after first presentation.

v8.3.742 removes the redundant posted traversal from \`onActivityCreated\`; the resumed lifecycle path remains and still refreshes wallpaper-derived palette resources.

## Structural hotspots measured in the pinned source archive

| Kotlin file | Approx. lines |
|---|---:|
| SettingsScreen.kt | 1,294 |
| BenInferenceProcessClient.kt | 1,076 |
| BenEmbeddingGemmaEngine.kt | 988 |
| QuizActivity.kt | 945 |
| BenInferenceProcessService.kt | 908 |
| RovexMarkdown.kt | 842 |
| HtmlImportActivity.kt | 811 |
| FlashcardActivity.kt | 752 |
| RovexHomeRevolution.kt | 716 |
| ApkgImporter.kt | 704 |
| BackupManager.kt | 680 |
| QBankDb.kt | 640 |

These are maintainability and change-coupling hotspots, not proof of runtime slowness. Do not split them by arbitrary line count. Extract cohesive responsibilities behind existing contracts, one feature boundary at a time, and retain the current authoritative owners (AppManagers, import coordinator, QBank database provider, Ben IPC service/client and inference runtime).

## Build-pipeline architecture risk

The checked-in Android source archive remains v8.3.735 while CI applies a long, version-pinned sequence of source-transform overlays through v8.3.741. The CI pipeline is currently reproducible because each overlay checks anchors and postconditions, but the effective application source is not represented by one canonical, directly editable source tree. This increases patch-order coupling and makes local reproduction harder. A future dedicated task should consolidate the validated overlay output into a canonical source archive, verify archive SHA and contents, and then retire superseded transforms only after exact-head CI and source/artifact equivalence checks.

## Next refactor order

1. Split SettingsScreen into screen sections and small controllers while keeping SettingsViewModel as state owner.
2. Extract BenInferenceProcessClient state machine, Binder lifecycle, request admission and cancellation protocol into separately tested collaborators; preserve exactly-once terminal semantics and service-generation fencing.
3. Split BenEmbeddingGemmaEngine model validation, tokenizer/contract validation, backend selection and inference execution behind existing manager ownership.
4. Continue QuizActivity extraction through QuizViewModel/repository and presentation controllers; no parallel database owner.
5. Split import parsing/validation/media extraction from orchestration; preserve stage → validate → commit → catalogue-visible invariants.
6. Add Macrobenchmark journeys for cold start, Home → QBank, question advance, search, flashcard review and theme switch. Optimize from FrameTimeline/JankStats evidence, not source-size guesses.

## Verification boundary

The current main CI run \`48778839830\` passed, including release APK build/signing and emulator smoke. That validates the pre-repair main commit only. The v8.3.742 changes require their own exact-head workflow, JVM/source contracts, instrumentation, release build, signing and emulator smoke before merge. Physical-device smoothness and frame-time improvements remain unverified until measured on-device.
