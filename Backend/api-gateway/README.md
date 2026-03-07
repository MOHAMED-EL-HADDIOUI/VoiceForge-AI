# API Gateway

VoiceForge API gateway uses Traefik for:

- HTTP entrypoint routing
- rate limiting middleware
- auth-forwarding route (optional secure path)
- observability (`/ping`, Prometheus, access logs)

## Routes

- `/v1/*` and `/health/*` -> orchestrator
- `/model/llm/*` -> LLM model service
- `/model/asr/*` -> ASR model service
- `/model/tts/*` -> TTS model service
- `/analytics/*` -> analytics service
- `/secure/v1/*` -> orchestrator with forward-auth middleware

## Files

- `Backend/api-gateway/traefik/traefik.yml` (static config)
- `Backend/api-gateway/traefik/dynamic.yml` (routers/middlewares/services)
- `Backend/api-gateway/Dockerfile`
