from pathlib import Path
import csv
import unittest

ROOT = Path(__file__).resolve().parents[2]
CATALOG = ROOT / "app/src/main/assets/exam_qbank_distribution.tsv"
GROUP_CATALOG = ROOT / "app/src/main/assets/exam_qbank_groups.tsv"
REPOSITORY = ROOT / "app/src/main/java/com/localqbank/library/ExamQBankDistributionRepository.kt"
OVERLAY = ROOT / ".github/ci/rovex_746_exam_distribution_overlay.py"
ACTIVITY = ROOT / "app/src/main/java/com/localqbank/library/ExamQBankDistributionActivity.kt"


class ExamQBankDistributionCatalogTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with CATALOG.open(encoding="utf-8", newline="") as handle:
            cls.rows = list(csv.DictReader(handle, delimiter="\t"))
        with GROUP_CATALOG.open(encoding="utf-8", newline="") as handle:
            cls.groups = list(csv.DictReader(handle, delimiter="\t"))
        cls.group_map = {(r["exam"], r["group_id"]): r for r in cls.groups}

    def test_normalized_schemas_and_referential_integrity(self):
        topic_fields = {"exam", "group_id", "topic", "subtopic", "keywords"}
        group_fields = {"exam", "group_id", "group_name", "feeder_specialty", "super_specialty_courses"}
        self.assertTrue(topic_fields.issubset(self.rows[0].keys()))
        self.assertTrue(group_fields.issubset(self.groups[0].keys()))
        for row in self.rows:
            for key in topic_fields:
                self.assertTrue(row[key].strip(), f"empty {key}: {row}")
            self.assertIn((row["exam"], row["group_id"]), self.group_map)
        group_keys = [(r["exam"], r["group_id"]) for r in self.groups]
        self.assertEqual(len(group_keys), len(set(group_keys)))

    def test_neet_ss_has_exactly_fifteen_official_groups(self):
        groups = [r for r in self.groups if r["exam"] == "NEET_SS"]
        ids = {r["group_id"] for r in groups}
        self.assertEqual(15, len(ids))
        self.assertIn("critical_care", ids)
        self.assertIn("medical_oncology", ids)
        self.assertEqual(13, len(ids - {"critical_care", "medical_oncology"}))

    def test_every_neet_ss_group_has_at_least_four_topic_areas(self):
        rows = [r for r in self.rows if r["exam"] == "NEET_SS"]
        for group_id in {r["group_id"] for r in rows}:
            topics = {r["topic"] for r in rows if r["group_id"] == group_id}
            self.assertGreaterEqual(len(topics), 4, f"{group_id}: {len(topics)}")

    def test_multiple_feeder_examples_and_course_destinations_are_preserved(self):
        critical = self.group_map[("NEET_SS", "critical_care")]
        medical = self.group_map[("NEET_SS", "medical")]
        ent = self.group_map[("NEET_SS", "ent")]
        self.assertIn("Multiple eligible", critical["feeder_specialty"])
        self.assertIn("Endocrinology", medical["super_specialty_courses"])
        self.assertIn("Head & Neck Surgery", ent["super_specialty_courses"])

    def test_ini_ss_is_separate_course_oriented_and_has_foundation_topics(self):
        groups = [r for r in self.groups if r["exam"] == "INI_SS"]
        ids = {r["group_id"] for r in groups}
        self.assertGreaterEqual(len(ids), 15)
        self.assertTrue(all("varies by prospectus" in r["feeder_specialty"] for r in groups))
        self.assertTrue(any("DM Cardiology" in r["super_specialty_courses"] for r in groups))
        rows = [r for r in self.rows if r["exam"] == "INI_SS"]
        self.assertTrue(any(r["topic"] == "Qualifying specialty foundation" for r in rows))
        for group_id in ids:
            topics = {r["topic"] for r in rows if r["group_id"] == group_id}
            self.assertGreaterEqual(len(topics), 4, f"{group_id}: {len(topics)}")

    def test_no_duplicate_topic_keys(self):
        keys = [(r["exam"], r["group_id"], r["topic"], r["subtopic"]) for r in self.rows]
        self.assertEqual(len(keys), len(set(keys)))

    def test_classifier_requires_specific_evidence_and_rejects_cross_group_ties(self):
        source = REPOSITORY.read_text(encoding="utf-8")
        self.assertIn("keywordHits.size < 2", source)
        self.assertIn("best.score - competingGroup.score < 24", source)
        self.assertIn("fun classifyGroup", source)
        self.assertIn("margin < 10", source)

    def test_settings_exposes_four_exam_profiles_and_syncs_qbank_lane(self):
        overlay = OVERLAY.read_text(encoding="utf-8")
        repository = REPOSITORY.read_text(encoding="utf-8")
        activity = ACTIVITY.read_text(encoding="utf-8")
        for value in ('NEET_SS("NEET-SS"', 'INI_SS("INI-SS"', 'INI_CET("INI-CET"'):
            self.assertIn(value, overlay)
        self.assertIn("enumValues<BenExamProfile>()", overlay)
        self.assertIn("QBankExamTrackStore.syncFromBenProfile", overlay)
        for value in ("BenExamProfile.NEET_PG", "BenExamProfile.INI_CET",
                      "BenExamProfile.NEET_SS", "BenExamProfile.INI_SS"):
            self.assertIn(value, repository)
        self.assertIn("QBankExamTrack.INI_CET", repository)
        self.assertIn("QBankExamTrack.INI_CET", activity)
        self.assertIn("options.map { it.label }.toTypedArray()", activity)
        self.assertIn("classifyGroup(active", activity)

    def test_deletion_cursor_ownership_regression_is_wired_into_overlay(self):
        overlay = OVERLAY.read_text(encoding="utf-8")
        self.assertIn("globalCursorBelongsToSource(sourceId, globalResume)", overlay)
        self.assertIn("db.putProgressMeta(\"last_resume_global\"", overlay)
        self.assertIn("globalCursorOwnershipUsesExplicitSourceIdEvenWhenTestLookupIsUnavailable", overlay)


if __name__ == "__main__":
    unittest.main()
