#!/usr/bin/env python3
"""Phase 24: model-identity, background-import and MBBS classification hardening."""
from pathlib import Path
import sys
def rep(path, old, new, label):
    p=Path(path)
    text=p.read_text(encoding="utf-8")
    old_count, new_count = text.count(old), text.count(new)
    # Earlier overlays may already have applied this exact transformation.
    # Accept only one old anchor, one new anchor, or the additive case where
    # the old anchor is intentionally contained inside the replacement block.
    if old_count == 1 and new_count == 0:
        p.write_text(text.replace(old, new, 1), encoding="utf-8")
        return
    if old_count == 0 and new_count == 1:
        return
    if old_count == 1 and new_count == 1 and old in new:
        return
    raise SystemExit(
        f"{label}: expected one unapplied or already-applied anchor in {p}, "
        f"found old={old_count}, new={new_count}"
    )

def rep_ben_read_only_route(path, old, new, label):
    """Accept the Phase-25 downstream route contract on Phase-24 overlay re-entry.

    Phase 24 first restores the study-intent strings in ExperiencePerformanceManager.
    The Phase-25 contract overlay then moves those intent markers to the grounded
    pipeline and asserts that the engine dispatches to it without treating the
    read-only query as a mutating action. That later, semantically stronger state
    must remain a valid no-op when the Phase-24 stack is replayed.
    """
    p = Path(path)
    source = p.read_text(encoding="utf-8")
    old_count, new_count = source.count(old), source.count(new)
    if old_count == 1 and new_count == 0:
        p.write_text(source.replace(old, new, 1), encoding="utf-8")
        return
    if old_count == 0 and new_count == 1:
        return
    phase25_markers = (
        "BenRetainsItsOwnGeneratorAndFullGroundedContext",
        'source("BenGroundedNeuralPipeline.kt")',
        'engine.contains("neuralPipeline.run(command, chatHistory)")',
        "val actionRouting = engine.substringAfter",
    )
    unique_phase25_markers = (phase25_markers[0], phase25_markers[2], phase25_markers[3])
    if (
        old_count == 0 and new_count == 0
        and all(source.count(marker) == 1 for marker in unique_phase25_markers)
        and source.count(phase25_markers[1]) >= 1
    ):
        if source.count("assertTrue(pipeline.contains(") >= 2 and source.count("assertFalse(actionRouting.contains(") == 2:
            return
    raise SystemExit(
        f"{label}: expected Phase-24 route anchor or verified Phase-25 downstream contract "
        f"in {p}, found old={old_count}, new={new_count}"
    )

def rep_optional_display(path, old, new, label):
    """Replace the legacy MiniCPM status row, including the verified Phase-23 form.

    A baseline with no MiniCPM status row is a valid no-op only when the legacy
    status label is absent. Unrelated references to a local variable named
    'mini' are not treated as stale UI.
    """
    p=Path(path)
    text=p.read_text(encoding="utf-8")
    old_count, new_count = text.count(old), text.count(new)
    if old_count == 1 and new_count == 0:
        p.write_text(text.replace(old, new, 1), encoding="utf-8")
        return
    if old_count == 0 and new_count == 1:
        return
    if old_count == 0 and new_count == 0:
        lines=text.splitlines(keepends=True)
        candidates=[i for i,line in enumerate(lines)
                    if "append(" in line and "mini.bytes" in line and "MiniCPM5" in line]
        if len(candidates) == 1:
            i=candidates[0]
            indent=lines[i][:len(lines[i])-len(lines[i].lstrip())]
            replacement_lines=new.splitlines(keepends=True)
            replacement="".join(indent + line.lstrip(" ") if line.strip() else line
                                for line in replacement_lines)
            lines[i]=replacement
            p.write_text("".join(lines),encoding="utf-8")
            return
        if not candidates and "MiniCPM5-1B:" not in text:
            print(f"{label}: optional legacy status row absent; existing summary retained")
            return
        raise SystemExit(
            f"{label}: expected one transformed MiniCPM status row in {p}, "
            f"found candidates={len(candidates)}, legacy_label={'MiniCPM5-1B:' in text}"
        )
    raise SystemExit(
        f"{label}: ambiguous optional status row in {p}, "
        f"found old={old_count}, new={new_count}"
    )

def self_test_optional_display():
    """Exercise exact, Phase-23-reformatted, absent, unrelated and ambiguous cases."""
    import tempfile
    from pathlib import Path
    old = r'            append("MiniCPM5-1B: ${if (mini != null) "INSTALLED (${mini.bytes / (1024 * 1024)} MB)" else "NOT INSTALLED"}\n")' + "\n"
    new = r'            append("Gemma 3 1B INT4: ${if (g1 != null) "INSTALLED (${g1.bytes / (1024 * 1024)} MB)" else "NOT INSTALLED"}\n")' + "\n" + r'            append("Selected Ben generator: ${BenNeuralModelRegistry.selectGenerative(this@BenModelLabActivity)?.name ?: "NONE ADMITTED"}\n")' + "\n"
    assert r"\${" not in new
    assert "${if (g1 != null)" in new
    with tempfile.TemporaryDirectory() as d:
        p=Path(d)/"Lab.kt"
        p.write_text(old,encoding="utf-8")
        rep_optional_display(p,old,new,"self-test exact")
        assert p.read_text(encoding="utf-8") == new
        variant = r'        append("MiniCPM5-1B: status ${mini.bytes} MB")' + "\n"
        p.write_text(variant,encoding="utf-8")
        rep_optional_display(p,old,new,"self-test transformed")
        expected = new.replace("            ", "        ")
        assert p.read_text(encoding="utf-8") == expected
        unrelated='status.text = "Local model status"; val unrelated = mini.bytes'
        p.write_text(unrelated,encoding="utf-8")
        rep_optional_display(p,old,new,"self-test unrelated")
        assert p.read_text(encoding="utf-8") == unrelated
        p.write_text(variant+variant,encoding="utf-8")
        try:
            rep_optional_display(p,old,new,"self-test ambiguous")
        except SystemExit:
            pass
        else:
            raise AssertionError("ambiguous MiniCPM status rows must fail closed")
        p.write_text('MiniCPM5-1B: stale reference ${mini.bytes}\n',encoding="utf-8")
        try:
            rep_optional_display(p,old,new,"self-test stale")
        except SystemExit:
            pass
        else:
            raise AssertionError("stale MiniCPM status label must fail closed")

