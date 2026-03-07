# Database Migrations

VoiceForge uses Alembic for schema evolution in both:

- `Backend/orchestrator/alembic/`
- `Backend/analytics/alembic/`

## Orchestrator

Upgrade:

```bash
export VOICEFORGE_DATABASE_URL="postgresql://voiceforge:voiceforge@localhost:5432/voiceforge"
alembic -c Backend/orchestrator/alembic.ini upgrade head
```

Rollback one revision:

```bash
alembic -c Backend/orchestrator/alembic.ini downgrade -1
```

Rollback to baseline:

```bash
alembic -c Backend/orchestrator/alembic.ini downgrade base
```

## Analytics

Upgrade:

```bash
export VOICEFORGE_ANALYTICS_DATABASE_URL="postgresql://voiceforge:voiceforge@localhost:5432/voiceforge"
alembic -c Backend/analytics/alembic.ini upgrade head
```

Rollback one revision:

```bash
alembic -c Backend/analytics/alembic.ini downgrade -1
```

Rollback to baseline:

```bash
alembic -c Backend/analytics/alembic.ini downgrade base
```

## Seed Data

Current migrations bootstrap:

- model catalog rows (conversation/asr/tts references)
- API key metadata and tier reference rows

These seed records are intended as baseline launch defaults and can be modified by later migrations.

## Performance Revisions

Recent revisions for performance hardening:

- Orchestrator: `0003_performance_indexes`
  - adds compound indexes for model preference and catalog access patterns
- Analytics: `0004_query_optimization`
  - adds compound indexes for conversation metrics filtering and timeline queries

## CI Migration Smoke Test

CI runs upgrade/downgrade/upgrade loops on SQLite temp databases for both services to verify:

- forward migration path
- rollback safety
- idempotent re-apply after rollback

