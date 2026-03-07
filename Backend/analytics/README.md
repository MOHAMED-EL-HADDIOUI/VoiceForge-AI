# Analytics

VoiceForge analytics service ingests conversation metrics and persists them to PostgreSQL,
with fail-open in-memory buffering for local/dev resilience.

## Endpoints

- `GET /health/live`
- `GET /health/ready`
- `GET /metrics` (Prometheus text format)
- `POST /v1/metrics/conversations`
- `GET /v1/metrics/conversations/recent?limit=50`

## Storage

- Primary: PostgreSQL (`VOICEFORGE_ANALYTICS_DATABASE_URL`)
- Fallback: in-memory ring buffer (enabled with `VOICEFORGE_ANALYTICS_FAIL_OPEN=true`)

## Migrations

Alembic migrations are in `Backend/analytics/alembic`.

```bash
alembic -c Backend/analytics/alembic.ini upgrade head
alembic -c Backend/analytics/alembic.ini downgrade -1
```
