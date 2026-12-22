# Phase 29B source-shape diagnostic

The MiniCPM finalization overlay is deliberately fail-closed. If the generated model-store verifier differs from the expected signature, CI emits the exact verifier method body rather than applying a speculative replacement. The diagnostic is used to align the patch with the generated source and will be removed once the source contract is stable.
