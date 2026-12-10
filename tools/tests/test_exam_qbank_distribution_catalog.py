from pathlib import Path
import csv
import unittest

ROOT = Path(__file__).resolve().parents[2]
CATALOG = ROOT / "app/src/main/assets/exam_qbank_distribution.tsv"

class ExamQBankDistributionCatalogTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with CATALOG.open(encoding="utf-8", newline="") as handle:
            cls.rows = list(csv.DictReader(handle, delimiter="\\t"))

    def test_schema_and_required_values(self):
        required = {"exam", "group_id", "group_name", "feeder_specialty",
                    "super_specialty_courses", "topic", "subtopic", "keywords"}
        self.assertTrue(required.issubset(self.rows[0].keys()))
        for row in self.rows:
            for key in required:
                self.assertTrue(row[key].strip(), f"empty {key}: {row}")

    def test_neet_ss_has_exactly_fifteen_official_groups(self):
        rows = [r for r in self.rows if r["exam"] == "NEET_SS"]
        groups = {r["group_id"] for r in rows}
        self.assertEqual(15, len(groups))
        self.assertIn("critical_care", groups)
        self.assertIn("medical_oncology", groups)
        self.assertEqual(13, len(groups - {"critical_care", "medical_oncology"}))

    def test_every_neet_ss_group_has_topic_coverage(self):
        rows = [r for r in self.rows if r["exam"] == "NEET_SS"]
        for group_id in {r["group_id"] for r in rows}:
            topics = {r["topic"] for r in rows if r["group_id"] == group_id}
            self.assertGreaterEqual(len(topics), 2, group_id)

    def test_multiple_feeder_examples_are_preserved(self):
        rows = [r for r in self.rows if r["exam"] == "NEET_SS"]
        critical = next(r for r in rows if r["group_id"] == "critical_care")
        self.assertIn("Multiple eligible", critical["feeder_specialty"])
        medical = next(r for r in rows if r["group_id"] == "medical")
        self.assertIn("Endocrinology", medical["super_specialty_courses"])
        ent = next(r for r in rows if r["group_id"] == "ent")
        self.assertIn("Head & Neck Surgery", ent["super_specialty_courses"])

    def test_ini_ss_is_separate_and_course_oriented(self):
        rows = [r for r in self.rows if r["exam"] == "INI_SS"]
        self.assertGreaterEqual(len({r["group_id"] for r in rows}), 10)
        self.assertTrue(all("varies by prospectus" in r["feeder_specialty"] for r in rows))
        self.assertTrue(any("DM Cardiology" in r["super_specialty_courses"] for r in rows))

    def test_no_duplicate_topic_keys(self):
        keys = [(r["exam"], r["group_id"], r["topic"], r["subtopic"]) for r in self.rows]
        self.assertEqual(len(keys), len(set(keys)))

if __name__ == "__main__":
    unittest.main()
