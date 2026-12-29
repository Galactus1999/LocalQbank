#!/usr/bin/env python3
"""Phase 783: install curated MBBS vocabulary and verify production index-builder wiring."""
from pathlib import Path
import shutil
import sys
def install(source: Path, target: Path, label: str) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    expected = source.read_text(encoding="utf-8")
    if target.exists():
        if target.read_text(encoding="utf-8") != expected:
            raise SystemExit(f"Phase 783: {label} exists with unexpected content")
        return
    shutil.copyfile(source, target)
def patch(root: Path) -> None:
    payload = Path(__file__).resolve().parent / "payloads"
    if not payload.is_dir(): payload = root / ".github/ci/payloads"
    install(payload / "MbbsSubjectVocabulary.kt", root / "app/src/main/java/com/localqbank/library/MbbsSubjectVocabulary.kt", "vocabulary matcher")
    install(payload / "mbbs_subject_vocabulary.tsv", root / "app/src/main/assets/mbbs_subject_vocabulary.tsv", "vocabulary asset")
    install(payload / "MbbsSubjectVocabularyTest.kt", root / "app/src/test/java/com/localqbank/library/MbbsSubjectVocabularyTest.kt", "vocabulary tests")
    pipeline = (root / "app/src/main/java/com/localqbank/library/QBankDistributionIndexPipeline.kt").read_text(encoding="utf-8")
    required = ("val mbbsVocabulary = if (medicalTaxonomy != null) MbbsSubjectVocabulary.load(app) else null", "mbbsVocabulary?.classify(metadata).orEmpty()", "val subjectScores = LinkedHashMap<String, Int>()", "ranked.isEmpty() && lexicalEvidence.isEmpty()")
    if not all(token in pipeline for token in required):
        raise SystemExit("Phase 783: vocabulary not wired into the production MBBS subject-assignment path")
    print("PASS: Phase 783 vocabulary installed and production MBBS classifier integration verified.")
if __name__ == "__main__":
    if len(sys.argv) != 2: raise SystemExit("usage: rovex_783_medical_subject_vocabulary_overlay.py PROJECT_DIR")
    patch(Path(sys.argv[1]).resolve())
