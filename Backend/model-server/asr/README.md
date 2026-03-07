# ASR Service

Qwen3 ASR service exposing OpenAI-compatible transcription APIs:

- `GET /v1/models`
- `POST /v1/audio/transcriptions`
- health and metrics endpoints

Environment:

- `VOICEFORGE_MODEL_ASR_BACKEND=faster_whisper|mock`
- `VOICEFORGE_MODEL_ASR_MODEL_PATH=D:/Files/Qwen3-ASR-1.7B`
- `VOICEFORGE_MODEL_ASR_ENABLE_MOCK_FALLBACK=true|false`
