#!/usr/bin/env python3
"""Build a versioned MBBS-to-MeSH entry-term crosswalk from official NLM XML.

This is a build-time/offline-data preparation tool. The Android app never downloads MeSH.
It imports only descriptors explicitly mapped by the reviewed subject crosswalk; it does not
blindly assign the full MeSH thesaurus to an MBBS department.
"""
from __future__ import annotations
import argparse
import csv
import gzip
import hashlib
import json
import re
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path

EXPECTED_SUBJECTS = {
    "anatomy", "physiology", "biochemistry", "pathology", "pharmacology",
    "microbiology", "forensic_medicine", "community_medicine", "medicine",
    "paediatrics", "dermatology", "psychiatry", "surgery", "orthopaedics",
    "ent", "ophthalmology", "obgyn", "anaesthesia", "radiodiagnosis",
}
SOURCE_URL = "https://nlmpubs.nlm.nih.gov/projects/mesh/MESH_FILES/xmlmesh/desc{year}.gz"
ATTRIBUTION = "Medical Subject Headings (MeSH), U.S. National Library of Medicine (NLM)."

def local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]

def first_text(parent: ET.Element, wanted: str) -> str:
    for node in parent.iter():
        if local(node.tag) == wanted and node.text and node.text.strip():
            return node.text.strip()
    return ""

def descriptor_label(record: ET.Element) -> str:
    for node in record.iter():
        if local(node.tag) == "DescriptorName":
            for child in node:
                if local(child.tag) == "String" and child.text and child.text.strip():
                    return child.text.strip()
    return ""

def descriptor_terms(record: ET.Element) -> set[str]:
    terms = set()
    preferred = descriptor_label(record)
    if preferred:
        terms.add(preferred)
    for concept in record.iter():
        if local(concept.tag) != "Concept":
            continue
        # Term elements are nested below Concept/TermList, not direct Concept children.
        for term in concept.iter():
            if local(term.tag) != "Term":
                continue
            for value in term:
                if local(value.tag) == "String" and value.text and value.text.strip():
                    terms.add(value.text.strip())
    return terms

def read_crosswalk(path: Path):
    mapping = defaultdict(list)
    with path.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle, delimiter="\t"))
    if not rows:
        raise SystemExit("MeSH subject crosswalk is empty")
    for row in rows:
        subject = row["subject"].strip()
        label = row["mesh_descriptor"].strip()
        weight = int(row["weight"])
        if subject not in EXPECTED_SUBJECTS or not label or not 1 <= weight <= 120:
            raise SystemExit(f"Invalid MeSH crosswalk row: {row}")
        mapping[normalize(label)].append((subject, weight, label))
    if set(subject for values in mapping.values() for subject, _, _ in values) != EXPECTED_SUBJECTS:
        raise SystemExit("MeSH crosswalk must seed all 19 MBBS subjects")
    return mapping

def read_base(path: Path | None):
    rows = {}
    if path is None:
        return rows
    with path.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle, delimiter="\t"):
            subject = row["subject"].strip()
            term = normalize(row["term"])
            weight = int(row["weight"])
            if subject not in EXPECTED_SUBJECTS or len(term) < 2 or not 1 <= weight <= 120:
                raise SystemExit(f"Invalid base vocabulary row: {row}")
            key = (subject, term)
            rows[key] = max(rows.get(key, 0), weight)
    return rows

def normalize(value: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9]+", " ", value.casefold())).strip()

def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()

def parse_mesh(path: Path, year: int, crosswalk, base_rows):
    opener = gzip.open if path.suffix == ".gz" else open
    matched = defaultdict(set)
    descriptor_ids = defaultdict(set)
    descriptor_count = 0
    with opener(path, "rb") as stream:
        for _, record in ET.iterparse(stream, events=("end",)):
            if local(record.tag) != "DescriptorRecord":
                continue
            descriptor_count += 1
            label = descriptor_label(record)
            mapped = crosswalk.get(normalize(label))
            if mapped:
                uid = first_text(record, "DescriptorUI")
                for subject, weight, seed_label in mapped:
                    descriptor_ids[subject].add(uid)
                    for term in descriptor_terms(record):
                        clean = term.strip()
                        key = (subject, normalize(clean))
                        if len(key[1]) >= 2:
                            matched[subject].add((clean, weight))
                            base_rows[key] = max(base_rows.get(key, 0), weight)
            record.clear()
    missing_subjects = EXPECTED_SUBJECTS - set(descriptor_ids)
    if missing_subjects:
        raise SystemExit("No imported MeSH descriptor matched these MBBS subjects: " + ", ".join(sorted(missing_subjects)))
    return descriptor_count, descriptor_ids, matched

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mesh-xml", type=Path, required=True, help="NLM desc2027.xml or desc2027.gz")
    parser.add_argument("--crosswalk", type=Path, default=Path(__file__).with_name("mesh_subject_seed_crosswalk.tsv"))
    parser.add_argument("--base", type=Path, help="Existing curated subject vocabulary TSV")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--year", type=int, default=2027)
    args = parser.parse_args()
    if args.year < 2000 or args.year > 2100:
        parser.error("--year must be a valid four-digit MeSH production year")
    if not args.mesh_xml.is_file():
        parser.error(f"MeSH XML input does not exist: {args.mesh_xml}")
    crosswalk = read_crosswalk(args.crosswalk)
    base_rows = read_base(args.base)
    descriptor_count, descriptor_ids, matched = parse_mesh(args.mesh_xml, args.year, crosswalk, base_rows)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, delimiter="\t", lineterminator="\n")
        writer.writerow(("subject", "term", "weight"))
        for (subject, term), weight in sorted(base_rows.items()):
            writer.writerow((subject, term, weight))
    manifest = {
        "source": ATTRIBUTION,
        "source_url": SOURCE_URL.format(year=args.year),
        "mesh_release_year": args.year,
        "input_filename": args.mesh_xml.name,
        "input_bytes": args.mesh_xml.stat().st_size,
        "input_sha256": sha256_file(args.mesh_xml),
        "crosswalk_filename": args.crosswalk.name,
        "crosswalk_sha256": sha256_file(args.crosswalk),
        "base_filename": args.base.name if args.base else None,
        "base_sha256": sha256_file(args.base) if args.base else None,
        "descriptor_records_scanned": descriptor_count,
        "mapped_descriptor_ids": {key: sorted(value) for key, value in sorted(descriptor_ids.items())},
        "mapped_descriptor_count": sum(len(value) for value in descriptor_ids.values()),
        "generated_term_count": len(base_rows),
        "subject_count": len({subject for subject, _ in base_rows}),
        "license_notice": "NLM asks redistributors to acknowledge NLM clearly and identify the MeSH version or maintain current data.",
    }
    args.manifest.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"PASS: MeSH {args.year}: scanned {descriptor_count} descriptors; mapped {manifest['mapped_descriptor_count']} descriptor IDs; emitted {len(base_rows)} terms.")
    if manifest["subject_count"] != 19:
        raise SystemExit("MeSH import did not cover all 19 MBBS subjects")

if __name__ == "__main__":
    main()
