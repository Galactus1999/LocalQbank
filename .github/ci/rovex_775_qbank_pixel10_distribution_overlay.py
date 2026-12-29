#!/usr/bin/env python3
"""Phase 775: restore exam catalogue integrity, improve SS matching and apply Pixel 10 panel tones."""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

MARKER = "ROVEX_PHASE_775_QBANK_PIXEL10_CLASSIFIER_V1"

REPOSITORY_METHODS = '''    // ROVEX_PHASE_775_QBANK_PIXEL10_CLASSIFIER_V1
    private val classifier: ExamQBankClassificationEngine by lazy(LazyThreadSafetyMode.PUBLICATION) {
        ExamQBankClassificationEngine(groupsByExam)
    }

    fun allTopics(exam: QBankExamTrack): List<ExamQBankTopic> = topics.filter { it.exam == exam }

    fun classify(
        exam: QBankExamTrack,
        text: String,
        limit: Int = 1,
        requireSubtopicEvidence: Boolean = false,
        groupId: String? = null
    ): List<ExamQBankMatch> = classifier.classify(exam, text, limit, requireSubtopicEvidence, groupId)

    fun isCompatibleTrack(exam: QBankExamTrack, text: String): Boolean = classifier.isCompatibleTrack(exam, text)

    fun classifyGroup(exam: QBankExamTrack, text: String): ExamQBankGroupMatch? = classifier.classifyGroup(exam, text)

    fun hasValidCatalog(exam: QBankExamTrack): Boolean {
        val expected = when (exam) {
            QBankExamTrack.NEET_PG, QBankExamTrack.INI_CET -> 19 to 228
            QBankExamTrack.NEET_SS -> 15 to 149
            QBankExamTrack.INI_SS -> 51 to 283
        }
        val examGroups = groups(exam)
        val examTopics = allTopics(exam)
        return examGroups.size == expected.first && examTopics.size == expected.second &&
            examGroups.all { group -> group.topics.isNotEmpty() && group.topics.all { it.exam == exam && it.groupId == group.id } } &&
            examTopics.distinctBy { listOf(it.groupId, it.topic, it.subtopic) }.size == examTopics.size
    }

    fun hasRequiredGroups(exam: QBankExamTrack): Boolean = hasValidCatalog(exam) && when (exam) {
        QBankExamTrack.NEET_SS -> groups(exam).map { it.id }.toSet().containsAll(setOf("critical_care", "medical_oncology"))
        QBankExamTrack.INI_SS -> groups(exam).size == 51
        QBankExamTrack.NEET_PG, QBankExamTrack.INI_CET -> groups(exam).size == 19
    }

'''

INTEGRITY_INIT = '''
    init {
        check(groupMetadata.size == 104) { "Exam QBank group catalogue is incomplete: ${groupMetadata.size}/104 groups" }
        check(topics.size == 888) { "Exam QBank topic catalogue is incomplete: ${topics.size}/888 rows" }
        check(topics.all { it.keywords.isNotEmpty() }) { "Exam QBank topic catalogue contains an empty keyword set" }
        check(topics.distinctBy { listOf(it.exam.name, it.groupId, it.topic, it.subtopic) }.size == topics.size) {
            "Exam QBank topic catalogue contains duplicate topic/subtopic keys"
        }
        QBankExamTrack.values().forEach { exam ->
            check(hasValidCatalog(exam)) { "Invalid ${exam.label} QBank catalogue; refusing to build a misleading distribution" }
        }
    }

'''

PIXEL_PALETTE = '''    /** Pixel 10-inspired Material 3 palette: vivid Indigo, Arctic Cyan, Orchid and Lime. */
    private fun pixel(d: Boolean) = if (!d) roles(
        bg = rgb(247,248,255), surface = rgb(255,255,255), container = rgb(229,234,255), elevated = rgb(255,255,255),
        primary = rgb(79,70,229), onPrimary = Color.WHITE, primaryContainer = rgb(224,231,255), onPrimaryContainer = rgb(30,27,75),
        secondary = rgb(8,145,178), tertiary = rgb(219,39,119), onSurface = rgb(20,24,39), onVariant = rgb(67,72,97),
        outline = rgb(169,174,199), outlineStrong = rgb(106,112,148),
        success = rgb(21,128,61), onSuccess = Color.WHITE, successContainer = rgb(220,252,231), onSuccessContainer = rgb(20,83,45),
        error = rgb(220,38,38), onError = Color.WHITE, errorContainer = rgb(254,226,226), onErrorContainer = rgb(127,29,29),
        warning = rgb(217,119,6), onWarning = rgb(66,32,6), warningContainer = rgb(255,237,213), onWarningContainer = rgb(124,45,18),
        info = rgb(3,105,161), infoContainer = rgb(224,242,254), selected = rgb(224,231,255),
        nav = rgb(249,250,255), navSelected = rgb(224,231,255), navOn = rgb(30,27,75)
    ) else roles(
        bg = rgb(8,10,20), surface = rgb(16,18,32), container = rgb(31,37,70), elevated = rgb(39,42,66),
        primary = rgb(165,180,252), onPrimary = rgb(30,27,75), primaryContainer = rgb(54,49,126), onPrimaryContainer = rgb(224,231,255),
        secondary = rgb(103,232,249), tertiary = rgb(249,168,212), onSurface = rgb(248,249,255), onVariant = rgb(199,204,226),
        outline = rgb(87,94,130), outlineStrong = rgb(132,143,184),
        success = rgb(134,239,172), onSuccess = rgb(13,61,34), successContainer = rgb(22,77,49), onSuccessContainer = rgb(220,252,231),
        error = rgb(252,165,165), onError = rgb(69,10,10), errorContainer = rgb(88,28,28), onErrorContainer = rgb(254,226,226),
        warning = rgb(253,186,116), onWarning = rgb(69,26,3), warningContainer = rgb(92,49,15), onWarningContainer = rgb(255,237,213),
        info = rgb(125,211,252), infoContainer = rgb(15,59,86), selected = rgb(54,49,126),
        nav = rgb(8,10,20), navSelected = rgb(54,49,126), navOn = rgb(224,231,255)
    )

'''

