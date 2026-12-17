#!/usr/bin/env python3
from pathlib import Path
import base64, gzip, sys
root = Path(__file__).resolve().parents[2]
payload = root / ".github/ci/payloads/phase29_minicpm_runtime_overlay.py.gz.b64"
source = gzip.decompress(base64.b64decode(payload.read_text(encoding="ascii").strip()))
exec(compile(source.decode("utf-8"), str(payload), "exec"), {"__name__": "__main__", "__file__": str(payload)})
