#!/usr/bin/env python3
"""Give Home progress chart real vertical room and compact its resume action (v8.3.736 -> 8.3.737)."""
from pathlib import Path
import sys

BASE = Path("app/src/main/java/com/localqbank/library")

def once(path: Path, old: str, new: str, label: str) -> None:
    source = path.read_text(encoding="utf-8")
    count = source.count(old)
    if count == 0 and new in source:
        return
    if count != 1:
        raise SystemExit(f"FATAL {label}: expected exactly one source anchor, found {count}")
    path.write_text(source.replace(old, new, 1), encoding="utf-8")

def replace_one_of(path: Path, old_values: tuple[str, ...], new: str, label: str) -> None:
    source = path.read_text(encoding="utf-8")
    if source.count(new) == 1 and all(source.count(old) == 0 for old in old_values):
        return
    matches = [old for old in old_values if source.count(old) == 1]
    if len(matches) != 1 or any(source.count(old) > 1 for old in old_values):
        counts = [source.count(old) for old in old_values]
        raise SystemExit(f"FATAL {label}: expected exactly one known source version; counts={counts}, new={source.count(new)}")
    path.write_text(source.replace(matches[0], new, 1), encoding="utf-8")

def patch(root: Path) -> None:
    gradle = root / "app/build.gradle.kts"
    g = gradle.read_text(encoding="utf-8")
    if 'versionCode = 823' in g and 'versionName = "8.3.737"' in g:
        home = (root / BASE / "RovexHomeRevolution.kt").read_text(encoding="utf-8")
        expected = [
            'tv(a,"Today\'s Progress",13.5f,ThemeManager.text(a),true)',
            'tv(a,"Loading calibrated progress…",19f,ThemeManager.text(a),true)',
            'tv(a,"Using saved answers only",11f,ThemeManager.muted(a),false)',
            'tv(a,"▶  Continue QBank",11.5f,ThemeManager.accent(a),true)',
            'progressGraph,LinearLayout.LayoutParams(-1,d(108,a))',
            'continueButton,LinearLayout.LayoutParams(-1,d(40,a))',
        ]
        if all(x in home for x in expected):
            print("PASS: v8.3.737 Home progress layout already applied")
            return
        raise SystemExit("FATAL partial v8.3.737 Home layout; refusing to skip missing transformations")
    if 'versionCode = 822' not in g or 'versionName = "8.3.736"' not in g:
        raise SystemExit("FATAL unexpected source baseline; expected v8.3.736 / code 822")

    home_path = root / BASE / "RovexHomeRevolution.kt"
    once(home_path, 'val progressTitle=tv(a,"Today\'s Progress",14.5f,ThemeManager.text(a),true)',
         'val progressTitle=tv(a,"Today\'s Progress",13.5f,ThemeManager.text(a),true)', "progress section title typography")
    once(home_path, 'val progressValue=tv(a,"Loading calibrated progress…",22f,ThemeManager.text(a),true)',
         'val progressValue=tv(a,"Loading calibrated progress…",19f,ThemeManager.text(a),true)', "progress headline typography")
    once(home_path, 'val progressMeta=tv(a,"Using saved answers only",12f,ThemeManager.muted(a),false)',
         'val progressMeta=tv(a,"Using saved answers only",11f,ThemeManager.muted(a),false)', "progress metadata typography")
    once(home_path, 'val continueButton=tv(a,"▶  CONTINUE MOST RECENT QBANK",12f,ThemeManager.accent(a),true)',
         'val continueButton=tv(a,"▶  Continue QBank",11.5f,ThemeManager.accent(a),true)', "resume action label and typography")
    once(home_path, 'minHeight=d(48,a);background=GradientDrawable().apply{setColor(ThemeManager.elevated(a))',
         'minHeight=d(40,a);background=GradientDrawable().apply{setColor(ThemeManager.elevated(a))', "resume action minimum touch height")
    once(home_path, 'progressGraph,LinearLayout.LayoutParams(-1,d(68,a)).apply{topMargin=d(5,a)}',
         'progressGraph,LinearLayout.LayoutParams(-1,d(108,a)).apply{topMargin=d(5,a)}', "progress chart viewport height")
    once(home_path, 'continueButton,LinearLayout.LayoutParams(-1,d(48,a)).apply{topMargin=d(5,a)}',
         'continueButton,LinearLayout.LayoutParams(-1,d(40,a)).apply{topMargin=d(5,a)}', "resume action rendered height")

    tests = root / "app/src/test/java/com/localqbank/library/RovexPhase22HomeAndStudyToolsContractTest.kt"
    replace_one_of(tests,
        ('assertTrue(gradle.contains("versionCode = 821"))',
         'assertTrue(gradle.contains("versionCode = 822"))'),
        'assertTrue(gradle.contains("versionCode = 823"))',
        "Home/version contract code")
    slash = chr(92)
    replace_one_of(tests,
        ('assertTrue(gradle.contains("versionName = ' + slash + '"8.3.735' + slash + '"))',
         'assertTrue(gradle.contains("versionName = ' + slash + '"8.3.736' + slash + '"))'),
        'assertTrue(gradle.contains("versionName = ' + slash + '"8.3.737' + slash + '"))',
        "Home/version contract name")

    updated = home_path.read_text(encoding="utf-8")
    for token in (
        'AppManagers.qbankLoading.loadLatestResumeTarget { target ->',
        'putExtra("testId", target.testId)',
        'putExtra("position", target.position)',
        'putExtra("resumeLaunch", true)',
        'Intent(a,MainQBankLibraryActivity::class.java)',
    ):
        if token not in updated:
            raise SystemExit(f"FATAL resume behavior contract missing after layout patch: {token}")
    gradle.write_text(g.replace('versionCode = 822', 'versionCode = 823', 1).replace('versionName = "8.3.736"', 'versionName = "8.3.737"', 1), encoding="utf-8")
    print("PASS: Home chart viewport expanded; progress typography and Continue QBank control compacted; resume behavior preserved")

if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: overlay.py PROJECT_DIR")
    patch(Path(sys.argv[1]).resolve())
