#!/usr/bin/env python3
"""Phase 779: evidence-aware 19-subject distribution and expressive Pixel theme."""
from __future__ import annotations
import sys
from pathlib import Path

MARKER = "ROVEX_PHASE_779_UNIVERSAL_MEDICAL_SUBJECT_DISTRIBUTOR_V1"
PALETTE_MARKER = "ROVEX_PIXEL_10_EXPRESSIVE_PALETTE_V779"
THEME_MARKER = "ROVEX_PIXEL_10_EXPRESSIVE_ACCENTS_V779"
SURFACE_MARKER = "ROVEX_PIXEL_10_EXPRESSIVE_PANELS_V779"

OLD_ACTIVITY = '''            val assignments = sourceRows.mapNotNull { row ->
                val metadata = "${row.source} ${row.path} ${row.name}"
                if (!catalog.isCompatibleTrack(active, metadata)) return@mapNotNull null
                val metadataSegments = buildList {
                    add(row.name); add(row.source)
                    row.path.split(pathSeparator).map(String::trim).filter { it.length >= 3 }.forEach(::add)
                }.distinct()
                val candidates = taxonomy.classify(metadata, 20) +
                    metadataSegments.flatMap { segment -> taxonomy.search(segment, 12) }
                // Merge by canonical concept using the strongest score and all matched evidence.
                val ranked = candidates.groupBy { it.node.conceptId }.values.map { variants ->
                    val best = variants.maxBy { it.score }
                    best.copy(matchedTerms = variants.flatMap { it.matchedTerms }.distinct())
                }.sortedWith(compareByDescending<MedicalTaxonomyMatch> { it.score }.thenBy { it.node.path })
                if (ranked.isEmpty()) return@mapNotNull null
                val subjectScores = ranked.groupBy { it.node.subject }.mapValues { (_, matches) ->
                    val specific = matches.filter(::hasSpecificTopicEvidence)
                    val evidence = (if (specific.isNotEmpty()) specific else matches)
                        .sortedByDescending { it.score }.take(3)
                    val best = evidence.firstOrNull()?.score ?: 0
                    best + evidence.drop(1).sumOf { it.score / 4 } + if (specific.isNotEmpty()) 24 else 0
                }.entries.sortedByDescending { it.value }
                val winner = subjectScores.firstOrNull() ?: return@mapNotNull null
                val runnerUp = subjectScores.getOrNull(1)
                if (runnerUp != null && winner.value - runnerUp.value < 18) {
                    // Mixed packs remain available in the unclassified/imported route.
                    return@mapNotNull null
                }
                val subject = winner.key
                val nodes = ranked.filter { it.node.subject == subject && hasSpecificTopicEvidence(it) }.map { it.node }
                topicMatches[row.testId] = nodes.map { it.topic }.toSet()
                subtopicTopics[row.testId] = ranked.asSequence()
                    .filter { it.node.subject == subject && hasSpecificSubtopicEvidence(it) }
                    .flatMap { match ->
                        (listOf(match.node.subtopic) + match.node.deepTopics).asSequence()
                            .filter { it.isNotBlank() }.map { it to match.node.topic }
                    }.distinct().toList()
                subject to row
            }
'''
NEW_ACTIVITY = '''            // ROVEX_PHASE_779_UNIVERSAL_MEDICAL_SUBJECT_DISTRIBUTOR_V1
            val distributor = MedicalSubjectDistributionEngine(taxonomy.subjects(), taxonomy.allNodes())
            val assignments = sourceRows.mapNotNull { row ->
                val metadata = "${row.source} ${row.path} ${row.name}"
                if (!catalog.isCompatibleTrack(active, metadata)) return@mapNotNull null
                val assignment = distributor.classify(row.path, row.name, row.source) ?: return@mapNotNull null
                topicMatches[row.testId] = assignment.topicNames
                subtopicTopics[row.testId] = assignment.subtopicTopics
                assignment.subject to row
            }
'''