def _kotlin_call_end(source, open_at):
    """Return the exclusive end of one Kotlin call, respecting strings/comments."""
    depth = 0
    state = "code"
    block_depth = 0
    i = open_at
    while i < len(source):
        if state == "code":
            if source.startswith("//", i): state = "line_comment"; i += 2; continue
            if source.startswith("/*", i): state = "block_comment"; block_depth = 1; i += 2; continue
            if source.startswith('"""', i): state = "triple_string"; i += 3; continue
            ch = source[i]
            if ch == '"': state = "string"
            elif ch == "'": state = "char"
            elif ch == "(": depth += 1
            elif ch == ")":
                depth -= 1
                if depth == 0: return i + 1
        elif state in ("string", "char"):
            quote = '"' if state == "string" else "'"
            if source[i] == "\\": i += 2; continue
            if source[i] == quote: state = "code"
        elif state == "triple_string":
            if source.startswith('"""', i): state = "code"; i += 3; continue
        elif state == "line_comment":
            if source[i] == "\n": state = "code"
        elif state == "block_comment":
            if source.startswith("/*", i): block_depth += 1; i += 2; continue
            if source.startswith("*/", i):
                block_depth -= 1; i += 2
                if block_depth == 0: state = "code"
                continue
        i += 1
    raise SystemExit("Kotlin call parser: unmatched parenthesis")

def rep_unique_kotlin_call(path, function, required_tokens, new_call, new_marker, label):
    """Replace exactly one Kotlin call selected by semantic markers, not whitespace."""
    import re
    p = Path(path)
    source = p.read_text(encoding="utf-8")
    applied = source.count(new_marker)
    if applied == 1: return
    if applied > 1: raise SystemExit(f"{label}: replacement marker is ambiguous in {p}: {applied}")
    matches = []
    for match in re.finditer(r"\b" + re.escape(function) + r"\s*\(", source):
        open_at = source.find("(", match.start(), match.end())
        end = _kotlin_call_end(source, open_at)
        call = source[match.start():end]
        if all(token in call for token in required_tokens): matches.append((match.start(), end))
    if len(matches) != 1:
        relevant = [line.strip() for line in source.splitlines()
                    if function in line and any(t in line for t in required_tokens)]
        raise SystemExit(f"{label}: expected one {function} call containing {required_tokens} in {p}; found={len(matches)}; relevant_lines={relevant[:12]}")
    start, end = matches[0]
    p.write_text(source[:start] + new_call + source[end:], encoding="utf-8")

def self_test_unique_kotlin_call():
    """Cover whitespace, nested expressions, string interpolation and ambiguity."""
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "SettingsScreen.kt"
        old = '    tableRow ( this, "Preferred MiniCPM5-1B", if (mini != null) "Installed ${mini.bytes / (1024 * 1024)} MB" else "Missing" )\n'
        new = 'tableRow(this,"Preferred Gemma 3 1B INT4",if(g1!=null)"Installed • ${g1.bytes/(1024*1024)} MB" else "Missing")'
        p.write_text(old, encoding="utf-8")
        rep_unique_kotlin_call(p,"tableRow",("MiniCPM5","mini.bytes"),new,"Preferred Gemma 3 1B INT4","test row")
        result = p.read_text(encoding="utf-8")
        assert "Preferred Gemma 3 1B INT4" in result and "MiniCPM5-1B" not in result
        rep_unique_kotlin_call(p,"tableRow",("MiniCPM5","mini.bytes"),new,"Preferred Gemma 3 1B INT4","test row repeat")
        assert p.read_text(encoding="utf-8") == result
        pipeline = 'inference.generateStream (prompt, if (miniCpm) 128 else 256, generatorProfile.id).collect { event -> }'
        p.write_text(pipeline, encoding="utf-8")
        pipeline_new = "generateStream(prompt, if (miniCpm) 128 else 256, modelId = generatorProfile.id)"
        rep_unique_kotlin_call(p,"generateStream",("prompt","generatorProfile.id"),pipeline_new,pipeline_new,"test pipeline pin")
        pinned = p.read_text(encoding="utf-8")
        assert "modelId = generatorProfile.id" in pinned
        rep_unique_kotlin_call(p,"generateStream",("prompt","generatorProfile.id"),pipeline_new,pipeline_new,"test pipeline pin repeat")
        assert p.read_text(encoding="utf-8") == pinned
        p.write_text(pipeline + "\n" + pipeline, encoding="utf-8")
        try:
            rep_unique_kotlin_call(p,"generateStream",("prompt","generatorProfile.id"),pipeline_new,pipeline_new,"test ambiguous pipeline pin")
        except SystemExit: pass
        else: raise AssertionError("ambiguous generateStream calls must fail closed")
        registry = (
            "    fun generativeProfile(id: String): ModelProfile? = listOf(minicpm5_1b, gemma3_1b_int4, gemma3_270m).firstOrNull { it.id == id }\n"
            "    fun profileById(id: String): ModelProfile? = listOf(gemma3_1b_int4, gemma3_270m).firstOrNull { it.id == id }\n"
        )
        p.write_text(registry, encoding="utf-8")
        profile_old = "listOf(minicpm5_1b, gemma3_1b_int4, gemma3_270m).firstOrNull { it.id == id }"
        profile_new = "listOf(gemma3_1b_int4, gemma3_270m).firstOrNull { it.id == id }"
        rep_function_body(p,"fun generativeProfile(id: String): ModelProfile?",profile_old,profile_new,"test scoped profile")
        result = p.read_text(encoding="utf-8")
        assert "fun generativeProfile(id: String): ModelProfile? = " + profile_new in result
        assert "fun profileById(id: String): ModelProfile? = " + profile_new in result
        rep_function_body(p,"fun generativeProfile(id: String): ModelProfile?",profile_old,profile_new,"test scoped profile repeat")
        assert p.read_text(encoding="utf-8") == result
        p.write_text(old + old, encoding="utf-8")
        try: rep_unique_kotlin_call(p,"tableRow",("MiniCPM5","mini.bytes"),new,"Preferred Gemma 3 1B INT4","test ambiguous")
        except SystemExit: pass
        else: raise AssertionError("ambiguous Kotlin call anchors must fail closed")

def rep_optional_comment(path, old, new, label):
    """Update documentation when present; never fail a build for an absent comment."""
    p=Path(path)
    text=p.read_text(encoding="utf-8")
    old_count, new_count = text.count(old), text.count(new)
    if old_count == 1 and new_count == 0:
        p.write_text(text.replace(old,new,1),encoding="utf-8")
        return
    if old_count == 0 and new_count == 1:
        return
    if old_count == 0 and new_count == 0:
        print(f"{label}: optional documentation anchor absent; runtime source unchanged")
        return
    raise SystemExit(f"{label}: ambiguous documentation anchor in {p}; old={old_count}, new={new_count}")

def rep_function_body(path, signature, old, new, label):
    """Replace an anchor inside one named Kotlin function, not across the whole file."""
    import re
    p=Path(path)
    text=p.read_text(encoding="utf-8")
    start=text.find(signature)
    if start < 0: raise SystemExit(f"{label}: function signature not found: {signature}")
    tail=text[start+len(signature):]
    next_fun=re.search(r"(?m)^\s{4}fun\s+[A-Za-z0-9_]+\s*\(",tail)
    next_close=re.search(r"(?m)^\}",tail)
    ends=[m.start() for m in (next_fun,next_close) if m]
    end=start+len(signature)+(min(ends) if ends else len(tail))
    region=text[start:end]
    old_count,new_count=region.count(old),region.count(new)
    if old_count == 1 and new_count == 0:
        region=region.replace(old,new,1)
        p.write_text(text[:start]+region+text[end:],encoding="utf-8")
        return
    if old_count == 0 and new_count == 1: return
    raise SystemExit(f"{label}: scoped anchor mismatch in {signature}; old={old_count}, new={new_count}")

