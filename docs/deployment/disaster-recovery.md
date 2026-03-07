# Disaster Recovery

## RPO / RTO Targets

- RPO: 15 minutes
- RTO: 60 minutes

## Recovery Inputs

- PostgreSQL backups (`scripts/db/backup_postgres.sh`)
- Object storage model/audio backups
- Kubernetes manifests and Terraform state

## Recovery Steps

1. Provision baseline infra from Terraform.
2. Restore PostgreSQL backup:
   - `scripts/db/restore_postgres.sh`
3. Reapply Alembic migrations to `head`.
4. Restore object storage snapshots for model weights/audio.
5. Deploy orchestrator/model-server/gateway/analytics.
6. Validate end-to-end smoke test and monitoring checks.
