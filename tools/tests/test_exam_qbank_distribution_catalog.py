from pathlib import Path
import csv
import unittest
ROOT = Path(__file__).resolve().parents[2]
ASSETS = ROOT / "app/src/main/assets"
JAVA = ROOT / "app/src/main/java/com/localqbank/library"
class ExamQBankDistributionCatalogTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with (ASSETS / "exam_qbank_groups.tsv").open(encoding="utf-8", newline="") as handle:
            cls.groups = list(csv.DictReader(handle, delimiter="\t"))
        with (ASSETS / "exam_qbank_distribution.tsv").open(encoding="utf-8", newline="") as handle:
            cls.rows = list(csv.DictReader(handle, delimiter="\t"))
    def test_normalized_schema_and_foreign_keys(self):
        group_fields={"exam","group_id","group_name","feeder_specialty","super_specialty_courses"}
        topic_fields={"exam","group_id","topic","subtopic","keywords"}
        self.assertTrue(group_fields.issubset(self.groups[0].keys()))
        self.assertTrue(topic_fields.issubset(self.rows[0].keys()))
        group_keys={(r["exam"],r["group_id"]) for r in self.groups}
        self.assertEqual(len(group_keys),len(self.groups))
        for row in self.groups + self.rows:
            for value in row.values(): self.assertTrue(value.strip())
        for row in self.rows: self.assertIn((row["exam"],row["group_id"]),group_keys)
    def test_neet_ss_has_exactly_fifteen_official_groups(self):
        groups={r["group_id"] for r in self.groups if r["exam"]=="NEET_SS"}
        self.assertEqual(15,len(groups)); self.assertIn("critical_care",groups); self.assertIn("medical_oncology",groups)
        self.assertEqual(13,len(groups-{ "critical_care", "medical_oncology" }))
    def test_every_neet_ss_group_has_at_least_four_topic_subtopic_nodes(self):
        for group in {r["group_id"] for r in self.groups if r["exam"]=="NEET_SS"}:
            nodes={(r["topic"],r["subtopic"]) for r in self.rows if r["exam"]=="NEET_SS" and r["group_id"]==group}
            self.assertGreaterEqual(len(nodes),4,group)
    def test_neet_ss_special_groups_and_multi_feeder_policy(self):
        critical=next(r for r in self.groups if r["exam"]=="NEET_SS" and r["group_id"]=="critical_care")
        medical=next(r for r in self.groups if r["exam"]=="NEET_SS" and r["group_id"]=="medical")
        ent=next(r for r in self.groups if r["exam"]=="NEET_SS" and r["group_id"]=="ent")
        self.assertIn("Multiple eligible",critical["feeder_specialty"])
        self.assertIn("Endocrinology",medical["super_specialty_courses"])
        self.assertIn("Head & Neck Surgery",ent["super_specialty_courses"])
    def test_ini_ss_is_course_oriented_and_broader_than_legacy_seed(self):
        groups=[r for r in self.groups if r["exam"]=="INI_SS"]
        self.assertGreaterEqual(len(groups),50)
        self.assertTrue(all("session-specific" in r["feeder_specialty"] for r in groups))
        self.assertTrue(any("DM Cardiology" in r["super_specialty_courses"] for r in groups))
        self.assertTrue(any("MCh Neurosurgery" in r["super_specialty_courses"] for r in groups))
    def test_every_ini_course_group_has_at_least_three_nodes(self):
        for group in {r["group_id"] for r in self.groups if r["exam"]=="INI_SS"}:
            nodes={(r["topic"],r["subtopic"]) for r in self.rows if r["exam"]=="INI_SS" and r["group_id"]==group}
            self.assertGreaterEqual(len(nodes),3,group)
    def test_every_distribution_group_has_topic_coverage(self):
        group_keys={(r["exam"],r["group_id"]) for r in self.groups}
        topic_group_keys={(r["exam"],r["group_id"]) for r in self.rows}
        self.assertEqual(group_keys,topic_group_keys)

    def test_topic_asset_is_strictly_five_column_tsv(self):
        lines=(ASSETS / "exam_qbank_distribution.tsv").read_text(encoding="utf-8").splitlines()
        self.assertEqual(["exam","group_id","topic","subtopic","keywords"],lines[0].split("\\t"))
        for number,line in enumerate(lines[1:],start=2):
            self.assertEqual(5,len(line.split("\\t")),f"invalid TSV row {number}")

    def test_subtopic_classification_requires_specific_evidence(self):
        repository=(JAVA / "ExamQBankDistributionRepository.kt").read_text(encoding="utf-8")
        activity=(JAVA / "ExamQBankDistributionActivity.kt").read_text(encoding="utf-8")
        self.assertIn("requireSubtopicEvidence && !subtopicHit && keywordHits.size < 2",repository)
        self.assertIn("requireSubtopicEvidence = true",activity)

    def test_no_duplicate_topic_keys(self):
        keys=[(r["exam"],r["group_id"],r["topic"],r["subtopic"]) for r in self.rows]
        self.assertEqual(len(keys),len(set(keys)))
if __name__=="__main__": unittest.main()
