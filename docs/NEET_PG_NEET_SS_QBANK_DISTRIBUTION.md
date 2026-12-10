# Rovex QBank exam distribution — NEET-PG, NEET-SS and INI-SS

## Product contract

- QBank opens into a persistent exam-scoped distribution.
- The user explicitly selects NEET-PG, NEET-SS or INI-SS. The selection is persisted independently of question progress.
- Changing exam changes only the QBank distribution view. It must not move, delete, reclassify, or merge imported question records or progress.
- Imported QBanks remain accessible through the separate **Imported QBanks** entry, including sources that cannot be confidently classified from metadata.
- Distribution metadata is application-owned curriculum data in assets; it is not user/imported QBank data and does not require a destructive Room/SQLite migration.

## NEET-SS 2026 official structure

NBEMS Information Bulletin 2026, section 5.4 and Tables 1–2, specifies 15 question-paper groups. Thirteen groups have a primary broad-specialty feeder and assess the general/basic component plus all subspecialty/system components at PG-exit level. Critical Care Medicine and Medical Oncology are separate groups whose questions are from the respective super-specialty topics.

The official groups represented in the asset are:
1. Medical — MD/DNB General Medicine
2. Surgical — MS/DNB General Surgery
3. Orthopaedics — MS/DNB Orthopaedics
4. Paediatric — MD/DNB Paediatrics
5. Obstetrics & Gynaecology — MD/MS/DNB OBGYN
6. Anaesthesia — MD/DNB Anaesthesiology
7. Radiodiagnosis — MD/DNB Radiodiagnosis
8. Respiratory Medicine — MD/DNB Respiratory Medicine
9. Microbiology — MD/DNB Microbiology
10. Pathology — MD/DNB Pathology
11. Psychiatry — MD/DNB Psychiatry
12. Pharmacology — MD/DNB Pharmacology
13. ENT — MS/DNB ENT
14. Critical Care Medicine — multiple eligible feeder specialties
15. Medical Oncology — eligible feeder specialties as specified by NBEMS

NBEMS explicitly describes multiple-feeder cases. Examples include Paediatrics as a feeder for Medical Group Endocrinology; General Surgery and ENT as feeders for the ENT Group Head & Neck courses; and General Medicine, Paediatrics, Respiratory Medicine, Anaesthesia and Emergency Medicine as feeders for Critical Care Medicine. The QBank taxonomy therefore must not assume a one-to-one mapping between a feeder and a super-specialty destination.

The NEET-SS 2026 paper has 150 questions over 150 minutes, +4 for a correct response, -1 for an incorrect response, and 0 for an unattempted response. Its three 50-question sections are time-bound, 50 minutes each. These are exam metadata for a future mock-exam mode; they do not change ordinary practice-mode scoring.

## INI-SS is not NEET-SS

INI-SS is maintained as a separate exam track. The AIIMS INI-SS January 2027 Part-A prospectus describes an 80-question, 90-minute single-best-answer Stage-I CBT with +1 / -1/3 / 0 scoring. The syllabus is the general/basic component of the qualifying qualification plus the subspecialty/system/course component. Stage-II departmental assessment applies to AIIMS/PGIMER Chandigarh seats, not as a universal second stage for every participating INI.

INI-SS seat/course eligibility is institute- and session-specific. The current INI-SS rows are therefore specialty/course-oriented learning buckets, not an assertion that INI-SS shares NBEMS's 15 NEET-SS question-paper groups or has a single permanent national feeder map. Eligibility and institute/course offerings must be refreshed from the session's Part-A and Part-B prospectuses.

## Topic taxonomy policy

- Officially published group names, primary feeder specialties, super-specialty course destinations and special multi-feeder examples are represented as official structure.
- Fine-grained topic/subtopic labels in `exam_qbank_distribution.tsv` are an educational indexing layer derived from PG-exit specialty domains and standard clinical organization. They are **not** claimed to be an official NBEMS chapter-wise syllabus or a guaranteed question-weightage map.
- A QBank test is matched using its source name, test title and folder/path metadata. Matching is conservative and deterministic. Unmatched content remains available in Imported QBanks; it is never silently discarded.
- A match is a navigation aid, not a medical assertion that every question in a mixed test belongs exclusively to one specialty. Mixed tests require manual curation or question-level classification before they can be reliably split.

