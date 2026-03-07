# Performance Tuning Guide

This guide covers the enterprise performance path for VoiceForge AI: semantic caching, micro-batching, database indexes, GPU-aware autoscaling, and load-validation workflow.

## Target SLOs

- End-to-end `POST /v1/conversations/turn` latency: `P95 < 1s`
- Sustained concurrency target: `1000+` active sessions (cluster-level)
- Error budget target: `< 3%` failed requests under validated load profile

## 1. Semantic Cache (Orchestrator)

### What it does

- Adds similarity-based response reuse for repeated prompts.
- Uses strict context fingerprinting to prevent stale reuse across diverged conversations.
- Exposes Prometheus metrics:
  - `voiceforge_semantic_cache_hit_rate`
  - `voiceforge_semantic_cache_latency_saved_ms_total`
  - `voiceforge_semantic_cache_average_lookup_latency_seconds`

### Configuration

Set these environment variables in orchestrator:

```bash
VOICEFORGE_SEMANTIC_CACHE_ENABLED=true
VOICEFORGE_SEMANTIC_CACHE_SIMILARITY_THRESHOLD=0.9
VOICEFORGE_SEMANTIC_CACHE_TTL_SECONDS=1800
VOICEFORGE_SEMANTIC_CACHE_MAX_ENTRIES_PER_SCOPE=256
VOICEFORGE_SEMANTIC_CACHE_USE_SENTENCE_TRANSFORMERS=true
VOICEFORGE_SEMANTIC_CACHE_EMBEDDING_MODEL_NAME=all-MiniLM-L6-v2
VOICEFORGE_SEMANTIC_CACHE_WARM_QUERIES="pricing limits,api key rotation,team invitation flow"
```

Notes:
- `VOICEFORGE_SEMANTIC_CACHE_USE_SENTENCE_TRANSFORMERS=false` keeps startup lightweight and uses a deterministic hash embedding fallback.
- Turn on sentence-transformers in staging/production after packaging the model dependencies.

## 2. Batched Inference (LLM / ASR / TTS)

### What it does

- Requests arriving within a `50ms` window are coalesced into micro-batches.
- Dynamic batch limit scales down when GPU memory utilization is above target.
- Batch metrics are exported per model service:
  - `*_batch_requests_total`
  - `*_batch_groups_total`
  - `*_batch_size_max`
  - `*_batch_dynamic_limit`

### Configuration

Example for each model service:

```bash
VOICEFORGE_MODEL_LLM_BATCH_ENABLED=true
VOICEFORGE_MODEL_LLM_BATCH_WINDOW_MS=50
VOICEFORGE_MODEL_LLM_BATCH_MAX_SIZE=16
VOICEFORGE_MODEL_LLM_BATCH_DYNAMIC_ENABLED=true
VOICEFORGE_MODEL_LLM_BATCH_GPU_TARGET_UTILIZATION=0.9
```

Equivalent variables exist for `VOICEFORGE_MODEL_ASR_*` and `VOICEFORGE_MODEL_TTS_*`.

## 3. Database Query Optimization

Apply new migrations:

- Orchestrator: `0003_performance_indexes`
- Analytics: `0004_query_optimization`

These add compound indexes for model preference lookups and high-volume analytics scan patterns.

Validate with:

```sql
EXPLAIN ANALYZE
SELECT * FROM conversations
WHERE user_id = '<user>' AND created_at >= NOW() - INTERVAL '30 days'
ORDER BY created_at DESC
LIMIT 100;

EXPLAIN ANALYZE
SELECT * FROM metrics
WHERE conversation_id = '<conversation>' AND turn_number >= 1
ORDER BY turn_number ASC;

EXPLAIN ANALYZE
SELECT * FROM conversations
WHERE org_id = '<org>' AND user_id = '<user>'
ORDER BY created_at DESC
LIMIT 100;
```

Confirm index scan activity in `pg_stat_user_indexes` during load tests.

## 4. HTTP Runtime

For HTTP/2 fronting in production, run orchestrator behind Hypercorn:

```bash
hypercorn app.main:app --bind 0.0.0.0:8000 --workers 4 --keep-alive 30 --h2
```

Use uvicorn reload only for local development.

## 5. GPU-Aware Autoscaling

Apply:

```bash
kubectl apply -f infrastructure/kubernetes/manifests/hpa-gpu-aware.yaml
```

This manifest combines GPU memory pressure and pending queue depth metrics for LLM/ASR/TTS scaling.

## 6. CDN for Static Client Delivery

AWS module now supports optional CloudFront for static assets in `aws_platform`:

- `cdn_enabled`
- `cdn_aliases`
- `cdn_acm_certificate_arn`

Outputs include:
- `cdn_domain_name`
- `cdn_distribution_id`

## 7. Load Validation

Run realistic k6 workload:

```bash
k6 run tests/load/k6/realistic_voice_workload.js \
  -e VOICEFORGE_BASE_URL=http://localhost:8080 \
  -e VOICEFORGE_API_KEY=your-key
```

Inspect:

- Grafana dashboard: `voiceforge-performance-deep-dive`
- Latency/error thresholds from k6 output
- Semantic cache hit rate and batch size trends
- Index scan growth for new compound indexes

Reference report template: `docs/deployment/staging-performance-report.md`

## 8. Tuning Sequence

1. Enable cache with conservative threshold (`0.92`), validate correctness.
2. Enable batching with small max size (LLM: 8, ASR/TTS: 4), validate stability.
3. Raise batch sizes incrementally while watching P95 and GPU memory headroom.
4. Enable GPU-aware HPA to absorb burst traffic.
5. Validate SLOs with `realistic_voice_workload.js` before production rollout.
