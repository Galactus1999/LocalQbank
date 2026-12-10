#!/usr/bin/env python3
"""Version-pinned exam distribution overlay with Settings and QBank-route integration."""
from pathlib import Path
import shutil
import sys
import re
ROOT = Path(__file__).resolve().parents[2]
PROJECT = Path(sys.argv[1]).resolve()
PKG = PROJECT / "app/src/main/java/com/localqbank/library"
ASSETS = PROJECT / "app/src/main/assets"
MANIFEST = PROJECT / "app/src/main/AndroidManifest.xml"
FILES = (
    ("app/src/main/java/com/localqbank/library/ExamQBankDistributionRepository.kt", PKG / "ExamQBankDistributionRepository.kt"),
    ("app/src/main/java/com/localqbank/library/ExamQBankDistributionActivity.kt", PKG / "ExamQBankDistributionActivity.kt"),
    ("app/src/main/assets/exam_qbank_groups.tsv", ASSETS / "exam_qbank_groups.tsv"),
    ("app/src/main/assets/exam_qbank_distribution.tsv", ASSETS / "exam_qbank_distribution.tsv"),
)
for source_rel, target in FILES:
    source = ROOT / source_rel
    if not source.is_file():
        raise SystemExit(f"ROVEX_EXAM_DISTRIBUTION_SOURCE_MISSING: {source_rel}")
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, target)

def patch(relative: str, anchor: str, replacement: str, marker: str) -> None:
    target = PROJECT / relative
    if not target.is_file():
        raise SystemExit(f"ROVEX_EXAM_DISTRIBUTION_TARGET_MISSING: {relative}")
    source = target.read_text(encoding="utf-8")
    if marker in source:
        return
    if anchor not in source:
        raise SystemExit(f"ROVEX_EXAM_DISTRIBUTION_ANCHOR_MISSING: {relative}::{marker}")
    target.write_text(source.replace(anchor, replacement, 1), encoding="utf-8")

if not MANIFEST.is_file():
    raise SystemExit("ROVEX_EXAM_DISTRIBUTION_TARGET_MISSING: manifest")
manifest = MANIFEST.read_text(encoding="utf-8")
if 'android:name=".ExamQBankDistributionActivity"' not in manifest:
    activity_pattern = re.compile(r'(?m)^([ \t]*)<activity android:name="\.MainQBankLibraryActivity" android:exported="false"\s*/>')
    manifest, replacements = activity_pattern.subn(
        lambda m: m.group(1) + '<activity android:name=".ExamQBankDistributionActivity" android:exported="false" />\n' + m.group(0),
        manifest, count=1)
    if replacements != 1:
        raise SystemExit("ROVEX_EXAM_DISTRIBUTION_MANIFEST_ANCHOR_MISSING")
    MANIFEST.write_text(manifest, encoding="utf-8")

BEN_PROFILE = PKG / "BenExamProfile.kt"
profile_source = BEN_PROFILE.read_text(encoding="utf-8")
if "NEET_SS(" not in profile_source:
    profile_anchor = '    NEET_PG("NEET-PG", "Indian postgraduate medical entrance exam; emphasize high-yield concepts, common distractors and NEET-PG-style recall/application."),\n    INI_CET("INI-CET",'
    profile_replacement = '    NEET_PG("NEET-PG", "Indian postgraduate medical entrance exam; emphasize high-yield concepts, common distractors and NEET-PG-style recall/application."),\n    NEET_SS("NEET-SS", "NBEMS NEET-SS; reason at PG-exit level within the selected super-specialty group, including feeder-specialty basics and subspecialty systems."),\n    INI_SS("INI-SS", "AIIMS INI-SS; emphasize the qualifying specialty general/basic component plus course-specific subspecialty systems, clinical cases, investigations and image interpretation."),\n    INI_CET("INI-CET",'
    if profile_anchor not in profile_source:
        raise SystemExit("ROVEX_EXAM_DISTRIBUTION_BEN_PROFILE_ANCHOR_MISSING")
    BEN_PROFILE.write_text(profile_source.replace(profile_anchor, profile_replacement, 1), encoding="utf-8")

main = PKG / "MainQBankLibraryActivity.kt"
main_source = main.read_text(encoding="utf-8")
main_anchor = """    override fun onCreate(b: Bundle?) {
        super.onCreate(b)
        SystemUi.immersive(this)"""
main_replacement = """    override fun onCreate(b: Bundle?) {
        super.onCreate(b)
        if (!intent.getBooleanExtra("showImported", false)) {
            startActivity(Intent(this, ExamQBankDistributionActivity::class.java))
            finish()
            return
        }
        SystemUi.immersive(this)"""
if "ExamQBankDistributionActivity::class.java" not in main_source:
    if main_anchor not in main_source:
        raise SystemExit("ROVEX_EXAM_DISTRIBUTION_MAIN_ACTIVITY_ANCHOR_MISSING")
    main.write_text(main_source.replace(main_anchor, main_replacement, 1), encoding="utf-8")

settings = "app/src/main/java/com/localqbank/library/SettingsScreen.kt"
patch(settings,
      '        sectionLabel("Appearance & Study","Core presentation, reading, sound and notification controls.")',
      '        sectionLabel("Exam & QBank","Choose the active preparation track. The same selection controls QBank distribution and Ben\\'s exam framing.")\n'
      '        root.addView(category("Exam selection · ${currentBenExamProfile(activity).label}", "NEET-PG / INI-CET / NEET-SS / INI-SS", "◎", roleTint(2)) { showExamProfileDialog() })\n\n'
      '        sectionLabel("Appearance & Study","Core presentation, reading, sound and notification controls.")',
      'Exam selection · ${currentBenExamProfile(activity).label}')
