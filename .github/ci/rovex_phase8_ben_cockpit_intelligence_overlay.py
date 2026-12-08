#!/usr/bin/env python3
"""Phase 8: Study Cockpit Ben interaction panel and real multi-hop evidence handoff."""
from pathlib import Path
import sys

root = Path(sys.argv[1])

def patch(rel, old, new, label):
    path = root / rel
    source = path.read_text()
    count = source.count(old)
    if count != 1:
        raise SystemExit(f"{label}: expected exactly one match, found {count} in {rel}")
    path.write_text(source.replace(old, new, 1))

home = "app/src/main/java/com/localqbank/library/RovexHomeRevolution.kt"
ren = "app/src/main/java/com/localqbank/library/RenActivity.kt"
executor = "app/src/main/java/com/localqbank/library/BenCognitiveExecutor.kt"
architecture = "app/src/main/java/com/localqbank/library/BenCognitiveArchitecture.kt"
pipeline = "app/src/main/java/com/localqbank/library/BenGroundedNeuralPipeline.kt"

panel = r'''
        // Ben Study Cockpit: a lightweight launch surface, not a second chat/AI owner.
        // All reasoning, memory, retrieval and inference remain in the existing Ben stack.
        val benPanel = LinearLayout(a).apply {
            orientation = LinearLayout.VERTICAL
            tag = "rovex_home_ben_study_panel"
            setPadding(d(13,a),d(10,a),d(13,a),d(10,a))
            background = RovexVisualSurfaceStyle.glass(a,20f,true)
        }
        val benHeading = LinearLayout(a).apply { orientation = LinearLayout.HORIZONTAL; gravity = Gravity.CENTER_VERTICAL }
        benHeading.addView(tv(a,"✦",20f,ThemeManager.accent(a),true),LinearLayout.LayoutParams(d(28,a),d(28,a)))
        val benTitle = LinearLayout(a).apply { orientation = LinearLayout.VERTICAL }
        benTitle.addView(tv(a,"BEN • STUDY INTELLIGENCE",11f,ThemeManager.text(a),true))
        benTitle.addView(tv(a,"Ask, explain, compare or practise",10f,ThemeManager.muted(a),false))
        benHeading.addView(benTitle,LinearLayout.LayoutParams(0,-2,1f))
        benHeading.addView(tv(a,"OPEN  ›",9f,ThemeManager.accent(a),true).apply {
            gravity=Gravity.CENTER
            setOnClickListener { a.startActivity(Intent(a,RenActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_REORDER_TO_FRONT or Intent.FLAG_ACTIVITY_SINGLE_TOP)) }
        })
        benPanel.addView(benHeading)
        val benInput = EditText(a).apply {
            tag = "rovex_home_ben_prompt"
            hint = "Ask Ben about a topic or weak concept…"
            textSize = 13f
            minLines = 1; maxLines = 2
            setSingleLine(false)
            setTextColor(ThemeManager.text(a)); setHintTextColor(ThemeManager.muted(a))
            setPadding(d(11,a),d(7,a),d(11,a),d(7,a))
            background = RovexVisualSurfaceStyle.glass(a,13f,true)
            contentDescription = "Ask Ben from Study Cockpit"
        }
        benPanel.addView(benInput,LinearLayout.LayoutParams(-1,-2).apply{topMargin=d(8,a)})
        val benActions = LinearLayout(a).apply { orientation=LinearLayout.HORIZONTAL; gravity=Gravity.CENTER_VERTICAL }
        fun benAction(label:String, prompt:String, primary:Boolean=false) = tv(a,label,9.5f,if(primary)ThemeManager.bg(a) else ThemeManager.accent(a),true).apply {
            gravity=Gravity.CENTER
            setPadding(d(9,a),0,d(9,a),0)
            background = GradientDrawable().apply {
                cornerRadius=d(14,a).toFloat()
                setColor(if(primary)ThemeManager.accent(a) else ThemeManager.elevated(a))
                if(!primary)setStroke(d(1,a),ThemeManager.accent(a))
            }
            setOnClickListener {
                val query = if (prompt == "__INPUT__") benInput.text?.toString()?.trim().orEmpty() else prompt
                if(query.isBlank()) {
                    Toast.makeText(a,"Enter a topic or question for Ben",Toast.LENGTH_SHORT).show()
                } else {
                    a.startActivity(Intent(a,RenActivity::class.java)
                        .addFlags(Intent.FLAG_ACTIVITY_REORDER_TO_FRONT or Intent.FLAG_ACTIVITY_SINGLE_TOP)
                        .putExtra("ben_study_prompt",query))
                }
            }
        }
        benActions.addView(benAction("ASK BEN","__INPUT__",true),LinearLayout.LayoutParams(0,d(34,a),1.1f).apply{rightMargin=d(5,a)})
        benActions.addView(benAction("EXPLAIN","Explain the high-yield concepts, mechanism and common NEET-PG/INI-CET traps for this topic."),LinearLayout.LayoutParams(0,d(34,a),1f).apply{rightMargin=d(5,a)})
        benActions.addView(benAction("QUIZ ME","Quiz me on high-yield NEET-PG/INI-CET questions. Ask one question at a time and explain my mistakes."),LinearLayout.LayoutParams(0,d(34,a),0.8f))
        benPanel.addView(benActions,LinearLayout.LayoutParams(-1,d(34,a)).apply{topMargin=d(7,a)})
        content.addView(withMotionSurface(benPanel,a,"ben-study-panel",20f,true),LinearLayout.LayoutParams(-1,-2).apply{bottomMargin=d(9,a)})
'''
patch(home,
'''        content.addView(withMotionSurface(search,a,"home-search",22f,true),LinearLayout.LayoutParams(-1,d(48,a)).apply{bottomMargin=d(9,a)})

        val online=''',
'''        content.addView(withMotionSurface(search,a,"home-search",22f,true),LinearLayout.LayoutParams(-1,d(48,a)).apply{bottomMargin=d(9,a)})
''' + panel + '''
        val online=''',
"Study Cockpit Ben panel")

