#!/usr/bin/env python3
"""Verified loader for the source-controlled Phase 766 overlay payload."""
from pathlib import Path
import base64
import gzip
import hashlib
import sys

PAYLOAD = Path(__file__).with_suffix(".py.gz.b64")
EXPECTED_SOURCE_SHA256 = "22fa49b4dd2795ea0e0e598381760ca8f978a1b62656ea01caffd7b3b6278339"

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