PALETTE = '''    /** Pixel 10-inspired Material 3 palette: Indigo, Cyan, Orchid, Lime, Coral and Amber. */
    // ROVEX_PIXEL_10_EXPRESSIVE_PALETTE_V779
    private fun pixel(d: Boolean) = if (!d) roles(
        bg = rgb(247,248,252), surface = rgb(255,255,255), container = rgb(238,241,250), elevated = rgb(255,255,255),
        primary = rgb(79,70,229), onPrimary = Color.WHITE, primaryContainer = rgb(232,231,255), onPrimaryContainer = rgb(33,27,104),
        secondary = rgb(14,116,144), tertiary = rgb(192,38,211), onSurface = rgb(21,24,39), onVariant = rgb(68,77,97),
        outline = rgb(169,178,199), outlineStrong = rgb(99,111,139),
        success = rgb(77,124,15), onSuccess = Color.WHITE, successContainer = rgb(236,252,203), onSuccessContainer = rgb(54,83,20),
        error = rgb(225,29,72), onError = Color.WHITE, errorContainer = rgb(255,228,230), onErrorContainer = rgb(159,18,57),
        warning = rgb(180,83,9), onWarning = Color.WHITE, warningContainer = rgb(254,243,199), onWarningContainer = rgb(146,64,14),
        info = rgb(2,132,199), infoContainer = rgb(224,242,254), selected = rgb(232,231,255),
        nav = rgb(248,250,252), navSelected = rgb(232,231,255), navOn = rgb(33,27,104)
    ) else roles(
        bg = rgb(8,11,24), surface = rgb(17,22,42), container = rgb(27,36,64), elevated = rgb(36,46,74),
        primary = rgb(165,180,252), onPrimary = rgb(30,27,75), primaryContainer = rgb(55,48,163), onPrimaryContainer = rgb(224,231,255),
        secondary = rgb(103,232,249), tertiary = rgb(240,171,252), onSurface = rgb(248,250,252), onVariant = rgb(199,210,224),
        outline = rgb(71,85,105), outlineStrong = rgb(148,163,184),
        success = rgb(190,242,100), onSuccess = rgb(26,46,5), successContainer = rgb(54,83,20), onSuccessContainer = rgb(236,252,203),
        error = rgb(253,164,175), onError = rgb(76,5,25), errorContainer = rgb(136,19,55), onErrorContainer = rgb(255,228,230),
        warning = rgb(252,211,77), onWarning = rgb(66,32,6), warningContainer = rgb(120,53,15), onWarningContainer = rgb(254,243,199),
        info = rgb(125,211,252), infoContainer = rgb(12,74,110), selected = rgb(55,48,163),
        nav = rgb(11,16,32), navSelected = rgb(55,48,163), navOn = rgb(224,231,255)
    )

'''