patch(ren,
'''        promptInput?.setText(chatState.prompt)
        promptInput?.setSelection(promptInput?.text?.length?:0)
''',
'''        val cockpitPrompt = intent.getStringExtra("ben_study_prompt").orEmpty()
        promptInput?.setText(cockpitPrompt.ifBlank { chatState.prompt })
        promptInput?.setSelection(promptInput?.text?.length?:0)
''', "Ben cockpit prompt hydration")
patch(ren,
'''    private fun isLandscape()=resources.configuration.orientation==android.content.res.Configuration.ORIENTATION_LANDSCAPE
''',
'''    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        val prompt = intent.getStringExtra("ben_study_prompt")?.trim().orEmpty()
        if (prompt.isNotBlank()) {
            promptInput?.setText(prompt)
            promptInput?.setSelection(prompt.length)
            promptInput?.requestFocus()
        }
    }

    private fun isLandscape()=resources.configuration.orientation==android.content.res.Configuration.ORIENTATION_LANDSCAPE
''', "Ben cockpit singleTop prompt delivery")

# The previous multi-hop executor passed the ORIGINAL understanding into second-hop retrieval.
# That caused the second-hop query to be ignored by BenFrankensteinEngine.retrieve().
patch(executor,
'''            val secondHop = runCatching { frankenstein.retrieve(secondHopQuery, 6, understanding) }.getOrNull()
''',
'''            // Re-understand the related concepts as a new query. Passing the original
            // understanding here silently reused primary-query expansions and defeated hop 2.
            val secondHop = runCatching { frankenstein.retrieve(secondHopQuery, 6) }.getOrNull()
''', "second-hop query understanding")

# Expose the existing executor through the existing cognitive architecture; no new owner.
patch(architecture,
'''    fun cognitivePlan(query: String): BenCognitivePlan? = runCatching {
''',
'''    fun executeCognitivePlan(
        query: String,
        understanding: ClinicalKnowledgeLayer.Understanding,
        plan: BenCognitivePlan,
        primary: BenFrankensteinEngine.Retrieval
    ): BenCognitiveExecutor.Execution? = runCatching {
        cognitiveExecutor.execute(query, understanding, plan, primary)
    }.getOrNull()

    fun cognitivePlan(query: String): BenCognitivePlan? = runCatching {
''', "cognitive executor API")

