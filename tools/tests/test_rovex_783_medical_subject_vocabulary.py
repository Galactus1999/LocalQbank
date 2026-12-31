#!/usr/bin/env python3
from pathlib import Path
import csv
import re

ROOT = Path(__file__).resolve().parents[2]
ASSET = ROOT / ".github/ci/payloads/mbbs_subject_vocabulary.tsv"
SOURCE = ROOT / ".github/ci/payloads/MbbsSubjectVocabulary.kt"
PIPELINE = ROOT / ".github/ci/payloads/QBankDistributionIndexPipeline.kt"

def normalize(value):
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9]+", " ", value.lower().replace("&", " and "))).strip()

def main():
    with ASSET.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f, delimiter="\t"))
    expected = {
        "anatomy", "physiology", "biochemistry", "pathology", "pharmacology",
        "microbiology", "forensic_medicine", "community_medicine", "medicine",
        "paediatrics", "dermatology", "psychiatry", "surgery", "orthopaedics",
        "ent", "ophthalmology", "obgyn", "anaesthesia", "radiodiagnosis"
    }
    assert {r["subject"] for r in rows} == expected
    assert len(rows) >= 700
    assert all(r["term"].strip() and 1 <= int(r["weight"]) <= 120 for r in rows)
    keys = [(r["subject"], normalize(r["term"])) for r in rows]
    assert len(keys) == len(set(keys)), "duplicate subject/term after Kotlin-equivalent normalization"
    ent = {r["term"] for r in rows if r["subject"] == "ent"}
    assert {
        "rhinology", "epistaxis", "nasal polyposis", "larynx", "nose", "throat",
        "vertigo", "vestibular vertigo", "otorhinolaryngological emergencies"
    } <= ent
    assert "MIN_SUBJECT_SCORE = 55" in SOURCE.read_text(encoding="utf-8")
    pipeline = PIPELINE.read_text(encoding="utf-8")
    assert "val mbbsVocabulary = if (medicalTaxonomy != null) MbbsSubjectVocabulary.load(app) else null" in pipeline
    assert "mbbsVocabulary?.classify(metadata).orEmpty()" in pipeline
    assert "val subjectScores = LinkedHashMap<String, Int>()" in pipeline
    # Canonical curriculum labels are immutable for an index build; never allocate/resolve them per row.
    canonical_at = pipeline.index("val canonicalSubjects = taxonomy.subjects()")
    assignments_at = pipeline.index("val assignments = sourceRows.mapNotNull { row ->")
    assert canonical_at < assignments_at
    assert "built = canonicalSubjects.map { subject ->" in pipeline
    assert "val canonicalSubjects = taxonomy.subjects()" not in pipeline[assignments_at:pipeline.index("grouped = assignments.groupBy", assignments_at)]
    vocabulary = SOURCE.read_text(encoding="utf-8")
    assert "@Volatile private var cachedVocabulary: MbbsSubjectVocabulary? = null" in vocabulary
    assert "cachedVocabulary ?: context.applicationContext.assets" in vocabulary
    print(f"PASS: {len(rows)} curated clinical aliases cover all 19 MBBS subjects; vocabulary and subject labels are reused per process/build.")

if __name__ == "__main__":
    main()
