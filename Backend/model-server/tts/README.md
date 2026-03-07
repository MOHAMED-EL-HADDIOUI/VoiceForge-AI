# TTS Service

Voxtral speech service exposing OpenAI-compatible speech APIs:

- `GET /v1/models`
- `POST /v1/audio/speech`
- health and metrics endpoints

Environment:

- `VOICEFORGE_MODEL_TTS_BACKEND=onnxruntime|mock`
- `VOICEFORGE_MODEL_TTS_MODEL_PATH=D:/Files/Voxtral-mini-realtime`
- `VOICEFORGE_MODEL_TTS_ENABLE_MOCK_FALLBACK=true|false`
