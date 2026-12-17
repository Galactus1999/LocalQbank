# Phase 29 — Independent MiniCPM runtime hardening

This phase completes the independent MiniCPM runtime's integrity, lifecycle, recovery, and telemetry boundaries without moving MiniCPM back into Ben's model registry.

## Runtime guarantees

- MiniCPM remains in the dedicated `:minicpm_process`; the application process guard now recognizes both Ben's `:inference_process` and MiniCPM's process so the second process does not initialize the main study-engine graph.
- The model store validates the expected byte length and SHA-256. The workspace may reuse a private metadata receipt to avoid repeatedly hashing a large model on Activity recreation. The isolated inference process independently hashes the model once per process before opening LiteRT-LM, then caches that verified file fingerprint only in its own process.
- Generation uses LiteRT-LM's streaming API. A single native generation owns the native mutex; request generations fence stale cancellation/watchdog callbacks.
- Explicit cancellation, superseding requests, STOP, and service teardown request native cancellation. If native ownership does not release within 12 seconds, the watchdog may terminate only the process whose name is verified as `:minicpm_process`. It never kills the main app or Ben's inference process.
- Model import and deletion wait for the current generation to finish and retire the MiniCPM controller before modifying model bytes. Sending is disabled while import integrity is unresolved.
- Analytics are counts and latency only. A file lock plus AtomicFile is the cross-process source of truth; the previous `minicpm_analytics` SharedPreferences counters are imported on first write. Prompt and answer text are never recorded.

## Validation

The CI overlay includes source-contract and idempotence tests. The instrumentation test `MiniCpmRealModelInstrumentedTest` requires the real model to be installed; it validates SHA-256, runtime initialization, streamed output, cancellation, and a subsequent generation.

A passing emulator build or no-model IPC test does **not** prove actual model inference. Final Phase 2 device acceptance still requires running that instrumentation test on the target OnePlus SM8650 with the user's installed MiniCPM model, then inspecting logcat, peak PSS, cancellation-release time, and thermal behavior. ADB/device access was not available in the current execution environment, so no physical-device inference result is claimed.

Ben remains a separate Gemma/EmbeddingGemma pathway. MiniCPM is not registered in Ben's model lab or registry; Orbit continues to expose only the MiniCPM workspace destination.
