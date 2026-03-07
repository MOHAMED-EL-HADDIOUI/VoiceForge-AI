# LLM Service

PersonaPlex chat service exposing OpenAI-compatible APIs:

- `GET /v1/models`
- `POST /v1/chat/completions` (streaming + non-streaming)
- `GET /health/live`
- `GET /health/ready`
- `GET /metrics`
- `GET /admin/queue`
- `POST /admin/reload_model`

Backends:

- `VOICEFORGE_MODEL_LLM_BACKEND=personaplex`
- `VOICEFORGE_MODEL_LLM_BACKEND=openai_compatible`
- `VOICEFORGE_MODEL_LLM_BACKEND=mock`

PersonaPlex runtime:

- `VOICEFORGE_MODEL_LLM_MODEL_PATH=/models/personaplex-7b-v1`
- `PERSONAPLEX_MODEL_PATH=/models/personaplex-7b-v1`
- `PERSONAPLEX_TENSOR_PARALLEL=1`
- `PERSONAPLEX_GPU_MEMORY_UTIL=0.90`
- `PERSONAPLEX_MAX_CONTEXT=16384`
- `PERSONAPLEX_DTYPE=auto`
- `PERSONAPLEX_TIMEOUT_SECONDS=60`
- `PERSONAPLEX_RATE_LIMIT_RPS=8`
