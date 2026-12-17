# Phase 29B verifier contract update

The generated MiniCPM model-store verifier already accepts `forceHash`, but its prior guard wrapped both the process-local fingerprint cache and the persistent receipt in `!forceHash`. The finalization patch now moves the process-local cache check outside that guard, while still forcing an independent disk hash once when the isolated inference process first starts.
