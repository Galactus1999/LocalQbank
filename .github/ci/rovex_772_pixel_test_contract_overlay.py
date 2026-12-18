#!/usr/bin/env python3
"""Phase 772: synchronize Pixel source contracts with the committed monochrome palette."""
from pathlib import Path
import sys

TEST = Path('app/src/test/java/com/localqbank/library')

def replace_once(path: Path, old: str, new: str, label: str) -> None:
    source = path.read_text(encoding='utf-8')
    if new in source:
        return
    if source.count(old) != 1:
        raise SystemExit(f'FATAL Phase 772 {label}: expected one anchor, found {source.count(old)}')
    path.write_text(source.replace(old, new, 1), encoding='utf-8')

def patch(root: Path) -> None:
    root = root.resolve()
    cube = root / TEST / 'RovexGonePixelCubeThemeRegressionTest.kt'
    replace_once(cube,
        '        val s=source("RovexVisualSurfaceStyle.kt").substringAfter("val pixelAccents").substringBefore("val accents")\n        listOf("Color.rgb(0,217,245)", "Color.rgb(190,107,255)", "Color.rgb(125,255,101)", "Color.rgb(166,247,255)").forEach { assertTrue(s.contains(it)) }',
        '        val s=source("RovexVisualSurfaceStyle.kt")\n        assertTrue(s.contains("if (ThemeManager.get(context) == ThemeManager.PIXEL) return Color.rgb(255,38,58)"))\n        listOf("Color.rgb(0,217,245)", "Color.rgb(190,107,255)", "Color.rgb(125,255,101)", "Color.rgb(166,247,255)").forEach { assertFalse(s.contains(it)) }',
        'monochrome Pixel panel assertion')
    profile = root / TEST / 'RovexThemeProfileTest.kt'
    replace_once(profile,
        '        assertEquals(0xFFFF263A.toInt(), pixel.primary)\n        assertEquals(0xFFFF263A.toInt(), pixel.secondary)',
        '        assertEquals(0xFFC4001E.toInt(), pixel.primary)\n        assertEquals(0xFFC4001E.toInt(), pixel.secondary)',
        'light Pixel contrast-role assertions')
    print('PASS Phase 772: Pixel tests assert monochrome panel accent and accessible light-theme crimson roles.')

if __name__ == '__main__':
    if len(sys.argv) != 2:
        raise SystemExit('usage: phase772 <project-root>')
    patch(Path(sys.argv[1]))
