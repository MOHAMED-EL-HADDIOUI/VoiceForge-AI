# Local Development

## Prerequisites
- Docker Desktop
- Python 3.11+

## Environment setup
Copy the tracked template and choose an environment profile:

```powershell
Copy-Item .env.example .env
```

Optional profile overlays:

- `.env.development` for local mocks and minimal dependencies
- `.env.staging` for pre-production validation
- `.env.production` for hardened defaults (expects real secrets)

Key variables for local full stack:

- `VOICEFORGE_SESSION_MANAGER_ENABLED=true` to use centralized session service
- `VOICEFORGE_CONVERSATION_INFERENCE_MODE=openai_compatible` for real LLM calls
- `VOICEFORGE_MODEL_LLM_BACKEND=personaplex` to enable PersonaPlex adapter path

## Start local stack
```powershell
docker compose -f infrastructure/docker/docker-compose.yml up --build
```

This stack includes:

- API gateway (Traefik): `http://localhost:8080`
- Orchestrator: `http://localhost:8000`
- Session manager: `http://localhost:8300`
- LLM model service: `http://localhost:8001`
- ASR model service: `http://localhost:8002`
- TTS model service: `http://localhost:8003`
- Analytics service: `http://localhost:8100`

## Gateway E2E Smoke Test

Run the full gateway -> orchestrator -> model service smoke test:

```powershell
$env:VOICEFORGE_RUN_E2E_GATEWAY="1"
$env:VOICEFORGE_E2E_USE_REAL_MODELS="0"
pytest -q tests/integration/test_e2e_gateway.py
```

To try local GPU-backed models instead of mock backends:

```powershell
$env:VOICEFORGE_RUN_E2E_GATEWAY="1"
$env:VOICEFORGE_E2E_USE_REAL_MODELS="1"
pytest -q tests/integration/test_e2e_gateway.py
```

## Run tests
```powershell
python -m venv .venv
. .venv/Scripts/Activate.ps1
pip install -e Backend/orchestrator[dev]
pytest
```

## API docs
- http://localhost:8000/docs

## Real conversation inference (personaplex-7b-v1)

Set these in `.env` to call a real OpenAI-compatible model backend:

```powershell
VOICEFORGE_CONVERSATION_INFERENCE_MODE=openai_compatible
VOICEFORGE_CONVERSATION_INFERENCE_BASE_URL=http://model-llm:8001
VOICEFORGE_CONVERSATION_INFERENCE_CHAT_PATH=/v1/chat/completions
VOICEFORGE_CONVERSATION_INFERENCE_HEALTH_PATH=/v1/models
VOICEFORGE_CONVERSATION_INFERENCE_API_KEY=
```

PersonaPlex-specific orchestrator routing:

```powershell
VOICEFORGE_PERSONAPLEX_MODEL_SERVER_URL=http://model-llm:8001
VOICEFORGE_PERSONAPLEX_TIMEOUT=30
VOICEFORGE_PERSONAPLEX_RETRY_ATTEMPTS=3
VOICEFORGE_PERSONAPLEX_ENABLE_CACHING=true
PERSONAPLEX_TIMEOUT_SECONDS=60
PERSONAPLEX_RATE_LIMIT_RPS=8
```

## Performance path flags (Path C)

Enable semantic cache in orchestrator:

```powershell
VOICEFORGE_SEMANTIC_CACHE_ENABLED=true
VOICEFORGE_SEMANTIC_CACHE_SIMILARITY_THRESHOLD=0.9
VOICEFORGE_SEMANTIC_CACHE_WARM_QUERIES=pricing limits,api key rotation
```

Enable batched inference in model services:

```powershell
VOICEFORGE_MODEL_LLM_BATCH_ENABLED=true
VOICEFORGE_MODEL_ASR_BATCH_ENABLED=true
VOICEFORGE_MODEL_TTS_BATCH_ENABLED=true
VOICEFORGE_MODEL_LLM_BATCH_WINDOW_MS=50
VOICEFORGE_MODEL_ASR_BATCH_WINDOW_MS=50
VOICEFORGE_MODEL_TTS_BATCH_WINDOW_MS=50
```

