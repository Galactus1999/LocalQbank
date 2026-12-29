# MBBS terminology data

The committed runtime vocabulary is a curated, offline TSV mapped to the 19 MBBS disciplines.
Its initial terms are expanded with NMC CBME Curriculum 2024 competency language. It is not
an official NEET-PG/INI-CET chapter-weightage blueprint.

## MeSH expansion

`import_mesh_vocabulary.py` builds an expanded vocabulary from the official NLM MeSH Descriptor XML.
It uses an explicit, reviewed descriptor-to-MBBS-subject crosswalk; it does not assign every MeSH
term to a subject based on broad tree ancestry. The output is a regular three-column runtime TSV
and a manifest recording MeSH release year, descriptor identifiers, source URL and attribution.

Example:

```bash
python3 tools/medical_taxonomy/import_mesh_vocabulary.py \
  --mesh-xml /path/to/desc2026.gz \
  --base .github/ci/payloads/mbbs_subject_vocabulary.tsv \
  --output /tmp/mbbs_subject_vocabulary_mesh2026.tsv \
  --manifest /tmp/mbbs_subject_vocabulary_mesh2026.json
```

Review the generated descriptor IDs and alias collisions before replacing the runtime asset.
NLM describes MeSH entry terms as synonyms, near-synonyms and related alternate forms; they are
useful retrieval terms but are not always strict equivalents. The classifier therefore keeps
subject-level score competition and ambiguity rejection.

Source: Medical Subject Headings (MeSH), U.S. National Library of Medicine (NLM).
Release baseline: 2026. Re-run the import and update the manifest for later annual releases.
NLM requires clear source acknowledgement and either current-version maintenance or conspicuous
identification of the MeSH version distributed. NLM does not endorse Rovex.
