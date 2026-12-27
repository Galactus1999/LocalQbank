#!/usr/bin/env python3
"""Phase 779 regression: old classifier false-positive, catalogue, fail-closed and idempotence."""
from __future__ import annotations
import csv
import importlib.util
import re
import tempfile
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OVERLAY = ROOT / ".github/ci/rovex_779_universal_medical_subject_pixel_expressive_overlay.py"
ASSETS = ROOT / "app/src/main/assets"


def normalize(value: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9]+", " ", value.lower().replace("&", " "))).strip()


def old_rank_nodes(rows: list[dict[str, str]], query: str) -> list[tuple[int, str, str]]:
    """Reproduce the previous rankNodes token-prefix rule."""
    stop = {"and", "the", "for", "with", "from", "into", "of", "in", "on", "to", "a", "an"}
    q = normalize(query)
    tokens = [token for token in q.split() if len(token) >= 2 and token not in stop]
    ranked = []

    def contains(hay: str, term: str) -> bool:
        return bool(term) and (hay == term or f" {term} " in f" {hay} ")

    for row in rows:
        fields = [(row["subject"], 18), (row["topic"], 38), (row["subtopic"], 52)]
        fields += [(term, 42) for term in row["deep_topics"].split("|")]
        fields += [(term, 34) for term in row["aliases"].split("|")]
        terms = [(normalize(term), weight) for term, weight in fields if normalize(term)]
        phrase_hits = [(term, weight) for term, weight in terms if contains(q, term)]
        covered = [token for token in tokens if any(
            token == part or (len(token) >= 4 and part.startswith(token))
            for term, _ in terms for part in term.split()
        )]
        coverage = len(covered) / len(tokens) if tokens else 0.0
        if coverage < (1.0 if len(tokens) == 1 else .8) or (len(tokens) > 1 and len(covered) < 2):
            continue
        weighted = [weight for term, weight in terms if any(
            token == part or (len(token) >= 4 and part.startswith(token))
            for token in tokens for part in term.split()
        )]
        exact = any(term == q or contains(q, term) for term, _ in terms)
        score = (120 if exact else 0) + int(coverage * 70) + max(weighted or [0]) + min(90, sum(w for _, w in phrase_hits))
        ranked.append((score, row["subject"], row["topic"]))
    return sorted(ranked, reverse=True)


def load_overlay():
    spec = importlib.util.spec_from_file_location("phase779", OVERLAY)
    module = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(module)
    return module


