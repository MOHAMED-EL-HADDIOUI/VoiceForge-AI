# Session Manager

VoiceForge Session Manager is a dedicated FastAPI service for centralized conversation/session state.

## Features

- Redis-backed session storage with in-memory fail-open fallback
- Configurable TTL (default 24h)
- Session metadata support (`user_id`, `org_id`, `model_preferences`, `cache_fingerprints`)
- Stream replay payload storage for idempotent websocket recovery
- Session migration marker endpoint for load-balancing orchestration
- Health/readiness and Prometheus metrics

## Endpoints

- `GET /health/live`
- `GET /health/ready`
- `GET /metrics`
- `POST /sessions`
- `GET /sessions/{session_id}`
- `PUT /sessions/{session_id}`
- `DELETE /sessions/{session_id}`
- `GET /sessions`
- `GET /sessions/owner/{owner}`
- `DELETE /sessions/owner/{owner}`
- `POST /sessions/{session_id}/models`
- `POST /sessions/{session_id}/turns`
- `POST /sessions/{session_id}/ensure-owner`
- `POST /sessions/{session_id}/ensure-org`
- `GET /sessions/{session_id}/stream-requests/{request_id}`
- `PUT /sessions/{session_id}/stream-requests/{request_id}`
- `POST /sessions/{session_id}/migrate`

## Run locally

```powershell
pip install -e Backend/session-manager[dev]
uvicorn voiceforge_session.main:app --app-dir Backend/session-manager --host 0.0.0.0 --port 8300 --reload
```

## Environment

- `VOICEFORGE_SESSION_MANAGER_REDIS_URL`
- `VOICEFORGE_SESSION_MANAGER_TTL_SECONDS`
- `VOICEFORGE_SESSION_MANAGER_FAIL_OPEN`
- `VOICEFORGE_SESSION_MANAGER_REDIS_PREFIX`