DASHBOARD_SURFACES = '''    /** Pixel 10 panel accents; solid Pixel 10 dashboard panels use six distinct chromatic hues. */
    fun dashboardAccent(context: Context, variant: Int): Int {
        if (ThemeManager.get(context) == ThemeManager.PIXEL) {
            val roles = ThemeManager.colorRoles(context)
            val accents = intArrayOf(roles.primary, roles.secondary, roles.tertiary, roles.info, roles.success, roles.warning)
            return accents[((variant % accents.size) + accents.size) % accents.size]
        }
        val accents = intArrayOf(
            Color.rgb(72, 132, 255), Color.rgb(20, 178, 164), Color.rgb(255, 112, 132),
            Color.rgb(160, 122, 245), Color.rgb(111, 190, 112), Color.rgb(255, 180, 66)
        )
        return accents[((variant % accents.size) + accents.size) % accents.size]
    }

    /**
     * Produces a visibly chromatic whole-panel fill while preserving readable foreground contrast.
     * The bounded search runs only when a panel is bound, never during drawing or animation.
     */
    private fun pixelPanelFill(base: Int, accent: Int, foreground: Int, dark: Boolean): Int {
        fun mix(fraction: Float): Int {
            val t = fraction.coerceIn(0f, 1f)
            fun channel(shift: Int): Int {
                val a = (base ushr shift) and 255
                val b = (accent ushr shift) and 255
                return (a + (b - a) * t).toInt().coerceIn(0, 255)
            }
            return Color.rgb(channel(16), channel(8), channel(0))
        }
        val foregroundLuminance = RovexContrastPolicy.relativeLuminance(foreground)
        val baseIsLighter = RovexContrastPolicy.relativeLuminance(base) > foregroundLuminance
        fun readable(color: Int): Boolean {
            val luminance = RovexContrastPolicy.relativeLuminance(color)
            val remainsOnTextOppositeSide = if (baseIsLighter) luminance > foregroundLuminance else luminance < foregroundLuminance
            return remainsOnTextOppositeSide && RovexContrastPolicy.contrastRatio(foreground, color) >= 4.6
        }
        // Strongest safe tint first. A 2% decrement is deterministic and bounded (18 samples).
        for (step in 18 downTo 1) {
            val candidate = mix(step * if (dark) .045f else .035f)
            if (readable(candidate)) return candidate
        }
        return base
    }

    private fun dashboardPanel(context: Context, radiusDp: Float, variant: Int, feature: Boolean): Drawable {
        val density = context.resources.displayMetrics.density
        val radius = radiusPx(context, radiusDp)
        val roles = ThemeManager.colorRoles(context)
        val pixel = ThemeManager.get(context) == ThemeManager.PIXEL
        val accent = dashboardAccent(context, variant)
        val dark = ThemeManager.isDark(context)
        if (pixel) {
            val fill = pixelPanelFill(roles.surfaceContainer, accent, roles.onSurface, dark)
            return GradientDrawable().apply {
                setColor(fill)
                cornerRadius = radius
                setStroke((density * if (feature) 1.8f else 1.4f).toInt().coerceAtLeast(1), accent)
            }
        }
        val base = glass(context, radiusDp, true)
        val alpha = when {
            feature && dark -> 76
            feature -> 54
            dark -> 54
            else -> 36
        }
        val wash = GradientDrawable(GradientDrawable.Orientation.TL_BR, intArrayOf(
            Color.argb(alpha, Color.red(accent), Color.green(accent), Color.blue(accent)),
            Color.argb(alpha * 3 / 4, Color.red(accent), Color.green(accent), Color.blue(accent)),
            Color.TRANSPARENT
        )).apply { cornerRadius = radius }
        val rimAlpha = if (dark) 112 else 82
        val rim = GradientDrawable().apply {
            setColor(Color.TRANSPARENT)
            cornerRadius = radius
            setStroke((density * if (feature) 1.55f else 1.2f).toInt().coerceAtLeast(1),
                Color.argb(rimAlpha, Color.red(accent), Color.green(accent), Color.blue(accent)))
        }
        return LayerDrawable(arrayOf(base, wash, rim))
    }

'''

