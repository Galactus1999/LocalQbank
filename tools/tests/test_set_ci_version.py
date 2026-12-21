#!/usr/bin/env python3
import tempfile, unittest
from pathlib import Path
from tools.ci.set_ci_version import patch_version

class SetCiVersionTests(unittest.TestCase):
    def project(self, code=842):
        root=Path(tempfile.mkdtemp()); app=root/"app"; app.mkdir()
        (app/"build.gradle.kts").write_text(
            'android { defaultConfig { applicationId = "com.localqbank.library"\n'
            f'        versionCode = {code}\n        versionName = "8.3.756"\n    }} }}\n',
            encoding="utf-8")
        return root
    def test_sets_run_number_and_is_idempotent(self):
        root=self.project()
        self.assertEqual((842,2547),patch_version(root,2547))
        self.assertEqual((2547,2547),patch_version(root,2547))
    def test_refuses_source_code_above_run_number(self):
        with self.assertRaisesRegex(ValueError,"refusing to create a downgrade"):
            patch_version(self.project(3000),2547)
    def test_refuses_non_rovex_project(self):
        root=self.project(); p=root/"app/build.gradle.kts"
        p.write_text(p.read_text().replace("com.localqbank.library","example.other"))
        with self.assertRaisesRegex(ValueError,"non-Rovex"): patch_version(root,2547)
    def test_refuses_duplicate_version_code(self):
        root=self.project(); p=root/"app/build.gradle.kts"
        p.write_text(p.read_text()+"defaultConfig { versionCode = 843 }\n")
        with self.assertRaisesRegex(ValueError,"exactly one"): patch_version(root,2547)

if __name__=="__main__": unittest.main()
