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
        ]
        before = {name: (project / name).read_bytes() for name in paths}
        MODULE.patch(project)
        after = {name: (project / name).read_bytes() for name in paths}
        self.assertEqual(before, after, "overlay must be idempotent on selected source")
        MODULE.validate(project)
        with (project / paths[1]).open(encoding="utf-8", newline="") as handle:
            rows = list(csv.DictReader(handle, delimiter="\t"))
        self.assertGreater(len(rows), 0)
        self.assertEqual(len(rows), len({row["concept_id"] for row in rows}))

    def test_version_name_contract_is_advanced_with_version_code(self):
        self.assertIn(r'versionName = \\"8.3.744\\"', (ROOT / ".github/ci/rovex_755_clinical_route_overlay.py").read_text())

    def test_wrong_version_fails_closed(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            gradle = root / "app/build.gradle.kts"
            gradle.parent.mkdir(parents=True)
            gradle.write_text('android { defaultConfig { applicationId = "com.localqbank.library"; versionCode = 831; versionName = "8.3.745" } }')
            with self.assertRaises(SystemExit):
                MODULE.patch(root)


if __name__ == "__main__":
    unittest.main(verbosity=2)