def main() -> None:
    assert OVERLAY.is_file()
    overlay = load_overlay()
    with (ASSETS / "exam_qbank_groups.tsv").open(encoding="utf-8", newline="") as handle:
        groups = list(csv.DictReader(handle, delimiter="\t"))
    with (ASSETS / "exam_qbank_distribution.tsv").open(encoding="utf-8", newline="") as handle:
        topics = list(csv.DictReader(handle, delimiter="\t"))
    group_counts = Counter(r["exam"] for r in groups)
    topic_counts = Counter(r["exam"] for r in topics)
    assert group_counts["NEET_PG"] == 19 and group_counts["INI_CET"] == 19
    assert topic_counts["NEET_PG"] == 228 and topic_counts["INI_CET"] == 228
    taxonomy_contract = (ROOT / ".github/ci/payloads/ExamQBankDistributionClassificationTest.kt").read_text(encoding="utf-8")
    assert "assertEquals(121, rows.size)" in taxonomy_contract
    assert "assertEquals(19, rows.map { it[0] }.distinct().size)" in taxonomy_contract

    # Proof of the original bug using the two actual taxonomy concepts involved:
    # PSM/Biostatistics/Statistical tests versus General Medicine/Cardiology.
    legacy_fixture = [
        {"subject": "Community Medicine / PSM", "topic": "Biostatistics", "subtopic": "Statistical tests", "deep_topics": "", "aliases": "biostatistics"},
        {"subject": "General Medicine", "topic": "Cardiology", "subtopic": "Ischemic heart disease", "deep_topics": "", "aliases": "cardiology"},
    ]
    legacy = old_rank_nodes(legacy_fixture, "Medicine Test 1")
    assert legacy and legacy[0][1] == "Community Medicine / PSM", legacy[:5]
    assert not any(row[1] == "General Medicine" for row in legacy), legacy[:5]

    engine = (ROOT / ".github/ci/payloads/MedicalSubjectDistributionEngine.kt").read_text(encoding="utf-8")
    for marker in ("MIN_WINNER_MARGIN", "UMBRELLA_CHILDREN", "matchesAlias", "community medicine", "forensic medicine"):
        assert marker.lower() in engine.lower()
    assert "rankNodes(" not in engine and "questionText" not in engine
    kotlin_tests = (ROOT / ".github/ci/payloads/MedicalSubjectDistributionEngineTest.kt").read_text(encoding="utf-8")
    for marker in ("allNineteenCanonicalSubjectNamesResolveToTheirOwnBucket",
                   "genericTestSuffixCannotTurnMedicineIntoCommunityMedicine",
                   "ambiguousMixedTestsRemainUnclassifiedInsteadOfBeingForced",
                   "specificChildSubjectOverridesBroadOfficialSyllabusUmbrella",
                   "explicitSourceHierarchySelectsOnlyARecognizedChildSubject",
                   "providerLabelDoesNotCreateTopicEvidence"):
        assert marker in kotlin_tests

    with tempfile.TemporaryDirectory() as temp:
        project = Path(temp) / "project"
        java = project / "app/src/main/java/com/localqbank/library"
        tests = project / "app/src/test/java/com/localqbank/library"
        java.mkdir(parents=True)
        tests.mkdir(parents=True)
        (java / "ExamQBankDistributionActivity.kt").write_text("package com.localqbank.library\n" + overlay.OLD_ACTIVITY, encoding="utf-8")
        (java / "RovexPremiumPalette.kt").write_text(
            "package com.localqbank.library\n    /** Pixel 10-inspired Material 3 palette: old. */\n"
            "    private fun pixel(d: Boolean) = Unit\n\n    private fun clinical(d: Boolean) = if (!d) roles(\n",
            encoding="utf-8")
        (java / "ThemeManager.kt").write_text(
            "package com.localqbank.library\n    /** Four Pixel 10 panel tones: old. */\n"
            "    fun pastelAccentFill(c:Context,index:Int):Int = 0\n"
            "    fun pastelAccentText(c:Context,index:Int):Int = 0\n"
            "    fun transparentSectionDrawable(c:Context):Drawable = TODO()\n",
            encoding="utf-8")
        (java / "RovexVisualSurfaceStyle.kt").write_text(
            "package com.localqbank.library\n    /** Pixel 10 panel accents; each panel uses one solid tonal container, never a multi-hue wash. */\n"
            "    fun dashboardAccent(context: Context, variant: Int): Int = 0\n"
            "    private fun dashboardPanel(context: Context, radiusDp: Float, variant: Int, feature: Boolean): Drawable = TODO()\n"
            "    fun homePanel(context: Context, radiusDp: Float, variant: Int = 0): Drawable = TODO()\n",
            encoding="utf-8")
        (java / "RovexThemeProfile.kt").write_text("0xFF4E53C2.toInt(), 0xFF3B869D.toInt()", encoding="utf-8")
        (java / "SettingsScreen.kt").write_text(
            "Pixel 10-inspired panels in Indigo, Frost, Lemongrass and Obsidian", encoding="utf-8")
        (tests / "RovexThemeProfileTest.kt").write_text(
            "0xFF4E53C2.toInt() 0xFF3B869D.toInt()", encoding="utf-8")
        (tests / "RovexPixelExpressiveUiRegressionSourceTest.kt").write_text(
            "primary = rgb(78,83,194) secondary = rgb(59,134,157) tertiary = rgb(111,143,45)", encoding="utf-8")

        overlay.apply(project, ROOT)
        first = {p.relative_to(project): p.read_bytes() for p in project.rglob("*") if p.is_file()}
        overlay.apply(project, ROOT)
        second = {p.relative_to(project): p.read_bytes() for p in project.rglob("*") if p.is_file()}
        assert first == second, "Phase 779 must be idempotent"
        activity = (java / "ExamQBankDistributionActivity.kt").read_text(encoding="utf-8")
        assert overlay.MARKER in activity
        assert "MedicalSubjectDistributionEngine(taxonomy.subjects(), taxonomy.allNodes())" in activity
        assert "taxonomy.search(segment, 12)" not in activity
        assert (java / "MedicalSubjectDistributionEngine.kt").is_file()
        assert (tests / "MedicalSubjectDistributionEngineTest.kt").is_file()
        assert overlay.PALETTE_MARKER in (java / "RovexPremiumPalette.kt").read_text(encoding="utf-8")
        assert overlay.THEME_MARKER in (java / "ThemeManager.kt").read_text(encoding="utf-8")
        assert overlay.SURFACE_MARKER in (java / "RovexVisualSurfaceStyle.kt").read_text(encoding="utf-8")
        assert "Indigo, Cyan, Orchid, Lime, Coral and Amber" in (java / "SettingsScreen.kt").read_text(encoding="utf-8")

        broken = Path(temp) / "broken"
        broken_java = broken / "app/src/main/java/com/localqbank/library"
        broken_java.mkdir(parents=True)
        (broken_java / "ExamQBankDistributionActivity.kt").write_text("package com.localqbank.library\n// drift", encoding="utf-8")
        try:
            overlay.apply(broken, ROOT)
            raise AssertionError("Expected source-drift rejection")
        except RuntimeError as error:
            assert "anchor changed" in str(error)

    print("PASS: Phase 779 root-cause reproduction, 19-subject catalogue, alias contract, fail-closed and idempotence")


if __name__ == "__main__":
    main()
