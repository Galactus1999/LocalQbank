#!/usr/bin/env python3
from pathlib import Path
import base64, gzip, sys
root = Path(__file__).resolve().parents[2]
payload = root / ".github/ci/payloads/phase29_minicpm_runtime_overlay.py.gz.b64"
source = gzip.decompress(base64.b64decode(payload.read_text(encoding="ascii").strip()))
decoded = source.decode("utf-8")
for index, line in enumerate(decoded.splitlines()):
    if "use current LiteRT-LM streaming API" in line:
        lines = decoded.splitlines()
        start = max(0, index - 12)
        end = min(len(lines), index + 9)
        print("[phase29-debug] streaming API anchor context:")
        for line_number in range(start, end):
            print(f"[phase29-debug] {line_number + 1}: {lines[line_number]}")
exec(compile(decoded, str(payload), "exec"), {"__name__": "__main__", "__file__": str(payload)})
