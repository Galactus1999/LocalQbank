#!/usr/bin/env python3
from pathlib import Path
import importlib.util
import tempfile

ROOT = Path(__file__).resolve().parents[2]
MODULE_PATH = ROOT / "tools/medical_taxonomy/import_mesh_vocabulary.py"
spec = importlib.util.spec_from_file_location("mesh_importer", MODULE_PATH)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

def main():
    old_subjects = module.EXPECTED_SUBJECTS
    module.EXPECTED_SUBJECTS = {"ent", "medicine"}
    try:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            crosswalk = root / "crosswalk.tsv"
            crosswalk.write_text(
                "subject\tmesh_descriptor\tweight\n"
                "ent\tOtorhinolaryngologic Diseases\t95\n"
                "medicine\tCardiology\t80\n",
                encoding="utf-8"
            )
            xml = root / "desc2026.xml"
            xml.write_text("""<?xml version="1.0"?>
<DescriptorRecordSet>
 <DescriptorRecord>
  <DescriptorUI>D000001</DescriptorUI>
  <DescriptorName><String>Otorhinolaryngologic Diseases</String></DescriptorName>
  <ConceptList><Concept><TermList>
   <Term><String>Ear Nose Throat Disorders</String></Term>
   <Term><String>ENT Diseases</String></Term>
  </TermList></Concept></ConceptList>
 </DescriptorRecord>
 <DescriptorRecord>
  <DescriptorUI>D000002</DescriptorUI>
  <DescriptorName><String>Cardiology</String></DescriptorName>
  <ConceptList><Concept><TermList>
   <Term><String>Heart Diseases</String></Term>
   <Term><String>Cardiac Medicine</String></Term>
  </TermList></Concept></ConceptList>
 </DescriptorRecord>
</DescriptorRecordSet>""", encoding="utf-8")
            mapping = module.read_crosswalk(crosswalk)
            assert module.normalize("Otorhinolaryngologic-Diseases") == "otorhinolaryngologic diseases"
            assert "otorhinolaryngologic diseases" in mapping
            assert len(module.sha256_file(xml)) == 64
            rows = {}
            count, ids, matched = module.parse_mesh(xml, 2026, mapping, rows)
            assert count == 2
            assert ids["ent"] == {"D000001"}
            assert ids["medicine"] == {"D000002"}
            assert ("ent", "ear nose throat disorders") in rows
            assert ("ent", "ent diseases") in rows
            assert ("medicine", "cardiac medicine") in rows
            assert rows[("ent", "ear nose throat disorders")] == 95
            print("PASS: NLM MeSH XML parser preserves descriptor IDs and entry-term aliases.")
    finally:
        module.EXPECTED_SUBJECTS = old_subjects

if __name__ == "__main__":
    main()