THEME = '''    /** Six Pixel 10 expressive containers; each uses a dedicated accessible on-colour. */
    // ROVEX_PIXEL_10_EXPRESSIVE_ACCENTS_V779
    fun pastelAccentFill(c:Context,index:Int):Int {
        val i=((index%6)+6)%6
        if (get(c) == PIXEL) return if (isDark(c)) when(i) {
            0 -> Color.rgb(37,43,94)
            1 -> Color.rgb(18,57,72)
            2 -> Color.rgb(68,31,76)
            3 -> Color.rgb(42,61,24)
            4 -> Color.rgb(76,31,43)
            else -> Color.rgb(75,53,21)
        } else when(i) {
            0 -> Color.rgb(232,234,255)
            1 -> Color.rgb(220,247,255)
            2 -> Color.rgb(251,228,255)
            3 -> Color.rgb(234,250,209)
            4 -> Color.rgb(255,228,232)
            else -> Color.rgb(255,241,207)
        }
        return when(get(c)) {
            LIGHT -> when(i%4){0->Color.rgb(235,244,255);1->Color.rgb(224,241,239);2->Color.rgb(255,247,224);else->Color.rgb(232,239,249)}
            MINT -> when(i%4){0->Color.rgb(218,247,237);1->Color.rgb(215,242,248);2->Color.rgb(237,249,220);else->Color.rgb(218,240,231)}
            else -> when(i%4){0->pastelBlueFill(c);1->pastelPinkFill(c);2->pastelYellowFill(c);else->pastelBlueFill(c)}
        }
    }
    fun pastelAccentText(c:Context,index:Int):Int {
        val i=((index%6)+6)%6
        if (get(c) == PIXEL) return if (isDark(c)) when(i) {
            0 -> Color.rgb(225,229,255)
            1 -> Color.rgb(207,246,255)
            2 -> Color.rgb(250,220,255)
            3 -> Color.rgb(230,250,204)
            4 -> Color.rgb(255,222,228)
            else -> Color.rgb(255,236,191)
        } else when(i) {
            0 -> Color.rgb(34,37,93)
            1 -> Color.rgb(12,74,96)
            2 -> Color.rgb(112,31,119)
            3 -> Color.rgb(54,83,20)
            4 -> Color.rgb(136,28,54)
            else -> Color.rgb(120,72,8)
        }
        return when(i%4){0->pastelBlueText(c);1->pastelPinkText(c);2->pastelYellowText(c);else->neutralSlateText(c)}
    }
    // roles.successContainer remains reserved for semantic success, not decorative panels.
'''

