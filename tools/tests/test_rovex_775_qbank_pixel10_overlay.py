#!/usr/bin/env python3
"""Static/data regression tests for Phase 775 QBank recovery and Pixel 10 theme overlay."""
from __future__ import annotations

import csv
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ASSETS = ROOT / "app/src/main/assets"
PAYLOADS = ROOT / ".github/ci/payloads"
OVERLAY = ROOT / ".github/ci/rovex_775_qbank_pixel10_distribution_overlay.py"


def read_tsv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle, delimiter="\t"))


def main() -> None:
    groups_path = ASSETS / "exam_qbank_groups.tsv"
    topics_path = ASSETS / "exam_qbank_distribution.tsv"
    assert groups_path.is_file() and topics_path.is_file(), "Phase 746 QBank catalogue assets are required"
    groups = read_tsv(groups_path)
    topics = read_tsv(topics_path)

    expected_groups = {"NEET_PG": 19, "INI_CET": 19, "NEET_SS": 15, "INI_SS": 51}
    expected_topics = {"NEET_PG": 228, "INI_CET": 228, "NEET_SS": 149, "INI_SS": 283}
    assert Counter(row["exam"] for row in groups) == expected_groups
    assert Counter(row["exam"] for row in topics) == expected_topics
    assert len(groups) == 104 and len(topics) == 888

    group_keys = {(row["exam"], row["group_id"]) for row in groups}
    assert len(group_keys) == len(groups), "duplicate exam/group identifiers"
    topic_keys = [(row["exam"], row["group_id"], row["topic"], row["subtopic"]) for row in topics]
    assert len(topic_keys) == len(set(topic_keys)), "duplicate topic/subtopic identifiers"
    assert all((row["exam"], row["group_id"]) in group_keys for row in topics)
    assert all(row["topic"].strip() and row["subtopic"].strip() and row["keywords"].strip() for row in topics)

    raw_lines = groups_path.read_text(encoding="utf-8").splitlines()
    radiodiagnosis_line = next(line for line in raw_lines if line.startswith("INI_CET\tradiodiagnosis\t"))
    assert radiodiagnosis_line.endswith("\t") and len(radiodiagnosis_line.split("\t")) == 5, (
        "INI-CET Radiodiagnosis must retain its intentionally empty fifth TSV field"
    )
    radiodiagnosis = [row for row in topics if row["exam"] == "INI_CET" and row["group_id"] == "radiodiagnosis"]
    assert len(radiodiagnosis) == 12

    ini_ss = {(row["group_id"]): row for row in groups if row["exam"] == "INI_SS"}
    assert ini_ss["psychiatry"]["group_name"] == "Forensic & Psychosomatic Psychiatry"
    assert ini_ss["anaesthesiology"]["group_name"] == "Onco-Anaesthesia & Trauma Anaesthesia"
    assert "Cardiac Anaesthesia" in ini_ss["cardiac_anaesthesia"]["group_name"]

    engine = (PAYLOADS / "ExamQBankClassificationEngine.kt").read_text(encoding="utf-8")
    assert "keywordNodeFrequencyByGroup" in engine
    assert "requireSubtopicEvidence" in engine
    assert "groupId: String? = null" in engine
    assert "rankedGroups(otherExam" not in engine, "unmarked imports must use the user-selected exam lane"
    assert 'group.id == "head_neck_oncology"' in engine

    classifier_tests = (PAYLOADS / "ExamQBankDistributionClassificationTest.kt").read_text(encoding="utf-8")
    for token in (
        "mbbsDistributionRetainsTheOriginalNineteenSubjectsAndCanonicalNodes",
        "fourExamTracksKeepTheirIndependentGroupAndTopicCounts",
        "unmarkedSharedCourseNamesAreResolvedInsideTheSelectedExamLane",
        "everySuperSpecialtyGroupLabelResolvesWithinItsOwnTrack",
        "oneUniqueClinicalKeywordCanClassifyAChildButGenericParentCannot",
        "parentTopicEvidenceDoesNotFanOutIntoChildSubtopics",
        "catalogParsersFailClosedInsteadOfSilentlyDroppingRows",
        "mbbsActivityUsesCanonicalTaxonomyAndKeepsSsClassificationScoped",
        "iniCetRadiodiagnosisIsNotDroppedWhenItsCourseFieldIsIntentionallyEmpty",
        "crossListedHeadNeckCourseUsesTheOncologySpecificFamily",
    ):
        assert token in classifier_tests

    overlay = OVERLAY.read_text(encoding="utf-8")
    assert "ROVEX_PHASE_775_QBANK_PIXEL10_CLASSIFIER_V1" in overlay
    assert 'versionCode = 845' in overlay and 'versionCode = 846' in overlay
    assert 'versionName = "8.3.759"' in overlay and 'versionName = "8.3.760"' in overlay
    assert "Pixel 10-inspired Material 3 palette" in overlay
    for color in ("rgb(79,70,229)", "rgb(8,145,178)", "rgb(219,39,119)", "rgb(165,180,252)", "rgb(103,232,249)", "rgb(249,168,212)"):
        assert color in overlay, f"missing vivid Pixel accent: {color}"
    assert "roles.surfaceContainer" in overlay and "setColor(fill)" in overlay
    assert "roles.secondary, roles.tertiary, roles.info, roles.success, roles.warning" in overlay
    assert "pixelPanelFill(roles.surfaceContainer, accent, roles.onSurface, dark)" in overlay
    assert "contrastRatio(foreground, color) >= 4.6" in overlay
    assert "rovex_pixel10_panels.json" in overlay
    assert "val accent = dashboardAccent(context, variant)\n        val dark = ThemeManager.isDark(context)" in overlay
    assert "dashboardAccent(context, variant)\nt)" not in overlay, "overlay must not emit a stray Kotlin token"
    assert "combined MBBS marker contract follows classifier ownership" in overlay
    assert "V1 MBBS subject-only import fallback" in overlay
    assert "ranked MBBS subject-only import fallback" in overlay
    assert 're.search(r"(?m)^class ExamQBankDistributionActivity\\s*:"' in overlay
    assert "unsupported staged activity declaration" in overlay
    assert "resolveSubjectOnlyMbbsSubject(taxonomy.subjects(), metadata)" in overlay
    assert "Phase 775 failed to install the subject-only MBBS fallback" in overlay
    assert 'substringBefore("/** Pixel 10-inspired Material 3 palette")' in overlay
    assert "8.3.760" in overlay and "versionName" in overlay
    assert "gradientMeetsContrastBudget" in overlay
    assert "sample in 1 until 65" in overlay
    assert "minimum = 4.6" in overlay
    assert "ROVEX_PIXEL_DYNAMIC_SURFACE_CONTRAST_GUARD_V776" in overlay

    assert "RovexPixelDynamicThemeTypographyRegressionSourceTest.kt" in overlay
    assert "contrastRatio(candidate, background) >= minimum" in overlay
    assert "RovexContrastPolicy.contrastRatio(roles.onSurface, background) >= 4.6" in overlay
    pixel_tests = (PAYLOADS / "RovexPixelColorIntensityRegressionTest.kt").read_text(encoding="utf-8")
    assert "RovexContrastPolicy.contrastRatio(roles.onSurface, background) >= 4.6" in pixel_tests
    assert "PixelDashboardUsesSixDistinctWholePanelHuesWithContrastSafeFills" in pixel_tests
    assert "roles.surfaceContainer" in pixel_tests
    assert "LayerDrawable(arrayOf(base, wash, rim))" in pixel_tests
    assert "pixelGradientContrastIsValidatedBetweenRenderedStops" in pixel_tests

    print("PASS: Phase 775 root catalogue, classifier, Pixel 10 and version contracts")


if __name__ == "__main__":
    main()
