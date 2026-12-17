# MiniCPM recovery and conversation durability

The MiniCPM emergency-stop action increments a reset generation in the UI process. Each generation request carries that value across Binder IPC; the isolated service clears its own process-local failure circuit only when it observes a new generation. This avoids relying on cross-process SharedPreferences cache coherence.

Conversation restore reads through Android AtomicFile, allowing recovery from AtomicFile's backup after a process interruption during a write rather than parsing a partially written base file.
