#!/usr/bin/env python3
"""Version-pinned v8.3.735 overlay: exam-specific QBank distribution."""
from pathlib import Path
import shutil
import sys
import re

ROOT = Path(__file__).resolve().parents[2]
PROJECT = Path(sys.argv[1]).resolve()
PKG = PROJECT / "app/src/main/java/com/localqbank/library"
ASSETS = PROJECT / "app/src/main/assets"
MANIFEST = PROJECT / "app/src/main/AndroidManifest.xml"
MAIN = PKG / "MainQBankLibraryActivity.kt"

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

if not MANIFEST.is_file() or not MAIN.is_file():
    raise SystemExit("ROVEX_EXAM_DISTRIBUTION_TARGET_MISSING: manifest or MainQBankLibraryActivity")

manifest = MANIFEST.read_text(encoding="utf-8")
activity_pattern = re.compile(r'(?m)^([ \t]*)<activity android:name="\.MainQBankLibraryActivity" android:exported="false"\s*/>')
if 'android:name=".ExamQBankDistributionActivity"' not in manifest:
    manifest, replacements = activity_pattern.subn(lambda m: m.group(1) + '<activity android:name=".ExamQBankDistributionActivity" android:exported="false" />\n' + m.group(0), manifest, count=1)
    if replacements != 1:
        raise SystemExit("ROVEX_EXAM_DISTRIBUTION_MANIFEST_ANCHOR_MISSING")
    MANIFEST.write_text(manifest, encoding="utf-8")

# Add exam profiles only if absent, preserving the existing Ben profile implementation.
BEN_PROFILE = PKG / "BenExamProfile.kt"
profile_source = BEN_PROFILE.read_text(encoding="utf-8")
if "NEET_SS(" not in profile_source:
    profile_anchor = '    NEET_PG("NEET-PG", "Indian postgraduate medical entrance exam; emphasize high-yield concepts, common distractors and NEET-PG-style recall/application."),\n    INI_CET("INI-CET",'
    profile_replacement = '    NEET_PG("NEET-PG", "Indian postgraduate medical entrance exam; emphasize high-yield concepts, common distractors and NEET-PG-style recall/application."),\n    NEET_SS("NEET-SS", "NBEMS NEET-SS; reason at PG-exit level within the selected super-specialty group, including feeder-specialty basics and subspecialty systems."),\n    INI_SS("INI-SS", "AIIMS INI-SS; emphasize the qualifying specialty general/basic component plus course-specific subspecialty systems, clinical cases, investigations and image interpretation."),\n    INI_CET("INI-CET",'
    if profile_anchor not in profile_source:
        raise SystemExit("ROVEX_EXAM_DISTRIBUTION_BEN_PROFILE_ANCHOR_MISSING")
    profile_source = profile_source.replace(profile_anchor, profile_replacement, 1)

# Keep the existing Settings exam-profile chooser as the single source of user intent.
# Its setter also updates the active QBank lane, without routing INI-CET into INI-SS.
def inject_profile_sync(source: str) -> str:
    if "QBankExamTrackStore.syncFromBenProfile" in source:
        return source
    match = re.search(r"fun\s+setBenExamProfile\s*\(([^)]*)\)\s*\{", source)
    if not match:
        raise SystemExit("ROVEX_EXAM_DISTRIBUTION_PROFILE_SETTER_MISSING")
    params = match.group(1)
    context_match = re.search(r"([A-Za-z_][A-Za-z0-9_]*)\s*:\s*Context", params)
    profile_match = re.search(r"([A-Za-z_][A-Za-z0-9_]*)\s*:\s*BenExamProfile", params)
    if not context_match or not profile_match:
        raise SystemExit("ROVEX_EXAM_DISTRIBUTION_PROFILE_SETTER_SIGNATURE_UNSUPPORTED")
    brace = match.end() - 1
    depth = 0
    close = None
    for index in range(brace, len(source)):
        if source[index] == "{":
            depth += 1
        elif source[index] == "}":
            depth -= 1
            if depth == 0:
                close = index
                break
    if close is None:
        raise SystemExit("ROVEX_EXAM_DISTRIBUTION_PROFILE_SETTER_UNBALANCED")
    statement = (
        "\n    QBankExamTrackStore.syncFromBenProfile("
        + context_match.group(1) + ", " + profile_match.group(1) + ")\n"
    )
    return source[:close] + statement + source[close:]

BEN_PROFILE.write_text(profile_source, encoding="utf-8")

# The profile setter may live beside the enum or in the settings implementation.
setter_files = []
for candidate in PKG.rglob("*.kt"):
    candidate_source = candidate.read_text(encoding="utf-8")
    if re.search(r"fun\s+setBenExamProfile\s*\(", candidate_source):
        setter_files.append((candidate, candidate_source))
