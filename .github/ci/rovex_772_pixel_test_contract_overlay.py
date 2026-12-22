#!/usr/bin/env python3
"""Phase 772: reconcile stale Pixel regression assertions with the mainline cyan/violet/lime palette."""
from pathlib import Path
import sys

TEST = Path("app/src/test/java/com/localqbank/library")

def patch(root: Path) -> None:
    root = root.resolve()
    cube_path = root / TEST / "RovexGonePixelCubeThemeRegressionTest.kt"
    cube = cube_path.read_text(encoding="utf-8")
    old = 'listOf("Color.rgb(255,23,23)", "Color.rgb(255,233,0)", "Color.rgb(255,104,0)", "Color.rgb(0,191,255)")'
    new = 'listOf("Color.rgb(0,217,245)", "Color.rgb(190,107,255)", "Color.rgb(125,255,101)", "Color.rgb(166,247,255)")'
    if new not in cube:
        if cube.count(old) != 1:
            raise SystemExit(f"FATAL Phase 772 stale Pixel test anchor mismatch: {cube.count(old)}")
        cube_path.write_text(cube.replace(old, new, 1), encoding="utf-8")
        cube = cube.replace(old, new, 1)

    profile = (root / TEST / "RovexThemeProfileTest.kt").read_text(encoding="utf-8")
    expressive = (root / TEST / "RovexPixelExpressiveUiRegressionSourceTest.kt").read_text(encoding="utf-8")
    surfaces = (root / "app/src/main/java/com/localqbank/library/RovexVisualSurfaceStyle.kt").read_text(encoding="utf-8")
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
    for token in ("Color.rgb(0,217,245)", "Color.rgb(190,107,255)", "Color.rgb(125,255,101)"):
        if token not in surfaces:
            missing.append("runtime palette source: " + token)
    if missing:
        raise SystemExit("FATAL Phase 772 mainline Pixel contract mismatch: " + ", ".join(missing))
    print("PASS Phase 772: cyan/violet/electric-lime Pixel regression contracts verified.")

if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: phase772 <project-root>")
    patch(Path(sys.argv[1]))
