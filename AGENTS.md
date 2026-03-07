# Repository Guidelines

## Project Structure & Module Organization
- `Backend/`: Python microservices (`orchestrator`, `session-manager`, `analytics`, `billing`, `model-server/*`).
- `clients/web/`: React + TypeScript + Vite frontend.
- `clients/mobile/`: Expo React Native app.
- `clients/sdk/typescript/` and `clients/sdk/python/`: official client SDKs.
- `tests/`: shared Python test suites (`unit/`, `integration/`, `load/`, `security/`).
- `infrastructure/`: Docker, Kubernetes, Terraform, and monitoring assets.
- `docs/`, `examples/`, `models/`, and `scripts/` hold product docs, sample apps, model artifacts, and automation helpers.

## Build, Test, and Development Commands
- Root stack (Docker): `docker compose -f infrastructure/docker/docker-compose.yml up --build`
- Backend local dev: `pip install -e Backend/orchestrator[dev]` then `uvicorn app.main:app --app-dir Backend/orchestrator --reload`
- Python tests (repo root): `pytest`
- Web app:
  - `cd clients/web && npm install`
  - `npm run dev` (local UI), `npm run build` (production bundle)
  - `npm run lint`, `npm run typecheck`, `npm run test`
- TypeScript SDK: `cd clients/sdk/typescript && npm run build && npm test`
- Mobile app: `cd clients/mobile && npm run start` (Expo)

## Coding Style & Naming Conventions
- Python: 4-space indentation, type hints, `snake_case` modules/functions, `PascalCase` classes.
- TypeScript/React: Prettier + ESLint enforced in `clients/web/`.
- Web formatting defaults (`clients/web/.prettierrc`): semicolons on, double quotes, `tabWidth: 2`, `printWidth: 100`.
- React component files use `PascalCase` exports; tests live beside features or in `tests/` with explicit names.

## Testing Guidelines
- Python uses `pytest`; name files `test_*.py`.
- Web and TS SDK use `vitest`; name files `*.test.ts` / `*.test.tsx`.
- Run targeted suites before PRs:
  - `pytest tests/unit`
  - `cd clients/web && npm run test:coverage`
- No global coverage threshold is currently enforced; new behavior should ship with regression tests.

## Commit & Pull Request Guidelines
- This checkout does not include `.git` history, so follow Conventional Commits: `feat(scope): summary`, `fix(scope): summary`, `test(scope): summary`.
- Keep commits focused and atomic; include tests with code changes.
- PRs should include:
  - clear problem/solution summary
  - linked issue (if available)
  - test evidence (command list + result)
  - UI screenshots/video for `clients/web` or `clients/mobile` changes

## Security & Configuration Tips
- Copy env templates before running services (`.env.example` where available).
- Do not commit secrets, API keys, or generated artifacts (`coverage/`, local build outputs, `.venv/`).
- Use `tests/security/` scripts for staged hardening checks before production rollout.
