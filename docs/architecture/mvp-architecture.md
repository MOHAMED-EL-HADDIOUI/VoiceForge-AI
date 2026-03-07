# MVP Architecture Notes

This scaffold implements the first working layer of the architecture from `descption.md`.

Implemented now:
- FastAPI orchestrator with model selection and conversation/session orchestration
- REST and WebSocket entry points for real-time flow
- Dedicated session-manager service for centralized session persistence (Redis + in-memory fallback)
- Local infra stack: PostgreSQL, Redis, MinIO, Qdrant, RabbitMQ
- Configurable conversation inference:
  - `mock` mode for deterministic local development
  - `openai_compatible` mode for real model backends (for example vLLM)

Planned next:
- Integrate additional real inference backends for ASR and TTS
- Add API gateway policy and auth
- Add tracing, metrics, and billing event pipelines

Phase-2 implementation status:
- `Backend/model-server/llm`: OpenAI-compatible chat completions with vLLM adapter and mock fallback
- `Backend/model-server/asr`: OpenAI-compatible audio transcription with Faster-Whisper adapter and mock fallback
- `Backend/model-server/tts`: OpenAI-compatible speech endpoint with ONNX Runtime adapter and mock fallback
- `Backend/api-gateway`: Traefik routing, rate limiting, and optional auth-forward route
- `Backend/analytics`: Conversation metric ingestion with PostgreSQL persistence and Prometheus metrics

