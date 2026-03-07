# VoiceForge Production Runbook

## 1. Deployment Prerequisites

- Kubernetes cluster with GPU node pool labeled `accelerator=nvidia-gpu`
- PostgreSQL and Redis managed services provisioned
- Object storage bucket for model artifacts and audio assets
- Prometheus/Grafana/Loki stack reachable from the cluster
- Secrets provisioned through Vault or cloud secret manager

## 2. Release Procedure

1. Build and push images:
   - `orchestrator`
   - `model-llm`
   - `model-asr`
   - `model-tts`
   - `api-gateway`
   - `analytics`
2. Run pre-deploy checks:
   - `ruff`, `pytest`, `mypy`
   - compose smoke: `tests/integration/test_e2e_gateway.py`
3. Apply DB migrations:
   - `alembic -c Backend/orchestrator/alembic.ini upgrade head`
4. Deploy via `kubectl apply -f infrastructure/kubernetes/manifests/`
5. Validate readiness:
   - `GET /health/ready` on gateway + orchestrator + model services + analytics
6. Watch SLOs for 30 minutes before declaring success.

## 3. Rollback Procedure

1. Identify bad release SHA / image tag.
2. Roll back workloads:
   - `kubectl rollout undo deployment/orchestrator -n voiceforge`
   - `kubectl rollout undo deployment/model-llm -n voiceforge`
   - `kubectl rollout undo deployment/model-asr -n voiceforge`
   - `kubectl rollout undo deployment/model-tts -n voiceforge`
   - `kubectl rollout undo deployment/api-gateway -n voiceforge`
   - `kubectl rollout undo deployment/analytics -n voiceforge`
3. If migration caused breakage:
   - apply corresponding Alembic downgrade revision
4. Verify health/traffic restoration and open incident report.

## 4. Incident Response

Severity levels:

- Sev1: platform unavailable or data loss risk
- Sev2: major feature degradation (streaming/auth/model failures)
- Sev3: partial/regional issues

Response workflow:

1. Declare incident and incident commander.
2. Freeze non-essential deployments.
3. Gather dashboard views:
   - Gateway latency/error rates
   - Model service error counters
   - Analytics ingestion failures
   - GPU utilization saturation
4. Triage likely blast radius:
   - auth plane
   - model plane
   - data plane
5. Mitigate:
   - route to fallback models
   - scale affected services
   - revert recent release if needed
6. Postmortem within 48 hours.

## 5. Backup and Restore

Backup:

```bash
scripts/db/backup_postgres.sh artifacts/backups
```

Restore:

```bash
scripts/db/restore_postgres.sh artifacts/backups/<backup>.sql.gz
```

Disaster recovery:

- RPO target: 15 minutes
- RTO target: 60 minutes
- Validate backups weekly in a staging restore drill.

## 6. Secrets Management

Recommended options:

- HashiCorp Vault (dynamic DB credentials + short TTL tokens)
- AWS Secrets Manager / GCP Secret Manager for managed cloud deployments

Rules:

- Never commit secrets to git or `.env.example`
- Rotate API keys and DB credentials at least every 90 days
- Enforce principle of least privilege for service identities

## 7. TLS and Certificates

- Use cert-manager with DNS-01 for public endpoints
- Auto-renew certificates
- Enforce TLS 1.2+ and HSTS at gateway ingress

## 8. Horizontal Scaling Validation

Run k6 high-concurrency test:

```bash
k6 run tests/load/k6/voiceforge_1000vu.js
```

Success criteria:

- p95 latency under SLO thresholds
- error rate below 5%
- no sustained resource saturation causing cascading failures

