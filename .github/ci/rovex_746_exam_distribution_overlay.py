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
    ("app/src/test/java/com/localqbank/library/ExamQBankMbbsDistributionRuntimeTest.kt", PROJECT / "app/src/test/java/com/localqbank/library/ExamQBankMbbsDistributionRuntimeTest.kt"),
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
    profile_source = profile_source.replace(profile_anchor, profile_replacement, 1)
    BEN_PROFILE.write_text(profile_source, encoding="utf-8")

if "NEET_SS(" not in profile_source or "INI_SS(" not in profile_source:
    raise SystemExit("ROVEX_EXAM_DISTRIBUTION_BEN_PROFILE_ENUM_POSTCONDITION_FAILED")


# Keep QBank's active exam lane aligned when the existing Adaptive Engine / Ben
# exam-profile selector changes the profile outside the QBank screen.
profile_sync_anchor = """fun setBenExamProfile(context: Context, profile: BenExamProfile) {
    context.applicationContext.getSharedPreferences(BEN_EXAM_PROFILE_PREFS,Context.MODE_PRIVATE)
        .edit().putString(BEN_EXAM_PROFILE_KEY,profile.name).apply()
}"""
profile_sync_replacement = """fun setBenExamProfile(context: Context, profile: BenExamProfile) {
    context.applicationContext.getSharedPreferences(BEN_EXAM_PROFILE_PREFS,Context.MODE_PRIVATE)
        .edit().putString(BEN_EXAM_PROFILE_KEY,profile.name).apply()
    QBankExamTrackStore.syncFromBenProfile(context, profile)
}"""
if "QBankExamTrackStore.syncFromBenProfile(context, profile)" not in profile_source:
    if profile_sync_anchor not in profile_source:
        raise SystemExit("ROVEX_EXAM_DISTRIBUTION_BEN_PROFILE_SYNC_ANCHOR_MISSING")
    profile_source = profile_source.replace(profile_sync_anchor, profile_sync_replacement, 1)
    BEN_PROFILE.write_text(profile_source, encoding="utf-8")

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
      '        sectionLabel("Exam & QBank","Choose the active preparation track. The same selection controls QBank distribution and Ben\'s exam framing.")\n'
      '        root.addView(category("Exam selection · ${QBankExamTrackStore.selected(activity)?.label ?: "Choose exam"}", "NEET-PG / INI-CET / NEET-SS / INI-SS", "◎", roleTint(2)) { showExamProfileDialog() })\n\n'
      '        sectionLabel("Appearance & Study","Core presentation, reading, sound and notification controls.")',
      'QBankExamTrackStore.selected(activity)')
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

# Strengthen the source contract: the destination alone is insufficient because
# MainQBankLibraryActivity intentionally redirects unless showImported=true.
patch("app/src/test/java/com/localqbank/library/RovexPhase22HomeAndStudyToolsContractTest.kt",
      '        assertTrue(home.contains("Intent(a, MainQBankLibraryActivity::class.java)"))',
      '        assertTrue(home.contains("Intent(a, MainQBankLibraryActivity::class.java)"))\n'
      '        assertTrue(home.contains("""putExtra("showImported", true)"""))',
      'home.contains("""putExtra("showImported", true)""")')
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

# Global progress cursor ownership must use the source ID already encoded in the cursor.
# The old lookup depended on a test row that may already be tombstoned/removed by deletion.
DELETION_MANAGER = PKG / "QBankSourceDeletionManager.kt"
deletion_source = DELETION_MANAGER.read_text(encoding="utf-8")
old_resume = """                val globalResumeBelongsToSource = db.rawQuery(
                    "SELECT EXISTS(SELECT 1 FROM test WHERE source_id=? AND id=substr(?,1,instr(?,'|')-1))",
                    arrayOf(sourceId.toString(), globalResume, globalResume)
                ).use { it.moveToFirst() && it.getInt(0) == 1 }
                val globalSolvedBelongsToSource = db.rawQuery(
                    "SELECT EXISTS(SELECT 1 FROM test WHERE source_id=? AND id=substr(?,1,instr(?,'|')-1))",
                    arrayOf(sourceId.toString(), globalSolved, globalSolved)
                ).use { it.moveToFirst() && it.getInt(0) == 1 }"""
new_resume = """                val globalResumeBelongsToSource = globalCursorBelongsToSource(sourceId, globalResume)
                val globalSolvedBelongsToSource = globalCursorBelongsToSource(sourceId, globalSolved)"""
if old_resume in deletion_source:
    deletion_source = deletion_source.replace(old_resume, new_resume, 1)
elif "globalCursorBelongsToSource(sourceId, globalResume)" not in deletion_source:
    raise SystemExit("ROVEX_EXAM_DISTRIBUTION_GLOBAL_CURSOR_OWNERSHIP_ANCHOR_MISSING")