SURFACES = '''    /** Six saturated Pixel 10 Expressive accents with tonal fills, never a grey wash. */
    // ROVEX_PIXEL_10_EXPRESSIVE_PANELS_V779
    private data class PixelPanelTone(val accent: Int, val fill: Int)

    private fun pixelPanelTone(context: Context, variant: Int): PixelPanelTone {
        val index = ((variant % 6) + 6) % 6
        val dark = ThemeManager.isDark(context)
        val tones = if (dark) arrayOf(
            PixelPanelTone(Color.rgb(165,180,252), Color.rgb(37,43,94)),
            PixelPanelTone(Color.rgb(103,232,249), Color.rgb(18,57,72)),
            PixelPanelTone(Color.rgb(240,171,252), Color.rgb(68,31,76)),
            PixelPanelTone(Color.rgb(190,242,100), Color.rgb(42,61,24)),
            PixelPanelTone(Color.rgb(253,164,175), Color.rgb(76,31,43)),
            PixelPanelTone(Color.rgb(252,211,77), Color.rgb(75,53,21))
        ) else arrayOf(
            PixelPanelTone(Color.rgb(79,70,229), Color.rgb(232,234,255)),
            PixelPanelTone(Color.rgb(8,145,178), Color.rgb(220,247,255)),
            PixelPanelTone(Color.rgb(192,38,211), Color.rgb(251,228,255)),
            PixelPanelTone(Color.rgb(101,163,13), Color.rgb(234,250,209)),
            PixelPanelTone(Color.rgb(225,29,72), Color.rgb(255,228,232)),
            PixelPanelTone(Color.rgb(217,119,6), Color.rgb(255,241,207))
        )
        val tone = tones[index]
        val roles = ThemeManager.colorRoles(context)
        val fill = if (RovexContrastPolicy.contrastRatio(roles.onSurface, tone.fill) >= 4.6) tone.fill else roles.surfaceContainer
        return tone.copy(fill = fill)
    }

    fun dashboardAccent(context: Context, variant: Int): Int {
        if (ThemeManager.get(context) == ThemeManager.PIXEL) return pixelPanelTone(context, variant).accent
        val accents = intArrayOf(
            Color.rgb(72, 132, 255), Color.rgb(20, 178, 164), Color.rgb(255, 112, 132),
            Color.rgb(160, 122, 245), Color.rgb(111, 190, 112), Color.rgb(255, 180, 66)
        )
        return accents[((variant % accents.size) + accents.size) % accents.size]
    }

    private fun dashboardPanel(context: Context, radiusDp: Float, variant: Int, feature: Boolean): Drawable {
        val density = context.resources.displayMetrics.density
        val radius = radiusPx(context, radiusDp)
        val pixel = ThemeManager.get(context) == ThemeManager.PIXEL
        val accent = dashboardAccent(context, variant)
        val dark = ThemeManager.isDark(context)
        if (pixel) {
            val tone = pixelPanelTone(context, variant)
            return GradientDrawable().apply {
                setColor(tone.fill)
                cornerRadius = radius
                setStroke((density * if (feature) 1.8f else 1.4f).toInt().coerceAtLeast(1),
                    Color.argb(if (dark) 235 else 210, Color.red(tone.accent), Color.green(tone.accent), Color.blue(tone.accent)))
            }
        }
        val base = glass(context, radiusDp, true)
        val alpha = when { feature && dark -> 76; feature -> 54; dark -> 54; else -> 36 }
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

def replace_region(text: str, start: str, end: str, replacement: str, label: str) -> str:
    a = text.find(start)
    b = text.find(end, a + len(start)) if a >= 0 else -1
    if a < 0 or b < 0 or text.find(start, a + 1) >= 0:
        raise RuntimeError(f"{label}: source anchors missing or non-unique; refusing broad patch")
    return text[:a] + replacement + text[b:]

def copy_payload(repo: Path, project: Path, name: str, target: str) -> None:
    source = repo / ".github/ci/payloads" / name
    if not source.is_file():
        raise RuntimeError(f"Missing Phase 779 payload: {source}")
    destination = project / target
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(source.read_text(encoding="utf-8"), encoding="utf-8")

def apply(project: Path, repo: Path) -> None:
    java = project / "app/src/main/java/com/localqbank/library"
    tests = project / "app/src/test/java/com/localqbank/library"
    activity = java / "ExamQBankDistributionActivity.kt"
    if not activity.is_file():
        raise RuntimeError("Phase 779 requires ExamQBankDistributionActivity.kt")
    text = activity.read_text(encoding="utf-8")
    if MARKER not in text:
        if text.count(OLD_ACTIVITY) != 1:
            raise RuntimeError("Medical distribution assignment anchor changed; refusing partial/broad patch")
        text = text.replace(OLD_ACTIVITY, NEW_ACTIVITY, 1)
        activity.write_text(text, encoding="utf-8")
    elif "MedicalSubjectDistributionEngine(taxonomy.subjects(), taxonomy.allNodes())" not in text:
        raise RuntimeError("Phase 779 activity marker exists without the distributor invocation")

    copy_payload(repo, project, "MedicalSubjectDistributionEngine.kt", "app/src/main/java/com/localqbank/library/MedicalSubjectDistributionEngine.kt")
    copy_payload(repo, project, "MedicalSubjectDistributionEngineTest.kt", "app/src/test/java/com/localqbank/library/MedicalSubjectDistributionEngineTest.kt")

    palette = java / "RovexPremiumPalette.kt"
    p = palette.read_text(encoding="utf-8")
    p = p.replace("fun hasExpressiveChroma(color: Int) = oklchChroma(color) >= .075f", "fun hasExpressiveChroma(color: Int) = oklchChroma(color) >= .12f", 1)
    if PALETTE_MARKER not in p:
        p = replace_region(p, "    /** Pixel 10-inspired Material 3 palette:", "    private fun clinical(d: Boolean) = if (!d) roles(", PALETTE, "Pixel palette")
    palette.write_text(p, encoding="utf-8")

    theme = java / "ThemeManager.kt"
    t = theme.read_text(encoding="utf-8")
    if THEME_MARKER not in t:
        t = t.replace("/** Legacy helper name retained for callers; Pixel surfaces use a neutral slate, never lavender. */",
                      "/** Legacy neutral helper retained for utility surfaces; Pixel accent panels use six expressive tones. */", 1)
        t = replace_region(t, "    /** Four Pixel 10 panel tones:", "    fun transparentSectionDrawable(c:Context):Drawable", THEME, "Pixel accent roles")
    theme.write_text(t, encoding="utf-8")

    surfaces = java / "RovexVisualSurfaceStyle.kt"
    s = surfaces.read_text(encoding="utf-8")
    if SURFACE_MARKER not in s:
        s = replace_region(s, "    /** Pixel 10 panel accents; each panel uses one solid tonal container, never a multi-hue wash. */",
                           "    fun homePanel(context: Context, radiusDp: Float, variant: Int = 0): Drawable =", SURFACES,
                           "Pixel dashboard surfaces")
    surfaces.write_text(s, encoding="utf-8")

    profile = java / "RovexThemeProfile.kt"
    p = profile.read_text(encoding="utf-8").replace("0xFF4E53C2.toInt(), 0xFF0E7490.toInt()",
                                                    "0xFF4F46E5.toInt(), 0xFF0E7490.toInt()", 1)
    if "0xFF4F46E5.toInt()" not in p or "0xFF0891B2.toInt()" not in p:
        raise RuntimeError("Pixel profile accent postcondition failed")
    profile.write_text(p, encoding="utf-8")

    settings = java / "SettingsScreen.kt"
    st = settings.read_text(encoding="utf-8").replace(
        "Pixel 10-inspired panels in Indigo, Frost, Lemongrass and Obsidian",
        "Expressive Pixel panels in Indigo, Cyan, Orchid, Lime, Coral and Amber", 1)
    if "Indigo, Cyan, Orchid, Lime, Coral and Amber" not in st:
        raise RuntimeError("Pixel theme description postcondition failed")
    settings.write_text(st, encoding="utf-8")

    tests.mkdir(parents=True, exist_ok=True)
    copy_payload(repo, project, "RovexPixelColorIntensityRegressionTest.kt",
                 "app/src/test/java/com/localqbank/library/RovexPixelColorIntensityRegressionTest.kt")
    profile_test = tests / "RovexThemeProfileTest.kt"
    pt = profile_test.read_text(encoding="utf-8").replace("0xFF4E53C2.toInt()", "0xFF4F46E5.toInt()", 1)
    pt = pt.replace("0xFF3B869D.toInt()", "0xFF0891B2.toInt()", 1)
    profile_test.write_text(pt, encoding="utf-8")
    expressive = tests / "RovexPixelExpressiveUiRegressionSourceTest.kt"
    et = expressive.read_text(encoding="utf-8")
    et = et.replace("primary = rgb(78,83,194)", "primary = rgb(79,70,229)")
    et = et.replace("secondary = rgb(59,134,157)", "secondary = rgb(14,116,144)")
    et = et.replace("tertiary = rgb(111,143,45)", "tertiary = rgb(192,38,211)")
    et = et.replace("bg = rgb(7,10,17)", "bg = rgb(8,11,24)")
    expressive.write_text(et, encoding="utf-8")

    if MARKER not in activity.read_text(encoding="utf-8") or PALETTE_MARKER not in palette.read_text(encoding="utf-8") or THEME_MARKER not in theme.read_text(encoding="utf-8") or SURFACE_MARKER not in surfaces.read_text(encoding="utf-8"):
        raise RuntimeError("Phase 779 postcondition marker missing")

def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("usage: rovex_779_universal_medical_subject_pixel_expressive_overlay.py PROJECT_DIR")
    project = Path(sys.argv[1]).resolve()
    repo = Path(__file__).resolve().parents[2]
    apply(project, repo)
    print(f"PASS: Phase 779 evidence-aware 19-subject distributor and expressive Pixel palette applied to {project}")

if __name__ == "__main__":
    main()