if len(setter_files) != 1:
    raise SystemExit(f"ROVEX_EXAM_DISTRIBUTION_PROFILE_SETTER_COUNT: {len(setter_files)}")
setter_path, setter_source = setter_files[0]
setter_path.write_text(inject_profile_sync(setter_source), encoding="utf-8")

main = MAIN.read_text(encoding="utf-8")
anchor = """    override fun onCreate(b: Bundle?) {
        super.onCreate(b)
        SystemUi.immersive(this)"""
replacement = """    override fun onCreate(b: Bundle?) {
        super.onCreate(b)
        if (!intent.getBooleanExtra("showImported", false)) {
            startActivity(Intent(this, ExamQBankDistributionActivity::class.java))
            finish()
            return
        }
        SystemUi.immersive(this)"""
if "ExamQBankDistributionActivity::class.java" not in main:
    if anchor not in main:
        raise SystemExit("ROVEX_EXAM_DISTRIBUTION_MAIN_ACTIVITY_ANCHOR_MISSING")
    main = main.replace(anchor, replacement, 1)
    MAIN.write_text(main, encoding="utf-8")


# Fix global progress-cursor ownership using the persisted source ID carried by the
# cursor format. The previous SQL substring ownership check was fragile and left
# last_resume_global / last_solved_global pointing at a deleted test.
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
helper = """    /**
     * Global cursor values are stored as testId|position|sourceId|timestamp.
     * Prefer the explicit persisted owner; legacy two-field values resolve through test.id.
     * This avoids relying on SQLite substring coercion while deletion is tombstoning rows.
     */
    private fun globalCursorBelongsToSource(sourceId: Long, value: String): Boolean {
        val parts = value.split('|')
        val testId = parts.firstOrNull()?.takeIf { it.isNotBlank() } ?: return false
        val explicitSourceId = parts.getOrNull(2)?.toLongOrNull()
        if (explicitSourceId != null) return explicitSourceId == sourceId
        val testOwner = db.rawQuery(
            "SELECT source_id FROM test WHERE id=? LIMIT 1",
            arrayOf(testId)
        ).use { cursor -> if (cursor.moveToFirst()) cursor.getLong(0) else null }
        return QBankProgressMetaOwnership.legacyResumeKeyBelongsToSource(sourceId, value, testOwner)
    }

"""
if "private fun globalCursorBelongsToSource" not in deletion_source:
    if helper_anchor not in deletion_source: raise SystemExit("ROVEX_EXAM_DISTRIBUTION_PROGRESS_META_ANCHOR_MISSING")
    deletion_source=deletion_source.replace(helper_anchor,helper+helper_anchor,1)
DELETION_MANAGER.write_text(deletion_source,encoding="utf-8")



# Keep Settings as the existing source of exam-profile choices. Its chooser is enum-driven,
# so adding the two enum values above must surface them without a second settings UI.
SETTINGS_SCREEN = PKG / "SettingsScreen.kt"
settings_source = SETTINGS_SCREEN.read_text(encoding="utf-8")
if not re.search(r"enumValues<BenExamProfile>\(\)", settings_source):
    raise SystemExit("ROVEX_EXAM_DISTRIBUTION_SETTINGS_CHOOSER_NOT_ENUM_DRIVEN")

# Seed deletion regression cursors through the authoritative QBankDb facade, not a second
# raw SQLite handle. This makes the test exercise the same provider/connection path as deletion.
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
ownership_test = """    @Test
    fun globalCursorOwnershipUsesExplicitSourceIdEvenWhenTestLookupIsUnavailable() {
        assertTrue(QBankProgressMetaOwnership.legacyResumeKeyBelongsToSource(1L, "delete-test|0|1|3000", null))
        assertFalse(QBankProgressMetaOwnership.legacyResumeKeyBelongsToSource(2L, "delete-test|0|1|3000", null))
    }

"""
if "globalCursorOwnershipUsesExplicitSourceIdEvenWhenTestLookupIsUnavailable" not in delete_test_source:
    anchor_test = """    @Test
    fun deleteClearsOnlyDeletedSourcesGlobalResumeAndSolvedCursors() {"""
    if anchor_test not in delete_test_source:
        raise SystemExit("ROVEX_EXAM_DISTRIBUTION_DELETE_TEST_METHOD_ANCHOR_MISSING")
    delete_test_source = delete_test_source.replace(anchor_test, ownership_test + anchor_test, 1)
DELETE_TEST.write_text(delete_test_source, encoding="utf-8")

print("ROVEX_EXAM_DISTRIBUTION_OVERLAY_APPLIED")