helper_anchor = """    private fun progressMeta(key: String): String? = db.rawQuery("""
helper = """/**
     * Resolve cursor ownership using the relational test->source mapping while it exists.
     * The persisted source ID is the recovery fallback when a test row has already gone.
     * This mirrors the four-field cursor contract used by MainRepository and ProgressStore.
     */
    private fun globalCursorBelongsToSource(sourceId: Long, value: String): Boolean {
        if (sourceId <= 0L || value.isBlank()) return false
        val parts = value.split('|', limit = 4)
        val testId = parts.getOrNull(0)?.takeIf { it.isNotBlank() } ?: return false
        // The live relational test->source mapping is authoritative. The encoded source ID
        // is only a recovery fallback after the test row has been physically removed.
        val testOwner = db.rawQuery(
            "SELECT source_id FROM test WHERE id=? LIMIT 1",
            arrayOf(testId)
        ).use { cursor -> if (cursor.moveToFirst()) cursor.getLong(0) else null }
        return QBankProgressMetaOwnership.globalCursorBelongsToSource(sourceId, value, testOwner)
    }

"""
if "private fun globalCursorBelongsToSource" not in deletion_source:
    if helper_anchor not in deletion_source:
        raise SystemExit("ROVEX_EXAM_DISTRIBUTION_PROGRESS_META_ANCHOR_MISSING")
    deletion_source = deletion_source.replace(helper_anchor, helper + helper_anchor, 1)
# Keep the owner lookup and cursor clearing in one write transaction. This closes the
# TOCTOU window where a concurrent answer could replace the global cursor after the
# ownership decision but before the delete transaction commits.
cursor_reads = """                val globalResume = progressMeta("last_resume_global").orEmpty()
                val globalSolved = progressMeta("last_solved_global").orEmpty()
                val globalResumeBelongsToSource = globalCursorBelongsToSource(sourceId, globalResume)
                val globalSolvedBelongsToSource = globalCursorBelongsToSource(sourceId, globalSolved)"""
if cursor_reads in deletion_source:
    deletion_source = deletion_source.replace(cursor_reads, "", 1)

if "val globalResumeBelongsToSource = globalCursorBelongsToSource(" not in deletion_source:
    transaction_anchor = """                        db.beginTransactionNonExclusive()
                        transactionStarted = true
                        // Keep this set-based: large imports can have thousands of tests, and"""
    transaction_replacement = """                        db.beginTransactionNonExclusive()
                        transactionStarted = true
                        val globalResumeBelongsToSource = globalCursorBelongsToSource(
                            sourceId, progressMeta("last_resume_global").orEmpty()
                        )
                        val globalSolvedBelongsToSource = globalCursorBelongsToSource(
                            sourceId, progressMeta("last_solved_global").orEmpty()
                        )
                        // Keep this set-based: large imports can have thousands of tests, and"""
    if transaction_anchor not in deletion_source:
        raise SystemExit("ROVEX_EXAM_DISTRIBUTION_DELETE_TRANSACTION_ANCHOR_MISSING")
    deletion_source = deletion_source.replace(transaction_anchor, transaction_replacement, 1)
if "val globalResumeBelongsToSource = globalCursorBelongsToSource(" not in deletion_source:
    raise SystemExit("ROVEX_EXAM_DISTRIBUTION_CURSOR_OWNERSHIP_NOT_TRANSACTIONAL")
DELETION_MANAGER.write_text(deletion_source, encoding="utf-8")

# Centralize cursor ownership parsing so production cleanup and regression tests exercise
# the same rule. The fourth field proves that the third field is a source ID; in older
# three-field values the third field is a timestamp and must never be treated as an owner.
OWNERSHIP = PKG / "QBankProgressMetaOwnership.kt"
ownership_source = OWNERSHIP.read_text(encoding="utf-8")
old_owner_parse = "val explicitSourceId = parts.getOrNull(2)?.toLongOrNull()"
new_owner_parse = "val explicitSourceId = parts.getOrNull(2)?.takeIf { parts.size == 4 && parts.getOrNull(3)?.toLongOrNull() != null }?.toLongOrNull()"
if old_owner_parse in ownership_source:
    ownership_source = ownership_source.replace(old_owner_parse, new_owner_parse)
if ownership_source.count(new_owner_parse) < 2:
    raise SystemExit("ROVEX_EXAM_DISTRIBUTION_CURSOR_PARSE_POSTCONDITION_FAILED")
