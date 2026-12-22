#!/usr/bin/env python3
"""Phase 772: keep Pixel regression contracts aligned with the mainline cyan/violet/lime palette."""
from pathlib import Path
import sys

TEST = Path("app/src/test/java/com/localqbank/library")

def patch(root: Path) -> None:
    root = root.resolve()
    cube = (root / TEST / "RovexGonePixelCubeThemeRegressionTest.kt").read_text(encoding="utf-8")
    profile = (root / TEST / "RovexThemeProfileTest.kt").read_text(encoding="utf-8")
    expressive = (root / TEST / "RovexPixelExpressiveUiRegressionSourceTest.kt").read_text(encoding="utf-8")
    required = {
        "cube cyan accent": "Color.rgb(0,217,245)",
        "cube violet accent": "Color.rgb(190,107,255)",
        "cube electric-lime accent": "Color.rgb(125,255,101)",
    }
    missing = [label for label, token in required.items() if token not in cube]
    if "0xFF00697D.toInt(), pixel.primary" not in profile or "0xFF7441C2.toInt(), pixel.secondary" not in profile:
        missing.append("theme-profile cyan/violet accent assertions")
    for token in ("primary = rgb(0,217,245)", "secondary = rgb(190,107,255)", "tertiary = rgb(125,255,101)"):
        if token not in expressive:
            missing.append("expressive source assertion: " + token)
    if missing:
        raise SystemExit("FATAL Phase 772 mainline Pixel contract mismatch: " + ", ".join(missing))
    print("PASS Phase 772: cyan/violet/electric-lime Pixel regression contracts verified.")

if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: phase772 <project-root>")
    patch(Path(sys.argv[1]))