MEDICAL_LOAD = '''    private fun load(context: Context): List<MedicalTaxonomyNode> {
        val loaded = try {
            context.assets.open("medical_taxonomy.tsv").bufferedReader().useLines { lines ->
                lines.drop(1).filter(String::isNotBlank).mapIndexed { index, line ->
                    val p = line.split('\\t')
                    check(p.size == 6 && p.all { it.isNotBlank() }) {
                        "Malformed medical_taxonomy.tsv row ${index + 2}"
                    }
                    MedicalTaxonomyNode(
                        subject = p[0].trim(),
                        topic = p[1].trim(),
                        subtopic = p[2].trim(),
                        deepTopics = p[3].split('|').map(String::trim).filter(String::isNotBlank),
                        aliases = p[4].split('|').map(String::trim).filter(String::isNotBlank),
                        canonicalId = p[5].trim()
                    )
                }.toList()
            }
        } catch (error: Exception) {
            throw IllegalStateException("Unable to load the canonical medical curriculum taxonomy", error)
        }
        check(loaded.size >= 121 && loaded.map { it.subject }.distinct().size == 19) {
            "The canonical medical curriculum must retain all 19 subjects and at least 121 nodes"
        }
        check(loaded.map { it.conceptId }.distinct().size == loaded.size) {
            "The canonical medical curriculum contains duplicate concept IDs"
        }
        return loaded
    }
'''


def replace_once(path: Path, old: str, new: str, label: str) -> None:
    text = path.read_text(encoding="utf-8")
    count = text.count(old)
    if count == 0:
        if new in text:
            return
        raise RuntimeError(f"{label}: expected source anchor not found in {path}")
    if count != 1:
        raise RuntimeError(f"{label}: expected one anchor in {path}, found {count}")
    path.write_text(text.replace(old, new, 1), encoding="utf-8")



def replace_all(path: Path, old: str, new: str, label: str) -> None:
    text = path.read_text(encoding="utf-8")
    count = text.count(old)
    if count == 0:
        if new in text:
            return
        raise RuntimeError(f"{label}: expected source anchor not found in {path}")
    path.write_text(text.replace(old, new), encoding="utf-8")

def replace_region(path: Path, start: str, end: str, replacement: str, marker: str, label: str) -> None:
    text = path.read_text(encoding="utf-8")
    if marker in text:
        return
    start_at = text.find(start)
    end_at = text.find(end, start_at + len(start)) if start_at >= 0 else -1
    if start_at < 0 or end_at < 0:
        raise RuntimeError(f"{label}: region anchors not found in {path}")
    text = text[:start_at] + replacement + text[end_at:]
    path.write_text(text, encoding="utf-8")