new_cursor_owner = """    /**
     * Global cursor ownership is explicit only in testId|position|sourceId|timestamp.
     * Older testId|position|timestamp values must resolve through the live test row.
     */
    internal fun globalCursorBelongsToSource(sourceId: Long, value: String, testOwnerSourceId: Long?): Boolean {
        if (sourceId <= 0L || value.isBlank()) return false
        val parts = value.split('|', limit = 4)
        if (parts.firstOrNull().isNullOrBlank()) return false
        val explicitSourceId = if (
            parts.size == 4 &&
            parts[1].toIntOrNull() != null &&
            parts[3].toLongOrNull() != null
        ) parts[2].toLongOrNull() else null
        // A live test->source relation outranks possibly stale metadata. Use the encoded
        // source ID only after the test row has been physically removed.
        return testOwnerSourceId?.let { it == sourceId } ?: (explicitSourceId == sourceId)
    }

"""
if "internal fun globalCursorBelongsToSource(" not in ownership_source:
    ownership_anchor = "internal object QBankProgressMetaOwnership {\n"
    if ownership_anchor not in ownership_source:
        raise SystemExit("ROVEX_EXAM_DISTRIBUTION_OWNERSHIP_OBJECT_ANCHOR_MISSING")
    ownership_source = ownership_source.replace(ownership_anchor, ownership_anchor + new_cursor_owner, 1)
OWNERSHIP.write_text(ownership_source, encoding="utf-8")

# Seed the regression through the authoritative QBankDb facade so the test and deletion
# implementation observe the same connection/transaction path.
DELETE_TEST = PROJECT / "app/src/androidTest/java/com/localqbank/library/QBankDeletionIsolationTest.kt"
delete_test_source = DELETE_TEST.read_text(encoding="utf-8")
old_seed = """        raw.execSQL("INSERT INTO progress_meta(meta_key,meta_value) VALUES('last_resume_global','delete-test|0|1|3000')")
        raw.execSQL("INSERT INTO progress_meta(meta_key,meta_value) VALUES('last_solved_global','delete-test|0|1|3000')")"""
new_seed = """        db.putProgressMeta("last_resume_global", "delete-test|0|1|3000")
        db.putProgressMeta("last_solved_global", "delete-test|0|1|3000")"""
if old_seed in delete_test_source:
    delete_test_source = delete_test_source.replace(old_seed, new_seed, 1)
elif new_seed not in delete_test_source:
    raise SystemExit("ROVEX_EXAM_DISTRIBUTION_DELETE_TEST_SEED_ANCHOR_MISSING")

DELETE_TEST.write_text(delete_test_source, encoding="utf-8")

patch("app/src/androidTest/java/com/localqbank/library/QBankDeletionIsolationTest.kt",
      "    fun deletePreservesUnrelatedGlobalResumeAndSolvedCursors() {",
      "    fun deletePreservesGlobalCursorsWhenEncodedSourceIdConflictsWithTestOwner() {",
      "deletePreservesGlobalCursorsWhenEncodedSourceIdConflictsWithTestOwner")

patch("app/src/test/java/com/localqbank/library/BenDeletionAiArchitectureRegressionTest.kt",
      """    @Test
    fun explicitSourceIdInLegacyValueWinsOverMissingTestRow() {
        assertTrue(QBankProgressMetaOwnership.legacyResumeKeyBelongsToSource(22L, "test-1|3|22|1700000000", null))
        assertFalse(QBankProgressMetaOwnership.legacyResumeKeyBelongsToSource(11L, "test-1|3|22|1700000000", null))
    }

""",
      """    @Test
    fun explicitSourceIdInLegacyValueWinsOverMissingTestRow() {
        assertTrue(QBankProgressMetaOwnership.legacyResumeKeyBelongsToSource(22L, "test-1|3|22|1700000000", null))
        assertFalse(QBankProgressMetaOwnership.legacyResumeKeyBelongsToSource(11L, "test-1|3|22|1700000000", null))
    }

    @Test
    fun globalCursorUsesLiveTestOwnerBeforeEncodedFallback() {
        val conflicting = "other-test|0|1|4000"
        assertTrue(QBankProgressMetaOwnership.globalCursorBelongsToSource(2L, conflicting, 2L))
        assertFalse(QBankProgressMetaOwnership.globalCursorBelongsToSource(1L, conflicting, 2L))

        val deletedTest = "deleted-test|0|1|4000"
        assertTrue(QBankProgressMetaOwnership.globalCursorBelongsToSource(1L, deletedTest, null))
        assertFalse(QBankProgressMetaOwnership.globalCursorBelongsToSource(2L, deletedTest, null))
        assertFalse(QBankProgressMetaOwnership.globalCursorBelongsToSource(2L, "legacy-test|0|2", null))
    }

""",
      "globalCursorUsesLiveTestOwnerBeforeEncodedFallback")

print("ROVEX_EXAM_DISTRIBUTION_OVERLAY_APPLIED")