# Ensure the neural prompt receives actual second-hop question text, not just task labels.
# Add the second-hop retrieval into the already bounded candidate set before contrastive planning.
patch(pipeline,
'''        val hits = resultOf {
''',
'''        var hits = resultOf {
''', "mutable bounded retrieval candidates")
patch(pipeline,
'''        val semanticQuery = (clean + " " + examTermsContext.promptContext).trim().take(1800)
''',
'''        val executionPlan = cognitivePlan?.let { taskPlan ->
            cognitive.executeCognitivePlan(
                clean,
                understanding,
                taskPlan,
                BenFrankensteinEngine.Retrieval(
                    hits.map { it.id }.toLongArray(),
                    understanding.concepts.map { it.canonical }.take(8),
                    understanding.expansions.take(12),
                    understanding.domains
                )
            )
        }
        val secondHopIds = executionPlan?.evidence.orEmpty()
            .filter { it.note.startsWith("Second-hop") }
            .map { it.questionId }
            .distinct()
            .take(4)
        if (secondHopIds.isNotEmpty()) {
            val supplemental = secondHopIds.mapNotNull { id ->
                runCatching { qbank.questionById(id) }.getOrNull()?.let { q ->
                    SearchHit(q.id, q.stableKey.substringBefore(':'), "Local QBank • related concept", q.position,
                        q.text, null, q.sourceId.orEmpty(), q.stableKey)
                }
            }
            hits = (hits + supplemental).distinctBy { it.id }.take(12)
        }
        val semanticQuery = (clean + " " + examTermsContext.promptContext).trim().take(1800)
''', "second-hop question text handoff")
patch(pipeline,
'''        val prompt = buildPrompt(contextPack, evidencePack, evidence, examContext, understanding.visualIntent, understanding.visualKinds, cognitivePlan)
''',
'''        val cognitiveTrace = executionPlan?.reasoningBrief.orEmpty()
        val groundedExamContext = (examContext + if (cognitiveTrace.isBlank()) "" else "\\n\\nBEN COGNITIVE TRACE (bounded local retrieval; not independent proof):\\n" + cognitiveTrace).take(12_000)
        val prompt = buildPrompt(contextPack, evidencePack, evidence, groundedExamContext, understanding.visualIntent, understanding.visualKinds, cognitivePlan)
''', "grounded cognitive trace in generation prompt")

test = '''package com.localqbank.library

import java.io.File
import org.junit.Assert.assertTrue
import org.junit.Test

class BenStudyCockpitAndMultiHopRegressionTest {
    private fun source(path: String): String {
        val root = File(System.getProperty("user.dir"))
        val candidates = listOf(File(root, "src/main/$path"), File(root, "app/src/main/$path"))
        return candidates.firstOrNull { it.isFile }?.readText() ?: error("Missing $path")
    }
    @Test fun cockpitPanelRoutesUserPromptIntoExistingBenActivity() {
        val home = source("java/com/localqbank/library/RovexHomeRevolution.kt")
        val ren = source("java/com/localqbank/library/RenActivity.kt")
        assertTrue(home.contains("rovex_home_ben_study_panel"))
        assertTrue(home.contains("putExtra(\\\"ben_study_prompt\\\",query)"))
        assertTrue(ren.contains("getStringExtra(\\\"ben_study_prompt\\\")"))
        assertTrue(ren.contains("override fun onNewIntent(intent: Intent)"))
    }
    @Test fun secondHopUsesItsOwnQueryAndFeedsActualQuestionTextToNeuralEvidence() {
        val executor = source("java/com/localqbank/library/BenCognitiveExecutor.kt")
        val pipeline = source("java/com/localqbank/library/BenGroundedNeuralPipeline.kt")
        assertTrue(executor.contains("frankenstein.retrieve(secondHopQuery, 6)"))
        assertTrue(pipeline.contains("cognitive.executeCognitivePlan("))
        assertTrue(pipeline.contains("qbank.questionById(id)"))
        assertTrue(pipeline.contains("BEN COGNITIVE TRACE"))
        assertTrue(pipeline.contains("hits = (hits + supplemental).distinctBy { it.id }.take(12)"))
    }
}
'''
tp = root / "app/src/test/java/com/localqbank/library/BenStudyCockpitAndMultiHopRegressionTest.kt"
tp.parent.mkdir(parents=True, exist_ok=True)
tp.write_text(test)

for gradle in root.glob("app/build.gradle*"):
    source = gradle.read_text()
    if 'versionCode = 807' in source and 'versionName = "8.3.721"' in source:
        gradle.write_text(source.replace("versionCode = 807", "versionCode = 808", 1).replace('versionName = "8.3.721"', 'versionName = "8.3.722"', 1))
        break
else:
    raise SystemExit("Expected v8.3.721/versionCode 807 declaration was not found")
print("PASS: Phase 8 Ben cockpit + multi-hop evidence overlay applied (v8.3.722 / 808)")
