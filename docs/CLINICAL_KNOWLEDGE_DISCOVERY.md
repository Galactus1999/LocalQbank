# Clinical knowledge discovery architecture

## Scope

v8.3.744 adds alternate browse routes over the existing medical taxonomy. It does **not** create a second taxonomy, question store, attempt store, or progress manager.

The route selector is a lifecycle-aware Jetpack Compose Material 3 surface embedded incrementally in the existing Activity. The surrounding QBank list and import/data flows remain stable while this new surface uses Compose state and FilterChips.\n\nThe same concept can be reached through:
- its subject/topic/subtopic path;
- an organ-system pathway (including cross-system concepts);
- anatomy/structure;
- clinical presentation;
- investigations and diagnostic methods;
- procedures;
- pharmacology and therapeutics;
- mechanisms and pathophysiology;
- clinical search using the existing node labels, deep topics, and aliases.

Every route resolves to the same concept key and then projects onto the existing imported-test indexes. Test availability and solved counts come from the existing QBank rows; catalogue presence must never be presented as evidence that imported questions exist.

## Canonical identity

The existing `medical_taxonomy.tsv` gains a `concept_id` column. IDs use the `med.v1.*` namespace and are persisted in the asset. Do not regenerate an existing ID when a display label is renamed. New concepts require a collision check and a new stable ID. Legacy/test-created nodes may use a deterministic label-derived fallback until they are assigned a persisted ID.

The ID identifies a concept node, not an imported question and not a learner-progress record.

## Retrieval behaviour

The existing `MedicalTaxonomyRepository` remains the taxonomy owner. Its new ranked search:
- weights subject, topic, subtopic, deep-topic, and alias evidence differently;
- requires high query-token coverage for multi-word searches;
- preserves exact abbreviation and alias retrieval;
- caps result count and query expansion;
- keeps the legacy `classify()` path intact for existing classification consumers.

The existing `LocalQBankSearchService` continues to compose retrieval over the authoritative QBank database. Taxonomy expansion is bounded; it is not a semantic embedding index and does not claim clinical inference.

## Route coverage and limitations

Route membership is currently a conservative, curated lexical projection over the available taxonomy labels, deep topics, aliases, and exam-distribution keywords. It is intentionally not exhaustive. A concept may appear in multiple system routes. Concepts without a system match remain available under **Cross-system & general** and, most importantly, in the complete **Subjects** view.

The current MBBS taxonomy asset has 121 canonical rows. Initial lexical coverage is: body systems 80; anatomy/structure 15; clinical presentation 13; investigations 9; procedures 9; pharmacology 11; mechanisms 19. These facet counts overlap and are not additive. The remaining concepts are not discarded. The facet routes are navigation conveniences, not an official exam blueprint, exhaustive syllabus, or question-availability promise. Broader coverage requires curated clinical review and regression tests, not indiscriminate keyword expansion.

## MBBS subject vocabulary expansion (Phase 783)

The NEET-PG/INI-CET subject assignment path now uses a separate offline lexical vocabulary in
addition to the 121-node curriculum taxonomy. The committed vocabulary contains 732
subject-to-term mappings across all 19 MBBS subjects, including NMC CBME Curriculum 2024
competency language and clinical synonyms. It uses normalized whole-phrase/token-boundary
matching; the subject score margin still rejects close cross-subject ties. Lower-frequency
explicit clinical aliases such as "nose" and "throat" are now present, and the lower evidence
floor also admits lower-weight terms such as "vertigo" without removing the cross-subject margin guard.

This expands classification vocabulary, not the 121-node browse taxonomy itself. The 19-subject
curriculum nodes remain the canonical browse structure. The MeSH import utility under
`tools/medical_taxonomy/` can generate additional offline aliases from the official NLM
descriptor XML through an explicit reviewed subject crosswalk. The MeSH XML import is a
build-time data-preparation step, not an app runtime network dependency. Its generated output
must be reviewed for cross-subject ambiguity and the manifest must retain the MeSH release year,
descriptor IDs and NLM attribution before replacing the shipped asset.

The distribution index still classifies from imported test name, source and folder path; it does
not inspect question stems or explanations. A test set whose metadata contains no subject/topic
evidence cannot be reliably assigned by vocabulary alone and must remain unclassified until
source-native subject metadata is preserved or the user assigns it. This is a deliberate limit,
not a reason to guess from unrelated question content.

## Source and ownership boundaries

