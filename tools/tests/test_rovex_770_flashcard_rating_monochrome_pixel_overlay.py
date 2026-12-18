#!/usr/bin/env python3
"""Fixture test for Phase 770 SRS-control recovery and monochrome Pixel overlay."""
from pathlib import Path
import importlib.util
import json
import tempfile

SCRIPT = Path(__file__).resolve().parents[2] / ".github/ci/rovex_770_flashcard_rating_monochrome_pixel_overlay.py"
spec = importlib.util.spec_from_file_location("phase770", SCRIPT)
phase770 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(phase770)

def write(root, relative, content):
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return path

def fixture(root):
    write(root, "app/build.gradle.kts", 'versionCode = 843\nversionName = "8.3.757"\n')
    write(root, "app/src/main/java/com/localqbank/library/FlashcardStudyActivity.kt",
          'setRatingControlsEnabled(false)\n        bookmark.isEnabled=true;mark.isEnabled=true\n        updateModeLabel();savePosition()}\n')
    write(root, "app/src/main/java/com/localqbank/library/RovexPremiumPalette.kt",
          '    private fun pixel(d: Boolean) = if (!d) roles(\nOLD_PIXEL_BODY\n    private fun clinical(d: Boolean)\n')
    write(root, "app/src/main/java/com/localqbank/library/RovexVisualSurfaceStyle.kt",
          '''    fun dashboardAccent(context: Context, variant: Int): Int {
        if (ThemeManager.get(context) == ThemeManager.PIXEL) {
            val pixelAccents = intArrayOf(Color.rgb(0,217,245),Color.rgb(190,107,255),Color.rgb(125,255,101),
                Color.rgb(166,247,255))
            return pixelAccents[((variant % pixelAccents.size) + pixelAccents.size) % pixelAccents.size]
        }
    }
''')
    write(root, "app/src/main/java/com/localqbank/library/RovexThemeProfile.kt",
          "0xFFFF1717.toInt(), 0xFFFFE900.toInt()")
    asset = {"nm":"Rovex G-ONE Cube Panels","layers":[{"shapes":[{"ty":"fl","nm":n,"c":{"k":[0,0,0,1]}} for n in ("Right side fill","Top face fill","Front face fill")]}]}
    write(root, "app/src/main/res/raw/rovex_gone_cube_panels.json", json.dumps(asset))
    for name in ("RovexPhase22HomeAndStudyToolsContractTest.kt","RovexQBankExplorerAndInteractiveGraphContractTest.kt"):
        write(root, "app/src/test/java/com/localqbank/library/"+name, 'versionCode = 843\n8.3.757\n')
    write(root, "app/src/test/java/com/localqbank/library/RovexPixelExpressiveUiRegressionSourceTest.kt",
          'primary = rgb(0,105,125)\nsecondary = rgb(116,65,194)\ntertiary = rgb(83,137,38)\nbg = rgb(5,8,14)\n')
    write(root, "app/src/test/java/com/localqbank/library/RovexThemeProfileTest.kt",
          'assertEquals(0xFF00697D.toInt(), pixel.primary)\nassertEquals(0xFF7441C2.toInt(), pixel.secondary)\n')
    write(root, "app/src/test/java/com/localqbank/library/RovexGonePixelCubeThemeRegressionTest.kt",
          'listOf("rgb(0,105,125)","rgb(0,217,245)","rgb(116,65,194)","rgb(125,255,101)","rgb(31,130,75)")\n')

def main():
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        fixture(root)
        # Supply a structurally valid palette region; the production overlay replaces it.
        p = root / "app/src/main/java/com/localqbank/library/RovexPremiumPalette.kt"
        p.write_text(p.read_text().replace("OLD_PIXEL_BODY", "        primary = rgb(0,105,125)\n"), encoding="utf-8")
        phase770.patch(root)
        manifest1 = {str(p.relative_to(root)): p.read_bytes() for p in root.rglob("*") if p.is_file()}
        phase770.patch(root)
        manifest2 = {str(p.relative_to(root)): p.read_bytes() for p in root.rglob("*") if p.is_file()}
        assert manifest1 == manifest2, "Phase 770 must be idempotent"
        activity = (root/"app/src/main/java/com/localqbank/library/FlashcardStudyActivity.kt").read_text()
        assert "setRatingControlsEnabled(true)" in activity
        assert 'versionCode = 844' in (root/"app/build.gradle.kts").read_text()
        colors = json.loads((root/"app/src/main/res/raw/rovex_gone_cube_panels.json").read_text())
        fills = [x for x in colors["layers"][0]["shapes"]]
        assert all(x["c"]["k"][0] > 0.5 and x["c"]["k"][2] > 0 for x in fills)
    print("PASS Phase 770 fixture, transformations and idempotence")

if __name__ == "__main__":
    main()
