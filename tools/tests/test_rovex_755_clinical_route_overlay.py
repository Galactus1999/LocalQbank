import importlib.util
import os
from pathlib import Path
import tempfile
import unittest
import csv

ROOT = Path(__file__).resolve().parents[2]
OVERLAY = ROOT / ".github/ci/rovex_755_clinical_route_overlay.py"
SPEC = importlib.util.spec_from_file_location("rovex_755_clinical_route_overlay", OVERLAY)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class ClinicalRouteOverlayTest(unittest.TestCase):
    def test_selected_source_is_idempotent_and_preserves_canonical_identity(self):
        project = Path(os.environ.get("ADAPTIVE_PROJECT", ""))
        self.assertTrue(project.is_dir(), "ADAPTIVE_PROJECT must point to the discovered source root")
        paths = [
            "app/build.gradle.kts",
            "app/src/main/assets/medical_taxonomy.tsv",
            "app/src/main/java/com/localqbank/library/MedicalTaxonomyModels.kt",
            "app/src/main/java/com/localqbank/library/MedicalTaxonomyRepository.kt",
            "app/src/main/java/com/localqbank/library/ExamQBankDistributionActivity.kt",
            "app/src/test/java/com/localqbank/library/RovexPhase22HomeAndStudyToolsContractTest.kt",
        ]
        before = {name: (project / name).read_bytes() for name in paths}
        MODULE.patch(project)
        after = {name: (project / name).read_bytes() for name in paths}
        MODULE.patch(project)
        after_second = {name: (project / name).read_bytes() for name in paths}
        self.assertEqual(after, after_second, "overlay must be idempotent after reconciling downstream source")
        MODULE.validate(project)
        with (project / paths[1]).open(encoding="utf-8", newline="") as handle:
            rows = list(csv.DictReader(handle, delimiter="\t"))
        self.assertGreater(len(rows), 0)
        self.assertEqual(len(rows), len({row["concept_id"] for row in rows}))

    def test_phase22_version_contract_tracks_the_incremented_app_version(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            version_test = root / "app/src/test/java/com/localqbank/library/RovexPhase22HomeAndStudyToolsContractTest.kt"
            version_test.parent.mkdir(parents=True)
            version_test.write_text(
                r'''assertTrue(gradle.contains("versionCode = 829"))
assertTrue(gradle.contains("versionName = \"8.3.743\""))
''',
                encoding="utf-8",
            )
            MODULE.update_phase22_version_contract(root)
            updated = version_test.read_text(encoding="utf-8")
            self.assertIn("versionCode = 830", updated)
            self.assertIn(r'versionName = \"8.3.744\"', updated)
            self.assertNotIn("versionCode = 829", updated)
            self.assertNotIn(r'versionName = \"8.3.743\"', updated)
            MODULE.update_phase22_version_contract(root)
            self.assertEqual(updated, version_test.read_text(encoding="utf-8"))

    def test_phase22_version_contract_rejects_an_unrecognized_baseline(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            version_test = root / "app/src/test/java/com/localqbank/library/RovexPhase22HomeAndStudyToolsContractTest.kt"
            version_test.parent.mkdir(parents=True)
            version_test.write_text('assertTrue(gradle.contains("versionCode = 700"))', encoding="utf-8")
            with self.assertRaises(SystemExit):
                MODULE.update_phase22_version_contract(root)

    def test_downstream_archive_version_contract_preserves_minimum_version_floor(self):
        source = r'''assertTrue(versionCode >= 842)
assertTrue(gradle.contains("versionName = \\"8.3.760\\""))
'''
        once = MODULE.synchronize_phase22_version_contract(source, "2911", "8.3.761")
        twice = MODULE.synchronize_phase22_version_contract(once, "2911", "8.3.761")
        self.assertEqual(once, twice)
        self.assertIn("versionCode >= 842", once)
        self.assertIn("8.3.761", once)
        self.assertNotIn("8.3.760", once)

    def test_selected_version_below_phase22_floor_fails_closed(self):
        source = r'''assertTrue(versionCode >= 842)
assertTrue(gradle.contains("versionName = \\"8.3.760\\""))
'''
        with self.assertRaises(SystemExit):
            MODULE.synchronize_phase22_version_contract(source, "841", "8.3.761")

    def test_exact_version_contract_is_updated_for_legacy_baseline(self):
        source = r'''assertTrue(gradle.contains("versionCode = 829"))
assertTrue(gradle.contains("versionName = \\"8.3.743\\""))
'''
        updated = MODULE.synchronize_phase22_version_contract(source, "830", "8.3.744")
        self.assertIn("versionCode = 830", updated)
        self.assertIn("8.3.744", updated)
        self.assertNotIn("versionCode = 829", updated)

    def test_unrecognized_phase22_version_assertion_fails_closed(self):
        with self.assertRaises(SystemExit):
            MODULE.synchronize_phase22_version_contract('assertTrue(gradle.contains("unrelated"))', "847", "8.3.761")

    def test_wrong_version_fails_closed(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            gradle = root / "app/build.gradle.kts"
            gradle.parent.mkdir(parents=True)
            gradle.write_text('android { defaultConfig { applicationId = "com.localqbank.library"; versionCode = 835; versionName = "8.3.749" } }')
            with self.assertRaises(SystemExit):
                MODULE.patch(root)


if __name__ == "__main__":
    unittest.main(verbosity=2)