patch(settings,
      '    private fun showExamProfileDialog(){\n        val choices=enumValues<BenExamProfile>()',
      '    private fun showExamProfileDialog(){\n        val choices=listOf(BenExamProfile.NEET_PG, BenExamProfile.INI_CET, BenExamProfile.NEET_SS, BenExamProfile.INI_SS)',
      'val choices=listOf(BenExamProfile.NEET_PG, BenExamProfile.INI_CET, BenExamProfile.NEET_SS, BenExamProfile.INI_SS)')
patch(settings,
      '                setBenExamProfile(activity,choices[which])\n                dialog.dismiss()',
      '                val selected = choices[which]\n                QBankExamTrackStore.select(activity, QBankExamTrack.valueOf(selected.name))\n                dialog.dismiss()',
      'QBankExamTrackStore.select(activity, QBankExamTrack.valueOf(selected.name))')
patch(settings,
      '            SettingHit("Themes","Pixel Material You, Light, Mint, AMOLED and Pandora","theme themes dark mode light amoled black midnight blue colour color appearance background"){showThemeDialog()},',
      '            SettingHit("Exam selection","NEET-PG, INI-CET, NEET-SS and INI-SS active QBank and Ben context","exam exam profile NEET PG INI CET NEET SS INI SS super specialty qbank distribution"){showExamProfileDialog()},\n'
      '            SettingHit("Themes","Pixel Material You, Light, Mint, AMOLED and Pandora","theme themes dark mode light amoled black midnight blue colour color appearance background"){showThemeDialog()},',
      'SettingHit("Exam selection"')
patch(settings,
      '            .setTitle("Exam Profile")',
      '            .setTitle("Select your exam")',
      '.setTitle("Select your exam")')

section = "app/src/main/java/com/localqbank/library/RovexSectionDashboardActivity.kt"
patch(section,
      '    active=intent.getStringExtra("section")?.let{if(it=="cards")"flashcards" else it}\n'
      '        ?.takeIf{it=="qbank"||it=="flashcards"||it=="mastery"||it=="tests"} ?: "qbank"\n'
      '    renderedTheme=ThemeManager.get(this)',
      '    active=intent.getStringExtra("section")?.let{if(it=="cards")"flashcards" else it}\n'
      '        ?.takeIf{it=="qbank"||it=="flashcards"||it=="mastery"||it=="tests"} ?: "qbank"\n'
      '    if (active == "qbank") {\n'
      '        startActivity(Intent(this, ExamQBankDistributionActivity::class.java))\n'
      '        finish()\n'
      '        return\n'
      '    }\n'
      '    renderedTheme=ThemeManager.get(this)',
      'if (active == "qbank")')
patch(section,
      '    val requested=intent.getStringExtra("section")?.let{if(it=="cards")"flashcards" else it} ?: return\n'
      '    if(requested!=active) switchSection(requested) else { sectionViews.clear(); render(snapshot ?: return); repaintNav() }',
      '    val requested=intent.getStringExtra("section")?.let{if(it=="cards")"flashcards" else it} ?: return\n'
      '    if (requested == "qbank") {\n'
      '        startActivity(Intent(this, ExamQBankDistributionActivity::class.java))\n'
      '        finish()\n'
      '        return\n'
      '    }\n'
      '    if(requested!=active) switchSection(requested) else { sectionViews.clear(); render(snapshot ?: return); repaintNav() }',
      'if (requested == "qbank")')
patch(section,
      'private fun switchSection(id:String){\n'
      '    if(id!="qbank" && id!="flashcards" && id!="mastery" && id!="tests") return\n'
      '    if(active==id){repaintNav();return}',
      'private fun switchSection(id:String){\n'
      '    if(id!="qbank" && id!="flashcards" && id!="mastery" && id!="tests") return\n'
      '    if (id == "qbank") {\n'
      '        startActivity(Intent(this, ExamQBankDistributionActivity::class.java))\n'
      '        finish()\n'
      '        return\n'
      '    }\n'
      '    if(active==id){repaintNav();return}',
      'if (id == "qbank")')

home = "app/src/main/java/com/localqbank/library/RovexHomeRevolution.kt"
patch(home,
      'a.startActivity(Intent(a, MainQBankLibraryActivity::class.java))\n            },\n'
      '            LinearLayout.LayoutParams(0, d(72, a), 1f).apply { leftMargin = d(4, a) }',
      'a.startActivity(Intent(a, MainQBankLibraryActivity::class.java).putExtra("showImported", true))\n            },\n'
      '            LinearLayout.LayoutParams(0, d(72, a), 1f).apply { leftMargin = d(4, a) }',
      'MainQBankLibraryActivity::class.java).putExtra("showImported", true)')

visual = "app/src/androidTest/java/com/localqbank/library/RovexVisualTruthCaptureTest.kt"
patch(visual,
      '        org.junit.Assume.assumeTrue(\n'
      '            "Run only when this test class is explicitly selected",\n'
      '            InstrumentationRegistry.getArguments().getString("class")\n'
      '                ?.contains("RovexVisualTruthCaptureTest") == true\n'
      '        )',
      '        val explicitlySelected = InstrumentationRegistry.getArguments().getString("class")\n'
      '            ?.contains("RovexVisualTruthCaptureTest") == true\n'
      '        // The regular CI suite discovers every @Test. Some AndroidJUnitRunner versions\n'
      '        // report this intentional assumption as a failure instead of an ignored test.\n'
      '        // Return normally for the suite; explicit class selection still performs capture.\n'
      '        if (!explicitlySelected) return',
      'if (!explicitlySelected) return')
print("ROVEX_EXAM_DISTRIBUTION_OVERLAY_APPLIED")
