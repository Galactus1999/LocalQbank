#!/usr/bin/env python3
"""Verified runner for the source-controlled Phase 766 overlay payload."""
from pathlib import Path
import base64
import gzip
import hashlib
import sys

PAYLOAD = Path(__file__).with_suffix(".py.gz.b64")
EXPECTED_SOURCE_SHA256 = "8b587c81abf243fd4352216fe4270b6f78c28767d01672e48a2a8112e5d4589a"

try:
    compressed = base64.b64decode(PAYLOAD.read_bytes(), validate=True)
    source = gzip.decompress(compressed)
except Exception as error:
    raise SystemExit(f"Phase 766 overlay payload is unreadable: {error}")

actual = hashlib.sha256(source).hexdigest()
if actual != EXPECTED_SOURCE_SHA256:
    raise SystemExit(f"Phase 766 overlay source checksum mismatch: {actual}")

scope = {"__name__": "__main__", "__file__": __file__}
exec(compile(source, f"{__file__}<verified-payload>", "exec"), scope)

# The source overlay's metadata error migration and its executor-rejection cleanup
# are separate transformations. Normalize the rejection branches in the same pass
# so the overlay is idempotent on the first application, not only the second.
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
