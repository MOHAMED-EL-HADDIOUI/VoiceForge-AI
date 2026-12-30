# VoiceForge AI

VoiceForge AI is a production-ready, multi-model voice orchestration platform powered by PersonaPlex-7B (NVIDIA's real-time speech-to-speech AI).

## 🚀 Quick Start

**Frontend is 100% complete!** Choose your setup method:

### 1. Frontend Only (Fastest - 2 minutes)
Perfect for UI development with mock data:
```bash
cd clients/web
npm install && npm run dev
# Open http://localhost:5173
```

### 2. Full Stack Mock Mode (5 minutes)
Complete platform with simulated AI responses:
```bash
# Terminal 1: Backend
pip install -e Backend/orchestrator[dev]
uvicorn app.main:app --app-dir Backend/orchestrator --reload

# Terminal 2: Frontend
cd clients/web
npm install && npm run dev
```

### 3. With Real AI Models (30-60 minutes)
Production-ready with Llama-2 or OpenAI:
```bash
# Automated setup (Linux/macOS)
bash scripts/setup_model.sh

# Automated setup (Windows)
scripts\setup_model.bat
```

**📚 Documentation:**
- [QUICK_START.md](./QUICK_START.md) - Detailed setup guide
- [BACKEND_MODEL_INTEGRATION_GUIDE.md](./BACKEND_MODEL_INTEGRATION_GUIDE.md) - AI model integration

---

## ✨ Current Status

**Phase 1: Foundation - 90% Complete**

- ✅ **Frontend:** 100% complete with all tests passing (203/203)
- ✅ **Voice Components:** Recording, playback, visualization
- ✅ **Chat Interface:** Full conversation management
- ✅ **Analytics Dashboard:** Usage metrics and charts
- 🔄 **Backend:** Mock mode working, AI models pending
- 📝 **Documentation:** Comprehensive guides and checklists

**See [PHASE_1_COMPLETION_REPORT.md](./PHASE_1_COMPLETION_REPORT.md) for details.**

---

## Core Features

### Voice AI Platform
- **PersonaPlex-7B Integration** - Real-time speech-to-speech conversational AI
- **Multi-Model Routing** - Dynamic model selection with cost-aware routing and failover
- **Streaming & REST APIs** - WebSocket streaming + REST endpoints with idempotent replay
- **Semantic Caching** - Context-aware response caching with similarity matching
- **Micro-Batching** - GPU-aware dynamic batching for ASR/LLM/TTS

### New Advanced Features

#### 🎤 Voice Cloning
Create custom voice profiles from audio samples:
- Extract voice embeddings with WavLM
- Fine-tune voice models
- Synthesize speech with cloned voices
- Multi-language support

#### 👥 Real-Time Collaboration
Multi-user voice sessions:
- Collaborative conversation rooms
- Real-time presence tracking
- WebSocket-based communication
- Up to 50 participants per room

#### 🌍 Multi-Language Translation
Support for 12+ languages:
- Real-time text translation
- Automatic language detection
- Translation caching for performance
- Formatting preservation

#### 🔔 Webhooks
Event-driven integrations:
- Subscribe to conversation events
- Secure HMAC signature verification
- Automatic retries with exponential backoff
- Custom event filtering

#### 📊 Advanced Analytics
AI-powered insights:
- Conversation sentiment analysis
- Usage predictions and forecasting
- Anomaly detection
- Cost breakdowns by model/user/operation
- Topic extraction

### Platform Services
- **Orchestrator** - FastAPI service with REST + WebSocket streaming
- **Model Servers** - Dedicated LLM/ASR/TTS services with OpenAI-compatible APIs
- **Session Manager** - Centralized session persistence with Redis HA
- **Analytics** - PostgreSQL-backed metrics with Prometheus export
- **Billing** - Stripe integration with usage metering and quota enforcement
- **Collaboration** - Real-time multi-user voice sessions
- **Voice Cloning** - Custom voice profile creation and synthesis
- **Translation** - Multi-language translation service
- **API Gateway** - Traefik routing with rate limiting

## Quick Start

1. Create environment file:
```powershell
Copy-Item .env.example .env
```

2. Start local stack:
```powershell
docker compose -f infrastructure/docker/docker-compose.yml up --build
```

3. Open API docs:
`http://localhost:8000/docs`

4. Run tests (from repo root):
```powershell
python -m venv .venv
. .venv/Scripts/Activate.ps1
pip install -e Backend/orchestrator[dev]
pytest
```

## Develop Backend Separately From Frontend

Backend-only workflow:
```powershell
python -m venv .venv
. .venv/Scripts/Activate.ps1
pip install -e Backend/orchestrator[dev]
uvicorn app.main:app --app-dir Backend/orchestrator --host 0.0.0.0 --port 8000 --reload
```

Frontend can run independently in `clients/web` and call:
- `http://localhost:8000` (REST)
- `ws://localhost:8000/v1/stream/{conversation_id}` (WebSocket)

See `docs/architecture/backend-frontend-separation.md` for contract details.

Frontend-only workflow:
```powershell
cd clients/web
Copy-Item .env.example .env
npm install
npm run dev
npm test
npm run build
```

Environment profiles:
- `.env.example`: full variable reference with placeholders
- `.env.development`: local defaults
- `.env.staging`: staging defaults
- `.env.production`: production defaults (secrets required)

Web streaming UX:
- The web console uses bounded auto-retry for transient WebSocket disconnects and reuses a stable `request_id` so reconnects replay without duplicate turns.
- Connection status shows live retry progress (attempt and phase) while reconnecting/replaying.

Optional auth:
- Set `VOICEFORGE_API_KEYS=key1,key2` in `.env` to require API keys on backend routes.
- Set `VITE_API_KEY=<key>` in `clients/web/.env` to authenticate the web client.
- Optional key id for rotation: `VITE_API_KEY_ID=<kid>`
- End-user login mode:
  - `VOICEFORGE_USER_AUTH_ENABLED=true`
  - `VOICEFORGE_USER_AUTH_USERS=user1@example.com:password1,user2@example.com:password2`
  - `VOICEFORGE_USER_AUTH_SECRET=<long-random-secret>`
  - Optional DB override: `DATABASE_URL=postgresql://...` (used for user/auth tables)
  - `VOICEFORGE_USER_AUTH_DB_PATH=artifacts/user-auth.db`
  - `VOICEFORGE_USER_AUTH_REFRESH_TOKEN_TTL_SECONDS=2592000`
  - `VITE_REQUIRE_AUTH=true`
  - Web login uses `POST /v1/auth/login`; refresh rotation uses `POST /v1/auth/refresh`; logout uses `POST /v1/auth/logout`.
- Optional scoped keys: `VOICEFORGE_API_KEY_SCOPES=reader=read,writer=write,streamer=stream`
- Rotation records: `VOICEFORGE_API_KEY_RECORDS=kid-v1:key1=read|write|stream,kid-v2:key2=read`
- Static revocation: `VOICEFORGE_API_KEY_REVOKED=key1,kid-v1`
- Static expiration: `VOICEFORGE_API_KEY_EXPIRES=key1=2026-12-31T00:00:00Z,kid-v2=2026-06-01T00:00:00Z`

Conversation inference modes:
- `VOICEFORGE_CONVERSATION_INFERENCE_MODE=mock` keeps deterministic local stub responses.
- `VOICEFORGE_CONVERSATION_INFERENCE_MODE=openai_compatible` enables real model calls.
- For real inference set:
  - `VOICEFORGE_CONVERSATION_INFERENCE_BASE_URL=http://model-llm:8001`
  - `VOICEFORGE_CONVERSATION_INFERENCE_CHAT_PATH=/v1/chat/completions`
  - `VOICEFORGE_CONVERSATION_INFERENCE_HEALTH_PATH=/v1/models`
  - `VOICEFORGE_CONVERSATION_INFERENCE_API_KEY=<optional>`

Voice assets storage backend:
- `VOICEFORGE_VOICE_ASSETS_BACKEND=sqlite` (default) or `mongodb`
- `VOICEFORGE_VOICE_ASSETS_MONGODB_URL=mongodb://localhost:27017`
- `VOICEFORGE_VOICE_ASSETS_MONGODB_DATABASE=voiceforge`

SDK typecheck workflow (if SDK packages are present in your checkout):
```powershell
cd clients/sdk/typescript
npm install
npm run typecheck
npm test
```

Python SDK workflow (if SDK packages are present in your checkout):
```powershell
cd clients/sdk/python
pip install -e .
```

## CI

GitHub Actions runs on every push and pull request:
- Python lint + unit tests
- TypeScript SDK typecheck + tests (when SDK packages are present)
- Web client tests + coverage + production build
- Mobile client tests + coverage + typecheck
- Integration test scaffold (runs only when `tests/integration` includes `test_*.py`)
- Load test scaffold (runs only when `tests/load` includes `test_*.py`)
Scaffold entry points live in `scripts/ci/check_integration.sh` and `scripts/ci/check_load.sh`.
These scripts use `pytest` when available, with `python -m pytest` / `python3 -m pytest` fallback in CI environments where only Python entrypoints are on `PATH`.

Current integration coverage includes:
- `tests/integration/test_orchestrator_auth_lifecycle.py` covering admin revoke/restore and expire/clear key lifecycles across REST + WebSocket flows.
- `tests/integration/test_orchestrator_stream_replay.py` covering `request_id` replay semantics after mid-stream disconnects, in-progress recovery with single assistant-turn persistence, replaying completed requests after newer turns, and mismatch-reuse guardrails (`request_id` reused with a different message) without duplicate persisted turns.

Current load coverage includes:
- `tests/load/test_orchestrator_load_smoke.py` with REST burst and repeated WebSocket stream smoke checks.
- `tests/load/test_orchestrator_load_smoke.py` also includes replay-retry stability checks with forced disconnect/reconnect using stable `request_id`, tracking replay latency and turn-count drift.
- `tests/load/k6/realistic_voice_workload.js` for burst + sustained enterprise traffic patterns with model-switching payloads.
- Load smoke tests print p50/p95/max timing summaries in CI logs (via `scripts/ci/check_load.sh`).
- CI uploads `artifacts/load-smoke-metrics.json` as a run artifact.
- Set `VOICEFORGE_LOAD_METRICS_PATH` to override the local metrics output path.
- CI uploads `web-coverage` and `mobile-coverage` artifacts containing coverage reports and lcov outputs.
- CI attempts warn-only trend comparison against the previous `load-smoke-metrics` artifact using `scripts/ci/check_load_trend.py` (latency deltas + replay turn-drift correctness guard).
- Tune trend warnings with `--warn-threshold-percent`, `--warn-replay-turn-drift-max` (default `0` for strict replay correctness), and optional `--warn-replay-turn-drift-increase-percent`.
- Current CI values: `--warn-threshold-percent 20`, `--warn-replay-turn-drift-max 0`, `--warn-replay-turn-drift-increase-percent 50`.

## Repository Layout

```text
Backend/
  orchestrator/        FastAPI orchestration service (working MVP scaffold)
  api-gateway/         Traefik routing, rate limiting, and auth-forwarding
  model-server/        LLM/ASR/TTS model-serving microservices
  session-manager/     Dedicated centralized session service (Redis + fallback)
  analytics/           Metrics ingestion + PostgreSQL persistence
  billing/             Billing APIs, metering, and Stripe webhook handling
clients/
  web/                 React + Vite web console
  mobile/              Expo React Native mobile app
  sdk/
    typescript/        Official TypeScript SDK (`@voiceforge/sdk`)
    python/            Official Python SDK (`voiceforge-sdk`)
examples/
  voice-assistant/ meeting-transcriber/ podcast-generator/ support-bot/ emotion-analyzer/ speaker-tracker
infrastructure/
  docker/ kubernetes/ terraform/ monitoring/ (k8s/docker active, terraform/monitoring staged)
models/
  personaplex-7b-v1/   Local model artifacts and model card docs
scripts/
  ci/ db/ security/    Automation for CI checks, database ops, and secret rotation
tests/
  unit/ integration/ load/ security/
docs/
  api/ architecture/ blog/ deployment/ guides/ legal/ security/
```

## API Endpoints

### Core Conversation
- `POST /v1/conversations/turn` - Send message
- `GET /v1/conversations` - List conversations
- `GET /v1/conversations/{id}` - Get conversation
- `WS /v1/stream/{id}` - WebSocket streaming with replay

### Voice Cloning
- `POST /v1/voices/clone` - Clone voice from audio
- `GET /v1/voices` - List voice profiles
- `POST /v1/voices/{id}/synthesize` - Synthesize with cloned voice
- `DELETE /v1/voices/{id}` - Delete voice profile

### Collaboration
- `POST /v1/rooms` - Create collaboration room
- `WS /v1/rooms/{id}/ws` - Join room via WebSocket
- `GET /v1/rooms/{id}/participants` - List participants

### Translation
- `POST /v1/translate` - Translate text
- `POST /v1/detect` - Detect language
- `GET /v1/languages` - List supported languages

### Advanced Analytics
- `GET /v1/analytics/conversations/{id}/insights` - Conversation insights
- `GET /v1/analytics/usage` - Usage analytics
- `GET /v1/analytics/predictions` - Usage predictions
- `GET /v1/analytics/anomalies` - Anomaly detection
- `GET /v1/analytics/costs` - Cost breakdown

### Webhooks
- `POST /v1/webhooks/endpoints` - Register webhook
- `GET /v1/webhooks/endpoints` - List webhooks
- `DELETE /v1/webhooks/endpoints/{id}` - Delete webhook

### Authentication & Admin
- `POST /v1/auth/login` - User login
- `POST /v1/auth/refresh` - Refresh token
- `POST /v1/auth/logout` - Logout
- `GET /v1/auth/me` - Get current user
- `POST /v1/admin/keys/revoke` - Revoke API key
- `POST /v1/admin/keys/restore` - Restore API key

## Scope of Current Cut

This is a production-minded foundation. Conversation inference is now pluggable with:
- mock mode (deterministic local behavior)
- OpenAI-compatible mode (real model backend call path)

ASR and TTS now have dedicated model-service APIs (`/v1/audio/transcriptions`, `/v1/audio/speech`)
with runtime adapters (Faster-Whisper / ONNX Runtime) and mock fallback for CI-safe operation.


## Local data and secrets

Do not commit real environment files or runtime databases. Copy the relevant `.env.example` to a local `.env` file and keep provider credentials outside version control. The `artifacts/user-auth.db` database stores user accounts, password hashes, and refresh-token state; the `artifacts/voice-assets.db` databases store voice enrollment/profile data. They are created locally by the backend and are intentionally excluded from Git. If you need sample data, generate synthetic fixtures through tests or local setup scripts rather than committing a live database.
