#!/usr/bin/env python3
"""Verified runner for the chunked, source-controlled Phase 766 overlay payload."""
from pathlib import Path
import base64
import gzip
import hashlib
import sys

BASE = Path(__file__).with_suffix(".py.gz.b64")
PARTS = [
    BASE.with_name(BASE.name + ".part1"),
    BASE.with_name(BASE.name + ".part2"),
    BASE.with_name(BASE.name + ".part3a"),
    BASE.with_name(BASE.name + ".part3b1a"),
    BASE.with_name(BASE.name + ".part3b1b"),
    BASE.with_name(BASE.name + ".part3b2"),
]
EXPECTED_SOURCE_SHA256 = "0e764348cb24cd5d11d062a97c4347d90a2665e02d7d08ddd4ef0bcdbb57c12e"

try:
    encoded = b"".join(part.read_bytes().strip() for part in PARTS)
    compressed = base64.b64decode(encoded, validate=True)
    source = gzip.decompress(compressed)
except Exception as error:
    raise SystemExit(f"Phase 766 overlay payload is unreadable: {error}")

actual = hashlib.sha256(source).hexdigest()
if actual != EXPECTED_SOURCE_SHA256:
    raise SystemExit(f"Phase 766 overlay source checksum mismatch: {actual}")

scope = {"__name__": "__main__", "__file__": __file__}
exec(compile(source, f"{__file__}<verified-payload>", "exec"), scope)

# Normalize the QBank executor-rejection branches in the same pass. This is
# deliberately retained as a final guard for any older payload revisions.
target = Path(sys.argv[1])
engine = target / "app/src/main/java/com/localqbank/library/QBankLoadingEngine.kt"
lines = engine.read_text(encoding="utf-8").splitlines(keepends=True)
normalized = []
skip_rethrow = False
for line in lines:
    if skip_rethrow and line.strip() == "throw error":
        skip_rethrow = False
        continue
    skip_rethrow = (
        "finishCallbacks(metadataInFlight, key, batch, SectionMetadata(" in line
        or "finishCallbacks(bundleInFlight, key, batch, SectionBundle(" in line
    )
    normalized.append(line)
updated = "".join(normalized)
if updated != "".join(lines):
    engine.write_text(updated, encoding="utf-8")
