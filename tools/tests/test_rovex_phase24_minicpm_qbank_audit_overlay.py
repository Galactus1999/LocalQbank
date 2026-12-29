import unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
OVERLAY = ROOT / ".github/ci/rovex_phase24_minicpm_qbank_audit_overlay.py"
DISCOVER = ROOT / ".github/ci/adaptive-discover.sh"

class Phase24AuditOverlayContractTest(unittest.TestCase):
    def test_model_identity_is_pinned_through_all_runtime_layers(self):
        source = OVERLAY.read_text(encoding="utf-8")
        for marker in ("KEY_MODEL_ID", "requestedModelId", "generativeProfile(requestedModelId)",
                       "modelId = profile.id", "modelId = generatorProfile.id", "generativeProfile(modelId)",
                       "modelId?.takeIf { it.isNotBlank() }"):
            self.assertIn(marker, source)

    def test_phase24_replaces_phase23_model_id_write_without_duplication(self):
        source = OVERLAY.read_text(encoding="utf-8")
        self.assertIn("rep(c,'            modelId?.let { putString(BenInferenceProcessService.KEY_MODEL_ID, it) }", source)
        self.assertIn("modelId?.takeIf { it.isNotBlank() }", source)
        self.assertIn("Ben generator: Gemma 3 1B INT4", source)
        self.assertIn("Gemma-only local generation", source)
        self.assertIn("remove MiniCPM import entry from Ben Model Lab", source)
        self.assertIn("BenNativeCancelOnce", source)
        self.assertIn("prompt.trim().take(BenAiResourceGate.BASE_PROMPT_WINDOW_CHARS)", source)
        self.assertIn("BenNativeCancelOnceTest.kt", source)
        self.assertIn("BenGemmaIsolationRegressionTest.kt", source)
        self.assertNotIn("rep(c,'            putInt(BenInferenceProcessService.KEY_MAX_TOKENS", source)

    def test_phase23_full_overlay_reentry_is_a_verified_noop(self):
        phase23 = (ROOT / ".github/ci/rovex_phase23_ben_minicpm_orbit_overlay.py").read_text(encoding="utf-8")
        self.assertIn("if all(sentinels):", phase23)
        self.assertIn("if any(sentinels):", phase23)
        self.assertIn("partial Phase 23 overlay detected", phase23)
    def test_large_imports_are_off_main_thread_and_serialized(self):
        source = OVERLAY.read_text(encoding="utf-8")
        for marker in ("withContext(Dispatchers.IO)", "@Synchronized", "modelImportInProgress"):
            self.assertIn(marker, source)
    def test_mbbs_topic_mapping_requires_specific_evidence(self):
        source = OVERLAY.read_text(encoding="utf-8")
        for marker in ("hasSpecificTopicEvidence", "hasSpecificSubtopicEvidence",
                       "winner.value - runnerUp.value < 18", "variants.maxBy { it.score }",
                       "hasBothMbbsMarkers", "if (ranked.isEmpty())",
                       "taxonomy.subjects().mapNotNull { subject ->",
                       "topicMatches[row.testId] = emptySet()",
                       "subtopicTopics[row.testId] = emptyList()",
                       "preventive and social medicine", "otorhinolaryngology"):
            self.assertIn(marker, source)
    def test_replace_helper_is_idempotent_and_fails_closed_on_ambiguity(self):
        import importlib.util
        import tempfile
        spec = importlib.util.spec_from_file_location("phase24_overlay", OVERLAY)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "source.kt"
            target.write_text("before OLD after", encoding="utf-8")
            module.rep(target, "OLD", "NEW", "first application")
            self.assertEqual(target.read_text(encoding="utf-8"), "before NEW after")
            module.rep(target, "OLD", "NEW", "repeat application")
            self.assertEqual(target.read_text(encoding="utf-8"), "before NEW after")
            target.write_text("OLD and OLD", encoding="utf-8")
            with self.assertRaises(SystemExit):
                module.rep(target, "OLD", "NEW", "ambiguous source")

    def test_optional_model_status_row_accepts_baseline_and_unique_transformed_row_but_rejects_ambiguity(self):
        import importlib.util
        import tempfile
        spec = importlib.util.spec_from_file_location("phase24_overlay", OVERLAY)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "BenModelLabActivity.kt"
            baseline = 'status.text = "Local model status"; val unrelated = mini.bytes'
            target.write_text(baseline, encoding="utf-8")
            module.rep_optional_display(target, "OLD_STATUS", "GEMMA_STATUS", "optional status")
            self.assertEqual(target.read_text(encoding="utf-8"), baseline)
            target.write_text('    append("MiniCPM5-1B: ${if (mini != null) "INSTALLED (${mini.bytes / (1024 * 1024)} MB)" else "NOT INSTALLED"}\\n")', encoding="utf-8")
            module.rep_optional_display(target, "OLD_STATUS", "GEMMA_STATUS", "optional status")
            self.assertEqual(target.read_text(encoding="utf-8"), "    GEMMA_STATUS")
            stale = 'append("MiniCPM5-1B: ").append(mini.bytes)\nappend("MiniCPM5-1B: ").append(mini.bytes)'
            target.write_text(stale, encoding="utf-8")
            with self.assertRaises(SystemExit):
                module.rep_optional_display(target, "OLD_STATUS", "GEMMA_STATUS", "optional status")

    def test_model_lab_status_uses_activity_context_not_build_string_receiver(self):
        source = OVERLAY.read_text(encoding="utf-8")
        self.assertIn("selectGenerative(this@BenModelLabActivity)", source)
        self.assertNotIn("selectGenerative(this)", source)

    def test_settings_summary_overlay_targets_settings_screen_not_qbank_explorer(self):
        source = OVERLAY.read_text(encoding="utf-8")
        self.assertIn('"SettingsScreen.kt"', source)
        for label in (
            "restore Gemma-only Settings summary",
            "remove MiniCPM selection from Settings summary",
            "show Gemma as preferred Ben generator",
            "restore Gemma-only Ben pipeline description",
        ):
            line = next(line for line in source.splitlines() if label in line)
            if label in ("show Gemma as preferred Ben generator", "restore Gemma-only Ben pipeline description"):
                self.assertTrue(line.lstrip().startswith("rep_unique_kotlin_call(settings,"), line)
            else:
                self.assertTrue(line.lstrip().startswith("rep(settings,"), line)
        self.assertIn('rep(q,old_block,new_block,"evidence-specific MBBS topic assignment")', source)
        self.assertNotIn('rep(q,\'visualCard(root,"Neural lab"', source)

    def test_phase23_status_rewrite_helper_self_test(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("phase24_overlay", OVERLAY)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        module.self_test_optional_display()
        module.self_test_unique_kotlin_call()

    def test_pipeline_fallback_rewrite_accepts_phase23_wording_and_fails_ambiguous(self):
        import importlib.util
        import tempfile
        spec = importlib.util.spec_from_file_location("phase24_overlay", OVERLAY)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        pattern = r'else\s+"EmbeddingGemma cold/unavailable\s+\(\$\{warmCheckElapsed\}ms\);\s+continuing with lexical retrieval and [^"]*MiniCPM5[^"]*"'
        replacement = 'else "EmbeddingGemma cold/unavailable (${warmCheckElapsed}ms); continuing with lexical retrieval and Gemma generation"'
        variant = 'else "EmbeddingGemma cold/unavailable (${warmCheckElapsed}ms); continuing with lexical retrieval and MiniCPM5 fast-recall generation"'
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "BenGroundedNeuralPipeline.kt"
            target.write_text(variant, encoding="utf-8")
            module.regex_rep(target, pattern, replacement, "fallback telemetry")
            self.assertEqual(target.read_text(encoding="utf-8"), replacement)
            module.regex_rep(target, pattern, replacement, "fallback telemetry repeat")
            self.assertEqual(target.read_text(encoding="utf-8"), replacement)
            target.write_text(variant + "\n" + variant, encoding="utf-8")
            with self.assertRaises(SystemExit):
                module.regex_rep(target, pattern, replacement, "ambiguous fallback telemetry")

    def test_optional_comment_rewrite_is_idempotent_and_absent_safe(self):
        import importlib.util
        import tempfile
        spec = importlib.util.spec_from_file_location("phase24_overlay", OVERLAY)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "BenGroundedNeuralPipeline.kt"
            target.write_text("// MiniCPM cache comment", encoding="utf-8")
            module.rep_optional_comment(target, "// MiniCPM cache comment", "// model cache comment", "comment")
            self.assertEqual(target.read_text(encoding="utf-8"), "// model cache comment")
            module.rep_optional_comment(target, "// MiniCPM cache comment", "// model cache comment", "comment repeat")
            self.assertEqual(target.read_text(encoding="utf-8"), "// model cache comment")
            target.write_text("unrelated runtime source", encoding="utf-8")
            module.rep_optional_comment(target, "// MiniCPM cache comment", "// model cache comment", "comment absent")
            self.assertEqual(target.read_text(encoding="utf-8"), "unrelated runtime source")
            target.write_text("// MiniCPM cache comment\n// MiniCPM cache comment", encoding="utf-8")
            with self.assertRaises(SystemExit):
                module.rep_optional_comment(target, "// MiniCPM cache comment", "// model cache comment", "ambiguous comment")

    def test_import_block_uses_final_gemma_only_state_for_idempotence(self):
        source = OVERLAY.read_text(encoding="utf-8")
        new_import = source.split("new_import='''", 1)[1].split("'''", 1)[0]
        self.assertIn("modelImportInProgress", new_import)
        self.assertIn("gemma1bCode", new_import)
        self.assertNotIn("minicpm5Code", new_import)
        self.assertNotIn("remove MiniCPM from Ben import dispatch", source)
        self.assertNotIn("remove MiniCPM profile from Ben import dispatch", source)

    def test_before_insertion_is_idempotent_after_later_block_edits(self):
        import importlib.util
        import tempfile
        spec = importlib.util.spec_from_file_location("phase24_overlay", OVERLAY)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "Contract.kt"
            anchor = "    @Test fun existingContract() {\n"
            block = "    @Test fun insertedContract() {\n        assertTrue(true)\n    }\n\n"
            target.write_text(anchor, encoding="utf-8")
            module.before(target, anchor, block, "before self-test")
            once = target.read_text(encoding="utf-8")
            self.assertIn("insertedContract", once)
            edited = once.replace("assertTrue(true)", "assertTrue(false)")
            target.write_text(edited, encoding="utf-8")
            module.before(target, anchor, block, "before repeat after downstream edit")
            self.assertEqual(target.read_text(encoding="utf-8"), edited)
            target.write_text(edited + block, encoding="utf-8")
            with self.assertRaises(SystemExit):
                module.before(target, anchor, block, "before ambiguous signature")

    def test_registry_resolver_insertion_uses_stable_signature(self):
        source = OVERLAY.read_text(encoding="utf-8")
        self.assertIn("before(r,'    fun recommended(): ModelProfile = embeddingGemma300m", source)
        self.assertNotIn("rep(r,'    fun recommended(): ModelProfile = embeddingGemma300m", source)
        self.assertIn("fun generativeProfile(id: String): ModelProfile?", source)


    def test_phase24_reentry_accepts_verified_phase25_ben_route_contract(self):
        import importlib.util
        import tempfile
        spec = importlib.util.spec_from_file_location("phase24_overlay", OVERLAY)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        q = chr(92) + '"'
        old = f'assertTrue(engine.contains("{q}what should i study{q}").not())'
        new = (
            f'assertTrue(engine.contains("{q}what should i study{q}"))' + "\n" +
            f'        assertTrue(engine.contains("{q}study plan{q}"))'
        )
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "BenMiniCpmPrimaryPathRegressionTest.kt"
            target.write_text(old, encoding="utf-8")
            module.rep_ben_read_only_route(target, old, new, "route first pass")
            self.assertEqual(target.read_text(encoding="utf-8"), new)
            module.rep_ben_read_only_route(target, old, new, "route repeat")
            self.assertEqual(target.read_text(encoding="utf-8"), new)

            phase25 = "\\n".join((
                "BenRetainsItsOwnGeneratorAndFullGroundedContext",
                'source("BenGroundedNeuralPipeline.kt")',
                'source("BenGroundedNeuralPipeline.kt")',
                'engine.contains("neuralPipeline.run(command, chatHistory)")',
                "val actionRouting = engine.substringAfter",
                "assertTrue(pipeline.contains(queryOne))",
                "assertTrue(pipeline.contains(queryTwo))",
                "assertFalse(actionRouting.contains(queryOne))",
                "assertFalse(actionRouting.contains(queryTwo))",
            ))
            target.write_text(phase25, encoding="utf-8")
            module.rep_ben_read_only_route(target, old, new, "Phase-25 downstream replay")
            self.assertEqual(target.read_text(encoding="utf-8"), phase25)

            target.write_text("BenRetainsItsOwnGeneratorAndFullGroundedContext\\n" + phase25, encoding="utf-8")
            with self.assertRaises(SystemExit):
                module.rep_ben_read_only_route(target, old, new, "ambiguous downstream state")

    def test_phase24_runs_after_phase23_before_phase1(self):
        source = DISCOVER.read_text(encoding="utf-8")
        a=source.index("rovex_phase23_ben_minicpm_orbit_overlay.py")
        b=source.index("rovex_phase24_minicpm_qbank_audit_overlay.py")
        c=source.index("rovex_phase1_qbank_stability_overlay.py")
        self.assertLess(a,b); self.assertLess(b,c)


    def test_ben_mutating_commands_remain_on_deterministic_router_and_ben_lab_is_gemma_only(self):
        source = OVERLAY.read_text(encoding="utf-8")
        for phrase in ("create flashcard", "create flash card", "delete flashcard",
                       "delete flash card", "suspend card", "reschedule card",
                       "start quiz", "open study tools"):
            self.assertIn(phrase, source)
        self.assertIn("restore Ben deterministic command routing", source)
        self.assertIn("These operations have explicit deterministic UI/workflow owners.", source)
        self.assertIn('assertFalse(lab.contains("minicpm5Code"))', source)
        self.assertIn('assertTrue(lab.contains("Selected Ben generator:"))', source)

if __name__ == "__main__": unittest.main()
