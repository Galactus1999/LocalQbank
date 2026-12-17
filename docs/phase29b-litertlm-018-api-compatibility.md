# LiteRT-LM 0.18.0 API compatibility

This project pins `com.google.ai.edge.litertlm:litertlm-android:0.18.0`. That release exposes coroutine streaming as `Conversation.sendMessageAsync(...): Flow<Message>`; `sendMessageStream` belongs to the newer API surface. The per-conversation output cap is configured through `ConversationConfig.maxOutputToken`, not a per-call `sendMessageStream` argument. The MiniCPM service now uses the pinned release's Flow API and streams each chunk to the Binder client.