def copy_payload(repo_root: Path, project: Path, name: str, destination: Path) -> None:
    source = repo_root / ".github/ci/payloads" / name
    if not source.is_file():
        raise RuntimeError(f"Missing Phase 775 payload: {source}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, destination)


def patch_group_asset(path: Path) -> None:
    lines = path.read_text(encoding="utf-8").splitlines()
    updated = []
    for line in lines:
        if line.startswith("INI_SS\tanaesthesiology\t"):
            fields = line.split("\t")
            fields[2] = "Onco-Anaesthesia & Trauma Anaesthesia"
            line = "\t".join(fields)
        elif line.startswith("INI_SS\tpsychiatry\t"):
            fields = line.split("\t")
            fields[2] = "Forensic & Psychosomatic Psychiatry"
            line = "\t".join(fields)
        elif line.startswith("INI_CET\tradiodiagnosis\t"):
            if len(line.split("\t")) == 4:
                line += "\t"  # preserve the intentionally empty fifth course column
        updated.append(line)
    path.write_text("\n".join(updated) + "\n", encoding="utf-8")

    rows = [line.split("\t", 4) for line in updated[1:] if line.strip()]
    if len(rows) != 104 or any(len(row) != 5 for row in rows):
        raise RuntimeError("exam_qbank_groups.tsv must retain 104 fixed-width group rows")
    expected_names = {
        ("INI_SS", "anaesthesiology"): "Onco-Anaesthesia & Trauma Anaesthesia",
        ("INI_SS", "psychiatry"): "Forensic & Psychosomatic Psychiatry",
    }
    for row in rows:
        key = (row[0], row[1])
        if key in expected_names and row[2] != expected_names[key]:
            raise RuntimeError(f"INI-SS group label mismatch for {key}")


def patch_lottie(raw_dir: Path) -> None:
    old = raw_dir / "rovex_gone_cube_panels.json"
    new = raw_dir / "rovex_pixel10_panels.json"
    if new.is_file():
        if old.exists():
            old.unlink()
        return
    if not old.is_file():
        raise RuntimeError("Pixel cube Lottie source asset is missing")
    data = json.loads(old.read_text(encoding="utf-8"))
    panel_rgb = [(78, 83, 194), (166, 218, 233), (190, 218, 122), (82, 91, 108)]

    def rgba(rgb: tuple[int, int, int], factor: float) -> list[float]:
        return [round(max(0, min(255, channel * factor)) / 255, 6) for channel in rgb] + [1.0]

    layers = data.get("layers", [])
    if len(layers) != 9:
        raise RuntimeError(f"Expected 9 Pixel cube panels, found {len(layers)}")
    for index, layer in enumerate(layers):
        base = panel_rgb[index % len(panel_rgb)]
        for group in layer.get("shapes", []):
            for item in group.get("it", []):
                if item.get("ty") == "fl" and isinstance(item.get("c"), dict):
                    name = item.get("nm", "").lower()
                    factor = 0.82 if "right" in name else 1.10 if "top" in name else 1.0
                    item["c"]["k"] = rgba(base, factor)
        layer["nm"] = f"Pixel 10 panel {index + 1}"
    data["nm"] = "Rovex Pixel 10 Panels"
    new.write_text(json.dumps(data, separators=(",", ":")) + "\n", encoding="utf-8")
    old.unlink()


def apply(project: Path, repo_root: Path) -> None:
    app = project / "app"
    java = app / "src/main/java/com/localqbank/library"
    tests = app / "src/test/java/com/localqbank/library"
    assets = app / "src/main/assets"
    raw = app / "src/main/res/raw"
    build_file = app / "build.gradle.kts"
    repo_file = java / "ExamQBankDistributionRepository.kt"
    activity_file = java / "ExamQBankDistributionActivity.kt"
    medical_file = java / "MedicalTaxonomyRepository.kt"
    palette_file = java / "RovexPremiumPalette.kt"
    theme_manager = java / "ThemeManager.kt"
    visual_style = java / "RovexVisualSurfaceStyle.kt"
    profile_file = java / "RovexThemeProfile.kt"
    settings_file = java / "SettingsScreen.kt"
    home_file = java / "RovexHomeRevolution.kt"

    required = [repo_file, activity_file, medical_file, palette_file, theme_manager, visual_style,
                profile_file, settings_file, home_file, assets / "exam_qbank_groups.tsv",
                assets / "exam_qbank_distribution.tsv", build_file]
    missing = [str(path) for path in required if not path.is_file()]
    if missing:
        raise RuntimeError("Phase 775 source baseline incomplete: " + ", ".join(missing))
    old_lottie = raw / "rovex_gone_cube_panels.json"
    new_lottie = raw / "rovex_pixel10_panels.json"
    if not old_lottie.is_file() and not new_lottie.is_file():
        raise RuntimeError("Pixel cube Lottie source asset is missing")

    version = build_file.read_text(encoding="utf-8")
    baseline_version = 'versionCode = 845' in version and 'versionName = "8.3.759"' in version
    patched_version = 'versionCode = 846' in version and 'versionName = "8.3.760"' in version
    if not (baseline_version or patched_version):
        raise RuntimeError("Phase 775 expects source baseline 8.3.759/845 or its own patched version 8.3.760/846")

    # The current INI-CET Radiodiagnosis row has an intentionally blank fifth field.
    # Preserve it: Kotlin split() without a positive limit previously dropped the group.
    repo_text = repo_file.read_text(encoding="utf-8")
    plain_split_count = repo_text.count("val p = line.split('\\t')")
    bounded_split_count = repo_text.count("val p = line.split('\\t', limit = 5)")
    if plain_split_count == 2:
        repo_text = repo_text.replace("val p = line.split('\\t')", "val p = line.split('\\t', limit = 5)")
        repo_file.write_text(repo_text, encoding="utf-8")
    elif plain_split_count != 0 or bounded_split_count != 2:
        raise RuntimeError("Unexpected QBank TSV parser shape; refusing a broad replacement")

    group_anchor = '''    private val groupsByExam: Map<QBankExamTrack, List<ExamQBankGroup>> by lazy(LazyThreadSafetyMode.PUBLICATION) {
        QBankExamTrack.values().associateWith(::buildGroups)
    }

'''
    if "check(groupMetadata.size == 104)" not in repo_file.read_text(encoding="utf-8"):
        replace_once(repo_file, group_anchor, group_anchor + INTEGRITY_INIT, "catalog integrity gate")
    if MARKER not in repo_file.read_text(encoding="utf-8"):
        replace_region(repo_file, "    private data class GroupEvidence", "    companion object {", REPOSITORY_METHODS,
                       MARKER, "repository classifier extraction")
    repo_text = repo_file.read_text(encoding="utf-8")
    if 'Regex("\\\\band\\\\b")' not in repo_text:
        replace_once(repo_file,
            '''        internal fun normalize(value: String): String = value.lowercase(Locale.ROOT)
            .replace('&', ' ')
            .replace(Regex("[^a-z0-9]+"), " ")
''',
            '''        internal fun normalize(value: String): String = value.lowercase(Locale.ROOT)
            .replace('&', ' ')
            .replace(Regex("\\\\band\\\\b"), " ")
            .replace(Regex("[^a-z0-9]+"), " ")
''', "normalization aliases")
    if "internal fun containsPhrase" not in repo_text:
        replace_once(repo_file, "        private fun containsPhrase(hay: String, term: String): Boolean =",
                     "        internal fun containsPhrase(hay: String, term: String): Boolean =", "classifier phrase helper visibility")
    copy_payload(repo_root, project, "ExamQBankClassificationEngine.kt", java / "ExamQBankClassificationEngine.kt")

    # Restore the 19-subject MBBS track and repair specialty-scoped SS matching.
    activity_text = activity_file.read_text(encoding="utf-8")
    if "ROVEX_M19_SUBJECT_RUNTIME_DISTRIBUTOR_V1" not in activity_text:
        replace_once(activity_file,
            '''        val catalog = ExamQBankDistributionRepository.get(applicationContext)
        val medicalTaxonomy = if (active == QBankExamTrack.NEET_PG || active == QBankExamTrack.INI_CET) MedicalTaxonomyRepository.get(applicationContext) else null
''',
            '''        val catalog = ExamQBankDistributionRepository.get(applicationContext)
        if (!catalog.hasRequiredGroups(active)) throw IllegalStateException("The ${active.label} topic catalogue failed its integrity check")
        val medicalTaxonomy = if (active == QBankExamTrack.NEET_PG || active == QBankExamTrack.INI_CET) MedicalTaxonomyRepository.get(applicationContext) else null
        if (medicalTaxonomy != null && !medicalTaxonomy.hasValidCurriculum()) {
            throw IllegalStateException("The original 19-subject MBBS curriculum catalogue is incomplete or corrupted")
        }
''', "selected-track catalogue validation")
        replace_once(activity_file,
            '''                val matches = catalog.classify(active, metadata, 10)
                topicMatches[row.testId] = matches.filter { it.topic.groupId == group.id }.map { it.topic.topic }.toSet()
                val matchedNodes = matches.filter { it.topic.groupId == group.id }
                subtopicTopics[row.testId] = matchedNodes.map { it.topic.subtopic to it.topic.topic }
''',
            '''                val matches = catalog.classify(active, metadata, 10, groupId = group.id)
                topicMatches[row.testId] = matches.map { it.topic.topic }.toSet()
                // Subtopic mapping must have direct child evidence; a broad parent topic
                // label must never populate every child row in the selected specialty.
                val subtopicMatches = catalog.classify(active, metadata, 10, requireSubtopicEvidence = true, groupId = group.id)
                subtopicTopics[row.testId] = subtopicMatches.map { it.topic.subtopic to it.topic.topic }
''', "specialty-scoped topic/subtopic assignment")
    # Keep the tracked runtime and staged source ZIP on the same subject-routing contract.
    # Older source archives use a ranked result; the current V1 runtime uses classify(..., 1).
    activity_text = activity_file.read_text(encoding="utf-8")
    if "import java.util.Locale" not in activity_text:
        replace_once(activity_file, "import android.widget.TextView\n",
                     "import android.widget.TextView\nimport java.util.Locale\n", "MBBS fallback locale import")
    if "internal fun resolveSubjectOnlyMbbsSubject(" not in activity_text:
        subject_fallback = r'''/**
 * Subject-only imported QBanks remain visible in their unique MBBS lane.
 * This returns only a subject; topic/subtopic placement still requires specific taxonomy evidence.
 */
internal fun resolveSubjectOnlyMbbsSubject(subjects: List<String>, metadata: String): String? {
    fun normalize(value: String) = value.lowercase(Locale.ROOT)
        .replace(Regex("[^a-z0-9]+"), " ")
        .replace(Regex("\\s+"), " ")
        .trim()
    val hay = " ${normalize(metadata)} "
    val ranked = subjects.mapNotNull { subject ->
        val aliases = buildList {
            add(subject)
            when {
                subject.contains("forensic", true) -> addAll(listOf("FMT", "forensic medicine"))
                subject.contains("community", true) -> addAll(listOf("PSM", "preventive and social medicine", "public health"))
                subject.contains("medicine", true) && !subject.contains("forensic", true) -> addAll(listOf("general medicine", "internal medicine"))
                subject.contains("paediatric", true) || subject.contains("pediatric", true) -> addAll(listOf("paediatrics", "pediatrics", "child health"))
                subject.contains("dermat", true) -> addAll(listOf("DVL", "skin and venereal disease"))
                subject.contains("psychiat", true) -> add("mental health")
                subject.contains("orthop", true) -> addAll(listOf("orthopaedics", "orthopedics", "ortho"))
                subject.equals("ENT", true) -> addAll(listOf("otorhinolaryngology", "ear nose throat"))
                subject.contains("ophthalm", true) -> add("eye")
                subject.contains("obstetric", true) || subject.contains("gynaec", true) || subject.contains("gynecol", true) ->
                    addAll(listOf("obgyn", "ob gyn", "obstetrics", "gynaecology", "gynecology"))
                subject.contains("anaest", true) || subject.contains("anest", true) ->
                    addAll(listOf("anaesthesia", "anesthesia", "anaesthesiology", "anesthesiology"))
                subject.contains("radiodiagn", true) || subject.equals("radiology", true) ->
                    addAll(listOf("radiodiagnosis", "radio diagnosis", "radiology", "diagnostic imaging"))
                subject.contains("microbio", true) -> addAll(listOf("bacteriology", "virology", "parasitology"))
                subject.contains("pathology", true) -> add("histopathology")
                subject.contains("surgery", true) -> add("general surgery")
            }
        }.map(::normalize).filter { it.length >= 3 }.distinct()
        val score = aliases.filter { alias -> hay.contains(" $alias ") }.maxOfOrNull { it.length }
        score?.let { subject to it }
    }.sortedWith(compareByDescending<Pair<String, Int>> { it.second }.thenBy { it.first })
    val winner = ranked.firstOrNull() ?: return null
    if (ranked.getOrNull(1)?.second == winner.second) return null
    return winner.first
}

'''
        # Source ZIPs are versioned independently from the overlay repository. The
        # activity may extend Activity, ComponentActivity, or another AndroidX base;
        # insert by the stable class declaration prefix rather than a stale superclass.
        import re
        activity_text = activity_file.read_text(encoding="utf-8")
        class_match = re.search(r"(?m)^class ExamQBankDistributionActivity\\s*:", activity_text)
        if class_match is None:
            raise RuntimeError(
                "MBBS subject-only resolver: unsupported staged activity declaration; "
                "expected a top-level ExamQBankDistributionActivity class. "
                f"Found declaration candidates: "
                f"{[line.strip() for line in activity_text.splitlines() if 'ExamQBankDistributionActivity' in line][:8]}"
            )
        activity_file.write_text(
            activity_text[:class_match.start()] + subject_fallback + activity_text[class_match.start():],
            encoding="utf-8"
        )
    activity_text = activity_file.read_text(encoding="utf-8")
    v1_old = '''                val subject = taxonomy.classify(metadata, 1).firstOrNull()?.node?.subject
                subject?.let { it to row }
'''
    v1_new = '''                val subject = taxonomy.classify(metadata, 1).firstOrNull()?.node?.subject
                    ?: resolveSubjectOnlyMbbsSubject(taxonomy.subjects(), metadata)
                subject?.let { it to row }
'''
    ranked_old = '''                val subject = ranked.firstOrNull()?.node?.subject ?: return@mapNotNull null
'''
    ranked_new = '''                val subject = ranked.firstOrNull()?.node?.subject
                    ?: resolveSubjectOnlyMbbsSubject(taxonomy.subjects(), metadata)
                    ?: return@mapNotNull null
'''
    if v1_old in activity_text:
        replace_once(activity_file, v1_old, v1_new, "V1 MBBS subject-only import fallback")
    elif ranked_old in activity_text:
        replace_once(activity_file, ranked_old, ranked_new, "ranked MBBS subject-only import fallback")
    elif "resolveSubjectOnlyMbbsSubject(taxonomy.subjects(), metadata)" not in activity_text:
        raise RuntimeError("MBBS subject-routing source shape is unknown; refusing a silent no-op")


    if "fun hasValidCurriculum()" not in medical_file.read_text(encoding="utf-8"):
        replace_once(medical_file,
            "    fun subjects(): List<String> = nodes.map { it.subject }.distinct()\n",
            "    fun subjects(): List<String> = nodes.map { it.subject }.distinct()\n    fun hasValidCurriculum(): Boolean = nodes.size >= 121 && subjects().size == 19 &&\n        nodes.all { it.subject.isNotBlank() && it.topic.isNotBlank() && it.subtopic.isNotBlank() && it.conceptId.isNotBlank() } &&\n        nodes.map { it.conceptId }.distinct().size == nodes.size\n", "MBBS taxonomy integrity API")
    replace_region(medical_file, "    private fun load(context: Context): List<MedicalTaxonomyNode> {", "    companion object {", MEDICAL_LOAD,
                   "check(loaded.size >= 121", "strict MBBS taxonomy parser")

    # The root catalogue is also updated by Phase 746; patch both its copy and the staged source copy.
    patch_group_asset(assets / "exam_qbank_groups.tsv")

    # Pixel 10 product colours inform the panel palette; warning amber remains only a semantic warning role.
    replace_once(medical_file,
        '''                val terms = (listOf(node.topic, node.subtopic) + node.deepTopics + node.aliases)
                    .map(::normalize).filter { it.length >= 2 }.distinct()
''',
        '''                // A subject label repeated as a node alias is not child-level evidence.
                val terms = (listOf(node.topic, node.subtopic) + node.deepTopics + node.aliases)
                    .map(::normalize).filter { it.length >= 2 && it != normalize(node.subject) }.distinct()
''',
        "exclude subject-only aliases from child evidence")

    replace_region(palette_file,
        "    /** Pixel Material 3 Expressive: vivid blue, teal, coral and amber over chromatic surfaces. */",
        "    private fun clinical(d: Boolean)", PIXEL_PALETTE,
        "Pixel 10-inspired Material 3 palette", "Pixel 10 palette")
    # Dynamic wallpaper tones must preserve a contrast reserve before the gradient is rasterized.
    replace_once(
        palette_file,
        '''        fun readable(candidate: Int, background: Int, stableFallback: Int): Int {
            if (RovexContrastPolicy.contrastRatio(candidate, background) >= 4.5) return candidate
            if (RovexContrastPolicy.contrastRatio(stableFallback, background) >= 4.5) return stableFallback
            return RovexContrastPolicy.onColor(background)
        }
''',
        '''        fun readable(candidate: Int, background: Int, stableFallback: Int, minimum: Double = 4.5): Int {
            if (RovexContrastPolicy.contrastRatio(candidate, background) >= minimum) return candidate
            if (RovexContrastPolicy.contrastRatio(stableFallback, background) >= minimum) return stableFallback
            return RovexContrastPolicy.onColor(background)
        }
''',
        "dynamic palette contrast threshold parameter",
    )
    replace_once(
        palette_file,
        "            onSurface = readable(onSurfaceCandidate, surface, fallback.onSurface),",
        "            // ROVEX_PIXEL_DYNAMIC_SURFACE_CONTRAST_GUARD_V776: reserve headroom for rendered gradients.\n            onSurface = readable(onSurfaceCandidate, surface, fallback.onSurface, minimum = 4.6),",
        "dynamic Pixel onSurface contrast reserve",
    )
    replace_once(
        visual_style,
        "RovexContrastPolicy.contrastRatio(roles.onSurface, background) >= 4.5",
        "RovexContrastPolicy.contrastRatio(roles.onSurface, background) >= 4.6",
        "Pixel gradient endpoint contrast reserve",
    )
    replace_once(
        visual_style,
        '''        val chromatic = GradientDrawable(
            GradientDrawable.Orientation.TL_BR,
            intArrayOf(
                contrastSafeTint(proposedPrimary),
                contrastSafeTint(proposedSecondary),
                contrastSafeTint(proposedTertiary),
                roles.surface
            )
        ).apply {
''',
        '''        // Android interpolates gradient stops in the rendered shader. Individually safe
        // endpoints are not sufficient: encoded-sRGB interpolation can dip below the
        // contrast threshold between stops. Validate the complete interpolation path and
        // reduce tint strength uniformly until every segment has a 0.1:1 safety reserve.
        val originalStops = intArrayOf(
            contrastSafeTint(proposedPrimary),
            contrastSafeTint(proposedSecondary),
            contrastSafeTint(proposedTertiary),
            roles.surface
        )
        fun gradientMeetsContrastBudget(stops: IntArray): Boolean {
            for (segment in 0 until stops.lastIndex) {
                for (sample in 1 until 65) {
                    val rendered = mix(stops[segment], stops[segment + 1], sample / 64f)
                    if (RovexContrastPolicy.contrastRatio(roles.onSurface, rendered) < 4.6) return false
                }
            }
            return true
        }
        var contrastSafeStops = originalStops
        if (!gradientMeetsContrastBudget(originalStops)) {
            var low = 0f
            var high = 1f
            repeat(24) {
                val strength = (low + high) * .5f
                val candidateStops = originalStops.mapIndexed { index, color ->
                    if (index == originalStops.lastIndex) roles.surface
                    else mix(roles.surface, color, strength)
                }.toIntArray()
                if (gradientMeetsContrastBudget(candidateStops)) low = strength else high = strength
            }
            contrastSafeStops = originalStops.mapIndexed { index, color ->
                if (index == originalStops.lastIndex) roles.surface
                else mix(roles.surface, color, low)
            }.toIntArray()
        }
        val chromatic = GradientDrawable(
            GradientDrawable.Orientation.TL_BR,
            contrastSafeStops
        ).apply {
''',
        "Pixel gradient interpolation contrast validation",
    )
    replace_once(theme_manager,
        '''    /**
     * Four distinct semantic containers in Pixel mode: primary blue, information blue,
     * success green and warning amber. Avoid neutral surface aliases in accent slots.
     */
''',
        "    /** Four Pixel 10 panel tones: Indigo, Frost, Lemongrass and Obsidian. */\n", "Pixel 10 panel role description")
    replace_once(theme_manager,
        "            PIXEL -> when(i){0->roles.primaryContainer;1->roles.infoContainer;2->roles.successContainer;else->roles.warningContainer}\n",
        "            PIXEL -> when(i){0->roles.primaryContainer;1->roles.infoContainer;2->roles.successContainer;else->roles.surfaceContainer}\n", "Obsidian panel fill")
    replace_once(theme_manager,
        "            PIXEL -> when(i){0->roles.onPrimaryContainer;1->roles.info;2->roles.onSuccessContainer;else->roles.onWarningContainer}\n",
        "            PIXEL -> when(i){0->roles.onPrimaryContainer;1->RovexContrastPolicy.onColor(roles.infoContainer);2->roles.onSuccessContainer;else->roles.onSurface}\n", "Obsidian panel foreground")
    replace_region(visual_style,
        "    /**\n     * A restrained chromatic layer for dashboard panels.",
        "    fun homePanel(", DASHBOARD_SURFACES,
        "/** Pixel 10 panel accents", "solid Pixel 10 dashboard panels")
    replace_once(profile_file, 'key, "G-ONE Pixel"', 'key, "Pixel 10"', "Pixel 10 theme profile name")
    replace_once(profile_file, '0xFF00697D.toInt(), 0xFF7441C2.toInt()', '0xFF4E53C2.toInt(), 0xFF3B869D.toInt()', "Pixel 10 profile accent pair")
    replace_all(settings_file, "G-ONE Pixel, Light, Mint and AMOLED", "Pixel 10, Light, Mint and AMOLED", "Pixel theme settings title")
    replace_all(settings_file, '"G-ONE Pixel"', '"Pixel 10"', "Pixel theme settings label")
    replace_once(settings_file,
        '"G-ONE pixel-cube panels with a restrained red, yellow, orange and sky-blue palette"',
        '"Pixel 10-inspired panels in Indigo, Frost, Lemongrass and Obsidian"', "Pixel theme settings description")
    home_text = home_file.read_text(encoding="utf-8")
    home_text = home_text.replace("rovex_pixel_gone_cube_panels_v1", "rovex_pixel10_panels_v2")
    home_text = home_text.replace('val cacheKey = if (pixelCube) "pixel:pixel10-panels:v2"', 'val cacheKey = if (pixelCube) "rovex_pixel10_panels_v2"')
    home_text = home_text.replace("pixel:gone-cube-panels:v1", "pixel:pixel10-panels:v2")
    home_text = home_text.replace("R.raw.rovex_gone_cube_panels", "R.raw.rovex_pixel10_panels")
    home_file.write_text(home_text, encoding="utf-8")
    patch_lottie(raw)

    # Replace the old G-ONE source contracts with Pixel 10 and classification regressions.
    for name in (
        "RovexPixelColorIntensityRegressionTest.kt",
        "RovexGonePixelCubeThemeRegressionTest.kt",
        "RovexPixelExpressiveUiRegressionSourceTest.kt",
        "RovexThemeProfileTest.kt",
        "ExamQBankDistributionClassificationTest.kt",
    ):
        copy_payload(repo_root, project, name, tests / name)

    # Keep the pre-existing source contracts synchronized with this release.
    # Preserve the dynamic monotonic versionCode check; update only the expected label.
    for name in (
        "RovexPhase22HomeAndStudyToolsContractTest.kt",
        "RovexQBankExplorerAndInteractiveGraphContractTest.kt",
    ):
        contract = tests / name
        replace_once(
            contract,
            'versionName = \\"8.3.759\\"',
            'versionName = \\"8.3.760\\"',
            f"{name} source versionName contract",
        )

    # Exam-marker compatibility now belongs to the extracted classifier engine.
    # Keep the repository as a delegating facade and assert the actual owner.
    qbank_contract = tests / "RovexQBankExplorerAndInteractiveGraphContractTest.kt"
    qbank_source = qbank_contract.read_text(encoding="utf-8")
    old_marker_contract = '''        val repository = source("ExamQBankDistributionRepository.kt")
        assertTrue(repository.contains("hasBothMbbsMarkers"))
        assertTrue(repository.contains("(!hasIniCetMarker || hasBothMbbsMarkers)"))
        assertTrue(repository.contains("(!hasNeetPgMarker || hasBothMbbsMarkers)"))'''
    new_marker_contract = '''        val classifier = source("ExamQBankClassificationEngine.kt")
        assertTrue(classifier.contains("hasBothMbbsMarkers"))
        assertTrue(classifier.contains("(!hasIniCetMarker || hasBothMbbsMarkers)"))
        assertTrue(classifier.contains("(!hasNeetPgMarker || hasBothMbbsMarkers)"))'''
    if new_marker_contract not in qbank_source:
        if old_marker_contract in qbank_source:
            replace_once(qbank_contract, old_marker_contract, new_marker_contract,
                         "combined MBBS marker contract follows classifier ownership")
        else:
            if "combinedNeetPgAndIniCetImportsRemainVisibleInBothTracks" not in qbank_source:
                insert_anchor = '    @Test fun graphBoundsSortedSequenceBeforeTakingLastEvents() {\n'
                insert_block = '''    @Test fun combinedNeetPgAndIniCetImportsRemainVisibleInBothTracks() {
        val classifier = source("ExamQBankClassificationEngine.kt")
        assertTrue(classifier.contains("hasBothMbbsMarkers"))
        assertTrue(classifier.contains("(!hasIniCetMarker || hasBothMbbsMarkers)"))
        assertTrue(classifier.contains("(!hasNeetPgMarker || hasBothMbbsMarkers)"))
    }

'''
                replace_once(qbank_contract, insert_anchor, insert_block + insert_anchor,
                             "combined MBBS marker contract follows classifier ownership")

    # Bound this semantic-role assertion to forContext() itself. The following
    # Pixel fallback palette intentionally declares stable semantic roles.
    dynamic_pixel_contract = tests / "RovexPixelDynamicThemeTypographyRegressionSourceTest.kt"
    replace_once(
        dynamic_pixel_contract,
        'assertTrue(body.contains("contrastRatio(candidate, background) >= 4.5"))',
        'assertTrue(body.contains("fun readable(candidate: Int, background: Int, stableFallback: Int, minimum: Double = 4.5)"))\n        assertTrue(body.contains("contrastRatio(candidate, background) >= minimum"))',
        "dynamic palette uses the configurable contrast policy",
    )
    replace_once(
        dynamic_pixel_contract,
        'RovexContrastPolicy.contrastRatio(roles.onSurface, background) >= 4.5',
        'RovexContrastPolicy.contrastRatio(roles.onSurface, background) >= 4.6',
        "Pixel surface regression follows the 4.6 contrast reserve",
    )
    pixel_contract = tests / "RovexPixelDynamicThemeTypographyRegressionSourceTest.kt"
    replace_once(
        pixel_contract,
        'substringBefore("/** Pixel Material 3 Expressive")',
        'substringBefore("/** Pixel 10-inspired Material 3 palette")',
        "dynamic palette semantic-role test boundary",
    )

    replace_once(build_file, "versionCode = 845", "versionCode = 846", "source versionCode bump")
    replace_once(build_file, 'versionName = "8.3.759"', 'versionName = "8.3.760"', "source versionName bump")

    final_repo = repo_file.read_text(encoding="utf-8")
    if MARKER not in final_repo:
        raise RuntimeError("Phase 775 repository marker was not installed")
    if not (java / "ExamQBankClassificationEngine.kt").is_file():
        raise RuntimeError("Phase 775 classifier engine payload was not installed")
    if not (raw / "rovex_pixel10_panels.json").is_file():
        raise RuntimeError("Phase 775 Pixel 10 Lottie asset was not installed")
    if 'versionCode = 846' not in build_file.read_text(encoding="utf-8") or 'versionName = "8.3.760"' not in build_file.read_text(encoding="utf-8"):
        raise RuntimeError("Phase 775 source version did not advance to 8.3.760/846")
    final_activity = activity_file.read_text(encoding="utf-8")
    if "resolveSubjectOnlyMbbsSubject(taxonomy.subjects(), metadata)" not in final_activity:
        raise RuntimeError("Phase 775 failed to install the subject-only MBBS fallback in the final activity source")
    print(f"PASS: Phase 775 applied to {project}")


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("usage: rovex_775_qbank_pixel10_distribution_overlay.py PROJECT_DIR")
    project = Path(sys.argv[1]).resolve()
    repo_root = Path(__file__).resolve().parents[2]
    if not project.is_dir():
        raise SystemExit(f"project directory does not exist: {project}")
    apply(project, repo_root)


if __name__ == "__main__":
    main()
