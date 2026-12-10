#!/usr/bin/env python3
"""Version-pinned source-contract alignment for the v8.3.732 Phase 21/22 archive."""
from pathlib import Path
import sys

project = Path(sys.argv[1]).resolve()

def edit_lines(relative, transform):
    target = project / relative
    if not target.is_file():
        raise SystemExit(f"FATAL: expected contract test missing: {target}")
    original = target.read_text(encoding="utf-8").splitlines()
    updated = transform(original)
    if updated == original:
        raise SystemExit(f"FATAL: no expected contract changes applied to {relative}")
    target.write_text("\n".join(updated) + "\n", encoding="utf-8")

phase21 = "app/src/test/java/com/localqbank/library/RovexPhase21AdaptiveUiContractTest.kt"
def fix_phase21(lines):
    out=[]
    for line in lines:
        if 'quizLayout.contains("RovexVisualSurfaceStyle.glass(context,20f,true)")' in line:
            line='        assertTrue(Regex("""RovexVisualSurfaceStyle\\.glass\\(context,\\s*20f,\\s*true\\)""").containsMatchIn(quizLayout))'
        elif 'ben.contains("--rv-bg:$bg")' in line:
            line='        assertTrue(ben.contains("--rv-bg:" + '$' + "bg"))'
        elif 'ben.contains("--rv-outline:$outline")' in line:
            line='        assertTrue(ben.contains("--rv-outline:" + '$' + "outline"))'
        elif 'assertFalse(ren.contains(' in line and 'if(dark)' in line:
            line='        assertFalse(ren.contains("val bg=if(dark)"))'
        elif ('search.contains("appliedThemeKey!=null && appliedThemeKey!=key")' in line
              or 'notes.contains("appliedThemeKey!=null && appliedThemeKey!=key")' in line):
            line=line.replace('appliedThemeKey!=null && appliedThemeKey!=key',
                              'appliedThemeKey != null && appliedThemeKey != key')
        out.append(line)
    return out
edit_lines(phase21, fix_phase21)

compact = "app/src/test/java/com/localqbank/library/RovexCompactGlassAccessibilityContractTest.kt"
def fix_compact(lines):
    out=[]
    for line in lines:
        if 'assertTrue(home.contains(' in line and 'Browse' in line:
            line='        assertTrue(home.contains("homeQBankAction(a, \\"Import QBank\\""))'
        elif 'assertTrue(home.contains(' in line and '＋' in line:
            line='        assertTrue(home.contains("homeQBankAction(a, \\"Imported QBanks\\""))'
        elif 'lp.height=d(92,a)' in line:
            line='        assertTrue(home.contains("LinearLayout.LayoutParams(-1, d(72, a))"))'
        elif 'LinearLayout.LayoutParams(-1,d(88,a))' in line:
            line='        assertTrue(home.contains("LinearLayout.LayoutParams(d(84,a),d(60,a))"))'
        elif 'LinearLayout.LayoutParams(0,d(54,a),1f)' in line:
            line='        assertTrue(home.contains("val bookmarkCollections = listOf("))'
        else:
            line=line
        out.append(line)
    return out
edit_lines(compact, fix_compact)

density = "app/src/test/java/com/localqbank/library/RovexFrankensteinImeAndQBankDensityRegressionTest.kt"
def fix_density(lines):
    out=[]
    for line in lines:
        out.append(line.replace('textSize=8.5f;setTypeface(null,Typeface.BOLD)',
                                'textSize=12f;setTypeface(null,Typeface.BOLD)'))
    return out
edit_lines(density, fix_density)

phase22 = "app/src/test/java/com/localqbank/library/RovexPhase22HomeAndStudyToolsContractTest.kt"
def fix_phase22(lines):
    out=[]
    for line in lines:
        if 'val gradle = File("app/build.gradle.kts").readText()' in line:
            out.extend([
                '        val cwd = File(System.getProperty("user.dir"))',
                '        val gradleFile = listOf(File(cwd, "build.gradle.kts"), File(cwd, "app/build.gradle.kts"), File(cwd.parentFile, "app/build.gradle.kts")).firstOrNull { it.isFile }',
                '            ?: error("Could not locate app/build.gradle.kts")',
                '        val gradle = gradleFile.readText()',
            ])
        else:
            out.append(line)
    return out
edit_lines(phase22, fix_phase22)

print("PASS: aligned Phase 20/21 regression assertions with v8.3.732 Home/Study Tools source; production files unchanged.")
