#!/usr/bin/env python3
"""Home dashboard proportion audit and compact action typography (v8.3.738 -> v8.3.739)."""
from pathlib import Path
import re
import sys

BASE = Path("app/src/main/java/com/localqbank/library")

def once(path: Path, old: str, new: str, label: str) -> None:
    source = path.read_text(encoding="utf-8")
    count = source.count(old)
    if count == 0 and new in source:
        return
    if count != 1:
        raise SystemExit(f"FATAL {label}: expected exactly one anchor, found {count}")
    path.write_text(source.replace(old, new, 1), encoding="utf-8")


def replace_normalized_qbank_height(path: Path) -> None:
    """Rewrite exactly one normalized Home contract, tolerating formatting inside its string literal."""
    source = path.read_text(encoding="utf-8")

    def expressions(height: int):
        token = (
            r'LinearLayout\.LayoutParams\(-1,d\(\s*'
            + str(height)
            + r'\s*,\s*a\s*\)\)'
        )
        pattern = re.compile(
            r'home\s*\.\s*replace\s*\(.*?\)\s*\.\s*'
            r'contains\s*\(\s*"' + token + r'"\s*\)',
            re.DOTALL,
        )
        return list(pattern.finditer(source))

    stale_matches = expressions(72)
    current_matches = expressions(64)
    if not stale_matches:
        if len(current_matches) <= 1:
            # Some pinned source archives predate this optional normalized
            # accessibility assertion. The primary geometry assertion remains
            # mandatory and is checked separately by the overlay postconditions.
            return
        raise SystemExit(
            "FATAL normalized QBank height: duplicate current 64dp assertions "
            f"found={len(current_matches)}"
        )
    if len(stale_matches) != 1 or current_matches:
        raise SystemExit(
            "FATAL normalized QBank height: expected exactly one stale 72dp assertion "
            f"and no current assertion; found stale={len(stale_matches)}, current={len(current_matches)}"
        )
    start, end = stale_matches[0].span()
    expression = source[start:end]
    rewritten, count = re.subn(
        r'(d\(\s*)72(\s*,\s*a\s*\))',
        r'\g<1>64\2',
        expression,
        count=1,
    )
    if count != 1:
        raise SystemExit("FATAL normalized QBank height: could not rewrite one height value")
    path.write_text(source[:start] + rewritten + source[end:], encoding="utf-8")