## Research references

- NBEMS, NEET-SS 2026 Information Bulletin, especially section 5.4, Tables 1–3 (2026 group structure, feeder curriculum, multiple feeder rules, paper structure and marking scheme): https://natboard.edu.in/
- NBEMS NEET-SS notice board (session notices and official bulletins): https://natboard.edu.in/viewnbeexam?exam=neetss
- AIIMS, INI-SS January 2027 Prospectus Part-A, section 5 (Stage-I, syllabus and Stage-II): https://www.aiimsexams.ac.in/landingpage/courses/advertisement/68ea411ae09e18fd0e8aed3b
- AIIMS INI-SS prospectus and session-specific Part-B materials: https://www.aiimsexams.ac.in/

## Known implementation boundary

The current catalog contains 15 NEET-SS groups with at least four distinct topic areas per group, plus an independent 15-group INI-SS course/specialty index with qualifying-specialty foundation and course-specific depth. The NEET-PG lane reuses the existing 19-subject `medical_taxonomy.tsv`. Actual completeness of imported content is bounded by the user's imported files: the catalog does not fabricate questions or manufacture PYQ provenance. The topic index is an expandable curriculum navigation layer, not a claim that every course is offered in every INI in every session.

## External preparation-resource cross-check (not copied content)

- Marrow's NEET-SS Medicine course publicly describes a structure combining general-medicine foundation with 13 super-specialty subjects, clinical case discussions, mini/grand tests, a QBank and recalled NEET-SS/INI-SS PYQs. This supports a two-layer design (feeder foundation + destination specialty) rather than a flat list of super-specialty names: https://www.marrow.com/neet-ss/medicine
- Careers360's NEET-SS 2023–2025 recall analysis describes 183 recalled items, deduplicated to about 135 concepts, with notable cardiology, nephrology, gastro-hepatology, neurology, infectious disease, oncology, endocrine/genetics and neonatal coverage. These are sample-dependent recall counts, not official NBEMS weightage; they are used only as a cross-check that the index does not omit commonly discussed domains: https://medicine.careers360.com/articles/neet-ss-high-weightage-chapters-2026
- Careers360's NEET-SS question-paper guidance states that available PYQs are memory-based because NBEMS does not ordinarily publish the full paper or official answer key. Recall-derived questions and answers must therefore carry provenance and independent clinical verification: https://medicine.careers360.com/articles/neet-ss-memory-based-questions-2026
- Careers360's INI-SS analysis describes both the qualifying-specialty general component and the selected course specialty component, and notes that no official question-wise ratio is published. This supports keeping the two components visible without inventing a fixed percentage split: https://medicine.careers360.com/articles/ini-ss-exam-analysis-2026

The taxonomy was expanded to 147 topic/subtopic rows across 15 NEET-SS groups and 15 INI-SS specialty/course groups. These counts describe navigation nodes only; they are not question counts, weightage, or claims of exhaustive syllabus coverage.


## External preparation-platform cross-check (not official syllabus)

The topic indexing was cross-checked against the public course outlines of Marrow SS Medicine and PrepLadder SS Medicine. Marrow's published course map separately lists Cardiology, Nephrology, Neurology, Gastroenterology, Hepatology, Immunology/Rheumatology, General Medicine, Endocrinology, Infectious Diseases, Haematology, Pulmonology, Medical Oncology, Critical Care, Paediatrics and Medical Genetics; it also describes QBank MCQs, mini/grand tests and clinical case discussions. PrepLadder describes its NEET-SS QBank as arranged by subject, topic and subtopic, and emphasizes clinically rich questions and explanations. These are used only as educational-coverage cross-checks, never as official NBEMS topic weights or proof of question provenance.

INI-SS topic mapping is course-oriented and includes a qualifying-specialty foundation layer plus course-specific advanced systems, investigations, imaging, procedures, complications and therapeutics. AIIMS prospectuses remain authoritative for session-specific courses, eligibility and exam scheme; the local topic tree is an indexing aid that must be refreshed when the prospectus changes.