- `MedicalTaxonomyRepository`: canonical MBBS concept nodes, IDs, aliases, search ranking, and route projections.
- `ExamQBankDistributionRepository`: exam-specific group/topic distribution and conservative classification.
- Existing QBank database/repositories: imported question data, answers, attempts, bookmarks, and progress.
- `LocalQBankSearchService`: bounded retrieval composition over the existing QBank source of truth.
- Existing theme/palette managers: visual semantics. No new colour owner is introduced by this feature.

## Research and licensing policy

- NMC's Modified CBME Curriculum 2024 is an undergraduate competency framework. It is a useful breadth/competency reference, not a NEET-PG or INI-CET chapter-weightage blueprint.
- NEET-SS group/feeder-specialty mapping must follow the current NBEMS bulletin. INI-SS course/institute eligibility is session-specific and must be versioned by prospectus/session.
- NLM MeSH is a controlled, hierarchical biomedical vocabulary with entry terms and machine-readable XML/RDF releases. The 2026 production data are available; the legacy ASCII serialization was discontinued in January 2026. NLM permits reuse without fees but requires clear source acknowledgement and, for redistributed data, either current-version maintenance or conspicuous version/staleness disclosure. Any future MeSH import must retain source identifiers, descriptor/qualifier/entry-term semantics, annual release version, attribution, and update checks; this increment does not bundle MeSH content.
- SNOMED CT is not bundled. NRCeS (C-DAC, Pune) confirms an Affiliate License is required even though use within India is made available without a charge; end-user sublicensing and usage reporting conditions apply. An app deployable or usable outside India may require international licensing. No terminology package should be shipped until Rovex's distribution territories, licensee identity, sublicensing, and redistribution terms are confirmed.
- Do not copy proprietary textbook chapters, coaching material, or question-bank content into the taxonomy. Use references to validate terminology and learning objectives, and record source/version/license metadata for any future imported vocabulary.

## Modern UI implementation note

The route selector is a small Compose Material 3 island embedded in the existing View-based screen, rather than a screen rewrite. It uses `ComposeView` and an explicit composition disposal strategy; the existing RecyclerView remains the list renderer and the existing repositories remain the data owners. Android's migration guidance recommends incremental View/Compose interoperability rather than rewriting a mature View screen in one pass. Material 3 FilterChips are the semantically appropriate control for selectable content filters. The current implementation is still subject to the exact-source CI compile and emulator checks; this note is not a device-validation claim.

## Next research increments

1. Curate explicit concept-to-concept relations (differential diagnosis, complication, investigation-of, treatment-of, anatomy-of) with provenance and human review.
2. Add versioned terminology identifiers and synonyms only after license checks and update/migration tests.
3. Build a benchmark set of ambiguous and contrastive queries to measure precision, recall, and false-positive rates before changing ranking weights.
4. Add topic-level learning routes only when the underlying attempt data supports a defensible measure; do not label test completion as mastery or weakness.
5. Measure route rendering, search latency, scrolling jank, and memory on device before increasing catalogue size or adding dependencies.

## References

- NMC Modified CBME Curriculum 2024: https://www.nmc.org.in/wp-content/uploads/2026/02/12bCompetencyBasedMedicalEducationCBMECurriculum12092024.pdf
- Android architecture and single-source-of-truth guidance: https://developer.android.com/topic/architecture and https://developer.android.com/topic/architecture/data-layer
- Android View/Compose interoperability and lifecycle disposal: https://developer.android.com/develop/ui/compose/migrate/interoperability-apis/compose-in-views
- Android incremental Compose migration: https://developer.android.com/develop/ui/compose/migrate/strategy
- Material 3 chip semantics: https://developer.android.com/develop/ui/compose/components/chip
- Android incremental Compose/View interoperability: https://developer.android.com/develop/ui/compose/migrate/interoperability-apis and https://developer.android.com/develop/ui/compose/migrate/interoperability-apis/views-in-compose
- NLM MeSH home, 2026 download formats, and RDF: https://www.nlm.nih.gov/mesh/ and https://www.nlm.nih.gov/databases/download/mesh.html and https://id.nlm.nih.gov/mesh/
- NLM MeSH reuse and redistribution terms: https://www.nlm.nih.gov/databases/download/terms_and_conditions_mesh.html
- NLM MeSH entry-term semantics: https://www.nlm.nih.gov/mesh/intro_entry.html
- NRCeS SNOMED CT licensing FAQ: https://nrces.in/faqs
