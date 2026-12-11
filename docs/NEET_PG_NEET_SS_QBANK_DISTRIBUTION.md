# Rovex QBank exam distribution — NEET-PG, INI-CET, NEET-SS and INI-SS

## Product contract

- Four independently selectable exam contexts: NEET-PG, INI-CET, NEET-SS and INI-SS.
- The active selection is persisted and synchronised between Settings, QBank distribution and Ben's exam framing.
- NEET-PG and INI-CET reuse the existing 19-subject MBBS taxonomy in separate exam contexts; NEET-SS and INI-SS use separate specialty/course taxonomies.
- Changing the active context does not modify imported question rows, test IDs, answer history or progress. Unmatched/mixed tests remain in Imported QBanks.

## NEET-PG and INI-CET MBBS coverage index

The shared MBBS navigation scaffold retains the application's existing 19-subject MedicalTaxonomyRepository as the primary subject taxonomy. The normalized exam catalogue now also carries 19 exam-scoped subject groups per track and 228 curated topic/subtopic nodes per track (four topic areas and three subtopic facets per area). This provides additional searchable navigation and cross-catalog discovery without creating a second question store.

The topic scaffold is aligned to the NMC CBME 2024 subject/competency volumes and integrated horizontal/vertical curriculum approach. NMC CBME is an undergraduate curriculum and is used here as a breadth/coverage reference, **not** represented as an official NEET-PG or INI-CET chapter list, examination blueprint, or weightage. The existing MedicalTaxonomyRepository remains the authority for its native MBBS subject/topic classification; catalogue nodes are supplementary navigation facets. Duplicate question rows are not created, and no question availability is inferred from a catalogue node.

## NEET-SS 2026 official structure

NBEMS specifies 15 question-paper groups: 13 feeder-specialty groups plus separate Critical Care Medicine and Medical Oncology groups. The current curriculum index contains 149 NEET-SS topic/subtopic nodes across those 15 groups. The 13 feeder groups use the broad-specialty general/basic component plus relevant subspecialty/system topics at PG-exit level. Multiple-feeder eligibility is not collapsed into a one-to-one relationship.

Fine-grained topic/subtopic rows are a curriculum-derived navigation index. Group metadata is normalised separately in `exam_qbank_groups.tsv` to avoid repeating feeder/course data on every topic row in `exam_qbank_distribution.tsv`. These rows are not an official NBEMS chapter-wise syllabus, question-weightage table or prediction.

## INI-SS course map

INI-SS is not represented as the NEET-SS 15-group structure. The catalog is course-oriented and includes 51 DM/MCh specialty-family course groups, 84 distinct official course headings, and 283 topic/subtopic nodes, cross-checked against public preparation-course module lists. It is not a permanent national list of courses or feeder qualifications: actual course availability and eligibility vary by institute and session and must be verified against the current AIIMS Part-A and institute-specific Part-B prospectuses.

The January 2027 AIIMS Part-A prospectus describes Stage-I as 80 single-best-answer questions over 90 minutes, +1/−1/3/0, with syllabus from the general/basic component of the qualifying degree and the relevant subspecialty/systems/course component. Stage-II departmental assessment applies to AIIMS/PGIMER Chandigarh seats, not universally to every participating institute. The 51 local buckets are a navigation taxonomy derived from the session's DM/M.Ch. course families; they are not 51 official examination groups. All 84 distinct DM/M.Ch. course headings (61 DM and 23 M.Ch. entries in the January 2027 prospectus) are mapped into those local buckets; a course may appear in more than one related navigation bucket when its syllabus spans both domains. The January 2027 prospectus lists 61 DM and 23 M.Ch. courses across participating institutes, with course availability and feeder eligibility varying by institute. The index deliberately groups related courses while retaining the course names in group metadata.

## Classification policy

- Existing question data and progress remain authoritative in QBankDb; this distribution is a read-only projection over imported test metadata.
- Matching uses source, path and title metadata. Group-level classification scores independent evidence classes and refuses close ties rather than assigning ambiguous mixed tests to an arbitrary specialty.
- A test-level classification is a navigation aid, not proof that every question in a mixed test belongs to that specialty. Question-level classification requires question-level evidence or manual curation.
- Counts and progress shown in a group are scoped to the currently selected exam and its confidently matched imported tests.
- No question is fabricated, and no PYQ provenance is inferred from a topic match.

## Official INI-SS course source

The taxonomy is cross-checked against the AIIMS INI-SS January 2027 Part-A prospectus and the session-specific Part-B seat/course matrix. The prospectus lists participating institutes, course-wise eligibility and the examination syllabus; corrigenda/addenda can change seats and course availability. The current index is a learning/navigation projection, not an eligibility engine. Always verify a candidate's institute/course feeder eligibility against the current Part-A/Part-B prospectus and addenda.

- AIIMS INI-SS January 2027 Part-A prospectus: https://www.aiimsmangalagiri.edu.in/wp-content/uploads/2026/10/INI-SS-PROSPECTUS-Part-A.pdf
- AIIMS examination notice and prospectus portal: https://www.aiimsexams.ac.in/landingpage/notice

## External curriculum breadth checks

- [AmbiusMed](https://www.ambiusmed.in/) publicly describes a specialty/topic/subtopic-organised clinical QBank, Harrison-mapped questions and DM/DrNB mock tests. Used only as a taxonomy breadth check; no questions or explanations copied.
- [Speed Learning App](https://www.speedlearningapp.com/learning-app) and its [INI-SS course catalogue](https://www.speedlearningapp.com/choose-neet-course?choosedCourseId=2&currentPageSubCourseId=1) publish separate DM/MCh course modules, topic-wise MCQ discussion and specialty grand tests. Used to cross-check course-family breadth; course listings are not an official eligibility source.
- [Careers360 NEET-SS Cardiology analysis, 4 December 2026](https://medicine.careers360.com/articles/neet-ss-2026-cardiology-dm-preparation-strategy-and-high-yield-topics) distinguishes official NBEMS group structure from unofficial recalled-question counts. No recalled-question counts are used as weightage.
- [NBEMS NEET-SS notice board](https://natboard.edu.in/viewnbeexam?exam=neetss) and [AIIMS prospectus portal](https://www.aiimsexams.ac.in/) remain the official sources for exam structure and session-specific course/eligibility updates.

## Scope and limitations

The taxonomy describes where material belongs, not how many questions a course will receive. Imported content completeness depends on the files installed by the user. Coaching platforms are used as curriculum organisation/breadth references only; proprietary questions, explanations and claimed weights are not copied.
