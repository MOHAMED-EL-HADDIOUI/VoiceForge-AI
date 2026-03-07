# Staging Performance Report

Date: February 16, 2026  
Owner: Platform Engineering  
Environment: `voiceforge-staging`

## Executive Summary

- Path C code validation is complete in repository-level tests.
- Staging cloud validation is blocked in this workspace because cloud credentials and cluster access are not configured.
- This report captures:
  - completed local validation,
  - exact staging commands to run,
  - pass/fail criteria for final launch sign-off.

## Local Validation (Completed)

| Check | Command | Result |
|---|---|---|
| Orchestrator + GDPR tests | `pytest -q tests/unit/orchestrator/test_gdpr_compliance.py tests/unit/orchestrator/test_api.py` | Pass (`45 passed`) |
| Billing tests | `pytest -q tests/unit/billing/test_billing_service.py` | Pass (`4 passed`) |
| Analytics tests | `pytest -q tests/unit/analytics/test_analytics_service.py` | Pass (`3 passed`) |
| Web production build | `cd clients/web && npm run build` | Pass |

## Staging Deployment Validation (Run in CI/CD or ops shell)

### Terraform apply

AWS:

```bash
cd infrastructure/terraform/environments/aws
terraform init
terraform apply -var-file=staging.tfvars
```

GCP:

```bash
cd infrastructure/terraform/environments/gcp
terraform init
terraform apply -var-file=staging.tfvars
```

### Kubernetes and GPU checks

```bash
kubectl get pods -n voiceforge-staging -o wide
kubectl describe pod <model-server-pod> -n voiceforge-staging
kubectl top pod -n voiceforge-staging
```

Pass criteria:
- model-server pods report requested/limited GPU resources,
- no crash loops,
- readiness/liveness checks green.

### CDN and managed services checks

```bash
curl -I https://staging.voiceforge.ai
```

Pass criteria:
- `Cache-Control` headers present for static assets,
- CloudFront distribution serves the landing/web client,
- RDS read replicas in `replicating` state,
- Redis cluster reachable from orchestrator and failover recovers.

## Migration and Query Plan Validation

### Apply migrations

```bash
cd Backend/orchestrator
alembic upgrade head
alembic current

cd ../analytics
alembic upgrade head
alembic current
```

### Index usage and EXPLAIN ANALYZE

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

```sql
SELECT
  relname AS table_name,
  indexrelname AS index_name,
  idx_scan,
  idx_tup_read,
  idx_tup_fetch
FROM pg_stat_user_indexes
ORDER BY idx_scan DESC;
```

Pass criteria:
- new compound indexes selected in plan,
- observed speedup in expected 10-100x range for target queries,
- index scan counters increase under realistic traffic.

## Load Test Validation

### Commands

```bash
k6 run --vus 100 --duration 10m tests/load/k6/realistic_voice_workload.js
k6 run --vus 500 --duration 10m tests/load/k6/realistic_voice_workload.js
k6 run --vus 1000 --duration 10m tests/load/k6/realistic_voice_workload.js
```

Dashboard: `infrastructure/monitoring/grafana/dashboards/voiceforge-performance-deep-dive.json`

### Required thresholds

- `P95 < 1s` end-to-end latency
- `P99 < 2s`
- error rate `< 1%`
- semantic cache hit rate `> 40%` after warm-up
- GPU utilization `70-90%`
- HPA scales up/down without oscillation

### Failover drill

```bash
kubectl delete pod <model-server-pod> -n voiceforge-staging
```

Pass criteria:
- requests degrade gracefully,
- traffic shifts to healthy replicas,
- no prolonged outage in orchestrator endpoints.

## Security Validation

Commands:

```bash
python tests/security/pentest_http.py --base-url https://staging.voiceforge.ai
k6 run tests/security/k6_abuse_profile.js
```

Checklist:
- SQL injection payloads rejected/sanitized,
- XSS blocked in web surfaces,
- CORS restricted to approved origins,
- secrets stored in Secrets Manager/Vault only,
- JWT and refresh expiry behavior correct,
- API key rotation succeeds without downtime,
- webhook signature verification rejects spoofed payloads,
- audit logs include admin actor + timestamp.

## Sign-Off

- [ ] Staging deployment validated
- [ ] Migration and index gains validated
- [ ] 100/500/1000 VU load tests pass thresholds
- [ ] Security validation completed with no critical findings
- [ ] Ready for production launch window

