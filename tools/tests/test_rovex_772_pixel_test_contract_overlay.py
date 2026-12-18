#!/usr/bin/env python3
"""Fixture and idempotence test for Phase 772 Pixel regression-contract repair."""
from pathlib import Path
import importlib.util
import tempfile

SCRIPT = Path(__file__).resolve().parents[2] / '.github/ci/rovex_772_pixel_test_contract_overlay.py'
spec = importlib.util.spec_from_file_location('phase772', SCRIPT)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

def put(root, relative, content):
    p = root / relative
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding='utf-8')

def main():
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        put(root, 'app/src/test/java/com/localqbank/library/RovexGonePixelCubeThemeRegressionTest.kt',
            '        val s=source("RovexVisualSurfaceStyle.kt").substringAfter("val pixelAccents").substringBefore("val accents")\n        listOf("Color.rgb(0,217,245)", "Color.rgb(190,107,255)", "Color.rgb(125,255,101)", "Color.rgb(166,247,255)").forEach { assertTrue(s.contains(it)) }')
        put(root, 'app/src/test/java/com/localqbank/library/RovexThemeProfileTest.kt',
            '        assertEquals(0xFFFF263A.toInt(), pixel.primary)\n        assertEquals(0xFFFF263A.toInt(), pixel.secondary)')
        module.patch(root)
        first = {str(p.relative_to(root)): p.read_bytes() for p in root.rglob('*') if p.is_file()}
        module.patch(root)
        second = {str(p.relative_to(root)): p.read_bytes() for p in root.rglob('*') if p.is_file()}
        assert first == second, 'Phase 772 must be idempotent'
        cube = (root/'app/src/test/java/com/localqbank/library/RovexGonePixelCubeThemeRegressionTest.kt').read_text()
        profile = (root/'app/src/test/java/com/localqbank/library/RovexThemeProfileTest.kt').read_text()
        assert 'return Color.rgb(255,38,58)' in cube and 'assertFalse(s.contains(it))' in cube
        assert '0xFFC4001E.toInt()' in profile
    print('PASS Phase 772 fixture and idempotence')

if __name__ == '__main__':
    main()
