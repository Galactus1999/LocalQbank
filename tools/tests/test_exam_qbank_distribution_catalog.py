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
    def test_normalized_schema_and_exact_group_topic_foreign_keys(self):
        group_fields={"exam","group_id","group_name","feeder_specialty","super_specialty_courses"}
        topic_fields={"exam","group_id","topic","subtopic","keywords"}
        self.assertTrue(group_fields.issubset(self.groups[0].keys()))
        self.assertTrue(topic_fields.issubset(self.rows[0].keys()))
        group_keys={(r["exam"],r["group_id"]) for r in self.groups}
        topic_group_keys={(r["exam"],r["group_id"]) for r in self.rows}
        self.assertEqual(len(group_keys),len(self.groups))
        self.assertEqual(group_keys,topic_group_keys)
        for row in self.groups:
            for key, value in row.items():
                if key == "super_specialty_courses" and row["exam"] in {"NEET_PG", "INI_CET"}:
                    continue  # MBBS subject lanes do not represent super-specialty courses.
                self.assertTrue(value.strip())
        for row in self.rows:
            for value in row.values(): self.assertTrue(value.strip())
    def test_mbbs_tracks_have_all_nineteen_subjects_and_expanded_topic_tree(self):
        expected = {
            "anatomy", "physiology", "biochemistry", "pathology", "pharmacology",
            "microbiology", "forensic_medicine", "community_medicine", "medicine",
            "paediatrics", "dermatology", "psychiatry", "surgery", "orthopaedics",
            "ent", "ophthalmology", "obgyn", "anaesthesia", "radiodiagnosis",
        }
        for exam in ("NEET_PG", "INI_CET"):
            groups = {r["group_id"] for r in self.groups if r["exam"] == exam}
            self.assertEqual(expected, groups)
            rows = [r for r in self.rows if r["exam"] == exam]
            self.assertEqual(228, len(rows))
            self.assertEqual(19, len({r["group_id"] for r in rows}))
            for group_id in expected:
                group_rows = [r for r in rows if r["group_id"] == group_id]
                self.assertEqual(4, len({r["topic"] for r in group_rows}), group_id)
                self.assertEqual(12, len(group_rows), group_id)
        pg = {(r["group_id"], r["topic"], r["subtopic"]) for r in self.rows if r["exam"] == "NEET_PG"}
        inicet = {(r["group_id"], r["topic"], r["subtopic"]) for r in self.rows if r["exam"] == "INI_CET"}
        self.assertEqual(pg, inicet)

    def test_neet_ss_has_exactly_fifteen_official_groups(self):
        groups={r["group_id"] for r in self.groups if r["exam"]=="NEET_SS"}
        self.assertEqual(15,len(groups)); self.assertIn("critical_care",groups); self.assertIn("medical_oncology",groups)
        self.assertEqual(13,len(groups-{ "critical_care", "medical_oncology" }))
        self.assertEqual(149,sum(r["exam"]=="NEET_SS" for r in self.rows))
    def test_every_neet_ss_group_has_topic_coverage(self):
        for group in {r["group_id"] for r in self.groups if r["exam"]=="NEET_SS"}:
            nodes={(r["topic"],r["subtopic"]) for r in self.rows if r["exam"]=="NEET_SS" and r["group_id"]==group}
            self.assertGreaterEqual(len(nodes),4,group)
    def test_neet_ss_special_groups_and_multi_feeder_policy(self):
        critical=next(r for r in self.groups if r["exam"]=="NEET_SS" and r["group_id"]=="critical_care")
        medical=next(r for r in self.groups if r["exam"]=="NEET_SS" and r["group_id"]=="medical")
        ent=next(r for r in self.groups if r["exam"]=="NEET_SS" and r["group_id"]=="ent")
        self.assertEqual(
            {
                "MD/DNB General Medicine",
                "MD/DNB Paediatrics",
                "MD/DNB Respiratory Medicine",
                "MD/DNB Anaesthesiology",
                "MD/DNB Emergency Medicine",
            },
            {value.strip() for value in critical["feeder_specialty"].split(";")},
        )
        self.assertIn("Endocrinology",medical["super_specialty_courses"])
        self.assertIn("Head & Neck Surgery",ent["super_specialty_courses"])
    def test_ini_ss_has_fifty_one_course_family_buckets(self):
        groups=[r for r in self.groups if r["exam"]=="INI_SS"]
        self.assertEqual(51,len(groups))
        self.assertTrue(all("session-specific" in r["feeder_specialty"].lower() for r in groups))
        self.assertTrue(any("DM Cardiology" in r["super_specialty_courses"] for r in groups))
        self.assertTrue(any("MCh Neurosurgery" in r["super_specialty_courses"] for r in groups))
        self.assertEqual(283,sum(r["exam"]=="INI_SS" for r in self.rows))
        courses={course.strip() for row in groups for course in row["super_specialty_courses"].split(";") if course.strip()}
        self.assertEqual(84,len(courses))
    def test_every_ini_course_group_has_at_least_three_nodes(self):
        for group in {r["group_id"] for r in self.groups if r["exam"]=="INI_SS"}:
            nodes={(r["topic"],r["subtopic"]) for r in self.rows if r["exam"]=="INI_SS" and r["group_id"]==group}
            self.assertGreaterEqual(len(nodes),3,group)
    def test_mbbs_runtime_uses_original_taxonomy_and_ss_uses_exam_classifier(self):
        repository=(JAVA / "ExamQBankDistributionRepository.kt").read_text(encoding="utf-8")
        engine=(JAVA / "ExamQBankClassificationEngine.kt").read_text(encoding="utf-8")
        activity=(JAVA / "ExamQBankDistributionActivity.kt").read_text(encoding="utf-8")
        self.assertIn("ExamQBankClassificationEngine(groupsByExam)", repository)
        self.assertIn("fun classifyGroup(exam: QBankExamTrack, text: String)", repository)
        self.assertIn("MedicalTaxonomyRepository.get(applicationContext)", activity)
        self.assertIn("taxonomy.classify(metadata, 1).firstOrNull()?.node?.subject", activity)
        self.assertIn("resolveSubjectOnlyMbbsSubject(taxonomy.subjects(), metadata)", activity)
        self.assertIn("internal fun resolveSubjectOnlyMbbsSubject(subjects: List<String>, metadata: String)", activity)
        self.assertIn('listOf("FMT", "forensic medicine")', activity)
        self.assertIn('listOf("PSM", "preventive and social medicine", "public health")', activity)
        self.assertIn("ranked.getOrNull(1)?.second == winner.second", activity)
        self.assertIn("taxonomy.subjects().map { subject ->", activity)
        self.assertIn("taxonomy.nodesForSubject(subject)", activity)
        self.assertIn("MedicalTaxonomyRepository.get(applicationContext).classify(text, 5)", activity)
        self.assertIn("catalog.classifyGroup(active, metadata)", activity)  # SS lanes only
        self.assertIn("catalog.groups(active).map { group ->", activity)
        self.assertIn("ROVEX_M19_SUBJECT_RUNTIME_DISTRIBUTOR_V1", activity)
        overlay=(ROOT / ".github/ci/rovex_775_qbank_pixel10_distribution_overlay.py").read_text(encoding="utf-8")
        self.assertIn('if "ROVEX_M19_SUBJECT_RUNTIME_DISTRIBUTOR_V1" not in activity_text:', overlay)
        self.assertNotIn("catalog.classifyGroup(active, metadata)?.group?.id?.let { it to row }", activity)
        runtime_test=(ROOT / "app/src/test/java/com/localqbank/library/ExamQBankMbbsDistributionRuntimeTest.kt").read_text(encoding="utf-8")
        self.assertIn("everyMbbsSubjectCanClassifyARepresentativeImportedSetAndItsChildren", runtime_test)
        phase24=(ROOT / ".github/ci/rovex_phase24_minicpm_qbank_audit_overlay.py").read_text(encoding="utf-8")
        self.assertIn("if (ranked.isEmpty())", phase24)
        self.assertIn("taxonomy.subjects().mapNotNull { subject ->", phase24)
        self.assertIn("topicMatches[row.testId] = emptySet()", phase24)
        self.assertIn("subtopicTopics[row.testId] = emptyList()", phase24)
        self.assertIn("iniCetRadiodiagnosisRetainsItsIntentionalEmptyFifthColumn", runtime_test)
        self.assertIn("fun classifyGroup(exam: QBankExamTrack, text: String)", engine)
        for exam in ("NEET_PG", "INI_CET"):
            for row in (r for r in self.rows if r["exam"] == exam):
                terms = [term for term in row["keywords"].split("|") if term]
                self.assertGreaterEqual(len(terms), 2)
                self.assertFalse(any(term in {"and", "the", "for", "with", "from", "into", "of", "in", "on", "to"} for term in terms))

    def test_ini_cet_trailing_empty_course_field_is_not_dropped(self):
        repository=(JAVA / "ExamQBankDistributionRepository.kt").read_text(encoding="utf-8")
        self.assertEqual(2, repository.count("line.split('\\t', limit = 5)"))
        overlay=(ROOT / ".github/ci/rovex_746_exam_distribution_overlay.py").read_text(encoding="utf-8")
        self.assertIn("ExamQBankMbbsDistributionRuntimeTest.kt", overlay)
        self.assertIn("groupMetadata.size == 104", repository)
        self.assertIn("topics.size == 888", repository)
        radiology=next(r for r in self.groups if r["exam"]=="INI_CET" and r["group_id"]=="radiodiagnosis")
        self.assertEqual("", radiology["super_specialty_courses"])
        self.assertEqual(12, sum(r["exam"]=="INI_CET" and r["group_id"]=="radiodiagnosis" for r in self.rows))

    def test_subtopic_matching_requires_specific_evidence(self):
        engine=(JAVA / "ExamQBankClassificationEngine.kt").read_text(encoding="utf-8")
        activity=(JAVA / "ExamQBankDistributionActivity.kt").read_text(encoding="utf-8")
        self.assertIn("requireSubtopicEvidence && !subtopicHit && !enoughKeywordEvidence",engine)
        self.assertIn("requireSubtopicEvidence = true, groupId = bucket.id",activity)
        self.assertIn("if ((active == QBankExamTrack.NEET_SS || active == QBankExamTrack.INI_SS) && selectedTopic != null)",activity)
        self.assertIn(".classify(active, text, 5, groupId = bucket.id)",activity)

    def test_cursor_parser_does_not_confuse_legacy_timestamp_with_source_id(self):
        overlay=(ROOT / ".github/ci/rovex_746_exam_distribution_overlay.py").read_text(encoding="utf-8")
        self.assertIn("parts.size == 4 &&",overlay)
        self.assertIn("parts[3].toLongOrNull() != null",overlay)
        self.assertIn("parts[1].toIntOrNull() != null",overlay)
        self.assertIn("return testOwnerSourceId?.let { it == sourceId } ?: (explicitSourceId == sourceId)",overlay)
        self.assertIn('sourceId, progressMeta("last_resume_global").orEmpty()',overlay)

    def test_no_duplicate_topic_keys(self):
        keys=[(r["exam"],r["group_id"],r["topic"],r["subtopic"]) for r in self.rows]
        self.assertEqual(len(keys),len(set(keys)))
if __name__=="__main__": unittest.main()