def before(path, marker, block, label):
    p=Path(path); text=p.read_text(encoding="utf-8")
    nonempty=[line.strip() for line in block.splitlines() if line.strip()]
    code_lines=[line for line in nonempty if not line.startswith(("//","/*","*","*/"))]
    signature=(code_lines or nonempty or [""])[0]
    signature_count=text.count(signature) if signature else 0
    if signature_count == 1: return
    if signature_count > 1:
        raise SystemExit(f"{label}: inserted block signature is ambiguous: {signature_count}")
    marker_count=text.count(marker)
    if marker_count != 1:
        raise SystemExit(f"{label}: insertion marker mismatch; marker={marker_count}, signature={signature!r}")
    p.write_text(text.replace(marker,block+marker,1),encoding="utf-8")
def regex_rep(path, pattern, replacement, label):
    import re
    p=Path(path); text=p.read_text(encoding="utf-8")
    if replacement.strip() in text: return
    matches=list(re.finditer(pattern,text,re.DOTALL))
    if len(matches) != 1:
        raise SystemExit(f"{label}: expected exactly one regex match in {p}, found {len(matches)}")
    match=matches[0]
    p.write_text(text[:match.start()] + replacement + text[match.end():], encoding="utf-8")
def main(root):
    b=Path(root)/"app/src/main/java/com/localqbank/library"
    r,c,s,p,g,lab,m,q,settings,repo=[b/n for n in ("BenNeuralModelRegistry.kt","BenInferenceProcessClient.kt","BenInferenceProcessService.kt","BenGroundedNeuralPipeline.kt","BenLiteRtLmGenerator.kt","BenModelLabActivity.kt","BenNeuralModelManager.kt","ExamQBankDistributionActivity.kt","SettingsScreen.kt","ExamQBankDistributionRepository.kt")]
    before(r,'    fun recommended(): ModelProfile = embeddingGemma300m\n','''    /** Resolve an explicitly selected generator; do not silently substitute another model. */
    fun generativeProfile(id: String): ModelProfile? =
        listOf(minicpm5_1b, gemma3_1b_int4, gemma3_270m).firstOrNull { it.id == id }

''',"registry resolver")
    rep(c,'    fun generateStream(prompt: String, maxTokens: Int = 160): Flow<GenerationEvent> = callbackFlow<GenerationEvent> {','    fun generateStream(prompt: String, maxTokens: Int = 160, modelId: String? = null): Flow<GenerationEvent> = callbackFlow<GenerationEvent> {',"client stream signature")
    # Phase 23 already creates the IPC model-id write. Tighten that single write
    # in place rather than inserting a second Bundle assignment for the same key.
    rep(c,'            modelId?.let { putString(BenInferenceProcessService.KEY_MODEL_ID, it) }\n','            modelId?.takeIf { it.isNotBlank() }?.let { putString(BenInferenceProcessService.KEY_MODEL_ID, it) }\n',"IPC model id nonblank")
    rep(c,'    suspend fun generateSuspend(prompt: String, maxTokens: Int = 160): String? {\n','    suspend fun generateSuspend(prompt: String, maxTokens: Int = 160, modelId: String? = null): String? {\n',"client suspend signature")
    rep(c,'        generateStream(prompt, maxTokens).collect { event ->\n','        generateStream(prompt, maxTokens, modelId).collect { event ->\n',"client suspend forwarding")
    rep(s,'''                        runGeneration(
                            control,
                            benIpcGetText(message.data, KEY_PROMPT),
                            message.data.getInt(KEY_MAX_TOKENS, 160),
                            message.data.getString(KEY_MODEL_ID)
                        )''','''                        runGeneration(
                            control,
                            benIpcGetText(message.data, KEY_PROMPT),
                            message.data.getInt(KEY_MAX_TOKENS, 160),
                            message.data.getString(KEY_MODEL_ID).orEmpty()
                        )''',"service forwarding")
    rep(s,'    private suspend fun runGeneration(control: GenerationControl, prompt: String, maxTokens: Int, requestedModelId: String?) {\n','    private suspend fun runGeneration(control: GenerationControl, prompt: String, maxTokens: Int, requestedModelId: String) {\n',"service signature")
    rep(s,'''        // Pin the model chosen by the caller so prompt/output budgets cannot target a
        // different model after a second, independent admission decision in this process.
        val profile = if (requestedModelId.isNullOrBlank()) {
            BenNeuralModelRegistry.selectGenerative(applicationContext)
        } else {
            BenNeuralModelRegistry.profileById(requestedModelId)
        } ?: run {
            sendTerminal(control, failed = true, error = "Requested Ben model is unknown")
            return
        }
''','''        // The caller sized the prompt/output budget for one profile. Never switch profiles
        // across the Binder boundary when RAM or thermal admission changes.
        val profile = if (requestedModelId.isBlank()) {
            BenNeuralModelRegistry.selectGenerative(applicationContext)
        } else {
            BenNeuralModelRegistry.generativeProfile(requestedModelId)
        } ?: run {
            sendTerminal(control, failed = true, error = "Requested generative model profile is unavailable")
            return
        }
''',"service pinned profile")
    rep(s,'            sendTerminal(control, failed = true, error = "Generation blocked by model/resource policy")\n','            sendTerminal(control, failed = true, error = "Selected model was removed or resource admission changed before execution")\n',"service admission error")
    rep(s,'        const val KEY_MAX_TOKENS = "maxTokens"\n','        const val KEY_MAX_TOKENS = "maxTokens"\n        const val KEY_MODEL_ID = "modelId"\n',"IPC constant")
    rep(g,'        generateStream(prompt, maxOutputTokens).collect { chunks += it }\n','        generateStream(prompt, maxOutputTokens, modelId = selected.id).collect { chunks += it }\n',"generator one-shot pin")
    rep(g,'        onNativeCancelReady: (((() -> Unit)) -> Unit)? = null,\n','        onNativeCancelReady: (((() -> Unit)) -> Unit)? = null,\n        modelId: String? = null,\n',"generator model parameter")
    rep(g,'        val selected = if (modelId.isNullOrBlank()) BenNeuralModelRegistry.selectGenerative(app)\n            else BenNeuralModelRegistry.profileById(modelId)\n','        val selected = if (modelId.isNullOrBlank()) BenNeuralModelRegistry.selectGenerative(app) else BenNeuralModelRegistry.generativeProfile(modelId)\n',"generator profile pin")
    # LiteRT-LM cancellation poisons the active Conversation. All Binder, flow and
    # collector cancellation paths share one atomic native-cancel gate; the conversation
    # and engine are then closed before the isolated-process release barrier completes.
    before(g,'class BenLiteRtLmGenerator(','''internal class BenNativeCancelOnce(private val cancel: () -> Unit) {
    private val requested = java.util.concurrent.atomic.AtomicBoolean(false)
    fun request() {
        if (requested.compareAndSet(false, true)) cancel()
    }
}

''',"native cancellation once gate")
    rep(g,'        val clean = prompt.trim().take(6_000)\n','        val clean = prompt.trim().take(BenAiResourceGate.BASE_PROMPT_WINDOW_CHARS)\n',"align native prompt with governed 8K context budget")
    rep(g,'                val now = System.currentTimeMillis()\n                try {\n','                val now = System.currentTimeMillis()\n                var nativeCancelGate: BenNativeCancelOnce? = null\n                try {\n',"native cancel gate scope")
    rep(g,'                    val active = createConversation(selected)\n                    conversation = active\n                    toolRegistry.beginRequest()\n                    onNativeCancelReady?.invoke { cancelQuietly(active) }\n','                    val active = createConversation(selected)\n                    conversation = active\n                    val cancelGate = BenNativeCancelOnce { cancelQuietly(active) }\n                    nativeCancelGate = cancelGate\n                    toolRegistry.beginRequest()\n                    onNativeCancelReady?.invoke { cancelGate.request() }\n',"share native cancel gate with IPC")
    rep(g,'                            cancelQuietly(active)\n                            throw CancellationException("Ben inference cancelled")\n','                            cancelGate.request()\n                            throw CancellationException("Ben inference cancelled")\n',"coalesce collector cancellation")
    rep(g,'                } catch (error: CancellationException) {\n                    conversation?.let { cancelQuietly(it) }\n                    closeLocked()\n','                } catch (error: CancellationException) {\n                    nativeCancelGate?.request()\n                    closeLocked()\n',"coalesce cancellation cleanup")
    rep(s,'                onNativeCancelReady = { cancel -> control.nativeCancel = cancel },\n','                onNativeCancelReady = { cancel -> control.nativeCancel = cancel },\n                modelId = profile.id,\n',"service to generator pin")
    rep_unique_kotlin_call(p,"generateStream",("prompt","generatorProfile.id"),"generateStream(prompt, if (miniCpm) 128 else 256, modelId = generatorProfile.id)","generateStream(prompt, if (miniCpm) 128 else 256, modelId = generatorProfile.id)","pipeline pin")
    rep(lab,'BenInferenceProcessClient(this@BenModelLabActivity).use { it.generateSuspend(q, 192, selected.id) }','BenInferenceProcessClient(this@BenModelLabActivity).use { it.generateSuspend(q, 192, modelId = selected.id) }',"Model Lab pin")
    rep(m,'    fun importEmbeddingGemmaTokenizer(uri: Uri): File? {\n','    @Synchronized\n    fun importEmbeddingGemmaTokenizer(uri: Uri): File? {\n',"serialize tokenizer writes")
    rep(m,'    fun importModel(uri: Uri, profile: BenNeuralModelRegistry.ModelProfile): InstalledModel? {\n','    @Synchronized\n    fun importModel(uri: Uri, profile: BenNeuralModelRegistry.ModelProfile): InstalledModel? {\n',"serialize model writes")
    rep(lab,'    private var pendingRequest = -1\n','    private var pendingRequest = -1\n    @Volatile private var modelImportInProgress = false\n',"import guard")
    old_import='''    private fun handleDocument(code: Int, uri: android.net.Uri) {
        status.text = "Import queued • validating selected file in background…"
        output.text = "Importing model data. Keep the app open until validation and checksum verification finish."
        lifecycleScope.launch {
            val result = withContext(Dispatchers.IO) {
                when (code) {
                    tokenizerCode -> neuralModelManager.importEmbeddingGemmaTokenizer(uri)?.let { "EmbeddingGemma tokenizer installed" }
                    embeddingCode, generativeCode, gemma1bCode, minicpm5Code -> {
                        val profile = when (code) {
                            embeddingCode -> BenNeuralModelRegistry.embeddingGemma300m
                            gemma1bCode -> BenNeuralModelRegistry.gemma3_1b_int4
                            minicpm5Code -> BenNeuralModelRegistry.minicpm5_1b
                            else -> BenNeuralModelRegistry.gemma3_270m
                        }
                        neuralModelManager.importModel(uri, profile)?.let { profile.name + " installed and validated" }
                    }
                    else -> null
                }
            }
            if (result != null) {
                output.text = result
                Toast.makeText(this@BenModelLabActivity, result, Toast.LENGTH_SHORT).show()
            } else {
                output.text = "Import failed: invalid file, size, header, or SHA-256. Existing model was preserved."
                RovexUndoSnackbar.show(window.decorView, "Import failed: incompatible artifact or size.")
            }
            refresh()
        }
    }
'''
    new_import='''    private fun handleDocument(code: Int, uri: android.net.Uri) {
        if (modelImportInProgress) {
            RovexUndoSnackbar.show(window.decorView, "A model import is already in progress.")
            return
        }
        modelImportInProgress = true
        status.text = "Import queued • validating selected file in background…"
        output.text = "Importing model data. Keep the app open until validation and checksum verification finish."
        lifecycleScope.launch {
            try {
                val result = withContext(Dispatchers.IO) {
                    when (code) {
                        tokenizerCode -> neuralModelManager.importEmbeddingGemmaTokenizer(uri)?.let { "EmbeddingGemma tokenizer installed" }
                        embeddingCode, generativeCode, gemma1bCode -> {
                            val profile = when (code) {
                                embeddingCode -> BenNeuralModelRegistry.embeddingGemma300m
                                gemma1bCode -> BenNeuralModelRegistry.gemma3_1b_int4
                                else -> BenNeuralModelRegistry.gemma3_270m
                            }
                            neuralModelManager.importModel(uri, profile)?.let { profile.name + " installed and validated" }
                        }
                        else -> null
                    }
                }
                if (!isFinishing && !isDestroyed) {
                    if (result != null) {
                        output.text = result
                        Toast.makeText(this@BenModelLabActivity, result, Toast.LENGTH_SHORT).show()
                    } else {
                        output.text = "Import failed: invalid file, size, header, or SHA-256. Existing model was preserved."
                        RovexUndoSnackbar.show(window.decorView, "Import failed: incompatible artifact or size.")
                    }
                }
            } catch (cancelled: kotlinx.coroutines.CancellationException) {
                throw cancelled
            } catch (error: Exception) {
                if (!isFinishing && !isDestroyed) {
                    output.text = "Import failed: " + error.javaClass.simpleName + ". Existing model was preserved."
                    RovexUndoSnackbar.show(window.decorView, "Import failed safely; existing model was preserved.")
                }
            } finally {
                modelImportInProgress = false
                if (!isFinishing && !isDestroyed) refresh()
            }
        }
    }
'''
    rep(lab,old_import,new_import,"background model import")
    rep(lab,'            toggle.isEnabled = BenNeuralModelRegistry.installedGenerative(this) != null\n','            toggle.isEnabled = !modelImportInProgress && BenNeuralModelRegistry.installedGenerative(this) != null\n',"disable toggle during import")

    # Ben's restored generator is Gemma-only. MiniCPM remains outside the Ben UI,
    # selection and import path so an installed/missing MiniCPM cannot affect Ben.
    rep(lab,'    private val minicpm5Code = 8505\n','    // MiniCPM import is owned by the independent CPM surface, not Ben Model Lab.\n',"remove MiniCPM import entry from Ben Model Lab")
    rep(lab,'        gem.addView(label("Preferred global model: MiniCPM5-1B INT4. Download minicpm_wi4b32_wi8_afp32.litertlm from litert-community/MiniCPM5-1B, then import it here. Thinking is disabled for bounded mobile latency; grounded retrieval and Ben\'s verifier remain active. CPU backend is used for Snapdragon and Dimensity portability; no vendor NPU is required."), lpWrap(4, 6))\n','        gem.addView(label("Ben generator: Gemma 3 1B INT4 when installed and admitted, with Gemma 3 270M fallback. MiniCPM is not part of Ben\'s generator or import path."), lpWrap(4, 6))\n',"restore Gemma-first Ben Model Lab copy")
    rep(lab,'        gem.addView(button(if (installed(BenNeuralModelRegistry.minicpm5_1b)) "REPLACE MINICPM5-1B" else "IMPORT MINICPM5-1B • 793 MB") { pick(minicpm5Code) }, lp(0, 8))\n','        // MiniCPM import is intentionally not exposed in Ben Model Lab.\n',"remove MiniCPM import button from Ben Model Lab")
    rep(lab,'        output = label("MiniCPM5 (or the admitted local fallback) output will appear here.")','        output = label("Gemma 3 1B INT4 (or Gemma 3 270M fallback) output will appear here.")',"restore Ben output model identity")
    rep(lab,'        val mini = m.installed(BenNeuralModelRegistry.minicpm5_1b)\n','        // MiniCPM installation state is not part of Ben runtime status.\n',"remove MiniCPM status from Ben Model Lab")
    rep(lab,'        val g = m.installed(BenNeuralModelRegistry.gemma3_270m)\n','        val g1 = m.installed(BenNeuralModelRegistry.gemma3_1b_int4)\n        val g = m.installed(BenNeuralModelRegistry.gemma3_270m)\n',"show Gemma 1B installation state")
    rep_optional_display(lab,'            append("MiniCPM5-1B: ${if (mini != null) "INSTALLED (${mini.bytes / (1024 * 1024)} MB)" else "NOT INSTALLED"}\\n")\n','            append("Gemma 3 1B INT4: ${if (g1 != null) "INSTALLED (${g1.bytes / (1024 * 1024)} MB)" else "NOT INSTALLED"}\\n")\n            append("Selected Ben generator: ${BenNeuralModelRegistry.selectGenerative(this@BenModelLabActivity)?.name ?: "NONE ADMITTED"}\\n")\n',"restore Gemma-only Ben status")
    rep(settings,'visualCard(root,"Neural lab","MiniCPM5-first local generation; EmbeddingGemma is an optional warm semantic reranker"){','visualCard(root,"Ben Neural Engine","Gemma-only local generation; MiniCPM is not used by Ben. EmbeddingGemma is an optional warm semantic reranker"){',"restore Gemma-only Settings summary")
    rep(settings,'            val mini=neuralModelManager.installed(BenNeuralModelRegistry.minicpm5_1b)\n','            val g1=neuralModelManager.installed(BenNeuralModelRegistry.gemma3_1b_int4)\n',"remove MiniCPM selection from Settings summary")
    rep_unique_kotlin_call(settings,"tableRow",("MiniCPM5","mini.bytes"),'tableRow(this,"Preferred Gemma 3 1B INT4",if(g1!=null)"Installed • ${g1.bytes/(1024*1024)} MB" else "Missing")',"Preferred Gemma 3 1B INT4","show Gemma as preferred Ben generator")
    rep_unique_kotlin_call(settings,"tableRow",("Pipeline","MiniCPM5"),'tableRow(this,"Pipeline","QBank/FTS → optional warm embedding rerank → Gemma generator → deterministic verifier",true)',"QBank/FTS → optional warm embedding rerank → Gemma generator → deterministic verifier","restore Gemma-only Ben pipeline description")
    rep_optional_comment(p,'// MiniCPM5 is the primary generator and must work without EmbeddingGemma. Probe only','// Ben\'s Gemma generator is selected independently and must work without EmbeddingGemma. Probe only',"correct Ben generator architecture comment")
    regex_rep(p, r'else\s+"EmbeddingGemma cold/unavailable\s+\(\$\{warmCheckElapsed\}ms\);\s+continuing with lexical retrieval and [^"]*MiniCPM5[^"]*"', 'else "EmbeddingGemma cold/unavailable (${warmCheckElapsed}ms); continuing with lexical retrieval and Gemma generation"', "correct Ben reranker fallback telemetry")
    rep_optional_comment(p,'// must not suppress the primary MiniCPM5 generator; keep the deterministic lexical order.','// must not suppress the admitted Gemma generator; keep the deterministic lexical order.',"correct Ben reranker comment")
    rep_optional_comment(p,'MiniCPM\'s compact context cannot truncate','the bounded Gemma context cannot truncate',"correct Ben context comment")
    rep_optional_comment(g,'// MiniCPM cache or leak one study context into the next request. The Engine','// model cache or leak one study context into the next request. The Engine',"generalize generator lifecycle comment")
    rep_optional_comment(g,'MiniCPM cache or leak one study context','model cache or leak one study context',"generalize generator cache comment")
    rep_optional_comment(repo,'// reranker, never a prerequisite for MiniCPM5 or another installed generator.','// reranker, never a prerequisite for the admitted Gemma generator.',"correct Ben generator independence comment")

    # The unified MBBS distributor now owns both-marker handling and subject/topic
    # classification. Do not apply the legacy MedicalTaxonomy single-winner patch over it.
    if "ExamQBankClassificationEngine" not in repo.read_text(encoding="utf-8"):
        rep(repo,'        val hasIniCetMarker = containsPhrase(hay, "ini cet") || containsPhrase(hay, "inicet")\n','        val hasIniCetMarker = containsPhrase(hay, "ini cet") || containsPhrase(hay, "inicet")\n        val hasBothMbbsMarkers = hasNeetPgMarker && hasIniCetMarker\n',"combined NEET-PG and INI-CET marker")
        rep(repo,'            QBankExamTrack.NEET_PG -> !hasIniCetMarker && !hasNeetSsMarker && !hasIniSsMarker\n','            QBankExamTrack.NEET_PG -> (!hasIniCetMarker || hasBothMbbsMarkers) && !hasNeetSsMarker && !hasIniSsMarker\n',"dual-labeled pack visible to NEET-PG")
        rep(repo,'            QBankExamTrack.INI_CET -> !hasNeetPgMarker && !hasNeetSsMarker && !hasIniSsMarker\n','            QBankExamTrack.INI_CET -> (!hasNeetPgMarker || hasBothMbbsMarkers) && !hasNeetSsMarker && !hasIniSsMarker\n',"dual-labeled pack visible to INI-CET")

        old_block='''                // Require topic/subtopic/deep-topic/alias evidence. Subject-only labels
                // remain unclassified and are reachable through All eligible imported questions.
                val ranked = taxonomy.classifySpecific(metadata, 40)
                val subject = ranked.firstOrNull()?.node?.subject ?: return@mapNotNull null
                val nodes = ranked.map { it.node }.filter { it.subject == subject }
                topicMatches[row.testId] = nodes.map { it.topic }.toSet()
                subtopicTopics[row.testId] = nodes.flatMap { node ->
                    (listOf(node.subtopic) + node.deepTopics).filter { it.isNotBlank() }.map { it to node.topic }
                }
                subject to row
'''
        new_block='''                val metadataSegments = buildList {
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
                if (ranked.isEmpty()) {
                    // Preserve subject-level placement when an imported pack carries only
                    // its specialty label. Do not invent topic/subtopic assignments.
                    fun normalized(value: String) = value.lowercase()
                        .replace(Regex("[^a-z0-9]+"), " ").replace(Regex("\\\\s+"), " ").trim()
                    fun hasPhrase(hay: String, term: String) = term.isNotBlank() &&
                        (" $hay ").contains(" $term ")
                    val hay = normalized(metadataSegments.joinToString(" "))
                    val subjectMatches = taxonomy.subjects().mapNotNull { subject ->
                        val aliases = buildList {
                            add(subject)
                            when {
                                subject.contains("forensic", true) -> addAll(listOf("FMT", "forensic medicine"))
                                subject.contains("community", true) -> addAll(listOf("PSM", "preventive and social medicine", "public health"))
                                subject.contains("medicine", true) -> addAll(listOf("general medicine", "internal medicine"))
                                subject.contains("paediatric", true) || subject.contains("pediatric", true) -> addAll(listOf("paediatrics", "pediatrics", "child health"))
                                subject.contains("dermat", true) -> addAll(listOf("DVL", "skin and venereal disease"))
                                subject.contains("psychiat", true) -> add("mental health")
                                subject.contains("orthop", true) -> addAll(listOf("orthopaedics", "orthopedics", "ortho"))
                                subject.equals("ENT", true) -> addAll(listOf("otorhinolaryngology", "ear nose throat"))
                                subject.contains("ophthalm", true) -> add("eye")
                                subject.contains("obstetric", true) || subject.contains("gynaec", true) || subject.contains("gynecol", true) -> addAll(listOf("obgyn", "ob gyn", "obstetrics", "gynaecology", "gynecology"))
                                subject.contains("anaest", true) || subject.contains("anest", true) -> addAll(listOf("anaesthesia", "anesthesia", "anaesthesiology", "anesthesiology"))
                                subject.contains("radiodiagn", true) || subject.equals("radiology", true) -> addAll(listOf("radiodiagnosis", "radio diagnosis", "radiology", "diagnostic imaging"))
                                subject.contains("microbio", true) -> addAll(listOf("bacteriology", "virology", "parasitology"))
                                subject.contains("pathology", true) -> add("histopathology")
                                subject.contains("surgery", true) -> add("general surgery")
                            }
                        }.map(::normalized).distinct()
                        val score = aliases.filter { it.length >= 3 && hasPhrase(hay, it) }.maxOfOrNull { it.length }
                        score?.let { subject to it }
                    }.sortedByDescending { it.second }
                    val winner = subjectMatches.firstOrNull() ?: return@mapNotNull null
                    val runnerUp = subjectMatches.getOrNull(1)
                    if (runnerUp != null && winner.second - runnerUp.second < 4) return@mapNotNull null
                    topicMatches[row.testId] = emptySet()
                    subtopicTopics[row.testId] = emptyList()
                    return@mapNotNull winner.first to row
                }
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
'''
        rep(q,old_block,new_block,"evidence-specific MBBS topic assignment")
        before(q,'    private fun buildIndex(active: QBankExamTrack, sourceRows: List<DashboardTestRow>): BuiltIndex {\n',
    '''    /** A subject label alone is insufficient evidence to assign a child topic. */
    private fun hasSpecificTopicEvidence(match: MedicalTaxonomyMatch): Boolean {
        val node = match.node
        val terms = (listOf(node.topic, node.subtopic) + node.deepTopics + node.aliases)
            .map { MedicalTaxonomyRepository.normalize(it) }.filter { it.length >= 2 }.toSet()
        return match.matchedTerms.map { MedicalTaxonomyRepository.normalize(it) }.any { it in terms }
    }

    /** Subtopic rows require a direct subtopic/deep-topic term, not just a parent topic. */
    private fun hasSpecificSubtopicEvidence(match: MedicalTaxonomyMatch): Boolean {
        val node = match.node
        val terms = (listOf(node.subtopic) + node.deepTopics)
            .map { MedicalTaxonomyRepository.normalize(it) }.filter { it.length >= 2 }.toSet()
        return terms.isNotEmpty() && match.matchedTerms.map { MedicalTaxonomyRepository.normalize(it) }.any { it in terms }
    }

''',"classification evidence helpers")

        qt=Path(root)/"app/src/test/java/com/localqbank/library/RovexQBankExplorerAndInteractiveGraphContractTest.kt"
        rep(qt,'        assertTrue(activity.contains("taxonomy.classifySpecific(metadata, 40)"))\n','        assertTrue(activity.contains("taxonomy.classify(metadata, 20)"))\n        assertTrue(activity.contains("taxonomy.search(segment, 12)"))\n',"expanded metadata segment search bound")
        rep(qt,'        assertTrue(activity.contains("ranked.firstOrNull()?.node?.subject"))\n',
            '        assertTrue(activity.contains("hasSpecificTopicEvidence"))\n        assertTrue(activity.contains("hasSpecificSubtopicEvidence"))\n        assertTrue(activity.contains("subjectScores"))\n        assertTrue(activity.contains("winner.value - runnerUp.value < 18"))\n        assertFalse(activity.contains("ranked.firstOrNull()?.node?.subject"))\n        assertTrue(activity.contains("if (ranked.isEmpty())"))\n        assertTrue(activity.contains("taxonomy.subjects().mapNotNull { subject ->"))\n        assertTrue(activity.contains("topicMatches[row.testId] = emptySet()"))\n        assertTrue(activity.contains("subtopicTopics[row.testId] = emptyList()"))\n',"QBank contract update")
        before(qt,'    @Test fun graphBoundsSortedSequenceBeforeTakingLastEvents() {\n',
    '''    @Test fun mbbsBroadSubjectLabelsDoNotFabricateChildTopicAssignments() {
        val activity = source("ExamQBankDistributionActivity.kt")
        assertTrue(activity.contains("variants.maxBy { it.score }"))
        assertTrue(activity.contains("hasSpecificTopicEvidence"))
        assertTrue(activity.contains("hasSpecificSubtopicEvidence"))
        assertTrue(activity.contains("Mixed packs remain available in the unclassified/imported route"))
    }

''',"QBank regression test")
        before(qt,'    @Test fun graphBoundsSortedSequenceBeforeTakingLastEvents() {\n',
    '''    @Test fun combinedNeetPgAndIniCetImportsRemainVisibleInBothTracks() {
        val repository = source("ExamQBankDistributionRepository.kt")
        assertTrue(repository.contains("hasBothMbbsMarkers"))
        assertTrue(repository.contains("(!hasIniCetMarker || hasBothMbbsMarkers)"))
        assertTrue(repository.contains("(!hasNeetPgMarker || hasBothMbbsMarkers)"))
    }

''',"dual-labeled MBBS import regression test")


    mt=Path(root)/"app/src/test/java/com/localqbank/library/BenPortableMiniCpmRuntimeRegressionTest.kt"
    before(mt,'    @Test fun modelLabImportsMiniCpm() {\n',
'''    @Test fun inferencePinsTheCallerSelectedModelAcrossTheIsolatedProcess() {
        val registry = source("java/com/localqbank/library/BenNeuralModelRegistry.kt")
        val client = source("java/com/localqbank/library/BenInferenceProcessClient.kt")
        val service = source("java/com/localqbank/library/BenInferenceProcessService.kt")
        val pipeline = source("java/com/localqbank/library/BenGroundedNeuralPipeline.kt")
        val generator = source("java/com/localqbank/library/BenLiteRtLmGenerator.kt")
        assertTrue(registry.contains("fun generativeProfile(id: String): ModelProfile?"))
        assertTrue(client.contains("modelId: String? = null"))
        assertTrue(client.contains("KEY_MODEL_ID"))
        assertTrue(service.contains("requestedModelId"))
        assertTrue(service.contains("generativeProfile(requestedModelId)"))
        assertTrue(service.contains("modelId = profile.id"))
        assertTrue(generator.contains("generativeProfile(modelId)"))
        assertTrue(pipeline.contains("modelId = generatorProfile.id"))
    }

    @Test fun largeModelImportsRunOffTheMainThread() {
        val lab = source("java/com/localqbank/library/BenModelLabActivity.kt")
        val manager = source("java/com/localqbank/library/BenNeuralModelManager.kt")
        assertTrue(lab.contains("modelImportInProgress"))
        assertTrue(lab.contains("withContext(Dispatchers.IO)"))
        assertTrue(lab.contains("neuralModelManager.importModel(uri, profile!!)"))
        assertFalse(lab.contains("val installed = neuralModelManager.importModel(uri, profile)"))
        assertTrue(manager.contains("@Synchronized\\n    fun importModel("))
    }

''',"MiniCPM regression tests")

    # Phase 25a: restore Ben's pre-MiniCPM model/routing boundary. MiniCPM must not
    # become Ben's preferred generator or shrink Ben's evidence/context budget.
    rep(r,
        'return listOf(minicpm5_1b, gemma3_1b_int4, gemma3_270m)\n            .firstOrNull { models.installed(it) != null }',
        'return listOf(gemma3_1b_int4, gemma3_270m)\n            .firstOrNull { models.installed(it) != null }',
        "Ben installed model candidates")
    rep(r,
        'val candidates = listOf(minicpm5_1b, gemma3_1b_int4, gemma3_270m)',
        'val candidates = listOf(gemma3_1b_int4, gemma3_270m)',
        "Ben admitted model candidates")
    rep_function_body(r,"fun generativeProfile(id: String): ModelProfile?",
        'listOf(minicpm5_1b, gemma3_1b_int4, gemma3_270m).firstOrNull { it.id == id }',
        'listOf(gemma3_1b_int4, gemma3_270m).firstOrNull { it.id == id }',
        "Ben pinned profile candidates")
    rep(p,
        '        val miniCpm = generatorProfile.id == BenNeuralModelRegistry.minicpm5_1b.id\n        val prompt = buildPrompt(\n            contextPack, evidencePack, evidence, groundedExamContext,\n            understanding.visualIntent, understanding.visualKinds, cognitivePlan,\n            maxContextChars = if (miniCpm) 1_200 else 8_000,\n            conversationHistory = boundedHistory\n        )',
        '        val prompt = buildPrompt(\n            contextPack, evidencePack, evidence, groundedExamContext,\n            understanding.visualIntent, understanding.visualKinds, cognitivePlan,\n            maxContextChars = 8_000,\n            conversationHistory = boundedHistory\n        )',
        "restore Ben evidence context budget")
    rep(p,
        'inference.generateStream(prompt, if (miniCpm) 128 else 256, modelId = generatorProfile.id)',
        'inference.generateStream(prompt, 256, modelId = generatorProfile.id)',
        "restore Ben generation budget")
    e = b / "ExperiencePerformanceManager.kt"
    rep(e,
        '''    private fun isActionCommand(command: String): Boolean {
        val q = command.lowercase()
        return listOf("flashcard", "flash card", "create note", "save note", "what should i study", "study plan", "wrong questions", "make a note", "start quiz", "open study tools").any { q.contains(it) }
    }''',
        '''    private fun isActionCommand(command: String): Boolean {
        val q = command.trim().lowercase()
        // These operations have explicit deterministic UI/workflow owners.
        // Read-only performance, weak-area, revision and flashcard questions are
        // deliberately not blocked from the optional SLM analysis path.
        return listOf(
            "create flashcard", "create flash card", "make flashcard", "make flash card",
            "add flashcard", "add flash card", "generate flashcard", "generate flash card",
            "delete flashcard", "delete flash card", "suspend card", "reschedule card",
            "create note", "save note", "make a note", "start quiz", "open study tools",
            "wrong questions"
        ).any { q.contains(it) }
    }''',
        "restore Ben deterministic command routing")

    primary = Path(root) / "app/src/test/java/com/localqbank/library/BenMiniCpmPrimaryPathRegressionTest.kt"
    rep(primary,
        'assertTrue(source("BenInferenceProcessService.kt").contains("profileById(requestedModelId)"))',
        'assertTrue(source("BenInferenceProcessService.kt").contains("generativeProfile(requestedModelId)"))',
        "Ben IPC identity test")
    rep(primary,
        'assertTrue(source("BenLiteRtLmGenerator.kt").contains("profileById(modelId)"))',
        'assertTrue(source("BenLiteRtLmGenerator.kt").contains("generativeProfile(modelId)"))',
        "Ben native identity test")
    rep(primary,
        'assertTrue(lab.contains("Thinking is disabled for bounded mobile latency"))',
        'assertTrue(lab.contains("Selected Ben generator:"))',
        "assert actual Ben Model Lab runtime status rather than obsolete thinking copy")
    rep_ben_read_only_route(primary,
        'assertTrue(engine.contains("\\\"what should i study\\\"").not())',
        'assertTrue(engine.contains("\\\"what should i study\\\""))\n        assertTrue(engine.contains("\\\"study plan\\\""))',
        "restore Ben study command route")
    regex_rep(primary,
        r'    @Test fun MiniCPM5UsesNonEmptyToolPrefaceAndKeepsNativeThinkingDisabled\(\) \{.*?\n    \}',
        '''    @Test fun BenRetainsItsOwnGeneratorAndFullGroundedContext() {
        val registry = source("BenNeuralModelRegistry.kt")
        val pipeline = source("BenGroundedNeuralPipeline.kt")
        val routing = source("ExperiencePerformanceManager.kt")
        val client = source("BenInferenceProcessClient.kt")
        val generator = source("BenLiteRtLmGenerator.kt")
        assertTrue(registry.contains("listOf(gemma3_1b_int4, gemma3_270m)"))
        assertFalse(registry.contains("listOf(minicpm5_1b, gemma3_1b_int4"))
        assertTrue(pipeline.contains("maxContextChars = 8_000"))
        assertTrue(pipeline.contains("inference.generateStream(prompt, 256, modelId = generatorProfile.id)"))
        assertFalse(pipeline.contains("if (miniCpm)"))
        assertTrue(Regex("""putString\(BenInferenceProcessService\.KEY_MODEL_ID, it\)""").findAll(client).count() == 1)
        assertTrue(client.contains("modelId?.takeIf { it.isNotBlank() }"))
        assertTrue(generator.contains("BenNativeCancelOnce"))
        assertTrue(generator.contains("nativeCancelGate?.request()"))
        assertTrue(generator.contains("closeLocked()"))
        assertTrue(generator.contains("closeConversationLocked()"))
        assertTrue(generator.contains("prompt.trim().take(BenAiResourceGate.BASE_PROMPT_WINDOW_CHARS)"))
        val actionRouting = routing.substringAfter("private fun isActionCommand").substringBefore("private fun trimCache")
        assertTrue(actionRouting.contains("\\\"create flashcard\\\""))
        assertTrue(actionRouting.contains("\\\"start quiz\\\""))
        assertTrue(actionRouting.contains("\\\"open study tools\\\""))
        assertTrue(actionRouting.contains("\\\"delete flashcard\\\""))
        assertTrue(routing.contains("fastDeterministicFallback(command)"))
        assertTrue(pipeline.contains("\\\"what should i study\\\""))
        assertTrue(pipeline.contains("\\\"study plan\\\""))
        val lab = source("BenModelLabActivity.kt")
        val settings = source("SettingsScreen.kt")
        assertTrue(lab.contains("Ben generator: Gemma 3 1B INT4"))
        assertFalse(lab.contains("minicpm5Code"))
        assertTrue(settings.contains("Gemma-only local generation"))
        assertFalse(settings.contains("MiniCPM5-first local generation"))
    }''',
        "Ben regression test")
    routing_test = Path(root) / "app/src/test/java/com/localqbank/library/BenSmallLanguageModelRoutingRegressionTest.kt"
    rep(routing_test,
        "listOf(minicpm5_1b, gemma3_1b_int4, gemma3_270m)",
        "listOf(gemma3_1b_int4, gemma3_270m)",
        "Ben model fallback order contract")
    rep(routing_test,
        'assertTrue(lab.contains("minicpm5Code"))',
        'assertFalse(lab.contains("minicpm5Code"))',
        "Ben Model Lab excludes MiniCPM import dispatch")
    portable = Path(root) / "app/src/test/java/com/localqbank/library/BenPortableMiniCpmRuntimeRegressionTest.kt"
    rep(portable,
        'assertTrue(lab.contains("neuralModelManager.importModel(uri, profile!!)"))',
        'assertTrue(lab.contains("neuralModelManager.importModel(uri, profile)"))',
        "non-null model import assertion")
    rep(portable,
        'assertFalse(lab.contains("val installed = neuralModelManager.importModel(uri, profile)"))',
        'assertFalse(lab.contains("neuralModelManager.importModel(uri, profile!!)"))',
        "remove stale null-assertion source contract")

    regex_rep(portable,
        r'    @Test fun modelLabImportsMiniCpm\(\) \{.*?\n    \}',
        '''    @Test fun benModelLabUsesGemmaAndDoesNotImportMiniCpm() {
        val lab = source("java/com/localqbank/library/BenModelLabActivity.kt")
        assertTrue(lab.contains("BenNeuralModelRegistry.gemma3_1b_int4"))
        assertTrue(lab.contains("IMPORT GEMMA 3 1B INT4"))
        assertFalse(lab.contains("minicpm5Code"))
        assertFalse(lab.contains("IMPORT MINICPM5-1B"))
    }''',
        "Gemma-only Ben Model Lab contract")

    cancel_test = Path(root) / "app/src/test/java/com/localqbank/library/BenNativeCancelOnceTest.kt"
    cancel_test_source = '''package com.localqbank.library

import org.junit.Assert.assertEquals
import org.junit.Test

class BenNativeCancelOnceTest {
    @Test fun repeatedBinderCollectorAndFlowCancellationRequestsReachNativeOnce() {
        var nativeCancelCalls = 0
        val gate = BenNativeCancelOnce { nativeCancelCalls++ }
        gate.request()
        gate.request()
        gate.request()
        assertEquals(1, nativeCancelCalls)
    }
}
'''
    if cancel_test.exists():
        if cancel_test.read_text(encoding="utf-8") != cancel_test_source:
            raise SystemExit("Ben native cancellation regression test changed unexpectedly")
    else:
        cancel_test.parent.mkdir(parents=True, exist_ok=True)
        cancel_test.write_text(cancel_test_source, encoding="utf-8")

    gemma_test = Path(root) / "app/src/test/java/com/localqbank/library/BenGemmaIsolationRegressionTest.kt"
    gemma_test_source = '''package com.localqbank.library

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class BenGemmaIsolationRegressionTest {
    @Test fun benGeneratorResolutionIsGemmaOnlyEvenWhenMiniCpmProfileExists() {
        assertEquals(BenNeuralModelRegistry.gemma3_1b_int4,
            BenNeuralModelRegistry.generativeProfile("gemma3_1b_it_int4"))
        assertEquals(BenNeuralModelRegistry.gemma3_270m,
            BenNeuralModelRegistry.generativeProfile("gemma3_270m_it"))
        assertNull(BenNeuralModelRegistry.generativeProfile("minicpm5_1b_w4"))
    }
}
'''
    if gemma_test.exists():
        if gemma_test.read_text(encoding="utf-8") != gemma_test_source:
            raise SystemExit("Ben Gemma isolation regression test changed unexpectedly")
    else:
        gemma_test.parent.mkdir(parents=True, exist_ok=True)
        gemma_test.write_text(gemma_test_source, encoding="utf-8")

    print("Phase 24 audit overlay applied")

if __name__ == "__main__":
    self_test_optional_display()
    self_test_unique_kotlin_call()
    if len(sys.argv) != 2: raise SystemExit("usage: rovex_phase24_minicpm_qbank_audit_overlay.py <project-root>")
    main(Path(sys.argv[1]))
