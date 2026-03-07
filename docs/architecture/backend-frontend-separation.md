# Backend/Frontend Separation

VoiceForge is designed so backend and frontend can be developed independently.

## Backend (FastAPI)
Location: `Backend/orchestrator`

Run backend only:
```powershell
python -m venv .venv
. .venv/Scripts/Activate.ps1
pip install -e Backend/orchestrator[dev]
uvicorn app.main:app --app-dir Backend/orchestrator --host 0.0.0.0 --port 8000 --reload
```

API docs:
- `http://localhost:8000/docs`

## Frontend
Location: `clients/web`

Frontend should call backend through `http://localhost:8000` by default.
Set frontend env like:
- `VITE_API_BASE_URL=http://localhost:8000`
- `VITE_API_KEY=` (optional; required if backend auth is enabled)
- `VITE_API_KEY_ID=` (optional; useful during key rotation)

## CORS
Backend accepts local frontend origins configured by `VOICEFORGE_CORS_ALLOW_ORIGINS`.
Default includes:
- `http://localhost:5173`
- `http://127.0.0.1:5173`
- `http://localhost:3000`

## Integration Contract
Current integration endpoints:
- `POST /v1/conversations/turn`
- `GET /v1/conversations/{conversation_id}`
- `WS /v1/stream/{conversation_id}`

This lets frontend teams build UI independently while backend evolves model integrations.

## API Key Auth (Optional)

Backend auth is off by default. Enable it by setting:
- `VOICEFORGE_API_KEYS=key1,key2`
- Optional: `VOICEFORGE_API_KEY_SCOPES=reader=read,writer=write,streamer=stream`
- Optional: `VOICEFORGE_API_KEY_RECORDS=kid-v1:key1=read|write|stream,kid-v2:key2=read|write|stream`
- Optional: `VOICEFORGE_API_KEY_REVOKED=key1,kid-v2`
- Optional: `VOICEFORGE_API_KEY_EXPIRES=key1=2026-12-31T00:00:00Z,kid-v2=2026-06-01T00:00:00Z`

When enabled:
- REST clients must send `x-api-key` (or `Authorization: Bearer <key>`).
- Browser WebSocket clients can send `?api_key=<key>` in the stream URL.
- Optional key id can be sent with `x-api-key-id` (REST) or `?api_key_id=<kid>` (WebSocket).
- Scope mapping:
  - `read`: `GET /v1/conversations/{conversation_id}`
  - `write`: `POST /v1/conversations/turn`
  - `stream`: `WS /v1/stream/{conversation_id}`
  - `admin`: runtime auth-control endpoints

Redis-backed revocation/expiration (optional):
- Revocation key: `${VOICEFORGE_AUTH_REDIS_PREFIX}:revoked:kid:<kid>` or `${...}:revoked:key:<fingerprint>`
- Expiration key: `${VOICEFORGE_AUTH_REDIS_PREFIX}:expires:kid:<kid>` or `${...}:expires:key:<fingerprint>`

