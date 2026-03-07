# API Notes

Current endpoints:
- `GET /health/live`
- `GET /health/ready`
- `POST /v1/conversations/turn`
- `GET /v1/conversations/{conversation_id}`
- `WS /v1/stream/{conversation_id}`
- `POST /v1/admin/keys/revoke`
- `POST /v1/admin/keys/restore`
- `POST /v1/admin/keys/expire`
- `DELETE /v1/admin/keys/expire`
- `POST /v1/admin/keys/state`
- `GET /v1/auth/config`
- `POST /v1/auth/login`
- `GET /v1/auth/me`
- `POST /v1/auth/refresh`
- `POST /v1/auth/logout`
- `GET /v1/auth/export-data`
- `DELETE /v1/auth/delete-data`

Model service endpoints:
- LLM:
  - `GET /v1/models`
  - `POST /v1/chat/completions`
- ASR:
  - `GET /v1/models`
  - `POST /v1/audio/transcriptions`
- TTS:
  - `GET /v1/models`
  - `POST /v1/audio/speech`

Analytics service endpoints:
- `POST /v1/metrics/conversations`
- `GET /v1/metrics/conversations/recent`

Conversation inference supports:
- `mock` mode (deterministic stub output)
- `openai_compatible` mode (real chat completion call via configured backend endpoint)

For real inference, configure:
- `VOICEFORGE_CONVERSATION_INFERENCE_MODE=openai_compatible`
- `VOICEFORGE_CONVERSATION_INFERENCE_BASE_URL=<model-endpoint>`
