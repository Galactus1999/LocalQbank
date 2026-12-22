#!/usr/bin/env python3
"""Fixture and idempotence test for Phase 772 cyan/violet/lime Pixel contracts."""
from pathlib import Path
import importlib.util
import tempfile

SCRIPT = Path(__file__).resolve().parents[2] / ".github/ci/rovex_772_pixel_test_contract_overlay.py"
spec = importlib.util.spec_from_file_location("phase772", SCRIPT)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

def put(root, relative, content):
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")

def main():
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        put(root, "app/src/test/java/com/localqbank/library/RovexGonePixelCubeThemeRegressionTest.kt",
            'listOf("Color.rgb(255,23,23)", "Color.rgb(255,233,0)", "Color.rgb(255,104,0)", "Color.rgb(0,191,255)")')
        put(root, "app/src/test/java/com/localqbank/library/RovexThemeProfileTest.kt",
            'assertEquals(0xFF00697D.toInt(), pixel.primary)\nassertEquals(0xFF7441C2.toInt(), pixel.secondary)')
        put(root, "app/src/test/java/com/localqbank/library/RovexPixelExpressiveUiRegressionSourceTest.kt",
            'primary = rgb(0,217,245) secondary = rgb(190,107,255) tertiary = rgb(125,255,101)')
        put(root, "app/src/main/java/com/localqbank/library/RovexVisualSurfaceStyle.kt",
            'val pixelAccentPalette = intArrayOf(Color.rgb(0,217,245),Color.rgb(190,107,255),Color.rgb(125,255,101))')
        module.patch(root)
        first = {str(p.relative_to(root)): p.read_bytes() for p in root.rglob("*") if p.is_file()}
        module.patch(root)
        second = {str(p.relative_to(root)): p.read_bytes() for p in root.rglob("*") if p.is_file()}
        assert first == second, "Phase 772 must be idempotent"
        cube = (root / "app/src/test/java/com/localqbank/library/RovexGonePixelCubeThemeRegressionTest.kt").read_text()
        assert "Color.rgb(255,23,23)" not in cube
        assert "Color.rgb(0,217,245)" in cube
    print("PASS Phase 772 cyan/violet/lime fixture and idempotence")

if __name__ == "__main__":
    main()
