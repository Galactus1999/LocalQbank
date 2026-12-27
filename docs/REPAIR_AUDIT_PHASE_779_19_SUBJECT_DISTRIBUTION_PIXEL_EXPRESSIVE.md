# Phase 779 — 19-subject distribution and Pixel Expressive repair

## Root-cause finding

The 19-subject catalogue was present. The failure was in test-set assignment.

ExamQBankDistributionActivity.buildIndex() combined MedicalTaxonomyRepository.classify() with search(), which delegated to rankNodes(). The old ranker allowed a query token of four or more characters to match a longer token by prefix:

    it == token || (token.length >= 4 && it.startsWith(token))

This produces a reproducible false positive for “Medicine Test 1”:

1. Query tokens are “medicine” and “test”.
2. The Community Medicine / PSM node contains “medicine” in its subject.
3. Its Biostatistics subtopic contains “Statistical tests”; “test” prefix-matches “tests”.
4. The PSM node therefore gets full token coverage and becomes a candidate.
5. A General Medicine node has no unrelated “test” token, fails the old 80% coverage gate, and is omitted.
6. The test can be placed in PSM instead of General Medicine.

The new Python regression test replays the previous scoring rule against the actual taxonomy asset and asserts this exact failure. Phase 775 tested catalogue counts and TSV integrity but did not test title/alias collisions.

A second gap was that common Indian QBank labels (Surgery, OBG, OBGY, FMT, DVL, Paediatrics, Radiodiagnosis, Anaesthesia) were not consistently resolved to canonical subject buckets.

## Repair

MedicalSubjectDistributionEngine is a deterministic set-level classifier using only imported source path, test title, and provider/file label. It does not inspect question stems or invent assignments.

- Explicit alias dictionary for all 19 canonical MBBS subjects.
- Evidence priority: source-native path hierarchy, then test title, then provider/file label.
- Deeper path components outrank broad parent folders.
- Specific child titles can split broad syllabus umbrellas: Medicine → Dermatology/Psychiatry; Surgery → Orthopedics/Anesthesiology/Radiology.
- Mixed/ambiguous tests abstain instead of being forced into a subject.
- Topic/subtopic counts use direct evidence within the winning subject only.
- Existing NEET-PG/INI-CET track compatibility checks remain authoritative.
- The repair is a read-only projection; no database schema, imported test ownership, progress, bookmarks, or question rows are mutated.

The canonical catalogue remains 19 subjects and at least 121 taxonomy nodes. NEET-PG and INI-CET retain 19 groups each; NEET-SS and INI-SS are untouched.

## Pixel theme

The previous Pixel theme had four panel tones (Indigo, Frost, Lemongrass, Obsidian), with a neutral fourth option and muted overall accents. Phase 779 introduces six expressive tones: **Indigo, Cyan, Orchid, Lime, Coral, Amber**. Light and dark modes have separate tonal fills and dedicated foreground colours. The six foreground/fill pairs exceed WCAG AA 4.5:1; dashboard panels enforce a 4.6:1 margin and fall back to a neutral container if an OEM/dynamic role would reduce contrast. Muted wallpaper-derived colours now fall back to the curated palette. Other themes retain their prior surfaces.

## External research

- NMC modified CBME Guidelines 2024 (academic curriculum baseline): https://www.nmc.org.in/wp-content/uploads/2026/02/12bCompetencyBasedMedicalEducationCBMECurriculum12092024.pdf#page=1
- NBEMS NEET-PG information and bulletin portal: https://webmail.natboard.edu.in/viewnbeexam?exam=neetpg
- AIIMS INI-CET prospectus portal: https://www.aiimsexams.ac.in/prospectus/69c8069d80ef498688f01438
- Marrow public faculty/subject listing: https://www.marrow.com/pro?source=web_join_pro_footer
- PrepLadder's 19-subject test programme: https://www.prepladder.com/neet-pg-study-material/preparation-strategy/neet-pg-daywise-pyq-challenge
- Android Material 3 color roles, tonal palettes, dynamic color and accessible on-colour pairings: https://developer.android.com/develop/ui/compose/designsystems/material3

The NMC CBME curriculum is the academic scope baseline; the 19 buckets are the application navigation taxonomy independently used by NEET-PG preparation providers. The INI-CET prospectus does not supply an official subject-weightage table, and this implementation does not infer one or predict question counts. No third-party QBank content is copied.

## Verification status

The Phase 779 Python overlay contract test and standalone Kotlin compilation/harness pass locally, including all 19 canonical labels, common aliases, mixed-test abstention, umbrella splitting, and topic/subtopic evidence. The full Android Gradle/JUnit build has not been verified locally because this environment cannot resolve the official Gradle distribution hosts. GitHub Actions remains the authoritative compile/test/release gate.