def patch(root: Path) -> None:
    gradle = root / "app/build.gradle.kts"
    g = gradle.read_text(encoding="utf-8")
    if 'versionCode = 825' in g and 'versionName = "8.3.739"' in g:
        accessibility = root / "app/src/test/java/com/localqbank/library/RovexCompactGlassAccessibilityContractTest.kt"
        contract = accessibility.read_text(encoding="utf-8")
        expected = (
            'assertTrue(home.contains("LinearLayout.LayoutParams(-1, d(64, a))"))',
            'assertTrue(home.contains("LinearLayout.LayoutParams(d(80,a),d(58,a))"))',
        )
        # Validate the normalized assertion with the same structural parser used
        # for the 72dp -> 64dp migration; do not pin incidental Kotlin whitespace.
        if all(item in contract for item in expected):
            replace_normalized_qbank_height(accessibility)
            print("PASS: v8.3.739 dashboard proportion corrections and aligned accessibility contracts already applied")
            return
        raise SystemExit("FATAL v8.3.739 source is present but compact-glass accessibility contract is stale or incomplete")
    if 'versionCode = 824' not in g or 'versionName = "8.3.738"' not in g:
        raise SystemExit("FATAL unexpected source baseline; expected v8.3.738 / code 824")

    home_path = root / BASE / "RovexHomeRevolution.kt"
    hub_path = root / BASE / "RovexDailyStudyHub.kt"

    # QBank workflow cards: keep a comfortable 64dp touch target, reduce the oversized
    # icon/text/chevron stack, and use short visible labels. Full semantic descriptions
    # remain unchanged because the original title/subtitle still populate contentDescription.
    once(home_path,
         "setPadding(d(10, a), d(8, a), d(8, a), d(8, a))",
         "setPadding(d(8, a), d(6, a), d(6, a), d(6, a))",
         "QBank action row inset")
    once(home_path,
         "row.addView(iconFrame, LinearLayout.LayoutParams(d(40, a), d(40, a)).apply { rightMargin = d(9, a) })",
         "row.addView(iconFrame, LinearLayout.LayoutParams(d(34, a), d(34, a)).apply { rightMargin = d(7, a) })",
         "QBank action icon ratio")
    once(home_path,
         'copy.addView(tv(a, title, 13.5f, ThemeManager.text(a), true))',
         '''val visibleTitle = when (title) { "Import QBank" -> "Import"; "Imported QBanks" -> "Library"; else -> title }
        copy.addView(tv(a, visibleTitle, 12.5f, ThemeManager.text(a), true).apply { maxLines = 1; ellipsize = android.text.TextUtils.TruncateAt.END })''',
         "QBank action title density")
    once(home_path,
         'copy.addView(tv(a, subtitle, 12f, ThemeManager.muted(a), false))',
         'copy.addView(tv(a, if (title == "Import QBank") "Add a QBank" else "Open imports", 10.5f, ThemeManager.muted(a), false).apply { maxLines = 1; ellipsize = android.text.TextUtils.TruncateAt.END })',
         "QBank action subtitle density")
    once(home_path,
         'row.addView(tv(a, "›", 23f, ThemeManager.accent(a), true).apply { gravity = Gravity.CENTER })',
         'row.addView(tv(a, "›", 19f, ThemeManager.accent(a), true).apply { gravity = Gravity.CENTER })',
         "QBank action chevron ratio")
    once(home_path,
         "LinearLayout.LayoutParams(0, d(72, a), 1f).apply { rightMargin = d(4, a) }",
         "LinearLayout.LayoutParams(0, d(64, a), 1f).apply { rightMargin = d(4, a) }",
         "QBank action child height")
    once(home_path,
         "LinearLayout.LayoutParams(0, d(72, a), 1f).apply { leftMargin = d(4, a) }",
         "LinearLayout.LayoutParams(0, d(64, a), 1f).apply { leftMargin = d(4, a) }",
         "QBank action child height")
    once(home_path,
         "content.addView(qbankActions, LinearLayout.LayoutParams(-1, d(72, a)).apply { bottomMargin = d(9, a) })",
         "content.addView(qbankActions, LinearLayout.LayoutParams(-1, d(64, a)).apply { bottomMargin = d(9, a) })",
         "QBank action container height")

    # Quick Access tiles: slightly tighter, consistent type, and retain >=48dp tap height.
    once(home_path,
         "tv(a,p.first,12f,ThemeManager.text(a),true)",
         "tv(a,p.first,11.5f,ThemeManager.text(a),true).apply{maxLines=2;ellipsize=android.text.TextUtils.TruncateAt.END}",
         "Quick Access label typography")
    once(home_path,
         "LinearLayout.LayoutParams(d(84,a),d(60,a)).apply{rightMargin=d(7,a)}",
         "LinearLayout.LayoutParams(d(80,a),d(58,a)).apply{rightMargin=d(6,a)}",
         "Quick Access tile proportions")

    # The compact Continue QBank action must still meet Android's 48dp minimum touch target.
    once(home_path,
         "minHeight=d(40,a);background=GradientDrawable().apply{setColor(ThemeManager.elevated(a))",
         "minHeight=d(48,a);background=GradientDrawable().apply{setColor(ThemeManager.elevated(a))",
         "Continue QBank minimum touch target")
    once(home_path,
         "continueButton,LinearLayout.LayoutParams(-1,d(40,a)).apply{topMargin=d(5,a)}",
         "continueButton,LinearLayout.LayoutParams(-1,d(48,a)).apply{topMargin=d(5,a)}",
         "Continue QBank touch height")

    # Hero/search/secondary panels: avoid long single-line copy and oversized sub-headings.
    once(home_path,
         'copy.addView(tv(a,"Build momentum, one question at a time.",16f,ThemeManager.text(a),true)',
         'copy.addView(tv(a,"One question at a time.",15.5f,ThemeManager.text(a),true)',
         "clinical hero copy density")
    once(home_path,
         'tv(a,"⌕   Search questions, topics, anything…   ✦",14f,ThemeManager.text(a),false).apply{gravity=Gravity.CENTER_VERTICAL;',
         'tv(a,"⌕   Search questions or topics…   ✦",13.5f,ThemeManager.text(a),false).apply{maxLines=1;ellipsize=android.text.TextUtils.TruncateAt.END;gravity=Gravity.CENTER_VERTICAL;',
         "search field text density")
    once(home_path,
         'tv(a,"Rovex Online",14.5f,ThemeManager.text(a),true)',
         'tv(a,"Rovex Online",14f,ThemeManager.text(a),true)',
         "online card title scale")
    home_lines = home_path.read_text(encoding="utf-8").splitlines()
    online_rows = [i for i, line in enumerate(home_lines) if "rovex_home_online_status" in line and "ThemeManager.muted(a)" in line]
    if len(online_rows) != 1:
        raise SystemExit(f"FATAL online status audit: expected one tagged row, found {len(online_rows)}")
    online_line = home_lines[online_rows[0]]
    online_line, changed = re.subn(r",\s*12f(?=,\s*ThemeManager\.muted\(a\))", ",11.5f", online_line, count=1)
    if changed == 0 and not re.search(r",\s*11.5f(?=,\s*ThemeManager\.muted\(a\))", online_line):
        raise SystemExit("FATAL online status audit: unrecognized font-size contract")
    if "maxLines=1" not in online_line:
        online_line, wrapped = re.subn(r"apply\s*\{", lambda m: m.group(0) + "maxLines=1;ellipsize=android.text.TextUtils.TruncateAt.END;", online_line, count=1)
        if wrapped == 0:
            raise SystemExit("FATAL online status audit: cannot attach one-line ellipsis policy")
    home_lines[online_rows[0]] = online_line
    home_path.write_text("\n".join(home_lines) + "\n", encoding="utf-8")
    once(home_path,
         'tv(a,"“$dailyQuote”",13.5f,ThemeManager.text(a),true).apply{tag="rovex_home_daily_quote";includeFontPadding=false}',
         'tv(a,"“$dailyQuote”",13f,ThemeManager.text(a),true).apply{tag="rovex_home_daily_quote";includeFontPadding=false;maxLines=3;ellipsize=android.text.TextUtils.TruncateAt.END}',
         "daily motivation quote line cap")
    once(home_path,
         'tv(a,"🏆  Weekly Goal",17f,ThemeManager.text(a),true)',
         'tv(a,"🏆  Weekly Goal",15.5f,ThemeManager.text(a),true)',
         "weekly goal heading hierarchy")

    # Daily Study Hub: its long Today/28-day summary previously occupied a fixed 28dp
    # row despite containing two metrics. Give it two readable lines and rebalance graph height.
    once(hub_path,
         'text(c, "✦  Daily Progress", 18f)',
         'text(c, "✦  Daily Progress", 16.5f)',
         "daily progress heading scale")
    once(hub_path,
         'val summary = text(c, "Loading saved answer history…", 12.5f, ThemeManager.text(c), true)',
         'val summary = text(c, "Loading saved answer history…", 11.5f, ThemeManager.text(c), true).apply { maxLines = 2; ellipsize = android.text.TextUtils.TruncateAt.END }',
         "daily summary typography and line cap")
    once(hub_path,
         'LinearLayout.LayoutParams(-1, dp(c, 28)).apply { topMargin = dp(c, 3) }',
         'LinearLayout.LayoutParams(-1, dp(c, 40)).apply { topMargin = dp(c, 3) }',
         "daily summary vertical allocation")
    once(hub_path,
         'LinearLayout.LayoutParams(-1, dp(c, 190)).apply { topMargin = dp(c, 2) }',
         'LinearLayout.LayoutParams(-1, dp(c, 176)).apply { topMargin = dp(c, 2) }',
         "daily heatmap chart balance")
    once(hub_path,
         'box.addView(text(c, "◈  Today’s Mission", 18f))',
         'box.addView(text(c, "◈  Today’s Mission", 16.5f))',
         "mission heading hierarchy")
    once(hub_path,
         'text(c, "PLAN MY DAY", 12f)',
         'text(c, "PLAN MY DAY", 11.5f)',
         "planner action label scale")
    once(hub_path,
         'text(c, "VIEW CALENDAR", 12f)',
         'text(c, "VIEW CALENDAR", 11.5f)',
         "calendar action label scale")
    once(hub_path,
         'text(c, "MIX REVISION", 12f)',
         'text(c, "MIX REVISION", 11.5f)',
         "revision action label scale")
    once(hub_path,
         "log = text(c, \"✓  LOG TODAY'S STUDY\", 12f)",
         "log = text(c, \"✓  LOG TODAY'S STUDY\", 11.5f)",
         "study log label scale")
    once(hub_path,
         'LinearLayout.LayoutParams(-1, dp(c, 44)).apply { topMargin = dp(c, 7) }',
         'LinearLayout.LayoutParams(-1, dp(c, 48)).apply { topMargin = dp(c, 7) }',
         "study log minimum touch target")

    tests = root / "app/src/test/java/com/localqbank/library/RovexPhase22HomeAndStudyToolsContractTest.kt"
    once(tests, 'assertTrue(gradle.contains("versionCode = 824"))',
         'assertTrue(gradle.contains("versionCode = 825"))', "version code contract")
    slash = chr(92)
    once(tests, f'versionName = {slash}"8.3.738{slash}"',
         f'versionName = {slash}"8.3.739{slash}"', "version name contract")

    # The source archive carries a pre-existing accessibility contract. Keep that contract
    # synchronized with the intentional 72->64dp QBank action and 84x60->80x58dp
    # Quick Access geometry; otherwise the production overlay and its own JVM suite disagree.
    accessibility = root / "app/src/test/java/com/localqbank/library/RovexCompactGlassAccessibilityContractTest.kt"
    once(accessibility,
         'assertTrue(home.contains("LinearLayout.LayoutParams(-1, d(72, a))"))',
         'assertTrue(home.contains("LinearLayout.LayoutParams(-1, d(64, a))"))',
         "compact-glass QBank action height contract")
    replace_normalized_qbank_height(accessibility)
    once(accessibility,
         'assertTrue(home.contains("LinearLayout.LayoutParams(d(84,a),d(60,a))"))',
         'assertTrue(home.contains("LinearLayout.LayoutParams(d(80,a),d(58,a))"))',
         "compact-glass Quick Access geometry contract")

    gradle.write_text(g.replace('versionCode = 824', 'versionCode = 825', 1).replace('versionName = "8.3.738"', 'versionName = "8.3.739"', 1), encoding="utf-8")

    home = home_path.read_text(encoding="utf-8")
    required = [
        'homeQBankAction(a, "Import QBank"',
        'homeQBankAction(a, "Imported QBanks"',
        'contentDescription = "$title. $subtitle"',
        'visibleTitle = when (title)',
        'copy.addView(tv(a, visibleTitle, 12.5f',
        'copy.addView(tv(a, if (title == "Import QBank") "Add a QBank" else "Open imports", 10.5f',
        'LinearLayout.LayoutParams(0, d(64, a), 1f)',
        'continueButton,LinearLayout.LayoutParams(-1,d(48,a))',
        'minHeight=d(48,a)',
        'd(80,a),d(58,a)',
        'tv(a,"Today\'s Progress",13.5f',
        'tv(a,"Loading calibrated progress…",19f',
        'tv(a,"Using saved answers only",11f',
        'progressGraph,LinearLayout.LayoutParams(-1,d(108,a))',
        'One question at a time.',
        'maxLines=1;ellipsize=android.text.TextUtils.TruncateAt.END',
        'maxLines=3;ellipsize=android.text.TextUtils.TruncateAt.END',
        'Weekly Goal",15.5f',
    ]
    missing = [x for x in required if x not in home]
    if missing:
        raise SystemExit("FATAL dashboard proportion postconditions missing: " + repr(missing))
    if "withMotionSurface(" not in home or "homeInteractiveSurface(" not in home:
        raise SystemExit("FATAL existing motion/glass surface policy missing")
    accessibility_contract = accessibility.read_text(encoding="utf-8")
    if 'd(72, a)' in accessibility_contract or 'd(84,a),d(60,a)' in accessibility_contract:
        raise SystemExit("FATAL stale compact-glass geometry assertions remain after dashboard audit")
    if 'd(64, a)' not in accessibility_contract or 'd(80,a),d(58,a)' not in accessibility_contract:
        raise SystemExit("FATAL compact-glass accessibility contract does not match rendered Home geometry")
    normalized_72 = re.findall(
        r'home\s*\.\s*replace\s*\(.*?\)\s*\.\s*contains\s*\(\s*"LinearLayout\.LayoutParams\(-1,d\(\s*72\s*,\s*a\s*\)\)"\s*\)',
        accessibility_contract,
        re.DOTALL,
    )
    normalized_64 = re.findall(
        r'home\s*\.\s*replace\s*\(.*?\)\s*\.\s*contains\s*\(\s*"LinearLayout\.LayoutParams\(-1,d\(\s*64\s*,\s*a\s*\)\)"\s*\)',
        accessibility_contract,
        re.DOTALL,
    )
    if normalized_72 or len(normalized_64) > 1:
        raise SystemExit(
            "FATAL normalized compact-glass QBank height contract is stale or duplicated: "
            f"stale={len(normalized_72)}, current={len(normalized_64)}"
        )
    hub = hub_path.read_text(encoding="utf-8")
    hub_required = [
        'Daily Progress", 16.5f',
        'ThemeManager.text(c), true).apply { maxLines = 2; ellipsize = android.text.TextUtils.TruncateAt.END }',
        'LinearLayout.LayoutParams(-1, dp(c, 40))',
        'LinearLayout.LayoutParams(-1, dp(c, 176))',
        'Today’s Mission", 16.5f',
        'LinearLayout.LayoutParams(-1, dp(c, 48)).apply { topMargin = dp(c, 7) }',
    ]
    missing_hub = [x for x in hub_required if x not in hub]
    if missing_hub:
        raise SystemExit("FATAL Daily Study Hub proportion postconditions missing: " + repr(missing_hub))
    print("PASS: Home proportion audit corrections: Home and Daily Study Hub typography/geometry balanced; text caps, 48dp minimum actions and glass/motion owners preserved")

if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: overlay.py PROJECT_DIR")
    patch(Path(sys.argv[1]).resolve())
