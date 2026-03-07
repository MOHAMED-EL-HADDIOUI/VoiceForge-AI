# Project Organization

This repository is organized as a monorepo with clear separation between frontend apps, backend services, platform infrastructure, and operational tooling.

## Frontend

- `clients/web`: React + TypeScript + Vite browser client.
- `clients/mobile`: Expo + React Native mobile client.
- `clients/sdk/typescript`: Official TypeScript SDK package (`@voiceforge/sdk`).
- `clients/sdk/python`: Official Python SDK package (`voiceforge-sdk`).

## Backend

- `Backend/orchestrator`: Primary FastAPI service (REST + WebSocket APIs, auth, routing, session orchestration).
- `Backend/api-gateway`: Traefik config and container for ingress routing/rate limits.
- `Backend/model-server/llm`: LLM model-serving API.
- `Backend/model-server/asr`: ASR model-serving API.
- `Backend/model-server/tts`: TTS model-serving API.
- `Backend/analytics`: Metrics ingestion and analytics persistence service.
- `Backend/billing`: Billing, invoices, metering, and Stripe webhook integration.
- `Backend/session-manager`: Dedicated centralized session management service.

## Infrastructure

- `infrastructure/docker`: Local development stack (`docker-compose.yml`).
- `infrastructure/kubernetes`: Kubernetes manifests for deployment.
- `infrastructure/terraform`: IaC modules and environment overlays (AWS/GCP).
- `infrastructure/monitoring`: Prometheus, Grafana, Loki, and Promtail configs.

## Models and Assets

- `models`: Local model artifacts, tokenizer files, and model documentation.

## Tests

- `tests/unit`: Unit tests by service/domain.
- `tests/integration`: End-to-end and cross-service contract tests.
- `tests/load`: k6 + smoke load/performance tests.
- `tests/security`: Security tests and abuse profile scripts.

## Scripts

- `scripts/ci`: CI helper scripts and trend checks.
- `scripts/db`: Database backup/restore utilities.
- `scripts/security`: Operational security utilities (for example secret rotation).

## Documentation and Samples

- `docs`: API, architecture, deployment, legal, guide, and security documentation.
- `examples`: Sample apps for common product use cases.

## Practical Working Rules

- Frontend feature work should stay in `clients/*`.
- Backend API and service changes should stay in `Backend/*`.
- Deployment or runtime platform changes should stay in `infrastructure/*`.
- Keep generated artifacts local-only: `node_modules`, `dist`, `.venv`, and `__pycache__` should not be committed.

